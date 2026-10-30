package io.sigphi.core.records;

import io.sigphi.core.Json;
import io.sigphi.core.data.Table;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

/** ingest.load_steps, load_repairs, attach_steps, day_window: the runner's schedule attached to the intervals. */
public final class Steps {
    private Steps() {}

    public static final class Step {
        public String arm, seg, mix, phase, hotspotNode;
        public int day = -1, seq = -1;
        public double levelPct = Double.NaN, start, end, plannedEnd;
        public boolean idle, hotspot;
    }

    public static final class Repair {
        public String arm, node;
        public int day;
        public double start, end;                 // end NaN = unknown (flags two hours)
    }

    static double num(Object o) { return o instanceof Number ? ((Number) o).doubleValue() : Double.NaN; }

    /** Every steps.jsonl under the runner directory (recursive), sorted by (arm, start); start/end fall back to the plan. */
    public static List<Step> loadSteps(Path runnerDir) throws IOException {
        List<Step> out = new ArrayList<>();
        List<Path> files = new ArrayList<>();
        try (Stream<Path> w = Files.walk(runnerDir)) {
            w.filter(p -> p.getFileName().toString().equals("steps.jsonl")).forEach(files::add);
        }
        files.sort(Comparator.comparing(Path::toString));
        for (Path p : files) {
            for (String line : Files.readAllLines(p, StandardCharsets.UTF_8)) {
                line = line.trim();
                if (line.isEmpty()) continue;
                Map<String, Object> r = Json.parseObject(line);
                Step s = new Step();
                s.arm = String.valueOf(r.get("arm"));
                s.day = (int) num(r.get("day"));
                s.seq = (int) num(r.get("seq"));
                s.seg = r.get("seg") == null ? null : r.get("seg").toString();
                s.levelPct = num(r.get("level_pct"));
                s.mix = r.get("mix") == null ? null : r.get("mix").toString();
                s.idle = Boolean.TRUE.equals(r.get("idle"));
                s.hotspot = Boolean.TRUE.equals(r.get("hotspot"));
                s.phase = r.get("phase") == null ? "" : r.get("phase").toString();
                s.hotspotNode = r.get("hotspot_node") == null ? null : r.get("hotspot_node").toString();
                double start = num(r.get("start")), end = num(r.get("end"));
                s.start = Double.isNaN(start) ? num(r.get("planned_start")) : start;
                s.plannedEnd = num(r.get("planned_end"));
                s.end = Double.isNaN(end) ? s.plannedEnd : end;
                out.add(s);
            }
        }
        out.sort(Comparator.comparing((Step s) -> s.arm).thenComparingDouble(s -> s.start));
        return out;
    }

    /** load_repairs: one window per (arm, day, node, start); an unmatched start flags two hours. */
    public static List<Repair> loadRepairs(Path runnerDir) throws IOException {
        Map<String, Repair> byKey = new LinkedHashMap<>();
        List<Path> files = new ArrayList<>();
        try (Stream<Path> w = Files.walk(runnerDir)) {
            w.filter(p -> p.getFileName().toString().equals("repairs.jsonl")).forEach(files::add);
        }
        files.sort(Comparator.comparing(Path::toString));
        for (Path p : files) {
            for (String line : Files.readAllLines(p, StandardCharsets.UTF_8)) {
                line = line.trim();
                if (line.isEmpty()) continue;
                Map<String, Object> r = Json.parseObject(line);
                Repair rp = new Repair();
                rp.arm = String.valueOf(r.get("arm"));
                rp.day = (int) num(r.get("day"));
                rp.node = String.valueOf(r.get("node"));
                rp.start = num(r.get("start"));
                rp.end = num(r.get("end"));
                String key = rp.arm + "|" + rp.day + "|" + rp.node + "|" + rp.start;
                Repair prev = byKey.get(key);
                // sort_values("end", na_position="first").drop_duplicates(keep="last"): the row with the largest end wins
                if (prev == null || Double.isNaN(prev.end) || (!Double.isNaN(rp.end) && rp.end >= prev.end)) byKey.put(key, rp);
            }
        }
        return new ArrayList<>(byKey.values());
    }

