package io.sigphi.cassandra;

import io.sigphi.core.live.Records;
import io.sigphi.core.live.SlowVerdict;
import io.sigphi.core.live.StopVerdict;
import io.sigphi.core.live.VerdictSink;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;

/**
 * A VerdictSink that forwards everything to the events writer and keeps, per target, the latest sample and the latest
 * complete Φ_slow verdict for /status and the agent's status line. Called on the core thread only; {@link #snapshot}
 * is built there too and published as an immutable map.
 */
public final class StatusSink implements VerdictSink {
    private final VerdictSink delegate;
    private final Map<String, Map<String, Object>> samples = new TreeMap<>();
    private final Map<String, Map<String, Object>> slows = new TreeMap<>();
    private final Map<String, Integer> transitions = new TreeMap<>();
    private long slowVerdicts = 0, stopVerdicts = 0, rebaselines = 0, intervals = 0;

    public StatusSink(VerdictSink delegate) { this.delegate = delegate; }

    @Override public void stop(StopVerdict v) { stopVerdicts++; delegate.stop(v); }

    @Override public void slow(SlowVerdict v) {
        slowVerdicts++;
        if (!v.partial) {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("g", v.g); m.put("t", v.tMs); m.put("phi_slow", nz(v.phiSlow)); m.put("suspect", v.suspected); m.put("resource", v.resource); m.put("scope", v.scope);
            m.put("peers_used", v.peersUsed); m.put("peers_expected", v.peersExpected);
            Map<String, Object> f = new LinkedHashMap<>();
            for (Map.Entry<String, SlowVerdict.Component> e : v.components.entrySet()) {
                Map<String, Object> c = new LinkedHashMap<>();
                c.put("phi", nz(e.getValue().phi)); c.put("k", nz(e.getValue().k)); c.put("suspect", e.getValue().suspected);
                f.put(e.getKey(), c);
            }
            m.put("fields", f);
            slows.put(v.target, m);
        }
        delegate.slow(v);
    }

    @Override public void transition(Records.Transition t) { transitions.merge(t.target, 1, Integer::sum); delegate.transition(t); }
    @Override public void interval(Records.IntervalRecord r) { intervals++; delegate.interval(r); }
    @Override public void rebaseline(Records.Rebaseline r) { rebaselines++; delegate.rebaseline(r); }
    @Override public void learn(Records.LearnSummary s) { delegate.learn(s); }

    @Override public void sample(String target, long tMs, double phiStop, boolean stopSuspected, double phiStale, boolean staleSuspected,
                                 double phiProc, double phiSlow, boolean slowSuspected, String resource, String scope, int peersUsed, int peersExpected) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("t", tMs); m.put("phi_stop", nz(phiStop)); m.put("stop_suspect", stopSuspected); m.put("phi_stale", nz(phiStale)); m.put("stale_suspect", staleSuspected);
        m.put("phi_proc", nz(phiProc)); m.put("phi_slow", nz(phiSlow)); m.put("slow_suspect", slowSuspected); m.put("resource", resource); m.put("scope", scope);
        m.put("peers_used", peersUsed); m.put("peers_expected", peersExpected);
        samples.put(target, m);
        delegate.sample(target, tMs, phiStop, stopSuspected, phiStale, staleSuspected, phiProc, phiSlow, slowSuspected, resource, scope, peersUsed, peersExpected);
    }

    @Override public void baseline(String target, long tMs, String detector, double level, boolean suspected, boolean transition) {
        delegate.baseline(target, tMs, detector, level, suspected, transition);
    }

    static Object nz(double d) { return Double.isNaN(d) || Double.isInfinite(d) ? null : d; }

    /** The per-target part of the status (core thread). */
    public Map<String, Object> targets() {
        Map<String, Object> out = new TreeMap<>();
        for (String t : samples.keySet()) {
            Map<String, Object> m = new LinkedHashMap<>(samples.get(t));
            Map<String, Object> s = slows.get(t);
            if (s != null) { m.put("fields", s.get("fields")); m.put("last_g", s.get("g")); }
            m.put("transitions", transitions.getOrDefault(t, 0));
            out.put(t, m);
        }
        return out;
    }

    public long slowVerdicts() { return slowVerdicts; }
    public long stopVerdicts() { return stopVerdicts; }
    public long rebaselines() { return rebaselines; }
    public long intervals() { return intervals; }
}
