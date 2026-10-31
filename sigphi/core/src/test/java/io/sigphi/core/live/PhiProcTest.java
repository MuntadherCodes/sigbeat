package io.sigphi.core.live;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import org.junit.jupiter.api.Test;

/** SPEC.md 5.5: φ_proc in the live core — φ_time while the capacity fields are trusted with evidence and the report is fresh. */
class PhiProcTest {

    @Test
    void phiProcRequiresTrustedFieldsAndFreshReport() {
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(TestWorld.defaults(9.5, 14.0), sink, 9.5, 14.0);
        long g0 = 1000;
        // six healthy intervals; n2 heartbeats every second and Cassandra interprets every second
        for (long g = g0; g < g0 + 6; g++) {
            TestWorld.feedAll(core, g, null, false);
            for (int s = 0; s < 10; s++) {
                long t = TestWorld.boundaryMs(g) + s * 1000L;
                core.onHeartbeat("n2", t + 300);
                core.onInterpret("n2", t + 800);
                core.tick(t + 1000);
            }
        }
        long t0 = TestWorld.boundaryMs(g0 + 6);
        core.onHeartbeat("n2", t0 + 300);
        StopVerdict v = core.onInterpret("n2", t0 + 800);
        assertFalse(v.suspected);
        assertTrue(v.phi > 0);
        assertEquals(v.phi, core.phiProc("n2"), 0.0, "fields trusted with evidence, report fresh: phi_proc = phi_time");
        // the heartbeats stop while everything else is healthy: phi_proc follows phi_time while Phi_stop stays T
        StopVerdict late = null;
        for (int s = 1; s <= 14; s++) { late = core.onInterpret("n2", t0 + 800 + s * 1000L); core.tick(t0 + 1000 + s * 1000L); }
        assertFalse(late.suspected);
        assertTrue(late.phi > 1.0);
        assertEquals(late.phi, core.phiProc("n2"), 0.0);
        assertTrue(sink.transitions.stream().anyMatch(tr -> tr.target.equals("n2") && tr.which.equals("proc") && tr.to.equals("S")), "phi_proc crossed proc.k = 3");
        // once Phi_stop is S, phi_proc is 0 (the liveness semantics take over)
        StopVerdict dead = null;
        for (int s = 15; s <= 60; s++) { dead = core.onInterpret("n2", t0 + 800 + s * 1000L); core.tick(t0 + 1000 + s * 1000L); }
        assertTrue(dead.suspected);
        assertEquals(0.0, core.phiProc("n2"), 0.0);
        assertTrue(sink.transitions.stream().anyMatch(tr -> tr.target.equals("n2") && tr.which.equals("stop") && tr.to.equals("S")));
        // a suspected capacity field blocks phi_proc
        TestWorld.Collector sink2 = new TestWorld.Collector();
        Core c2 = TestWorld.core(TestWorld.defaults(9.5, 14.0), sink2, 9.5, 14.0);
        for (long g = g0; g < g0 + 8; g++) {
            Map<String, io.sigphi.core.data.Table> ov = Map.of("n2", TestWorld.row(500, 1.0, 400));   // F11 fault on n2
            TestWorld.feedAll(c2, g, ov, false);
            for (int s = 0; s < 10; s++) {
                long t = TestWorld.boundaryMs(g) + s * 1000L;
                c2.onHeartbeat("n2", t + 300);
                c2.onInterpret("n2", t + 800);
                c2.tick(t + 1000);
            }
        }
        assertTrue(c2.slowSuspected("n2"));
        assertFalse(c2.stopSuspected("n2"));
        assertEquals(0.0, c2.phiProc("n2"), 0.0, "a suspected field means the slowness is a resource's, not the process's");
    }
}
