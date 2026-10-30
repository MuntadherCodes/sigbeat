package io.sigphi.core.model;

import java.util.Map;
import java.util.TreeMap;

/** ktlib cusum.CountModel: the negative-binomial (or Poisson) log-likelihood ratio CUSUM of a count field. */
public final class CountModel {
    public final double r0, size, h0, h, muMin;
    public final TreeMap<Integer, Double> mu0 = new TreeMap<>();
    public final TreeMap<Integer, Double> weights = new TreeMap<>();

    public CountModel(double r0, double size, Map<Integer, Double> mu0, Map<Integer, Double> weights, double h0, double h, double muMin) {
        this.r0 = r0; this.size = size; this.mu0.putAll(mu0); this.weights.putAll(weights); this.h0 = h0; this.h = h; this.muMin = muMin;
    }

    public static CountModel fromJson(Map<String, Object> d) {
        return new CountModel(ModelFile.numOr(d.get("r0"), 3.0), ModelFile.numOr(d.get("size"), Double.POSITIVE_INFINITY),
            ModelFile.intMap(d.get("mu0")), ModelFile.intMap(d.get("weights")), ModelFile.numOr(d.get("h0"), Double.NaN),
            ModelFile.numOr(d.get("h"), Double.NaN), ModelFile.numOr(d.get("mu_min"), 0.1));
    }

    public boolean poisson() { return Double.isInfinite(size); }

    public double k() { return h / Math.log(10.0); }
}
