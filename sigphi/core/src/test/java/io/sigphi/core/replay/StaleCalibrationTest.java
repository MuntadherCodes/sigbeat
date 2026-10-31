package io.sigphi.core.replay;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.Json;
import io.sigphi.core.io.JsonlWriter;
import io.sigphi.core.live.Core;
import io.sigphi.core.live.CoreConfig;
import io.sigphi.core.live.EventsSink;
import io.sigphi.core.live.StaleBaseline;
import io.sigphi.core.live.TestWorld;
import io.sigphi.core.live.Trace;
import io.sigphi.core.model.ModelFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/**
 * SPEC.md 3.4 (corrected 31 October 2026): the frozen φ_stale baseline is calibrated from the training days' traces,
 * stored in the model's meta.stale, and used by the core in the frozen setting with no learning; a stopped agent
 * (signatures stop, heartbeats continue) is suspected within two minutes at the calibrated k = 3.
 */
class StaleCalibrationTest {

    /** Monitor n1 records n2's intervals 1.5 s after each boundary and n2's heartbeats every second (ages 1.5 … 10.5 s). */
    static void healthyTrace(Trace.Recorder rec, long g0, int n, boolean n2Signatures) {
        for (long g = g0; g < g0 + n; g++) {
            for (String node : TestWorld.NODES) if (n2Signatures || !node.equals("n2")) rec.onInterval(node, TestWorld.arrivalMs(g), g, TestWorld.healthy());
            for (int s = 0; s < 10; s++) {
                long t = TestWorld.boundaryMs(g) + s * 1000L;
                rec.onHeartbeat("n2", t + 1500 + 500);   // half a second after the signatures' arrival instant
                rec.tick(t + 1000);
            }
        }
    }

    @Test
    void calibrationFeedsTheFrozenSettingAndCatchesAStoppedAgent() throws Exception {
        Path dir = Files.createTempDirectory("sigphi-stale");
        // 1. the "training days": a recorded trace of monitor n1
        CoreConfig cc = TestWorld.defaults(9.5, 14.0);
        Path trainDir = dir.resolve("train");
        try (JsonlWriter trace = new JsonlWriter(trainDir, "trace", 0); JsonlWriter events = new JsonlWriter(trainDir, "events", 0)) {
            Core core = new Core(cc, TestWorld.config(), TestWorld.model(9.5, 14.0), "a", "n1", new EventsSink(events, "n1", false));
            healthyTrace(new Trace.Recorder(core, trace), 10_000, 120, true);
            assertTrue(core.staleWindow("n2").absent(), "frozen setting without a baseline: absent");
            assertEquals(5, core.staleNoBaseline());
        }
        Map<String, StaleCalibration.PairAges> ages = StaleCalibration.agesFromTrace("n1", Trace.traceFiles(trainDir), 10);
        assertEquals(List.of("n1>n2"), List.copyOf(ages.keySet()));
        StaleCalibration.PairAges pa = ages.get("n1>n2");
        assertEquals(120 * 10, pa.ages.size(), "every heartbeat (the first signature precedes the first heartbeat)");
        assertEquals(2000.0, pa.ages.stream().mapToDouble(Double::doubleValue).min().orElse(-1), 0.0);
        assertEquals(11_000.0, pa.ages.stream().mapToDouble(Double::doubleValue).max().orElse(-1), 0.0);
        Map<String, Object> cal = StaleCalibration.calibrate(ages, 1.0 / 9.0, 0.1, 1.0, 50.0, 20);
        @SuppressWarnings("unchecked") Map<String, Object> st = (Map<String, Object>) cal.get("stale");
        assertEquals(3.0, ((Number) st.get("k")).doubleValue(), 0.0, "the healthy trace never reaches 3: the floor k = 3");
        assertEquals(0L, ((Number) st.get("allowed_excursions")).longValue(), "20 minutes of one pair: the budget allows none");
        StaleBaseline.Model sm = StaleBaseline.Model.fromJson(st);
        assertNotNull(sm.pooled);
        assertEquals(11_000.0, sm.pooled.ageP999Ms, 0.0);
        // 2. the model carries meta.stale; the core's frozen setting uses it with no learning
        Map<String, Object> modelJson = Json.parseObject(TestWorld.modelJson(9.5, 14.0));
        @SuppressWarnings("unchecked") Map<String, Object> meta = (Map<String, Object>) modelJson.get("meta");
        meta.put("stale", st);
        ModelFile mf = new ModelFile(modelJson);
        CoreConfig frozen = CoreConfig.fromKillTest(TestWorld.config(), mf);
        assertEquals(3.0, frozen.staleK, 0.0, "stale.k from the model");
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = new Core(frozen, TestWorld.config(), mf, "a", "n1", sink);
        Path liveDir = dir.resolve("live");
        try (JsonlWriter trace = new JsonlWriter(liveDir, "trace", 0)) {
            Trace.Recorder rec = new Trace.Recorder(core, trace);
            healthyTrace(rec, 20_000, 30, true);
            assertFalse(core.staleWindow("n2").absent());
            assertFalse(core.staleWindow("n2").suspected());
            assertEquals(0, core.staleWindow("n2").samples(), "no learning in the frozen setting");
            assertNotNull(core.staleWindow("n2").frozenBaseline());
            assertEquals(0, core.staleNoBaseline());
            // n2's agent stops: no more signatures, heartbeats continue
            healthyTrace(rec, 20_030, 30, false);
        }
        assertTrue(core.staleWindow("n2").suspected(), "a stopped agent is suspected");
        var tr = sink.transitions.stream().filter(x -> x.target.equals("n2") && x.which.equals("stale") && x.to.equals("S")).findFirst().orElse(null);
        assertNotNull(tr);
        long stoppedAt = TestWorld.boundaryMs(20_030);                         // the last signature's boundary
        assertTrue(tr.tMs - stoppedAt <= 120_000, "within two minutes at k = 3: " + (tr.tMs - stoppedAt) / 1000.0 + " s");
        assertTrue(sink.transitions.stream().noneMatch(x -> x.target.equals("n2") && x.which.equals("stop")), "heartbeats kept arriving: Φ_stop untouched");
        // 3. the learning setting on the same model: the window learns the sawtooth, never the stopped agent's ages
        CoreConfig learn = CoreConfig.fromKillTest(TestWorld.config(), mf);
        learn.learnEnabled = true;
        TestWorld.Collector sink2 = new TestWorld.Collector();
        Core c2 = new Core(learn, TestWorld.config(), mf, "a", "n1", sink2);
        try (JsonlWriter trace = new JsonlWriter(dir.resolve("learn"), "trace", 0)) {
            Trace.Recorder rec = new Trace.Recorder(c2, trace);
            healthyTrace(rec, 30_000, 30, true);
            int learned = c2.staleWindow("n2").samples();
            assertTrue(learned >= 200, "the window learned the healthy ages: " + learned);
            assertEquals(11_000.0, c2.staleWindow("n2").ageMaxMs(), 0.0, "the cap is the training days' 99.9th-percentile age");
            healthyTrace(rec, 30_030, 30, false);
            assertEquals(learned, c2.staleWindow("n2").samples(), "nothing above the cap was learned");
            assertTrue(c2.staleWindow("n2").notLearnedAboveCap() > 0);
        }
        assertTrue(c2.staleWindow("n2").suspected(), "learning setting: the stopped agent is suspected too");
    }
}
