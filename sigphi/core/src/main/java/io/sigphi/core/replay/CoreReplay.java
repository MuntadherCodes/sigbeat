package io.sigphi.core.replay;

import io.sigphi.core.Config;
import io.sigphi.core.Json;
import io.sigphi.core.accrual.Cusum;
import io.sigphi.core.data.Table;
import io.sigphi.core.live.Core;
import io.sigphi.core.live.CoreConfig;
import io.sigphi.core.live.Records;
import io.sigphi.core.live.SlowVerdict;
import io.sigphi.core.live.VerdictSink;
import io.sigphi.core.model.ModelFile;
import io.sigphi.core.records.Links;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

/**
 * replay-raw --core: the archive's FA-set intervals streamed through the live core (SPEC.md 1.5), one core per
 * monitor, with every interval of g arriving 1.5 s after its end boundary, every link observation 0.1 s later and a
 * tick every second. Writes the per-unit CSVs in the batch format (node units from the first monitor's core, link
 * units from each monitor's own) and the counts by day of re-baselinings, adopted fields and learning updates.
 */
public final class CoreReplay {
    private CoreReplay() {}

    /** Keeps the interval records per unit (node units only for the first monitor's core: every core sees the same node rows) and the re-baselining records. */
    static final class UnitCollector implements VerdictSink {
        final Map<String, List<Records.IntervalRecord>> byUnit = new LinkedHashMap<>();
        final List<Records.Rebaseline> rebaselines = new ArrayList<>();
        final boolean nodeUnits;
        long slowTransitionsToS = 0, partial = 0;
        UnitCollector(boolean nodeUnits) { this.nodeUnits = nodeUnits; }
        @Override public void interval(Records.IntervalRecord r) {
            if (!nodeUnits && !r.unit.contains(">")) return;
            byUnit.computeIfAbsent(r.field + "/" + r.unit, k -> new ArrayList<>()).add(r);
        }
        @Override public void rebaseline(Records.Rebaseline r) { rebaselines.add(r); }
        @Override public void transition(Records.Transition t) { if ("slow".equals(t.which) && "S".equals(t.to)) slowTransitionsToS++; }
        @Override public void slow(SlowVerdict v) { if (v.partial) partial++; }
    }

