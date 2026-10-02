package io.sigphi.cassandra;

import io.sigphi.core.Json;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Append-only JSONL writer with a bounded queue and a single background flusher thread, so that
 * detector threads never block on disk. Lines dropped under back-pressure are counted and reported.
 */
public final class JsonlWriter implements AutoCloseable {
    private final Path path;
    private final BlockingQueue<String> queue = new ArrayBlockingQueue<>(65536);
    private final AtomicLong dropped = new AtomicLong();
    private final AtomicLong written = new AtomicLong();
    private final Thread thread;
    private volatile boolean closed = false;

    public JsonlWriter(Path path) throws IOException {
        this.path = path;
        Files.createDirectories(path.getParent());
        thread = new Thread(this::run, "sigphi-writer-" + path.getFileName());
        thread.setDaemon(true);
        thread.start();
    }

    public void write(Map<String, Object> line) {
        if (!queue.offer(Json.write(line))) dropped.incrementAndGet();
    }

    public long dropped() { return dropped.get(); }
    public long written() { return written.get(); }
    public Path path() { return path; }

    private void run() {
        while (!closed || !queue.isEmpty()) {
            try (BufferedWriter w = Files.newBufferedWriter(path, StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE, StandardOpenOption.APPEND)) {
                while (!closed || !queue.isEmpty()) {
                    String l = queue.poll(1, TimeUnit.SECONDS);
                    if (l == null) { w.flush(); continue; }
                    w.write(l);
                    w.write('\n');
                    written.incrementAndGet();
                    if (queue.isEmpty()) w.flush();
                }
                w.flush();
            } catch (IOException e) {
                System.err.println("[sigphi] writer " + path + ": " + e + " (retrying in 5 s)");
                try { Thread.sleep(5000); } catch (InterruptedException ie) { return; }
            } catch (InterruptedException e) {
                return;
            }
        }
    }

    @Override
    public void close() {
        closed = true;
        try { thread.join(3000); } catch (InterruptedException ignored) { }
    }
}
