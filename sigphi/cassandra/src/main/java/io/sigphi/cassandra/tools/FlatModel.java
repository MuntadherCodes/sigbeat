package io.sigphi.cassandra.tools;

import io.sigphi.core.Config;
import io.sigphi.core.Json;
import io.sigphi.core.codec.Signature;
import io.sigphi.core.data.Table;
import io.sigphi.core.fields.FieldValues;
import io.sigphi.core.fields.Fields;
import io.sigphi.core.live.Trace;
import io.sigphi.core.replay.Quantities;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.zip.GZIPInputStream;

/**
 * SPEC.md 7.4: "a tiny synthetic model (one bin, generous h)" for the local three-node cluster, fitted flat from a
 * healthy stretch of the adapters' traces: for every node and field the median of the field's y (continuous) or the
 * pooled rate (count) over the recorded signatures, a single σ per field, h = k ln 10 with a generous k, the links from
 * the recorded link lines, x100 so that the healthy load sits in the 50 % bin, and φ_stale's pooled baseline from the
 * signature ages. Also writes the matching kill-test-style config.json. Plumbing, not statistics.
 *
 *   java -cp sigphi-cassandra-0.1.0-all.jar io.sigphi.cassandra.tools.FlatModel --trace c1=DIR1,c2=DIR2,c3=DIR3
 *        --out model.json --config config.json [--k 8] [--sigma-min 0.05] [--stale-k 3] [--min-req 50] [--iface lo]
 */
public final class FlatModel {
    private FlatModel() {}

    static final String[] NODE_FIELDS = {"F2", "F3", "F4", "F5", "F7", "F10", "F11"};

