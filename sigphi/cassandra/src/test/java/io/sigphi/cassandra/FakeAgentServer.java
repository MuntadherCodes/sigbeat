package io.sigphi.cassandra;

import io.sigphi.core.Json;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;

/**
 * A stand-in for the node agent's hook (SPEC 1.2): one connection on 127.0.0.1, newline JSON; answers every {@code work}
 * with a {@code sig} for that boundary (the healthy quantities, req from the work's counters) and a {@code links}
 * message for the two peers; a {@code status} request with a status line. Records what it received.
 */
public final class FakeAgentServer implements Runnable {
    private final ServerSocket server;
    public final List<Map<String, Object>> received = new CopyOnWriteArrayList<>();
    public volatile int connections = 0;
    public volatile long lastReqSent = -1;
    private volatile boolean running = true;
    private volatile Socket current;
    private final Thread thread;

    /** Answer every work with a signature whose req is absent (the host's report "missed", SPEC 1.2). */
    public volatile boolean absentWork = false;

    public FakeAgentServer() throws Exception { this(0); }

    public FakeAgentServer(int port) throws Exception {
        server = new ServerSocket(port, 2, InetAddress.getByName("127.0.0.1"));
        thread = new Thread(this, "fake-agent");
        thread.setDaemon(true);
    }

    public int port() { return server.getLocalPort(); }
    public void start() { thread.start(); }
    /** Stop as a dying agent does: the listening socket and the open connection both go. */
    public void stop() { running = false; try { server.close(); } catch (Exception ignored) { } Socket c = current; if (c != null) { try { c.close(); } catch (Exception ignored) { } } }

    @Override public void run() {
        while (running) {
            try (Socket c = server.accept()) {
                current = c;
                connections++;
                BufferedReader r = new BufferedReader(new InputStreamReader(c.getInputStream(), StandardCharsets.UTF_8));
                OutputStream out = c.getOutputStream();
                String line;
                while ((line = r.readLine()) != null) {
                    if (line.isBlank()) continue;
                    Map<String, Object> m = Json.parseObject(line);
                    received.add(m);
                    String k = String.valueOf(m.get("k"));
                    if (k.equals("work")) {
                        long s = Json.asLong(m.get("s"));
                        double[] q = TinyWorld.healthy();
                        Object cr = m.get("cr_read_count");
                        if (cr instanceof Number) { q[0] = ((Number) cr).doubleValue(); lastReqSent = (long) q[0]; }
                        Map<String, Object> sig = new LinkedHashMap<>();
                        sig.put("k", "sig"); sig.put("s", s); sig.put("g", s / 10 - 1); sig.put("b64", TinyWorld.b64(s, q)); sig.put("dt_ms", 10000);
                        boolean absent = absentWork;
                        if (absent) q[0] = Double.NaN;
                        sig.put("b64", TinyWorld.b64(s, q));
                        sig.put("valid", true); sig.put("req_absent", absent);
                        Map<String, Object> hook = new LinkedHashMap<>(); hook.put("late_ms", absent ? null : 42.0); hook.put("absent", absent); hook.put("deadline_ms", 3000);
                        sig.put("hook", hook);
                        write(out, sig);
                        Map<String, Object> links = new LinkedHashMap<>();
                        links.put("k", "links"); links.put("s", s); links.put("g", s / 10 - 1);
                        links.put("links", List.of(row("127.0.0.2"), row("127.0.0.3")));
                        write(out, links);
                    } else if (k.equals("status") && !m.containsKey("status")) {
                        Map<String, Object> st = new LinkedHashMap<>();
                        st.put("k", "status");
                        Map<String, Object> hook = new LinkedHashMap<>(); hook.put("late", 0); hook.put("absent", 0); hook.put("refused", 0); hook.put("connected", true);
                        st.put("hook", hook);
                        write(out, st);
                    }
                }
            } catch (Exception e) {
                if (!running) return;
            }
        }
    }

    private static Map<String, Object> row(String peer) {
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("peer", peer); r.put("rtt_ms", 0.4); r.put("d_retrans", 10); r.put("d_segs", 10000);
        return r;
    }

    private static void write(OutputStream out, Map<String, Object> m) throws Exception {
        out.write((Json.write(m) + "\n").getBytes(StandardCharsets.UTF_8));
        out.flush();
    }
}
