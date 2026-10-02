package io.sigphi.cassandra;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

/** Every 10 s: signature bytes vs local gossip state bytes, collector thread CPU, per-detector compute (overhead.jsonl). */
public final class OverheadRecorder {
    private final String node;
    private final GossipView gossip;
    private final SignatureCollector collector;
    private final ShadowMonitor monitor;
    private final JsonlWriter out;
    private long lastCpu = -1, lastT = -1;
    private final ScheduledExecutorService exec = Executors.newSingleThreadScheduledExecutor(r -> {
        Thread t = new Thread(r, "sigphi-overhead"); t.setDaemon(true); return t;
    });

    public OverheadRecorder(String node, GossipView gossip, SignatureCollector collector, ShadowMonitor monitor, JsonlWriter out) {
        this.node = node; this.gossip = gossip; this.collector = collector; this.monitor = monitor; this.out = out;
    }

    public void start() { exec.scheduleAtFixedRate(this::record, 10, 10, TimeUnit.SECONDS); }

    private void record() {
        try {
            long t = System.currentTimeMillis();
            String sig = collector.lastSignature();
            Map<String, Object> a = new LinkedHashMap<>();
            a.put("kind", "sig_bytes"); a.put("t", t); a.put("node", node);
            a.put("bytes", sig == null ? 0 : sig.length());
            a.put("gossip_state_bytes", gossip.localStateSerializedSize());
            out.write(a);

            long cpu = collector.threadCpuNanos();
            if (cpu >= 0 && lastCpu >= 0 && t > lastT) {
                Map<String, Object> b = new LinkedHashMap<>();
                b.put("kind", "sender_cpu"); b.put("t", t); b.put("node", node);
                b.put("collector_cpu_us_per_s", (cpu - lastCpu) / 1000.0 / ((t - lastT) / 1000.0));
                out.write(b);
            }
            lastCpu = cpu; lastT = t;

            for (Map.Entry<String, ShadowMonitor.LatencyReservoir> e : monitor.compute().entrySet()) {
                long[] p = e.getValue().percentiles();
                Map<String, Object> c = new LinkedHashMap<>();
                c.put("kind", "monitor_compute"); c.put("t", t); c.put("node", node); c.put("detector", e.getKey());
                c.put("interpret_ns_p50", p[0]); c.put("interpret_ns_p99", p[1]); c.put("calls", p[2]);
                out.write(c);
            }
        } catch (Throwable e) {
            System.err.println("[sigphi] overhead: " + e);
        }
    }

    public void stop() { exec.shutdownNow(); }
}
