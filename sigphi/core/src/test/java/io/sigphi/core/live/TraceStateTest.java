package io.sigphi.core.live;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.io.JsonlWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** SPEC.md 7.6 (live verdicts equal replayed verdicts), the writers' rotation, and the state file. */
class TraceStateTest {

    static List<String> lines(Path p) throws IOException { return Files.readAllLines(p, StandardCharsets.UTF_8); }

    /** A scripted live run through a Recorder: heartbeats, interpret, intervals, links, ticks, a CPU fault, a stop. */
    static void live(Trace.Recorder rec, long g0, int n) {
        Core core = rec.core();
        for (long g = g0; g < g0 + n; g++) {
            for (String node : TestWorld.NODES) {
                boolean fault = node.equals("n4") && g >= g0 + 5;
                rec.onInterval(node, TestWorld.arrivalMs(g), g, fault ? TestWorld.row(500, 1.7, 10) : TestWorld.healthy());
            }
            for (String t : TestWorld.NODES) if (!t.equals("n1")) rec.onLink(t, TestWorld.arrivalMs(g) + 100, g, TestWorld.RTT0, 10, 10000);
            if (g == g0 + 7) rec.onHookSilent(TestWorld.arrivalMs(g) + 1, true);
            if (g == g0 + 8) { rec.onHookSilent(TestWorld.arrivalMs(g) + 1, false); rec.onAgentLink(TestWorld.arrivalMs(g) + 2, false); }
            if (g == g0 + 9) rec.onAgentLink(TestWorld.arrivalMs(g) + 2, true);
            if (g == g0 + 10) rec.onForceConviction("n6", TestWorld.arrivalMs(g) + 3);
            if (g == g0 + 12) rec.onRemove("n6", TestWorld.arrivalMs(g) + 3);
            for (int s = 0; s < 10; s++) {
                long t = TestWorld.boundaryMs(g) + s * 1000L;
                if (g < g0 + 9) rec.onHeartbeat("n5", t + 300, (t + 300) * Core.NS_PER_MS + 123, 1700000000L, g * 10 + s);   // n5's heartbeats stop at g0+9; the ns instant off the ms grid
                rec.onHeartbeat("n2", t + 250);
                rec.tick(t + 1000);
                rec.onInterpret("n5", t + 900);
                rec.onInterpret("n2", t + 950);
            }
        }
    }

    @Test
    void liveEqualsReplayAndAnotherSettingReplays() throws Exception {
        Path dir = Files.createTempDirectory("sigphi-trace");
        CoreConfig cc = TestWorld.defaults(9.5, 14.0);
        cc.baselines = List.of("timeout", "phi-cassandra", "phi-normal");
        // live run
        Path liveDir = dir.resolve("live");
        try (JsonlWriter trace = new JsonlWriter(liveDir, "trace", 0); JsonlWriter events = new JsonlWriter(liveDir, "events", 0)) {
            Core core = new Core(cc, TestWorld.config(), TestWorld.model(9.5, 14.0), "a", "n1", new EventsSink(events, "n1", true));
            live(new Trace.Recorder(core, trace), 10_000, 16);
        }
        List<String> liveEvents = lines(liveDir.resolve("events.jsonl"));
        assertTrue(liveEvents.size() > 500, "events written: " + liveEvents.size());
        for (String w : new String[]{"hook_silent", "agent_down", "remove"}) assertTrue(liveEvents.stream().anyMatch(l -> l.contains("\"which\": \"" + w + "\"")), "the adapter-side inputs reach the events: " + w);
        assertTrue(lines(liveDir.resolve("trace.jsonl")).stream().anyMatch(l -> l.startsWith("{\"k\": \"hb\", ") && l.contains("\"tn\": ")), "hb lines carry tn");
        assertTrue(liveEvents.stream().anyMatch(l -> l.contains("\"which\": \"stop\"") && l.contains("\"to\": \"S\"")), "n5's stopped heartbeats convict in Φ_stop");
        assertTrue(liveEvents.stream().anyMatch(l -> l.contains("\"which\": \"slow\"") && l.contains("\"resource\": \"cpu\"")), "n4's CPU step is attributed");
        assertTrue(liveEvents.stream().anyMatch(l -> l.startsWith("{\"kind\": \"sample\", ") && l.contains("\"peers_used\": 5")), "samples carry peers_used");
        assertTrue(lines(liveDir.resolve("trace.jsonl")).stream().anyMatch(l -> l.startsWith("{\"k\": \"hb\", ") && l.contains("\"gen\": 1700000000")), "heartbeat lines carry generation and version");
        // replay in recorded order with a fresh core: byte-identical events
        Path replayDir = dir.resolve("replay");
        try (JsonlWriter events = new JsonlWriter(replayDir, "events", 0)) {
            Core core = new Core(cc, TestWorld.config(), TestWorld.model(9.5, 14.0), "a", "n1", new EventsSink(events, "n1", true));
            long applied = Trace.replay(core, Trace.traceFiles(liveDir.resolve("trace.jsonl")));
            assertEquals(lines(liveDir.resolve("trace.jsonl")).size(), applied, "every recorded input applied");
        }
        List<String> replayEvents = lines(replayDir.resolve("events.jsonl"));
        assertEquals(liveEvents.size(), replayEvents.size(), "same number of event lines");
        for (int i = 0; i < liveEvents.size(); i++) assertEquals(liveEvents.get(i), replayEvents.get(i), "line " + i);
        // the same trace under the other setting (learning + S-A3 on) replays and produces its own outputs
        Path otherDir = dir.resolve("other");
        CoreConfig other = TestWorld.defaults(9.5, 14.0);
        other.learnEnabled = true; other.learnTauS = 100; other.learnDriftRate = 0.05; other.rebaseEnabled = true; other.tRebaseS = 60; other.rebaseNMin = 3; other.rebaseNBin = 2;
        try (JsonlWriter events = new JsonlWriter(otherDir, "events", 0)) {
            Core core = new Core(other, TestWorld.config(), TestWorld.model(9.5, 14.0), "a", "n1", new EventsSink(events, "n1", true));
            Trace.replay(core, Trace.traceFiles(liveDir.resolve("trace.jsonl")));
            assertTrue(core.rebaselines() >= 1, "the fault is re-baselined under the other setting");
        }
        assertTrue(lines(otherDir.resolve("events.jsonl")).stream().anyMatch(l -> l.contains("\"kind\": \"rebaseline\"")));
    }

