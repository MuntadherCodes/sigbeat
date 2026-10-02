package io.sigphi.cassandra;

import io.sigphi.core.Detector;
import io.sigphi.core.Detectors;
import io.sigphi.core.Events;
import io.sigphi.core.PeerRegistry;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;

/**
 * Shadow-mode evaluator (PROTOCOL.md §5). One thread polls the gossip endpoint table every
 * {@code pollMs}; a heartbeat arrival for a target is the first observation of a new (generation,
 * heartbeat version) pair, timestamped with the endpoint state's own update time. Every detector for
 * that target receives the identical (t, signature) tuple. A 1 Hz tick re-evaluates and samples every
 * target. Nothing here influences Cassandra's own failure detector.
 */
public final class ShadowMonitor implements Runnable {
    private final GossipView gossip;
    private final String monitor;
    private final List<String> keys;
    private final Map<String, Map<String, String>> params;
    private final long pollMs;
    private final JsonlWriter trace;
    private final JsonlWriter events;
    private final Thread thread;

    private static final class TargetState {
        final Map<String, Detector> dets = new LinkedHashMap<>();
        int generation = -1, hbVersion = -1;
        long lastUpdateNanos = Long.MIN_VALUE;
        boolean sampled = false;
    }

    private final Map<String, TargetState> targets = new TreeMap<>();
    private final PeerRegistry registry = new PeerRegistry();   // sigphi-rel peer medians; monitor thread only
    private final ConcurrentLinkedQueue<Runnable> sideInputs = new ConcurrentLinkedQueue<>();
    /** target -> detector -> level (for /status). */
    private final Map<String, Map<String, Double>> status = new ConcurrentHashMap<>();
    /** detector -> compute-time reservoir. */
    private final Map<String, LatencyReservoir> compute = new ConcurrentHashMap<>();

    public ShadowMonitor(GossipView gossip, List<String> keys, Map<String, Map<String, String>> params,
                         long pollMs, JsonlWriter trace, JsonlWriter events) {
        this.gossip = gossip;
        this.monitor = gossip.localNode();
        this.keys = keys;
        this.params = params;
        this.pollMs = pollMs;
        this.trace = trace;
        this.events = events;
        for (String k : keys) compute.put(k, new LatencyReservoir());
        this.thread = new Thread(this, "sigphi-monitor");
        this.thread.setDaemon(true);
    }

    public void start() { thread.start(); }

    public Map<String, Map<String, Double>> status() { return status; }

    public Map<String, LatencyReservoir> compute() { return compute; }

    /** Side input from the OOB scraper (thread-safe). */
    public void onScrape(String target, long t, boolean ok, Map<String, Double> metrics) {
        sideInputs.add(() -> { Detector d = det(target, "phi-oob"); if (d != null) d.onScrape(t, ok, metrics); });
    }

    /** Side input from the ECHO prober (thread-safe). */
    public void onProbe(String target, long t, boolean timeout) {
        sideInputs.add(() -> { Detector d = det(target, "iaso"); if (d != null) d.onProbe(t, timeout); });
    }

    private Detector det(String target, String key) {
        TargetState ts = targets.get(target);
        return ts == null ? null : ts.dets.get(key);
    }

    private TargetState state(String target) {
        TargetState ts = targets.get(target);
        if (ts == null) {
            ts = new TargetState();
            for (String k : keys) ts.dets.put(k, Detectors.make(k, params.get(k), registry, target));
            targets.put(target, ts);
        }
        return ts;
    }

    @Override
    public void run() {
        long nextTick = (System.currentTimeMillis() / 1000 + 1) * 1000;
        while (!Thread.currentThread().isInterrupted()) {
            long loopStart = System.currentTimeMillis();
            try {
                Runnable r;
                while ((r = sideInputs.poll()) != null) r.run();
                poll();
                long now = System.currentTimeMillis();
                if (now >= nextTick) {
                    tick(nextTick);
                    nextTick += 1000;
                    if (now - nextTick > 5000) nextTick = (now / 1000 + 1) * 1000; // fell far behind: resynchronise
                }
            } catch (Throwable e) {
                System.err.println("[sigphi] monitor error: " + e);
            }
            long sleep = pollMs - (System.currentTimeMillis() - loopStart);
            if (sleep > 0) { try { Thread.sleep(sleep); } catch (InterruptedException e) { return; } }
        }
    }

