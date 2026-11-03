package io.sigphi.core.live;

import io.sigphi.core.Json;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * The core's durable state as JSON (SPEC.md 1.1 "State"): per target the CUSUMs (G, armed, suspicion, adjacency
 * memory, offsets, shadows), Φ_stop's windows and guard, φ_stale's window, the bookkeeping. Intervals that are
 * pending (received, not yet evaluated) are not saved: at most a couple, re-sent by the next stamps' peers.
 */
public final class StateFile {
    private StateFile() {}

    static long lng(Object o) { return o == null ? Long.MIN_VALUE : ((Number) o).longValue(); }

    static long lngOr(Object o, long dflt) { return o == null ? dflt : ((Number) o).longValue(); }

    static double dbl(Object o) { return o == null ? Double.NaN : ((Number) o).doubleValue(); }

    @SuppressWarnings("unchecked")
    static double[] arr(Object o) {
        if (!(o instanceof List)) return new double[0];
        List<Object> l = (List<Object>) o;
        double[] v = new double[l.size()];
        for (int i = 0; i < v.length; i++) v[i] = l.get(i) == null ? Double.NaN : ((Number) l.get(i)).doubleValue();
        return v;
    }

    static List<Object> list(double[] v) {
        List<Object> l = new ArrayList<>(v.length);
        for (double d : v) l.add(Double.isNaN(d) ? null : d);
        return l;
    }

    public static Map<String, Object> snapshot(Core core) {
        Map<String, Object> root = new LinkedHashMap<>();
        root.put("monitor", core.monitor);
        root.put("arm", core.arm);
        root.put("last_tick_ms", core.lastTickMs);
        Map<String, Object> counters = new LinkedHashMap<>();
        counters.put("dropped_late", core.droppedLate); counters.put("duplicates", core.duplicates); counters.put("dropped_late_links", core.droppedLateLinks);
        counters.put("deadline_evaluations", core.deadlineEvaluations); counters.put("partial_evaluations", core.partialEvaluations); counters.put("stale_no_baseline", core.staleNoBaseline);
        counters.put("rebaselines", core.rebaselines); counters.put("adopted_fields", core.adoptedFields); counters.put("learn_updates", core.learnUpdates);
        counters.put("late_source", core.lateSource); counters.put("hook_silent", core.hookSilentCount); counters.put("agent_down", core.agentDownCount); counters.put("removed", core.removed); counters.put("forced", core.forced);
        root.put("hook_silent_now", core.hookSilent); root.put("agent_down_now", core.agentDown);
        root.put("counters", counters);
        Map<String, Object> stop = new LinkedHashMap<>();
        stop.put("last_interpret", core.stop.lastInterpret()); stop.put("last_pause", core.stop.lastPause()); stop.put("started", core.stop.started());
        Map<String, Object> windows = new LinkedHashMap<>();
        for (Map.Entry<String, StopWindow> e : core.stop.windows().entrySet()) {
            Map<String, Object> w = new LinkedHashMap<>();
            List<Object> iv = new ArrayList<>();
            for (long x : e.getValue().intervals()) iv.add(x);
            w.put("intervals", iv); w.put("t_last", e.getValue().tLast());
            windows.put(e.getKey(), w);
        }
        stop.put("windows", windows);
        root.put("stop", stop);
        Map<String, Object> targets = new LinkedHashMap<>();
        for (Core.Target t : core.targets.values()) {
            Map<String, Object> tm = core.snapshotTarget(t);
            Map<String, Object> fields = new LinkedHashMap<>();
            for (FieldState fs : core.allFields(t)) fields.put(fs.field + "|" + fs.unit, field(fs));
            tm.put("fields", fields);
            targets.put(t.name, tm);
        }
        root.put("targets", targets);
        return root;
    }

