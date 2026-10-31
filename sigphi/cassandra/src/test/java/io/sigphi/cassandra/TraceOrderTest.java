package io.sigphi.cassandra;

import static org.junit.jupiter.api.Assertions.assertEquals;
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
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** SPEC.md 7.1 cassandra: every core input is written to the trace in consumption order (hb, interp, sig, link, tick, scrape, probe, work). */
class TraceOrderTest {
    @TempDir Path tmp;

    @Test
    void everyInputIsRecordedInConsumptionOrder() throws Exception {
        Path[] files = TinyWorld.write(tmp.resolve("m"), 0.1, 3.0);
        Config cfg = Config.load(files[1]);
        ModelFile mf = ModelFile.load(files[0]);
        CoreConfig cc = CoreConfig.fromKillTest(cfg, mf);
        cc.baselines = List.of("timeout", "phi-cassandra", "phi-oob", "iaso");
        Path out = tmp.resolve("out");
        JsonlWriter traceW = new JsonlWriter(out, "trace", 0), eventsW = new JsonlWriter(out, "events", 0);
        Core core = new Core(cc, cfg, mf, "local", "c1", new EventsSink(eventsW, "c1", true));
        Trace.Recorder rec = new Trace.Recorder(core, traceW);
        CoreThread ct = new CoreThread(4096);
        List<String> offered = new ArrayList<>();
        long t = 1_700_000_000_000L;
        long g0 = 170_000_000L;
        // a scripted mixture, offered from another thread before and while the core thread runs
        for (int i = 0; i < 40; i++) {
            final long tt = t + i * 1000L;
            final int k = i;
            String[] peers = {"c2", "c3"};
            for (String p : peers) { offered.add("hb " + p + " " + tt); ct.offer("hb", r -> r.onHeartbeat(p, tt)); }
            for (String p : peers) { offered.add("interp " + p + " " + (tt + 200)); ct.offer("interp", r -> r.onInterpret(p, tt + 200)); }
            if (k % 10 == 5) {
                final long boundary = (tt / 10_000) * 10;
                final long g = boundary / 10 - 1;
                for (String n : TinyWorld.NODES) {
                    final String b64 = TinyWorld.b64(boundary, TinyWorld.healthy());
                    offered.add("sig " + n + " " + (tt + 300)); ct.offer("sig", r -> r.onSignature(n, tt + 300, b64));
                }
                for (String p : peers) { offered.add("link " + p + " " + (tt + 400)); ct.offer("link", r -> r.onLink(p, tt + 400, g, 0.4, 10, 10_000)); }
                offered.add("work null " + (tt + 450)); ct.offer("work", r -> r.work(tt + 450, boundary, Map.of("cr_read_count", 1), 450));
            }
            if (k % 5 == 0) { offered.add("scrape c2 " + (tt + 500)); ct.offer("scrape", r -> r.onScrape("c2", tt + 500, true, Map.of("cpu_psi", 1.0))); }
            offered.add("probe c3 " + (tt + 600)); ct.offer("probe", r -> r.onProbe("c3", tt + 600, false));
            offered.add("tick null " + (tt + 1000)); ct.offer("tick", r -> r.tick(tt + 1000));
            if (k == 20) ct.start(rec, null);
        }
        if (!ct.alive()) ct.start(rec, null);
        long deadline = System.currentTimeMillis() + 10_000;
        while (ct.applied() < offered.size() && System.currentTimeMillis() < deadline) Thread.sleep(20);
        assertEquals(offered.size(), ct.applied(), "every offered input was applied; errors: " + ct.lastError());
        assertEquals(0, ct.coreErrors());
        ct.stop();
        traceW.close(); eventsW.close();
        List<String> recorded = new ArrayList<>();
        for (String line : Files.readAllLines(out.resolve("trace.jsonl"))) {
            Map<String, Object> m = Json.parseObject(line);
            recorded.add(m.get("k") + " " + m.get("target") + " " + m.get("t"));
        }
        assertEquals(offered, recorded, "the trace is the inputs in consumption order");
        List<String> ev = Files.readAllLines(out.resolve("events.jsonl"));
        assertTrue(ev.stream().anyMatch(l -> l.contains("\"kind\": \"sample\"")), "ticks wrote samples");
        assertTrue(ev.stream().anyMatch(l -> l.contains("\"kind\": \"slow\"")), "the signatures were evaluated");
        assertEquals(0, ct.droppedTotal());
    }
}
