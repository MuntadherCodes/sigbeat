package io.sigphi.core.replay;

import io.sigphi.core.codec.Signature;
import io.sigphi.core.codec.U16h;
import io.sigphi.core.data.Table;

/**
 * The agent side of SPEC.md section 3: the fourteen signature quantities of an interval from the raw deltas, and
 * the monitor side: the interval table a monitor reconstructs from the decoded quantities (the "through the codec"
 * path of the equivalence test). Both paths feed the same field functions.
 */
public final class Quantities {
    private Quantities() {}

    /** The fourteen quantities of row i (agent rounding: centiseconds, microseconds, integer counts); NaN = absent. */
    public static double[] fromRaw(Table iv, int i) {
        double clk = iv.colOrNaN("clk_tck")[i];
        double[] q = new double[Signature.NFIELDS];
        q[Signature.F_REQ] = iv.colOrNaN("req")[i];
        q[Signature.F_CPU_CS] = Math.rint((iv.colOrNaN("d_proc_ut")[i] + iv.colOrNaN("d_proc_st")[i]) * 100.0 / clk);
        q[Signature.F_RQ_WAIT_US] = Math.rint(iv.colOrNaN("d_thr_all_wait")[i] / 1000.0);
        q[Signature.F_STEAL_CS] = Math.rint(iv.colOrNaN("d_cpu_steal")[i] * 100.0 / clk);
        q[Signature.F_BUSY_CS] = Math.rint((iv.colOrNaN("d_cpu_user")[i] + iv.colOrNaN("d_cpu_nice")[i] + iv.colOrNaN("d_cpu_sys")[i] + iv.colOrNaN("d_cpu_steal")[i]) * 100.0 / clk);
        q[Signature.F_MAJFLT_SWAPIN] = iv.colOrNaN("d_vm_pgmajfault")[i] + iv.colOrNaN("d_vm_pswpin")[i];
        q[Signature.F_DM_IOS] = iv.colOrNaN("d_dm_reads")[i] + iv.colOrNaN("d_dm_writes")[i];
        q[Signature.F_DM_MS] = iv.colOrNaN("d_dm_rms")[i] + iv.colOrNaN("d_dm_wms")[i];
        q[Signature.F_DM_SECT] = iv.colOrNaN("d_dm_rsect")[i] + iv.colOrNaN("d_dm_wsect")[i];
        q[Signature.F_TX_PKTS] = iv.colOrNaN("d_net_tx_pkts")[i];
        q[Signature.F_RX_PKTS] = iv.colOrNaN("d_net_rx_pkts")[i];
        q[Signature.F_NET_ERRS_DROPS] = iv.colOrNaN("d_net_rx_errs")[i] + iv.colOrNaN("d_net_tx_errs")[i] + iv.colOrNaN("d_net_rx_drop")[i] + iv.colOrNaN("d_net_tx_drop")[i];
        q[Signature.F_TCP_RETRANS] = iv.colOrNaN("d_tcp_retrans")[i];
        q[Signature.F_TCP_OUTSEGS] = iv.colOrNaN("d_tcp_outsegs")[i];
        return q;
    }

    /** dt in milliseconds as the agent sends it. */
    public static int dtMs(double dtSeconds) {
        if (Double.isNaN(dtSeconds) || dtSeconds < 0) return -1;
        long ms = Math.round(dtSeconds * 1000.0);
        return ms > 65534 ? -1 : (int) ms;
    }