    public static void main(String[] a) throws Exception {
        Map<String, Path> traces = new LinkedHashMap<>();
        Path out = null, config = null;
        double k = 8.0, sigmaMin = 0.05, staleK = 3.0, minReq = 50, minIos = 10;
        String iface = "lo";
        for (int i = 0; i < a.length; i++) {
            String key = a[i], v = i + 1 < a.length ? a[i + 1] : null;
            switch (key) {
                case "--trace": for (String item : v.split(",")) { int eq = item.indexOf('='); traces.put(item.substring(0, eq), Paths.get(item.substring(eq + 1))); } i++; break;
                case "--out": out = Paths.get(v); i++; break;
                case "--config": config = Paths.get(v); i++; break;
                case "--k": k = Double.parseDouble(v); i++; break;
                case "--sigma-min": sigmaMin = Double.parseDouble(v); i++; break;
                case "--stale-k": staleK = Double.parseDouble(v); i++; break;
                case "--min-req": minReq = Double.parseDouble(v); i++; break;
                case "--min-ios": minIos = Double.parseDouble(v); i++; break;
                case "--iface": iface = v; i++; break;
                default: System.err.println("unknown argument " + key); System.exit(2);
            }
        }
        if (traces.isEmpty() || out == null || config == null) { System.err.println("--trace, --out and --config are required"); System.exit(2); }
        List<String> nodes = new ArrayList<>(traces.keySet());
        String cfgJson = configJson(nodes, minReq, minIos, iface);
        Config cfg = new Config(Json.parseObject(cfgJson));

        // gather: per node its own signatures (from its own trace) and its link lines (monitor = node)
        Map<String, List<Signature>> sigs = new TreeMap<>();
        Map<String, List<Double>> ages = new TreeMap<>();
        Map<String, List<double[]>> links = new TreeMap<>();            // "m>t" -> [rtt, d_retrans, d_segs]
        for (Map.Entry<String, Path> e : traces.entrySet()) {
            String node = e.getKey();
            // φ_stale's ages exactly as the core forms them (StaleWindow.onArrival, SPEC 3.4): at each heartbeat arrival of a
            // peer, t_hb − B of the newest signature of that peer this monitor holds — the healthy 1–11 s sawtooth. As first
            // written the tool pooled each signature's own arrival age (t_sig − B, about 0.1–1 s, the bottom of the sawtooth)
            // and the first local run's φ_stale flapped between 3.5 and 8.5 every five seconds (31 October).
            Map<String, Long> newestB = new TreeMap<>();
            for (Path p : Trace.traceFiles(e.getValue())) {
                boolean gz = p.toString().endsWith(".gz") || p.toString().endsWith(".gz.part");
                try (BufferedReader r = new BufferedReader(new InputStreamReader(gz ? new GZIPInputStream(Files.newInputStream(p)) : Files.newInputStream(p), StandardCharsets.UTF_8))) {
                    String line;
                    while ((line = r.readLine()) != null) {
                        if (line.isBlank()) continue;
                        Map<String, Object> m = Json.parseObject(line);
                        String kind = String.valueOf(m.get("k"));
                        String target = Json.asString(m.get("target"));
                        if (kind.equals("sig") && target != null) {
                            Object B = m.get("B");
                            if (B instanceof Number) newestB.put(target, ((Number) B).longValue() * 1000L);
                            if (!node.equals(target)) continue;
                            Signature s = Signature.decodeBase64(Json.asString(m.get("b64")));
                            if (s == null) continue;
                            sigs.computeIfAbsent(node, x -> new ArrayList<>()).add(s);
                        } else if (kind.equals("hb") && target != null && !target.equals(node)) {
                            Long b = newestB.get(target);
                            if (b != null) ages.computeIfAbsent(node + ">" + target, x -> new ArrayList<>()).add((double) Math.max(0L, Json.asLong(m.get("t")) - b));
                        } else if (kind.equals("link") && target != null && !target.equals(node)) {
                            links.computeIfAbsent(node + ">" + target, x -> new ArrayList<>()).add(new double[]{num(m.get("rtt_ms")), num(m.get("d_retrans")), num(m.get("d_segs"))});
                        }
                    }
                }
            }
        }
        double h = k * Math.log(10.0), delta0 = cfg.delta0();
        StringBuilder sb = new StringBuilder();
        // meta
        sb.append("{\"meta\": {\"x100\": {");
        Map<String, Double> x100 = new TreeMap<>();
        for (String n : nodes) {
            List<Double> xs = new ArrayList<>();
            for (Signature s : sigs.getOrDefault(n, List.of())) { Table row = Quantities.rowFromSignature(s, 100); double x = row.col("x_req")[0]; if (x > 0 && !Double.isNaN(x)) xs.add(x); }
            x100.put(n, xs.isEmpty() ? 1.0 : 2.0 * median(xs));
        }
        boolean first = true;
        for (String n : nodes) { sb.append(first ? "" : ", ").append('"').append(n).append("\": ").append(x100.get(n)); first = false; }
        sb.append("}, \"delta0\": ").append(delta0).append(", \"clk_tck\": 100, \"flat_model\": true, \"k\": ").append(k);
        // φ_stale's pooled baseline from the heartbeat-time ages (all monitor>peer pairs pooled)
        List<Double> la = new ArrayList<>();
        for (List<Double> l : ages.values()) for (double age : l) if (age >= 0) la.add(Math.log(1.0 + age));
        if (la.size() >= 5) {
            double mu = mean(la), sd = sd(la, mu);
            List<Double> raw = new ArrayList<>(); for (double x : la) raw.add(Math.exp(x) - 1.0);
            Collections.sort(raw);
            double p999 = raw.get(Math.min(raw.size() - 1, (int) Math.ceil(0.999 * raw.size()) - 1));
            sb.append(", \"stale\": {\"pooled\": {\"mu\": ").append(mu).append(", \"sd\": ").append(Math.max(sd, 0.05)).append(", \"n\": ").append(la.size())
              .append(", \"age_p999_ms\": ").append(Math.max(p999, 2000)).append("}, \"pairs\": {}, \"k\": ").append(staleK).append("}");
        }
        sb.append("}, \"arms\": {\"local\": {");
        // node fields
        boolean firstField = true;
        Map<String, Map<String, Object>> report = new TreeMap<>();
        for (String fid : NODE_FIELDS) {
            Fields.Variant var = Fields.variant(fid, "primary");
            sb.append(firstField ? "" : ", ").append('"').append(fid).append("\": {\"variant\": \"primary\", \"knee\": null, \"parts\": {\"").append(fid)
              .append("\": {\"kind\": \"").append(var.kind).append("\", \"floor_rate\": 0, \"units\": {");
            firstField = false;
            boolean firstUnit = true;
            for (String n : nodes) {
                List<Double> ys = new ArrayList<>();
                double sumN = 0, sumW = 0; List<Double> ws = new ArrayList<>();
                for (Signature s : sigs.getOrDefault(n, List.of())) {
                    Table row = Quantities.rowFromSignature(s, 100);
                    FieldValues fv = var.apply(row, cfg);
                    if (!fv.valid[0]) continue;
                    if (fv.isCont()) { if (!Double.isNaN(fv.y[0]) && !Double.isInfinite(fv.y[0])) ys.add(fv.y[0]); }
                    else if (!Double.isNaN(fv.count[0]) && !Double.isNaN(fv.w[0]) && fv.w[0] > 0) { sumN += fv.count[0]; sumW += fv.w[0]; ws.add(fv.w[0]); }
                }
                Map<String, Object> rep = report.computeIfAbsent(fid, x -> new TreeMap<>());
                sb.append(firstUnit ? "" : ", ").append('"').append(n).append("\": ");
                firstUnit = false;
                if (var.kind.equals("cont")) {
                    double med = ys.isEmpty() ? 0.0 : median(ys), sd = ys.size() > 2 ? sd(ys, mean(ys)) : sigmaMin;
                    sb.append(contUnit(med, Math.max(sd, sigmaMin), h, delta0));
                    rep.put(n, ys.size() + " valid rows, median y " + fmt(med) + ", sd " + fmt(sd));
                } else {
                    double rate = sumW > 0 ? Math.max(sumN / sumW, 1e-6) : 1e-6;
                    double wmed = ws.isEmpty() ? 1.0 : median(ws);
                    sb.append(countUnit(rate, rate * wmed, h));
                    rep.put(n, ws.size() + " valid rows, rate " + rate + ", median exposure " + fmt(wmed));
                }
            }
            sb.append("}}}}");
        }
        // link fields from the recorded link lines
        for (String fid : new String[]{"LINKR", "LINK"}) {
            Fields.Variant var = Fields.variant(fid, "primary");
            sb.append(", \"").append(fid).append("\": {\"variant\": \"primary\", \"knee\": null, \"parts\": {\"").append(fid).append("\": {\"kind\": \"").append(var.kind).append("\", \"floor_rate\": 0, \"units\": {");
            boolean firstUnit = true;
            for (String m : nodes) for (String t : nodes) {
                if (m.equals(t)) continue;
                List<double[]> rows = links.getOrDefault(m + ">" + t, List.of());
                sb.append(firstUnit ? "" : ", ").append('"').append(m).append('>').append(t).append("\": ");
                firstUnit = false;
                Map<String, Object> rep = report.computeIfAbsent(fid, x -> new TreeMap<>());
                if (fid.equals("LINK")) {
                    List<Double> ys = new ArrayList<>();
                    for (double[] r : rows) if (r[0] > 0 && !Double.isNaN(r[0])) ys.add(Math.log(r[0]));
                    double med = ys.isEmpty() ? Math.log(0.1) : median(ys), sd = ys.size() > 2 ? sd(ys, mean(ys)) : sigmaMin;
                    sb.append(contUnit(med, Math.max(sd, sigmaMin), h, delta0));
                    rep.put(m + ">" + t, ys.size() + " rows, median ln rtt " + fmt(med));
                } else {
                    double sn = 0, sw = 0; List<Double> ws = new ArrayList<>();
                    for (double[] r : rows) if (!Double.isNaN(r[1]) && !Double.isNaN(r[2]) && r[2] > 0) { sn += r[1]; sw += r[2]; ws.add(r[2]); }
                    double rate = sw > 0 ? Math.max(sn / sw, 1e-6) : 1e-6;
                    sb.append(countUnit(rate, rate * (ws.isEmpty() ? 1.0 : median(ws)), h));
                    rep.put(m + ">" + t, ws.size() + " rows, rate " + rate);
                }
            }
            sb.append("}}}}");
        }
        sb.append("}}}");
        // validate by parsing, then write both files
        Json.parseObject(sb.toString());
        Files.createDirectories(out.toAbsolutePath().getParent());
        Files.writeString(out, sb.toString() + "\n", StandardCharsets.UTF_8);
        Files.writeString(config, cfgJson + "\n", StandardCharsets.UTF_8);
        System.err.println("[flat-model] nodes " + nodes + " signatures " + sizes(sigs) + " links " + links.size() + " units; x100 " + x100 + " k " + k + " -> " + out + ", " + config);
        for (Map.Entry<String, Map<String, Object>> e : report.entrySet()) System.err.println("  " + e.getKey() + ": " + e.getValue());
    }

