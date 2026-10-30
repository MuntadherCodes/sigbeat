package io.sigphi.core.records;

import io.sigphi.core.data.Table;

/** ingest.assign_bins and the usable / fa_set flags; checks.apply_hotspot_rule (A7). */
public final class Bins {
    private Bins() {}

    /** The nearest of the levels (per cent of x100) on a log scale; -1 when the load is unknown. */
    public static void assign(Table iv, double x100, double[] levelsPct) {
        int n = iv.n();
        double[] xreq = iv.colOrNaN("x_req");
        double[] lv = new double[levelsPct.length];
        for (int i = 0; i < lv.length; i++) lv[i] = Math.log(levelsPct[i]);
        double[] pct = new double[n], bin = new double[n];
        for (int i = 0; i < n; i++) {
            double p = (x100 > 0 && !Double.isNaN(x100)) ? 100.0 * xreq[i] / x100 : Double.NaN;
            pct[i] = p;
            double lp = Math.log(Double.isNaN(p) ? Double.NaN : Math.max(p, 1e-9));
            if (Double.isNaN(lp) || Double.isInfinite(lp)) { bin[i] = -1; continue; }
            int best = 0;
            double bestD = Math.abs(lp - lv[0]);
            for (int b = 1; b < lv.length; b++) {
                double d = Math.abs(lp - lv[b]);
                if (d < bestD) { bestD = d; best = b; }
            }
            bin[i] = best;
        }
        iv.set("load_pct", pct);
        iv.set("bin", bin);
    }

    /** usable = ok & ~excluded & ~transient & bin >= 0; fa_set = ok & ~excluded. */
    public static void flags(Table iv) {
        int n = iv.n();
        boolean[] ok = iv.flag("ok"), ex = iv.flag("excluded"), tr = iv.flag("transient");
        double[] bin = iv.colOrNaN("bin");
        boolean[] usable = new boolean[n], fa = new boolean[n];
        for (int i = 0; i < n; i++) {
            usable[i] = ok[i] && !ex[i] && !tr[i] && bin[i] >= 0;
            fa[i] = ok[i] && !ex[i];
        }
        iv.setFlag("usable", usable);
        iv.setFlag("fa_set", fa);
    }

    /** checks.apply_hotspot_rule: usable &= ~hot when the A7 switch is on (the FA set keeps hotspot intervals). */
    public static void hotspotRule(Table iv, boolean excludeHotspotCoordinator) {
        if (!excludeHotspotCoordinator || !iv.has("hot") || !iv.has("usable")) return;
        boolean[] u = iv.flag("usable"), h = iv.flag("hot");
        for (int i = 0; i < u.length; i++) u[i] = u[i] && !h[i];
        iv.setFlag("usable", u);
    }
}