    /** day_window: earliest start and latest planned end of the given days' steps, or null. */
    public static double[] dayWindow(List<Step> steps, List<Integer> days) {
        double lo = Double.POSITIVE_INFINITY, hi = Double.NEGATIVE_INFINITY;
        for (Step s : steps) {
            if (!days.contains(s.day)) continue;
            lo = Math.min(lo, s.start);
            double e = Double.isNaN(s.plannedEnd) ? s.end : s.plannedEnd;
            hi = Math.max(hi, e);
        }
        return Double.isInfinite(lo) ? null : new double[]{lo, hi};
    }

    /** attach_steps: each interval takes the step at its midpoint; the flags transient, excluded, in_repair, hot. */
    public static void attach(Table iv, List<Step> steps, List<Repair> repairs, String arm, String node, double transientS) {
        int n = iv.n();
        double[] t0 = iv.col("t0"), t1 = iv.col("t1");
        List<Step> S = new ArrayList<>();
        for (Step s : steps) if (s.arm.equals(arm)) S.add(s);
        S.sort(Comparator.comparingDouble(s -> s.start));
        double[] starts = new double[S.size()], ends = new double[S.size()];
        for (int i = 0; i < S.size(); i++) { starts[i] = S.get(i).start; ends[i] = S.get(i).end; }
        double[] day = new double[n], seq = new double[n], level = new double[n], stepStart = new double[n];
        String[] seg = new String[n], mix = new String[n], phase = new String[n];
        boolean[] idle = new boolean[n], hot = new boolean[n], hotAny = new boolean[n], transientF = new boolean[n],
            excluded = new boolean[n], inRepair = new boolean[n];
        for (int i = 0; i < n; i++) {
            day[i] = -1; seq[i] = -1; level[i] = Double.NaN; seg[i] = "none"; mix[i] = "none"; phase[i] = ""; stepStart[i] = Double.NaN;
            if (!S.isEmpty()) {
                double tm = (t0[i] + t1[i]) / 2;
                int k = searchsortedRight(starts, tm) - 1;
                int kk = Math.min(Math.max(k, 0), S.size() - 1);
                boolean inside = k >= 0 && tm < ends[kk];
                if (inside) {
                    Step s = S.get(kk);
                    day[i] = s.day; seq[i] = s.seq; seg[i] = s.seg == null ? "none" : s.seg; level[i] = s.levelPct;
                    mix[i] = s.mix == null ? "none" : s.mix; idle[i] = s.idle; phase[i] = s.phase;
                    hot[i] = s.hotspot && node.equals(s.hotspotNode);
                    hotAny[i] = s.hotspot;
                    stepStart[i] = starts[kk];
                }
            }
            transientF[i] = (t0[i] - stepStart[i]) < transientS;                        // NaN -> false
            excluded[i] = !"normal".equals(mix[i]) || "buffer".equals(seg[i]) || "none".equals(seg[i]) || idle[i];
        }
        for (Repair r : repairs) {
            if (r.arm != null && !r.arm.equals(arm)) continue;
            if (Double.isNaN(r.start)) continue;
            double en = Double.isNaN(r.end) ? r.start + 7200 : r.end;
            for (int i = 0; i < n; i++) if (t1[i] > r.start && t0[i] < en) inRepair[i] = true;
        }
        iv.set("day", day); iv.set("seq", seq); iv.set("level_pct", level); iv.set("step_start", stepStart);
        iv.setStr("seg", seg); iv.setStr("mix", mix); iv.setStr("phase", phase);
        iv.setFlag("idle", idle); iv.setFlag("hot", hot); iv.setFlag("hot_any", hotAny); iv.setFlag("transient", transientF);
        iv.setFlag("excluded", excluded); iv.setFlag("in_repair", inRepair);
    }

    /** numpy.searchsorted(a, v, side="right"). */
    static int searchsortedRight(double[] a, double v) {
        int lo = 0, hi = a.length;
        while (lo < hi) {
            int mid = (lo + hi) >>> 1;
            if (a[mid] <= v) lo = mid + 1; else hi = mid;
        }
        return lo;
    }
}