    @Test
    void rotationNamesFilesByUtcHourAndGzips() throws Exception {
        Path dir = Files.createTempDirectory("sigphi-rot");
        try (JsonlWriter w = new JsonlWriter(dir, "trace", 60)) {
            Map<String, Object> l1 = new java.util.LinkedHashMap<>(); l1.put("k", "tick"); l1.put("t", 1_793_000_000_000L);
            Map<String, Object> l2 = new java.util.LinkedHashMap<>(); l2.put("k", "tick"); l2.put("t", 1_793_003_600_000L);
            w.write(1_793_000_000_000L, l1);
            w.write(1_793_003_600_000L, l2);                       // one hour later: a second file
            assertTrue(w.currentFile().toString().endsWith(".jsonl.gz.part"), "the open file is .part");
        }
        List<String> names = new java.util.ArrayList<>();
        try (var ds = Files.newDirectoryStream(dir)) { for (Path p : ds) names.add(p.getFileName().toString()); }
        java.util.Collections.sort(names);
        assertEquals(2, names.size());
        assertTrue(names.get(0).matches("trace-\\d{8}T\\d{6}\\.jsonl\\.gz"), names.get(0));
        assertTrue(names.stream().noneMatch(n -> n.endsWith(".part")), "closed files lose the .part suffix");
        try (var in = new java.util.zip.GZIPInputStream(Files.newInputStream(dir.resolve(names.get(0))))) {
            String s = new String(in.readAllBytes(), StandardCharsets.UTF_8);
            assertTrue(s.startsWith("{\"k\": \"tick\", \"t\": "), "Python json.dumps separators: " + s);
        }
    }

