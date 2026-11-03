package io.sigphi.cassandra;

import io.sigphi.core.Config;
import io.sigphi.core.Detector;
import io.sigphi.core.Json;
import io.sigphi.core.io.JsonlWriter;
import io.sigphi.core.live.Core;
import io.sigphi.core.live.CoreConfig;
import io.sigphi.core.live.EventsSink;
import io.sigphi.core.live.Trace;
import io.sigphi.core.model.ModelFile;
import java.net.InetAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

/**
 * Wires the adapter together inside the Cassandra JVM (SPEC.md 1.3, 1.4, 6.2): the core and its thread, the agent
 * link (hello, work at every 10-s boundary, the agent's sig fed to the core and published in gossip X1, its links),
 * the X1 subscription for the peers' signatures, the 1-s tick, the OOB scraper and ECHO prober, the overhead recorder
 * and the HTTP status. {@link #start} takes a {@link GossipView}, so the whole runtime runs against a fake view in tests.
 */
public final class SigPhiRuntime {
    /** The -Dsigphi.* properties, parsed once. */
    public static final class Settings {
        public String node, nodemap, out = "/var/log/sigphi", model = "/opt/sigphi/model.json", config = "/opt/sigphi/config.json", arm;
        public String agentHost = "127.0.0.1"; public int agentPort = 9116, agentHttpPort = 9114, port = 9115;
        public List<String> detectors = new ArrayList<>(Arrays.asList("timeout", "phi-cassandra", "phi-normal", "phi-oob", "iaso"));
        public boolean learn = false, rebase = false, staleInSlow = false, recordIntervals = false, samples = true, publish = true;
        public double learnTauS = Double.NaN, learnDriftRate = Double.NaN, tRebaseS = 600; public int rebaseNMin = 30, rebaseNBin = 6;
        public double staleMu = Double.NaN, staleSd = Double.NaN, staleK = Double.NaN;
        public String keyspace = "keyspace1", table = "standard1";
        public long echoDeadlineMs = 100, workOffsetMs = 20;
        public String bind;                                   // the HTTP bind address; default: the node's address from the nodemap

        public static Settings from(Properties p) {
            Settings s = new Settings();
            s.node = p.getProperty("sigphi.node");
            s.nodemap = p.getProperty("sigphi.nodemap");
            s.out = p.getProperty("sigphi.out", s.out);
            s.model = p.getProperty("sigphi.model", s.model);
            s.config = p.getProperty("sigphi.config", s.config);
            s.arm = p.getProperty("sigphi.arm");
            String agent = p.getProperty("sigphi.agent", "127.0.0.1:9116");
            int c = agent.lastIndexOf(':');
            s.agentHost = c > 0 ? agent.substring(0, c) : agent;
            s.agentPort = c > 0 ? Integer.parseInt(agent.substring(c + 1)) : 9116;
            s.agentHttpPort = Integer.parseInt(p.getProperty("sigphi.agent_port", "9114"));
            s.port = Integer.parseInt(p.getProperty("sigphi.port", "9115"));
            String d = p.getProperty("sigphi.detectors");
            if (d != null) { s.detectors = new ArrayList<>(); for (String x : d.split(",")) if (!x.isBlank()) s.detectors.add(x.trim()); }
            s.learn = Boolean.parseBoolean(p.getProperty("sigphi.learn", "false"));
            s.learnTauS = dbl(p, "sigphi.tau_s", Double.NaN); s.learnDriftRate = dbl(p, "sigphi.drift_rate", Double.NaN);
            s.rebase = Boolean.parseBoolean(p.getProperty("sigphi.rebase", "false"));
            s.tRebaseS = dbl(p, "sigphi.t_rebase_s", 600); s.rebaseNMin = (int) dbl(p, "sigphi.n_min", 30); s.rebaseNBin = (int) dbl(p, "sigphi.n_bin", 6);
            s.staleInSlow = Boolean.parseBoolean(p.getProperty("sigphi.stale_in_slow", "false"));
            s.staleMu = dbl(p, "sigphi.stale_mu", Double.NaN); s.staleSd = dbl(p, "sigphi.stale_sd", Double.NaN); s.staleK = dbl(p, "sigphi.stale_k", Double.NaN);
            s.recordIntervals = Boolean.parseBoolean(p.getProperty("sigphi.record_intervals", "false"));
            s.samples = Boolean.parseBoolean(p.getProperty("sigphi.samples", "true"));
            s.publish = Boolean.parseBoolean(p.getProperty("sigphi.signature", "true"));
            s.keyspace = p.getProperty("sigphi.keyspace", s.keyspace); s.table = p.getProperty("sigphi.table", s.table);
            s.echoDeadlineMs = (long) dbl(p, "sigphi.echo_deadline_ms", 100); s.workOffsetMs = (long) dbl(p, "sigphi.work_offset_ms", 20);
            s.bind = p.getProperty("sigphi.bind");
            return s;
        }

