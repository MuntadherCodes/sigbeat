package io.sigphi.core.live;

import io.sigphi.core.NormalAccrual;

/**
 * φ_stale (SPEC.md 3.4, S-A2a and S-A2b): evaluated at each heartbeat arrival of the target from the arrival-time
 * age of the newest signature the monitor holds, y = ln(1 + age_ms), with a window of the last N ages (September
 * NormalAccrual conventions: two-pass mean and sample SD, σ floor, level 0 below n_min). The value is held until
 * the next arrival; ticks never re-evaluate it. A value enters the window only when the state was T before the
 * arrival and is T after the evaluation (the pre-and-post gate). Hysteresis: S at φ ≥ k, T again below k − 1.
 * Never re-baselined (S-A3e).
 */
public final class StaleWindow {
    private final NormalAccrual acc;
    private final double k, hysteresis;
    private double phi = Double.NaN;        // absent until the first evaluation
    private boolean suspected = false;
    private long lastArrivalMs = Long.MIN_VALUE;
    private double lastAgeMs = Double.NaN;

    public StaleWindow(int window, double sigmaMin, int nMin, double k, double hysteresis) {
        this.acc = new NormalAccrual(window, sigmaMin, nMin, null);
        this.k = k; this.hysteresis = hysteresis;
    }

    /**
     * A heartbeat of the target arrived at {@code tArrivalMs}; the newest held signature's end boundary is
     * {@code newestBoundaryMs} (Long.MIN_VALUE if none: φ_stale stays absent). Returns true on a state change.
     */
    public boolean onArrival(long tArrivalMs, long newestBoundaryMs) {
        lastArrivalMs = tArrivalMs;
        if (newestBoundaryMs == Long.MIN_VALUE) return false;
        double age = Math.max(0.0, tArrivalMs - newestBoundaryMs);
        lastAgeMs = age;
        double y = Math.log(1.0 + age);
        boolean before = suspected;
        phi = acc.phi(y);
        boolean after = before ? !(phi < k - hysteresis) : (phi >= k);
        suspected = after;
        if (!before && !after) acc.append(y);        // S-A2b: learned only when trusted before and after
        return before != after;
    }

    public double phi() { return phi; }

    public boolean suspected() { return suspected; }

    public boolean absent() { return Double.isNaN(phi); }

    public double k() { return k; }

    public int samples() { return acc.size(); }

    public double lastAgeMs() { return lastAgeMs; }

    public double[] values() { return acc.values(); }

    public void restore(double[] values, double phi, boolean suspected) {
        for (double v : values) acc.append(v);
        this.phi = phi; this.suspected = suspected;
    }
}
