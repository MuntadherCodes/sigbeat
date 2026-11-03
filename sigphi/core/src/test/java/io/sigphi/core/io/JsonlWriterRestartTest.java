package io.sigphi.core.io;

import static org.junit.jupiter.api.Assertions.*;

import java.io.EOFException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.GZIPInputStream;
import org.junit.jupiter.api.Test;

/**
 * Review finding 1 (REVIEW-sigphi.md): a second writer lifetime inside the same UTC hour — a clean restart or a kill -9
 * and restart — must not truncate or rename over the first lifetime's file. A reader of every file of the directory in
 * name order sees every line of every run in order; at most the last second before a kill may be missing.
 */
class JsonlWriterRestartTest {
    static final long T0 = 1_793_444_400_000L;   // 2026-10-31T11:00:00Z

    static List<String> readGz(Path p) throws Exception {
        java.io.ByteArrayOutputStream b = new java.io.ByteArrayOutputStream();
        try (GZIPInputStream in = new GZIPInputStream(Files.newInputStream(p))) { in.transferTo(b); } catch (EOFException expected) { }
        List<String> out = new ArrayList<>();
        for (String l : new String(b.toByteArray(), StandardCharsets.UTF_8).split("\n")) if (!l.isEmpty()) out.add(l);
        return out;
    }

    static Map<String, Object> line(long t, int i) { Map<String, Object> m = new LinkedHashMap<>(); m.put("k", "tick"); m.put("t", t); m.put("i", i); return m; }

    /** Every line of every closed or recovered file of the directory, files in name order. */
    static List<String> allLines(Path dir) throws Exception {
        List<Path> files = new ArrayList<>();
        try (var ds = Files.newDirectoryStream(dir)) { for (Path p : ds) files.add(p); }
        Collections.sort(files);
        List<String> out = new ArrayList<>();
        for (Path p : files) out.addAll(readGz(p));
        return out;
    }

    @Test
    void cleanRestartInsideTheHourKeepsEveryLine() throws Exception {
        Path dir = Files.createTempDirectory("jsonlw-restart");
        try (JsonlWriter w = new JsonlWriter(dir, "trace", 60)) { for (int i = 0; i < 600; i++) w.write(T0 + i * 1000L, line(T0 + i * 1000L, i)); }
        try (JsonlWriter w = new JsonlWriter(dir, "trace", 60)) { for (int i = 0; i < 5; i++) w.write(T0 + 900_000L + i * 1000L, line(T0 + 900_000L + i * 1000L, 100_000 + i)); }
        List<String> all = allLines(dir);
        assertEquals(605, all.size(), "every line of both runs is on disk: " + all.size());
        for (int i = 0; i < 600; i++) assertTrue(all.get(i).contains("\"i\": " + i + "}"), "run 1 line " + i + " in order");
        for (int i = 0; i < 5; i++) assertTrue(all.get(600 + i).contains("\"i\": " + (100_000 + i) + "}"), "run 2 line " + i + " after run 1");
        try (var ds = Files.newDirectoryStream(dir)) { for (Path p : ds) assertFalse(p.toString().endsWith(".part"), "no .part after both closes: " + p); }
    }

    @Test
    void killAndRestartInsideTheHourKeepsEveryFlushedLine() throws Exception {
        Path dir = Files.createTempDirectory("jsonlw-kill");
        JsonlWriter w1 = new JsonlWriter(dir, "trace", 60);
        for (int i = 0; i < 600; i++) w1.write(T0 + i * 1000L, line(T0 + i * 1000L, i));
        w1.flush();                                        // the sync flush of the last second; the JVM dies here without close()
        // the next JVM: its writer recovers the dead run's .part at construction and never reuses its name
        try (JsonlWriter w2 = new JsonlWriter(dir, "trace", 60)) { for (int i = 0; i < 5; i++) w2.write(T0 + 900_000L + i * 1000L, line(T0 + 900_000L + i * 1000L, 100_000 + i)); }
        List<String> all = allLines(dir);
        assertEquals(605, all.size(), "every flushed line of the killed run and every line of the new run: " + all.size());
        assertTrue(all.get(0).contains("\"i\": 0}") && all.get(599).contains("\"i\": 599}") && all.get(600).contains("\"i\": 100000}"));
        try (var ds = Files.newDirectoryStream(dir)) { for (Path p : ds) assertFalse(p.toString().endsWith(".part"), "the dead run's .part was recovered: " + p); }
    }

    @Test
    void plainFileAppendsAcrossRestarts() throws Exception {
        Path dir = Files.createTempDirectory("jsonlw-plain");
        try (JsonlWriter w = new JsonlWriter(dir, "overhead", 0)) { for (int i = 0; i < 3; i++) w.write(T0 + i, line(T0 + i, i)); }
        try (JsonlWriter w = new JsonlWriter(dir, "overhead", 0)) { for (int i = 3; i < 5; i++) w.write(T0 + i, line(T0 + i, i)); }
        List<String> lines = Files.readAllLines(dir.resolve("overhead.jsonl"));
        assertEquals(5, lines.size(), "a plain file is appended to, never truncated");
        assertTrue(lines.get(4).contains("\"i\": 4}"));
    }

    @Test
    void twoWritersOpeningInTheSameSecondGetDistinctFiles() throws Exception {
        Path dir = Files.createTempDirectory("jsonlw-same-second");
        try (JsonlWriter w = new JsonlWriter(dir, "trace", 60)) { w.write(T0, line(T0, 1)); }
        try (JsonlWriter w = new JsonlWriter(dir, "trace", 60)) { w.write(T0, line(T0, 2)); }
        assertEquals(2, allLines(dir).size());
        List<String> names = new ArrayList<>();
        try (var ds = Files.newDirectoryStream(dir)) { for (Path p : ds) names.add(p.getFileName().toString()); }
        Collections.sort(names);
        assertEquals(2, names.size(), "two files, neither replaced: " + names);
    }
}
