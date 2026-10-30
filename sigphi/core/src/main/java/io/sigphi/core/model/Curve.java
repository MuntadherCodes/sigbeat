package io.sigphi.core.model;

import java.util.List;
import java.util.Map;

/**
 * A frozen healthy curve, as ktlib/analysis/curves.py's Curve (SPEC.md 4.1): binned-median knots with isotonic
 * smoothing already applied, a linear covariate (disk latency: ln bytes per I/O), centring offsets per load bin,
 * winsorisation bounds, and the learned range [lo, hi]. Prediction and interpolation follow numpy.interp exactly
 * (slope * (x - xp[j]) + fp[j]; constant beyond the outermost knots).
 */
public final class Curve {
    public final String kind;              // cont | count
    public final double[] centers, values, counts;
    public final double lo, hi, beta, zref;
    public final boolean increasing;
    public final double nbSize, floorRate;
    public final double[] offX, offV;      // centring offsets (cont)
    public final int[] winBins;
    public final double[] winLo, winHi;

    public Curve(String kind, double[] centers, double[] values, double[] counts, double lo, double hi, double beta,
                 double zref, boolean increasing, double nbSize, double floorRate, double[] offX, double[] offV,
                 int[] winBins, double[] winLo, double[] winHi) {
        this.kind = kind; this.centers = centers; this.values = values; this.counts = counts; this.lo = lo; this.hi = hi;
        this.beta = beta; this.zref = zref; this.increasing = increasing; this.nbSize = nbSize; this.floorRate = floorRate;
        this.offX = offX; this.offV = offV; this.winBins = winBins; this.winLo = winLo; this.winHi = winHi;
    }

    /** From the JSON dictionary of Curve.to_dict (non-finite floats are written as the strings "inf"/"nan"). */
    public static Curve fromJson(Map<String, Object> d) {
        return new Curve(ModelFile.str(d.get("kind"), "cont"), ModelFile.arr(d.get("centers")), ModelFile.arr(d.get("values")),
            ModelFile.arr(d.get("counts")), ModelFile.num(d.get("lo")), ModelFile.num(d.get("hi")),
            ModelFile.numOr(d.get("beta"), 0.0), ModelFile.numOr(d.get("zref"), 0.0), ModelFile.bool(d.get("increasing"), true),
            ModelFile.numOr(d.get("nb_size"), Double.POSITIVE_INFINITY), ModelFile.numOr(d.get("floor_rate"), 0.0),
            ModelFile.arr(d.get("off_x")), ModelFile.arr(d.get("off_v")), ModelFile.intArr(d.get("win_bins")),
            ModelFile.arr(d.get("win_lo")), ModelFile.arr(d.get("win_hi")));
    }

    public boolean ok() { return centers.length >= 1; }

    public boolean isCont() { return "cont".equals(kind); }

    /** numpy.interp(x, xp, fp): constant beyond the ends, linear inside. */
    public static double interp(double x, double[] xp, double[] fp) {
        int n = xp.length;
        if (Double.isNaN(x)) return Double.NaN;
        if (x > xp[n - 1]) return fp[n - 1];
        if (x < xp[0]) return fp[0];
        if (x == xp[n - 1]) return fp[n - 1];
        // largest j with xp[j] <= x, j in [0, n-2]
        int lo = 0, hi = n - 1;
        while (hi - lo > 1) {
            int mid = (lo + hi) >>> 1;
            if (xp[mid] <= x) lo = mid; else hi = mid;
        }
        int j = lo;
        double slope = (fp[j + 1] - fp[j]) / (xp[j + 1] - xp[j]);
        double res = slope * (x - xp[j]) + fp[j];
        if (Double.isNaN(res)) {                       // numpy: if we get nan in one direction, try the other
            res = slope * (x - xp[j + 1]) + fp[j + 1];
            if (Double.isNaN(res) && fp[j] == fp[j + 1]) res = fp[j];
        }
        return res;
    }

