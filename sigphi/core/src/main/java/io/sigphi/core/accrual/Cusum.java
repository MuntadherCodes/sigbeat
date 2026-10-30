package io.sigphi.core.accrual;

import io.sigphi.core.model.ContModel;
import io.sigphi.core.model.CountModel;
import java.util.ArrayList;
import java.util.List;

/**
 * The deployed CUSUMs, line by line from killtest/ktlib/analysis/cusum.py (SPEC.md 4.3): AR(1) innovations with the
 * adjacency rule, per-bin σ_u, Huber clip, the continuous and count increments, the path with NaN holds, φ = G / ln 10,
 * and the excursions with hysteresis.
 */
public final class Cusum {
    private Cusum() {}

    public static final double LN10 = Math.log(10.0);

    /** cusum.consecutive: true where interval i and i-1 are both ok and adjacent in time (g differs by 1). */
    public static boolean[] consecutive(double[] g, boolean[] ok) {
        boolean[] prev = new boolean[g.length];
        for (int i = 1; i < g.length; i++) prev[i] = ok[i] && ok[i - 1] && (g[i] - g[i - 1] == 1.0);
        return prev;
    }

    /** cusum.innovations: u_i = e_i - rho e_{i-1} where consecutive, else NaN (ok also requires finite e). */
    public static double[] innovations(double[] e, boolean[] ok, double[] g, double rho) {
        int n = e.length;
        boolean[] okf = new boolean[n];
        for (int i = 0; i < n; i++) okf[i] = ok[i] && finite(e[i]);
        boolean[] pr = consecutive(g, okf);
        double[] u = new double[n];
        java.util.Arrays.fill(u, Double.NaN);
        for (int i = 1; i < n; i++) if (pr[i]) u[i] = e[i] - rho * e[i - 1];
        return u;
    }

    /** cusum.cont_increments: per-interval increments; NaN = no evidence (the CUSUM holds). */
    public static double[] contIncrements(double[] e, int[] bins, boolean[] ok, double[] g, ContModel m, int nBins) {
        int n = e.length;
        boolean[] okk = new boolean[n];
        int maxBin = -1;
        for (int i = 0; i < n; i++) {
            okk[i] = ok[i] && finite(e[i]) && bins[i] >= 0;
            if (bins[i] > maxBin) maxBin = bins[i];
        }
        double[] u = innovations(e, okk, g, m.rho);
        double[] sig = m.sigmaVec(Math.max(nBins, maxBin + 1));
        double[] ell = new double[n];
        for (int i = 0; i < n; i++) {
            int bb = Math.min(Math.max(bins[i], 0), sig.length - 1);
            double s = sig[bb];
            double z = u[i] / s;
            if (z > m.clip) z = m.clip; else if (z < -m.clip) z = -m.clip;     // NaN stays NaN
            double d = (1.0 - m.rho) * m.delta0 / s;
            double v = d * (z - d / 2.0);
            ell[i] = (okk[i] && finite(v)) ? v : Double.NaN;
        }
        return ell;
    }

    /** u / sigma_u(bin), unclipped (cusum.std_innovations). */
    public static double[] stdInnovations(double[] e, int[] bins, boolean[] ok, double[] g, ContModel m, int nBins) {
        int n = e.length;
        boolean[] okk = new boolean[n];
        int maxBin = -1;
        for (int i = 0; i < n; i++) { okk[i] = ok[i] && finite(e[i]) && bins[i] >= 0; if (bins[i] > maxBin) maxBin = bins[i]; }
        double[] u = innovations(e, okk, g, m.rho);
        double[] sig = m.sigmaVec(Math.max(nBins, maxBin + 1));
        double[] out = new double[n];
        for (int i = 0; i < n; i++) out[i] = okk[i] ? u[i] / sig[Math.min(Math.max(bins[i], 0), sig.length - 1)] : Double.NaN;
        return out;
    }

    /** chains.count_increment: A and B of l = A n + B for a rate ratio r0 at healthy mean mu0 (Poisson when size is infinite). */
    public static double[] countIncrement(double mu0, double r0, double size) {
        double mu1 = r0 * mu0;
        if (Double.isInfinite(size)) return new double[]{Math.log(r0), -mu0 * (r0 - 1.0)};
        double a = Math.log(mu1 * (size + mu0) / (mu0 * (size + mu1)));
        double b = size * Math.log((size + mu0) / (size + mu1));
        return new double[]{a, b};
    }

    /** cusum.count_increments: the LLR increments with the healthy mean floored at max(1e-9, mu_min). */
    public static double[] countIncrements(double[] n, double[] mu0, boolean[] ok, CountModel m) {
        int len = n.length;
        double floor = Math.max(1e-9, m.muMin);
        double[] ell = new double[len];
        for (int i = 0; i < len; i++) {
            double mu = Math.max(mu0[i], floor);                              // numpy.maximum(NaN, x) = NaN
            if (Double.isNaN(mu0[i])) mu = Double.NaN;
            boolean okk = ok[i] && finite(n[i]) && finite(mu);
            if (!okk) { ell[i] = Double.NaN; continue; }
            double[] ab = countIncrement(mu, m.r0, m.size);
            double v = ab[0] * n[i] + ab[1];
            ell[i] = finite(v) ? v : Double.NaN;
        }
        return ell;
    }

    /** cusum.cusum_path: G_t = max(0, G_{t-1} + l_t); a NaN increment holds G. */
    public static double[] cusumPath(double[] ell, double g0) {
        double[] out = new double[ell.length];
        double g = g0;
        for (int i = 0; i < ell.length; i++) {
            double x = ell[i];
            if (x == x) {                                 // not NaN
                g = g + x;
                if (g < 0.0) g = 0.0;
            }
            out[i] = g;
        }
        return out;
    }

    public static double[] cusumPath(double[] ell) { return cusumPath(ell, 0.0); }

    /** φ = G / ln 10. */
    public static double[] phi(double[] path) {
        double[] out = new double[path.length];
        for (int i = 0; i < path.length; i++) out[i] = path[i] / LN10;
        return out;
    }

    /** cusum.excursions: indices where an alarm fires at level k (re-armed once φ falls below k - 1). */
    public static int[] excursions(double[] phi, double k) {
        List<Integer> hits = new ArrayList<>();
        boolean armed = true;
        for (int i = 0; i < phi.length; i++) {
            double p = phi[i];
            if (armed && p >= k) { hits.add(i); armed = false; }
            else if (!armed && p < k - 1.0) armed = true;
        }
        int[] out = new int[hits.size()];
        for (int i = 0; i < out.length; i++) out[i] = hits.get(i);
        return out;
    }

    static boolean finite(double d) { return !Double.isNaN(d) && !Double.isInfinite(d); }
}
