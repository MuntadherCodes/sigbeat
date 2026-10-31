package io.sigphi.core.replay;

import io.sigphi.core.Json;
import io.sigphi.core.codec.Signature;
import io.sigphi.core.live.StaleBaseline;
import io.sigphi.core.live.Trace;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.GZIPInputStream;

/**
 * calibrate-stale (SPEC.md 3.4, the freeze's φ_stale step): from the adapters' traces of the training days — one
 * trace directory per monitor — reconstruct every monitor–target pair's arrival-time ages exactly as the core does (the
 * newest held signature's end boundary at each heartbeat arrival; sig lines, or row lines of a replay-raw trace), fit the frozen baseline per pair and pooled, and
 * choose stale.k by the budget procedure. Writes {"stale": {pooled, pairs, k, …}} for the model's meta.
 *
 * <pre>calibrate-stale --trace MONITOR=DIR[,MONITOR=DIR...] --out stale.json [--budget 0.1111] [--sigma-min 0.1]
 *                 [--hysteresis 1.0] [--k-max 50] [--interval-s 10]</pre>
 */
public final class StaleCalibration {
    private StaleCalibration() {}

    /** One pair's reconstructed arrival ages (ms) and the first and last arrival instant. */
    public static final class PairAges {
        public final List<Double> ages = new ArrayList<>();
        public long firstMs = Long.MAX_VALUE, lastMs = Long.MIN_VALUE;
    }

    /** Ages per "monitor>target" from one monitor's trace files (hb and sig lines; everything else ignored). */
    public static Map<String, PairAges> agesFromTrace(String monitor, List<Path> files, int intervalS) throws IOException {
        Map<String, PairAges> out = new LinkedHashMap<>();
        Map<String, Long> newestBoundaryMs = new LinkedHashMap<>();
        for (Path p : files) {
            boolean gz = p.toString().endsWith(".gz") || p.toString().endsWith(".gz.part");
            try (BufferedReader r = new BufferedReader(new InputStreamReader(gz ? new GZIPInputStream(Files.newInputStream(p)) : Files.newInputStream(p), StandardCharsets.UTF_8))) {
                String line;
                while ((line = r.readLine()) != null) {
                    line = line.trim();
                    if (line.isEmpty()) continue;
                    Map<String, Object> m = Json.parseObject(line);
                    String k = String.valueOf(m.get("k"));
                    if (!k.equals("hb") && !k.equals("sig") && !k.equals("row")) continue;
                    long t = Json.asLong(m.get("t"));
                    String target = Json.asString(m.get("target"));
                    if (target == null || target.equals(monitor)) continue;
                    if (k.equals("sig") || k.equals("row")) {
                        long b;
                        if (k.equals("sig")) {
                            Signature s = Signature.decodeBase64(Json.asString(m.get("b64")));
                            if (s == null) continue;
                            b = Signature.boundaryFromStamp(s.stamp, t / 1000) * 1000L;
                        } else b = (Json.asLong(m.get("g")) + 1) * intervalS * 1000L;       // replay-raw's row lines: the interval's end boundary
                        Long cur = newestBoundaryMs.get(target);
                        if (cur == null || b > cur) newestBoundaryMs.put(target, b);
                    } else {
                        Long b = newestBoundaryMs.get(target);
                        if (b == null) continue;                              // no signature yet: φ_stale absent, nothing to learn
                        PairAges pa = out.computeIfAbsent(monitor + ">" + target, x -> new PairAges());
                        pa.ages.add((double) Math.max(0L, t - b));
                        pa.firstMs = Math.min(pa.firstMs, t); pa.lastMs = Math.max(pa.lastMs, t);
                    }
                }
            }
        }
        return out;
    }