        static double dbl(Properties p, String k, double d) { String v = p.getProperty(k); return v == null ? d : Double.parseDouble(v); }
    }

    private final SigPhiFailureDetector fd;
    private final GossipView gossip;
    private final NodeNames names;
    private final String node;
    private final Settings s;
    private final Map<String, JsonlWriter> writers = new LinkedHashMap<>();
    private final Core core;
    private final StatusSink sink;
    private final Trace.Recorder recorder;
    private final JsonlWriter traceW;
    private final AgentLink agent;
    private final WorkCounters work;
    private final ScheduledExecutorService sched = Executors.newScheduledThreadPool(2, r -> { Thread t = new Thread(r, "sigphi-sched"); t.setDaemon(true); return t; });
    private final OobScraper scraper;
    private final EchoProber prober;
    private final OverheadRecorder overhead;
    private final HttpStatus http;
    private final AtomicBoolean publishing;
    private volatile String lastSig;
    private volatile long lastSigS = 0, lastSigMs = 0;
    private volatile Map<String, Object> lastHook = Collections.emptyMap();
    private volatile Map<String, Object> agentStatus = Collections.emptyMap();
    private volatile Map<String, Object> status = Collections.emptyMap();
    private final LongAdder publishErrors = new LongAdder(), agentErrors = new LongAdder(), x1Received = new LongAdder(), sigsFromAgent = new LongAdder(), linksFromAgent = new LongAdder(), workSent = new LongAdder(), workSkipped = new LongAdder();
    /** Signatures whose req was absent for any reason (a missed report, or a report without the table's counters): counted on its own, never hook silence. */
    private final LongAdder reqAbsent = new LongAdder();
    private final long startedMs = System.currentTimeMillis();
    private boolean modelMissing = false;
    private final AtomicBoolean skipNextWork = new AtomicBoolean(false);
    /** SPEC 1.2: consecutive boundaries whose signature carried no work report; two in a row raise hook_silent (review finding 4). */
    private volatile int consecutiveAbsent = 0;
    private volatile boolean hookSilent = false;
    static final int HOOK_SILENT_AFTER = 2;

    /** The bootstrap thread of the public constructor: wait for gossip, then start against the real Gossiper. */
    static void startWhenGossipIsUp(SigPhiFailureDetector fd) throws Exception {
        Settings s = Settings.from(System.getProperties());
        String node = s.node != null ? s.node : InetAddress.getLocalHost().getHostName();
        CassandraGossip gossip = new CassandraGossip(node, fd.names());
        while (true) {
            try {
                if (gossip.isEnabled()) break;
            } catch (Throwable t) {
                // the Gossiper is not initialised yet
            }
            Thread.sleep(1000);
        }
        Thread.sleep(2000);
        SigPhiRuntime rt = start(fd, gossip, node, s);
        System.err.println("[sigphi] started on " + node + " mode=" + fd.mode().name().toLowerCase() + " agent=" + s.agentHost + ":" + s.agentPort
                + " model=" + s.model + " out=" + s.out + " port=" + rt.http.port() + " detectors=" + s.detectors);
    }

    public static SigPhiRuntime start(SigPhiFailureDetector fd, GossipView gossip, String node, Settings s) throws Exception {
        SigPhiRuntime rt = new SigPhiRuntime(fd, gossip, node, s);
        rt.startAll();
        fd.setRuntime(rt);
        return rt;
    }

