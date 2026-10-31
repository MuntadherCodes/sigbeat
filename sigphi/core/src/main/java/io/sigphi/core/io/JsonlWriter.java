package io.sigphi.core.io;

import io.sigphi.core.Json;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.Map;
import java.util.zip.GZIPOutputStream;

/**
 * A JSONL writer with the collector's rotation (SPEC.md 1.1): hourly files {@code <name>-<UTC start>.jsonl.gz.part},
 * renamed to {@code .jsonl.gz} when closed. Lines use the September Json writer (", " and ": " separators). With
 * {@code rotateMinutes <= 0} it writes one plain {@code <name>.jsonl} (tests, replay outputs). The stream is flushed at
 * most once a second (the gzip stream with a sync flush), so a {@code .part} file is readable up to the last second while
 * the writer lives and at most a second of lines is lost when the JVM is killed (31 October: the first local run's trace
 * stayed a 10-byte gzip header for minutes behind the 64 KB buffer).
 */
public final class JsonlWriter implements AutoCloseable {
    private static final DateTimeFormatter FMT = DateTimeFormatter.ofPattern("yyyyMMdd'T'HHmmss").withZone(ZoneOffset.UTC);
    private final Path dir;
    private final String name;
    private final int rotateMinutes;
    private BufferedWriter out;
    private Path current;
    private long currentHour = Long.MIN_VALUE;
    private long lines = 0, dropped = 0;
    private long lastFlushMs = 0;   // not Long.MIN_VALUE: wall - MIN_VALUE overflows and the flush never fires (the second dry run)
    static final long FLUSH_EVERY_MS = 1000;

    public JsonlWriter(Path dir, String name, int rotateMinutes) { this.dir = dir; this.name = name; this.rotateMinutes = rotateMinutes; }

    /** Write one line whose record time is {@code tMs} (decides the hourly file). */
    public synchronized void write(long tMs, Map<String, Object> line) {
        try {
            ensureOpen(tMs);
            out.write(Json.write(line));
            out.newLine();
            lines++;
            long wall = System.currentTimeMillis();
            if (wall - lastFlushMs >= FLUSH_EVERY_MS) { out.flush(); lastFlushMs = wall; }
        } catch (IOException e) {
            dropped++;
        }
    }

    private void ensureOpen(long tMs) throws IOException {
        if (rotateMinutes <= 0) {
            if (out == null) {
                Files.createDirectories(dir);
                current = dir.resolve(name + ".jsonl");
                out = Files.newBufferedWriter(current, StandardCharsets.UTF_8);
            }
            return;
        }
        long hour = Math.floorDiv(tMs, rotateMinutes * 60_000L);
        // forward only: a record stamped before the boundary but consumed after it (an hb timed on the gossip thread, written
        // by the core thread after the tick) stays in the current file. As first written the writer rotated back to the
        // earlier hour and the rename on closing replaced that hour's file with the late lines alone (31 October, three
        // nodes' hour-11 traces of the p1 run reduced to 1, 4 and 2 lines).
        if (out != null && hour <= currentHour) return;
        closeCurrent();
        Files.createDirectories(dir);
        String stamp = FMT.format(Instant.ofEpochMilli(hour * rotateMinutes * 60_000L));
        current = dir.resolve(name + "-" + stamp + ".jsonl.gz.part");
        out = new BufferedWriter(new OutputStreamWriter(new GZIPOutputStream(Files.newOutputStream(current), 8192, true), StandardCharsets.UTF_8), 1 << 16);
        currentHour = hour;
    }

    private void closeCurrent() throws IOException {
        if (out == null) return;
        out.close();
        out = null;
        if (current != null && current.toString().endsWith(".part")) {
            Path done = current.resolveSibling(current.getFileName().toString().replaceAll("\\.part$", ""));
            Files.move(current, done, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
            current = done;
        }
    }

    public synchronized void flush() throws IOException { if (out != null) out.flush(); }

    @Override public synchronized void close() throws IOException { closeCurrent(); }

    public long lines() { return lines; }

    public long dropped() { return dropped; }

    public Path currentFile() { return current; }
}
