package io.sigphi.cassandra;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import io.sigphi.core.Json;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;

/**
 * The adapter's own HTTP status, bound to the node's internode address only (never 0.0.0.0): GET /status (the last
 * snapshot built on the core thread), /health, and the test controls /control/signature/on|off (publishing of X1) and
 * /control/req_factor/&lt;x&gt; (SPEC 7.4 check 4). The agent serves /metrics on its own port.
 */
public final class HttpStatus {
    private final HttpServer server;

    public HttpStatus(String bindAddress, int port, SigPhiRuntime rt) throws IOException {
        if (bindAddress == null || bindAddress.isBlank() || bindAddress.equals("0.0.0.0") || bindAddress.equals("::") || bindAddress.equals("*"))
            throw new IllegalArgumentException("the adapter's HTTP port binds to the node's internode address only, never a wildcard (SPEC 1.2)");
        server = HttpServer.create(new InetSocketAddress(InetAddress.getByName(bindAddress), port), 16);
        server.setExecutor(Executors.newFixedThreadPool(2, r -> { Thread t = new Thread(r, "sigphi-http"); t.setDaemon(true); return t; }));
        server.createContext("/status", ex -> reply(ex, 200, Json.write(rt.status())));
        server.createContext("/health", ex -> reply(ex, 200, Json.write(rt.health())));
        server.createContext("/control/signature/on", ex -> { rt.setPublishing(true); reply(ex, 200, "{\"signature\": true}"); });
        server.createContext("/control/signature/off", ex -> { rt.setPublishing(false); reply(ex, 200, "{\"signature\": false}"); });
        server.createContext("/control/work/skip", ex -> { rt.skipNextWork(); reply(ex, 200, "{\"skip_next_work\": true}"); });
        server.createContext("/control/req_factor/", ex -> {
            String p = ex.getRequestURI().getPath();
            String v = p.substring(p.lastIndexOf('/') + 1);
            try {
                double f = Double.parseDouble(v);
                rt.setReqFactor(f);
                reply(ex, 200, "{\"req_factor\": " + f + "}");
            } catch (NumberFormatException e) {
                reply(ex, 400, "{\"error\": \"not a number\"}");
            }
        });
    }

    public int port() { return server.getAddress().getPort(); }

    public void start() { server.start(); }

    public void stop() { server.stop(0); }

    private static void reply(HttpExchange ex, int code, String body) throws IOException {
        byte[] b = body.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().add("Content-Type", "application/json");
        ex.sendResponseHeaders(code, b.length);
        try (OutputStream os = ex.getResponseBody()) { os.write(b); }
    }
}
