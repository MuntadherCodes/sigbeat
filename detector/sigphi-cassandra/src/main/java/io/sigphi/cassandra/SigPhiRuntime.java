package io.sigphi.cassandra;

import io.sigphi.core.Detectors;
import java.net.InetAddress;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Wires the module together inside the Cassandra JVM: waits for gossip, then starts the signature
 * collector (sender side), the shadow monitor (all detectors on the same heartbeat stream), the OOB
 * scraper and ECHO prober (baselines iii and iv), the overhead recorder and the HTTP endpoints.
 */
public final class SigPhiRuntime {
    private SigPhiRuntime() {}

    static Map<String, String> parseKv(String s) {
        Map<String, String> m = new TreeMap<>();
        if (s == null) return m;
        for (String item : s.split(",")) {
            int eq = item.indexOf('=');
            if (eq <= 0) continue;
            m.put(item.substring(0, eq).trim(), item.substring(eq + 1).trim());
        }
        return m;
    }

    /** Called by the agent bootstrap thread. Blocks until gossip is enabled, then starts everything. */
    public static void startWhenGossipIsUp() throws Exception {
        String node = System.getProperty("sigphi.node", InetAddress.getLocalHost().getHostName());
        NodeNames names = new NodeNames(System.getProperty("sigphi.nodemap"));
        CassandraGossip gossip = new CassandraGossip(node, names);
        while (true) {
            try {
                if (gossip.isEnabled()) break;
            } catch (Throwable t) {
                // Gossiper class not initialised yet; keep waiting
            }
            Thread.sleep(1000);
        }
        Thread.sleep(5000); // let the first gossip rounds settle before we start observing
        start(gossip, names, node);
    }

    static void start(GossipView gossip, NodeNames names, String node) throws Exception {
        Path out = Path.of(System.getProperty("sigphi.out", "/var/log/sigphi"));
        int port = Integer.getInteger("sigphi.metrics.port", 9114);
        long pollMs = Long.getLong("sigphi.poll_ms", 25L);
        AtomicBoolean signatureEnabled = new AtomicBoolean(Boolean.parseBoolean(System.getProperty("sigphi.signature", "true")));

        Map<String, JsonlWriter> writers = new LinkedHashMap<>();
        JsonlWriter trace = new JsonlWriter(out.resolve("trace.jsonl"));
        JsonlWriter events = new JsonlWriter(out.resolve("events.jsonl"));
        JsonlWriter oob = new JsonlWriter(out.resolve("oob.jsonl"));
        JsonlWriter echo = new JsonlWriter(out.resolve("echo.jsonl"));
        JsonlWriter overhead = new JsonlWriter(out.resolve("overhead.jsonl"));
        writers.put("trace", trace); writers.put("events", events); writers.put("oob", oob);
        writers.put("echo", echo); writers.put("overhead", overhead);

        // detector parameters from system properties (same keys as the replayer)
        Map<String, Map<String, String>> params = Detectors.defaults();
        params.get("sigphi").putAll(parseKv(System.getProperty("sigphi.sigphi")));
        params.get("sigphi-rel").putAll(parseKv(System.getProperty("sigphi.sigphi_rel")));
        params.get("iaso").putAll(parseKv(System.getProperty("sigphi.iaso")));
        String phiThr = System.getProperty("sigphi.phi.threshold");
        if (phiThr != null) for (String k : new String[]{"phi-cassandra", "phi-normal", "phi-oob"}) params.get(k).put("threshold", phiThr);
        String to = System.getProperty("sigphi.timeout_s");
        if (to != null) params.get("timeout").put("timeout_s", to);
        String scale = System.getProperty("sigphi.oob.scale");
        if (scale != null) params.get("phi-oob").put("scale", scale);
        List<String> keys = new ArrayList<>(Arrays.asList(System.getProperty("sigphi.detectors", String.join(",", Detectors.KEYS)).split(",")));

        // sender side
        String listen = System.getProperty("sigphi.listen_address");
        String iface = System.getProperty("sigphi.iface");
        if (iface == null && listen != null) iface = ProcReader.ifaceForAddress(listen);
        if (iface == null) iface = ProcReader.ifaceForAddress(names.addressFor(node));
        String dataDir = System.getProperty("sigphi.datadir", "/var/lib/cassandra");
        String dataDev = System.getProperty("sigphi.datadev", ProcReader.deviceForPath(dataDir));
        SignatureCollector collector = new SignatureCollector(iface, dataDev, gossip::publishX1, signatureEnabled);

        // monitor side
        ShadowMonitor monitor = new ShadowMonitor(gossip, keys, params, pollMs, trace, events);
        OobScraper scraper = keys.contains("phi-oob") ? new OobScraper(gossip, names, monitor, oob, port) : null;
        long deadline = Long.parseLong(params.get("iaso").getOrDefault("deadline_ms", "100"));
        EchoProber prober = keys.contains("iaso") ? new EchoProber(gossip, monitor, echo, deadline) : null;
        OverheadRecorder rec = new OverheadRecorder(node, gossip, collector, monitor, overhead);
        HttpEndpoints http = new HttpEndpoints(port, node, collector, monitor, signatureEnabled, writers);

        collector.start();
        monitor.start();
        if (scraper != null) scraper.start();
        if (prober != null) prober.start();
        rec.start();
        http.start();

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            http.stop();
            if (scraper != null) scraper.stop();
            if (prober != null) prober.stop();
            rec.stop();
            for (JsonlWriter w : writers.values()) w.close();
        }, "sigphi-shutdown"));

        System.err.println("[sigphi] started on " + node + " mode=" + System.getProperty("sigphi.mode", "shadow")
                + " iface=" + iface + " datadev=" + dataDev + " detectors=" + keys + " out=" + out + " port=" + port);
    }
}