    static Map<String, Object> field(FieldState fs) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("G", fs.G); m.put("armed", fs.armed); m.put("phi", fs.phi); m.put("suspicion_start_ms", fs.suspicionStartMs);
        m.put("peak_excess", Double.isInfinite(fs.peakExcess) ? null : fs.peakExcess);
        m.put("alarm_at_onset", fs.alarmAtOnset); m.put("pre_state", fs.preState); m.put("pre_state_g", fs.preStateG);
        m.put("last_g", Double.isNaN(fs.lastG) ? null : fs.lastG); m.put("last_e", Double.isNaN(fs.lastE) ? null : fs.lastE); m.put("last_ok", fs.lastOk);
        m.put("evaluated", fs.evaluated); m.put("evidence", fs.evidence); m.put("last_evidence_g", fs.lastEvidenceG);
        m.put("offsets", list(fs.offsets));
        m.put("learn_updates", fs.learnUpdates); m.put("learn_max_step", fs.learnMaxStep);
        List<Object> shadow = new ArrayList<>();
        for (int b = 0; b < fs.shadowCount.length; b++) {
            Map<String, Object> sb = new LinkedHashMap<>();
            sb.put("count", fs.shadowCount[b]);
            if (fs.cont) { List<Object> l = new ArrayList<>(fs.shadowE[b]); sb.put("e", l); }
            else { sb.put("sum_n", fs.shadowSumN[b]); sb.put("sum_mu", fs.shadowSumMu[b]); }
            shadow.add(sb);
        }
        m.put("shadow", shadow);
        m.put("last_row", Map.of("y", nz(fs.lastY), "lnx", nz(fs.lastLnx), "z", nz(fs.lastZ), "n", nz(fs.lastN), "w", nz(fs.lastW),
            "valid", fs.lastValid, "bin", fs.lastBin, "ell", nz(fs.lastEll)));
        return m;
    }

    static Object nz(double d) { return Double.isNaN(d) ? "nan" : (Object) d; }

    static double unz(Object o) { return o == null || "nan".equals(o) ? Double.NaN : ((Number) o).doubleValue(); }

    @SuppressWarnings("unchecked")
    public static void restore(Core core, Map<String, Object> root) {
        core.lastTickMs = lng(root.get("last_tick_ms"));
        Map<String, Object> counters = (Map<String, Object>) root.get("counters");
        core.droppedLate = lng(counters.get("dropped_late")); core.deadlineEvaluations = lng(counters.get("deadline_evaluations"));
        core.duplicates = lngOr(counters.get("duplicates"), 0); core.droppedLateLinks = lngOr(counters.get("dropped_late_links"), 0); core.partialEvaluations = lngOr(counters.get("partial_evaluations"), 0);
        core.rebaselines = lng(counters.get("rebaselines")); core.adoptedFields = lng(counters.get("adopted_fields")); core.learnUpdates = lng(counters.get("learn_updates"));
        core.lateSource = lngOr(counters.get("late_source"), 0); core.hookSilentCount = lngOr(counters.get("hook_silent"), 0); core.agentDownCount = lngOr(counters.get("agent_down"), 0);
        core.removed = lngOr(counters.get("removed"), 0); core.forced = lngOr(counters.get("forced"), 0);
        core.hookSilent = Boolean.TRUE.equals(root.get("hook_silent_now")); core.agentDown = Boolean.TRUE.equals(root.get("agent_down_now"));
        Map<String, Object> stop = (Map<String, Object>) root.get("stop");
        core.stop.restoreGuard(lng(stop.get("last_interpret")), lng(stop.get("last_pause")), Boolean.TRUE.equals(stop.get("started")));
        for (Map.Entry<String, Object> e : ((Map<String, Object>) stop.get("windows")).entrySet()) {
            Map<String, Object> w = (Map<String, Object>) e.getValue();
            List<Object> iv = (List<Object>) w.get("intervals");
            long[] intervals = new long[iv.size()];
            for (int i = 0; i < intervals.length; i++) intervals[i] = ((Number) iv.get(i)).longValue();
            core.stop.newWindow(e.getKey()).restore(intervals, lng(w.get("t_last")));
        }
        for (Map.Entry<String, Object> te : ((Map<String, Object>) root.get("targets")).entrySet()) {
            Core.Target t = core.target(te.getKey());
            Map<String, Object> tm = (Map<String, Object>) te.getValue();
            core.restoreTarget(t, tm);
            Map<String, Object> fields = (Map<String, Object>) tm.get("fields");
            for (FieldState fs : core.allFields(t)) {
                Map<String, Object> m = (Map<String, Object>) fields.get(fs.field + "|" + fs.unit);
                if (m == null) continue;
                fs.G = dbl(m.get("G")); fs.armed = Boolean.TRUE.equals(m.get("armed")); fs.phi = dbl(m.get("phi")); fs.suspicionStartMs = lng(m.get("suspicion_start_ms"));
                fs.peakExcess = m.get("peak_excess") == null ? Double.NEGATIVE_INFINITY : dbl(m.get("peak_excess"));
                fs.alarmAtOnset = Boolean.TRUE.equals(m.get("alarm_at_onset")); fs.preState = Boolean.TRUE.equals(m.get("pre_state")); fs.preStateG = lng(m.get("pre_state_g"));
                fs.lastG = dbl(m.get("last_g")); fs.lastE = dbl(m.get("last_e")); fs.lastOk = Boolean.TRUE.equals(m.get("last_ok"));
                fs.evaluated = lng(m.get("evaluated")); fs.evidence = lng(m.get("evidence")); fs.lastEvidenceG = lng(m.get("last_evidence_g"));
                double[] off = arr(m.get("offsets"));
                for (int b = 0; b < Math.min(off.length, fs.offsets.length); b++) fs.offsets[b] = Double.isNaN(off[b]) ? 0.0 : off[b];
                fs.learnUpdates = lng(m.get("learn_updates")); fs.learnMaxStep = dbl(m.get("learn_max_step"));
                List<Object> shadow = (List<Object>) m.get("shadow");
                fs.clearShadow();
                for (int b = 0; b < Math.min(shadow.size(), fs.shadowCount.length); b++) {
                    Map<String, Object> sb = (Map<String, Object>) shadow.get(b);
                    fs.shadowCount[b] = (int) lng(sb.get("count"));
                    if (fs.cont) { for (Object x : (List<Object>) sb.get("e")) fs.shadowE[b].add(((Number) x).doubleValue()); }
                    else { fs.shadowSumN[b] = dbl(sb.get("sum_n")); fs.shadowSumMu[b] = dbl(sb.get("sum_mu")); }
                }
                Map<String, Object> lr = (Map<String, Object>) m.get("last_row");
                fs.lastY = unz(lr.get("y")); fs.lastLnx = unz(lr.get("lnx")); fs.lastZ = unz(lr.get("z")); fs.lastN = unz(lr.get("n")); fs.lastW = unz(lr.get("w"));
                fs.lastValid = Boolean.TRUE.equals(lr.get("valid")); fs.lastBin = (int) lng(lr.get("bin")); fs.lastEll = unz(lr.get("ell"));
            }
        }
    }

    public static void save(Core core, Path p) throws IOException {
        Files.writeString(p, Json.write(snapshot(core)) + "\n", StandardCharsets.UTF_8);
    }

    public static void load(Core core, Path p) throws IOException {
        restore(core, Json.parseObject(Files.readString(p, StandardCharsets.UTF_8)));
    }
}
