package io.sigphi.core.live;

import io.sigphi.core.Baselines;
import io.sigphi.core.Config;
import io.sigphi.core.Detector;
import io.sigphi.core.accrual.Cusum;
import io.sigphi.core.codec.Signature;
import io.sigphi.core.data.Table;
import io.sigphi.core.fields.FieldValues;
import io.sigphi.core.fields.Fields;
import io.sigphi.core.model.ContModel;
import io.sigphi.core.model.CountModel;
import io.sigphi.core.model.ModelFile;
import io.sigphi.core.records.Bins;
import io.sigphi.core.replay.Quantities;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.TreeSet;

/**
 * The live core of one monitor (SPEC.md 1.1, 1.5): single-threaded by contract; inputs carry the monitor-clock
 * time at which they were observed; every evaluation is deterministic in the order the inputs are consumed.
 *
 * <p>Interval index g follows ktlib ({@code g = s0 / 10}, the interval's start boundary s0 = 10 g); the signature's
 * stamp carries the end boundary B = 10 (g + 1).
 *
 * <p>The tick (SPEC 1.5): (1) the liveness phase reads the states produced between ticks and writes the samples;
 * (2, 3) every interval that is evaluable — every expected node has sent its stamp, or the deadline has passed — is
 * evaluated in stamp order: the raw residuals of the peer-relative fields of every node present are published to the
 * registry first, then every present target is evaluated from that one snapshot; the peer-free fields (F4, F5, F10,
 * F11, LINK, LINKR) of an interval still waiting for its peers are evaluated as soon as the target's stamp is present,
 * with a partial verdict; (4) the learning phase runs after the complete evaluation of a target's interval; (5) the
 * re-baselining check runs for every target still suspected. Nothing in phases 2–5 touches Φ_stop's window.
 */
public final class Core {
    public static final double LN10 = Math.log(10.0);
    public static final long NS_PER_MS = 1_000_000L;
    static final long NONE = Long.MIN_VALUE;

    /** One target (a peer node) as this monitor sees it. */
    final class Target {
        final String name;
        final StaleWindow stale;
        final LinkedHashMap<String, FieldState> nodeFields = new LinkedHashMap<>();   // field -> state (unit = node)
        final LinkedHashMap<String, FieldState> linkFields = new LinkedHashMap<>();   // field -> state (unit = monitor>node)
        final TreeMap<Long, PendingRow> rows = new TreeMap<>();                        // g -> arrived interval, not yet completely evaluated
        final TreeMap<Long, LinkObs> linkObs = new TreeMap<>();
        final TreeSet<Long> recentStamps = new TreeSet<>();
        long newestG = NONE, newestBoundaryMs = NONE, lastEvaluatedG = NONE;
        boolean stopSuspected = false;
        boolean forced = false;               // forceConviction(ep): S until the next heartbeat, as the Gossiper's isAlive after markAsShutdown
        double stopPhi = Double.NaN, procPhi = 0.0;
        boolean procSuspected = false;
        boolean slowSuspected = false;
        long slowOnsetMs = NONE, slowOnsetG = NONE;
        String resource = null, scope = null;
        double phiSlow = 0.0;
        int lastPeersUsed = -1, lastPeersExpected = -1;
        long evaluations = 0;
        final Map<String, Detector> baselines = new LinkedHashMap<>();
        long lastLearnSummaryMs = NONE;
        Target(String name) {
            this.name = name;
            this.stale = newStaleWindow(name);
        }
    }

    /** An interval of a target that has arrived: its row, bin, field values, published raw residuals, and what the learning phase needs. */
    static final class PendingRow {
        final long tArrivalMs;
        final Table row;
        final int bin;
        final Map<String, FieldValues> values = new LinkedHashMap<>();     // node field -> values (1 element)
        final Map<String, Double> eRaw = new LinkedHashMap<>();            // peer field -> raw residual (the registry)
        final List<LearnSample> learn = new ArrayList<>();
        boolean earlyDone = false, linkDone = false;
        PendingRow(long tArrivalMs, Table row, int bin) { this.tArrivalMs = tArrivalMs; this.row = row; this.bin = bin; }
    }

    /** One field's step of an interval, kept for the learning phase (SPEC 4.4, 4.5): deployed residual e (count: μ0), own residual, count. */
    static final class LearnSample {
        final FieldState fs;
        final int bin;
        final double e, eOwn, n;
        final boolean valid;
        LearnSample(FieldState fs, int bin, double e, double eOwn, double n, boolean valid) { this.fs = fs; this.bin = bin; this.e = e; this.eOwn = eOwn; this.n = n; this.valid = valid; }
    }

    static final class LinkObs {
        final long tMs; final double rtt, dRetrans, dSegs;
        LinkObs(long tMs, double rtt, double dRetrans, double dSegs) { this.tMs = tMs; this.rtt = rtt; this.dRetrans = dRetrans; this.dSegs = dSegs; }
    }

    final CoreConfig cfg;
    final Config ktCfg;
    final ModelFile model;
    final String arm, monitor;
    final VerdictSink sink;
    final StopDetector stop;
    final ConvictPath convictPath = new ConvictPath();
    final TreeMap<String, Target> targets = new TreeMap<>();
    final LinkedHashMap<String, Fields.Variant> variants = new LinkedHashMap<>();   // field -> deployed variant
    final LinkedHashMap<String, ModelFile.Part> parts = new LinkedHashMap<>();
    final TreeSet<Long> pendingG = new TreeSet<>();
    long lastTickMs = NONE;
    long droppedLate = 0, duplicates = 0, droppedLateLinks = 0, deadlineEvaluations = 0, partialEvaluations = 0, staleNoBaseline = 0;
    long lateSource = 0, hookSilentCount = 0, agentDownCount = 0, removed = 0, forced = 0;
    boolean hookSilent = false, agentDown = false;
    long rebaselines = 0, adoptedFields = 0, learnUpdates = 0;

