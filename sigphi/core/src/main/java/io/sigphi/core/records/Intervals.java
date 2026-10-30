package io.sigphi.core.records;

import io.sigphi.core.data.Table;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;

/**
 * ingest.records_to_intervals and derive_basic: boundary records -> one row per interval with the deltas of every
 * cumulative counter (a negative delta, a counter reset, is NaN), the gauges at the end boundary, dt, g, ok.
 */
public final class Intervals {
    private Intervals() {}

    @SuppressWarnings("unchecked")
    public static Table build(List<Map<String, Object>> records, Map<String, Object> hdr, String iface) {
        if (records.size() < 2) return new Table(0);
        Map<String, Object> devices = hdr != null && hdr.get("devices") instanceof Map ? (Map<String, Object>) hdr.get("devices") : null;
        List<Flatten.Row> rows = new ArrayList<>(records.size());
        for (Map<String, Object> r : records) rows.add(Flatten.flatten(r, devices, iface));
        // drop_duplicates(subset="s", keep="last") on the t-sorted rows
        Map<Double, Integer> lastBy = new LinkedHashMap<>();
        for (int i = 0; i < rows.size(); i++) lastBy.put(rows.get(i).num.get("s"), i);
        List<Flatten.Row> B = new ArrayList<>(lastBy.size());
        for (int i = 0; i < rows.size(); i++) if (lastBy.get(rows.get(i).num.get("s")) == i) B.add(rows.get(i));
        int nB = B.size();
        if (nB < 2) return new Table(0);
        // the union of columns, in first-seen order (pandas DataFrame(rows))
        LinkedHashSet<String> cols = new LinkedHashSet<>();
        for (Flatten.Row r : B) cols.addAll(r.num.keySet());
        int n = nB - 1;                               // out = out.iloc[1:]
        Table out = new Table(n);
        double[] t = colOf(B, "t"), s = colOf(B, "s"), pid = colOf(B, "pid");
        double[] t0 = new double[n], t1 = new double[n], s0 = new double[n], dt = new double[n], g = new double[n];
        boolean[] ok = new boolean[n];
        for (int i = 0; i < n; i++) {
            t0[i] = t[i]; t1[i] = t[i + 1]; s0[i] = s[i];
            dt[i] = t1[i] - t0[i];
            g[i] = Math.rint(s0[i] / 10.0);
            boolean samePid = !Double.isNaN(pid[i + 1]) && pid[i + 1] == pid[i];
            String d1 = B.get(i + 1).dev, d0 = B.get(i).dev;
            boolean sameDev = d1 == null || d1.equals(d0);
            ok[i] = samePid && sameDev && dt[i] >= 5 && dt[i] <= 15;
        }
        out.set("t0", t0); out.set("t1", t1); out.set("s0", s0); out.set("dt", dt); out.set("g", g);
        out.setFlag("ok", ok);
        for (String c : cols) {
            if (c.equals("s") || c.equals("t")) continue;
            double[] v = colOf(B, c);
            if (Flatten.GAUGES.contains(c)) continue;
            double[] d = new double[n];
            for (int i = 0; i < n; i++) {
                double x = v[i + 1] - v[i];
                d[i] = (x >= 0) ? x : Double.NaN;      // D.where(D >= 0): negative or NaN -> NaN
            }
            out.set("d_" + c, d);
        }
        for (String c : new TreeSet<>(Flatten.GAUGES)) {
            if (c.equals("s") || c.equals("t") || c.equals("pid") || c.equals("dev")) continue;
            if (!cols.contains(c)) continue;
            double[] v = colOf(B, c);
            double[] end = new double[n];
            for (int i = 0; i < n; i++) end[i] = v[i + 1];
            out.set(c, end);
        }
        double clk = 100.0;
        if (hdr != null && hdr.get("clk_tck") instanceof Number) clk = ((Number) hdr.get("clk_tck")).doubleValue();
        double[] ct = new double[n];
        java.util.Arrays.fill(ct, clk);
        out.set("clk_tck", ct);
        String[] devs = new String[n];
        for (int i = 0; i < n; i++) devs[i] = B.get(i + 1).dev;
        out.setStr("dev", devs);
        double[] pidEnd = new double[n];
        for (int i = 0; i < n; i++) pidEnd[i] = pid[i + 1];
        out.set("pid", pidEnd);
        return out;
    }

    private static double[] colOf(List<Flatten.Row> rows, String c) {
        double[] v = new double[rows.size()];
        for (int i = 0; i < v.length; i++) {
            Double d = rows.get(i).num.get(c);
            v[i] = d == null ? Double.NaN : d;
        }
        return v;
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