    public boolean inRange(double lnx) {
        if (!ok()) return false;
        return !Double.isNaN(lnx) && !Double.isInfinite(lnx) && lnx >= lo && lnx <= hi;
    }

    public double base(double lnx) {
        if (centers.length == 0) return Double.NaN;
        return centers.length > 1 ? interp(lnx, centers, values) : values[0];
    }

    public double offset(double lnx) {
        if (offX.length == 0) return 0.0;
        return offX.length > 1 ? interp(lnx, offX, offV) : offV[0];
    }

    /** Curve.predict(lnx, z): NaN outside the learned range. For count curves the rate floored at floor_rate. */
    public double predict(double lnx, double z) {
        double out = base(lnx);
        if (isCont()) {
            if (!Double.isNaN(z) && beta != 0.0) out = out + beta * (z - zref);
            out = out + offset(lnx);
        } else {
            out = Math.max(out, floorRate);
        }
        return inRange(lnx) ? out : Double.NaN;
    }

    /** predict without a covariate (z = None). */
    public double predict(double lnx) {
        double out = base(lnx);
        if (isCont()) out = out + offset(lnx); else out = Math.max(out, floorRate);
        return inRange(lnx) ? out : Double.NaN;
    }

    /**
     * predict with an optional covariate column, as the pandas call predict(lnx, z) with z possibly None: with a z
     * array present, rows whose z is NaN give NaN when beta != 0 (NaN arithmetic), exactly as numpy.
     */
    public double predictWithZ(double lnx, double z, boolean hasZ) {
        double out = base(lnx);
        if (isCont()) {
            if (hasZ && beta != 0.0) out = out + beta * (z - zref);
            out = out + offset(lnx);
        } else {
            out = Math.max(out, floorRate);
        }
        return inRange(lnx) ? out : Double.NaN;
    }

    /** d F / d ln x of the base curve; 0 outside the outermost centres (Curve.slope). */
    public double slope(double lnx) {
        int n = centers.length;
        if (n < 2) return 0.0;
        if (Double.isNaN(lnx) || Double.isInfinite(lnx) || lnx < centers[0] || lnx > centers[n - 1]) return 0.0;
        // searchsorted(c, lnx) side=left: first i with c[i] >= lnx; k = clip(i - 1, 0, n - 2)
        int i = 0;
        while (i < n && centers[i] < lnx) i++;
        int k = Math.min(Math.max(i - 1, 0), n - 2);
        return (values[k + 1] - values[k]) / Math.max(centers[k + 1] - centers[k], 1e-12);
    }

    /** Clip residuals to the training bounds of their load bin (bins without bounds pass through). */
    public double[] winsorise(double[] e, int[] bins) {
        if (!isCont() || winBins.length == 0) return e.clone();
        int nb = 1;
        for (int b : winBins) nb = Math.max(nb, b + 1);
        for (int b : bins) nb = Math.max(nb, b + 1);
        double[] lo = new double[nb], hi = new double[nb];
        java.util.Arrays.fill(lo, Double.NEGATIVE_INFINITY);
        java.util.Arrays.fill(hi, Double.POSITIVE_INFINITY);
        for (int i = 0; i < winBins.length; i++) { lo[winBins[i]] = winLo[i]; hi[winBins[i]] = winHi[i]; }
        double[] out = new double[e.length];
        for (int i = 0; i < e.length; i++) {
            int b = Math.min(Math.max(bins[i], 0), nb - 1);
            out[i] = bins[i] >= 0 ? Math.min(Math.max(e[i], lo[b]), hi[b]) : e[i];
            if (Double.isNaN(e[i])) out[i] = Double.NaN;
        }
        return out;
    }

    static double[] fromList(List<Object> l) {
        double[] v = new double[l.size()];
        for (int i = 0; i < v.length; i++) v[i] = ModelFile.num(l.get(i));
        return v;
    }
}