    public Core(CoreConfig cfg, Config ktCfg, ModelFile model, String arm, String monitor, VerdictSink sink) {
        this.cfg = cfg; this.ktCfg = ktCfg; this.model = model; this.arm = arm; this.monitor = monitor; this.sink = sink;
        // Φ_stop runs on monotonic nanoseconds (the adapter feeds Cassandra's preciseTime; a ms-only input is scaled by 1e6)
        this.stop = new StopDetector(cfg.stopSampleSize, cfg.stopInitialMs * NS_PER_MS, cfg.stopMaxIntervalMs * NS_PER_MS, cfg.stopMaxLocalPauseMs * NS_PER_MS, cfg.stopThreshold);
        Map<String, ModelFile.Field> fields = model.arms.get(arm);
        if (fields == null) throw new IllegalArgumentException("arm not in the model: " + arm);
        for (String fid : cfg.judgedFields()) {
            ModelFile.Field fm = fields.get(fid);
            if (fm == null || fm.variant == null || fm.parts.isEmpty()) continue;
            variants.put(fid, Fields.variant(fid, fm.variant));
            parts.put(fid, fm.parts.values().iterator().next());
        }
    }

    public ConvictPath convictPath() { return convictPath; }

    public StopDetector stopDetector() { return stop; }

    public java.util.Set<String> targets() { return targets.keySet(); }

    Target target(String name) {
        Target t = targets.get(name);
        if (t == null) {
            t = new Target(name);
            for (Map.Entry<String, Fields.Variant> e : variants.entrySet()) {
                Fields.Variant v = e.getValue();
                ModelFile.Part part = parts.get(e.getKey());
                if ("node".equals(v.scope)) {
                    ModelFile.Unit mu = part.units.get(name);
                    if (mu != null) t.nodeFields.put(e.getKey(), new FieldState(name, e.getKey(), v.kind.equals("cont"), v.peer, mu, cfg.loadBinsPct.length));
                } else if (!name.equals(monitor)) {
                    ModelFile.Unit mu = part.units.get(monitor + ">" + name);
                    if (mu != null) t.linkFields.put(e.getKey(), new FieldState(monitor + ">" + name, e.getKey(), v.kind.equals("cont"), false, mu, cfg.loadBinsPct.length));
                }
            }
            for (String b : cfg.baselines) t.baselines.put(b, makeBaseline(b));
            targets.put(name, t);
        }
        return t;
    }

    private Detector makeBaseline(String key) {
        switch (key) {
            case "timeout": return new Baselines.Timeout(cfg.timeoutS);
            case "phi-cassandra": return new Baselines.PhiCassandra(cfg.stopThreshold);
            case "phi-normal": return new Baselines.PhiNormal(cfg.stopThreshold);
            case "phi-oob": return new Baselines.PhiOob(cfg.stopThreshold, cfg.oobScale);
            case "iaso": return new Baselines.Iaso(cfg.iasoRatio, cfg.iasoWindowS);
            default: throw new IllegalArgumentException("unknown baseline " + key);
        }
    }

    static boolean finite(double d) { return !Double.isNaN(d) && !Double.isInfinite(d); }

    /**
     * φ_stale's window for a target (SPEC 3.4): the frozen baseline is the model's pair entry, else its pooled entry,
     * else the configured stale.mu / stale.sd, else none (absent in the frozen setting; level 0 below n_min in the
     * learning setting). The learning setting's cap is the baseline's 99.9th-percentile age, else stale.age_max_ms.
     */
    StaleWindow newStaleWindow(String target) {
        StaleBaseline b = cfg.staleModel == null ? null : cfg.staleModel.forPair(monitor, target, cfg.staleNMin);
        if (b == null && !Double.isNaN(cfg.staleMu) && !Double.isNaN(cfg.staleSd)) b = new StaleBaseline(cfg.staleMu, cfg.staleSd, 0, Double.NaN);
        if (b == null && !target.equals(monitor)) staleNoBaseline++;
        double cap = b != null && !Double.isNaN(b.ageP999Ms) ? b.ageP999Ms : cfg.staleAgeMaxMs;
        return new StaleWindow(b, cfg.learnEnabled, cfg.staleWindow, cfg.staleSigmaMin, cfg.staleNMin, cap, cfg.staleK, cfg.hysteresis);
    }

    // ================================================================== inputs (SPEC 1.1)

    /**
     * The stock detector's construction instant on the monotonic clock (the trace's {@code init} line): the local-pause
     * guard starts there, as {@code FailureDetector.lastInterpret} does (review finding 6).
     */
    public void onInit(long tMs, long tNs) { stop.initGuard(tNs); }

    /** A fresh heartbeat of the target at tMs (wall clock, ms): Φ_stop's window on the same instant scaled to ns. */
    public void onHeartbeat(String target, long tMs) { onHeartbeat(target, tMs, tMs * NS_PER_MS); }

    /**
     * A fresh heartbeat of the target: Φ_stop's window takes the monotonic instant {@code tNs} (what the adapter's
     * synchronous window saw, review finding 2); the timing baselines and φ_stale take the wall-clock {@code tMs}.
     */
    public void onHeartbeat(String target, long tMs, long tNs) {
        stop.report(target, tNs);
        Target t = target(target);
        t.forced = false;
        if (t.stale.onArrival(tMs, t.newestBoundaryMs)) {
            sink.transition(new Records.Transition(target, tMs, "stale", t.stale.suspected() ? "T" : "S", t.stale.suspected() ? "S" : "T", t.stale.phi(), null, "unknown"));
        }
        for (Map.Entry<String, Detector> b : t.baselines.entrySet()) {
            Detector.Transition tr = b.getValue().onArrival(tMs, null);
            if (tr != null) sink.baseline(target, tMs, b.getKey(), b.getValue().level(), b.getValue().isSuspected(), true);
        }
    }

    /** Cassandra asked for a liveness verdict (interpret) at tMs (wall clock, ms): Φ_stop on the same instant scaled to ns. */
    public StopVerdict onInterpret(String target, long tMs) { return onInterpret(target, tMs, tMs * NS_PER_MS); }

    /** Cassandra asked for a liveness verdict: Φ_stop at the monotonic instant {@code tNs}, exactly as the stock detector; {@code tMs} labels the verdict. */
    public StopVerdict onInterpret(String target, long tMs, long tNs) {
        Target t = target(target);
        StopVerdict v = stop.interpret(target, tNs, tMs);
        if (v == null) return null;
        boolean was = t.stopSuspected;
        t.stopPhi = v.phi;
        if (!v.pauseGuard) t.stopSuspected = v.suspected || t.forced;
        if (was != t.stopSuspected) sink.transition(new Records.Transition(target, tMs, "stop", was ? "S" : "T", t.stopSuspected ? "S" : "T", v.phi, null, null));
        // φ_proc (SPEC 5.5): φ_time while Φ_stop is T, every node field T with evidence in the last two intervals, φ_stale below k
        double proc = 0.0;
        if (!t.stopSuspected && finite(v.phi) && !v.pauseGuard) {
            boolean fieldsOk = !t.nodeFields.isEmpty();
            for (FieldState f : t.nodeFields.values()) {
                if (f.suspected() || f.lastEvidenceG == NONE || (t.lastEvaluatedG != NONE && t.lastEvaluatedG - f.lastEvidenceG > 1)) { fieldsOk = false; break; }
            }
            boolean staleOk = t.stale.absent() || t.stale.phi() < cfg.staleK;
            if (fieldsOk && staleOk) proc = v.phi;
        }
        boolean procWas = t.procSuspected;
        t.procPhi = proc;
        t.procSuspected = proc >= cfg.procK;
        if (procWas != t.procSuspected) sink.transition(new Records.Transition(target, tMs, "proc", procWas ? "S" : "T", t.procSuspected ? "S" : "T", proc, null, null));
        sink.stop(v);
        return v;
    }

