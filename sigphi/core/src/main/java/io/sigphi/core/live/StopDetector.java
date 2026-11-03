package io.sigphi.core.live;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Φ_stop: Cassandra 4.1.9's FailureDetector report()/interpret() over per-target StopWindows (SPEC.md 5.1), with
 * the local-pause guard (max_local_pause, default 5,000 ms: an interpret more than that after the previous one
 * skips the verdict and holds verdicts for that long afterwards), PHI_FACTOR = 1 / ln 10 and the strict
 * inequality against phi_convict_threshold (default 8). Time units are the caller's: the core and the adapter run it
 * on Cassandra's monotonic nanosecond clock with the constants in ns (review finding 2); the ms helpers serve the tests.
 * Callable from Cassandra's gossip threads: every call is a few arithmetic operations under the window's lock.
 */
public final class StopDetector {
    public static final double PHI_FACTOR = 1.0 / Math.log(10.0);

    private final Map<String, StopWindow> windows = new ConcurrentHashMap<>();
    private final int sampleSize;
    private final long initialValue, maxInterval, maxLocalPause;
    private volatile double threshold;
    private volatile long lastInterpret;
    private volatile long lastPause = 0L;
    private volatile boolean started = false;

    public StopDetector(int sampleSize, long initialValue, long maxInterval, long maxLocalPause, double threshold) {
        this.sampleSize = sampleSize; this.initialValue = initialValue; this.maxInterval = maxInterval;
        this.maxLocalPause = maxLocalPause; this.threshold = threshold;
    }

    /**
     * As the stock detector: {@code lastInterpret} starts at the construction instant ({@code FailureDetector.java:60},
     * {@code private long lastInterpret = preciseTime.now()}), so a first interpret more than {@code maxLocalPause} after
     * construction trips the local-pause guard (review finding 6). The five-argument constructor leaves the guard to
     * start at the first interpret (tests and replays of traces without an {@code init} line).
     */
    public StopDetector(int sampleSize, long initialValue, long maxInterval, long maxLocalPause, double threshold, long constructedAt) {
        this(sampleSize, initialValue, maxInterval, maxLocalPause, threshold);
        initGuard(constructedAt);
    }

    /** Start the guard at {@code constructedAt} (the stock construction instant; the trace's {@code init} line). */
    public void initGuard(long constructedAt) { this.lastInterpret = constructedAt; this.lastPause = 0L; this.started = true; }

    /** Cassandra's defaults in milliseconds: window 1,000, initial and max interval 2,000 ms, pause 5,000 ms, threshold 8. */
    public static StopDetector cassandraDefaults(double threshold) { return new StopDetector(1000, 2000, 2000, 5000, threshold); }

    /** FailureDetector.report: a fresh heartbeat of the target observed at {@code now} (the window's units). */
    public void report(String target, long now) {
        windows.computeIfAbsent(target, k -> new StopWindow(sampleSize, initialValue, maxInterval)).add(now);
    }

    /**
     * FailureDetector.interpret at {@code nowMs}: null when the target has no window yet; otherwise the verdict.
     * The pause guard uses the instance-wide lastInterpret/lastPause, as the original.
     */
    public StopVerdict interpret(String target, long now) { return interpret(target, now, now); }

    /**
     * {@code now} in the window's units (the adapter: monotonic ns), {@code labelMs} the wall-clock label the verdict
     * carries for the logs.
     */
    public StopVerdict interpret(String target, long now, long labelMs) {
        StopWindow w = windows.get(target);
        if (w == null || !w.hasArrivals()) return null;
        if (!started) { lastInterpret = now; started = true; }
        long diff = now - lastInterpret;
        lastInterpret = now;
        if (diff > maxLocalPause) {
            lastPause = now;
            return new StopVerdict(target, labelMs, w.lastReportedPhi() * PHI_FACTOR, w.lastReportedPhi(), false, true);
        }
        if (lastPause != 0L && now - lastPause < maxLocalPause) {
            return new StopVerdict(target, labelMs, w.lastReportedPhi() * PHI_FACTOR, w.lastReportedPhi(), false, true);
        }
        double phi = w.phi(now);
        double scaled = PHI_FACTOR * phi;
        return new StopVerdict(target, labelMs, scaled, phi, scaled > threshold, false);
    }

    /** The current φ_time without touching the pause guard (for samples and φ_proc). */
    public double phiNow(String target, long nowMs) {
        StopWindow w = windows.get(target);
        if (w == null || !w.hasArrivals()) return Double.NaN;
        return PHI_FACTOR * w.phi(nowMs);
    }

    public void remove(String target) { windows.remove(target); }

    public StopWindow window(String target) { return windows.get(target); }

    public Map<String, StopWindow> windows() { return windows; }

    public double threshold() { return threshold; }

    /** FailureDetectorMBean.setPhiConvictThreshold: the adapter forwards a JMX change to its synchronous detector. */
    public void setThreshold(double t) { this.threshold = t; }

    /** Restore the guard's instants (state file). */
    public void restoreGuard(long lastInterpret, long lastPause, boolean started) {
        this.lastInterpret = lastInterpret; this.lastPause = lastPause; this.started = started;
    }

    public long lastInterpret() { return lastInterpret; }

    public long lastPause() { return lastPause; }

    public boolean started() { return started; }

    public StopWindow newWindow(String target) { return windows.computeIfAbsent(target, k -> new StopWindow(sampleSize, initialValue, maxInterval)); }
}
