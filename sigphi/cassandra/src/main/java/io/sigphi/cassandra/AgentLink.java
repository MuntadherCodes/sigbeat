package io.sigphi.cassandra;

import io.sigphi.core.Json;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.atomic.LongAdder;

/**
 * The adapter's side of the hook (SPEC.md 1.2, 1.3): one persistent connection to the agent on 127.0.0.1, newline-
 * delimited JSON. Outbound: {@code hello} on every (re)connect, {@code work} at every boundary, {@code status} with the
 * adapter's status (and without a payload to ask for the agent's). Inbound: {@code sig} and {@code links} at every
 * boundary, {@code status}, {@code error}. Reconnects within about a second of a lost connection.
 */
public final class AgentLink implements Runnable {
    public interface Listener {
        void onSig(Map<String, Object> m, long nowMs);
        void onLinks(Map<String, Object> m, long nowMs);
        default void onStatus(Map<String, Object> m, long nowMs) {}
        default void onError(Map<String, Object> m, long nowMs) {}
        default void onConnected(long nowMs) {}
        default void onDisconnected(long nowMs) {}
    }

    private final String host;
    private final int port;
    private final Map<String, Object> hello;
    private final Listener listener;
    private final Thread thread;
    private volatile boolean running = true;
    private volatile Socket socket;
    private volatile OutputStream out;
    private final Object wlock = new Object();
    private final LongAdder connects = new LongAdder(), sendErrors = new LongAdder(), badLines = new LongAdder(), received = new LongAdder();
    private volatile long lastReceivedMs = 0, connectedSinceMs = 0;

    public AgentLink(String host, int port, Map<String, Object> hello, Listener listener) {
        this.host = host; this.port = port; this.hello = hello; this.listener = listener;
        this.thread = new Thread(this, "sigphi-agent-link");
        this.thread.setDaemon(true);
    }

    public void start() { thread.start(); }

    public void stop() { running = false; closeSocket(); thread.interrupt(); }

    public boolean connected() { Socket s = socket; return s != null && s.isConnected() && !s.isClosed(); }
    public long connects() { return connects.sum(); }
    public long sendErrors() { return sendErrors.sum(); }
    public long received() { return received.sum(); }
    public long lastReceivedMs() { return lastReceivedMs; }
    public long connectedSinceMs() { return connectedSinceMs; }

    /** Send one message; false when not connected or the write failed (then the connection is dropped and re-made). */
    public boolean send(Map<String, Object> msg) {
        byte[] data = (Json.write(msg) + "\n").getBytes(StandardCharsets.UTF_8);
        synchronized (wlock) {
            OutputStream o = out;
            if (o == null) return false;
            try {
                o.write(data);
                o.flush();
                return true;
            } catch (IOException e) {
                sendErrors.increment();
                closeSocket();
                return false;
            }
        }
    }

    private void closeSocket() {
        Socket s = socket;
        socket = null;
        out = null;
        if (s != null) { try { s.close(); } catch (IOException ignored) { } }
    }

    @Override public void run() {
        while (running) {
            Socket s = new Socket();
            try {
                s.connect(new InetSocketAddress(host, port), 1000);
                s.setTcpNoDelay(true);
                s.setSoTimeout(1000);
                synchronized (wlock) { socket = s; out = s.getOutputStream(); }
                connects.increment();
                connectedSinceMs = System.currentTimeMillis();
                listener.onConnected(connectedSinceMs);
                Map<String, Object> h = new LinkedHashMap<>(hello);
                h.put("k", "hello");
                send(h);
                BufferedReader r = new BufferedReader(new InputStreamReader(s.getInputStream(), StandardCharsets.UTF_8));
                while (running && socket == s) {
                    String line;
                    try {
                        line = r.readLine();
                    } catch (java.net.SocketTimeoutException te) {
                        continue;
                    }
                    if (line == null) break;
                    line = line.trim();
                    if (line.isEmpty()) continue;
                    long now = System.currentTimeMillis();
                    Map<String, Object> m;
                    try {
                        m = Json.parseObject(line);
                    } catch (RuntimeException e) {
                        badLines.increment();
                        continue;
                    }
                    received.increment();
                    lastReceivedMs = now;
                    String k = String.valueOf(m.get("k"));
                    try {
                        switch (k) {
                            case "sig": listener.onSig(m, now); break;
                            case "links": listener.onLinks(m, now); break;
                            case "status": listener.onStatus(m, now); break;
                            case "error": listener.onError(m, now); break;
                            default: badLines.increment();
                        }
                    } catch (Throwable t) {
                        badLines.increment();
                    }
                }
            } catch (IOException e) {
                // connect failed or the connection dropped: retry below
            } finally {
                boolean was = socket == s;
                closeSocket();
                if (was) listener.onDisconnected(System.currentTimeMillis());
            }
            if (!running) break;
            try { Thread.sleep(1000); } catch (InterruptedException e) { return; }
        }
    }

    public long badLines() { return badLines.sum(); }
}
