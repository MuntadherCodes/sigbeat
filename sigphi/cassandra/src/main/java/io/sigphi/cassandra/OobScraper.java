package io.sigphi.cassandra;

import io.sigphi.core.Json;
import io.sigphi.core.io.JsonlWriter;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

/**
 * Out-of-band metric scraper for the phi-oob baseline (September's, SPEC 6.3): every 5 s GET
 * http://peer:agentPort/metrics (the agent serves the nine signals) with a 2-s timeout, log to oob.jsonl and offer the
 * outcome to the core thread. A separate pipeline from gossip by design.
 */
public final class OobScraper {
    private final GossipView gossip;
    private final CoreThread core;
    private final JsonlWriter out;
    private final int port;
    private final ScheduledExecutorService exec = Executors.newScheduledThreadPool(4, r -> {
        Thread t = new Thread(r, "sigphi-oob"); t.setDaemon(true); return t;
    });

    public OobScraper(GossipView gossip, CoreThread core, JsonlWriter out, int port) {
        this.gossip = gossip; this.core = core; this.out = out; this.port = port;
    }

    public void start() { exec.scheduleAtFixedRate(this::round, 2, 5, TimeUnit.SECONDS); }

    private void round() {
        try {
            for (GossipView.Peer p : gossip.peers()) exec.submit(() -> scrape(p.name, p.address));
        } catch (Throwable e) {
            System.err.println("[sigphi] oob round: " + e);
        }
    }

    private void scrape(String target, String address) {
        long t0 = System.currentTimeMillis();
        boolean ok = false;
        Map<String, Double> metrics = new LinkedHashMap<>();
        try {
            HttpURLConnection c = (HttpURLConnection) new URL("http://" + address + ":" + port + "/metrics").openConnection();
            c.setConnectTimeout(2000);
            c.setReadTimeout(2000);
            try (InputStream in = c.getInputStream()) {
                String body = new String(in.readAllBytes(), StandardCharsets.UTF_8);
                for (Map.Entry<String, Object> e : Json.parseObject(body).entrySet()) {
                    if (e.getValue() instanceof Number && !e.getKey().equals("ts_ms")) metrics.put(e.getKey(), ((Number) e.getValue()).doubleValue());
                }
                ok = c.getResponseCode() == 200;
            }
        } catch (Exception e) {
            ok = false;
        }
        long t1 = System.currentTimeMillis();
        Map<String, Object> line = new LinkedHashMap<>();
        line.put("t", t1);
        line.put("monitor", gossip.localNode());
        line.put("target", target);
        line.put("ok", ok);
        line.put("latency_ms", t1 - t0);
        line.put("metrics", new LinkedHashMap<String, Object>(metrics));
        out.write(t1, line);
        final boolean okf = ok;
        core.offer("scrape", r -> r.onScrape(target, t1, okf, metrics));
    }

    public void stop() { exec.shutdownNow(); }
}
