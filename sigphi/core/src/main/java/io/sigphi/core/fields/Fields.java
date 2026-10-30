package io.sigphi.core.fields;

import io.sigphi.core.Config;
import io.sigphi.core.data.Table;
import java.util.ArrayList;
import java.util.List;

/**
 * The pre-registered field definitions, copied from killtest/ktlib/analysis/fields.py (SPEC.md section 2) and
 * applied to an interval table (node fields) or a link table (link fields), row by row, in the same floating-point
 * order as the Python. Only the variants the confirmatory test deployed are implemented: the primaries and the
 * peer-relative variants of F2, F3, F7, D7 and LINK (the peer transform itself is {@code accrual.Peer}).
 */
public final class Fields {
    private Fields() {}

    // ------------------------------------------------------------------ _cont / _count (fields.py)
    static FieldValues cont(double[] P, double[] x, boolean[] ok, double[] z) {
        int n = P.length;
        double[] y = new double[n], lnx = new double[n], zz = new double[n];
        boolean[] valid = new boolean[n];
        for (int i = 0; i < n; i++) {
            boolean v = ok[i] && P[i] > 0 && finite(P[i]) && x[i] > 0 && finite(x[i]);
            y[i] = v ? Math.log(P[i]) : Double.NaN;
            lnx[i] = v ? Math.log(x[i]) : Double.NaN;
            zz[i] = (z != null && v) ? z[i] : Double.NaN;
            if (z != null) v = v && finite(zz[i]);
            valid[i] = v;
        }
        return new FieldValues("cont", y, zz, null, null, lnx, valid);
    }

    static FieldValues count(double[] nn, double[] w, double[] x, boolean[] ok) {
        int n = nn.length;
        double[] cn = new double[n], cw = new double[n], lnx = new double[n];
        boolean[] valid = new boolean[n];
        for (int i = 0; i < n; i++) {
            boolean v = ok[i] && finite(nn[i]) && nn[i] >= 0 && finite(w[i]) && w[i] > 0 && x[i] > 0 && finite(x[i]);
            cn[i] = v ? nn[i] : Double.NaN;
            cw[i] = v ? w[i] : Double.NaN;
            lnx[i] = v ? Math.log(x[i]) : Double.NaN;
            valid[i] = v;
        }
        return new FieldValues("count", null, null, cn, cw, lnx, valid);
    }

    static boolean finite(double d) { return !Double.isNaN(d) && !Double.isInfinite(d); }

    /** iv.ok & (iv.req >= min_req_per_interval); a NaN req is not ok. */
    static boolean[] reqok(Table iv, Config cfg) {
        boolean[] ok = iv.flag("ok");
        double[] req = iv.colOrNaN("req");
        double min = cfg.minReqPerInterval();
        boolean[] out = new boolean[iv.n()];
        for (int i = 0; i < out.length; i++) out[i] = ok[i] && req[i] >= min;
        return out;
    }

    private static double[] div(double[] a, double[] b) {
        double[] out = new double[a.length];
        for (int i = 0; i < a.length; i++) out[i] = a[i] / b[i];
        return out;
    }

    private static double[] scale(double[] a, double k) {
        double[] out = new double[a.length];
        for (int i = 0; i < a.length; i++) out[i] = a[i] / k;
        return out;
    }

    // ------------------------------------------------------------------ node fields
    /** F2 primary: CPU-seconds per request, (d_proc_ut + d_proc_st) / clk_tck / req against x_req. */
    public static FieldValues f2Primary(Table iv, Config cfg) {
        double[] cpu = div(Table.add(iv.colOrNaN("d_proc_ut"), iv.colOrNaN("d_proc_st")), iv.colOrNaN("clk_tck"));
        return cont(div(cpu, iv.colOrNaN("req")), iv.colOrNaN("x_req"), reqok(iv, cfg), null);
    }

    /** F3 primary: run-queue wait per request, d_thr_all_wait / 1e9 / req. */
    public static FieldValues f3Primary(Table iv, Config cfg) {
        return cont(div(scale(iv.colOrNaN("d_thr_all_wait"), 1e9), iv.colOrNaN("req")), iv.colOrNaN("x_req"), reqok(iv, cfg), null);
    }

    /** F4 primary: steal ticks with user + nice + sys + steal ticks as exposure. */
    public static FieldValues f4Primary(Table iv, Config cfg) {
        double[] w = Table.add(iv.colOrNaN("d_cpu_user"), iv.colOrNaN("d_cpu_nice"), iv.colOrNaN("d_cpu_sys"), iv.colOrNaN("d_cpu_steal"));
        return count(iv.colOrNaN("d_cpu_steal"), w, iv.colOrNaN("x_req"), reqok(iv, cfg));
    }

    /** F5 primary: major faults + swap-ins per request. */
    public static FieldValues f5Primary(Table iv, Config cfg) {
        return count(Table.add(iv.colOrNaN("d_vm_pgmajfault"), iv.colOrNaN("d_vm_pswpin")), iv.colOrNaN("req"), iv.colOrNaN("x_req"), reqok(iv, cfg));
    }