    private SigPhiRuntime(SigPhiFailureDetector fd, GossipView gossip, String node, Settings s) throws Exception {
        this.fd = fd; this.gossip = gossip; this.node = node; this.s = s; this.names = fd.names();
        this.publishing = new AtomicBoolean(s.publish);
        Path out = Paths.get(s.out);
        Files.createDirectories(out);
        traceW = new JsonlWriter(out, "trace", 60);
        JsonlWriter eventsW = new JsonlWriter(out, "events", 60);
        JsonlWriter oobW = new JsonlWriter(out, "oob", 0), echoW = new JsonlWriter(out, "echo", 0), overheadW = new JsonlWriter(out, "overhead", 0);
        writers.put("trace", traceW); writers.put("events", eventsW); writers.put("oob", oobW); writers.put("echo", echoW); writers.put("overhead", overheadW);

        List<String> nodeList = new ArrayList<>(names.snapshot().keySet());
        if (!nodeList.contains(node)) nodeList.add(node);
        Config cfg = Files.isRegularFile(Paths.get(s.config)) ? Config.load(Paths.get(s.config))
                : new Config(Json.parseObject(io.sigphi.cassandra.tools.FlatModel.configJson(nodeList, 50, 10, "lo")));
        ModelFile mf;
        if (Files.isRegularFile(Paths.get(s.model))) mf = ModelFile.load(Paths.get(s.model));
        else {
            // no model yet (the first run of a local cluster, SPEC 7.4): Φ_stop, φ_stale and the baselines only, the trace records everything
            modelMissing = true;
            String firstArm = s.arm != null ? s.arm : cfg.arms().isEmpty() ? "local" : cfg.arms().get(0);
            mf = new ModelFile(Json.parseObject("{\"meta\": {}, \"arms\": {\"" + firstArm + "\": {}}}"));
        }
        String arm = s.arm != null ? s.arm : mf.arms.keySet().iterator().next();
        CoreConfig cc = CoreConfig.fromKillTest(cfg, mf);
        cc.learnEnabled = s.learn; cc.learnTauS = s.learnTauS; cc.learnDriftRate = s.learnDriftRate;
        cc.rebaseEnabled = s.rebase; cc.tRebaseS = s.tRebaseS; cc.rebaseNMin = s.rebaseNMin; cc.rebaseNBin = s.rebaseNBin;
        cc.staleInPhiSlow = s.staleInSlow; cc.recordIntervals = s.recordIntervals;
        if (!Double.isNaN(s.staleMu)) cc.staleMu = s.staleMu;
        if (!Double.isNaN(s.staleSd)) cc.staleSd = s.staleSd;
        if (!Double.isNaN(s.staleK)) cc.staleK = s.staleK;
        cc.baselines = new ArrayList<>(s.detectors);
        // the core's Φ_stop takes the wrapper's constants, so the logged Φ_stop equals the synchronous one by construction
        cc.stopThreshold = fd.stopSync().threshold();
        cc.stopInitialMs = Long.getLong("cassandra.fd_initial_value_ms", 2000L);
        cc.stopMaxIntervalMs = Long.getLong("cassandra.fd_max_interval_ms", 2000L);
        cc.stopMaxLocalPauseMs = Long.getLong("cassandra.max_local_pause_in_ms", 5000L);
        sink = new StatusSink(new EventsSink(eventsW, node, s.samples));
        core = new Core(cc, cfg, mf, arm, node, sink);
        recorder = new Trace.Recorder(core, traceW);

        work = new WorkCounters(s.keyspace, s.table);
        Map<String, Object> hello = new LinkedHashMap<>();
        hello.put("host", "cassandra"); hello.put("pid", ProcessHandle.current().pid()); hello.put("version", cassandraVersion()); hello.put("node", node);
        agent = new AgentLink(s.agentHost, s.agentPort, hello, new AgentListener());
        scraper = s.detectors.contains("phi-oob") ? new OobScraper(gossip, fd.coreThread(), oobW, s.agentHttpPort) : null;
        prober = s.detectors.contains("iaso") ? new EchoProber(gossip, fd.coreThread(), echoW, s.echoDeadlineMs) : null;
        overhead = new OverheadRecorder(node, gossip, this, overheadW);
        String bind = s.bind != null ? s.bind : names.addressFor(node);
        http = new HttpStatus(bind, s.port, this);
    }

    private static String cassandraVersion() {
        try { return org.apache.cassandra.utils.FBUtilities.getReleaseVersionString(); } catch (Throwable t) { return "unknown"; }
    }

