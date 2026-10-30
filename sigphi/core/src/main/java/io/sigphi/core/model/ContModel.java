package io.sigphi.core.model;

import java.util.Map;
import java.util.TreeMap;

/** ktlib cusum.ContModel: AR(1) prewhitening, per-bin innovation SD, Huber clip, the frozen thresholds. */
public final class ContModel {
    public final double rho;
    public final TreeMap<Integer, Double> sigmaU = new TreeMap<>();
    public final TreeMap<Integer, Double> weights = new TreeMap<>();
    public final double df, clip, delta0, h0, h, nInnov;
    public final Double knee;

    public ContModel(double rho, Map<Integer, Double> sigmaU, Map<Integer, Double> weights, double df, double clip,
                     double delta0, double h0, double h, Double knee, double nInnov) {
        this.rho = rho; this.sigmaU.putAll(sigmaU); this.weights.putAll(weights); this.df = df; this.clip = clip;
        this.delta0 = delta0; this.h0 = h0; this.h = h; this.knee = knee; this.nInnov = nInnov;
    }

    public static ContModel fromJson(Map<String, Object> d) {
        return new ContModel(ModelFile.num(d.get("rho")), ModelFile.intMap(d.get("sigma_u")), ModelFile.intMap(d.get("weights")),
            ModelFile.numOr(d.get("df"), Double.POSITIVE_INFINITY), ModelFile.numOr(d.get("clip"), 3.0),
            ModelFile.numOr(d.get("delta0"), Math.log(1 / 0.75)), ModelFile.numOr(d.get("h0"), Double.NaN),
            ModelFile.numOr(d.get("h"), Double.NaN), d.get("knee") == null ? null : ModelFile.num(d.get("knee")),
            ModelFile.numOr(d.get("n_innov"), 0));
    }

    /** sigma_u per bin index 0..nBins-1; bins without an estimate take the nearest estimated bin (ties: the lower). */
    public double[] sigmaVec(int nBins) {
        double[] out = new double[nBins];
        java.util.Arrays.fill(out, Double.NaN);
        if (sigmaU.isEmpty()) return out;
        for (int b = 0; b < nBins; b++) {
            int best = -1;
            for (int k : sigmaU.keySet()) {         // ascending keys: the first with the minimum distance is the lower tie
                if (best < 0 || Math.abs(k - b) < Math.abs(best - b)) best = k;
            }
            out[b] = sigmaU.get(best);
        }
        return out;
    }

    /** The φ threshold k = h / ln 10. */
    public double k() { return h / Math.log(10.0); }
}
