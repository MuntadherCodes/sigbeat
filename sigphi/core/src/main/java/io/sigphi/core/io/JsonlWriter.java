package io.sigphi.core.io;

import io.sigphi.core.Json;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.zip.GZIPOutputStream;

/**
 * A JSONL writer with the collector's rotation (SPEC.md 1.1): hourly files {@code <name>-<UTC start>.jsonl.gz.part},
 * renamed to {@code .jsonl.gz} when closed, where {@code <UTC start>} is the time of the file's first record to the second
 * (as {@code kt_collector._open} names its files) — so every writer lifetime has files of its own and a restart inside the
 * hour, clean or after a kill, never reuses an earlier file's name (review finding 1, 3 November 2026: the first version
 * named files by the hour and a restart truncated and then renamed over the hour's earlier file). Rules: a file is
 * created with {@code CREATE_NEW} (a name collision in the same second gets a {@code -2}, {@code -3} suffix); closing never
 * renames over an existing file; at construction any {@code <name>-*.jsonl.gz.part} left by a dead writer in the
 * directory is recovered to {@code .jsonl.gz} as it stands. With {@code rotateMinutes <= 0} it writes one plain
 * {@code <name>.jsonl}, opened for append (tests, replay outputs, the adapter's oob/echo/overhead files).
 * <p>
 * Lines use the September Json writer (", " and ": " separators). The stream is flushed at most once a second (the gzip
 * stream with a sync flush), so a {@code .part} file is readable up to the last second while the writer lives and at most
 * a second of lines is lost when the JVM is killed (31 October: the first local run's trace stayed a 10-byte gzip header
 * for minutes behind the 64 KB buffer).
 */
public final class JsonlWriter implements AutoCloseable {
    private static final DateTimeFormatter FMT = DateTimeFormatter.ofPattern("yyyyMMdd'T'HHmmss").withZone(ZoneOffset.UTC);
    public static final String PART = ".jsonl.gz.part";
    public static final String DONE = ".jsonl.gz";
    private final Path dir;
    private final String name;
    private final int rotateMinutes;
    private BufferedWriter out;
    private Path current;
    private long currentHour = Long.MIN_VALUE;
    private long lines = 0, dropped = 0, recovered = 0;
    private long lastFlushMs = 0;   // not Long.MIN_VALUE: wall - MIN_VALUE overflows and the flush never fires (the second dry run)
    static final long FLUSH_EVERY_MS = 1000;

    public JsonlWriter(Path dir, String name, int rotateMinutes) {
        this.dir = dir; this.name = name; this.rotateMinutes = rotateMinutes;
        if (rotateMinutes > 0) recovered = recoverParts(dir, name);
    }

    /**
     * Rename every {@code <name>-*.jsonl.gz.part} of {@code dir} (a dead writer's open file) to {@code .jsonl.gz},
     * never over an existing file. Returns the number recovered.
     */
    public static long recoverParts(Path dir, String name) {
        if (!Files.isDirectory(dir)) return 0;
        List<Path> parts = new ArrayList<>();
        try (var ds = Files.newDirectoryStream(dir, name + "-*" + PART)) { for (Path p : ds) parts.add(p); } catch (IOException e) { return 0; }
        long n = 0;
        for (Path p : parts) {
            try { Files.move(p, freeDone(p)); n++; } catch (IOException ignored) { }
        }
        return n;
    }

    /** The {@code .jsonl.gz} name a {@code .part} closes to, suffixed {@code -2}, {@code -3}, … while that name is taken. */
    static Path freeDone(Path part) {
        String fn = part.getFileName().toString();
        String base = fn.endsWith(PART) ? fn.substring(0, fn.length() - PART.length()) : fn;
        Path done = part.resolveSibling(base + DONE);
        for (int i = 2; Files.exists(done); i++) done = part.resolveSibling(base + "-" + i + DONE);
        return done;
    }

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
                out = Files.newBufferedWriter(current, StandardCharsets.UTF_8, StandardOpenOption.CREATE, StandardOpenOption.WRITE, StandardOpenOption.APPEND);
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
        String stamp = FMT.format(Instant.ofEpochMilli(tMs));
        Path p = dir.resolve(name + "-" + stamp + PART);
        for (int i = 2; Files.exists(p) || Files.exists(dir.resolve(p.getFileName().toString().replace(PART, DONE))); i++) p = dir.resolve(name + "-" + stamp + "-" + i + PART);
        current = p;
        out = new BufferedWriter(new OutputStreamWriter(new GZIPOutputStream(Files.newOutputStream(current, StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE), 8192, true), StandardCharsets.UTF_8), 1 << 16);
        currentHour = hour;
    }

    private void closeCurrent() throws IOException {
        if (out == null) return;
        out.close();
        out = null;
        if (current != null && current.toString().endsWith(PART)) {
            Path done = freeDone(current);
            Files.move(current, done);
            current = done;
        }
    }

    public synchronized void flush() throws IOException { if (out != null) out.flush(); }

    @Override public synchronized void close() throws IOException { closeCurrent(); }

    public long lines() { return lines; }

    public long dropped() { return dropped; }

    /** Files of a dead writer recovered at construction. */
    public long recovered() { return recovered; }

    public Path currentFile() { return current; }
}
