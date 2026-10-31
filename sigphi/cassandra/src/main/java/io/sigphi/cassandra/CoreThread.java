package io.sigphi.cassandra;

import io.sigphi.core.live.Trace;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.LongAdder;
import java.util.function.Consumer;

/**
 * The core thread and its bounded queue (SPEC.md 1.4). Inputs are offered from Cassandra's threads, the agent link,
 * the scraper and the prober as small tasks against the {@link Trace.Recorder} (which writes the trace line and
 * applies the input to the core, in consumption order). When the queue is full the input is dropped and counted by
 * kind ({@code dropped_inputs}); nothing ever waits. A task that throws is counted ({@code core_errors}) and the
 * thread goes on. The queue exists from construction, so inputs arriving before the core is built are kept (up to the
 * capacity) and applied once {@link #start} is called.
 */
public final class CoreThread implements Runnable {
    public interface Task { void run(Trace.Recorder r) throws Exception; }

    private final ArrayBlockingQueue<Task> queue;
    private final Map<String, LongAdder> dropped = new ConcurrentHashMap<>();
    private final LongAdder accepted = new LongAdder(), applied = new LongAdder(), coreErrors = new LongAdder();
    private volatile Trace.Recorder recorder;
    private volatile Thread thread;
    private volatile boolean running = false;
    private volatile Throwable lastError;
    private volatile Runnable afterEach;                 // e.g. the status snapshot after a tick

    public CoreThread(int capacity) { this.queue = new ArrayBlockingQueue<>(Math.max(16, capacity)); }

    /** Offer a task; false (and a count) when the queue is full. Never blocks. */
    public boolean offer(String kind, Task t) {
        if (queue.offer(t)) { accepted.increment(); return true; }
        dropped.computeIfAbsent(kind, k -> new LongAdder()).increment();
        return false;
    }

    public void start(Trace.Recorder r, Runnable afterEachTask) {
        this.recorder = r;
        this.afterEach = afterEachTask;
        this.running = true;
        Thread th = new Thread(this, "sigphi-core");
        th.setDaemon(true);
        this.thread = th;
        th.start();
    }

    public void stop() {
        running = false;
        Thread th = thread;
        if (th != null) th.interrupt();
    }

    @Override public void run() {
        while (running) {
            Task t;
            try {
                t = queue.poll(200, TimeUnit.MILLISECONDS);
            } catch (InterruptedException e) {
                if (!running) return;
                continue;
            }
            if (t == null) continue;
            try {
                t.run(recorder);
                applied.increment();
            } catch (Throwable e) {
                coreErrors.increment();
                lastError = e;
            }
            Runnable a = afterEach;
            if (a != null) { try { a.run(); } catch (Throwable e) { coreErrors.increment(); lastError = e; } }
        }
    }

    public int depth() { return queue.size(); }
    public int capacity() { return queue.size() + queue.remainingCapacity(); }
    public long accepted() { return accepted.sum(); }
    public long applied() { return applied.sum(); }
    public long coreErrors() { return coreErrors.sum(); }
    public Throwable lastError() { return lastError; }
    public boolean alive() { Thread th = thread; return th != null && th.isAlive(); }
    public Trace.Recorder recorder() { return recorder; }

    public long droppedTotal() { long n = 0; for (LongAdder a : dropped.values()) n += a.sum(); return n; }

    public Map<String, Long> droppedByKind() {
        Map<String, Long> m = new TreeMap<>();
        for (Map.Entry<String, LongAdder> e : dropped.entrySet()) m.put(e.getKey(), e.getValue().sum());
        return m;
    }

    /** Drain and apply everything queued on the calling thread (tests, and the shutdown hook). */
    public int drainNow() {
        int n = 0;
        Task t;
        while ((t = queue.poll()) != null) {
            try { t.run(recorder); applied.increment(); n++; } catch (Throwable e) { coreErrors.increment(); lastError = e; }
        }
        return n;
    }
}
