package io.sigphi.core.live;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.data.Table;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** SPEC.md 7.1 core/schedule: the phases of 1.5 on scripted input, the expected-node rule, the deadline, late stamps, determinism. */
class CoreScheduleTest {

    @Test
    void waitsForEveryExpectedNodeOrTheDeadline() {
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(TestWorld.defaults(9.5, 14.0), sink, 9.5, 14.0);
        long g0 = 2000;
        // warm-up: three intervals from all six nodes make every node "expected"
        for (long g = g0; g < g0 + 3; g++) { TestWorld.feedAll(core, g, null, true); TestWorld.tickThrough(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1)); }
        assertEquals(6, core.expected(g0 + 3).size());
        // interval g0+3: only three of six expected nodes send (n1, n2, n3); n4, n5, n6 are late
        long g = g0 + 3;
        for (String n : new String[]{"n1", "n2", "n3"}) core.onInterval(n, TestWorld.arrivalMs(g), g, TestWorld.healthy());
        core.tick(TestWorld.boundaryMs(g) + 2000);
        assertNull(sink.verdictFor("n2", g, false), "no complete evaluation with three of six expected nodes in");
        SlowVerdict early = sink.verdictFor("n2", g, true);
        assertNotNull(early, "the peer-free fields are evaluated as soon as the stamp is present");
        assertTrue(early.partial);
        assertEquals(1, sink.intervalRecords("n2", "F11", g), "F11 stepped early");
        assertEquals(0, sink.intervalRecords("n2", "F2", g), "F2 (peer-relative) waits for the peers");
        assertEquals(0, sink.intervalRecords("n4", "F11", g), "a node without a stamp is not evaluated");
        core.onInterval("n4", TestWorld.boundaryMs(g) + 2500, g, TestWorld.healthy());
        core.onInterval("n5", TestWorld.boundaryMs(g) + 2600, g, TestWorld.healthy());
        core.tick(TestWorld.boundaryMs(g) + 3000);
        assertNull(sink.verdictFor("n2", g, false), "five of six: still waiting");
        assertEquals(1, sink.intervalRecords("n2", "F11", g), "the early step is not repeated");
        core.onInterval("n6", TestWorld.boundaryMs(g) + 3400, g, TestWorld.healthy());
        core.tick(TestWorld.boundaryMs(g) + 4000);
        SlowVerdict v = sink.verdictFor("n2", g, false);
        assertNotNull(v, "evaluated when the sixth node's stamp arrives");
        assertEquals(5, v.peersUsed, "peers used are logged");
        assertEquals(6, v.peersExpected);
        assertEquals(1, sink.intervalRecords("n2", "F2", g));
        assertEquals(1, sink.intervalRecords("n2", "F11", g), "F11 was stepped once, early");
        assertEquals(0, core.deadlineEvaluations());
        // interval g0+4: n6 never sends; evaluated at the deadline (one interval after the boundary) with the peers present
        g = g0 + 4;
        for (String n : new String[]{"n1", "n2", "n3", "n4", "n5"}) core.onInterval(n, TestWorld.arrivalMs(g), g, TestWorld.healthy());
        for (long t = TestWorld.boundaryMs(g) + 2000; t < TestWorld.boundaryMs(g) + 10_000; t += 1000) { core.tick(t); assertNull(sink.verdictFor("n2", g, false), "before the deadline"); }
        core.tick(TestWorld.boundaryMs(g) + 10_000);
        v = sink.verdictFor("n2", g, false);
        assertNotNull(v, "evaluated at the deadline");
        assertEquals(4, v.peersUsed, "four of n2's peers present (n6 silent)");
        assertEquals(6, v.peersExpected);
        assertEquals(1, core.deadlineEvaluations());
        // n6 drops out of the expected set after peer_expect_intervals silent intervals
        for (g = g0 + 5; g < g0 + 7; g++) {
            for (String n : new String[]{"n1", "n2", "n3", "n4", "n5"}) core.onInterval(n, TestWorld.arrivalMs(g), g, TestWorld.healthy());
            TestWorld.tickThrough(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1));
        }
        assertEquals(3, core.deadlineEvaluations());
        assertFalse(core.expected(g0 + 7).contains("n6"), "a node silent for peer_expect_intervals intervals is no longer expected");
        g = g0 + 7;
        for (String n : new String[]{"n1", "n2", "n3", "n4", "n5"}) core.onInterval(n, TestWorld.arrivalMs(g), g, TestWorld.healthy());
        core.tick(TestWorld.boundaryMs(g) + 2000);
        assertNotNull(sink.verdictFor("n2", g, false), "evaluated as soon as the five expected nodes are in");
        assertEquals(3, core.deadlineEvaluations());
        // a stamp of n6 for g0+4, long after that interval's evaluation but not older than n6's own newest by more than
        // peer_wait + 1, is evaluated alone: peer-free fields with evidence, peer-relative fields without peers
        core.onInterval("n6", TestWorld.boundaryMs(g) + 2500, g0 + 4, TestWorld.healthy());
        core.tick(TestWorld.boundaryMs(g) + 3000);
        SlowVerdict alone = sink.verdictFor("n6", g0 + 4, false);
        assertNotNull(alone);
        assertEquals(0, alone.peersUsed);
        assertEquals(0, core.droppedLate());
        // n6 rejoins: after one stamp it is expected again; a stamp older than its newest by more than peer_wait + 1 is dropped as late
        core.onInterval("n6", TestWorld.boundaryMs(g) + 3500, g, TestWorld.healthy());
        core.tick(TestWorld.boundaryMs(g) + 4000);
        assertTrue(core.expected(g + 1).contains("n6"), "a node is expected as soon as it is heard");
        core.onInterval("n6", TestWorld.boundaryMs(g) + 4500, g0 + 5, TestWorld.healthy());       // n6 was evaluated for g0+7 already
        assertEquals(1, core.droppedLate());
        core.onInterval("n2", TestWorld.boundaryMs(g) + 4600, g0 + 6, TestWorld.healthy());       // already evaluated for n2
        assertEquals(2, core.droppedLate());
        core.onInterval("n2", TestWorld.boundaryMs(g) + 4700, g, TestWorld.healthy());            // g already evaluated for n2
        assertEquals(3, core.droppedLate());
        assertEquals(0, core.pendingIntervals());
        // SPEC 3.4: a stamp older than the target's newest by more than peer_wait_intervals + 1 is dropped as late even when nothing was evaluated yet
        TestWorld.Collector s2 = new TestWorld.Collector();
        Core c2 = TestWorld.core(TestWorld.defaults(9.5, 14.0), s2, 9.5, 14.0);
        for (long q = 100; q <= 103; q++) c2.onInterval("n2", TestWorld.arrivalMs(q), q, TestWorld.healthy());   // four pending stamps, newest 103
        c2.onInterval("n2", TestWorld.arrivalMs(103) + 10, 101, TestWorld.healthy());                        // 101 >= 103 - 2: a duplicate, not late
        assertEquals(1, c2.duplicates());
        c2.onInterval("n2", TestWorld.arrivalMs(103) + 20, 100, TestWorld.healthy());                        // 100 < 103 - 2: late
        assertEquals(1, c2.droppedLate());
        assertEquals(4, c2.pendingIntervals());
    }

    @Test
    void stopWindowUntouchedByCapacityPhasesAndDeterministic() {
        TestWorld.Collector a = new TestWorld.Collector(), b = new TestWorld.Collector();
        Core c1 = TestWorld.core(TestWorld.defaults(9.5, 14.0), a, 9.5, 14.0), c2 = TestWorld.core(TestWorld.defaults(9.5, 14.0), b, 9.5, 14.0);
        long g0 = 3000;
        for (Core c : List.of(c1, c2)) {
            for (long g = g0; g < g0 + 12; g++) {
                Map<String, Table> ov = g >= g0 + 6 ? Map.of("n3", TestWorld.row(500, 1.6, 10)) : null;   // n3's CPU cost up 60 % from g0+6
                TestWorld.feedAll(c, g, ov, true);
                for (int s = 0; s < 10; s++) c.onHeartbeat("n3", TestWorld.boundaryMs(g) + s * 1000L + 250);
                TestWorld.tickThrough(c, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1));
            }
        }
        // determinism: identical inputs give identical verdict sequences
        assertEquals(a.slows.size(), b.slows.size());
        for (int i = 0; i < a.slows.size(); i++) {
            assertEquals(a.slows.get(i).target, b.slows.get(i).target);
            assertEquals(a.slows.get(i).g, b.slows.get(i).g);
            assertEquals(a.slows.get(i).phiSlow, b.slows.get(i).phiSlow, 0.0);
            assertEquals(a.slows.get(i).resource, b.slows.get(i).resource);
            assertFalse(a.slows.get(i).partial, "all stamps arrive together: no partial evaluation");
        }
        assertEquals(a.transitions.size(), b.transitions.size());
        assertEquals(0, c1.partialEvaluations());
        // the capacity phases never touch Φ_stop's window: only the 120 heartbeats are in it
        StopWindow w = c1.stopDetector().window("n3");
        assertEquals(120, w.count());
        assertEquals((TestWorld.boundaryMs(g0 + 11) + 9250) * Core.NS_PER_MS, w.tLast(), "the window runs on nanoseconds");
        assertEquals((2000.0 + 119 * 1000.0) / 120 * Core.NS_PER_MS, w.mean(), 0.0);
        // the CPU fault on n3 is detected and attributed to cpu, scope node
        SlowVerdict last = a.lastSlow("n3");
        assertTrue(last.suspected, "n3 suspected after the CPU step");
        assertEquals("cpu", last.resource);
        assertEquals("node", last.scope);
        assertTrue(last.capacity.get("F2") < 0.7, "capacity estimate exp(-e) ~ 1/1.6");
        assertFalse(a.lastSlow("n2").suspected, "a healthy node stays trusted");
        // interval records carry peers_used and the frozen k
        List<Records.IntervalRecord> recs = new ArrayList<>();
        for (Records.IntervalRecord r : a.intervals) if (r.target.equals("n3") && r.field.equals("F2")) recs.add(r);
        assertEquals(12, recs.size());
        assertEquals(5, recs.get(0).peersUsed);
        assertEquals(0, recs.get(0).peersExpected, "nobody is expected for the very first interval");
        assertEquals(6, recs.get(5).peersExpected, "every node expected once heard");
        assertEquals(9.5 / Math.log(10), recs.get(0).k, 1e-12);
        assertEquals(120 * 6, a.samples, "a sample per target per tick");
    }
}