    /** A signature of the target received at tMs (the gossip X1 value, decoded). */
    public void onSignature(String target, long tMs, Signature s) {
        for (int r = 0; r < 4; r++) if (s.ages[r] >= 2 && s.ages[r] != Signature.AGE_ABSENT) { lateSource++; break; }   // SPEC 3.4: late_source
        long boundary = Signature.boundaryFromStamp(s.stamp, tMs / 1000);
        long g = boundary / cfg.intervalS - 1;
        Table row = Quantities.rowFromSignature(s, cfg.clkTck);
        onInterval(target, tMs, g, row);
    }

    /**
     * An interval of the target with the raw quantities as a one-row table (what a decoded signature or an archive
     * row provides: dt, ok, clk_tck, req, x_req, x_net and the delta columns the fields read). Stored until the
     * publish phase; the newest stamp drives φ_stale and the expected-node set. A stamp already evaluated or older
     * than the target's newest by more than peer_wait_intervals + 1 is dropped as late (SPEC 3.4); a repeated stamp
     * is a duplicate delivery.
     */
    public void onInterval(String target, long tMs, long g, Table row) {
        Target t = target(target);
        if (t.lastEvaluatedG != NONE && g <= t.lastEvaluatedG) { droppedLate++; return; }
        if (t.newestG != NONE && g < t.newestG - (cfg.peerWaitIntervals + 1)) { droppedLate++; return; }
        if (t.rows.containsKey(g)) { duplicates++; return; }
        Double x = cfg.x100.get(target);
        Bins.assign(row, x == null ? Double.NaN : x, cfg.loadBinsPct);
        int bin = (int) row.col("bin")[0];
        PendingRow pr = new PendingRow(tMs, row, bin);
        for (Map.Entry<String, FieldState> e : t.nodeFields.entrySet()) pr.values.put(e.getKey(), variants.get(e.getKey()).apply(row, ktCfg));
        t.rows.put(g, pr);
        t.recentStamps.add(g);
        while (!t.recentStamps.isEmpty() && t.recentStamps.first() < g - cfg.peerExpectIntervals - 2) t.recentStamps.pollFirst();
        if (g > t.newestG) { t.newestG = g; t.newestBoundaryMs = (g + 1) * cfg.intervalS * 1000L; }
        pendingG.add(g);
    }

    /** The monitor's own link observation to the target for interval g (from its agent). */
    public void onLink(String target, long tMs, long g, double rttMs, double dRetrans, double dSegs) {
        Target t = target(target);
        if (t.lastEvaluatedG != NONE && g <= t.lastEvaluatedG) { droppedLateLinks++; return; }
        PendingRow pr = t.rows.get(g);
        if (pr != null && pr.linkDone) { droppedLateLinks++; return; }
        t.linkObs.put(g, new LinkObs(tMs, rttMs, dRetrans, dSegs));
    }

    /**
     * Cassandra's {@code FailureDetector.remove(ep)}: the stock detector drops the endpoint's arrival window and nothing
     * else; the Gossiper calls it on every generation change (a restart of the peer) before the first report of the new
     * generation, and on a membership removal. So here: Φ_stop's window is dropped and starts afresh at the next
     * heartbeat; the capacity state, φ_stale and the pending intervals stay (a restarted peer keeps its CUSUMs, as the
     * offline replay keeps them). Recorded as a {@code remove} transition. (The first fix of review finding 4 dropped the
     * whole target, which erased the monitor's capacity state at every restart of a peer; local re-check of 3 November.)
     */
    public void onRemove(String target, long tMs) {
        stop.remove(target);
        removed++;
        sink.transition(new Records.Transition(target, tMs, "remove", "window", "removed", Double.NaN, null, null));
    }

    /**
     * Cassandra's {@code forceConviction(ep)} (the Gossiper's markAsShutdown): the target is flagged — Φ_stop's state S
     * until its next heartbeat, as the Gossiper's isAlive stays false until the next applied state (SPEC 1.4).
     */
    public void onForceConviction(String target, long tMs) {
        Target t = target(target);
        forced++;
        t.forced = true;
        boolean was = t.stopSuspected;
        t.stopSuspected = true;
        if (!was) sink.transition(new Records.Transition(target, tMs, "stop", "T", "S", t.stopPhi, null, "forced"));
    }

    /** The adapter's hook silence (SPEC 1.2): two consecutive boundaries without the host's work report. Edge-triggered; the monitor is the target. */
    public void onHookSilent(long tMs, boolean silent) {
        if (silent == hookSilent) return;
        hookSilent = silent;
        if (silent) hookSilentCount++;
        sink.transition(new Records.Transition(monitor, tMs, "hook_silent", silent ? "T" : "S", silent ? "S" : "T", Double.NaN, null, null));
    }

    /** The agent link went down or came back (SPEC 1.2, agent_down). Edge-triggered; the monitor is the target. */
    public void onAgentLink(long tMs, boolean connected) {
        boolean down = !connected;
        if (down == agentDown) return;
        agentDown = down;
        if (down) agentDownCount++;
        sink.transition(new Records.Transition(monitor, tMs, "agent_down", down ? "T" : "S", down ? "S" : "T", Double.NaN, null, null));
    }

    public void onScrape(String target, long tMs, boolean ok, Map<String, Double> metrics) {
        Detector d = target(target).baselines.get("phi-oob");
        if (d != null) d.onScrape(tMs, ok, metrics);
    }

    public void onProbe(String target, long tMs, boolean timeout) {
        Detector d = target(target).baselines.get("iaso");
        if (d != null) d.onProbe(tMs, timeout);
    }

