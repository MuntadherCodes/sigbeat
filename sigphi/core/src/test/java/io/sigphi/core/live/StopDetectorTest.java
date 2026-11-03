package io.sigphi.core.live;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

/** SPEC.md 7.1 core/stop: the copied Cassandra formula on chosen instants, the pause guard, the convict path's type rule. */
class StopDetectorTest {

    @Test
    void windowSeedsLearnsAndIgnoresLongIntervals() {
        StopWindow w = new StopWindow(1000, 2000, 2000);
        assertFalse(w.hasArrivals());
        assertThrows(IllegalStateException.class, () -> w.phi(5));
        w.add(10_000);                                   // first arrival seeds the window with INITIAL_VALUE
        assertEquals(2000.0, w.mean(), 0.0);
        w.add(11_000); w.add(12_000); w.add(13_000); w.add(14_000);
        assertEquals(1200.0, w.mean(), 0.0, "(2000 + 4 × 1000) / 5, the September hand value");
        assertEquals(5000 / 1200.0, w.phi(19_000), 1e-12);
        w.add(19_000);                                   // 5,000 ms > MAX_INTERVAL: ignored, tLast moves
        assertEquals(1200.0, w.mean(), 0.0);
        assertEquals(19_000, w.tLast());
        // the ring: once full the oldest interval is dropped
        StopWindow r = new StopWindow(3, 2000, 2000);
        r.add(1); r.add(1001); r.add(2001); r.add(3501);       // seeds 2000, then 1000, 1000, 1500 -> ring holds 1000, 1000, 1500
        assertEquals((1000 + 1000 + 1500) / 3.0, r.mean(), 0.0);
        assertEquals(3, r.count());
        long[] iv = r.intervals();
        assertEquals(1000, iv[0]); assertEquals(1500, iv[2]);
        // restore reproduces the mean and the order
        StopWindow r2 = new StopWindow(3, 2000, 2000);
        r2.restore(iv, r.tLast());
        assertEquals(r.mean(), r2.mean(), 0.0); assertEquals(r.tLast(), r2.tLast());
    }

    @Test
    void interpretScalesStrictlyAndGuardsPauses() {
        StopDetector d = StopDetector.cassandraDefaults(8.0);
        assertNull(d.interpret("x", 1000), "no window yet");
        for (long t : new long[]{10_000, 11_000, 12_000, 13_000, 14_000}) d.report("x", t);
        StopVerdict v = d.interpret("x", 15_000);
        assertEquals((1000 / 1200.0) / Math.log(10), v.phi, 1e-12, "PHI_FACTOR × t / mean");
        assertFalse(v.suspected);
        // Cassandra interprets once a second; phi crosses 8 at t_last + 8 ln10 × mean
        long cross = 14_000 + (long) Math.ceil(8.0 * Math.log(10) * 1200);
        StopVerdict last = null;
        for (long t = 16_000; t < cross; t += 1000) { last = d.interpret("x", t); assertFalse(last.suspected, "below the threshold at " + t); assertFalse(last.pauseGuard); }
        last = d.interpret("x", cross);
        assertTrue(last.suspected && last.phi > 8.0);
        // strict inequality: phi exactly at the threshold is not suspected
        StopDetector e = StopDetector.cassandraDefaults(1.0);
        e.report("y", 10_000);
        StopVerdict ev = e.interpret("y", 10_000 + (long) (2000 * Math.log(10)));
        assertTrue(ev.phi <= 1.0 && !ev.suspected);
        // the local-pause guard: an interpret more than 5 s after the previous one skips the verdict and holds for 5 s
        StopDetector p = StopDetector.cassandraDefaults(8.0);
        for (long t : new long[]{10_000, 11_000, 12_000}) p.report("z", t);
        p.interpret("z", 12_500);
        StopVerdict g1 = p.interpret("z", 60_000);                 // 47.5 s later: a pause
        assertTrue(g1.pauseGuard && !g1.suspected, "paused: no conviction although phi is enormous");
        StopVerdict g2 = p.interpret("z", 63_000);
        assertTrue(g2.pauseGuard, "still inside the pause window");
        StopVerdict g3 = p.interpret("z", 65_001);
        assertFalse(g3.pauseGuard);
        assertTrue(g3.suspected);
    }

