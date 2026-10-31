package io.sigphi.core.live;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.data.Table;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** SPEC.md 5.2, 5.3 in the live core: Φ_slow as the OR, the named resource, the scope, report-only fields. */
class SlowAttributionTest {

    private static Core run(TestWorld.Collector sink, Map<String, Table> faultRows, int faultFrom, int n, boolean links) {
        Core core = TestWorld.core(TestWorld.defaults(9.5, 14.0), sink, 9.5, 14.0);
        long g0 = 5000;
        for (long g = g0; g < g0 + n; g++) {
            TestWorld.feedAll(core, g, g >= g0 + faultFrom ? faultRows : null, links);
            TestWorld.tickThrough(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1));
        }
        return core;
    }

    @Test
    void networkFaultNamedNetworkNodeScope() {
        TestWorld.Collector sink = new TestWorld.Collector();
        run(sink, Map.of("n4", TestWorld.row(500, 1.0, 400)), 4, 10, true);
        SlowVerdict v = sink.lastSlow("n4");
        assertTrue(v.suspected);
        assertEquals("network", v.resource);
        assertEquals("node", v.scope);
        assertTrue(v.resourceComponents.get("network") > 0, "the network component is the F11 excess over k");
        assertTrue(v.components.get("F11").suspected);
        assertFalse(v.components.get("F2").suspected);
        assertTrue(v.components.get("F2").inSlowSet && v.components.get("F11").inSlowSet);
        // transitions: the field and the fused state both announced once
        long fieldT = sink.transitions.stream().filter(t -> t.target.equals("n4") && t.which.equals("field:F11") && t.to.equals("S")).count();
        long slowT = sink.transitions.stream().filter(t -> t.target.equals("n4") && t.which.equals("slow") && t.to.equals("S")).count();
        assertEquals(1, fieldT); assertEquals(1, slowT);
        Records.Transition st = sink.transitions.stream().filter(t -> t.target.equals("n4") && t.which.equals("slow")).findFirst().get();
        assertEquals("network", st.resource);
        assertEquals("node", st.scope);
        // a healthy node: trusted, no resource, no scope
        SlowVerdict h = sink.lastSlow("n3");
        assertFalse(h.suspected);
        assertTrue(h.resource == null && h.scope == null);
        assertTrue(h.resourceComponents.isEmpty());
    }

    @Test
    void cpuFaultCapacityAndRecovery() {
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(TestWorld.defaults(9.5, 14.0), sink, 9.5, 14.0);
        long g0 = 5100;
        long onsetG = -1, clearG = -1;
        for (long g = g0; g < g0 + 30; g++) {
            boolean fault = g >= g0 + 3 && g < g0 + 12;
            TestWorld.feedAll(core, g, fault ? Map.of("n5", TestWorld.row(500, 1.6, 10)) : null, false);
            TestWorld.tickThrough(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1));
            if (onsetG < 0 && core.slowSuspected("n5")) onsetG = g;
            if (onsetG > 0 && clearG < 0 && !core.slowSuspected("n5")) clearG = g;
        }
        assertTrue(onsetG >= g0 + 3 && onsetG <= g0 + 6, "F2 trips within a few intervals: " + onsetG);
        assertTrue(clearG > g0 + 12, "the suspicion ends by itself after the fault: " + clearG);
        SlowVerdict at = sink.verdictFor("n5", onsetG, false);
        assertEquals("cpu", at.resource);
        assertEquals("node", at.scope);
        assertEquals(1.0 / 1.6, at.capacity.get("F2"), 0.02, "capacity exp(-e) of the per-unit field");
        long slowS = sink.transitions.stream().filter(t -> t.target.equals("n5") && t.which.equals("slow") && t.to.equals("S")).count();
        long slowT = sink.transitions.stream().filter(t -> t.target.equals("n5") && t.which.equals("slow") && t.to.equals("T")).count();
        assertEquals(1, slowS); assertEquals(1, slowT);
        assertFalse(sink.lastSlow("n5").suspected);
        assertTrue(sink.lastSlow("n5").resource == null);
    }

    @Test
    void linkOnlySuspicionHasLinkScopeAndReportOnlyFieldsStayOut() {
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(TestWorld.defaults(9.5, 14.0), sink, 9.5, 14.0);
        long g0 = 6000;
        for (long g = g0; g < g0 + 12; g++) {
            for (String n : TestWorld.NODES) core.onInterval(n, TestWorld.arrivalMs(g), g, TestWorld.healthy());
            for (String t : TestWorld.NODES) if (!t.equals("n1")) {
                boolean bad = t.equals("n2") && g >= g0 + 4;
                // the link n1>n2 loses segments: LINKR retransmits ×50; LINK (report-only) RTT ×20 as well
                core.onLink(t, TestWorld.arrivalMs(g) + 100, g, bad ? 8.0 : TestWorld.RTT0, bad ? 500 : 10, 10000);
            }
            TestWorld.tickThrough(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1));
        }
        SlowVerdict v = sink.lastSlow("n2");
        assertTrue(v.suspected);
        assertEquals("link", v.scope, "only the monitor's link fields are suspected");
        assertEquals("network", v.resource);
        SlowVerdict.Component link = v.components.get("LINK@n1>n2");
        assertTrue(link.suspected, "LINK's own CUSUM alarms");
        assertFalse(link.inSlowSet, "LINK is report-only: not in Φ_slow");
        assertTrue(v.components.get("LINKR@n1>n2").inSlowSet);
        assertTrue(sink.transitions.stream().anyMatch(t -> t.target.equals("n2") && t.which.equals("field:LINK@n1>n2") && t.to.equals("S")), "LINK's alarm is reported");
        // a report-only field alone never makes Φ_slow S: a node whose only alarm is LINK stays trusted
        TestWorld.Collector s2 = new TestWorld.Collector();
        Core c2 = TestWorld.core(TestWorld.defaults(9.5, 14.0), s2, 9.5, 14.0);
        for (long g = g0; g < g0 + 12; g++) {
            for (String n : TestWorld.NODES) c2.onInterval(n, TestWorld.arrivalMs(g), g, TestWorld.healthy());
            for (String t : TestWorld.NODES) if (!t.equals("n1")) c2.onLink(t, TestWorld.arrivalMs(g) + 100, g, t.equals("n3") && g >= g0 + 4 ? 8.0 : TestWorld.RTT0, 10, 10000);
            TestWorld.tickThrough(c2, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1));
        }
        SlowVerdict v3 = s2.lastSlow("n3");
        assertTrue(v3.components.get("LINK@n1>n3").suspected);
        assertFalse(v3.suspected, "LINK is reported but does not enter Φ_slow");
        assertTrue(v3.phiSlow < v3.components.get("LINK@n1>n3").phi, "Φ_slow is the max over the set's components only");
    }

    @Test
    void onlineOnsetCandidatesAreTheFieldsBelowThresholdBefore() {
        // in the live core every field of the Φ_slow set is T before an onset (Φ_slow is their OR), so none is excluded;
        // the verdict's resource equals the rule applied to its own components
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(TestWorld.defaults(9.5, 14.0), sink, 9.5, 14.0);
        long g0 = 4000;
        for (long g = g0; g < g0 + 10; g++) {
            TestWorld.feedAll(core, g, g >= g0 + 3 ? java.util.Map.of("n5", TestWorld.row(500, 1.6, 400)) : null, false);   // CPU and network faults together
            TestWorld.tickThrough(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1));
        }
        SlowVerdict v = sink.lastSlow("n5");
        assertTrue(v.suspected);
        for (SlowVerdict.Component c : v.components.values()) assertFalse(c.alarmAtOnset);
        java.util.List<Attribution.Candidate> cands = new java.util.ArrayList<>();
        for (SlowVerdict.Component c : v.components.values()) if (c.inSlowSet) cands.add(new Attribution.Candidate(c.field, core.config().resourceOf(c.field), c.peakExcess, c.alarmAtOnset));
        assertEquals(Attribution.name(cands, 1.0).resource, v.resource);
        assertEquals("network", v.resource, "F11's excess (hundreds of phi) dwarfs F2's clipped excess");
    }
}
