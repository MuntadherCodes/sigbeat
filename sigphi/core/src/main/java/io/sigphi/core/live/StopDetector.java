package io.sigphi.core.live;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Φ_stop: Cassandra 4.1.9's FailureDetector report()/interpret() over per-target StopWindows (SPEC.md 5.1), with
 * the local-pause guard (max_local_pause, default 5,000 ms: an interpret more than that after the previous one
 * skips the verdict and holds verdicts for that long afterwards), PHI_FACTOR = 1 / ln 10 and the strict
 * inequality against phi_convict_threshold (default 8). Callable from Cassandra's gossip threads: every call is a
 * few arithmetic operations under the window's lock.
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

    /** Cassandra's defaults in milliseconds: window 1,000, initial and max interval 2,000 ms, pause 5,000 ms, threshold 8. */
    public static StopDetector cassandraDefaults(double threshold) { return new StopDetector(1000, 2000, 2000, 5000, threshold); }

    /** FailureDetector.report: a fresh heartbeat of the target observed at {@code nowMs}. */
    public void report(String target, long nowMs) {
        windows.computeIfAbsent(target, k -> new StopWindow(sampleSize, initialValue, maxInterval)).add(nowMs);
    }

    /**
     * FailureDetector.interpret at {@code nowMs}: null when the target has no window yet; otherwise the verdict.
     * The pause guard uses the instance-wide lastInterpret/lastPause, as the original.
     */
    public StopVerdict interpret(String target, long nowMs) {
        StopWindow w = windows.get(target);
        if (w == null || !w.hasArrivals()) return null;
        long now = nowMs;
        if (!started) { lastInterpret = now; started = true; }
        long diff = now - lastInterpret;
        lastInterpret = now;
        if (diff > maxLocalPause) {
            lastPause = now;
            return new StopVerdict(target, nowMs, w.lastReportedPhi() * PHI_FACTOR, false, true);
        }
        if (lastPause != 0L && now - lastPause < maxLocalPause) {
            return new StopVerdict(target, nowMs, w.lastReportedPhi() * PHI_FACTOR, false, true);
        }
        double phi = w.phi(now);
        double scaled = PHI_FACTOR * phi;
        return new StopVerdict(target, nowMs, scaled, scaled > threshold, false);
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
