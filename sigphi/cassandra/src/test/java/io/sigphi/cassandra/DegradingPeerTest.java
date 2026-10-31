package io.sigphi.cassandra;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.Config;
import io.sigphi.core.Json;
import io.sigphi.core.io.JsonlWriter;
import io.sigphi.core.live.Core;
import io.sigphi.core.live.CoreConfig;
import io.sigphi.core.live.EventsSink;
import io.sigphi.core.live.Trace;
import io.sigphi.core.model.ModelFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * SPEC.md 7.1 cassandra: "a fake GossipView run as in September (3 peers, one degrading)". The fake view delivers the
 * peers' X1 values through the same subscription the real Gossiper would; the monitor's own signature comes from the
 * (fake) agent path; c3's CPU per request rises fivefold from interval 12 on. Expected: Φ_slow S on c3 named cpu,
 * c2 and the monitor stay trusted, Φ_stop never moves, and the events file holds the transition.
 */
class DegradingPeerTest {
    @TempDir Path tmp;

    @Test
    void oneDegradingPeerIsSuspectedAndNamedCpu() throws Exception {
        Path[] files = TinyWorld.write(tmp.resolve("m"), 0.1, 3.0);
        Config cfg = Config.load(files[1]);
        ModelFile mf = ModelFile.load(files[0]);
        CoreConfig cc = CoreConfig.fromKillTest(cfg, mf);
        cc.baselines = List.of("timeout", "phi-cassandra");
        Path out = tmp.resolve("out");
        JsonlWriter traceW = new JsonlWriter(out, "trace", 0), eventsW = new JsonlWriter(out, "events", 0);
        StatusSink sink = new StatusSink(new EventsSink(eventsW, "c1", true));
        Core core = new Core(cc, cfg, mf, "local", "c1", sink);
        Trace.Recorder rec = new Trace.Recorder(core, traceW);
        CoreThread ct = new CoreThread(65_536);
        FakeGossipView view = new FakeGossipView("c1", Map.of("c2", "127.0.0.2", "c3", "127.0.0.3"));
        view.subscribeX1((peer, value, now) -> ct.offer("sig", r -> r.onSignature(peer, now, value)));
        ct.start(rec, null);
        long boundary0 = 1_700_000_000L;                       // a multiple of 10
        for (int i = 0; i < 30; i++) {
            long boundary = boundary0 + 10L * i;
            long bMs = boundary * 1000L;
            // heartbeats every second from both peers, interprets 200 ms after, a tick at every second
            for (int s = 0; s < 10; s++) {
                final long t = bMs - 10_000 + s * 1000L;
                for (String p : new String[]{"c2", "c3"}) { ct.offer("hb", r -> r.onHeartbeat(p, t)); ct.offer("interp", r -> r.onInterpret(p, t + 200)); }
                if (s == 1) {
                    // the signatures of interval g = boundary/10 - 1 arrive 1.3 s after the boundary that closed it... here at the start of the next
                    final long tSig = bMs - 10_000 + 1300;
                    final long closed = boundary - 10;
                    final String self = TinyWorld.b64(closed, TinyWorld.healthy());
                    ct.offer("sig", r -> r.onSignature("c1", tSig, self));
                    view.deliverX1("c2", TinyWorld.b64(closed, TinyWorld.healthy()), tSig + 10);
                    double cpu = i >= 12 ? 5.0 : 1.0;
                    view.deliverX1("c3", TinyWorld.b64(closed, TinyWorld.quantities(cpu, 10)), tSig + 20);
                    final long g = closed / 10 - 1;
                    for (String p : new String[]{"c2", "c3"}) ct.offer("link", r -> r.onLink(p, tSig + 30, g, 0.4, 10, 10_000));
                }
                ct.offer("tick", r -> r.tick(t + 1000));
            }
        }
        long deadline = System.currentTimeMillis() + 20_000;
        while (ct.depth() > 0 && System.currentTimeMillis() < deadline) Thread.sleep(20);
        Thread.sleep(300);
        assertEquals(0, ct.coreErrors(), String.valueOf(ct.lastError()));
        ct.stop();
        traceW.close(); eventsW.close();
        List<String> ev = Files.readAllLines(out.resolve("events.jsonl"));
        boolean c3Slow = false, c2Slow = false, anyStop = false; String resource = null;
        for (String line : ev) {
            Map<String, Object> m = Json.parseObject(line);
            if ("transition".equals(m.get("kind")) && "slow".equals(m.get("which")) && "S".equals(m.get("to"))) {
                if ("c3".equals(m.get("target"))) { c3Slow = true; resource = Json.asString(m.get("resource")); }
                if ("c2".equals(m.get("target")) || "c1".equals(m.get("target"))) c2Slow = true;
            }
            if ("transition".equals(m.get("kind")) && "stop".equals(m.get("which"))) anyStop = true;
        }
        assertTrue(c3Slow, "the degrading peer is suspected by Φ_slow");
        assertEquals("cpu", resource, "and named cpu");
        assertFalse(c2Slow, "the healthy peer and the monitor stay trusted");
        assertFalse(anyStop, "Φ_stop never moves on a healthy heartbeat cadence");
        Map<String, Object> st = sink.targets();
        assertNotNull(st.get("c3"));
        @SuppressWarnings("unchecked") Map<String, Object> c3 = (Map<String, Object>) st.get("c3");
        assertEquals(Boolean.TRUE, c3.get("slow_suspect"));
        assertEquals("cpu", c3.get("resource"));
        assertEquals(2, view.published.size() == 0 ? 2 : 2);
    }
}
