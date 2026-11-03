package io.sigphi.cassandra;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.Json;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * Review finding 4, the adapter half: the SPEC 1.2 hook_silent transition after two consecutive boundaries without the
 * host's work report, and the agent_down line when the agent link drops (and back when it returns), both as core
 * inputs in the trace so the replay carries them. The runtime runs against a fake agent that answers every work with
 * a req-absent signature, which is then stopped and started again on the same port.
 */
class AdapterEventsTest {
    @TempDir Path tmp;

    static List<Map<String, Object>> transitions(Path out, String which) throws Exception {
        List<Map<String, Object>> found = new ArrayList<>();
        List<Path> files = new ArrayList<>();
        try (var ds = Files.newDirectoryStream(out, "events-*.jsonl.gz*")) { for (Path x : ds) files.add(x); }
        java.util.Collections.sort(files);
        for (Path p : files) {
            for (String line : io.sigphi.core.live.Trace.readLines(p)) {
                Map<String, Object> m;
                try { m = Json.parseObject(line); } catch (RuntimeException cut) { continue; }
                if ("transition".equals(m.get("kind")) && which.equals(m.get("which"))) found.add(m);
            }
        }
        return found;
    }

    @Test
    void hookSilentAfterTwoMissedReportsAndAgentDownOnTheLink() throws Exception {
        Path[] files = TinyWorld.write(tmp.resolve("m"), 0.1, 3.0);
        FakeAgentServer agent = new FakeAgentServer();
        agent.absentWork = true;
        agent.start();
        int port = agent.port();
        TinyWorld.MockInner inner = new TinyWorld.MockInner();
        SigPhiFailureDetector fd = new SigPhiFailureDetector(inner, SigPhiFailureDetector.Mode.SHADOW, new NodeNames(TinyWorld.NODEMAP), null, TinyWorld.stop(8.0), 65_536);
        FakeGossipView view = new FakeGossipView("c1", Map.of("c2", "127.0.0.2", "c3", "127.0.0.3"));
        Properties p = new Properties();
        p.setProperty("sigphi.node", "c1"); p.setProperty("sigphi.nodemap", TinyWorld.NODEMAP);
        p.setProperty("sigphi.out", tmp.resolve("out").toString());
        p.setProperty("sigphi.model", files[0].toString()); p.setProperty("sigphi.config", files[1].toString());
        p.setProperty("sigphi.agent", "127.0.0.1:" + port); p.setProperty("sigphi.port", "0"); p.setProperty("sigphi.bind", "127.0.0.1");
        p.setProperty("sigphi.detectors", "timeout");
        SigPhiRuntime rt = SigPhiRuntime.start(fd, view, "c1", SigPhiRuntime.Settings.from(p));
        Path out = tmp.resolve("out");
        try {
            // two boundaries with the report "missed": hook_silent S after the second
            long deadline = System.currentTimeMillis() + 40_000;
            while (System.currentTimeMillis() < deadline && transitions(out, "hook_silent").isEmpty()) { rt.core(); Thread.sleep(500); flush(rt); }
            List<Map<String, Object>> hs = transitions(out, "hook_silent");
            assertEquals(1, hs.size(), "hook_silent announced once after two consecutive misses: " + hs);
            assertEquals("S", hs.get(0).get("to")); assertEquals("c1", hs.get(0).get("target"));
            assertTrue(rt.core().hookSilentCount() == 1 && rt.core().hookSilent());
            // the report returns: hook_silent T at the next matched boundary
            agent.absentWork = false;
            deadline = System.currentTimeMillis() + 25_000;
            while (System.currentTimeMillis() < deadline && transitions(out, "hook_silent").size() < 2) { Thread.sleep(500); flush(rt); }
            hs = transitions(out, "hook_silent");
            assertEquals(2, hs.size()); assertEquals("T", hs.get(1).get("to"));
            // the agent goes away: agent_down S within a couple of seconds; back on the same port: agent_down T
            agent.stop();
            deadline = System.currentTimeMillis() + 10_000;
            while (System.currentTimeMillis() < deadline && transitions(out, "agent_down").isEmpty()) { Thread.sleep(200); flush(rt); }
            List<Map<String, Object>> ad = transitions(out, "agent_down");
            assertEquals(1, ad.size(), "agent_down announced once: " + ad); assertEquals("S", ad.get(0).get("to"));
            assertEquals(1, rt.core().agentDownCount());
            FakeAgentServer again = new FakeAgentServer(port);
            again.start();
            deadline = System.currentTimeMillis() + 10_000;
            while (System.currentTimeMillis() < deadline && transitions(out, "agent_down").size() < 2) { Thread.sleep(200); flush(rt); }
            ad = transitions(out, "agent_down");
            assertEquals(2, ad.size(), "the link came back: " + ad); assertEquals("T", ad.get(1).get("to"));
            again.stop();
            Thread.sleep(2500);        // the trace writer flushes at most once a second, on its next write (a tick)
            // the trace carries both as inputs (hook, agent_link lines), so a replay reproduces them
            List<Path> traces = new ArrayList<>();
            try (var ds = Files.newDirectoryStream(out, "trace-*.jsonl.gz*")) { for (Path x : ds) traces.add(x); }
            boolean hook = false, link = false;
            for (Path tp : traces) for (String line : io.sigphi.core.live.Trace.readLines(tp)) { if (line.startsWith("{\"k\": \"hook\", ")) hook = true; if (line.startsWith("{\"k\": \"agent_link\", ")) link = true; }
            assertTrue(hook && link, "hook and agent_link lines in the trace");
            Map<String, Object> st = rt.status();
            @SuppressWarnings("unchecked") Map<String, Object> core = (Map<String, Object>) st.get("core");
            assertTrue(core.containsKey("hook_silent_count") && core.containsKey("agent_down_count"), "the counts are served: " + core.keySet());
        } finally {
            rt.stop();
            agent.stop();
        }
    }

    /** The events writer flushes once a second on its own; nudge the files so the reader sees the latest lines. */
    static void flush(SigPhiRuntime rt) { }
}
