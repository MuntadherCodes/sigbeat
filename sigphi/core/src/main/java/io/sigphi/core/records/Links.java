package io.sigphi.core.records;

import io.sigphi.core.data.Table;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * ingest.link_intervals (monitor-side link rows from consecutive ss snapshots) and fields.link_frame (the join with
 * the target's interval row at the same g: x_target, ok_target, bin, day and the flags).
 */
public final class Links {
    private Links() {}

    public static final class Row {
        public String monitor, target;
        public double g, t0, t1, rttMs, dRetrans, dSegs;
    }

    /** One socket of an ss snapshot, compact. */
    public static final class Sock {
        public final String peerIp, dir;
        public final long lport, rport;
        public final double retrans, segsOut;
        public final Double rtt;
        Sock(String peerIp, String dir, long lport, long rport, double retrans, double segsOut, Double rtt) {
            this.peerIp = peerIp; this.dir = dir; this.lport = lport; this.rport = rport; this.retrans = retrans; this.segsOut = segsOut; this.rtt = rtt;
        }
    }

    /** The ss table of one boundary record. */
    public static final class Snapshot {
        public final double s, t;
        public final List<Sock> socks = new ArrayList<>();
        Snapshot(double s, double t) { this.s = s; this.t = t; }
    }

    static double num(Object o, double dflt) { return o instanceof Number ? ((Number) o).doubleValue() : dflt; }

    /** The compact snapshot of a parsed record, or null when it carries no "ss". */
    @SuppressWarnings("unchecked")
    public static Snapshot snapshot(Map<String, Object> rec) {
        Object ss = rec.get("ss");
        if (!(ss instanceof List)) return null;
        Snapshot snap = new Snapshot(num(rec.get("s"), Double.NaN), num(rec.get("t"), Double.NaN));
        for (Object so : (List<Object>) ss) {
            if (!(so instanceof Map)) continue;
            Map<String, Object> sock = (Map<String, Object>) so;
            Object peer = sock.get("peer");
            Object rt = sock.get("rtt");
            snap.socks.add(new Sock(peer == null ? null : peer.toString(), sock.get("dir") == null ? null : sock.get("dir").toString(),
                (long) num(sock.get("lport"), -1), (long) num(sock.get("rport"), -1), num(sock.get("retrans"), 0),
                num(sock.get("segs_out"), 0), rt instanceof Number ? ((Number) rt).doubleValue() : null));
        }
        return snap;
    }

    private static final class Entry {
        final double retrans, segsOut;
        final Double rtt;
        Entry(double retrans, double segsOut, Double rtt) { this.retrans = retrans; this.segsOut = segsOut; this.rtt = rtt; }
    }

    /** link_intervals: per interval and peer from the monitor's outbound internode sockets (remote port 7000). */
    public static List<Row> linkIntervals(List<Snapshot> snapshots, String monitor, Map<String, String> ipToNode, int port) {
        List<Map<String, Map<String, Entry>>> pers = new ArrayList<>();
        List<Snapshot> snaps = new ArrayList<>();
        for (Snapshot snap : snapshots) {
            if (snap == null) continue;
            Map<String, Map<String, Entry>> per = new LinkedHashMap<>();
            for (Sock sock : snap.socks) {
                String peer = sock.peerIp == null ? null : ipToNode.get(sock.peerIp);
                if (peer == null || peer.equals(monitor)) continue;
                boolean outbound = "out".equals(sock.dir) || sock.rport == port;
                if (!outbound) continue;
                String key = sock.lport + "," + sock.rport;
                per.computeIfAbsent(peer, k -> new LinkedHashMap<>()).put(key, new Entry(sock.retrans, sock.segsOut, sock.rtt));
            }
            pers.add(per);
            snaps.add(snap);
        }
        List<Row> rows = new ArrayList<>();
        for (int i = 1; i < snaps.size(); i++) {
            Snapshot a = snaps.get(i - 1), b = snaps.get(i);
            Map<String, Map<String, Entry>> pa = pers.get(i - 1), pb = pers.get(i);
            for (Map.Entry<String, Map<String, Entry>> e : pb.entrySet()) {
                String peer = e.getKey();
                Map<String, Entry> d1 = e.getValue();
                Map<String, Entry> d0 = pa.getOrDefault(peer, new HashMap<>());
                double dr = 0, ds = 0;
                int common = 0;
                List<Double> rtts = new ArrayList<>();
                for (Map.Entry<String, Entry> se : d1.entrySet()) {
                    Entry s1 = se.getValue(), s0 = d0.get(se.getKey());
                    if (s0 == null) continue;
                    if (s1.retrans >= s0.retrans && s1.segsOut >= s0.segsOut) {
                        dr += s1.retrans - s0.retrans;
                        ds += s1.segsOut - s0.segsOut;
                        common++;
                        if (s1.segsOut > s0.segsOut && s1.rtt != null) rtts.add(s1.rtt);
                    }
                }
                Row row = new Row();
                row.monitor = monitor; row.target = peer; row.g = Math.rint(a.s / 10.0); row.t0 = a.t; row.t1 = b.t;
                double sum = 0;
                for (double x : rtts) sum += x;
                row.rttMs = rtts.isEmpty() ? Double.NaN : sum / rtts.size();
                row.dRetrans = common > 0 ? dr : Double.NaN;
                row.dSegs = common > 0 ? ds : Double.NaN;
                rows.add(row);
            }
        }
        return rows;
    }

    /** ingest: with days given, keep only link rows whose g is an interval of the monitor's own table. */
    public static List<Row> keepKnownG(List<Row> rows, Table monitorIv) {
        Set<Double> gs = new HashSet<>();
        for (double g : monitorIv.colOrNaN("g")) gs.add(g);
        List<Row> out = new ArrayList<>();
        for (Row r : rows) if (gs.contains(r.g)) out.add(r);
        return out;
    }

    /**
     * fields.link_frame: join each row with the target's interval at the same g (how="left"): x_target, ok_target,
     * usable, fa_set, bin, day, seq, level_pct, step_start, transient, in_repair, hot_any, load_pct. Missing join ->
     * ok_target/usable/fa_set false, bin -1, day NaN (then dropped by the day filter).
     */
    public static Table linkFrame(List<Row> rows, Map<String, Table> intervalsByNode) {
        int n = rows.size();
        Table t = new Table(n);
        String[] mon = new String[n], tgt = new String[n];
        double[] g = new double[n], t0 = new double[n], t1 = new double[n], rtt = new double[n], dr = new double[n], ds = new double[n];
        double[] xT = Table.nan(n), bin = new double[n], day = Table.nan(n), seq = Table.nan(n), level = Table.nan(n),
            stepStart = Table.nan(n), loadPct = Table.nan(n);
        boolean[] okT = new boolean[n], usable = new boolean[n], fa = new boolean[n], tr = new boolean[n], rep = new boolean[n], hotAny = new boolean[n];
        Map<String, Map<Double, Integer>> index = new HashMap<>();
        for (int i = 0; i < n; i++) {
            Row r = rows.get(i);
            mon[i] = r.monitor; tgt[i] = r.target; g[i] = r.g; t0[i] = r.t0; t1[i] = r.t1; rtt[i] = r.rttMs; dr[i] = r.dRetrans; ds[i] = r.dSegs;
            bin[i] = -1;
            Table T = intervalsByNode.get(r.target);
            if (T == null) continue;
            Map<Double, Integer> ix = index.computeIfAbsent(r.target, k -> {
                Map<Double, Integer> m = new HashMap<>();
                double[] gg = T.colOrNaN("g");
                for (int j = 0; j < gg.length; j++) m.put(gg[j], j);      // g is unique per node table
                return m;
            });
            Integer j = ix.get(r.g);
            if (j == null) continue;
            xT[i] = T.colOrNaN("x_net")[j];
            okT[i] = T.flag("ok")[j];
            usable[i] = T.flag("usable")[j];
            fa[i] = T.flag("fa_set")[j];
            bin[i] = T.has("bin") ? T.col("bin")[j] : -1;
            day[i] = T.colOrNaN("day")[j];
            seq[i] = T.colOrNaN("seq")[j];
            level[i] = T.colOrNaN("level_pct")[j];
            stepStart[i] = T.colOrNaN("step_start")[j];
            loadPct[i] = T.colOrNaN("load_pct")[j];
            tr[i] = T.flag("transient")[j];
            rep[i] = T.flag("in_repair")[j];
            hotAny[i] = T.flag("hot_any")[j];
        }
        t.setStr("monitor", mon); t.setStr("target", tgt);
        t.set("g", g); t.set("t0", t0); t.set("t1", t1); t.set("rtt_ms", rtt); t.set("d_retrans", dr); t.set("d_segs", ds);
        t.set("x_target", xT); t.set("bin", bin); t.set("day", day); t.set("seq", seq); t.set("level_pct", level);
        t.set("step_start", stepStart); t.set("load_pct", loadPct);
        t.setFlag("ok_target", okT); t.setFlag("usable", usable); t.setFlag("fa_set", fa); t.setFlag("transient", tr);
        t.setFlag("in_repair", rep); t.setFlag("hot_any", hotAny);
        return t;
    }
}
