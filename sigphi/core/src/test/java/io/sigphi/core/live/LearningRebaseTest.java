package io.sigphi.core.live;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import org.junit.jupiter.api.Test;

/** SPEC.md 7.1 core/learn and shadow (S-A3a, S-A3b) and core/rebaseline (S-A3c-f, revision-4 rules). */
class LearningRebaseTest {
    static final int B = TestWorld.BIN;

    static FieldState field(Core core, String target, String fid) {
        for (FieldState f : core.fieldStates(target)) if (f.field.equals(fid) && f.unit.equals(target)) return f;
        throw new AssertionError("no field " + fid + " for " + target);
    }

    static FieldState linkField(Core core, String target, String fid) {
        for (FieldState f : core.fieldStates(target)) if (f.field.equals(fid) && !f.unit.equals(target)) return f;
        throw new AssertionError("no link field " + fid + " for " + target);
    }

    static CoreConfig learning(boolean learn, boolean rebase, double tRebaseS) {
        CoreConfig c = TestWorld.defaults(9.5, 14.0);
        c.learnEnabled = learn; c.learnTauS = 100.0; c.learnDriftRate = 0.05;     // a fast time constant for the test
        c.rebaseEnabled = rebase; c.tRebaseS = tRebaseS; c.rebaseNMin = 6; c.rebaseNBin = 3;
        return c;
    }