    private void startAll() {
        fd.coreThread().start(recorder, null);
        // the peers' signatures from gossip
        gossip.subscribeX1((peer, value, now) -> {
            if (peer.equals(node)) return;
            x1Received.increment();
            fd.coreThread().offer("sig", r -> r.onSignature(peer, now, value));
        });
        agent.start();
        // the 1-s tick at whole seconds of the wall clock; the status snapshot after each tick
        long now = System.currentTimeMillis();
        long firstTick = (now / 1000 + 1) * 1000;
        AtomicLong nextTick = new AtomicLong(firstTick);
        sched.scheduleAtFixedRate(() -> {
            long t = nextTick.getAndAdd(1000);
            long n = System.currentTimeMillis();
            if (n - t > 5000) { t = (n / 1000) * 1000; nextTick.set(t + 1000); }   // fell far behind: resynchronise
            final long tt = t;
            fd.coreThread().offer("tick", r -> { r.tick(tt); status = buildStatus(tt); });
        }, Math.max(1, firstTick - now), 1000, TimeUnit.MILLISECONDS);
        // the work report at every 10-s boundary, offsetMs after it (one-shot tasks re-armed from the wall clock, so a report
        // never precedes its boundary), and the status exchange with the agent
        scheduleWork();
        if (scraper != null) scraper.start();
        if (prober != null) prober.start();
        overhead.start();
        http.start();
        Runtime.getRuntime().addShutdownHook(new Thread(this::stop, "sigphi-shutdown"));
    }

    private void scheduleWork() {
        long now = System.currentTimeMillis();
        long boundary = (now / 1000 / 10 + 1) * 10;                      // the next boundary (epoch seconds)
        long fireAt = boundary * 1000L + s.workOffsetMs;
        sched.schedule(() -> {
            try {
                long b = boundary;
                if (System.currentTimeMillis() < b * 1000L) {          // woke early: never report before the boundary
                    try { Thread.sleep(b * 1000L - System.currentTimeMillis()); } catch (InterruptedException ignored) { }
                }
                sendWork(b);
            } finally {
                scheduleWork();
            }
        }, Math.max(1, fireAt - now), TimeUnit.MILLISECONDS);
    }

    void sendWork(long boundaryS) {
        try {
            Map<String, Object> counters = work.read();
            long now = System.currentTimeMillis();
            final long late = now - boundaryS * 1000L;
            if (skipNextWork.compareAndSet(true, false)) {
                // SPEC 7.4 check 2: one dropped work report; the agent must send req absent, never zero
                fd.coreThread().offer("work", r -> r.work(now, boundaryS, Map.of("skipped", 1), late));
                workSkipped.increment();
            } else {
                Map<String, Object> msg = new LinkedHashMap<>();
                msg.put("k", "work"); msg.put("s", boundaryS); msg.put("t", now / 1000.0);
                msg.putAll(counters);
                boolean sent = agent.send(msg);
                if (sent) workSent.increment();
                fd.coreThread().offer("work", r -> r.work(now, boundaryS, counters, late));
            }
            Map<String, Object> st = new LinkedHashMap<>();
            st.put("k", "status"); st.put("status", status);
            agent.send(st);
            Map<String, Object> ask = new LinkedHashMap<>();
            ask.put("k", "status");
            agent.send(ask);
        } catch (Throwable t) {
            agentErrors.increment();
        }
    }

    /** The agent's messages (SPEC 1.3). */
    private final class AgentListener implements AgentLink.Listener {
        @Override public void onSig(Map<String, Object> m, long now) {
            String b64 = Json.asString(m.get("b64"));
            if (b64 == null) return;
            sigsFromAgent.increment();
            lastSig = b64; lastSigMs = now;
            Object sObj = m.get("s");
            if (sObj instanceof Number) lastSigS = ((Number) sObj).longValue();
            Object hook = m.get("hook");
            if (hook instanceof Map) { @SuppressWarnings("unchecked") Map<String, Object> h = (Map<String, Object>) hook; lastHook = h; }
            if (Boolean.TRUE.equals(m.get("req_absent"))) reqAbsent.increment();
            // hook_silent (SPEC 1.2): two consecutive boundaries without the host's work report (the agent's hook.absent — a
            // report that arrived but lacked the table's counters is req absent, not hook silence); back once a report is matched
            consecutiveAbsent = workMissing(m) ? consecutiveAbsent + 1 : 0;
            boolean silentNow = consecutiveAbsent >= HOOK_SILENT_AFTER;
            if (silentNow != hookSilent) { hookSilent = silentNow; final boolean sv = silentNow; fd.coreThread().offer("hook", r -> r.onHookSilent(now, sv)); }
            if (publishing.get()) {
                try { gossip.publishX1(b64); } catch (Throwable t) { publishErrors.increment(); }
            }
            final Map<String, Object> audit = new LinkedHashMap<>();
            audit.put("k", "agent"); audit.put("t", now); audit.put("s", m.get("s")); audit.put("g", m.get("g")); audit.put("valid", m.get("valid"));
            audit.put("req_absent", m.get("req_absent")); audit.put("hook", m.get("hook"));
            fd.coreThread().offer("sig", r -> { r.onSignature(node, now, b64); traceW.write(now, audit); });
        }

