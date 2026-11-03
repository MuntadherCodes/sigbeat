package io.sigphi.core.live;

import static org.junit.jupiter.api.Assertions.*;

import io.sigphi.core.codec.Signature;
import io.sigphi.core.replay.Quantities;
import org.junit.jupiter.api.Test;

/**
 * Review finding 4 (REVIEW-sigphi.md): the SPEC's hook_silent transition (1.2), the agent_down line (1.2), the late_source
 * counter (3.4) and the forwarding of Cassandra's remove and forceConviction to the core (1.4 table).
 */
class AdapterInputsTest {

    static long count(TestWorld.Collector s, String target, String which, String to) {
        return s.transitions.stream().filter(t -> t.target.equals(target) && t.which.equals(which) && t.to.equals(to)).count();
    }

    @Test
    void hookSilentAndAgentDownAreEdgeTriggeredTransitionsOfTheMonitor() {
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(TestWorld.defaults(9.5, 14.0), sink, 9.5, 14.0);
        core.onHookSilent(1000, false);
        assertEquals(0, sink.transitions.size(), "no change: nothing announced");
        core.onHookSilent(2000, true); core.onHookSilent(3000, true);
        assertEquals(1, count(sink, "n1", "hook_silent", "S"), "announced once while silent");
        assertEquals(1, core.hookSilentCount());
        core.onHookSilent(4000, false);
        assertEquals(1, count(sink, "n1", "hook_silent", "T"));
        core.onAgentLink(5000, true);
        assertEquals(0, count(sink, "n1", "agent_down", "S"), "connected from the start: no transition");
        core.onAgentLink(6000, false); core.onAgentLink(6500, false);
        assertEquals(1, count(sink, "n1", "agent_down", "S")); assertEquals(1, core.agentDownCount());
        core.onAgentLink(7000, true);
        assertEquals(1, count(sink, "n1", "agent_down", "T"));
        assertTrue(sink.transitions.stream().allMatch(t -> t.target.equals("n1")), "the monitor itself is the target of both");
    }

    @Test
    void lateSourceCountsAnAgeNibbleOfTwoOrMore() {
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(TestWorld.defaults(9.5, 14.0), sink, 9.5, 14.0);
        double[] q = Quantities.fromRaw(TestWorld.healthy(), 0);
        long b = TestWorld.boundaryMs(5000) / 1000;
        core.onSignature("n2", TestWorld.arrivalMs(5000), Signature.decodeBase64(Signature.encodeBase64(Signature.stampOf(b), 10_000, new int[]{0, 1, 0, 1}, q)));
        assertEquals(0, core.lateSource(), "ages 0 and 1 are fresh");
        core.onSignature("n3", TestWorld.arrivalMs(5000), Signature.decodeBase64(Signature.encodeBase64(Signature.stampOf(b), 10_000, new int[]{0, 0, 2, 0}, q)));
        assertEquals(1, core.lateSource(), "a disk age of 2 s counts once for the signature");
        core.onSignature("n4", TestWorld.arrivalMs(5000), Signature.decodeBase64(Signature.encodeBase64(Signature.stampOf(b), 10_000, new int[]{15, 0, 0, 0}, q)));
        assertEquals(1, core.lateSource(), "age 15 is absence, not lateness");
        core.onSignature("n5", TestWorld.arrivalMs(5000), Signature.decodeBase64(Signature.encodeBase64(Signature.stampOf(b), 10_000, new int[]{3, 14, 0, 0}, q)));
        assertEquals(2, core.lateSource());
    }

    @Test
    void removeDropsTheTargetAndForceConvictionFlagsIt() {
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(TestWorld.defaults(9.5, 14.0), sink, 9.5, 14.0);
        long g0 = 6000;
        for (long g = g0; g < g0 + 3; g++) { TestWorld.feedAll(core, g, null, true); TestWorld.tickThrough(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1)); }
        for (int s = 0; s < 5; s++) core.onHeartbeat("n4", TestWorld.boundaryMs(g0 + 3) + s * 1000L);
        assertTrue(core.targets().contains("n4"));
        assertNotNull(core.stopDetector().window("n4"));
        core.onInterval("n4", TestWorld.arrivalMs(g0 + 3), g0 + 3, TestWorld.healthy());      // a pending interval of n4 alone
        assertEquals(1, core.pendingIntervals());
        core.onRemove("n4", TestWorld.boundaryMs(g0 + 3) + 6000);
        assertFalse(core.targets().contains("n4"), "the target is dropped");
        assertNull(core.stopDetector().window("n4"), "and its Φ_stop window");
        assertEquals(0, core.pendingIntervals(), "its pending interval went with it");
        assertEquals(1, count(sink, "n4", "remove", "removed"));
        assertFalse(core.expected(g0 + 4).contains("n4"), "no longer expected for the peer rule");
        // a later stamp starts it afresh
        core.onInterval("n4", TestWorld.arrivalMs(g0 + 4), g0 + 4, TestWorld.healthy());
        assertTrue(core.targets().contains("n4"));
        assertEquals(0, core.fieldStates("n4").get(0).evaluated);
        // forceConviction: Φ_stop's state S at once, announced once
        core.onForceConviction("n3", TestWorld.boundaryMs(g0 + 4));
        assertTrue(core.stopSuspected("n3"));
        assertEquals(1, count(sink, "n3", "stop", "S"));
        core.onForceConviction("n3", TestWorld.boundaryMs(g0 + 4) + 1);
        assertEquals(1, count(sink, "n3", "stop", "S"), "already S: nothing new");
        assertEquals(1, core.removed()); assertEquals(2, core.forced());
    }
}
