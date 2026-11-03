package io.sigphi.core.live;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.io.JsonlWriter;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/**
 * Confirmation item 1 (REVIEW-sigphi.md): the trace reader over a killed writer's file — no gzip trailer, and the last
 * line cut mid-way. Every whole line before the cut is applied; the cut line is skipped; nothing throws.
 */
class TraceCutFileTest {
    @Test
    void replayAppliesEveryWholeLineOfACutFile() throws Exception {
        Path dir = Files.createTempDirectory("sigphi-cut");
        long t0 = 1_793_444_400_000L;
        JsonlWriter w = new JsonlWriter(dir, "trace", 60);
        int n = 3000;
        for (int i = 0; i < n; i++) {                       // 3,000 ticks: well past the 64 KB buffer and several sync flushes
            Map<String, Object> m = new LinkedHashMap<>(); m.put("k", "tick"); m.put("t", t0 + i * 1000L);
            w.write(t0 + i * 1000L, m);
            if (i % 500 == 0) { Thread.sleep(1100); }      // let the once-a-second sync flush fire now and then
        }
        w.flush();                                          // the last sync flush before the kill; no close()
        Path part = w.currentFile();
        assertTrue(part.toString().endsWith(".jsonl.gz.part"));
        // the kill: cut the file inside the last deflate block so the last line is incomplete
        long size = Files.size(part);
        try (FileChannel ch = FileChannel.open(part, StandardOpenOption.WRITE)) { ch.truncate(size - 7); }
        List<String> lines = Trace.readLines(part);
        assertTrue(lines.size() >= n - 60 && lines.size() <= n, "most lines survive the cut: " + lines.size());
        int whole = 0;
        for (String l : lines) if (l.endsWith("}")) whole++;
        assertTrue(whole >= lines.size() - 1, "at most the last line is cut: " + (lines.size() - whole));
        TestWorld.Collector sink = new TestWorld.Collector();
        Core core = TestWorld.core(TestWorld.defaults(9.5, 14.0), sink, 9.5, 14.0);
        long applied = Trace.replay(core, List.of(part));
        assertEquals(whole, applied, "every whole line is applied, the cut one skipped");
        assertTrue(applied >= n - 60, "the chunk being decoded at the cut is not lost: " + applied);
        // a recovered file (renamed, still without a trailer) reads the same
        Path done = part.resolveSibling(part.getFileName().toString().replace(".part", ""));
        Files.move(part, done);
        assertEquals(lines, Trace.readLines(done));
    }
}
