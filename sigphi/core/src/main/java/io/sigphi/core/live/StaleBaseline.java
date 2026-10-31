package io.sigphi.core.live;

import io.sigphi.core.Numerics;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * φ_stale's frozen baseline (SPEC.md 3.4, correction of 31 October 2026): the mean and sample SD of y = ln(1 + age_ms)
 * over the arrival-time ages of the training days, with the 99.9th-percentile age (the healthy range's upper edge, the
 * learning setting's cap) and the sample count. Estimated at the freeze and stored in the model's meta.stale, per
 * monitor–target pair with a pooled fallback; the core never learns it in the frozen setting.
 */
public final class StaleBaseline {
    public final double mu, sd, ageP999Ms;
    public final long n;

    public StaleBaseline(double mu, double sd, long n, double ageP999Ms) { this.mu = mu; this.sd = sd; this.n = n; this.ageP999Ms = ageP999Ms; }

    /** phiFromTail(Q((y − μ) / max(σ, σ_min))) for y = ln(1 + age_ms). */
    public double phi(double y, double sigmaMin) {
        double z = (y - mu) / Math.max(sd, sigmaMin);
        return Numerics.phiFromTail(Numerics.q(z));
    }

    /** Two-pass mean and sample SD of ln(1 + age) over the ages (ms), and their 99.9th percentile (nearest-rank). */
    public static StaleBaseline fit(double[] agesMs) {
        int n = agesMs.length;
        if (n == 0) return null;
        double[] y = new double[n];
        for (int i = 0; i < n; i++) y[i] = Math.log(1.0 + Math.max(0.0, agesMs[i]));
        double s = 0.0;
        for (double v : y) s += v;
        double m = s / n;
        double ss = 0.0;
        for (double v : y) ss += (v - m) * (v - m);
        double sd = n > 1 ? Math.sqrt(ss / (n - 1)) : 0.0;
        double[] sorted = agesMs.clone();
        Arrays.sort(sorted);
        int rank = Math.min(n - 1, Math.max(0, (int) Math.ceil(0.999 * n) - 1));
        return new StaleBaseline(m, sd, n, sorted[rank]);
    }

    /** Pool several pairs' baselines by their sample counts (mean of means, pooled within-pair variance, max p999). */
    public static StaleBaseline pool(List<StaleBaseline> parts) {
        long n = 0; double sm = 0.0, p999 = 0.0;
        for (StaleBaseline b : parts) { n += b.n; sm += b.mu * b.n; p999 = Math.max(p999, b.ageP999Ms); }
        if (n == 0) return null;
        double mu = sm / n, ss = 0.0;
        for (StaleBaseline b : parts) ss += (b.n - 1) * b.sd * b.sd + b.n * (b.mu - mu) * (b.mu - mu);
        return new StaleBaseline(mu, n > 1 ? Math.sqrt(ss / (n - 1)) : 0.0, n, p999);
    }

    /**
     * Excursions of a φ series at level k with the hysteresis k − h (the ktlib rule: alarm at φ ≥ k while armed, re-arm
     * below k − h).
     */
    public static int excursions(double[] phi, double k, double hysteresis) {
        int hits = 0; boolean armed = true;
        for (double p : phi) {
            if (armed && p >= k) { hits++; armed = false; }
            else if (!armed && p < k - hysteresis) armed = true;
        }
        return hits;
    }

    /**
     * The §3.4 procedure for stale.k: the smallest k ≥ 3, in steps of 0.1, whose excursion count summed over the
     * pairs' training-day φ series does not exceed floor(budget × pairWeeks). Returns NaN if no k up to kMax does.
     */
    public static double chooseK(List<double[]> phiSeries, double budgetPerPairWeek, double pairWeeks, double hysteresis, double kMax) {
        long allowed = (long) Math.floor(budgetPerPairWeek * pairWeeks + 1e-9);
        for (int i = 30; i <= Math.round(kMax * 10); i++) {
            double k = i / 10.0;
            long c = 0;
            for (double[] s : phiSeries) c += excursions(s, k, hysteresis);
            if (c <= allowed) return k;
        }
        return Double.NaN;
    }

    public Map<String, Object> toJson() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("mu", mu); m.put("sd", sd); m.put("n", n); m.put("age_p999_ms", ageP999Ms);
        return m;
    }

    public static StaleBaseline fromJson(Map<String, Object> m) {
        if (m == null || m.get("mu") == null || m.get("sd") == null) return null;
        return new StaleBaseline(((Number) m.get("mu")).doubleValue(), ((Number) m.get("sd")).doubleValue(),
            m.get("n") == null ? 0 : ((Number) m.get("n")).longValue(), m.get("age_p999_ms") == null ? Double.NaN : ((Number) m.get("age_p999_ms")).doubleValue());
    }

    /** meta.stale of the model: the pooled baseline, the per-pair baselines ("m>t"), the calibrated k and the pooled p999 age. */
    public static final class Model {
        public final StaleBaseline pooled;
        public final Map<String, StaleBaseline> pairs = new LinkedHashMap<>();
        public final double k;

        public Model(StaleBaseline pooled, Map<String, StaleBaseline> pairs, double k) { this.pooled = pooled; if (pairs != null) this.pairs.putAll(pairs); this.k = k; }

        /** The pair's baseline when it has at least nMin samples, else the pooled one (null when neither exists). */
        public StaleBaseline forPair(String monitor, String target, int nMin) {
            StaleBaseline b = pairs.get(monitor + ">" + target);
            return b != null && b.n >= nMin ? b : pooled;
        }

        /** The learning setting's cap: the pair's or the pooled 99.9th-percentile age. */
        public double ageMaxMs(String monitor, String target, int nMin) {
            StaleBaseline b = forPair(monitor, target, nMin);
            return b == null || Double.isNaN(b.ageP999Ms) ? Double.NaN : b.ageP999Ms;
        }

        @SuppressWarnings("unchecked")
        public static Model fromJson(Map<String, Object> m) {
            if (m == null) return null;
            StaleBaseline pooled = StaleBaseline.fromJson((Map<String, Object>) m.get("pooled"));
            Map<String, StaleBaseline> pairs = new LinkedHashMap<>();
            Object pj = m.get("pairs");
            if (pj instanceof Map) for (Map.Entry<String, Object> e : ((Map<String, Object>) pj).entrySet()) {
                StaleBaseline b = StaleBaseline.fromJson((Map<String, Object>) e.getValue());
                if (b != null) pairs.put(e.getKey(), b);
            }
            double k = m.get("k") instanceof Number ? ((Number) m.get("k")).doubleValue() : Double.NaN;
            if (pooled == null && pairs.isEmpty()) return null;
            return new Model(pooled, pairs, k);
        }

        public Map<String, Object> toJson() {
            Map<String, Object> m = new LinkedHashMap<>();
            if (pooled != null) m.put("pooled", pooled.toJson());
            Map<String, Object> pj = new LinkedHashMap<>();
            for (Map.Entry<String, StaleBaseline> e : pairs.entrySet()) pj.put(e.getKey(), e.getValue().toJson());
            m.put("pairs", pj);
            m.put("k", Double.isNaN(k) ? null : k);
            return m;
        }
    }
}
