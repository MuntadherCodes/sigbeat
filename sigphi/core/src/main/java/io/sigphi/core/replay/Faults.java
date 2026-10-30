package io.sigphi.core.replay;

import io.sigphi.core.Config;
import io.sigphi.core.Json;
import io.sigphi.core.accrual.Cusum;
import io.sigphi.core.model.ModelFile;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * stages._episode_windows, _fault_field (the T_D part) and stage_attribution for the fault day (SPEC.md 5.3, 7.2):
 * per episode and judged field, the units' td_unit records; per episode the attribution row.
 */
public final class Faults {
    private Faults() {}

    public static final class Episode {
        public String arm, fault, node;
        public int n, levelPct, day;
        public double baselineStart, faultStart, faultEnd;
        public boolean gateFlagged;
    }

    public static final class Window {
        public double base0, base1, fault0, fault1, onset, censor, end;
    }

    public static final class TdUnit {
        public Double tdS;                 // null = alarm at onset or censored
        public boolean alarmAtOnset, alarmInFault;
        public double maxExcessPhi;        // NaN when the fault window has no path
    }

    static double num(Object o) { return o instanceof Number ? ((Number) o).doubleValue() : Double.NaN; }

    /** The runner's faults log: event == episode with fault_start and fault_end, for the given day. */
    public static List<Episode> load(Path faultsFile, int day) throws IOException {
        List<Episode> out = new ArrayList<>();
        for (String line : Files.readAllLines(faultsFile, StandardCharsets.UTF_8)) {
            line = line.trim();
            if (line.isEmpty()) continue;
            Map<String, Object> r = Json.parseObject(line);
            if (!"episode".equals(r.get("event")) || r.get("fault_start") == null || r.get("fault_end") == null) continue;
            int d = r.get("day") == null ? day : (int) num(r.get("day"));
            if (d != day) continue;
            Episode e = new Episode();
            e.arm = String.valueOf(r.get("arm")); e.fault = String.valueOf(r.get("fault")); e.node = String.valueOf(r.get("node"));
            e.n = (int) num(r.get("n")); e.levelPct = (int) num(r.get("level_pct")); e.day = d;
            e.faultStart = num(r.get("fault_start")); e.faultEnd = num(r.get("fault_end"));
            e.baselineStart = r.get("baseline_start") == null ? Double.NaN : num(r.get("baseline_start"));
            e.gateFlagged = Boolean.TRUE.equals(r.get("gate_flagged"));
            out.add(e);
        }
        return out;
    }

    /** _episode_windows. */
    public static Window windows(Episode ep, Config cfg) {
        Window w = new Window();
        double skip = cfg.realFaultsSkipFirstS();
        double fs = ep.faultStart, fe = ep.faultEnd;
        double se = cfg.realFaultsShiftEndS();
        double shiftEnd = Double.isNaN(se) ? fe : Math.min(fe, fs + se);
        w.base0 = Double.isNaN(ep.baselineStart) ? fs - cfg.faultsBaselineS() : ep.baselineStart;
        w.base1 = fs;
        w.fault0 = fs + skip; w.fault1 = shiftEnd;
        w.onset = fs; w.censor = cfg.realFaultsCensorS(); w.end = fe;
        return w;
    }

