package io.sigphi.core.live;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

/** SPEC.md 7.1 core/stale (S-A2a, S-A2b): the window alone. */
class StaleWindowTest {

    @Test
    void evaluatedAtArrivalsHeldBetweenAndGated() {
        StaleWindow w = new StaleWindow(200, 0.1, 20, 8.0, 1.0);
        assertTrue(w.absent());
        assertFalse(w.onArrival(1000, Long.MIN_VALUE));
        assertTrue(w.absent(), "no signature yet: phi_stale absent");
        // healthy: a signature boundary every 10 s, heartbeats every second; the age at arrival is a sawtooth 1.5..10.5 s
        long boundary = 100_000;
        for (int hb = 0; hb < 600; hb++) {
            long t = 100_000 + 1500 + hb * 1000L;
            if ((t - 1500) % 10_000 == 0) boundary = t - 1500;              // a new signature arrived just before
            w.onArrival(t, boundary);
        }
        double healthyPhi = w.phi();
        assertTrue(healthyPhi < 3.0, "healthy sawtooth stays low: " + healthyPhi);
        assertFalse(w.suspected());
        assertTrue(w.samples() >= 199, "the window learned the arrival ages (gated on T before and after)");
        // held between arrivals: nothing changes without an arrival
        assertEquals(healthyPhi, w.phi(), 0.0);
        // the collector stops: the held boundary ages by one second per heartbeat; phi rises at successive arrivals to its
        // peak (about 2.1 at +22 s for this sawtooth) and then falls back as the pre-and-post gate keeps learning the growing
        // ages (recorded in LOG.md: never suspected at a calibrated k >= 3)
        long frozen = boundary;
        double peak = healthyPhi; int peakAt = -1;
        boolean rose = false;
        for (int hb = 1; hb <= 300; hb++) {
            w.onArrival(100_000 + 1500 + 600_000L + hb * 1000L, frozen);
            if (w.phi() > peak) { peak = w.phi(); peakAt = hb; }
            if (w.phi() > healthyPhi + 1.0) rose = true;
        }
        assertTrue(rose, "a stopped collector raises phi_stale at successive heartbeat arrivals: peak " + peak + " at +" + peakAt + " s");
        assertTrue(peak > 2.0 && peak < 2.2 && peakAt > 15 && peakAt < 30, "the peak of the log-age design: " + peak + " at +" + peakAt);
        assertFalse(w.suspected(), "below k = 8 throughout");
        // a late collector (the next signature arrives a minute late) is a jump: suspected at a calibrated k = 3 at once, and nothing is learned while suspected
        StaleWindow j = new StaleWindow(200, 0.1, 20, 3.0, 1.0);
        boundary = 100_000;
        for (int hb = 0; hb < 600; hb++) {
            long t = 100_000 + 1500 + hb * 1000L;
            if ((t - 1500) % 10_000 == 0) boundary = t - 1500;
            j.onArrival(t, boundary);
        }
        int n0 = j.samples();
        long tj = 100_000 + 1500 + 600_000L;
        assertTrue(j.onArrival(tj, boundary - 60_000), "an age of about 70 s against a 1.5-10.5 s sawtooth: suspected");
        assertTrue(j.suspected() && j.phi() >= 3.0);
        j.onArrival(tj + 1000, boundary - 60_000);
        assertEquals(n0, j.samples(), "nothing learned once suspected");
        // the September scenario (SPEC 7.5): a signature 200 ms before each arrival, no tick evaluation -> no transition
        StaleWindow s = new StaleWindow(200, 0.1, 20, 8.0, 1.0);
        int transitions = 0;
        for (int i = 0; i < 300; i++) {
            long t = 1_000_000 + i * 1000L;
            if (s.onArrival(t, t - 200)) transitions++;
        }
        assertEquals(0, transitions, "constant 200 ms arrival age: no stale transition");
        assertTrue(s.phi() < 1.0);
    }

    @Test
    void preAndPostGateAndHysteresis() {
        StaleWindow w = new StaleWindow(50, 0.1, 5, 2.0, 1.0);
        for (int i = 0; i < 40; i++) w.onArrival(10_000 + i * 1000L, 10_000 + i * 1000L - 300);     // ages 300 ms
        int n = w.samples();
        assertTrue(w.onArrival(60_000, 10_000));               // an age of 50 s: alarms; not learned (state after is S)
        assertTrue(w.suspected());
        assertEquals(n, w.samples());
        assertTrue(w.onArrival(61_000, 60_700));               // age 300 ms again: phi drops below k - 1 -> T; not learned (state before was S)
        assertFalse(w.suspected());
        assertEquals(n, w.samples(), "the first trusted evaluation after a suspicion is not learned (gate before)");
        assertFalse(w.onArrival(62_000, 61_700));
        assertEquals(n + 1, w.samples(), "learned once trusted before and after");
    }
}
