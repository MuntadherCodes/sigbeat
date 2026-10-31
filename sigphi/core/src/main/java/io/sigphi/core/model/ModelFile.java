package io.sigphi.core.model;

import io.sigphi.core.Json;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/**
 * The frozen model written by kt freeze (SPEC.md 4.1): meta (x100 per node, delta0, target_arl, clk_tck, stale) and, per arm
 * and field, the deployed variant and its parts' units with their curve and CUSUM model.
 */
public final class ModelFile {
    public static final class Unit {
        public final String name;
        public final Curve curve;
        public final ContModel cont;     // one of cont / count is set
        public final CountModel count;

        Unit(String name, Curve curve, ContModel cont, CountModel count) { this.name = name; this.curve = curve; this.cont = cont; this.count = count; }

        /** h in natural-log units. */
        public double h() { return cont != null ? cont.h : count.h; }
    }

    public static final class Part {
        public final String name, kind;
        public final double floorRate;
        public final LinkedHashMap<String, Unit> units = new LinkedHashMap<>();

        Part(String name, String kind, double floorRate) { this.name = name; this.kind = kind; this.floorRate = floorRate; }
    }

    public static final class Field {
        public final String fid;
        public final String variant;     // null = no informative definition
        public final Double knee;
        public final LinkedHashMap<String, Part> parts = new LinkedHashMap<>();

        Field(String fid, String variant, Double knee) { this.fid = fid; this.variant = variant; this.knee = knee; }
    }

    public final Map<String, Object> meta;
    public final LinkedHashMap<String, LinkedHashMap<String, Field>> arms = new LinkedHashMap<>();

    @SuppressWarnings("unchecked")
    public ModelFile(Map<String, Object> root) {
        this.meta = (Map<String, Object>) root.getOrDefault("meta", new LinkedHashMap<String, Object>());
        Map<String, Object> armsJ = (Map<String, Object>) root.getOrDefault("arms", new LinkedHashMap<String, Object>());
        for (Map.Entry<String, Object> ae : armsJ.entrySet()) {
            LinkedHashMap<String, Field> fields = new LinkedHashMap<>();
            for (Map.Entry<String, Object> fe : ((Map<String, Object>) ae.getValue()).entrySet()) {
                Map<String, Object> fj = (Map<String, Object>) fe.getValue();
                Object variant = fj.get("variant");
                Field f = new Field(fe.getKey(), variant == null ? null : variant.toString(), fj.get("knee") == null ? null : num(fj.get("knee")));
                Map<String, Object> parts = (Map<String, Object>) fj.getOrDefault("parts", new LinkedHashMap<String, Object>());
                for (Map.Entry<String, Object> pe : parts.entrySet()) {
                    Map<String, Object> pj = (Map<String, Object>) pe.getValue();
                    Part p = new Part(pe.getKey(), str(pj.get("kind"), "cont"), numOr(pj.get("floor_rate"), 0.0));
                    Map<String, Object> units = (Map<String, Object>) pj.getOrDefault("units", new LinkedHashMap<String, Object>());
                    for (Map.Entry<String, Object> ue : units.entrySet()) {
                        Map<String, Object> uj = (Map<String, Object>) ue.getValue();
                        Curve c = Curve.fromJson((Map<String, Object>) uj.get("curve"));
                        Map<String, Object> mj = (Map<String, Object>) uj.get("model");
                        boolean cont = "cont".equals(str(mj.get("kind"), p.kind));
                        p.units.put(ue.getKey(), new Unit(ue.getKey(), c, cont ? ContModel.fromJson(mj) : null, cont ? null : CountModel.fromJson(mj)));
                    }
                    f.parts.put(p.name, p);
                }
                fields.put(f.fid, f);
            }
            arms.put(ae.getKey(), fields);
        }
    }

    public static ModelFile load(Path p) throws IOException {
        return new ModelFile(Json.parseObject(Files.readString(p, StandardCharsets.UTF_8)));
    }

    /** meta.x100 per node (requests per second at 100 %). */
    @SuppressWarnings("unchecked")
    public Map<String, Double> x100() {
        Map<String, Double> out = new LinkedHashMap<>();
        Object x = meta.get("x100");
        if (x instanceof Map) for (Map.Entry<String, Object> e : ((Map<String, Object>) x).entrySet()) if (e.getValue() != null) out.put(e.getKey(), num(e.getValue()));
        return out;
    }

    public double delta0() { return numOr(meta.get("delta0"), Math.log(1.0 / 0.75)); }

    /** meta.clk_tck; 100 when the model lacks it (SPEC D14). */
    public double clkTck() { return numOr(meta.get("clk_tck"), 100.0); }

    /** meta.stale: φ_stale's frozen baseline (SPEC 3.4, 4.1), or null when the model carries none. */
    @SuppressWarnings("unchecked")
    public io.sigphi.core.live.StaleBaseline.Model stale() {
        Object o = meta.get("stale");
        return o instanceof Map ? io.sigphi.core.live.StaleBaseline.Model.fromJson((Map<String, Object>) o) : null;
    }

    // ------------------------------------------------------------------ JSON value helpers (Python's "inf"/"nan" strings)
    static double num(Object o) {
        if (o == null) return Double.NaN;
        if (o instanceof Number) return ((Number) o).doubleValue();
        String s = o.toString().trim();
        switch (s) {
            case "inf": case "Infinity": return Double.POSITIVE_INFINITY;
            case "-inf": case "-Infinity": return Double.NEGATIVE_INFINITY;
            case "nan": case "NaN": return Double.NaN;
            default: return Double.parseDouble(s);
        }
    }

    static double numOr(Object o, double dflt) { return o == null ? dflt : num(o); }

    static String str(Object o, String dflt) { return o == null ? dflt : o.toString(); }

    static boolean bool(Object o, boolean dflt) { return o instanceof Boolean ? (Boolean) o : dflt; }

    @SuppressWarnings("unchecked")
    static double[] arr(Object o) {
        if (!(o instanceof List)) return new double[0];
        return Curve.fromList((List<Object>) o);
    }

    @SuppressWarnings("unchecked")
    static int[] intArr(Object o) {
        if (!(o instanceof List)) return new int[0];
        List<Object> l = (List<Object>) o;
        int[] v = new int[l.size()];
        for (int i = 0; i < v.length; i++) v[i] = (int) num(l.get(i));
        return v;
    }

    @SuppressWarnings("unchecked")
    static TreeMap<Integer, Double> intMap(Object o) {
        TreeMap<Integer, Double> m = new TreeMap<>();
        if (o instanceof Map) for (Map.Entry<String, Object> e : ((Map<String, Object>) o).entrySet()) m.put(Integer.parseInt(e.getKey()), num(e.getValue()));
        return m;
    }
}