    /** The calibration from the pairs' ages: per-pair and pooled baselines, φ series under the frozen baselines, k. */
    public static Map<String, Object> calibrate(Map<String, PairAges> pairs, double budgetPerPairWeek, double sigmaMin, double hysteresis, double kMax, int nMin) {
        Map<String, StaleBaseline> fits = new LinkedHashMap<>();
        List<StaleBaseline> parts = new ArrayList<>();
        for (Map.Entry<String, PairAges> e : pairs.entrySet()) {
            double[] a = e.getValue().ages.stream().mapToDouble(Double::doubleValue).toArray();
            StaleBaseline b = StaleBaseline.fit(a);
            if (b != null) { fits.put(e.getKey(), b); parts.add(b); }
        }
        StaleBaseline pooled = StaleBaseline.pool(parts);
        StaleBaseline.Model model = new StaleBaseline.Model(pooled, fits, Double.NaN);
        // the φ series of every pair under the baseline the core would use for it (in-sample on the training days)
        List<double[]> series = new ArrayList<>();
        double pairWeeks = 0.0;
        for (Map.Entry<String, PairAges> e : pairs.entrySet()) {
            String[] mt = e.getKey().split(">", 2);
            StaleBaseline b = model.forPair(mt[0], mt[1], nMin);
            if (b == null) continue;
            PairAges pa = e.getValue();
            double[] phi = new double[pa.ages.size()];
            for (int i = 0; i < phi.length; i++) phi[i] = b.phi(Math.log(1.0 + pa.ages.get(i)), sigmaMin);
            series.add(phi);
            if (pa.lastMs > pa.firstMs) pairWeeks += (pa.lastMs - pa.firstMs) / (7.0 * 24 * 3600 * 1000);
        }
        double k = StaleBaseline.chooseK(series, budgetPerPairWeek, pairWeeks, hysteresis, kMax);
        long excursionsAtK = 0;
        if (!Double.isNaN(k)) for (double[] s : series) excursionsAtK += StaleBaseline.excursions(s, k, hysteresis);
        Map<String, Object> stale = new StaleBaseline.Model(pooled, fits, k).toJson();
        stale.put("budget_per_pair_week", budgetPerPairWeek);
        stale.put("pair_weeks", pairWeeks);
        stale.put("allowed_excursions", (long) Math.floor(budgetPerPairWeek * pairWeeks + 1e-9));
        stale.put("excursions_at_k", excursionsAtK);
        stale.put("sigma_min", sigmaMin); stale.put("hysteresis", hysteresis); stale.put("n_min", nMin);
        stale.put("pairs_observed", pairs.size());
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("stale", stale);
        return out;
    }

    public static int main(String[] a) throws Exception {
        Map<String, Path> traces = new LinkedHashMap<>();
        Path out = null;
        double budget = 1.0 / 9.0, sigmaMin = 0.1, hysteresis = 1.0, kMax = 50.0;
        int intervalS = 10, nMin = 20;
        for (int i = 0; i < a.length; i++) {
            String k = a[i], v = i + 1 < a.length ? a[i + 1] : null;
            switch (k) {
                case "--trace": for (String spec : v.split(",")) { String[] mt = spec.split("=", 2); if (mt.length != 2) { System.err.println("--trace wants MONITOR=DIR"); return 2; } traces.put(mt[0], Paths.get(mt[1])); } i++; break;
                case "--out": out = Paths.get(v); i++; break;
                case "--budget": budget = Double.parseDouble(v); i++; break;
                case "--sigma-min": sigmaMin = Double.parseDouble(v); i++; break;
                case "--hysteresis": hysteresis = Double.parseDouble(v); i++; break;
                case "--k-max": kMax = Double.parseDouble(v); i++; break;
                case "--interval-s": intervalS = Integer.parseInt(v); i++; break;
                case "--n-min": nMin = Integer.parseInt(v); i++; break;
                default: System.err.println("unknown argument " + k); return 2;
            }
        }
        if (traces.isEmpty() || out == null) { System.err.println("--trace MONITOR=DIR[,...] and --out are required"); return 2; }
        Map<String, PairAges> pairs = new LinkedHashMap<>();
        for (Map.Entry<String, Path> e : traces.entrySet()) pairs.putAll(agesFromTrace(e.getKey(), Trace.traceFiles(e.getValue()), intervalS));
        Map<String, Object> res = calibrate(pairs, budget, sigmaMin, hysteresis, kMax, nMin);
        Files.writeString(out, Json.write(res) + "\n", StandardCharsets.UTF_8);
        @SuppressWarnings("unchecked") Map<String, Object> st = (Map<String, Object>) res.get("stale");
        System.err.println("[calibrate-stale] pairs " + pairs.size() + ", pair-weeks " + st.get("pair_weeks") + ", allowed " + st.get("allowed_excursions")
            + ", k " + st.get("k") + " (excursions " + st.get("excursions_at_k") + ") -> " + out);
        return 0;
    }
}
