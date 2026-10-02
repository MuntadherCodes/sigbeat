package io.sigphi.cassandra;

import java.net.InetAddress;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.apache.cassandra.gms.ApplicationState;
import org.apache.cassandra.gms.EndpointState;
import org.apache.cassandra.gms.Gossiper;
import org.apache.cassandra.gms.VersionGenerator;
import org.apache.cassandra.gms.VersionedValue;
import org.apache.cassandra.locator.InetAddressAndPort;
import org.apache.cassandra.net.Message;
import org.apache.cassandra.net.MessagingService;
import org.apache.cassandra.net.NoPayload;
import org.apache.cassandra.net.RequestCallback;
import org.apache.cassandra.net.Verb;
import org.apache.cassandra.utils.FBUtilities;

/**
 * {@link GossipView} over Apache Cassandra 4.1. This is the only class that imports Cassandra.
 * <p>
 * API surface used (verified against the 4.1 sources; keep this list current if the version changes):
 * Gossiper.instance.{isEnabled, getEndpointStates, getEndpointStateForEndpoint, addLocalApplicationState};
 * EndpointState.{getHeartBeatState, getUpdateTimestamp, getApplicationState, isAlive, serializer};
 * HeartBeatState.{getGeneration, getHeartBeatVersion}; ApplicationState.X1; VersionedValue.{value, version,
 * unsafeMakeVersionedValue}; VersionGenerator.getNextVersion; InetAddressAndPort.{getAddress, getByAddress};
 * MessagingService.{instance, current_version, sendWithCallback}; Message.out; Verb.ECHO_REQ; NoPayload.noPayload;
 * RequestCallback.onResponse; FBUtilities.getBroadcastAddressAndPort.
 */
public final class CassandraGossip implements GossipView {
    private final String localNode;
    private final Map<String, InetAddressAndPort> byName = new ConcurrentHashMap<>();
    private final Map<InetAddressAndPort, String> names = new ConcurrentHashMap<>();
    private final NodeNames resolver;

    public CassandraGossip(String localNode, NodeNames resolver) {
        this.localNode = localNode;
        this.resolver = resolver;
    }

    @Override public boolean isEnabled() { return Gossiper.instance.isEnabled(); }

    @Override public String localNode() { return localNode; }

    private String nameOf(InetAddressAndPort ep) {
        String n = names.get(ep);
        if (n == null) {
            n = resolver.nameFor(ep.getAddress());
            names.put(ep, n);
            byName.put(n, ep);
        }
        return n;
    }

    @Override
    public List<Peer> peers() {
        InetAddressAndPort self = FBUtilities.getBroadcastAddressAndPort();
        List<Peer> out = new ArrayList<>();
        for (Map.Entry<InetAddressAndPort, EndpointState> e : Gossiper.instance.getEndpointStates()) {
            InetAddressAndPort ep = e.getKey();
            if (ep.equals(self)) continue;
            EndpointState st = e.getValue();
            if (st == null) continue;
            VersionedValue x1 = st.getApplicationState(ApplicationState.X1);
            out.add(new Peer(nameOf(ep), ep.getAddress().getHostAddress(),
                    st.getHeartBeatState().getGeneration(), st.getHeartBeatState().getHeartBeatVersion(),
                    st.getUpdateTimestamp(), x1 == null ? null : x1.value, x1 == null ? -1 : x1.version, st.isAlive()));
        }
        return out;
    }

    @Override
    public void publishX1(String value) {
        VersionedValue vv = VersionedValue.unsafeMakeVersionedValue(value, VersionGenerator.getNextVersion());
        Gossiper.instance.addLocalApplicationState(ApplicationState.X1, vv);
    }

    @Override
    public long localStateSerializedSize() {
        try {
            EndpointState st = Gossiper.instance.getEndpointStateForEndpoint(FBUtilities.getBroadcastAddressAndPort());
            if (st == null) return -1;
            return EndpointState.serializer.serializedSize(st, MessagingService.current_version);
        } catch (Throwable t) {
            return -1;
        }
    }

    @Override
    public void sendEcho(String peerName, EchoCallback cb) {
        InetAddressAndPort ep = byName.get(peerName);
        if (ep == null) {
            try {
                ep = InetAddressAndPort.getByAddress(InetAddress.getByName(resolver.addressFor(peerName)));
            } catch (Exception e) {
                return;
            }
            byName.put(peerName, ep);
        }
        final long t0 = System.nanoTime();
        Message<NoPayload> msg = Message.out(Verb.ECHO_REQ, NoPayload.noPayload);
        MessagingService.instance().sendWithCallback(msg, ep, new RequestCallback<NoPayload>() {
            @Override public void onResponse(Message<NoPayload> response) { cb.onResponse(System.nanoTime() - t0); }
        });
    }
}
