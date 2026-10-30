package io.sigphi.core.replay;

import io.sigphi.core.Config;
import io.sigphi.core.accrual.Cusum;
import io.sigphi.core.accrual.Peer;
import io.sigphi.core.data.Table;
import io.sigphi.core.fields.FieldValues;
import io.sigphi.core.fields.Fields;
import io.sigphi.core.model.ModelFile;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * The Java counterpart of checks.PartSet for one field variant with frozen curves: per unit the FA-set rows of the
 * requested days sorted by g (values, bin, day), the residuals (raw, peer-relative where the variant is peer), the
 * deployed increments, the path, φ and the alarms at the frozen threshold.
 */
public final class UnitSet {
    public static final class Unit {
        public final String name;
        public double[] g, day, lnx, y, z, n, w;
        public int[] bin;
        public boolean[] valid;
        public double[] eRaw, e, ell, path, phi;   // e: the deployed residual (peer-relative for peer variants) or expected count
        public int[] peersUsed;
        public double h = Double.NaN, k = Double.NaN;
        public int[] alarms, exc2, exc3;
        Unit(String name) { this.name = name; }
        public int rows() { return g.length; }
    }

    public final Fields.Variant variant;
    public final ModelFile.Part part;
    public final LinkedHashMap<String, Unit> units = new LinkedHashMap<>();

    public UnitSet(Fields.Variant variant, ModelFile.Part part) { this.variant = variant; this.part = part; }

    /**
     * Build the units: node scope from the per-node interval tables, link scope from the joined link table; rows
     * with day in {@code days} and fa_set, sorted by g (the tables are already sorted by g).
     */
    public static UnitSet build(Fields.Variant v, ModelFile.Part part, Config cfg, Map<String, Table> intervals, Table links, List<Integer> days) {
        UnitSet us = new UnitSet(v, part);
        if ("node".equals(v.scope)) {
            for (Map.Entry<String, Table> e : intervals.entrySet()) {
                Table iv = e.getValue();
                FieldValues fv = v.apply(iv, cfg);
                int[] idx = rowsOf(iv, days);
                us.units.put(e.getKey(), unitFrom(e.getKey(), iv, fv, idx));
            }
        } else if (links != null && links.n() > 0) {
            FieldValues fv = v.apply(links, cfg);
            String[] mon = links.strCol("monitor"), tgt = links.strCol("target");
            Map<String, List<Integer>> byUnit = new LinkedHashMap<>();
            double[] day = links.colOrNaN("day");
            boolean[] fa = links.flag("fa_set");
            for (int i = 0; i < links.n(); i++) {
                if (!fa[i] || !days.contains((int) day[i]) || Double.isNaN(day[i])) continue;
                byUnit.computeIfAbsent(mon[i] + ">" + tgt[i], k -> new ArrayList<>()).add(i);
            }
            List<String> names = new ArrayList<>(byUnit.keySet());
            java.util.Collections.sort(names);
            for (String u : names) {
                List<Integer> rows = byUnit.get(u);
                int[] idx = new int[rows.size()];
                for (int i = 0; i < idx.length; i++) idx[i] = rows.get(i);
                // sort by g within the unit
                final double[] gg = links.colOrNaN("g");
                Integer[] order = new Integer[idx.length];
                for (int i = 0; i < idx.length; i++) order[i] = idx[i];
                java.util.Arrays.sort(order, (a, b) -> Double.compare(gg[a], gg[b]));
                for (int i = 0; i < idx.length; i++) idx[i] = order[i];
                us.units.put(u, unitFrom(u, links, fv, idx));
            }
        }
        return us;
    }

    static int[] rowsOf(Table iv, List<Integer> days) {
        double[] day = iv.colOrNaN("day");
        boolean[] fa = iv.flag("fa_set");
        List<Integer> rows = new ArrayList<>();
        for (int i = 0; i < iv.n(); i++) if (fa[i] && !Double.isNaN(day[i]) && days.contains((int) day[i])) rows.add(i);
        int[] idx = new int[rows.size()];
        for (int i = 0; i < idx.length; i++) idx[i] = rows.get(i);
        return idx;
    }