    /**
     * _fault_field's T_D part for one unit: the CUSUM from the baseline start over the unit's fault-day rows, the
     * first crossing after onset, alarm at onset, the largest excess over the fault window.
     */
    public static TdUnit tdUnit(UnitSet.Unit u, ModelFile.Unit mu, Window win, int nBins, boolean belowAtOnset) {
        int n = u.rows();
        double[] t = new double[n];
        for (int i = 0; i < n; i++) t[i] = u.g[i] * 10.0;
        int first = -1;
        for (int i = 0; i < n; i++) if (t[i] >= win.base0) { first = i; break; }
        if (first < 0 || Double.isNaN(mu.h())) return null;
        int m = n - first;
        double[] e = new double[m], g = new double[m], tt = new double[m], nn = new double[m];
        int[] bin = new int[m];
        boolean[] ok = new boolean[m];
        for (int i = 0; i < m; i++) {
            e[i] = u.e[first + i]; g[i] = u.g[first + i]; tt[i] = t[first + i]; bin[i] = u.bin[first + i];
            ok[i] = !Double.isNaN(e[i]) && !Double.isInfinite(e[i]) && bin[i] >= 0;
            if (u.n != null) nn[i] = u.n[first + i];
        }
        double[] ell = mu.cont != null ? Cusum.contIncrements(e, bin, ok, g, mu.cont, nBins) : Cusum.countIncrements(nn, e, ok, mu.count);
        double[] path = Cusum.cusumPath(ell);
        double h = mu.h();
        double td = Double.POSITIVE_INFINITY;
        for (int i = 0; i < m; i++) if (tt[i] + 10.0 > win.onset && path[i] >= h) { td = tt[i] + 10.0 - win.onset; break; }
        TdUnit r = new TdUnit();
        boolean atOnset = false;
        if (belowAtOnset) {
            int pre = -1;
            for (int i = 0; i < m; i++) if (tt[i] + 10.0 <= win.onset) pre = i;
            atOnset = pre >= 0 && path[pre] >= h;
            double mx = Double.NEGATIVE_INFINITY;
            boolean any = false;
            for (int i = 0; i < m; i++) if (tt[i] + 10.0 > win.onset && tt[i] < win.end) { any = true; mx = Math.max(mx, path[i]); }
            r.maxExcessPhi = any ? (mx - h) / Cusum.LN10 : Double.NaN;
        } else {
            r.maxExcessPhi = Double.NaN;
        }
        boolean alarm = !Double.isInfinite(td) && td <= win.end - win.onset;
        boolean censored = Double.isInfinite(td) || td > win.censor;
        r.alarmAtOnset = atOnset;
        r.alarmInFault = alarm && !atOnset;
        r.tdS = (atOnset || censored) ? null : td;
        return r;
    }

    /** stage_attribution for one episode from its td_unit records: components per resource, detected, named, correct. */
    public static Map<String, Object> attribution(Episode ep, Map<String, Map<String, TdUnit>> tdByField, Config cfg) {
        Map<String, String> resOf = new LinkedHashMap<>();
        for (Map.Entry<String, List<String>> e : cfg.attributionResources().entrySet()) for (String f : e.getValue()) resOf.put(f, e.getKey());
        double margin = cfg.attributionMargin();
        Map<String, Double> comp = new LinkedHashMap<>();
        boolean alarm = false;
        for (Map.Entry<String, Map<String, TdUnit>> fe : tdByField.entrySet()) {
            String r = resOf.get(fe.getKey());
            if (r == null) continue;
            for (TdUnit x : fe.getValue().values()) {
                if (x == null || x.alarmAtOnset) continue;
                alarm |= x.alarmInFault;
                if (!Double.isNaN(x.maxExcessPhi) && !Double.isInfinite(x.maxExcessPhi)) comp.merge(r, x.maxExcessPhi, Math::max);
            }
        }
        Map<String, Object> row = new LinkedHashMap<>();
        row.put("arm", ep.arm); row.put("n", ep.n); row.put("fault", ep.fault); row.put("level_pct", ep.levelPct); row.put("node", ep.node);
        Object injected = cfg.faultResource().get(ep.fault);
        row.put("injected", injected == null ? null : injected.toString());
        row.put("detected", alarm);
        row.put("components", comp);
        if (alarm) {
            String top = null; double topV = Double.NEGATIVE_INFINITY, second = Double.NEGATIVE_INFINITY;
            for (Map.Entry<String, Double> c : comp.entrySet()) {
                if (c.getValue() > topV) { second = topV; topV = c.getValue(); top = c.getKey(); }
                else if (c.getValue() > second) second = c.getValue();
            }
            String named = (top != null && topV - second >= margin) ? top : "unattributed";
            row.put("named", named);
            row.put("correct", named.equals(row.get("injected")));
        }
        return row;
    }
}
