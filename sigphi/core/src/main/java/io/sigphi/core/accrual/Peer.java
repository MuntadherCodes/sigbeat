package io.sigphi.core.accrual;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * The peer-relative rule of ktlib checks.PartSet (SPEC.md 2.3): each unit's residual minus the mean of the other
 * units' residuals at the same interval g, where at least peer_min peers are finite; else NaN. Peers are aligned by
 * exact g (numpy.searchsorted on each peer's sorted g, a hit when the value matches).
 */
public final class Peer {
    private Peer() {}

    /** checks.peer_groups: node scope = every other unit; link scope = the same monitor's other links. */
    public static Map<String, List<String>> groups(List<String> units, String scope) {
        Map<String, List<String>> out = new LinkedHashMap<>();
        for (String u : units) {
            List<String> peers = new ArrayList<>();
            for (String v : units) {
                if (v.equals(u)) continue;
                if ("node".equals(scope)) peers.add(v);
                else if (v.split(">")[0].equals(u.split(">")[0])) peers.add(v);
            }
            out.put(u, peers);
        }
        return out;
    }

    /** For each g of unit U, the index into peer V's rows with the same g, or -1 (PartSet.__init__ peers). */
    public static int[] alignIndex(double[] gV, double[] gU) {
        int[] idx = new int[gU.length];
        for (int i = 0; i < gU.length; i++) {
            if (gV.length == 0) { idx[i] = -1; continue; }
            int pos = searchsortedLeft(gV, gU[i]);
            pos = Math.min(Math.max(pos, 0), gV.length - 1);
            idx[i] = gV[pos] == gU[i] ? pos : -1;
        }
        return idx;
    }

    /** numpy.searchsorted(a, v, side="left") for sorted a. */
    public static int searchsortedLeft(double[] a, double v) {
        int lo = 0, hi = a.length;
        while (lo < hi) {
            int mid = (lo + hi) >>> 1;
            if (a[mid] < v) lo = mid + 1; else hi = mid;
        }
        return lo;
    }

    /**
     * PartSet.peer_transform: e_rel = e - mean(finite peer residuals at the same g) where the count of finite peers
     * is at least peerMin, else NaN. {@code e} and {@code g} are keyed by unit; rows sorted by g within a unit.
     */
    public static Map<String, double[]> transform(Map<String, double[]> e, Map<String, double[]> g, Map<String, List<String>> groups, int peerMin) {
        Map<String, double[]> res = new LinkedHashMap<>();
        for (String u : e.keySet()) {
            double[] gu = g.get(u), eu = e.get(u);
            int n = gu.length;
            List<String> peers = groups.get(u);
            if (peers == null || peers.isEmpty()) { res.put(u, nan(n)); continue; }
            double[] acc = new double[n];
            double[] cnt = new double[n];
            for (String v : peers) {
                double[] gv = g.get(v), ev = e.get(v);
                if (gv == null || ev == null) continue;
                int[] idx = alignIndex(gv, gu);
                for (int i = 0; i < n; i++) {
                    double x = idx[i] >= 0 ? ev[idx[i]] : Double.NaN;
                    if (!Double.isNaN(x) && !Double.isInfinite(x)) { acc[i] += x; cnt[i] += 1; }
                }
            }
            double[] out = new double[n];
            for (int i = 0; i < n; i++) out[i] = cnt[i] >= peerMin ? eu[i] - acc[i] / Math.max(cnt[i], 1) : Double.NaN;
            res.put(u, out);
        }
        return res;
    }

    /** Peers used per row (finite peer residuals at the same g), for the peers_used log of SPEC 1.5. */
    public static int[] peersUsed(String u, Map<String, double[]> e, Map<String, double[]> g, Map<String, List<String>> groups) {
        double[] gu = g.get(u);
        int[] cnt = new int[gu.length];
        for (String v : groups.getOrDefault(u, List.of())) {
            double[] gv = g.get(v), ev = e.get(v);
            if (gv == null) continue;
            int[] idx = alignIndex(gv, gu);
            for (int i = 0; i < cnt.length; i++) if (idx[i] >= 0 && !Double.isNaN(ev[idx[i]])) cnt[i]++;
        }
        return cnt;
    }

    private static double[] nan(int n) {
        double[] v = new double[n];
        java.util.Arrays.fill(v, Double.NaN);
        return v;
    }
}