    // ================================================================== the tick (SPEC 1.5)

    public void tick(long tMs) {
        lastTickMs = tMs;
        // 1. liveness phase: current states only (Φ_stop was evaluated at interpret, φ_stale at arrival)
        for (Target t : targets.values()) {
            sink.sample(t.name, tMs, t.stopPhi, t.stopSuspected, t.stale.phi(), t.stale.suspected(), t.procPhi, t.phiSlow, t.slowSuspected, t.resource, t.scope,
                t.lastPeersUsed, t.lastPeersExpected);
            for (Map.Entry<String, Detector> b : t.baselines.entrySet()) {
                Detector.Transition tr = b.getValue().evaluate(tMs);
                sink.baseline(t.name, tMs, b.getKey(), b.getValue().level(), b.getValue().isSuspected(), tr != null);
            }
        }
        // 2.+3. publish and evaluate every evaluable interval, in stamp order
        while (!pendingG.isEmpty()) {
            long g = pendingG.first();
            if (!evaluable(g, tMs)) break;
            pendingG.pollFirst();
            evaluateInterval(g, tMs);
        }
        // 3. the peer-free fields of the intervals still waiting for their peers
        for (Long g : new ArrayList<>(pendingG)) earlyEvaluate(g, tMs);
        // 5. re-baselining check (S-A3c) for targets still suspected
        if (cfg.rebaseEnabled) for (Target t : targets.values()) if (t.slowSuspected) rebaseCheck(t, tMs);
        // learning summaries once an hour
        for (Target t : targets.values()) {
            if (t.lastLearnSummaryMs == NONE) t.lastLearnSummaryMs = tMs;
            else if (tMs - t.lastLearnSummaryMs >= 3_600_000L) { emitLearnSummary(t, tMs); t.lastLearnSummaryMs = tMs; }
        }
    }

    /** Expected nodes for g: those with a stamp in [g - K, g - 1]. */
    List<String> expected(long g) {
        List<String> out = new ArrayList<>();
        for (Target t : targets.values()) {
            Long lo = t.recentStamps.ceiling(g - cfg.peerExpectIntervals);
            if (lo != null && lo <= g - 1) out.add(t.name);
        }
        return out;
    }

    long deadlineMs(long g) { return ((g + 1) * cfg.intervalS + (long) cfg.peerWaitIntervals * cfg.intervalS) * 1000L; }

    boolean evaluable(long g, long tMs) {
        if (tMs >= deadlineMs(g)) return true;
        for (String n : expected(g)) {
            Target t = targets.get(n);
            if (t.lastEvaluatedG != NONE && t.lastEvaluatedG >= g) continue;      // already evaluated for g (or past it): nothing to wait for
            if (!t.rows.containsKey(g)) return false;
        }
        return true;
    }

    /** Phase 3 for the peer-free fields of an interval that is not yet evaluable (SPEC 1.5): as soon as the stamp is present. */
    void earlyEvaluate(long g, long tMs) {
        int nExpected = expected(g).size();
        for (Target t : targets.values()) {
            PendingRow pr = t.rows.get(g);
            if (pr == null) continue;
            boolean stepped = false;
            if (!pr.earlyDone) { stepPeerFreeNodeFields(t, g, tMs, pr, nExpected); pr.earlyDone = true; stepped = true; }
            if (!pr.linkDone && !t.linkFields.isEmpty() && t.linkObs.containsKey(g) && linksDoneBelow(t, g)) {
                stepLinkFields(t, g, tMs, pr, nExpected); pr.linkDone = true; stepped = true;
            }
            if (stepped) { partialEvaluations++; fuse(t, g, tMs, true, -1, nExpected); }
        }
    }

    boolean linksDoneBelow(Target t, long g) {
        for (PendingRow p : t.rows.headMap(g, false).values()) if (!p.linkDone) return false;
        return true;
    }

    /** Phases 2 to 4 for one evaluable interval g. */
    void evaluateInterval(long g, long tMs) {
        List<String> expected = expected(g);
        boolean atDeadline = tMs >= deadlineMs(g);
        Map<String, PendingRow> present = new TreeMap<>();
        for (Target t : targets.values()) { PendingRow pr = t.rows.get(g); if (pr != null) present.put(t.name, pr); }
        // publish: the raw residuals of the peer-relative fields of every node with stamp g, into the registry
        for (Map.Entry<String, PendingRow> pe : present.entrySet()) {
            Target t = targets.get(pe.getKey());
            PendingRow pr = pe.getValue();
            for (Map.Entry<String, FieldState> e : t.nodeFields.entrySet()) {
                FieldState fs = e.getValue();
                if (fs.peer) pr.eRaw.put(e.getKey(), rawResidual(fs, pr.values.get(e.getKey()), pr.bin));
            }
        }
        if (atDeadline && present.size() < expected.size()) deadlineEvaluations++;
        // evaluate: every target with stamp g, in sorted order, from the one registry snapshot
        for (Map.Entry<String, PendingRow> pe : present.entrySet()) {
            Target t = targets.get(pe.getKey());
            PendingRow pr = pe.getValue();
            if (!pr.earlyDone) { stepPeerFreeNodeFields(t, g, tMs, pr, expected.size()); pr.earlyDone = true; }
            int peersUsed = stepPeerFields(t, g, tMs, pr, present, expected.size());
            if (!pr.linkDone) { stepLinkFields(t, g, tMs, pr, expected.size()); pr.linkDone = true; }
            fuse(t, g, tMs, false, peersUsed, expected.size());
            if (cfg.learnEnabled || cfg.rebaseEnabled) learnPhase(t, pr);
            t.rows.remove(g);
            t.lastEvaluatedG = g;
            t.evaluations++;
            t.linkObs.headMap(g, true).clear();
        }
        // link observations of targets that never sent this stamp are kept until they are hopelessly late
        for (Target t : targets.values()) t.linkObs.headMap(g - cfg.peerWaitIntervals - 2, true).clear();
    }

    /** The raw residual (cont) or the expected count (count) of a field against its curve plus the live offsets. */
    double rawResidual(FieldState fs, FieldValues fv, int bin) {
        if (!fv.valid[0]) return Double.NaN;
        double off = fs.offset(bin);
        if (fs.cont) return fv.y[0] - (fs.model.curve.predictWithZ(fv.lnx[0], fv.z[0], true) + off);
        return fs.model.curve.predict(fv.lnx[0]) * Math.exp(off) * fv.w[0];
    }