    /** Run all monitors; returns per-monitor collectors and the per-day learning counts. */
    public static Map<String, Object> run(Config cfg, ModelFile model, String arm, Map<String, Table> ivDays, List<Links.Row> links,
                                          List<Integer> days, CoreConfig base, List<String> monitors, int threads, Path out) throws Exception {
        List<String> nodes = cfg.nodesOf(arm);
        // g -> day (any node's table) and the FA rows per node per g
        Map<Long, Integer> dayOf = new HashMap<>();
        Map<String, TreeMap<Long, Integer>> rowIndex = new LinkedHashMap<>();
        TreeSet<Long> allG = new TreeSet<>();
        for (String n : nodes) {
            Table t = ivDays.get(n);
            TreeMap<Long, Integer> idx = new TreeMap<>();
            double[] g = t.colOrNaN("g"), day = t.colOrNaN("day");
            boolean[] fa = t.flag("fa_set");
            for (int i = 0; i < t.n(); i++) {
                if (!fa[i] || Double.isNaN(day[i]) || !days.contains((int) day[i])) continue;
                idx.put((long) g[i], i);
                dayOf.put((long) g[i], (int) day[i]);
                allG.add((long) g[i]);
            }
            rowIndex.put(n, idx);
        }
        Map<String, Map<Long, List<Links.Row>>> linksByMonitorG = new HashMap<>();
        for (Links.Row r : links) linksByMonitorG.computeIfAbsent(r.monitor, k -> new HashMap<>()).computeIfAbsent((long) r.g, k -> new ArrayList<>()).add(r);
        ExecutorService pool = Executors.newFixedThreadPool(Math.max(1, Math.min(threads, monitors.size())));
        Map<String, Future<Object[]>> futures = new LinkedHashMap<>();
        for (String m : monitors) {
            final boolean firstMonitor = m.equals(monitors.get(0));
            futures.put(m, pool.submit(() -> {
                UnitCollector sink = new UnitCollector(firstMonitor);
                CoreConfig cc = copy(base);
                Core core = new Core(cc, cfg, model, arm, m, sink);
                Map<Integer, long[]> perDay = new TreeMap<>();            // day -> {rebaselines, adopted, learn updates}
                long prevLearn = 0, prevReb = 0, prevAdopt = 0;
                long firstG = allG.first(), lastG = allG.last();
                long tick = (firstG + 1) * 10_000L;                        // the first boundary
                for (long g = firstG; g <= lastG + cc.peerWaitIntervals + 1; g++) {
                    long boundary = (g + 1) * 10_000L;
                    long arrive = boundary + 1500;
                    // ticks up to and including the arrival second
                    while (tick <= arrive) { core.tick(tick); tick += 1000; }
                    if (allG.contains(g)) {
                        for (String n : nodes) {
                            Integer i = rowIndex.get(n).get(g);
                            if (i == null) continue;
                            core.onInterval(n, arrive, g, ivDays.get(n).select(new int[]{i}));
                        }
                        List<Links.Row> lr = linksByMonitorG.getOrDefault(m, Map.of()).get(g);
                        if (lr != null) for (Links.Row r : lr) if (nodes.contains(r.target)) core.onLink(r.target, arrive + 100, g, r.rttMs, r.dRetrans, r.dSegs);
                    }
                    // the rest of this interval's seconds
                    while (tick < boundary + 10_000L) { core.tick(tick); tick += 1000; }
                    Integer d = dayOf.get(g);
                    if (d != null) {
                        long[] c = perDay.computeIfAbsent(d, k -> new long[3]);
                        c[0] += core.rebaselines() - prevReb; c[1] += core.adoptedFields() - prevAdopt; c[2] += core.learnUpdates() - prevLearn;
                        prevReb = core.rebaselines(); prevAdopt = core.adoptedFields(); prevLearn = core.learnUpdates();
                    }
                }
                return new Object[]{sink, perDay, core};
            }));
        }
        Map<String, Object> summary = new LinkedHashMap<>();
        Map<String, Object> fieldsOut = new LinkedHashMap<>();
        Map<String, Object> counts = new LinkedHashMap<>();
        boolean first = true;
        for (String m : monitors) {
            Object[] r = futures.get(m).get();
            UnitCollector sink = (UnitCollector) r[0];
            @SuppressWarnings("unchecked") Map<Integer, long[]> perDay = (Map<Integer, long[]>) r[1];
            Core core = (Core) r[2];
            Map<String, Object> pd = new LinkedHashMap<>();
            for (Map.Entry<Integer, long[]> e : perDay.entrySet()) pd.put(String.valueOf(e.getKey()), Map.of("rebaselines", e.getValue()[0], "adopted_fields", e.getValue()[1], "learn_updates", e.getValue()[2]));
            Map<String, Object> cm = new LinkedHashMap<>();
            cm.put("by_day", pd); cm.put("rebaselines", core.rebaselines()); cm.put("adopted_fields", core.adoptedFields()); cm.put("learn_updates", core.learnUpdates());
            cm.put("dropped_late", core.droppedLate()); cm.put("duplicates", core.duplicates()); cm.put("deadline_evaluations", core.deadlineEvaluations());
            cm.put("partial_evaluations", core.partialEvaluations()); cm.put("stale_no_baseline", core.staleNoBaseline()); cm.put("slow_transitions_to_S", sink.slowTransitionsToS);
            List<Object> rebs = new ArrayList<>();
            for (Records.Rebaseline rb : sink.rebaselines) {
                Map<String, Object> x = new LinkedHashMap<>();
                x.put("t", rb.tMs); x.put("g", rb.g); x.put("day", dayOf.get(rb.g)); x.put("target", rb.target); x.put("attribution_before", rb.attributionBefore);
                x.put("adopted", new ArrayList<>(rb.adopted.keySet())); x.put("cleared", rb.cleared); x.put("suspicion_s", rb.suspicionS);
                rebs.add(x);
            }
            cm.put("rebaseline_records", rebs);
            counts.put(m, cm);
            for (Map.Entry<String, List<Records.IntervalRecord>> e : sink.byUnit.entrySet()) {
                String field = e.getKey().split("/")[0], unit = e.getKey().split("/")[1];
                boolean isLink = unit.contains(">");
                if (!isLink && !first) continue;                          // node units: the first monitor's core only
                List<Records.IntervalRecord> recs = e.getValue();
                double[] phi = new double[recs.size()];
                for (int i = 0; i < recs.size(); i++) phi[i] = recs.get(i).phi;
                int[] k2 = Cusum.excursions(phi, 2.0), k3 = Cusum.excursions(phi, 3.0);
                List<Double> alarmsG = new ArrayList<>();
                int evidence = 0;
                for (Records.IntervalRecord rr : recs) { if (rr.alarm) alarmsG.add((double) rr.g); if (!Double.isNaN(rr.ell)) evidence++; }
                Map<String, Object> uo = new LinkedHashMap<>();
                uo.put("rows", recs.size()); uo.put("h", recs.get(0).k * Math.log(10)); uo.put("k", recs.get(0).k);
                uo.put("alarms_g", alarmsG); uo.put("alarms", alarmsG.size()); uo.put("k2", k2.length); uo.put("k3", k3.length); uo.put("exposure", evidence);
                @SuppressWarnings("unchecked") Map<String, Object> fo = (Map<String, Object>) fieldsOut.computeIfAbsent(field + "/" + field, k -> {
                    Map<String, Object> f = new LinkedHashMap<>();
                    f.put("variant", cfg.variantOf(field)); f.put("units", new LinkedHashMap<String, Object>()); return f;
                });
                @SuppressWarnings("unchecked") Map<String, Object> units = (Map<String, Object>) fo.get("units");
                units.put(unit, uo);
                writeUnit(recs, dayOf, out.resolve("units").resolve(field + "__" + field + "__" + unit.replace(">", "-") + ".csv.gz"));
            }
            first = false;
        }
        pool.shutdown();
        summary.put("fields", fieldsOut);
        summary.put("counts", counts);
        return summary;
    }