    public static String configJson(List<String> nodes, double minReq, double minIos, String iface) {
        StringBuilder n = new StringBuilder();
        for (String x : nodes) n.append(n.length() > 0 ? ", " : "").append('"').append(x).append('"');
        return "{\"interval_s\": 10, \"arms\": {\"local\": {\"nodes\": [" + n + "]}},"
            + " \"analysis\": {\"min_req_per_interval\": " + minReq + ", \"min_ios_per_interval\": " + minIos + ", \"peer_min\": 3, \"design_loss\": 0.25,"
            + " \"cusum_fields\": [\"F2\", \"F3\", \"F4\", \"F5\", \"F7\", \"F10\", \"F11\", \"LINKR\"], \"report_only_fields\": [\"LINK\"], \"fixed_variants\": {},"
            + " \"load_bins_pct\": [5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95],"
            + " \"attribution\": {\"resources\": {\"cpu\": [\"F2\", \"F3\", \"F4\"], \"memory\": [\"F5\"], \"disk\": [\"F7\"], \"network\": [\"F10\", \"F11\", \"LINKR\"]}, \"margin\": 1.0}},"
            + " \"schedule\": {\"transient_s\": 60}, \"collector\": {\"iface\": \"" + iface + "\", \"internode_port\": 7000}}";
    }

