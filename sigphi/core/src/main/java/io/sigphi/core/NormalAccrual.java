package io.sigphi.core;

/**
 * Sliding window of the last N values with two-pass mean / sample variance,
 * a sigma floor and an n_min gate (ALGORITHM.md §2). Not thread-safe; callers
 * synchronise per (monitor, target).
 */
public final class NormalAccrual {
    private final int nMax;
    private final double sigmaMin;
    private final int nMin;
    private final double[] buf;
    private int head = 0;   // index of the oldest element
    private int size = 0;
    private boolean dirty = true;
    private double mu = 0.0;
    private double sigma;

    public NormalAccrual(int nMax, double sigmaMin) {
        this(nMax, sigmaMin, 20, null);
    }

    public NormalAccrual(int nMax, double sigmaMin, int nMin, double[] seed) {
        if (nMax < 2) throw new IllegalArgumentException("window must be >= 2");
        this.nMax = nMax;
        this.sigmaMin = sigmaMin;
        this.nMin = nMin;
        this.buf = new double[nMax];
        this.sigma = sigmaMin;
        if (seed != null) for (double v : seed) append(v);
    }

    public int size() { return size; }

    public void append(double y) {
        if (size < nMax) {
            buf[(head + size) % nMax] = y;
            size++;
        } else {
            buf[head] = y;
            head = (head + 1) % nMax;
        }
        dirty = true;
    }

    /** Oldest-first copy of the window (for tests and diagnostics). */
    public double[] values() {
        double[] out = new double[size];
        for (int i = 0; i < size; i++) out[i] = buf[(head + i) % nMax];
        return out;
    }

    private void recompute() {
        if (!dirty) return;
        int n = size;
        double s = 0.0;
        for (int i = 0; i < n; i++) s += buf[(head + i) % nMax];
        double m = s / n;
        double ss = 0.0;
        for (int i = 0; i < n; i++) {
            double d = buf[(head + i) % nMax] - m;
            ss += d * d;
        }
        double var = n > 1 ? ss / (n - 1) : 0.0;
        mu = m;
        sigma = Math.max(Math.sqrt(var), sigmaMin);
        dirty = false;
    }

    public double mean() { recompute(); return mu; }

    public double sigma() { recompute(); return sigma; }

    /** phiFromTail(Q((y - mu) / sigma)), or 0 while fewer than n_min samples are known. */
    public double phi(double yQuery) {
        if (size < nMin) return 0.0;
        recompute();
        double z = (yQuery - mu) / sigma;
        return Numerics.phiFromTail(Numerics.q(z));
    }
}
