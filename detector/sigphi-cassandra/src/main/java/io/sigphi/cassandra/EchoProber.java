package io.sigphi.cassandra;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

/**
 * IASO-style peer probing (baseline iv): once per second send an ECHO_REQ to every peer and decide at
 * {@code deadlineMs} whether it answered in time. The outcome is logged to echo.jsonl and fed to the
 * peer's Iaso detector. A late response after the deadline still counts as a timeout (the deadline is
 * the application's RPC timeout in IASO's model).
 */
public final class EchoProber {
    private final GossipView gossip;
    private final ShadowMonitor monitor;
    private final JsonlWriter out;
    private final long deadlineMs;
    private final ScheduledExecutorService exec = Executors.newScheduledThreadPool(2, r -> {
        Thread t = new Thread(r, "sigphi-echo"); t.setDaemon(true); return t;
    });

    public EchoProber(GossipView gossip, ShadowMonitor monitor, JsonlWriter out, long deadlineMs) {
        this.gossip = gossip; this.monitor = monitor; this.out = out; this.deadlineMs = deadlineMs;
    }

    public void start() { exec.scheduleAtFixedRate(this::round, 3, 1, TimeUnit.SECONDS); }

    private void round() {
        try {
            for (GossipView.Peer p : gossip.peers()) probe(p.name);
        } catch (Throwable e) {
            System.err.println("[sigphi] echo round: " + e);
        }
    }

    private void probe(String target) {
        final long tSend = System.currentTimeMillis();
        final AtomicLong rttNanos = new AtomicLong(-1);
        gossip.sendEcho(target, ns -> rttNanos.compareAndSet(-1, Math.max(0, ns)));
        exec.schedule(() -> {
            long ns = rttNanos.get();
            boolean timeout = ns < 0 || ns / 1_000_000.0 > deadlineMs;
            Map<String, Object> line = new LinkedHashMap<>();
            line.put("t", tSend);
            line.put("src", gossip.localNode());
            line.put("dst", target);
            line.put("rtt_ms", ns < 0 ? null : Math.round(ns / 1000.0) / 1000.0);
            line.put("timeout", timeout);
            line.put("deadline_ms", deadlineMs);
            out.write(line);
            monitor.onProbe(target, tSend, timeout);
        }, deadlineMs, TimeUnit.MILLISECONDS);
    }

    public void stop() { exec.shutdownNow(); }
}
