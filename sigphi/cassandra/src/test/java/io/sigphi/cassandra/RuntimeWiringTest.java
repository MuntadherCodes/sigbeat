package io.sigphi.cassandra;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.sun.net.httpserver.HttpServer;
import io.sigphi.core.Json;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.InetSocketAddress;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.zip.GZIPInputStream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * The whole runtime against a fake GossipView and a fake agent for two real boundaries (about 25 s): hello and work
 * over the hook, the agent's sig fed to the core and published as X1, the peers' X1 consumed, links, ticks and
 * samples, the OOB scrape of the peers' /metrics, the ECHO probes, /status and /health, and the hourly-rotated gzipped
 * trace. No Cassandra.
 */
class RuntimeWiringTest {
    @TempDir Path tmp;

    @Test
    void runtimeWiresAgentGossipCoreAndHttp() throws Exception {
        Path[] files = TinyWorld.write(tmp.resolve("m"), 0.1, 3.0);
        FakeAgentServer agent = new FakeAgentServer();
        agent.start();
        // the peers' /metrics for the OOB scraper (the agent's nine signals), bound wide so 127.0.0.2/3 answer
        HttpServer metrics = HttpServer.create(new InetSocketAddress(0), 4);
        metrics.createContext("/metrics", ex -> {
            byte[] b = "{\"cpu_psi\": 1.0, \"cpu_rq\": 0.1, \"cpu_steal\": 0.0, \"mem_psi\": 0.0, \"mem_swap\": 0.0, \"disk_lat\": 0.5, \"disk_qd\": 0.0, \"net_drop\": 0.0, \"net_rtx\": 0.0}".getBytes(StandardCharsets.UTF_8);
            ex.sendResponseHeaders(200, b.length); ex.getResponseBody().write(b); ex.close();
        });
        metrics.start();
        TinyWorld.MockInner inner = new TinyWorld.MockInner();
        NodeNames names = new NodeNames(TinyWorld.NODEMAP);
        SigPhiFailureDetector fd = new SigPhiFailureDetector(inner, SigPhiFailureDetector.Mode.SHADOW, names, null, TinyWorld.stop(8.0), 65_536);
        FakeGossipView view = new FakeGossipView("c1", Map.of("c2", "127.0.0.2", "c3", "127.0.0.3"));
        Properties p = new Properties();
        p.setProperty("sigphi.node", "c1"); p.setProperty("sigphi.nodemap", TinyWorld.NODEMAP);
        p.setProperty("sigphi.out", tmp.resolve("out").toString());
        p.setProperty("sigphi.model", files[0].toString()); p.setProperty("sigphi.config", files[1].toString());
        p.setProperty("sigphi.agent", "127.0.0.1:" + agent.port()); p.setProperty("sigphi.agent_port", String.valueOf(metrics.getAddress().getPort()));
        p.setProperty("sigphi.port", "0"); p.setProperty("sigphi.bind", "127.0.0.1");
        p.setProperty("sigphi.detectors", "timeout,phi-cassandra,phi-normal,phi-oob,iaso");
        p.setProperty("sigphi.record_intervals", "true");
        SigPhiRuntime.Settings s = SigPhiRuntime.Settings.from(p);
        SigPhiRuntime rt = SigPhiRuntime.start(fd, view, "c1", s);
        try {
            // heartbeats from the peers every second through the wrapper, interprets after them; the peers' X1 at boundaries
            long end = System.currentTimeMillis() + 26_000;
            long lastBoundary = -1;
            while (System.currentTimeMillis() < end) {
                for (String ip : new String[]{"127.0.0.2", "127.0.0.3"}) { fd.report(TinyWorld.ep(ip)); fd.interpret(TinyWorld.ep(ip)); }
                long nowS = System.currentTimeMillis() / 1000;
                long b = nowS / 10 * 10;
                if (b != lastBoundary && nowS - b >= 1) {
                    lastBoundary = b;
                    for (String peer : new String[]{"c2", "c3"}) view.deliverX1(peer, TinyWorld.b64(b, TinyWorld.healthy()), System.currentTimeMillis());
                }
                Thread.sleep(1000);
            }
            Thread.sleep(500);
            // the hook: hello first, then work at the boundaries, then status exchanges
            List<String> kinds = new ArrayList<>();
            for (Map<String, Object> m : agent.received) kinds.add(String.valueOf(m.get("k")));
            assertEquals("hello", kinds.get(0));
            long works = kinds.stream().filter("work"::equals).count();
            assertTrue(works >= 2, "work at every boundary: " + kinds);
            Map<String, Object> hello = agent.received.get(0);
            assertEquals("cassandra", hello.get("host"));
            assertTrue(((Number) hello.get("pid")).longValue() == ProcessHandle.current().pid());
            for (Map<String, Object> m : agent.received) if ("work".equals(m.get("k"))) { assertTrue(m.containsKey("s")); assertTrue(m.containsKey("heap_used"), "the platform MBeans are read: " + m.keySet()); }
            // the agent's signatures were published in X1 and fed to the core
            assertTrue(view.published.size() >= 2, "X1 published per boundary: " + view.published.size());
            assertEquals(48, view.published.get(0).length());
            Map<String, Object> st = rt.status();
            assertNotNull(st.get("targets"));
            @SuppressWarnings("unchecked") Map<String, Object> targets = (Map<String, Object>) st.get("targets");
            assertTrue(targets.containsKey("c2") && targets.containsKey("c3") && targets.containsKey("c1"), "targets: " + targets.keySet());
            @SuppressWarnings("unchecked") Map<String, Object> core = (Map<String, Object>) st.get("core");
            assertEquals(0L, ((Number) core.get("dropped_total")).longValue());
            assertEquals(0L, ((Number) core.get("wrapper_errors_total")).longValue());
            assertEquals(0L, ((Number) core.get("core_errors")).longValue(), String.valueOf(fd.coreThread().lastError()));
            assertTrue(((Number) core.get("x1_received")).longValue() >= 4);
            // HTTP
            Map<String, Object> health = Json.parseObject(get("http://127.0.0.1:" + rt.http().port() + "/health"));
            assertEquals(Boolean.TRUE, health.get("ok"), health.toString());
            assertEquals(Boolean.TRUE, health.get("agent_connected"));
            Map<String, Object> status = Json.parseObject(get("http://127.0.0.1:" + rt.http().port() + "/status"));
            assertEquals("c1", status.get("node"));
            get("http://127.0.0.1:" + rt.http().port() + "/control/req_factor/0.5");
            double rf = 1.0;
            for (int i = 0; i < 30 && rf != 0.5; i++) { Thread.sleep(100); rf = ((Number) Json.parseObject(get("http://127.0.0.1:" + rt.http().port() + "/status")).get("req_factor")).doubleValue(); }
            assertEquals(0.5, rf, 1e-12, "the status snapshot of the next tick shows the control");
            get("http://127.0.0.1:" + rt.http().port() + "/control/signature/off");
            assertFalse(rt.publishing());
        } finally {
            rt.stop();
            agent.stop();
            metrics.stop(0);
        }
        // the trace: hourly rotated and gzipped (.part while open, renamed at close), every kind present, in order of consumption
        Path out = tmp.resolve("out");
        List<Path> traces = new ArrayList<>();
        try (var ds = Files.newDirectoryStream(out, "trace-*.jsonl.gz")) { for (Path x : ds) traces.add(x); }
        java.util.Collections.sort(traces);
        assertTrue(traces.size() >= 1 && traces.size() <= 2, "one closed trace file, two when the wall clock crossed an hour during the run: " + traces);
        List<String> kinds = new ArrayList<>();
        boolean hbHasTn = false;
        for (Path tp : traces) {
            try (var r = new java.io.BufferedReader(new java.io.InputStreamReader(new GZIPInputStream(Files.newInputStream(tp)), StandardCharsets.UTF_8))) {
                String line;
                while ((line = r.readLine()) != null) { Map<String, Object> m = Json.parseObject(line); kinds.add(String.valueOf(m.get("k"))); if ("hb".equals(m.get("k")) && m.get("tn") instanceof Number) hbHasTn = true; }
            }
        }
        assertEquals("init", kinds.get(0), "the first trace line is the construction instant (review finding 6)");
        assertTrue(hbHasTn, "hb lines carry the monotonic instant tn (review finding 2)");
        for (String k : new String[]{"hb", "interp", "sig", "link", "tick", "scrape", "probe", "work", "agent"}) assertTrue(kinds.contains(k), "trace has " + k + ": " + kinds.stream().distinct().collect(java.util.stream.Collectors.toList()));
        List<Path> events = new ArrayList<>();
        try (var ds = Files.newDirectoryStream(out, "events-*.jsonl.gz")) { for (Path x : ds) events.add(x); }
        assertTrue(events.size() >= 1 && events.size() <= 2, String.valueOf(events));
        assertTrue(Files.exists(out.resolve("oob.jsonl")) && Files.exists(out.resolve("echo.jsonl")) && Files.exists(out.resolve("overhead.jsonl")));
        assertTrue(Files.size(out.resolve("oob.jsonl")) > 0, "the peers' /metrics were scraped");
        assertTrue(Files.size(out.resolve("echo.jsonl")) > 0, "the peers were probed");
    }

    static String get(String url) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(2000); c.setReadTimeout(2000);
        try (InputStream in = c.getInputStream()) { return new String(in.readAllBytes(), StandardCharsets.UTF_8); }
    }
}