    /** fields.py _disk(iv, cfg, pre, "rw"): mean latency per I/O with the bytes-per-I/O covariate. */
    static FieldValues disk(Table iv, Config cfg, String pre) {
        double[] ios = Table.add(iv.colOrNaN("d_" + pre + "_reads"), iv.colOrNaN("d_" + pre + "_writes"));
        double[] ms = Table.add(iv.colOrNaN("d_" + pre + "_rms"), iv.colOrNaN("d_" + pre + "_wms"));
        double[] sect = Table.add(iv.colOrNaN("d_" + pre + "_rsect"), iv.colOrNaN("d_" + pre + "_wsect"));
        double[] dt = iv.colOrNaN("dt");
        boolean[] okc = iv.flag("ok");
        double minIos = cfg.minIosPerInterval();
        int n = iv.n();
        boolean[] ok = new boolean[n];
        double[] z = new double[n], P = new double[n], x = new double[n];
        for (int i = 0; i < n; i++) {
            ok[i] = okc[i] && ios[i] >= minIos;
            z[i] = ios[i] > 0 ? Math.log(sect[i] * 512.0 / ios[i]) : Double.NaN;
            double v = ms[i] / ios[i];
            // a latency of 0 ms over many I/Os means sub-ms service; floor at 0.01 ms per I/O (pandas clip keeps NaN)
            P[i] = ios[i] > 0 ? (v < 0.01 ? 0.01 : v) : Double.NaN;
            x[i] = ios[i] / dt[i];
        }
        return cont(P, x, ok, z);
    }

    /** F7 primary: the data device (dm). */
    public static FieldValues f7Primary(Table iv, Config cfg) { return disk(iv, cfg, "dm"); }

    /** D7 primary (A10): the device under dm-0 (sl). */
    public static FieldValues d7Primary(Table iv, Config cfg) { return disk(iv, cfg, "sl"); }

    /** F10 primary: drops + errors per packet (rx + tx), against x_net. */
    public static FieldValues f10Primary(Table iv, Config cfg) {
        double[] n = Table.add(iv.colOrNaN("d_net_rx_drop"), iv.colOrNaN("d_net_tx_drop"), iv.colOrNaN("d_net_rx_errs"), iv.colOrNaN("d_net_tx_errs"));
        double[] w = Table.add(iv.colOrNaN("d_net_rx_pkts"), iv.colOrNaN("d_net_tx_pkts"));
        return count(n, w, iv.colOrNaN("x_net"), iv.flag("ok"));
    }

    /** F11 primary: retransmitted per sent segment, against x_net. */
    public static FieldValues f11Primary(Table iv, Config cfg) {
        return count(iv.colOrNaN("d_tcp_retrans"), iv.colOrNaN("d_tcp_outsegs"), iv.colOrNaN("x_net"), iv.flag("ok"));
    }

    // ------------------------------------------------------------------ link fields (monitor side)
    /** LINK: RTT of the monitor's outbound sockets against the target's x_net (columns x_target, ok_target). */
    public static FieldValues linkRtt(Table lk, Config cfg) {
        return cont(lk.colOrNaN("rtt_ms"), lk.colOrNaN("x_target"), lk.flag("ok_target"), null);
    }

    /** LINKR: retransmitted segments with segments sent as exposure. */
    public static FieldValues linkRetrans(Table lk, Config cfg) {
        return count(lk.colOrNaN("d_retrans"), lk.colOrNaN("d_segs"), lk.colOrNaN("x_target"), lk.flag("ok_target"));
    }

    // ------------------------------------------------------------------ registry (deployed variants only)
    /** A field variant as fields.py's Variant: id, name, kind, scope (node | link), peer flag, function. */
    public static final class Variant {
        public final String fid, name, kind, scope;
        public final boolean peer;
        private final java.util.function.BiFunction<Table, Config, FieldValues> fn;

        Variant(String fid, String name, String kind, String scope, boolean peer, java.util.function.BiFunction<Table, Config, FieldValues> fn) {
            this.fid = fid; this.name = name; this.kind = kind; this.scope = scope; this.peer = peer; this.fn = fn;
        }

        public FieldValues apply(Table t, Config cfg) { return fn.apply(t, cfg); }

        public String key() { return fid + "." + name; }
    }

    private static final List<Variant> REGISTRY = new ArrayList<>();

    static {
        REGISTRY.add(new Variant("F2", "primary", "cont", "node", false, Fields::f2Primary));
        REGISTRY.add(new Variant("F2", "peer", "cont", "node", true, Fields::f2Primary));
        REGISTRY.add(new Variant("F3", "primary", "cont", "node", false, Fields::f3Primary));
        REGISTRY.add(new Variant("F3", "peer", "cont", "node", true, Fields::f3Primary));
        REGISTRY.add(new Variant("F4", "primary", "count", "node", false, Fields::f4Primary));
        REGISTRY.add(new Variant("F5", "primary", "count", "node", false, Fields::f5Primary));
        REGISTRY.add(new Variant("F7", "primary", "cont", "node", false, Fields::f7Primary));
        REGISTRY.add(new Variant("F7", "peer", "cont", "node", true, Fields::f7Primary));
        REGISTRY.add(new Variant("D7", "primary", "cont", "node", false, Fields::d7Primary));
        REGISTRY.add(new Variant("D7", "peer", "cont", "node", true, Fields::d7Primary));
        REGISTRY.add(new Variant("F10", "primary", "count", "node", false, Fields::f10Primary));
        REGISTRY.add(new Variant("F11", "primary", "count", "node", false, Fields::f11Primary));
        REGISTRY.add(new Variant("LINK", "primary", "cont", "link", false, Fields::linkRtt));
        REGISTRY.add(new Variant("LINK", "peer", "cont", "link", true, Fields::linkRtt));
        REGISTRY.add(new Variant("LINKR", "primary", "count", "link", false, Fields::linkRetrans));
    }

    /** The deployed variant {@code fid.name}; throws for an alternative this build does not implement. */
    public static Variant variant(String fid, String name) {
        for (Variant v : REGISTRY) if (v.fid.equals(fid) && v.name.equals(name)) return v;
        throw new IllegalArgumentException("field variant not implemented: " + fid + "." + name);
    }

    public static List<Variant> registry() { return new ArrayList<>(REGISTRY); }
}
