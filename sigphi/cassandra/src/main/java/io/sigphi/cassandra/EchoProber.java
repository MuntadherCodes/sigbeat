package io.sigphi.cassandra;

import io.sigphi.core.io.JsonlWriter;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

/**
 * IASO-style peer probing (September's, SPEC 6.3): once per second an ECHO_REQ to every peer, decided at the deadline;
 * logged to echo.jsonl and offered to the core thread. A late response still counts as a timeout.
 */
public final class EchoProber {
    private final GossipView gossip;
    private final CoreThread core;
    private final JsonlWriter out;
    private final long deadlineMs;
    private final ScheduledExecutorService exec = Executors.newScheduledThreadPool(2, r -> {
        Thread t = new Thread(r, "sigphi-echo"); t.setDaemon(true); return t;
    });

    public EchoProber(GossipView gossip, CoreThread core, JsonlWriter out, long deadlineMs) {
        this.gossip = gossip; this.core = core; this.out = out; this.deadlineMs = deadlineMs;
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
        try {
            gossip.sendEcho(target, ns -> rttNanos.compareAndSet(-1, Math.max(0, ns)));
        } catch (Throwable e) {
            // no probe sent: counted as a timeout below
        }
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
            out.write(tSend, line);
            core.offer("probe", r -> r.onProbe(target, tSend, timeout));
        }, deadlineMs, TimeUnit.MILLISECONDS);
    }

    public void stop() { exec.shutdownNow(); }
}