        @Override public void onLinks(Map<String, Object> m, long now) {
            Object rows = m.get("links");
            Object gObj = m.get("g");
            if (!(rows instanceof List) || !(gObj instanceof Number)) return;
            linksFromAgent.increment();
            final long g = ((Number) gObj).longValue();
            for (Object o : (List<?>) rows) {
                if (!(o instanceof Map)) continue;
                @SuppressWarnings("unchecked") Map<String, Object> row = (Map<String, Object>) o;
                String ip = Json.asString(row.get("peer"));
                if (ip == null) continue;
                String peer = names.nameForIp(ip);
                if (peer.equals(node)) continue;
                final double rtt = num(row.get("rtt_ms")), dr = num(row.get("d_retrans")), ds = num(row.get("d_segs"));
                fd.coreThread().offer("link", r -> r.onLink(peer, now, g, rtt, dr, ds));
            }
        }

        @Override public void onStatus(Map<String, Object> m, long now) { agentStatus = m; }
        @Override public void onError(Map<String, Object> m, long now) { agentErrors.increment(); }
        /** SPEC 1.2: agent_down is logged (as a core input, so the replay carries it) and the link reconnects with a 1-s backoff (AgentLink). */
        @Override public void onDisconnected(long now) { fd.coreThread().offer("agent_link", r -> r.onAgentLink(now, false)); }
        @Override public void onConnected(long now) { fd.coreThread().offer("agent_link", r -> r.onAgentLink(now, true)); }
    }

    static double num(Object o) { return o instanceof Number ? ((Number) o).doubleValue() : Double.NaN; }

    /** The agent's sig says the host's work message for the boundary was missing: {@code hook.absent} is true (SPEC 1.2). */
    static boolean workMissing(Map<String, Object> sig) {
        Object hook = sig.get("hook");
        if (!(hook instanceof Map)) return false;
        return Boolean.TRUE.equals(((Map<?, ?>) hook).get("absent"));
    }