    private void poll() {
        List<GossipView.Peer> peers = gossip.peers();
        long nowMs = System.currentTimeMillis();
        long nowNanos = System.nanoTime();
        for (GossipView.Peer p : peers) {
            TargetState ts = state(p.name);
            boolean first = ts.hbVersion < 0;
            boolean changed = p.generation != ts.generation || p.heartbeatVersion != ts.hbVersion;
            if (!changed) continue;
            long t;
            if (!first && p.updateNanos != ts.lastUpdateNanos && p.updateNanos != 0) {
                t = nowMs - (nowNanos - p.updateNanos) / 1_000_000L;   // arrival instant recorded by Gossiper
                if (t > nowMs) t = nowMs;
            } else {
                t = nowMs;
            }
            ts.generation = p.generation;
            ts.hbVersion = p.heartbeatVersion;
            ts.lastUpdateNanos = p.updateNanos;
            ts.sampled = true;
            Map<String, Object> tl = new LinkedHashMap<>();
            tl.put("kind", "hb");
            tl.put("t", t);
            tl.put("monitor", monitor);
            tl.put("target", p.name);
            tl.put("hb_ver", p.heartbeatVersion);
            tl.put("gen", p.generation);
            tl.put("sig", p.x1);
            tl.put("sig_ver", p.x1Version);
            trace.write(tl);
            Map<String, Double> st = status.computeIfAbsent(p.name, k -> new ConcurrentHashMap<>());
            for (Map.Entry<String, Detector> e : ts.dets.entrySet()) {
                Detector d = e.getValue();
                long c0 = System.nanoTime();
                Detector.Transition tr = d.onArrival(t, p.x1);
                compute.get(e.getKey()).record(System.nanoTime() - c0);
                st.put(e.getKey(), d.level());
                if (tr != null) events.write(Events.transition(t, monitor, p.name, d, tr));
            }
        }
    }

    private void tick(long t) {
        for (Map.Entry<String, TargetState> te : targets.entrySet()) {
            TargetState ts = te.getValue();
            if (!ts.sampled) continue;
            Map<String, Double> st = status.computeIfAbsent(te.getKey(), k -> new ConcurrentHashMap<>());
            for (Map.Entry<String, Detector> e : ts.dets.entrySet()) {
                Detector d = e.getValue();
                long c0 = System.nanoTime();
                Detector.Transition tr = d.evaluate(t);
                compute.get(e.getKey()).record(System.nanoTime() - c0);
                st.put(e.getKey(), d.level());
                if (tr != null) events.write(Events.transition(t, monitor, te.getKey(), d, tr));
                events.write(Events.sample(t, monitor, te.getKey(), d));
            }
        }
    }

    /** Fixed-size sample reservoir of nanosecond latencies with p50/p99 (for overhead.jsonl). */
    public static final class LatencyReservoir {
        private final long[] buf = new long[8192];
        private int n = 0;
        private long calls = 0;
        private final java.util.Random rnd = new java.util.Random(7);

        synchronized void record(long ns) {
            calls++;
            if (n < buf.length) buf[n++] = ns;
            else { int i = rnd.nextInt((int) Math.min(Integer.MAX_VALUE, calls)); if (i < buf.length) buf[i] = ns; }
        }

        public synchronized long[] percentiles() {
            if (n == 0) return new long[]{0, 0, 0};
            long[] c = Arrays.copyOf(buf, n);
            Arrays.sort(c);
            return new long[]{c[(int) Math.floor(0.50 * (n - 1))], c[(int) Math.floor(0.99 * (n - 1))], calls};
        }
    }

    /** Detector keys in use (for diagnostics). */
    public List<String> keys() { return new ArrayList<>(keys); }
}