    @Test
    void convictPathAcceptsOnlyStopVerdicts() {
        ConvictPath cp = new ConvictPath();
        java.util.List<String> got = new java.util.ArrayList<>();
        cp.register((t, phi) -> got.add(t + "@" + (int) phi));
        StopDetector d = StopDetector.cassandraDefaults(8.0);
        d.report("x", 10_000); d.report("x", 11_000);
        assertFalse(cp.consider(d.interpret("x", 12_000)));
        StopVerdict v = null;
        for (long t = 13_000; t <= 51_000; t += 1000) v = d.interpret("x", t);
        assertTrue(cp.consider(v));
        assertEquals(1, got.size());
        assertEquals(1, cp.convictions());
        // type-level rule: no public method of ConvictPath takes a SlowVerdict, and SlowVerdict has no convict/isAlive member
        for (java.lang.reflect.Method m : ConvictPath.class.getMethods())
            for (Class<?> pt : m.getParameterTypes()) assertFalse(SlowVerdict.class.isAssignableFrom(pt), m.getName() + " must not accept SlowVerdict");
        for (java.lang.reflect.Method m : SlowVerdict.class.getMethods()) {
            String n = m.getName().toLowerCase();
            assertFalse(n.contains("convict") || n.contains("isalive") || n.contains("listener"), "SlowVerdict exposes " + m.getName());
        }
        // the pause guard verdict never convicts
        StopDetector p = StopDetector.cassandraDefaults(8.0);
        p.report("z", 10_000); p.report("z", 11_000);
        p.interpret("z", 11_500);
        assertFalse(cp.consider(p.interpret("z", 90_000)));
        assertFalse(cp.consider(null));
    }

    /** Review finding 2: the core's window takes the monotonic ns instant; the ms instant only labels the verdict. */
    @Test
    void nanosecondInstantsFeedTheWindowAndMillisecondsLabelTheVerdict() {
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(TestWorld.defaults(9.5, 14.0), sink, 9.5, 14.0);
        core.onHeartbeat("n2", 10_000, 10_000_400_000L);
        core.onHeartbeat("n2", 11_000, 11_000_900_000L);              // 1,000,500,000 ns apart: learned (<= 2 s)
        assertEquals(11_000_900_000L, core.stopDetector().window("n2").tLast(), "the window holds the ns instant, not the ms label");
        assertEquals((2_000_000_000.0 + 1_000_500_000.0) / 2, core.stopDetector().window("n2").mean(), 0.0);
        StopVerdict v = core.onInterpret("n2", 12_000, 12_000_000_000L);
        assertEquals(12_000, v.tMs, "the verdict is labelled with the wall-clock ms");
        double raw = 999_100_000.0 / ((2_000_000_000.0 + 1_000_500_000.0) / 2);
        assertEquals(raw, v.phiRaw, 1e-12, "t / mean on the ns instants");
        assertEquals(raw / Math.log(10), v.phi, 1e-12);
        // the ms-only input is the same instant scaled by 1e6
        Core c2 = TestWorld.core(TestWorld.defaults(9.5, 14.0), new TestWorld.Collector(), 9.5, 14.0);
        c2.onHeartbeat("n2", 10_000); c2.onHeartbeat("n2", 11_000);
        assertEquals(11_000L * Core.NS_PER_MS, c2.stopDetector().window("n2").tLast());
    }

    /** Review finding 6: the guard starts at the construction instant, as FailureDetector.lastInterpret = preciseTime.now(). */
    @Test
    void guardStartsAtConstructionAndListenersGetTheUnscaledPhi() {
        StopDetector d = new StopDetector(1000, 2_000_000_000L, 2_000_000_000L, 5_000_000_000L, 8.0, 100_000_000_000L);
        d.report("x", 101_000_000_000L); d.report("x", 102_000_000_000L);
        StopVerdict first = d.interpret("x", 107_000_000_000L, 107_000);
        assertTrue(first.pauseGuard, "7 s after construction without an interpret: the stock guard trips (diff > max_local_pause)");
        StopDetector e = new StopDetector(1000, 2_000_000_000L, 2_000_000_000L, 5_000_000_000L, 8.0, 100_000_000_000L);
        e.report("x", 101_000_000_000L); e.report("x", 102_000_000_000L);
        assertFalse(e.interpret("x", 104_000_000_000L, 104_000).pauseGuard, "4 s after construction: no guard");
        // the convict path hands the listener the unscaled t / mean, as FailureDetector.interpret does
        ConvictPath cp = new ConvictPath();
        java.util.List<Double> got = new java.util.ArrayList<>();
        cp.register((t, phi) -> got.add(phi));
        StopVerdict v = null;
        for (long t = 103_000_000_000L; t <= 140_000_000_000L; t += 1_000_000_000L) v = e.interpret("x", t, t / 1_000_000L);
        assertTrue(v.suspected);
        assertTrue(cp.consider(v));
        assertEquals(v.phiRaw, got.get(0), 0.0);
        assertEquals(v.phi * Math.log(10), got.get(0), 1e-9, "unscaled = scaled × ln 10");
    }
}
