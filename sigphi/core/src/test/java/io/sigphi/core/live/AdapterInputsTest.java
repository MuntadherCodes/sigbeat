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
    void removeResetsTheStopWindowOnlyAndForceConvictionHoldsUntilTheNextHeartbeat() {
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(TestWorld.defaults(9.5, 14.0), sink, 9.5, 14.0);
        long g0 = 6000;
        for (long g = g0; g < g0 + 3; g++) { TestWorld.feedAll(core, g, null, true); TestWorld.tickThrough(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1)); }
        for (int s = 0; s < 5; s++) { core.onHeartbeat("n4", TestWorld.boundaryMs(g0 + 3) + s * 1000L); core.onInterpret("n4", TestWorld.boundaryMs(g0 + 3) + s * 1000L + 200); }
        assertNotNull(core.stopDetector().window("n4"));
        long evaluated = core.fieldStates("n4").get(0).evaluated;
        core.onInterval("n4", TestWorld.arrivalMs(g0 + 3), g0 + 3, TestWorld.healthy());      // a pending interval of n4
        // Cassandra's remove(ep) on the peer's restart (a new generation): the arrival window goes, nothing else
        core.onRemove("n4", TestWorld.boundaryMs(g0 + 3) + 6000);
        assertNull(core.stopDetector().window("n4"), "the Φ_stop window is dropped, as the stock detector's arrivalSamples.remove");
        assertTrue(core.targets().contains("n4"), "the target and its capacity state stay");
        assertEquals(1, core.pendingIntervals(), "its pending interval stays");
        assertEquals(evaluated, core.fieldStates("n4").get(0).evaluated);
        assertEquals(1, count(sink, "n4", "remove", "removed"));
        assertNull(core.onInterpret("n4", TestWorld.boundaryMs(g0 + 3) + 6500), "no window: no verdict until the next heartbeat");
        core.onHeartbeat("n4", TestWorld.boundaryMs(g0 + 3) + 7000);
        assertEquals(1, core.stopDetector().window("n4").count(), "the window starts afresh with the seed");
        // forceConviction (the Gossiper's markAsShutdown): Φ_stop S at once, held through later interprets, cleared by the next heartbeat
        for (int s = 0; s < 5; s++) { core.onHeartbeat("n3", TestWorld.boundaryMs(g0 + 4) + s * 1000L); core.onInterpret("n3", TestWorld.boundaryMs(g0 + 4) + s * 1000L + 200); }
        assertFalse(core.stopSuspected("n3"));
        core.onForceConviction("n3", TestWorld.boundaryMs(g0 + 4) + 5000);
        assertTrue(core.stopSuspected("n3"));
        assertEquals(1, count(sink, "n3", "stop", "S"));
        core.onInterpret("n3", TestWorld.boundaryMs(g0 + 4) + 5200);                            // φ is tiny, the flag holds
        assertTrue(core.stopSuspected("n3"), "held until the next heartbeat, as isAlive after markAsShutdown");
        assertEquals(0, count(sink, "n3", "stop", "T"));
        core.onForceConviction("n3", TestWorld.boundaryMs(g0 + 4) + 5300);
        assertEquals(1, count(sink, "n3", "stop", "S"), "already S: nothing new");
        core.onHeartbeat("n3", TestWorld.boundaryMs(g0 + 4) + 6000);
        core.onInterpret("n3", TestWorld.boundaryMs(g0 + 4) + 6200);
        assertFalse(core.stopSuspected("n3"), "the next heartbeat and interpret bring it back to T");
        assertEquals(1, count(sink, "n3", "stop", "T"));
        assertEquals(1, core.removed()); assertEquals(2, core.forced());
    }
}
