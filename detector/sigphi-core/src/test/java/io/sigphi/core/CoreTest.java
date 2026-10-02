package io.sigphi.core;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** JUnit wrapper around the dependency-free hand-value checks plus a few replay-schedule checks. */
class CoreTest {

    @Test
    void handValuesAgreeWithPythonReference() {
        assertTrue(SelfTest.run(), "see stdout for the failing check");
    }

    @Test
    void jsonRoundTrip() {
        String line = "{\"kind\": \"hb\", \"t\": 1758560060512, \"monitor\": \"n03\", \"target\": \"n07\", \"hb_ver\": 48812, \"sig\": null, \"x\": [1, 2.5, true]}";
        Map<String, Object> m = Json.parseObject(line);
        assertEquals(1758560060512L, Json.asLong(m.get("t")));
        assertEquals("n07", m.get("target"));
        assertEquals(null, m.get("sig"));
        assertEquals(List.of(1L, 2.5, Boolean.TRUE), m.get("x"));
        assertEquals(m, Json.parseObject(Json.write(m)));
    }

    @Test
    void replayProducesTransitionsAndSamples() throws Exception {
        Path dir = Files.createTempDirectory("sigphi-replay");
        Path mdir = dir.resolve("nodes").resolve("m1");
        Files.createDirectories(mdir);
        StringBuilder sb = new StringBuilder();
        long t0 = 1_700_000_000_000L;
        for (int i = 0; i < 60; i++) {
            long t = t0 + i * 1000L + (i % 3) * 40;
            String sig = Signature.encode(t - 200, new double[]{i < 45 ? 2.0 : 90.0, 0.5, 0, 0, 0, 1.0, 0.2, 0, 0},
                    new long[]{100, 100, 100, 100, 100, 100, 100, 100, 100});
            sb.append("{\"kind\":\"hb\",\"t\":").append(t).append(",\"monitor\":\"m1\",\"target\":\"x\",\"hb_ver\":")
              .append(i).append(",\"sig\":\"").append(sig).append("\",\"sig_ver\":").append(i).append("}\n");
        }
        Files.writeString(mdir.resolve("trace.jsonl"), sb.toString());
        Path out = dir.resolve("replay");
        Replay.replayMonitor(dir, "m1", out, List.of("timeout", "phi-cassandra", "sigphi"), Detectors.defaults(), true);
        List<String> lines = Files.readAllLines(out.resolve("nodes").resolve("m1").resolve("events.jsonl"));
        assertTrue(lines.size() > 100);
        String firstSigphiTransition = lines.stream().filter(l -> l.contains("\"transition\"") && l.contains("sigphi")).findFirst().orElse(null);
        assertNotNull(firstSigphiTransition, "SIG-phi must suspect the cpu jump");
        assertTrue(firstSigphiTransition.contains("\"attribution\": \"cpu\""));
        assertTrue(lines.stream().noneMatch(l -> l.contains("\"transition\"") && l.contains("phi-cassandra")),
                "timing-only phi must stay quiet while heartbeats keep arriving");
    }
}
