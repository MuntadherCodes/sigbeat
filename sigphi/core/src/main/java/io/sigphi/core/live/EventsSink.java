package io.sigphi.core.live;

import io.sigphi.core.io.JsonlWriter;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * A VerdictSink that writes events.jsonl lines (sample, transition, slow, stop, rebaseline, learn, baseline,
 * interval) through a JsonlWriter, in the September conventions (DATA_FORMATS.md), byte-comparable between a live
 * run and its replay.
 */
public final class EventsSink implements VerdictSink {
    private final JsonlWriter w;
    private final String monitor;
    private final boolean samples;

    public EventsSink(JsonlWriter w, String monitor, boolean samples) { this.w = w; this.monitor = monitor; this.samples = samples; }

    private Map<String, Object> line(String kind, long t, String target) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("kind", kind); m.put("t", t); m.put("monitor", monitor);
        if (target != null) m.put("target", target);
        return m;
    }

    static Object nz(double d) { return Double.isNaN(d) || Double.isInfinite(d) ? null : d; }

    @Override public void stop(StopVerdict v) {
        Map<String, Object> m = line("stop", v.tMs, v.target);
        m.put("phi", nz(v.phi)); m.put("suspect", v.suspected); m.put("pause_guard", v.pauseGuard);
        w.write(v.tMs, m);
    }

    @Override public void slow(SlowVerdict v) {
        Map<String, Object> m = line("slow", v.tMs, v.target);
        m.put("g", v.g); m.put("phi", nz(v.phiSlow)); m.put("suspect", v.suspected); m.put("resource", v.resource); m.put("scope", v.scope); m.put("partial", v.partial);
        Map<String, Object> comps = new LinkedHashMap<>();
        for (Map.Entry<String, SlowVerdict.Component> e : v.components.entrySet()) {
            Map<String, Object> c = new LinkedHashMap<>();
            c.put("phi", nz(e.getValue().phi)); c.put("k", nz(e.getValue().k)); c.put("suspect", e.getValue().suspected); c.put("in_slow", e.getValue().inSlowSet);
            comps.put(e.getKey(), c);
        }
        m.put("components", comps);
        Map<String, Object> rc = new LinkedHashMap<>();
        for (Map.Entry<String, Double> e : v.resourceComponents.entrySet()) rc.put(e.getKey(), nz(e.getValue()));
        m.put("resource_components", rc);
        m.put("phi_stale", nz(v.phiStale)); m.put("stale_suspect", v.staleSuspected); m.put("phi_proc", nz(v.phiProc));
        m.put("peers_used", v.peersUsed); m.put("peers_expected", v.peersExpected);
        if (!v.capacity.isEmpty()) { Map<String, Object> cap = new LinkedHashMap<>(); for (Map.Entry<String, Double> e : v.capacity.entrySet()) cap.put(e.getKey(), nz(e.getValue())); m.put("capacity", cap); }
        w.write(v.tMs, m);
    }

    @Override public void transition(Records.Transition t) {
        Map<String, Object> m = line("transition", t.tMs, t.target);
        m.put("which", t.which); m.put("from", t.from); m.put("to", t.to); m.put("level", nz(t.level)); m.put("resource", t.resource); m.put("scope", t.scope);
        w.write(t.tMs, m);
    }

    @Override public void interval(Records.IntervalRecord r) {
        Map<String, Object> m = line("interval", r.tMs, r.target);
        m.put("unit", r.unit); m.put("field", r.field); m.put("g", r.g); m.put("bin", r.bin); m.put("valid", r.valid);
        m.put("y", nz(r.y)); m.put("lnx", nz(r.lnx)); m.put("z", nz(r.z)); m.put("n", nz(r.n)); m.put("w", nz(r.w));
        m.put("e_raw", nz(r.eRaw)); m.put("e", nz(r.e)); m.put("ell", nz(r.ell)); m.put("G", nz(r.G)); m.put("phi", nz(r.phi)); m.put("k", nz(r.k));
        m.put("alarm", r.alarm); m.put("suspect", r.suspected); m.put("peers_used", r.peersUsed); m.put("peers_expected", r.peersExpected);
        w.write(r.tMs, m);
    }

    @Override public void rebaseline(Records.Rebaseline r) {
        Map<String, Object> m = line("rebaseline", r.tMs, r.target);
        m.put("g", r.g); m.put("suspicion_s", r.suspicionS); m.put("attribution_before", r.attributionBefore); m.put("scope_before", r.scopeBefore);
        Map<String, Object> cb = new LinkedHashMap<>();
        for (Map.Entry<String, Double> e : r.componentsBefore.entrySet()) cb.put(e.getKey(), nz(e.getValue()));
        m.put("components_before", cb);
        Map<String, Object> ad = new LinkedHashMap<>();
        for (Map.Entry<String, Records.Rebaseline.Adopted> e : r.adopted.entrySet()) {
            Records.Rebaseline.Adopted a = e.getValue();
            Map<String, Object> x = new LinkedHashMap<>();
            Map<String, Object> old = new LinkedHashMap<>(), nw = new LinkedHashMap<>(), sh = new LinkedHashMap<>(), cnt = new LinkedHashMap<>();
            for (Integer b : a.shift.keySet()) { old.put(b.toString(), nz(a.oldOffset.get(b))); nw.put(b.toString(), nz(a.newOffset.get(b))); sh.put(b.toString(), nz(a.shift.get(b))); cnt.put(b.toString(), a.shadowCount.get(b)); }
            x.put("old_offset", old); x.put("new_offset", nw); x.put("shift", sh); x.put("shadow_count", cnt);
            x.put("phi_peak", nz(a.phiPeak)); x.put("phi_before", nz(a.phiBefore)); x.put("phi_after", nz(a.phiAfter)); x.put("mean_bin", nz(a.meanBin));
            x.put("samples", a.samples); x.put("capacity", nz(a.capacity));
            ad.put(e.getKey(), x);
        }
        m.put("adopted", ad); m.put("cleared", r.cleared);
        w.write(r.tMs, m);
    }

    @Override public void learn(Records.LearnSummary s) {
        Map<String, Object> m = line("learn", s.tMs, s.target);
        m.put("updates", s.updates);
        Map<String, Object> ms = new LinkedHashMap<>();
        for (Map.Entry<String, Double> e : s.maxStep.entrySet()) ms.put(e.getKey(), nz(e.getValue()));
        m.put("max_step", ms);
        w.write(s.tMs, m);
    }

    @Override public void sample(String target, long tMs, double phiStop, boolean stopSuspected, double phiStale, boolean staleSuspected,
                                 double phiProc, double phiSlow, boolean slowSuspected, String resource, String scope, int peersUsed, int peersExpected) {
        if (!samples) return;
        Map<String, Object> m = line("sample", tMs, target);
        m.put("phi_stop", nz(phiStop)); m.put("stop_suspect", stopSuspected); m.put("phi_stale", nz(phiStale)); m.put("stale_suspect", staleSuspected);
        m.put("phi_proc", nz(phiProc)); m.put("phi_slow", nz(phiSlow)); m.put("slow_suspect", slowSuspected); m.put("resource", resource); m.put("scope", scope);
        m.put("peers_used", peersUsed); m.put("peers_expected", peersExpected);
        w.write(tMs, m);
    }

    @Override public void baseline(String target, long tMs, String detector, double level, boolean suspected, boolean transition) {
        if (!samples && !transition) return;
        Map<String, Object> m = line(transition ? "baseline_transition" : "baseline", tMs, target);
        m.put("detector", detector); m.put("level", nz(level)); m.put("suspect", suspected);
        w.write(tMs, m);
    }
}
