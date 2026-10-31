package io.sigphi.core.live;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.codec.Signature;
import io.sigphi.core.data.Table;
import io.sigphi.core.io.JsonlWriter;
import io.sigphi.core.replay.Quantities;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

/**
 * The live input path: gossip X1 values (L34 signatures) through the Recorder and {@code Core.onSignature} give the
 * same intervals, verdicts and events as the archive rows fed through {@code onInterval} — exactly, since the test
 * world's quantities are below the exact range of u16h — and the stamp reconstruction recovers g from the arrival time.
 */
class SignatureInputTest {

    @Test
    void signaturesEqualRowsAndStampsRecoverG() throws Exception {
        Path dir = Files.createTempDirectory("sigphi-sig");
        CoreConfig cc = TestWorld.defaults(9.5, 14.0);
        long g0 = 170_000_000L;                                                    // boundaries near 1.7e9 s, as live
        // A: rows
        Path aDir = dir.resolve("rows");
        try (JsonlWriter events = new JsonlWriter(aDir, "events", 0)) {
            Core core = new Core(cc, TestWorld.config(), TestWorld.model(9.5, 14.0), "a", "n1", new EventsSink(events, "n1", true));
            for (long g = g0; g < g0 + 12; g++) {
                for (String n : TestWorld.NODES) core.onInterval(n, TestWorld.arrivalMs(g), g, n.equals("n3") && g >= g0 + 4 ? TestWorld.row(500, 1.6, 10) : TestWorld.healthy());
                TestWorld.tickThrough(core, TestWorld.boundaryMs(g), TestWorld.boundaryMs(g + 1));
            }
            assertTrue(core.slowSuspected("n3"));
        }
        // B: the same intervals as signatures (stamp of the end boundary, dt 10,000 ms, every resource fresh)
        Path bDir = dir.resolve("sigs");
        try (JsonlWriter trace = new JsonlWriter(bDir, "trace", 0); JsonlWriter events = new JsonlWriter(bDir, "events", 0)) {
            Core core = new Core(cc, TestWorld.config(), TestWorld.model(9.5, 14.0), "a", "n1", new EventsSink(events, "n1", true));
            Trace.Recorder rec = new Trace.Recorder(core, trace);
            for (long g = g0; g < g0 + 12; g++) {
                for (String n : TestWorld.NODES) {
                    Table row = n.equals("n3") && g >= g0 + 4 ? TestWorld.row(500, 1.6, 10) : TestWorld.healthy();
                    double[] q = Quantities.fromRaw(row, 0);
                    int stamp = Signature.stampOf(TestWorld.boundaryMs(g) / 1000);
                    rec.onSignature(n, TestWorld.arrivalMs(g), Signature.encodeBase64(stamp, 10_000, new int[]{0, 0, 0, 0}, q));
                }
                for (long t = TestWorld.boundaryMs(g) + 1000; t <= TestWorld.boundaryMs(g + 1); t += 1000) rec.tick(t);
            }
            assertTrue(core.slowSuspected("n3"));
            assertEquals(0, core.droppedLate() + core.duplicates(), "every stamp reconstructed to its own g");
            // a repeated gossip value is a duplicate delivery
            double[] q = Quantities.fromRaw(TestWorld.healthy(), 0);
            rec.onSignature("n2", TestWorld.boundaryMs(g0 + 12) + 1600, Signature.encodeBase64(Signature.stampOf(TestWorld.boundaryMs(g0 + 11) / 1000), 10_000, new int[]{0, 0, 0, 0}, q));
            assertEquals(1, core.droppedLate(), "a stamp of an interval already evaluated is dropped as late");
        }
        List<String> a = Files.readAllLines(aDir.resolve("events.jsonl"), StandardCharsets.UTF_8);
        List<String> b = Files.readAllLines(bDir.resolve("events.jsonl"), StandardCharsets.UTF_8);
        assertEquals(a.size(), b.size(), "same number of events");
        for (int i = 0; i < a.size(); i++) assertEquals(a.get(i), b.get(i), "line " + i);
        assertTrue(a.stream().anyMatch(l -> l.contains("\"which\": \"slow\"") && l.contains("\"resource\": \"cpu\"")));
        // the trace carries the decoded fields and the reconstructed boundary of every signature
        List<String> trace = Files.readAllLines(bDir.resolve("trace.jsonl"), StandardCharsets.UTF_8);
        String sig = trace.stream().filter(l -> l.startsWith("{\"k\": \"sig\", ")).findFirst().get();
        assertTrue(sig.contains("\"B\": " + TestWorld.boundaryMs(g0) / 1000) && sig.contains("\"dt_ms\": 10000") && sig.contains("\"q\": [500.0, 100.0, "), sig);
        // and replaying that trace gives the same events again
        Path cDir = dir.resolve("replay");
        try (JsonlWriter events = new JsonlWriter(cDir, "events", 0)) {
            Core core = new Core(cc, TestWorld.config(), TestWorld.model(9.5, 14.0), "a", "n1", new EventsSink(events, "n1", true));
            Trace.replay(core, List.of(bDir.resolve("trace.jsonl")));
        }
        List<String> c = Files.readAllLines(cDir.resolve("events.jsonl"), StandardCharsets.UTF_8);
        assertEquals(b, c);
    }
}