    void stepPeerFreeNodeFields(Target t, long g, long tMs, PendingRow pr, int nExpected) {
        for (Map.Entry<String, FieldState> e : t.nodeFields.entrySet()) {
            FieldState fs = e.getValue();
            if (fs.peer) continue;
            FieldValues fv = pr.values.get(e.getKey());
            double eRaw = rawResidual(fs, fv, pr.bin);
            stepField(fs, g, tMs, pr, fv, eRaw, eRaw, t, true, -1, nExpected);
        }
    }

    /** The peer-relative fields from the registry snapshot (SPEC 2.3): the mean of the other present nodes' raw residuals, peer_min or no evidence. */
    int stepPeerFields(Target t, long g, long tMs, PendingRow pr, Map<String, PendingRow> present, int nExpected) {
        int peersUsed = 0;
        for (Map.Entry<String, FieldState> e : t.nodeFields.entrySet()) {
            FieldState fs = e.getValue();
            if (!fs.peer) continue;
            String fid = e.getKey();
            FieldValues fv = pr.values.get(fid);
            double eRaw = pr.eRaw.get(fid);
            double acc = 0; int cnt = 0;
            for (Map.Entry<String, PendingRow> o : present.entrySet()) {
                if (o.getKey().equals(t.name)) continue;
                Double x = o.getValue().eRaw.get(fid);
                if (x != null && finite(x)) { acc += x; cnt++; }
            }
            peersUsed = Math.max(peersUsed, cnt);
            double eUse = cnt >= cfg.peerMin ? eRaw - acc / cnt : Double.NaN;
            stepField(fs, g, tMs, pr, fv, eRaw, eUse, t, true, cnt, nExpected);
        }
        return peersUsed;
    }

    /** The monitor's link fields m>t for interval g: the link observation (NaN if none arrived) against the target's x_net and ok. */
    void stepLinkFields(Target t, long g, long tMs, PendingRow pr, int nExpected) {
        if (t.linkFields.isEmpty()) return;
        LinkObs lo = t.linkObs.get(g);
        Table lk = new Table(1);
        lk.set("rtt_ms", new double[]{lo == null ? Double.NaN : lo.rtt});
        lk.set("d_retrans", new double[]{lo == null ? Double.NaN : lo.dRetrans});
        lk.set("d_segs", new double[]{lo == null ? Double.NaN : lo.dSegs});
        lk.set("x_target", new double[]{pr.row.colOrNaN("x_net")[0]});
        lk.setFlag("ok_target", new boolean[]{pr.row.flag("ok")[0]});
        for (Map.Entry<String, FieldState> e : t.linkFields.entrySet()) {
            FieldState fs = e.getValue();
            FieldValues fv = variants.get(e.getKey()).apply(lk, ktCfg);
            double eRaw = rawResidual(fs, fv, pr.bin);
            stepField(fs, g, tMs, pr, fv, eRaw, eRaw, t, false, -1, nExpected);
        }
    }

    /** The continuous increment ℓ of an innovation u in load bin b (SPEC 4.3): nearest-bin σ, clip, d_b (z − d_b / 2). */
    double contIncrement(FieldState fs, int bin, double u) {
        ContModel m = fs.model.cont;
        double[] sig = m.sigmaVec(Math.max(cfg.loadBinsPct.length, bin + 1));
        double s = sig[Math.min(Math.max(bin, 0), sig.length - 1)];
        double z = u / s;
        if (z > m.clip) z = m.clip; else if (z < -m.clip) z = -m.clip;
        double d = (1.0 - m.rho) * m.delta0 / s;
        double v = d * (z - d / 2.0);
        return finite(v) ? v : Double.NaN;
    }

    /** The count increment ℓ = A n + B for expected count μ0 (floored at mu_min), NB or Poisson (SPEC 4.3). */
    double countIncrementOf(FieldState fs, double mu0, double n) {
        if (!finite(mu0) || !finite(n)) return Double.NaN;
        CountModel m = fs.model.count;
        double mu = Math.max(mu0, Math.max(1e-9, m.muMin));
        double[] ab = Cusum.countIncrement(mu, m.r0, m.size);
        double v = ab[0] * n + ab[1];
        return finite(v) ? v : Double.NaN;
    }

    /** One CUSUM step of a field (SPEC 4.3) with the per-field hysteresis and bookkeeping; emits the interval record. */
    void stepField(FieldState fs, long g, long tMs, PendingRow pr, FieldValues fv, double eRaw, double e, Target t, boolean isNode, int peersUsed, int nExpected) {
        int bin = pr.bin;
        double nVal = fs.cont ? Double.NaN : fv.count[0], wVal = fs.cont ? Double.NaN : fv.w[0];
        boolean okNow = finite(e) && bin >= 0;
        double ell;
        if (fs.cont) {
            boolean adjacent = okNow && fs.lastOk && (g - fs.lastG == 1.0);          // cusum.consecutive
            ell = adjacent ? contIncrement(fs, bin, e - fs.model.cont.rho * fs.lastE) : Double.NaN;
        } else {
            ell = okNow ? countIncrementOf(fs, e, nVal) : Double.NaN;
        }
        fs.preState = fs.suspected(); fs.preStateG = g;
        fs.lastG = g; fs.lastE = e; fs.lastOk = okNow;
        fs.lastY = fs.cont ? fv.y[0] : Double.NaN; fs.lastLnx = fv.lnx[0]; fs.lastZ = fs.cont ? fv.z[0] : Double.NaN;
        fs.lastN = nVal; fs.lastW = wVal; fs.lastValid = fv.valid[0]; fs.lastBin = bin; fs.lastEll = ell;
        if (!Double.isNaN(ell)) { fs.G = Math.max(0.0, fs.G + ell); fs.evidence++; fs.lastEvidenceG = g; }
        fs.evaluated++;
        fs.phi = fs.G / LN10;
        boolean alarm = false;
        boolean wasS = fs.suspected();
        if (fs.armed && fs.phi >= fs.k) { fs.armed = false; alarm = true; fs.suspicionStartMs = tMs; }
        else if (!fs.armed && fs.phi < fs.k - cfg.hysteresis) fs.armed = true;
        if (t.slowSuspected || alarm) fs.peakExcess = Math.max(fs.peakExcess, fs.phi - fs.k);
        if (wasS != fs.suspected()) {
            String which = "field:" + fs.field + (isNode ? "" : "@" + fs.unit);
            sink.transition(new Records.Transition(t.name, tMs, which, wasS ? "S" : "T", fs.suspected() ? "S" : "T", fs.phi, cfg.resourceOf(fs.field), isNode ? "node" : "link"));
        }
        if (cfg.recordIntervals) {
            sink.interval(new Records.IntervalRecord(t.name, fs.unit, fs.field, g, tMs, bin, fv.valid[0], fs.cont ? fv.y[0] : Double.NaN, fv.lnx[0],
                fs.cont ? fv.z[0] : Double.NaN, nVal, wVal, eRaw, e, ell, fs.G, fs.phi, fs.k, alarm, fs.suspected(), peersUsed, nExpected));
        }
        pr.learn.add(new LearnSample(fs, bin, e, eRaw, nVal, fv.valid[0]));
    }

