package io.sigphi.core;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * The analysis configuration the core needs, read from the kill-test configuration as JSON (the frozen
 * {@code work/config.json} written by kt freeze, or any JSON rendering of config/confirm.yaml). Only the keys the
 * core uses are exposed; defaults are ktlib's.
 */
public final class Config {
    private final Map<String, Object> root;

    public Config(Map<String, Object> root) { this.root = root; }

    public static Config load(Path p) throws IOException {
        return new Config(Json.parseObject(Files.readString(p, StandardCharsets.UTF_8)));
    }

    /** Nested lookup; null when any key is absent. */
    @SuppressWarnings("unchecked")
    public Object get(String... path) {
        Object node = root;
        for (String k : path) {
            if (!(node instanceof Map)) return null;
            node = ((Map<String, Object>) node).get(k);
            if (node == null) return null;
        }
        return node;
    }

    public double num(double dflt, String... path) {
        Object o = get(path);
        return o instanceof Number ? ((Number) o).doubleValue() : dflt;
    }

    public int integer(int dflt, String... path) {
        Object o = get(path);
        return o instanceof Number ? ((Number) o).intValue() : dflt;
    }

    public String string(String dflt, String... path) {
        Object o = get(path);
        return o == null ? dflt : o.toString();
    }

    public boolean bool(boolean dflt, String... path) {
        Object o = get(path);
        return o instanceof Boolean ? (Boolean) o : dflt;
    }

    @SuppressWarnings("unchecked")
    public List<String> strings(String... path) {
        Object o = get(path);
        if (!(o instanceof List)) return Collections.emptyList();
        List<String> out = new ArrayList<>();
        for (Object x : (List<Object>) o) out.add(x.toString());
        return out;
    }

    @SuppressWarnings("unchecked")
    public List<Double> numbers(String... path) {
        Object o = get(path);
        if (!(o instanceof List)) return Collections.emptyList();
        List<Double> out = new ArrayList<>();
        for (Object x : (List<Object>) o) out.add(((Number) x).doubleValue());
        return out;
    }

    @SuppressWarnings("unchecked")
    public Map<String, Object> map(String... path) {
        Object o = get(path);
        return o instanceof Map ? (Map<String, Object>) o : new LinkedHashMap<>();
    }

    // ------------------------------------------------------------------ the keys the core uses

    public int intervalS() { return integer(10, "interval_s"); }

    public double minReqPerInterval() { return num(50, "analysis", "min_req_per_interval"); }

    public double minIosPerInterval() { return num(10, "analysis", "min_ios_per_interval"); }

    public double[] loadBinsPct() {
        List<Double> l = numbers("analysis", "load_bins_pct");
        if (l.isEmpty()) l = List.of(5.0, 10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 95.0);
        double[] v = new double[l.size()];
        for (int i = 0; i < v.length; i++) v[i] = l.get(i);
        return v;
    }

    /** analysis.peer_min, default 3 (SPEC 1.1, A10 section 3; ktlib's own default of 1 was the kill test's — review finding 8). */
    public int peerMin() { return Math.max(1, integer(3, "analysis", "peer_min")); }

    public double transientS() { return num(60, "schedule", "transient_s"); }

    public boolean excludeHotspotCoordinator() { return bool(true, "analysis", "exclude_hotspot_coordinator"); }

    public List<String> cusumFields() {
        List<String> l = strings("analysis", "cusum_fields");
        return l.isEmpty() ? List.of("F2", "F3", "F4", "F5", "F7", "F10", "F11", "LINK", "LINKR") : l;
    }

    public List<String> reportOnlyFields() { return strings("analysis", "report_only_fields"); }

    /** judged_fields: the CUSUM set, then the report-only fields not already in it. */
    public List<String> judgedFields() {
        List<String> out = new ArrayList<>(cusumFields());
        for (String f : reportOnlyFields()) if (!out.contains(f)) out.add(f);
        return out;
    }

    /** The deployed variant of a field: analysis.fixed_variants, else "primary". */
    public String variantOf(String fid) {
        Object o = get("analysis", "fixed_variants", fid);
        return o == null ? "primary" : o.toString();
    }

    public List<String> nodesOf(String arm) { return strings("arms", arm, "nodes"); }

    public List<String> arms() { return new ArrayList<>(map("arms").keySet()); }

    public String iface() { return string("eth1", "collector", "iface"); }

    public int internodePort() { return integer(7000, "collector", "internode_port"); }

    public double delta0() { return Math.log(1.0 / (1.0 - num(0.25, "analysis", "design_loss"))); }

    public double faultsBaselineS() { return num(300, "faults", "baseline_s"); }

    public double realFaultsSkipFirstS() { return num(60, "analysis", "real_faults", "skip_first_s"); }

    public double realFaultsCensorS() { return num(300, "analysis", "real_faults", "censor_s"); }

    /** analysis.real_faults.shift_end_s, or NaN when absent (then the fault end is used). */
    public double realFaultsShiftEndS() { return num(Double.NaN, "analysis", "real_faults", "shift_end_s"); }

    public String tdRule() { return string("", "analysis", "real_faults", "td_rule"); }

    public double attributionMargin() { return num(1.0, "analysis", "attribution", "margin"); }

    /** resource -> fields (analysis.attribution.resources). */
    @SuppressWarnings("unchecked")
    public Map<String, List<String>> attributionResources() {
        Map<String, List<String>> out = new LinkedHashMap<>();
        for (Map.Entry<String, Object> e : map("analysis", "attribution", "resources").entrySet()) {
            List<String> fs = new ArrayList<>();
            for (Object x : (List<Object>) e.getValue()) fs.add(x.toString());
            out.put(e.getKey(), fs);
        }
        return out;
    }

    public Map<String, Object> faultResource() { return map("analysis", "attribution", "fault_resource"); }

    /** days.final_training (the frozen curves' training days), default the kill test's [2, 3]. */
    public List<Integer> finalTrainingDays() {
        List<Double> l = numbers("days", "final_training");
        List<Integer> out = new ArrayList<>();
        if (l.isEmpty()) { out.add(2); out.add(3); return out; }
        for (double d : l) out.add((int) d);
        return out;
    }

    public int faultDay() { return integer(6, "days", "fault"); }
}
