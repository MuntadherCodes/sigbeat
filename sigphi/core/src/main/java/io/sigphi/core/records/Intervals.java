package io.sigphi.core.records;

import io.sigphi.core.data.Table;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;

/**
 * ingest.records_to_intervals and derive_basic: boundary records -> one row per interval with the deltas of every
 * cumulative counter (a negative delta, a counter reset, is NaN), the gauges at the end boundary, dt, g, ok.
 */
public final class Intervals {
    private Intervals() {}

    public static Table build(RawReader.Loaded ld) {
        List<double[]> rows = ld.rows;
        if (rows.size() < 2) return new Table(0);
        ColumnIndex ci = ld.cols;
        int sc = ci.indexOf("s"), tc = ci.indexOf("t"), pc = ci.indexOf("pid");
        // drop_duplicates(subset="s", keep="last") on the t-sorted rows
        Map<Double, Integer> lastBy = new LinkedHashMap<>();
        for (int i = 0; i < rows.size(); i++) lastBy.put(ColumnIndex.get(rows.get(i), sc), i);
        List<Integer> keep = new ArrayList<>(lastBy.size());
        for (int i = 0; i < rows.size(); i++) if (lastBy.get(ColumnIndex.get(rows.get(i), sc)) == i) keep.add(i);
        int nB = keep.size();
        if (nB < 2) return new Table(0);
        int n = nB - 1;                                   // out = out.iloc[1:]
        Table out = new Table(n);
        double[] t0 = new double[n], t1 = new double[n], s0 = new double[n], dt = new double[n], g = new double[n], pidEnd = new double[n];
        boolean[] ok = new boolean[n];
        String[] devs = new String[n];
        for (int i = 0; i < n; i++) {
            double[] a = rows.get(keep.get(i)), b = rows.get(keep.get(i + 1));
            t0[i] = ColumnIndex.get(a, tc); t1[i] = ColumnIndex.get(b, tc); s0[i] = ColumnIndex.get(a, sc);
            dt[i] = t1[i] - t0[i];
            g[i] = Math.rint(s0[i] / 10.0);
            double pa = ColumnIndex.get(a, pc), pb = ColumnIndex.get(b, pc);
            boolean samePid = !Double.isNaN(pb) && pb == pa;
            String d1 = ld.dev.get(keep.get(i + 1)), d0 = ld.dev.get(keep.get(i));
            boolean sameDev = d1 == null || d1.equals(d0);
            ok[i] = samePid && sameDev && dt[i] >= 5 && dt[i] <= 15;
            pidEnd[i] = pb;
            devs[i] = d1;
        }
        out.set("t0", t0); out.set("t1", t1); out.set("s0", s0); out.set("dt", dt); out.set("g", g); out.set("pid", pidEnd);
        out.setFlag("ok", ok);
        out.setStr("dev", devs);
        for (String c : ci.names()) {
            if (c.equals("s") || c.equals("t") || c.equals("pid")) continue;
            int col = ci.indexOf(c);
            if (Flatten.GAUGES.contains(c)) continue;
            double[] d = new double[n];
            for (int i = 0; i < n; i++) {
                double x = ColumnIndex.get(rows.get(keep.get(i + 1)), col) - ColumnIndex.get(rows.get(keep.get(i)), col);
                d[i] = (x >= 0) ? x : Double.NaN;        // D.where(D >= 0): negative or NaN -> NaN
            }
            out.set("d_" + c, d);
        }
        for (String c : new TreeSet<>(Flatten.GAUGES)) {
            if (c.equals("s") || c.equals("t") || c.equals("pid") || c.equals("dev")) continue;
            Integer col = ci.lookup(c);
            if (col == null) continue;
            double[] end = new double[n];
            for (int i = 0; i < n; i++) end[i] = ColumnIndex.get(rows.get(keep.get(i + 1)), col);
            out.set(c, end);
        }
        double clk = 100.0;
        if (ld.hdr != null && ld.hdr.get("clk_tck") instanceof Number) clk = ((Number) ld.hdr.get("clk_tck")).doubleValue();
        double[] ct = new double[n];
        java.util.Arrays.fill(ct, clk);
        out.set("clk_tck", ct);
        return out;
    }

    /** ingest.derive_basic: req, client, local_reads, x_req, x_disk, x_net (the columns the fields and bins use). */
    public static void deriveBasic(Table iv) {
        int n = iv.n();
        double[] tr = iv.colOrNaN("d_j_tbl_read_count"), tw = iv.colOrNaN("d_j_tbl_write_count"),
            cr = iv.colOrNaN("d_j_cr_read_count"), cw = iv.colOrNaN("d_j_cr_write_count"), dt = iv.colOrNaN("dt");
        double[] req = new double[n], client = new double[n], local = new double[n], xreq = new double[n], xdisk = new double[n], xnet = new double[n];
        double[] dr = iv.colOrNaN("d_dm_reads"), dw = iv.colOrNaN("d_dm_writes"), tx = iv.colOrNaN("d_net_tx_pkts");
        for (int i = 0; i < n; i++) {
            req[i] = tr[i] + tw[i] + cr[i] + cw[i];
            client[i] = cr[i] + cw[i];
            local[i] = tr[i];
            xreq[i] = req[i] / dt[i];
            xdisk[i] = (dr[i] + dw[i]) / dt[i];
            xnet[i] = tx[i] / dt[i];
        }
        iv.set("req", req); iv.set("client", client); iv.set("local_reads", local);
        iv.set("x_req", xreq); iv.set("x_disk", xdisk); iv.set("x_net", xnet);
    }
}