    static double[] pick(double[] src, int[] idx) {
        if (src == null) return null;
        double[] out = new double[idx.length];
        for (int i = 0; i < idx.length; i++) out[i] = src[idx[i]];
        return out;
    }

    static Unit unitFrom(String name, Table t, FieldValues fv, int[] idx) {
        Unit u = new Unit(name);
        u.g = pick(t.colOrNaN("g"), idx);
        u.day = pick(t.colOrNaN("day"), idx);
        double[] bin = pick(t.colOrNaN("bin"), idx);
        u.bin = new int[idx.length];
        for (int i = 0; i < idx.length; i++) u.bin[i] = Double.isNaN(bin[i]) ? -1 : (int) bin[i];
        u.lnx = pick(fv.lnx, idx);
        u.valid = new boolean[idx.length];
        for (int i = 0; i < idx.length; i++) u.valid[i] = fv.valid[idx[i]];
        if (fv.isCont()) { u.y = pick(fv.y, idx); u.z = pick(fv.z, idx); }
        else { u.n = pick(fv.count, idx); u.w = pick(fv.w, idx); }
        return u;
    }

    /** PartSet.residuals(point, winsorise=False) with the frozen curves, then the peer transform for peer variants. */
    public void residuals(int peerMin) {
        Map<String, double[]> raw = new LinkedHashMap<>(), gs = new LinkedHashMap<>();
        for (Unit u : units.values()) {
            ModelFile.Unit mu = part.units.get(u.name);
            double[] e = new double[u.rows()];
            if (mu == null || !mu.curve.ok()) { java.util.Arrays.fill(e, Double.NaN); }
            else if (variant.kind.equals("cont")) {
                for (int i = 0; i < e.length; i++) {
                    double pred = mu.curve.predictWithZ(u.lnx[i], u.z[i], true);
                    e[i] = u.valid[i] ? u.y[i] - pred : Double.NaN;
                }
            } else {
                for (int i = 0; i < e.length; i++) {
                    double pred = mu.curve.predict(u.lnx[i]);
                    e[i] = u.valid[i] ? pred * u.w[i] : Double.NaN;
                }
            }
            u.eRaw = e;
            raw.put(u.name, e);
            gs.put(u.name, u.g);
        }
        if (variant.peer && variant.kind.equals("cont")) {
            Map<String, List<String>> groups = Peer.groups(new ArrayList<>(units.keySet()), variant.scope);
            Map<String, double[]> rel = Peer.transform(raw, gs, groups, peerMin);
            for (Unit u : units.values()) { u.e = rel.get(u.name); u.peersUsed = Peer.peersUsed(u.name, raw, gs, groups); }
        } else {
            for (Unit u : units.values()) u.e = u.eRaw;
        }
    }

    /** unit_series + cusum_path + excursions at the frozen k and at k = 2, 3. */
    public void paths(int nBins) {
        for (Unit u : units.values()) {
            ModelFile.Unit mu = part.units.get(u.name);
            if (mu == null) continue;
            boolean[] ok = new boolean[u.rows()];
            for (int i = 0; i < ok.length; i++) ok[i] = !Double.isNaN(u.e[i]) && !Double.isInfinite(u.e[i]) && u.bin[i] >= 0;
            if (mu.cont != null) { u.ell = Cusum.contIncrements(u.e, u.bin, ok, u.g, mu.cont, nBins); u.h = mu.cont.h; }
            else { u.ell = Cusum.countIncrements(u.n, u.e, ok, mu.count); u.h = mu.count.h; }
            u.k = u.h / Cusum.LN10;
            u.path = Cusum.cusumPath(u.ell);
            u.phi = Cusum.phi(u.path);
            u.alarms = Cusum.excursions(u.phi, u.k);
            u.exc2 = Cusum.excursions(u.phi, 2.0);
            u.exc3 = Cusum.excursions(u.phi, 3.0);
        }
    }
}