    @Test
    void stateFileContinuesIdentically() throws Exception {
        Path dir = Files.createTempDirectory("sigphi-state");
        CoreConfig cc = TestWorld.defaults(9.5, 14.0);
        cc.rebaseEnabled = true; cc.tRebaseS = 120; cc.rebaseNMin = 6; cc.rebaseNBin = 3; cc.learnEnabled = true; cc.learnTauS = 100; cc.learnDriftRate = 0.05;
        // run A: 20 intervals straight
        Path aDir = dir.resolve("a");
        try (JsonlWriter trace = new JsonlWriter(aDir, "trace", 0); JsonlWriter events = new JsonlWriter(aDir, "events", 0)) {
            Core core = new Core(cc, TestWorld.config(), TestWorld.model(9.5, 14.0), "a", "n1", new EventsSink(events, "n1", true));
            live(new Trace.Recorder(core, trace), 20_000, 20);
        }
        // run B: the same trace, saved after the first 10 intervals' lines and restored into a new core for the rest
        List<String> trace = lines(aDir.resolve("trace.jsonl"));
        int cut = 0;
        for (int i = 0; i < trace.size(); i++) if (trace.get(i).startsWith("{\"k\": \"tick\", \"t\": " + TestWorld.boundaryMs(20_000 + 10))) { cut = i + 1; break; }
        assertTrue(cut > 0);
        Path bDir = dir.resolve("b");
        Files.createDirectories(bDir);
        Files.write(bDir.resolve("trace-1.jsonl"), trace.subList(0, cut), StandardCharsets.UTF_8);
        Files.write(bDir.resolve("trace-2.jsonl"), trace.subList(cut, trace.size()), StandardCharsets.UTF_8);
        Path state = bDir.resolve("state.json");
        try (JsonlWriter events = new JsonlWriter(bDir, "events", 0)) {
            Core c1 = new Core(cc, TestWorld.config(), TestWorld.model(9.5, 14.0), "a", "n1", new EventsSink(events, "n1", true));
            Trace.replay(c1, List.of(bDir.resolve("trace-1.jsonl")));
            assertEquals(0, c1.pendingIntervals(), "cut at a quiet point: nothing pending");
            StateFile.save(c1, state);
            Core c2 = new Core(cc, TestWorld.config(), TestWorld.model(9.5, 14.0), "a", "n1", new EventsSink(events, "n1", true));
            StateFile.load(c2, state);
            Trace.replay(c2, List.of(bDir.resolve("trace-2.jsonl")));
        }
        List<String> a = lines(aDir.resolve("events.jsonl")), b = lines(bDir.resolve("events.jsonl"));
        assertEquals(a.size(), b.size(), "the restored core continues with the same number of events");
        for (int i = 0; i < a.size(); i++) assertEquals(a.get(i), b.get(i), "line " + i);
    }

    /** Review findings 2 and 6 in the replay: {@code tn} drives Φ_stop's window and the {@code init} line starts the guard. */
    @Test
    void replayUsesTheMonotonicInstantsAndTheInitLine() throws Exception {
        Path dir = Files.createTempDirectory("sigphi-init");
        CoreConfig cc = TestWorld.defaults(9.5, 14.0);
        String hb = "{\"k\": \"hb\", \"t\": 2000, \"tn\": 2000000000, \"target\": \"n2\"}\n{\"k\": \"hb\", \"t\": 3000, \"tn\": 3000700000, \"target\": \"n2\"}\n";
        String interp = "{\"k\": \"interp\", \"t\": 9000, \"tn\": 9000000000, \"target\": \"n2\"}\n";
        Files.writeString(dir.resolve("a.jsonl"), "{\"k\": \"init\", \"t\": 1000, \"tn\": 1000000000}\n" + hb + interp, StandardCharsets.UTF_8);
        Files.writeString(dir.resolve("b.jsonl"), hb + interp, StandardCharsets.UTF_8);
        TestWorld.Collector a = new TestWorld.Collector(), b = new TestWorld.Collector();
        Core ca = new Core(cc, TestWorld.config(), TestWorld.model(9.5, 14.0), "a", "n1", a);
        Trace.replay(ca, List.of(dir.resolve("a.jsonl")));
        Core cb = new Core(cc, TestWorld.config(), TestWorld.model(9.5, 14.0), "a", "n1", b);
        Trace.replay(cb, List.of(dir.resolve("b.jsonl")));
        assertEquals(3_000_700_000L, ca.stopDetector().window("n2").tLast(), "the window ran on tn");
        assertEquals((2_000_000_000.0 + 1_000_700_000.0) / 2, ca.stopDetector().window("n2").mean(), 0.0);
        assertTrue(a.stops.get(0).pauseGuard, "with the init line 8 s before the first interpret the stock guard trips");
        assertFalse(b.stops.get(0).pauseGuard, "without it the guard starts at the first interpret");
        assertEquals(9000, b.stops.get(0).tMs, "the verdict is labelled with the ms");
        assertEquals(5_999_300_000.0 / ((2_000_000_000.0 + 1_000_700_000.0) / 2), b.stops.get(0).phiRaw, 1e-12);
    }
}
