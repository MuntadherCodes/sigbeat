package io.sigphi.core;

import java.util.LinkedHashMap;
import java.util.Map;

/** Detector keys, default parameters and the factory (mirrors analysis/detectors.py DEFAULT_PARAMS). */
public final class Detectors {
    public static final String[] KEYS = {"timeout", "phi-cassandra", "phi-normal", "phi-oob", "iaso", "sigphi", "sigphi-rel"};

    private Detectors() {}

    public static int order(String key) {
        for (int i = 0; i < KEYS.length; i++) if (KEYS[i].equals(key)) return i;
        return 99;
    }

    /** Default parameters per detector; values are strings so they can be overridden from CLI / system properties. */
    public static Map<String, Map<String, String>> defaults() {
        Map<String, Map<String, String>> p = new LinkedHashMap<>();
        p.put("sigphi", map("window", "200", "fusion", "max", "tau_s", "3.0", "gamma", "0.5", "threshold", "8.0"));
        p.put("sigphi-rel", map("window", "200", "fusion", "max", "tau_s", "3.0", "gamma", "0.5", "threshold", "8.0", "min_peers", "3"));
        p.put("phi-cassandra", map("threshold", "8.0"));
        p.put("phi-normal", map("threshold", "8.0"));
        p.put("timeout", map("timeout_s", "5.0"));
        p.put("phi-oob", map("threshold", "8.0", "scale", "1.0"));
        p.put("iaso", map("ratio", "0.5", "deadline_ms", "100", "window_s", "10"));
        return p;
    }

    private static Map<String, String> map(String... kv) {
        Map<String, String> m = new LinkedHashMap<>();
        for (int i = 0; i < kv.length; i += 2) m.put(kv[i], kv[i + 1]);
        return m;
    }

    public static Detector make(String key, Map<String, String> params) {
        return make(key, params, null, null);
    }

    /** {@code registry} (one per monitor) and {@code target} are needed only by sigphi-rel. */
    public static Detector make(String key, Map<String, String> params, PeerRegistry registry, String target) {
        Map<String, String> p = new LinkedHashMap<>(defaults().get(key));
        if (params != null) p.putAll(params);
        switch (key) {
            case "timeout": return new Baselines.Timeout(d(p, "timeout_s"));
            case "phi-cassandra": return new Baselines.PhiCassandra(d(p, "threshold"));
            case "phi-normal": return new Baselines.PhiNormal(d(p, "threshold"));
            case "phi-oob": return new Baselines.PhiOob(d(p, "threshold"), d(p, "scale"));
            case "iaso": return new Baselines.Iaso(d(p, "ratio"), d(p, "window_s"));
            case "sigphi": return new SigPhi((int) d(p, "window"), p.get("fusion"), d(p, "tau_s"), d(p, "gamma"), d(p, "threshold"));
            case "sigphi-rel": return new SigPhiRel((int) d(p, "window"), p.get("fusion"), d(p, "tau_s"), d(p, "gamma"), d(p, "threshold"),
                    (int) d(p, "min_peers"), registry, target);
            default: throw new IllegalArgumentException("unknown detector " + key);
        }
    }

    private static double d(Map<String, String> p, String k) { return Double.parseDouble(p.get(k)); }
}
