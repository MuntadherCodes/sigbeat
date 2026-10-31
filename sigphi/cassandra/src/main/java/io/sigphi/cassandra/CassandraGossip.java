package io.sigphi.cassandra;

import java.net.InetAddress;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;
import org.apache.cassandra.gms.ApplicationState;
import org.apache.cassandra.gms.EndpointState;
import org.apache.cassandra.gms.Gossiper;
import org.apache.cassandra.gms.IEndpointStateChangeSubscriber;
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
 * {@link GossipView} over Apache Cassandra 4.1.9 (SPEC.md 6.1). With {@link SigPhiFailureDetector} this is the only
 * class that imports Cassandra. API surface used: Gossiper.instance.{isEnabled, endpointStateMap,
 * getEndpointStateForEndpoint, addLocalApplicationState, register}; EndpointState.{getHeartBeatState,
 * getApplicationState, isAlive, serializer}; HeartBeatState.{getGeneration, getHeartBeatVersion}; ApplicationState.X1;
 * VersionedValue.{value, unsafeMakeVersionedValue}; VersionGenerator.getNextVersion; IEndpointStateChangeSubscriber.onChange;
 * InetAddressAndPort.{getAddress, getByAddress}; MessagingService.{instance, current_version, sendWithCallback};
 * Message.out; Verb.ECHO_REQ; NoPayload.noPayload; RequestCallback.onResponse; FBUtilities.getBroadcastAddressAndPort.
 */
public final class CassandraGossip implements GossipView {
    private final String localNode;
    private final Map<String, InetAddressAndPort> byName = new ConcurrentHashMap<>();
    private final Map<InetAddressAndPort, String> names = new ConcurrentHashMap<>();
    private final NodeNames resolver;
    private final LongAdder subscriberErrors = new LongAdder();

    public CassandraGossip(String localNode, NodeNames resolver) {
        this.localNode = localNode;
        this.resolver = resolver;
    }

    @Override public boolean isEnabled() { return Gossiper.instance.isEnabled(); }

    @Override public String localNode() { return localNode; }

    String nameOf(InetAddressAndPort ep) {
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
        for (Map.Entry<InetAddressAndPort, EndpointState> e : Gossiper.instance.endpointStateMap.entrySet()) {
            InetAddressAndPort ep = e.getKey();
            if (ep.equals(self)) continue;
            EndpointState st = e.getValue();
            if (st == null) continue;
            out.add(new Peer(nameOf(ep), ep.getAddress().getHostAddress(), st.getHeartBeatState().getGeneration(),
                    st.getHeartBeatState().getHeartBeatVersion(), st.isAlive()));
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

    /** SPEC 1.4: onChange runs on Cassandra's gossip stage; the handler only resolves the name and hands the value on. */
    @Override
    public void subscribeX1(X1Listener l) {
        Gossiper.instance.register(new IEndpointStateChangeSubscriber() {
            @Override public void onChange(InetAddressAndPort ep, ApplicationState state, VersionedValue value) {
                try {
                    if (state != ApplicationState.X1 || value == null) return;
                    if (ep.equals(FBUtilities.getBroadcastAddressAndPort())) return;      // our own publish: fed from the agent
                    l.onX1(nameOf(ep), value.value, System.currentTimeMillis());
                } catch (Throwable t) {
                    subscriberErrors.increment();
                }
            }
        });
    }

    public long subscriberErrors() { return subscriberErrors.sum(); }
}