    /** Φ_slow, its state and transitions, attribution and the verdict for target t after the steps of interval g (SPEC 5.2, 5.3). */
    void fuse(Target t, long g, long tMs, boolean partial, int peersUsed, int nExpected) {
        boolean was = t.slowSuspected;
        List<SlowVerdict.Component> comps = new ArrayList<>();
        for (Map.Entry<String, FieldState> e : t.nodeFields.entrySet()) comps.add(component(e.getValue(), e.getKey()));
        for (Map.Entry<String, FieldState> e : t.linkFields.entrySet()) comps.add(component(e.getValue(), e.getKey()));
        double phiSlow = 0.0;
        boolean anyS = false, nodeS = false, linkS = false;
        for (SlowVerdict.Component c : comps) {
            if (!c.inSlowSet) continue;
            phiSlow = Math.max(phiSlow, c.phi);
            if (c.suspected) { anyS = true; if (c.unit.equals(t.name)) nodeS = true; else linkS = true; }
        }
        if (cfg.staleInPhiSlow && !t.stale.absent()) {
            phiSlow = Math.max(phiSlow, t.stale.phi());
            if (t.stale.suspected()) anyS = true;
        }
        if (!was && anyS) {
            // the onset: candidates are the fields below their threshold before this evaluation (A10 §6, below_at_onset)
            t.slowOnsetMs = tMs; t.slowOnsetG = g;
            for (FieldState f : allFields(t)) { f.alarmAtOnset = f.preStateG == g ? f.preState : f.suspected(); f.peakExcess = f.phi - f.k; }
        }
        t.slowSuspected = anyS;
        t.phiSlow = phiSlow;
        Attribution.Result ar = null;
        if (anyS) ar = attribute(t);
        else {
            t.slowOnsetMs = NONE; t.slowOnsetG = NONE;
            for (FieldState f : allFields(t)) { f.peakExcess = Double.NEGATIVE_INFINITY; f.alarmAtOnset = false; }
        }
        t.resource = anyS ? ar.resource : null;
        t.scope = anyS ? (nodeS ? "node" : linkS ? "link" : "unknown") : null;
        if (!partial) { t.lastPeersUsed = peersUsed; t.lastPeersExpected = nExpected; }
        SlowVerdict v = new SlowVerdict(t.name, tMs, g, phiSlow, anyS, t.resource, t.scope, t.stale.phi(), t.stale.suspected(), t.procPhi, peersUsed, nExpected, partial);
        for (SlowVerdict.Component c : comps) v.add(c);
        if (ar != null) v.resourceComponents.putAll(ar.components);
        for (FieldState f : t.nodeFields.values()) if (f.cont && ("F2".equals(f.field) || "F3".equals(f.field)) && finite(f.lastE)) v.capacity.put(f.field, Math.exp(-f.lastE));
        if (was != anyS) sink.transition(new Records.Transition(t.name, tMs, "slow", was ? "S" : "T", anyS ? "S" : "T", phiSlow, t.resource, t.scope));
        sink.slow(v);
    }

    Attribution.Result attribute(Target t) {
        List<Attribution.Candidate> cands = new ArrayList<>();
        for (FieldState f : allFields(t)) {
            if (!cfg.slowFields.contains(f.field)) continue;
            String r = cfg.resourceOf(f.field);
            if (r == null) continue;
            cands.add(new Attribution.Candidate(fieldKey(t, f), r, f.peakExcess, f.alarmAtOnset));
        }
        return Attribution.name(cands, cfg.attrMargin);
    }

    static String fieldKey(Target t, FieldState f) { return f.field + (f.unit.equals(t.name) ? "" : "@" + f.unit); }

    List<FieldState> allFields(Target t) {
        List<FieldState> out = new ArrayList<>(t.nodeFields.values());
        out.addAll(t.linkFields.values());
        return out;
    }

    SlowVerdict.Component component(FieldState fs, String fid) {
        return new SlowVerdict.Component(fid, fs.unit, fs.phi, fs.k, fs.suspected(), cfg.slowFields.contains(fid), fs.peakExcess, fs.alarmAtOnset);
    }

    // ================================================================== learning, shadow, re-baselining (SPEC 4.4-4.6)

    /**
     * Phase 4 after the complete evaluation of a target's interval. The post-state gate (S-A3a): the samples are
     * admitted to the live baseline only when the node's Φ_slow, Φ_stop and φ_stale are all T after the evaluation.
     * The shadow (S-A3b) follows Φ_slow's state alone, as SPEC 4.5 says: filled by an evaluation that leaves Φ_slow S,
     * cleared by one that leaves it T (review finding 3: the first version used the three-state gate for the shadow too).
     */
    void learnPhase(Target t, PendingRow pr) {
        boolean trusted = !t.slowSuspected && !t.stopSuspected && !t.stale.suspected();   // the live baseline's gate (S-A3a, SPEC 4.4)
        boolean slowT = !t.slowSuspected;                                                   // the shadow's gate: Φ_slow's state alone (S-A3b, SPEC 4.5; review finding 3)
        if (slowT && cfg.rebaseEnabled) for (FieldState f : allFields(t)) f.clearShadow();
        for (LearnSample ls : pr.learn) {
            FieldState fs = ls.fs;
            if (!ls.valid || ls.bin < 0 || !finite(ls.e)) continue;                      // no evidence
            if (slowT && !trusted) continue;                                                 // Φ_slow T but Φ_stop or φ_stale S: neither learned nor shadowed
            if (trusted) {
                if (!cfg.learnEnabled || Double.isNaN(cfg.learnTauS) || cfg.learnTauS <= 0) continue;
                // the node's own residual against its own curve plus offsets (cont); the smoothed log ratio ln((n + 1) / (μ0 + 1)) (count)
                double eOwn = fs.cont ? ls.eOwn : Math.log((ls.n + 1.0) / (ls.e + 1.0));
                if (!finite(eOwn)) continue;
                double dt = cfg.intervalS;
                double step = (dt / cfg.learnTauS) * eOwn;
                double cap = Double.isNaN(cfg.learnDriftRate) ? Double.POSITIVE_INFINITY : cfg.learnDriftRate * dt / 3600.0;
                if (step > cap) step = cap; else if (step < -cap) step = -cap;
                if (step != 0.0) {
                    fs.offsets[ls.bin] += step;
                    fs.learnUpdates++; learnUpdates++;
                    fs.learnMaxStep = Math.max(fs.learnMaxStep, Math.abs(step));
                }
            } else if (cfg.rebaseEnabled) {
                if (fs.cont) fs.shadow(ls.bin, ls.e, Double.NaN, Double.NaN);        // the deployed residual (peer-relative for peer fields)
                else fs.shadow(ls.bin, Double.NaN, ls.n, ls.e);                      // the (n, μ0) pair
            }
        }
    }