    static CoreConfig copy(CoreConfig b) {
        CoreConfig c = new CoreConfig();
        c.intervalS = b.intervalS; c.tickMs = b.tickMs; c.peerMin = b.peerMin; c.peerWaitIntervals = b.peerWaitIntervals; c.peerExpectIntervals = b.peerExpectIntervals;
        c.attrMargin = b.attrMargin; c.hysteresis = b.hysteresis; c.loadBinsPct = b.loadBinsPct.clone();
        c.stopThreshold = b.stopThreshold; c.stopSampleSize = b.stopSampleSize; c.stopInitialMs = b.stopInitialMs; c.stopMaxIntervalMs = b.stopMaxIntervalMs; c.stopMaxLocalPauseMs = b.stopMaxLocalPauseMs;
        c.staleK = b.staleK; c.staleWindow = b.staleWindow; c.staleNMin = b.staleNMin; c.staleSigmaMin = b.staleSigmaMin; c.staleInPhiSlow = b.staleInPhiSlow; c.procK = b.procK;
        c.learnEnabled = b.learnEnabled; c.learnDriftRate = b.learnDriftRate; c.learnTauS = b.learnTauS;
        c.rebaseEnabled = b.rebaseEnabled; c.tRebaseS = b.tRebaseS; c.rebaseNMin = b.rebaseNMin; c.rebaseNBin = b.rebaseNBin;
        c.slowFields = new ArrayList<>(b.slowFields); c.reportOnlyFields = new ArrayList<>(b.reportOnlyFields); c.variantOf = new LinkedHashMap<>(b.variantOf);
        c.attributionResources = new LinkedHashMap<>(b.attributionResources); c.clkTck = b.clkTck; c.x100 = new LinkedHashMap<>(b.x100);
        c.recordIntervals = b.recordIntervals; c.baselines = new ArrayList<>(b.baselines);
        return c;
    }

    static String fmt(double d) {
        if (Double.isNaN(d)) return "";
        if (d == Math.rint(d) && Math.abs(d) < 1e15) return Long.toString((long) d);
        return Double.toString(d);
    }

    static void writeUnit(List<Records.IntervalRecord> recs, Map<Long, Integer> dayOf, Path p) throws IOException {
        Files.createDirectories(p.getParent());
        boolean cont = !Double.isNaN(recs.get(0).y) || Double.isNaN(recs.get(0).n);
        try (BufferedWriter w = new BufferedWriter(new java.io.OutputStreamWriter(new java.util.zip.GZIPOutputStream(Files.newOutputStream(p)), StandardCharsets.UTF_8), 1 << 16)) {
            w.write("g,day,bin,valid," + (cont ? "y,lnx,z" : "n,w,lnx") + ",e_raw,e,ell,G,phi,alarm,peers_used"); w.newLine();
            StringBuilder sb = new StringBuilder();
            for (Records.IntervalRecord r : recs) {
                sb.setLength(0);
                Integer d = dayOf.get(r.g);
                sb.append(r.g).append(',').append(d == null ? "" : d.toString()).append(',').append(r.bin).append(',').append(r.valid ? 1 : 0).append(',');
                if (cont) sb.append(fmt(r.y)).append(',').append(fmt(r.lnx)).append(',').append(fmt(r.z));
                else sb.append(fmt(r.n)).append(',').append(fmt(r.w)).append(',').append(fmt(r.lnx));
                sb.append(',').append(fmt(r.eRaw)).append(',').append(fmt(r.e)).append(',').append(fmt(r.ell)).append(',').append(fmt(r.G)).append(',')
                  .append(fmt(r.phi)).append(',').append(r.alarm ? 1 : 0).append(',').append(r.peersUsed < 0 ? "" : Integer.toString(r.peersUsed));
                w.write(sb.toString()); w.newLine();
            }
        }
    }

    public static void writeSummary(Map<String, Object> summary, Path p) throws IOException {
        Files.writeString(p, Json.write(summary) + "\n", StandardCharsets.UTF_8);
    }
}
