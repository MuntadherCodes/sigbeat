package io.sigphi.cassandra;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;

/** A scripted GossipView: fixed peers, X1 delivered by the test, echoes answered at once, publishes recorded. */
public final class FakeGossipView implements GossipView {
    private final String local;
    private final Map<String, String> peers;
    private final List<X1Listener> listeners = new CopyOnWriteArrayList<>();
    public final List<String> published = new CopyOnWriteArrayList<>();
    public volatile long echoNanos = 150_000;
    public volatile boolean enabled = true;

    public FakeGossipView(String local, Map<String, String> peers) { this.local = local; this.peers = peers; }

    @Override public boolean isEnabled() { return enabled; }
    @Override public String localNode() { return local; }

    @Override public List<Peer> peers() {
        List<Peer> out = new ArrayList<>();
        for (Map.Entry<String, String> e : peers.entrySet()) out.add(new Peer(e.getKey(), e.getValue(), 1, 0, true));
        return out;
    }

    @Override public void publishX1(String value) { published.add(value); }
    @Override public long localStateSerializedSize() { return 400; }
    @Override public void sendEcho(String peerName, EchoCallback cb) { cb.onResponse(echoNanos); }
    @Override public void subscribeX1(X1Listener l) { listeners.add(l); }

    public void deliverX1(String node, String value, long nowMs) { for (X1Listener l : listeners) l.onX1(node, value, nowMs); }
}
