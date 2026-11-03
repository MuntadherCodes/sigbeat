package io.sigphi.core.io;

import static org.junit.jupiter.api.Assertions.*;

import java.io.EOFException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.GZIPInputStream;
import org.junit.jupiter.api.Test;

/** SPEC 1.1 rotation: a live {@code .part} file is readable up to the last second (the sync flush), and closing renames it. */
public class JsonlWriterTest {
    /** Reads a gzip file that may lack its end-of-stream marker (a live .part): every byte inflated before the EOF counts. */
    private static List<String> readGz(Path p) throws Exception {
        java.io.ByteArrayOutputStream bytes = new java.io.ByteArrayOutputStream();
        try (GZIPInputStream in = new GZIPInputStream(Files.newInputStream(p))) {
            byte[] buf = new byte[4096];
            int n;
            while ((n = in.read(buf)) > 0) bytes.write(buf, 0, n);
        } catch (EOFException expected) {
            // a .part has no end-of-stream marker yet
        }
        List<String> out = new ArrayList<>();
        for (String l : new String(bytes.toByteArray(), StandardCharsets.UTF_8).split("\n")) if (!l.isEmpty()) out.add(l);
        return out;
    }

    @Test
    public void partIsReadableWhileOpenAndRenamedOnClose() throws Exception {
        Path dir = Files.createTempDirectory("jsonlw");
        long t0 = 1_793_446_800_000L;           // 2026-10-31T11:40:00Z: files are named by their first record's time (the collector's rule), hours rotate
        try (JsonlWriter w = new JsonlWriter(dir, "trace", 60)) {
            Map<String, Object> m = new LinkedHashMap<>(); m.put("k", "hb"); m.put("t", t0); m.put("target", "c2");
            w.write(t0, m);                       // the first write flushes (lastFlush is 0)
            Path part = dir.resolve("trace-20261031T114000.jsonl.gz.part");
            assertTrue(Files.exists(part), "the .part exists");
            assertTrue(Files.size(part) > 10, "more than the 10-byte gzip header is on disk after the first line: " + Files.size(part));
            assertEquals(List.of("{\"k\": \"hb\", \"t\": 1793446800000, \"target\": \"c2\"}"), readGz(part));
            for (int i = 1; i <= 50; i++) { m.put("t", t0 + i); w.write(t0 + i, m); }
            w.flush();
            assertEquals(51, readGz(part).size(), "every line is on disk after an explicit flush");
            assertEquals(51, w.lines());
            // the next hour rotates: the first file is closed and renamed
            m.put("t", t0 + 3_600_000L); w.write(t0 + 3_600_000L, m);
            assertTrue(Files.exists(dir.resolve("trace-20261031T114000.jsonl.gz")), "closed file renamed");
            assertFalse(Files.exists(part));
            assertTrue(Files.exists(dir.resolve("trace-20261031T124000.jsonl.gz.part")));
            // a late record stamped 61 ms before the boundary goes into the current (later) file; the closed hour is untouched
            m.put("t", t0 + 3_600_000L - 61); w.write(t0 + 3_600_000L - 61, m);
            w.flush();
            assertEquals(51, readGz(dir.resolve("trace-20261031T114000.jsonl.gz")).size(), "the closed hour keeps its 51 lines");
            assertEquals(2, readGz(dir.resolve("trace-20261031T124000.jsonl.gz.part")).size(), "the late line is in the current file");
            assertFalse(Files.exists(dir.resolve("trace-20261031T114000.jsonl.gz.part")), "no backward rotation");
        }
        assertTrue(Files.exists(dir.resolve("trace-20261031T124000.jsonl.gz")), "close renames the last file");
        assertEquals(51, readGz(dir.resolve("trace-20261031T114000.jsonl.gz")).size());
        assertEquals(2, readGz(dir.resolve("trace-20261031T124000.jsonl.gz")).size());
    }
}