    public static String contUnit(double level, double sigma, double h, double delta0) {
        return "{\"curve\": {\"kind\": \"cont\", \"centers\": [-5.0, 15.0], \"values\": [" + level + ", " + level + "], \"counts\": [100, 100], \"lo\": -6.0, \"hi\": 16.0,"
            + " \"beta\": 0.0, \"zref\": 0.0, \"increasing\": true, \"nb_size\": \"inf\", \"floor_rate\": 0.0, \"off_x\": [], \"off_v\": [], \"win_bins\": [], \"win_lo\": [], \"win_hi\": []},"
            + " \"model\": {\"kind\": \"cont\", \"rho\": 0.0, \"sigma_u\": {\"5\": " + sigma + "}, \"weights\": {\"5\": 1.0}, \"df\": \"inf\", \"clip\": 3.0, \"delta0\": " + delta0 + ","
            + " \"h0\": " + (h / 1.27) + ", \"h\": " + h + ", \"knee\": null, \"n_innov\": 1000}}";
    }

    public static String countUnit(double rate, double mu0, double h) {
        return "{\"curve\": {\"kind\": \"count\", \"centers\": [-5.0, 15.0], \"values\": [" + rate + ", " + rate + "], \"counts\": [100, 100], \"lo\": -6.0, \"hi\": 16.0,"
            + " \"beta\": 0.0, \"zref\": 0.0, \"increasing\": true, \"nb_size\": \"inf\", \"floor_rate\": 0.0, \"off_x\": [], \"off_v\": [], \"win_bins\": [], \"win_lo\": [], \"win_hi\": []},"
            + " \"model\": {\"kind\": \"count\", \"r0\": 3.0, \"size\": \"inf\", \"mu0\": {\"5\": " + mu0 + "}, \"weights\": {\"5\": 1.0}, \"h0\": " + (h / 1.27) + ", \"h\": " + h + ", \"mu_min\": 0.1}}";
    }

    static double num(Object o) { return o instanceof Number ? ((Number) o).doubleValue() : Double.NaN; }
    static double median(List<Double> xs) { double[] a = new double[xs.size()]; for (int i = 0; i < a.length; i++) a[i] = xs.get(i); Arrays.sort(a); return a.length % 2 == 1 ? a[a.length / 2] : 0.5 * (a[a.length / 2 - 1] + a[a.length / 2]); }
    static double mean(List<Double> xs) { double s = 0; for (double x : xs) s += x; return s / xs.size(); }
    static double sd(List<Double> xs, double mu) { double s = 0; for (double x : xs) s += (x - mu) * (x - mu); return Math.sqrt(s / Math.max(1, xs.size() - 1)); }
    static String fmt(double d) { return String.format("%.4f", d); }
    static String sizes(Map<String, List<Signature>> m) { StringBuilder sb = new StringBuilder("{"); for (Map.Entry<String, List<Signature>> e : m.entrySet()) sb.append(e.getKey()).append('=').append(e.getValue().size()).append(' '); return sb.append('}').toString(); }
}