    static void feed(Core core, long g, Map<String, io.sigphi.core.data.Table> ov, boolean links) {
        TestWorld.feedAll(core, g, ov, links);
        TestWorld.tickThrough(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1));
    }

    @Test
    void trustGateDriftCapAndShadow() {
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(learning(true, true, 600), sink, 9.5, 14.0);
        long g0 = 7000;
        // healthy with a small persistent offset on n2's CPU cost (+5 %): learned slowly, capped per interval
        for (long g = g0; g < g0 + 30; g++) feed(core, g, Map.of("n2", TestWorld.row(500, 1.05, 10)), false);
        FieldState f2 = field(core, "n2", "F2");
        double cap = 0.05 * 10 / 3600.0;                                   // drift_rate × dt / 3600 per interval
        assertTrue(f2.offsets[B] > 0, "the offset moved toward the residual ln 1.05");
        assertEquals(30 * cap, f2.offsets[B], 1e-12, "each of the 30 steps is capped: (dt / tau) × 0.0488 = 0.0049 > cap");
        assertEquals(30, f2.learnUpdates);
        assertTrue(core.learnUpdates() >= 30);
        assertEquals(0, f2.shadowTotal(), "trusted: nothing in the shadow");
        assertEquals(0.0, field(core, "n3", "F2").offsets[B], 1e-15, "a node without bias learns a zero step (its own residual is 0)");
        // a 60 % step trips F2 within a few intervals: the tripping sample and those under suspicion are not learned
        double offsetBefore = f2.offsets[B];
        long tripG = -1;
        for (long g = g0 + 30; g < g0 + 40; g++) {
            feed(core, g, Map.of("n2", TestWorld.row(500, 1.6, 10)), false);
            if (tripG < 0 && core.slowSuspected("n2")) tripG = g;
        }
        assertTrue(tripG > 0, "F2 trips");
        assertTrue(f2.suspected());
        assertEquals((tripG - (g0 + 30)) * cap, f2.offsets[B] - offsetBefore, 1e-12, "only the fault intervals before the trip were learned (capped); the tripping sample was not");
        assertTrue(f2.shadowTotal() > 0, "samples under suspicion went to the shadow");
        assertEquals(f2.shadowTotal(), f2.shadowE[B].size());
        assertEquals(g0 + 40 - tripG, f2.shadowTotal(), "the tripping interval and every one after it");
        double shadowMedian = f2.shadowE[B].get(f2.shadowE[B].size() / 2);
        assertEquals(Math.log(1.6) - f2.offsets[B], shadowMedian, 1e-9, "the shadow holds the deployed (peer-relative) residuals at the new level");
        // a suspicion that ends by itself clears the shadow
        long g = g0 + 40;
        for (; g < g0 + 60; g++) { feed(core, g, Map.of("n2", TestWorld.row(500, 1.0, 10)), false); if (!core.slowSuspected("n2")) break; }
        assertFalse(core.slowSuspected("n2"), "back to health: phi falls below k - 1");
        assertEquals(0, f2.shadowTotal(), "the shadow is cleared on the trusted evaluation");
        assertEquals(0, sink.rebaselines.size(), "no re-baselining before t_rebase");
    }

    @Test
    void rebaselineAdoptsOnlySuspectedFieldsAndIsBlindToRecovery() {
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(learning(false, true, 120), sink, 9.5, 14.0);
        long g0 = 8000;
        for (long g = g0; g < g0 + 3; g++) feed(core, g, null, true);
        // a persistent 60 % CPU cost step on n2; F11 and the links stay healthy (their shadows fill too, but they stay T)
        long g = g0 + 3;
        while (sink.rebaselines.isEmpty() && g < g0 + 60) { feed(core, g, Map.of("n2", TestWorld.row(500, 1.6, 10)), true); g++; }
        assertEquals(1, sink.rebaselines.size(), "one re-baselining after t_rebase with enough shadow");
        Records.Rebaseline r = sink.rebaselines.get(0);
        assertEquals("n2", r.target);
        assertTrue(r.suspicionS >= 120);
        assertEquals("cpu", r.attributionBefore);
        assertEquals("node", r.scopeBefore);
        assertTrue(r.componentsBefore.get("cpu") > 0);
        assertTrue(r.adopted.containsKey("F2"), "the suspected field is adopted");
        assertFalse(r.adopted.containsKey("F11"), "the trusted field is not adopted although its shadow was full");
        assertTrue(r.cleared.contains("F11") && r.cleared.contains("LINKR@n1>n2") && r.cleared.contains("LINK@n1>n2"));
        Records.Rebaseline.Adopted ad = r.adopted.get("F2");
        assertEquals(1, ad.shift.size(), "one load bin visited");
        assertEquals(Math.log(1.6), ad.shift.get(B), 1e-9, "the per-bin median shift of the deployed residuals");
        assertEquals(0.0, ad.oldOffset.get(B), 0.0);
        assertEquals(Math.log(1.6), ad.newOffset.get(B), 1e-9);
        assertTrue(ad.shadowCount.get(B) >= 6);
        assertEquals(0.0, ad.phiAfter, 0.0, "G reset; the re-evaluated residual has no predecessor");
        assertTrue(ad.phiBefore > 9.5 / Math.log(10) - 1.0);
        assertTrue(ad.phiPeak >= ad.phiBefore - 1e-9);
        assertEquals(1 / 1.6, ad.capacity, 1e-9, "exp(-shift)");
        assertEquals(B, ad.meanBin, 0.0);
        FieldState f2 = field(core, "n2", "F2");
        assertEquals(Math.log(1.6), f2.offsets[B], 1e-9);
        assertFalse(f2.suspected()); assertEquals(0.0, f2.G, 0.0);
        assertTrue(f2.lastOk && Math.abs(f2.lastE) < 1e-9, "the newest interval re-evaluated against the new offsets is the next innovation's predecessor");
        assertEquals(0, f2.shadowTotal()); assertEquals(0, field(core, "n2", "F11").shadowTotal(), "every shadow of the node cleared");
        assertFalse(core.slowSuspected("n2"), "the node returns to trusted at its new level");
        assertTrue(sink.transitions.stream().anyMatch(t -> t.target.equals("n2") && t.which.equals("slow") && t.from.equals("S") && t.to.equals("T") && t.tMs == r.tMs));
        // the stop and stale windows were never touched
        assertTrue(core.stopDetector().window("n2") == null);
        assertTrue(core.staleWindow("n2").absent());
        // S-A3f: at the new level the node stays trusted; a further worsening alarms again
        long until = g + 8;
        for (; g < until; g++) feed(core, g, Map.of("n2", TestWorld.row(500, 1.6, 10)), true);
        assertFalse(core.slowSuspected("n2"), "trusted at the adopted level");
        for (int i = 0; i < 12 && !core.slowSuspected("n2"); i++, g++) feed(core, g, Map.of("n2", TestWorld.row(500, 2.5, 10)), true);
        assertTrue(core.slowSuspected("n2"), "sensitive to further worsening from the new level");
        // ... and is blind to a return to health
        TestWorld.Collector s2 = new TestWorld.Collector();
        Core c2 = TestWorld.core(learning(false, true, 120), s2, 9.5, 14.0);
        long h = g0;
        for (; h < g0 + 3; h++) feed(c2, h, null, false);
        while (s2.rebaselines.isEmpty() && h < g0 + 60) { feed(c2, h, Map.of("n2", TestWorld.row(500, 1.6, 10)), false); h++; }
        assertEquals(1, s2.rebaselines.size());
        for (int i = 0; i < 30; i++, h++) feed(c2, h, Map.of("n2", TestWorld.row(500, 1.0, 10)), false);
        assertFalse(c2.slowSuspected("n2"), "blind to the return to health: negative evidence only drives G to 0");
        assertEquals(0.0, field(c2, "n2", "F2").G, 0.0);
        assertEquals(1, s2.rebaselines.size(), "no second re-baselining: the node is trusted");
    }

    @Test
    void noAdoptionWhileStopIsSuspected() {
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(learning(false, true, 60), sink, 9.5, 14.0);
        long g0 = 9000;
        for (long g = g0; g < g0 + 3; g++) feed(core, g, null, true);
        // heartbeats stop for n2 while its CPU is faulty: Φ_stop goes S within 30 s -> no re-baselining although the other conditions hold
        long g = g0 + 3;
        core.onHeartbeat("n2", TestWorld.boundaryMs(g) - 2000); core.onHeartbeat("n2", TestWorld.boundaryMs(g) - 1000);
        for (; g < g0 + 24; g++) {
            TestWorld.feedAll(core, g, Map.of("n2", TestWorld.row(500, 1.6, 10)), true);
            TestWorld.tickThroughInterpreting(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1), "n2");
        }
        assertTrue(core.slowSuspected("n2"));
        assertTrue(core.stopSuspected("n2"), "Φ_stop S");
        assertTrue(field(core, "n2", "F2").shadowTotal() >= 6, "the shadow is full");
        assertEquals(0, sink.rebaselines.size(), "no re-baselining while heartbeats are late");
        // heartbeats resume: Φ_stop T at the next arrival's interpret; the re-baselining follows at the next tick
        core.onHeartbeat("n2", TestWorld.boundaryMs(g) + 100);
        core.onInterpret("n2", TestWorld.boundaryMs(g) + 200);
        assertFalse(core.stopSuspected("n2"));
        core.tick(TestWorld.boundaryMs(g) + 1000);
        assertEquals(1, sink.rebaselines.size());
        assertTrue(sink.rebaselines.get(0).adopted.containsKey("F2"));
    }

    @Test
    void countBinWithZeroCountsIsSkipped() {
        // F11 of n2 alarms on a retransmit burst at 50 % load (bin 5); then the load falls to 5 % (bin 0) with zero retransmits
        // while F11 stays suspected: the adoption shifts bin 5 by ln(Σn / Σμ0) and skips bin 0 (Σn = 0)
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(learning(false, true, 60), sink, 9.5, 14.0);
        long g0 = 9500;
        for (long g = g0; g < g0 + 3; g++) feed(core, g, null, false);
        long g = g0 + 3;
        for (; g < g0 + 6; g++) feed(core, g, Map.of("n2", TestWorld.row(500, 1.0, 400)), false);        // bin 5: n = 400, μ0 = 10
        assertTrue(core.slowSuspected("n2"));
        FieldState f11 = field(core, "n2", "F11");
        assertEquals(3, f11.shadowCount[B]);
        while (sink.rebaselines.isEmpty() && g < g0 + 40) { feed(core, g, Map.of("n2", TestWorld.row(50, 1.0, 0)), false); g++; }   // bin 0: n = 0
        assertEquals(1, sink.rebaselines.size());
        Records.Rebaseline r = sink.rebaselines.get(0);
        Records.Rebaseline.Adopted ad = r.adopted.get("F11");
        assertTrue(ad != null, "F11 adopted: " + r.adopted.keySet() + " cleared " + r.cleared);
        assertEquals(1, ad.shift.size(), "only the bin with counts is shifted");
        assertEquals(Math.log(1200.0 / 30.0), ad.shift.get(B), 1e-9, "ln(Σn / Σμ0) over the bin's pairs");
        assertFalse(ad.shift.containsKey(0), "Σn = 0: the bin is skipped");
        assertEquals(0.0, f11.offsets[0], 0.0);
        assertEquals(Math.log(40.0), f11.offsets[B], 1e-9);
        assertFalse(core.slowSuspected("n2"));
        assertEquals(0.0, f11.G, 0.0, "the newest interval (bin 0, n = 0) re-evaluated: negative increment, G floored at 0");
    }

    @Test
    void linkOnlySuspicionIsRebaselinedOnTheLinkShadow() {
        TestWorld.Collector s3 = new TestWorld.Collector();
        Core c3 = TestWorld.core(learning(false, true, 60), s3, 9.5, 14.0);
        long g0 = 9800;
        for (long q = g0; q < g0 + 3; q++) feed(c3, q, null, true);
        long q = g0 + 3;
        while (s3.rebaselines.isEmpty() && q < g0 + 40) {
            for (String n : TestWorld.NODES) c3.onInterval(n, TestWorld.arrivalMs(q), q, TestWorld.healthy());
            for (String t : TestWorld.NODES) if (!t.equals("n1")) c3.onLink(t, TestWorld.arrivalMs(q) + 100, q, TestWorld.RTT0, t.equals("n3") ? 500 : 10, 10000);
            TestWorld.tickThrough(c3, TestWorld.boundaryMs(q), TestWorld.boundaryMs(q + 1));
            q++;
        }
        assertEquals(1, s3.rebaselines.size(), "a suspicion carried only by LINKR is re-baselined");
        Records.Rebaseline r3 = s3.rebaselines.get(0);
        assertEquals("link", r3.scopeBefore);
        assertEquals("network", r3.attributionBefore);
        assertTrue(r3.adopted.containsKey("LINKR@n1>n3"), "the link's own shadow is adopted: " + r3.adopted.keySet());
        assertFalse(r3.adopted.containsKey("F11"), "the node's own network field stays as it was");
        assertEquals(Math.log(50.0), r3.adopted.get("LINKR@n1>n3").shift.get(B), 1e-9, "log rate ratio Σn / Σμ0");
        assertFalse(c3.slowSuspected("n3"));
        FieldState lr = linkField(c3, "n3", "LINKR");
        assertFalse(lr.suspected());
        assertEquals(Math.log(50.0), lr.offsets[B], 1e-9);
        assertEquals(0, linkField(c3, "n3", "LINK").shadowTotal(), "the other link field's shadow cleared too");
    }

    /** Review finding 3: the shadow follows Φ_slow's state alone (SPEC 4.5); Φ_stop S or φ_stale S with Φ_slow T neither fills nor keeps it. */
    @Test
    void shadowFollowsPhiSlowAloneNotStopOrStale() {
        TestWorld.Collector sink = new TestWorld.Collector();
        CoreConfig cc = learning(false, true, 600);
        cc.staleMu = Math.log(1.0 + 1500); cc.staleSd = 0.1; cc.staleK = 3.0;      // a frozen stale baseline, so φ_stale can be S
        Core core = TestWorld.core(cc, sink, 9.5, 14.0);
        long g0 = 9900;
        for (long g = g0; g < g0 + 3; g++) feed(core, g, null, true);
        // Φ_stop S on n2 (heartbeats stop) while every field stays healthy: Φ_slow T, so nothing goes to the shadow
        long g = g0 + 3;
        core.onHeartbeat("n2", TestWorld.boundaryMs(g) - 2000); core.onHeartbeat("n2", TestWorld.boundaryMs(g) - 1000);
        for (; g < g0 + 12; g++) { TestWorld.feedAll(core, g, null, true); TestWorld.tickThroughInterpreting(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1), "n2"); }
        assertTrue(core.stopSuspected("n2"), "Φ_stop S"); assertFalse(core.slowSuspected("n2"), "Φ_slow T");
        for (FieldState f : core.fieldStates("n2")) assertEquals(0, f.shadowTotal(), "Φ_slow T: the shadow of " + f.field + " stays empty");
        // φ_stale S on n2 (a heartbeat while its newest signature is 70 s old) with Φ_stop back to T: still nothing shadowed
        core.onHeartbeat("n2", TestWorld.boundaryMs(g) + 100); core.onInterpret("n2", TestWorld.boundaryMs(g) + 200);
        assertFalse(core.stopSuspected("n2"));
        Core.Target n2 = core.rawTarget("n2");
        n2.newestBoundaryMs = TestWorld.boundaryMs(g) - 70_000;
        core.onHeartbeat("n2", TestWorld.boundaryMs(g) + 300);
        assertTrue(core.staleWindow("n2").suspected(), "φ_stale S");
        for (int i = 0; i < 3; i++, g++) { TestWorld.feedAll(core, g, null, true); TestWorld.tickThroughInterpreting(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1), "n2"); }
        for (FieldState f : core.fieldStates("n2")) assertEquals(0, f.shadowTotal(), "φ_stale S, Φ_slow T: the shadow of " + f.field + " stays empty");
        // Φ_slow S (a CPU step): the shadow fills, whatever Φ_stop and φ_stale say; back to health: cleared on the first trusted evaluation
        while (!core.slowSuspected("n2") && g < g0 + 40) { TestWorld.feedAll(core, g, Map.of("n2", TestWorld.row(500, 1.6, 10)), true); TestWorld.tickThroughInterpreting(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1), "n2"); g++; }
        assertTrue(core.slowSuspected("n2"));
        for (int i = 0; i < 4; i++, g++) { TestWorld.feedAll(core, g, Map.of("n2", TestWorld.row(500, 1.6, 10)), true); TestWorld.tickThroughInterpreting(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1), "n2"); }
        assertTrue(field(core, "n2", "F2").shadowTotal() >= 4, "Φ_slow S: the shadow fills");
        while (core.slowSuspected("n2") && g < g0 + 80) { TestWorld.feedAll(core, g, null, true); TestWorld.tickThroughInterpreting(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1), "n2"); g++; }
        assertFalse(core.slowSuspected("n2"));
        assertEquals(0, field(core, "n2", "F2").shadowTotal(), "Φ_slow T again: cleared");
    }
}