    /**
     * The monitor's interval table after encode -> decode of every row: the raw delta columns the field functions
     * read are rebuilt from the decoded quantities (the sums collapse into one column, the others are zero), dt from
     * the millisecond code, and req / x_req / x_net recomputed; ok, flags and clk_tck are carried unchanged. An
     * invalid interval (ok false) is sent with every quantity absent (SPEC 1.2).
     */
    public static Table throughCodec(Table iv) {
        int n = iv.n();
        Table out = new Table(n);
        for (String c : iv.numColumns()) out.set(c, iv.col(c).clone());
        for (String c : iv.strColumns()) out.setStr(c, iv.strCol(c).clone());
        double[] clk = iv.colOrNaN("clk_tck"), dt = iv.colOrNaN("dt");
        boolean[] ok = iv.flag("ok");
        double[] z = new double[n];
        double[][] q = new double[Signature.NFIELDS][n];
        double[] dtDec = new double[n];
        int[] ages = {0, 0, 0, 0};
        for (int i = 0; i < n; i++) {
            double[] raw = fromRaw(iv, i);
            if (!ok[i]) java.util.Arrays.fill(raw, Double.NaN);
            Signature s = Signature.decode(Signature.encode(0, dtMs(dt[i]), ages, raw));
            for (int f = 0; f < Signature.NFIELDS; f++) q[f][i] = s.q[f];
            dtDec[i] = s.dtMs < 0 ? Double.NaN : s.dtMs / 1000.0;
        }
        out.set("dt", dtDec);
        out.set("req", q[Signature.F_REQ]);
        double[] ut = new double[n], steal = new double[n], user = new double[n], wait = new double[n];
        for (int i = 0; i < n; i++) {
            ut[i] = q[Signature.F_CPU_CS][i] * clk[i] / 100.0;
            wait[i] = q[Signature.F_RQ_WAIT_US][i] * 1000.0;
            steal[i] = q[Signature.F_STEAL_CS][i] * clk[i] / 100.0;
            user[i] = q[Signature.F_BUSY_CS][i] * clk[i] / 100.0 - steal[i];
        }
        out.set("d_proc_ut", ut); out.set("d_proc_st", z.clone());
        out.set("d_thr_all_wait", wait);
        out.set("d_cpu_steal", steal); out.set("d_cpu_user", user); out.set("d_cpu_nice", z.clone()); out.set("d_cpu_sys", z.clone());
        out.set("d_vm_pgmajfault", q[Signature.F_MAJFLT_SWAPIN]); out.set("d_vm_pswpin", z.clone());
        out.set("d_dm_reads", q[Signature.F_DM_IOS]); out.set("d_dm_writes", z.clone());
        out.set("d_dm_rms", q[Signature.F_DM_MS]); out.set("d_dm_wms", z.clone());
        out.set("d_dm_rsect", q[Signature.F_DM_SECT]); out.set("d_dm_wsect", z.clone());
        out.set("d_net_tx_pkts", q[Signature.F_TX_PKTS]); out.set("d_net_rx_pkts", q[Signature.F_RX_PKTS]);
        out.set("d_net_rx_errs", q[Signature.F_NET_ERRS_DROPS]); out.set("d_net_tx_errs", z.clone());
        out.set("d_net_rx_drop", z.clone()); out.set("d_net_tx_drop", z.clone());
        out.set("d_tcp_retrans", q[Signature.F_TCP_RETRANS]); out.set("d_tcp_outsegs", q[Signature.F_TCP_OUTSEGS]);
        double[] xreq = new double[n], xnet = new double[n];
        for (int i = 0; i < n; i++) { xreq[i] = q[Signature.F_REQ][i] / dtDec[i]; xnet[i] = q[Signature.F_TX_PKTS][i] / dtDec[i]; }
        out.set("x_req", xreq); out.set("x_net", xnet);
        // the sl_* (loop device) columns are not carried: D7 is absent through the codec
        for (String c : new String[]{"d_sl_reads", "d_sl_writes", "d_sl_rms", "d_sl_wms", "d_sl_rsect", "d_sl_wsect"}) if (out.has(c)) out.set(c, Table.nan(n));
        return out;
    }

    /**
     * The monitor's one-row interval table from a decoded signature (SPEC 2.2 note b): the delta columns the field
     * functions read, rebuilt from the fourteen quantities with the model's clk_tck; dt from the millisecond code;
     * req, x_req and x_net; ok from dt's validity (an invalid interval was sent with every quantity absent).
     */
    public static Table rowFromSignature(Signature s, double clkTck) {
        Table row = new Table(1);
        double dt = s.dtMs < 0 ? Double.NaN : s.dtMs / 1000.0;
        double[] q = s.q;
        row.set("dt", new double[]{dt});
        row.set("clk_tck", new double[]{clkTck});
        row.setFlag("ok", new boolean[]{s.dtValid()});
        row.set("req", new double[]{q[Signature.F_REQ]});
        row.set("d_proc_ut", new double[]{q[Signature.F_CPU_CS] * clkTck / 100.0}); row.set("d_proc_st", new double[]{0.0});
        row.set("d_thr_all_wait", new double[]{q[Signature.F_RQ_WAIT_US] * 1000.0});
        double steal = q[Signature.F_STEAL_CS] * clkTck / 100.0;
        row.set("d_cpu_steal", new double[]{steal}); row.set("d_cpu_user", new double[]{q[Signature.F_BUSY_CS] * clkTck / 100.0 - steal});
        row.set("d_cpu_nice", new double[]{0.0}); row.set("d_cpu_sys", new double[]{0.0});
        row.set("d_vm_pgmajfault", new double[]{q[Signature.F_MAJFLT_SWAPIN]}); row.set("d_vm_pswpin", new double[]{0.0});
        row.set("d_dm_reads", new double[]{q[Signature.F_DM_IOS]}); row.set("d_dm_writes", new double[]{0.0});
        row.set("d_dm_rms", new double[]{q[Signature.F_DM_MS]}); row.set("d_dm_wms", new double[]{0.0});
        row.set("d_dm_rsect", new double[]{q[Signature.F_DM_SECT]}); row.set("d_dm_wsect", new double[]{0.0});
        row.set("d_net_tx_pkts", new double[]{q[Signature.F_TX_PKTS]}); row.set("d_net_rx_pkts", new double[]{q[Signature.F_RX_PKTS]});
        row.set("d_net_rx_errs", new double[]{q[Signature.F_NET_ERRS_DROPS]}); row.set("d_net_tx_errs", new double[]{0.0});
        row.set("d_net_rx_drop", new double[]{0.0}); row.set("d_net_tx_drop", new double[]{0.0});
        row.set("d_tcp_retrans", new double[]{q[Signature.F_TCP_RETRANS]}); row.set("d_tcp_outsegs", new double[]{q[Signature.F_TCP_OUTSEGS]});
        row.set("x_req", new double[]{q[Signature.F_REQ] / dt}); row.set("x_net", new double[]{q[Signature.F_TX_PKTS] / dt});
        return row;
    }

    /** The largest encodable value, for diagnostics. */
    public static double maxValue() { return U16h.MAX_VALUE; }
}
