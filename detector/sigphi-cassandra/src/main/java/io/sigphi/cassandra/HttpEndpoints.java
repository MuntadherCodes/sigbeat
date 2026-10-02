package io.sigphi.cassandra;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import io.sigphi.core.Json;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Plain-JSON HTTP endpoints on port 9114 (the contract used by orchestration/run_campaign.py):
 * <pre>
 *  GET /metrics                    un-aged signature values (scraped by phi-oob monitors)
 *  GET /status                     {"node": "n03", "targets": {"n07": {"sigphi": 0.3, "phi-cassandra": 0.2, ...}}}
 *  GET /control/signature/on|off   toggle publishing of the gossip signature (overhead measurement)
 *  GET /health                     {"ok": true, "node": ..., "signature": true, "writers": {...}}
 * </pre>
 */
public final class HttpEndpoints {
    private final HttpServer server;

    public HttpEndpoints(int port, String node, SignatureCollector collector, ShadowMonitor monitor,
                         AtomicBoolean signatureEnabled, Map<String, JsonlWriter> writers) throws IOException {
        server = HttpServer.create(new InetSocketAddress(port), 16);
        server.setExecutor(Executors.newFixedThreadPool(2, r -> { Thread t = new Thread(r, "sigphi-http"); t.setDaemon(true); return t; }));
        server.createContext("/metrics", ex -> reply(ex, 200, Json.write(collector.metrics())));
        server.createContext("/status", ex -> {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("node", node);
            m.put("t", System.currentTimeMillis());
            m.put("targets", new LinkedHashMap<String, Object>(monitor.status()));
            reply(ex, 200, Json.write(m));
        });
        server.createContext("/control/signature/on", ex -> { signatureEnabled.set(true); reply(ex, 200, "{\"signature\": true}"); });
        server.createContext("/control/signature/off", ex -> { signatureEnabled.set(false); reply(ex, 200, "{\"signature\": false}"); });
        server.createContext("/health", ex -> {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("ok", true);
            m.put("node", node);
            m.put("signature", signatureEnabled.get());
            Map<String, Object> w = new LinkedHashMap<>();
            for (Map.Entry<String, JsonlWriter> e : writers.entrySet()) {
                Map<String, Object> s = new LinkedHashMap<>();
                s.put("written", e.getValue().written());
                s.put("dropped", e.getValue().dropped());
                w.put(e.getKey(), s);
            }
            m.put("writers", w);
            reply(ex, 200, Json.write(m));
        });
    }

    public void start() { server.start(); }

    public void stop() { server.stop(0); }

    private static void reply(HttpExchange ex, int code, String body) throws IOException {
        byte[] b = body.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().add("Content-Type", "application/json");
        ex.sendResponseHeaders(code, b.length);
        try (OutputStream os = ex.getResponseBody()) { os.write(b); }
    }
}