    // ------------------------------------------------------------------ status (built on the core thread)
    Map<String, Object> buildStatus(long tMs) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("node", node); m.put("t", tMs); m.put("mode", fd.mode().name().toLowerCase()); m.put("uptime_s", (tMs - startedMs) / 1000);
        Map<String, Object> targets = sink.targets();
        for (String t : core.targets()) {
            @SuppressWarnings("unchecked") Map<String, Object> tm = (Map<String, Object>) targets.computeIfAbsent(t, k -> new LinkedHashMap<String, Object>());
            Map<String, Object> b = new LinkedHashMap<>();
            for (Map.Entry<String, Detector> e : core.baselines(t).entrySet()) {
                Map<String, Object> x = new LinkedHashMap<>();
                x.put("level", StatusSink.nz(e.getValue().level())); x.put("suspect", e.getValue().isSuspected());
                b.put(e.getKey(), x);
            }
            tm.put("baselines", b);
            tm.put("phi_stale_absent", core.staleWindow(t) == null || core.staleWindow(t).absent());
        }
        m.put("targets", targets);
        Map<String, Object> c = new LinkedHashMap<>();
        c.put("dropped_inputs", fd.coreThread().droppedByKind()); c.put("dropped_total", fd.coreThread().droppedTotal());
        c.put("wrapper_errors", fd.wrapperErrorsByCall()); c.put("wrapper_errors_total", fd.wrapperErrorsTotal());
        c.put("core_errors", fd.coreThread().coreErrors()); c.put("queue_depth", fd.coreThread().depth());
        c.put("dropped_late", core.droppedLate()); c.put("duplicates", core.duplicates()); c.put("dropped_late_links", core.droppedLateLinks());
        c.put("deadline_evaluations", core.deadlineEvaluations()); c.put("partial_evaluations", core.partialEvaluations());
        c.put("rebaselines", core.rebaselines()); c.put("learn_updates", core.learnUpdates()); c.put("stale_no_baseline", core.staleNoBaseline());
        c.put("late_source", core.lateSource()); c.put("hook_silent", core.hookSilent()); c.put("hook_silent_count", core.hookSilentCount());
        c.put("agent_down", core.agentDown()); c.put("agent_down_count", core.agentDownCount()); c.put("removed", core.removed()); c.put("forced", core.forced());
        c.put("pending_intervals", core.pendingIntervals()); c.put("slow_verdicts", sink.slowVerdicts()); c.put("stop_verdicts", sink.stopVerdicts());
        c.put("convictions", fd.convictPath().convictions()); c.put("x1_received", x1Received.sum());
        m.put("core", c);
        m.put("agent", agentSummary());
        m.put("req_factor", work.reqFactor());
        m.put("signature_enabled", publishing.get());
        m.put("model_missing", modelMissing);
        m.put("work_skipped", workSkipped.sum());
        return m;
    }

    Map<String, Object> agentSummary() {
        Map<String, Object> a = new LinkedHashMap<>();
        a.put("connected", agent.connected()); a.put("connects", agent.connects()); a.put("send_errors", agent.sendErrors()); a.put("received", agent.received());
        a.put("sigs", sigsFromAgent.sum()); a.put("links", linksFromAgent.sum()); a.put("work_sent", workSent.sum()); a.put("errors", agentErrors.sum());
        a.put("publish_errors", publishErrors.sum()); a.put("last_sig_s", lastSigS); a.put("last_sig_age_ms", lastSigMs == 0 ? null : System.currentTimeMillis() - lastSigMs);
        a.put("last_hook", lastHook); a.put("work_missing_beans", work.lastMissing()); a.put("req_absent_count", reqAbsent.sum());
        Object hook = agentStatus.get("hook");
        if (hook instanceof Map) {
            @SuppressWarnings("unchecked") Map<String, Object> h = (Map<String, Object>) hook;
            a.put("hook_late", h.get("late")); a.put("hook_absent", h.get("absent")); a.put("hook_refused", h.get("refused"));
        }
        return a;
    }

    public Map<String, Object> status() { return status; }

    public Map<String, Object> health() {
        Map<String, Object> m = new LinkedHashMap<>();
        boolean coreAlive = fd.coreThread().alive();
        m.put("ok", coreAlive && fd.coreThread().coreErrors() == 0 && fd.wrapperErrorsTotal() == 0);
        m.put("node", node); m.put("mode", fd.mode().name().toLowerCase()); m.put("core_thread", coreAlive); m.put("agent_connected", agent.connected());
        m.put("dropped_inputs", fd.coreThread().droppedTotal()); m.put("wrapper_errors", fd.wrapperErrorsTotal()); m.put("core_errors", fd.coreThread().coreErrors());
        Throwable e = fd.coreThread().lastError() != null ? fd.coreThread().lastError() : fd.lastError();
        if (e != null) m.put("last_error", e.toString());
        Map<String, Object> w = new LinkedHashMap<>();
        for (Map.Entry<String, JsonlWriter> x : writers.entrySet()) {
            Map<String, Object> s2 = new LinkedHashMap<>();
            s2.put("written", x.getValue().lines()); s2.put("dropped", x.getValue().dropped());
            w.put(x.getKey(), s2);
        }
        m.put("writers", w);
        return m;
    }

    public String lastSignature() { return lastSig; }
    public boolean publishing() { return publishing.get(); }
    public void setPublishing(boolean on) { publishing.set(on); }
    public void setReqFactor(double f) { work.setReqFactor(f); }
    public void skipNextWork() { skipNextWork.set(true); }
    public boolean modelMissing() { return modelMissing; }
    public SigPhiFailureDetector detector() { return fd; }
    public Core core() { return core; }
    public AgentLink agent() { return agent; }
    public HttpStatus http() { return http; }
    public Settings settings() { return s; }

    public void stop() {
        try { sched.shutdownNow(); } catch (Throwable ignored) { }
        if (scraper != null) scraper.stop();
        if (prober != null) prober.stop();
        overhead.stop();
        try { http.stop(); } catch (Throwable ignored) { }
        agent.stop();
        fd.coreThread().stop();
        fd.coreThread().drainNow();
        for (JsonlWriter w : writers.values()) { try { w.close(); } catch (Exception ignored) { } }
    }
}