    /** S-A3c and S-A3d at a tick that leaves the target suspected: the three conditions, then the execution and its record. */
    void rebaseCheck(Target t, long tMs) {
        if (t.slowOnsetMs == NONE || tMs - t.slowOnsetMs < cfg.tRebaseS * 1000.0) return;
        if (t.stopSuspected) return;
        if (t.stale.suspected() || (!t.stale.absent() && !(t.stale.phi() < cfg.staleK))) return;
        List<FieldState> fields = allFields(t);
        boolean any = false;
        for (FieldState fs : fields) if (fs.shadowTotal() >= cfg.rebaseNMin) { any = true; break; }
        if (!any) return;
        Records.Rebaseline rec = new Records.Rebaseline(t.name, tMs, t.lastEvaluatedG, t.resource, t.scope, (tMs - t.slowOnsetMs) / 1000.0);
        rec.componentsBefore.putAll(attribute(t).components);
        for (FieldState fs : fields) {
            String key = fieldKey(t, fs);
            if (!fs.suspected() || fs.shadowTotal() < cfg.rebaseNMin) { rec.cleared.add(key); continue; }   // SPEC 4.6: only fields in state S
            Records.Rebaseline.Adopted ad = new Records.Rebaseline.Adopted();
            ad.phiPeak = fs.peakExcess + fs.k; ad.phiBefore = fs.phi;
            double sumBin = 0; int nb = 0;
            for (int b = 0; b < fs.shadowCount.length; b++) {
                if (fs.shadowCount[b] < cfg.rebaseNBin) continue;
                double shift;
                if (fs.cont) {
                    List<Double> l = new ArrayList<>(fs.shadowE[b]);
                    Collections.sort(l);
                    int n = l.size();
                    shift = n % 2 == 1 ? l.get(n / 2) : 0.5 * (l.get(n / 2 - 1) + l.get(n / 2));
                } else {
                    if (fs.shadowSumN[b] <= 0) continue;                                   // Σn = 0: skipped
                    shift = Math.log(fs.shadowSumN[b] / fs.shadowSumMu[b]);
                }
                if (!finite(shift)) continue;
                ad.oldOffset.put(b, fs.offsets[b]);
                fs.offsets[b] += shift;
                ad.newOffset.put(b, fs.offsets[b]);
                ad.shift.put(b, shift);
                ad.shadowCount.put(b, fs.shadowCount[b]);
                ad.samples += fs.shadowCount[b];
                sumBin += b * fs.shadowCount[b]; nb += fs.shadowCount[b];
            }
            if (ad.shift.isEmpty()) { rec.cleared.add(key); continue; }
            ad.meanBin = nb > 0 ? sumBin / nb : Double.NaN;
            if (fs.cont && ("F2".equals(fs.field) || "F3".equals(fs.field))) {
                double mean = 0; for (double s : ad.shift.values()) mean += s; mean /= ad.shift.size();
                ad.capacity = Math.exp(-mean);
            }
            reEvaluateAfterAdoption(fs, ad);
            ad.phiAfter = fs.phi;
            rec.adopted.put(key, ad);
            adoptedFields++;
        }
        for (FieldState fs : fields) fs.clearShadow();
        rebaselines++;
        // Φ_slow after adoption: the OR of the fields' states; the attribution of what is still suspected
        boolean anyS = false, nodeS = false, linkS = false; double phi = 0;
        for (FieldState fs : fields) if (cfg.slowFields.contains(fs.field)) { phi = Math.max(phi, fs.phi); if (fs.suspected()) { anyS = true; if (fs.unit.equals(t.name)) nodeS = true; else linkS = true; } }
        if (cfg.staleInPhiSlow && !t.stale.absent()) { phi = Math.max(phi, t.stale.phi()); anyS |= t.stale.suspected(); }
        boolean was = t.slowSuspected;
        t.slowSuspected = anyS; t.phiSlow = phi;
        if (!anyS) {
            t.resource = null; t.scope = null; t.slowOnsetMs = NONE; t.slowOnsetG = NONE;
            for (FieldState f : fields) { f.peakExcess = Double.NEGATIVE_INFINITY; f.alarmAtOnset = false; }
        } else {
            t.resource = attribute(t).resource;
            t.scope = nodeS ? "node" : linkS ? "link" : "unknown";
        }
        sink.rebaseline(rec);
        if (was != anyS) sink.transition(new Records.Transition(t.name, tMs, "slow", "S", anyS ? "S" : "T", phi, t.resource, t.scope));
    }

    /**
     * S-A3d after the offsets moved: G = 0, armed, the stored predecessor dropped; the newest evaluated interval is
     * re-evaluated against the new offsets — a continuous residual shifts by −shift and becomes the predecessor of
     * the next innovation (its own innovation has no consistent predecessor, so G stays 0); a count field's expected
     * count becomes μ0 e^shift and its increment is applied, floored at 0.
     */
    void reEvaluateAfterAdoption(FieldState fs, Records.Rebaseline.Adopted ad) {
        double eOld = fs.lastE;
        int bin = fs.lastBin;
        double shift = bin >= 0 && ad.shift.containsKey(bin) ? ad.shift.get(bin) : 0.0;
        fs.resetAfterAdoption();
        if (bin < 0 || !fs.lastValid || !finite(eOld)) return;
        if (fs.cont) {
            double eNew = eOld - shift;
            fs.lastE = eNew; fs.lastOk = finite(eNew); fs.lastEll = Double.NaN;
        } else {
            double muNew = eOld * Math.exp(shift);
            double ell = countIncrementOf(fs, muNew, fs.lastN);
            fs.lastE = muNew; fs.lastOk = true; fs.lastEll = ell;
            if (finite(ell)) {
                fs.G = Math.max(0.0, ell); fs.phi = fs.G / LN10;
                if (fs.phi >= fs.k) { fs.armed = false; fs.suspicionStartMs = lastTickMs; }
            }
        }
    }

