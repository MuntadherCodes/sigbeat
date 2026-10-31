package io.sigphi.core.live;

import io.sigphi.core.NormalAccrual;

/**
 * φ_stale (SPEC.md 3.4, S-A2a; corrected 31 October 2026): evaluated at each heartbeat arrival of the target from
 * the arrival-time age of the newest signature the monitor holds, y = ln(1 + age_ms); held until the next arrival,
 * ticks never re-evaluate it. Hysteresis: S at φ ≥ k, T again below k − hysteresis. Never re-baselined (S-A3e).
 *
 * <p><b>Frozen setting</b> ({@code learn == false}): the baseline is the model's frozen mean and SD of y
 * ({@link StaleBaseline}), estimated on the training days and never learned online — like every other baseline. With
 * no baseline the component is absent.
 *
 * <p><b>Learning setting</b> ({@code learn == true}): a window of the last N ages (September NormalAccrual
 * conventions: two-pass mean and sample SD, σ floor, the frozen baseline — or level 0 — below n_min samples) that
 * learns a value only when the state was T before the arrival and is T after the evaluation (S-A2b) <b>and</b> the age
 * is within the healthy range, at most {@code ageMaxMs} (the training days' 99.9th-percentile age), so a stopped
 * collector's growing ages are never learned.
 */
public final class StaleWindow {
    private final StaleBaseline frozen;        // null: none (frozen setting → absent; learning setting → level 0 below n_min)
    private final boolean learn;
    private final NormalAccrual acc;
    private final int nMin;
    private final double sigmaMin, ageMaxMs, k, hysteresis;
    private double phi = Double.NaN;           // absent until the first evaluation
    private boolean suspected = false;
    private long lastArrivalMs = Long.MIN_VALUE;
    private double lastAgeMs = Double.NaN;
    private long notLearnedAboveCap = 0;

    public StaleWindow(StaleBaseline frozen, boolean learn, int window, double sigmaMin, int nMin, double ageMaxMs, double k, double hysteresis) {
        this.frozen = frozen; this.learn = learn;
        this.acc = new NormalAccrual(window, sigmaMin, nMin, null);
        this.nMin = nMin; this.sigmaMin = sigmaMin; this.ageMaxMs = ageMaxMs; this.k = k; this.hysteresis = hysteresis;
    }

    /** The frozen setting with the given baseline (null: absent). */
    public static StaleWindow frozen(StaleBaseline b, double sigmaMin, double k, double hysteresis) {
        return new StaleWindow(b, false, 2, sigmaMin, 1, Double.NaN, k, hysteresis);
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
        if (!learn) {
            if (frozen == null) return false;                       // no frozen baseline: absent, nothing to evaluate
            phi = frozen.phi(y, sigmaMin);
        } else if (acc.size() >= nMin) {
            phi = acc.phi(y);
        } else {
            phi = frozen != null ? frozen.phi(y, sigmaMin) : 0.0;
        }
        boolean after = before ? !(phi < k - hysteresis) : (phi >= k);
        suspected = after;
        if (learn && !before && !after) {                           // S-A2b: learned only when trusted before and after ...
            if (Double.isNaN(ageMaxMs) || age <= ageMaxMs) acc.append(y);   // ... and only ages within the healthy range
            else notLearnedAboveCap++;
        }
        return before != after;
    }

    public double phi() { return phi; }

    public boolean suspected() { return suspected; }

    public boolean absent() { return Double.isNaN(phi); }

    public double k() { return k; }

    public boolean learning() { return learn; }

    public StaleBaseline frozenBaseline() { return frozen; }

    public double ageMaxMs() { return ageMaxMs; }

    public int samples() { return acc.size(); }

    public long notLearnedAboveCap() { return notLearnedAboveCap; }

    public double lastAgeMs() { return lastAgeMs; }

    public double[] values() { return acc.values(); }

    public void restore(double[] values, double phi, boolean suspected) {
        for (double v : values) acc.append(v);
        this.phi = phi; this.suspected = suspected;
    }
}