    void emitLearnSummary(Target t, long tMs) {
        Records.LearnSummary s = new Records.LearnSummary(t.name, tMs);
        boolean any = false;
        for (FieldState fs : allFields(t)) {
            if (fs.learnUpdates == 0) continue;
            any = true;
            s.updates.put(fieldKey(t, fs), (int) fs.learnUpdates);
            s.maxStep.put(fieldKey(t, fs), fs.learnMaxStep);
            fs.learnUpdates = 0; fs.learnMaxStep = 0;
        }
        if (any) sink.learn(s);
    }

    // ================================================================== counters and access (diagnostics, state file)

    public long droppedLate() { return droppedLate; }
    public long duplicates() { return duplicates; }
    /** Targets whose φ_stale has no frozen baseline (absent in the frozen setting). */
    public long staleNoBaseline() { return staleNoBaseline; }
    public long droppedLateLinks() { return droppedLateLinks; }
    /** Signatures whose age nibble of a present resource was 2 s or more (SPEC 3.4). */
    public long lateSource() { return lateSource; }
    public long hookSilentCount() { return hookSilentCount; }
    public long agentDownCount() { return agentDownCount; }
    public boolean hookSilent() { return hookSilent; }
    public boolean agentDown() { return agentDown; }
    public long removed() { return removed; }
    public long forced() { return forced; }
    public long deadlineEvaluations() { return deadlineEvaluations; }
    public long partialEvaluations() { return partialEvaluations; }
    public long rebaselines() { return rebaselines; }
    public long adoptedFields() { return adoptedFields; }
    public long learnUpdates() { return learnUpdates; }
    public int pendingIntervals() { return pendingG.size(); }
    public CoreConfig config() { return cfg; }

    /** The field states of a target (unit == target for node fields, monitor>target for link fields). */
    public List<FieldState> fieldStates(String target) {
        Target t = targets.get(target);
        return t == null ? List.of() : allFields(t);
    }

    public boolean slowSuspected(String target) { Target t = targets.get(target); return t != null && t.slowSuspected; }

    public String resource(String target) { Target t = targets.get(target); return t == null ? null : t.resource; }

    public double phiStale(String target) { Target t = targets.get(target); return t == null ? Double.NaN : t.stale.phi(); }

    public StaleWindow staleWindow(String target) { Target t = targets.get(target); return t == null ? null : t.stale; }

    public double phiProc(String target) { Target t = targets.get(target); return t == null ? Double.NaN : t.procPhi; }

    public boolean stopSuspected(String target) { Target t = targets.get(target); return t != null && t.stopSuspected; }

    public Map<String, Detector> baselines(String target) { Target t = targets.get(target); return t == null ? Map.of() : t.baselines; }

    Target rawTarget(String name) { return targets.get(name); }

    /** For the state file: every target's bookkeeping. */
    Map<String, Object> snapshotTarget(Target t) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("newest_g", t.newestG); m.put("newest_boundary_ms", t.newestBoundaryMs); m.put("last_evaluated_g", t.lastEvaluatedG);
        m.put("stop_suspected", t.stopSuspected); m.put("stop_forced", t.forced); m.put("stop_phi", StateFile.nz(t.stopPhi)); m.put("proc_phi", t.procPhi); m.put("proc_suspected", t.procSuspected);
        m.put("slow_suspected", t.slowSuspected); m.put("slow_onset_ms", t.slowOnsetMs); m.put("slow_onset_g", t.slowOnsetG);
        m.put("resource", t.resource); m.put("scope", t.scope); m.put("phi_slow", t.phiSlow);
        m.put("last_peers_used", t.lastPeersUsed); m.put("last_peers_expected", t.lastPeersExpected); m.put("evaluations", t.evaluations);
        m.put("last_learn_summary_ms", t.lastLearnSummaryMs);
        m.put("recent_stamps", new ArrayList<>(t.recentStamps));
        m.put("stale_values", StateFile.list(t.stale.values()));
        m.put("stale_phi", StateFile.nz(t.stale.phi())); m.put("stale_suspected", t.stale.suspected());
        return m;
    }

    void restoreTarget(Target t, Map<String, Object> m) {
        t.newestG = StateFile.lng(m.get("newest_g")); t.newestBoundaryMs = StateFile.lng(m.get("newest_boundary_ms")); t.lastEvaluatedG = StateFile.lng(m.get("last_evaluated_g"));
        t.stopSuspected = Boolean.TRUE.equals(m.get("stop_suspected")); t.forced = Boolean.TRUE.equals(m.get("stop_forced")); t.stopPhi = StateFile.unz(m.get("stop_phi"));
        t.procPhi = StateFile.dbl(m.get("proc_phi")); t.procSuspected = Boolean.TRUE.equals(m.get("proc_suspected"));
        t.slowSuspected = Boolean.TRUE.equals(m.get("slow_suspected")); t.slowOnsetMs = StateFile.lng(m.get("slow_onset_ms")); t.slowOnsetG = StateFile.lng(m.get("slow_onset_g"));
        t.resource = m.get("resource") == null ? null : m.get("resource").toString(); t.scope = m.get("scope") == null ? null : m.get("scope").toString();
        t.phiSlow = StateFile.dbl(m.get("phi_slow"));
        t.lastPeersUsed = (int) StateFile.lng(m.get("last_peers_used")); t.lastPeersExpected = (int) StateFile.lng(m.get("last_peers_expected"));
        t.evaluations = StateFile.lng(m.get("evaluations")); t.lastLearnSummaryMs = StateFile.lng(m.get("last_learn_summary_ms"));
        t.recentStamps.clear();
        for (Object o : (List<?>) m.get("recent_stamps")) t.recentStamps.add(((Number) o).longValue());
        double[] sv = StateFile.arr(m.get("stale_values"));
        t.stale.restore(sv, StateFile.unz(m.get("stale_phi")), Boolean.TRUE.equals(m.get("stale_suspected")));
    }
}
