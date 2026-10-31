package io.sigphi.cassandra;

import java.util.List;

/**
 * The narrow view of the host system the adapter's pieces need (September's interface, extended with the X1
 * subscription). The only production implementation is {@link CassandraGossip}; a fake drives the unit tests.
 */
public interface GossipView {
    /** Snapshot of one peer's gossip state. */
    final class Peer {
        public final String name;          // short node name
        public final String address;       // textual IP
        public final int generation;
        public final int heartbeatVersion;
        public final boolean alive;

        public Peer(String name, String address, int generation, int heartbeatVersion, boolean alive) {
            this.name = name; this.address = address; this.generation = generation; this.heartbeatVersion = heartbeatVersion; this.alive = alive;
        }
    }

    /** Outcome of an ECHO probe. */
    interface EchoCallback { void onResponse(long rttNanos); }

    /** A newer X1 value of a peer was applied (never this node's own publish). */
    interface X1Listener { void onX1(String node, String value, long nowMs); }

    boolean isEnabled();

    String localNode();

    /** All known endpoints other than this node. */
    List<Peer> peers();

    void publishX1(String value);

    /** Serialized size in bytes of this node's own EndpointState at the current messaging version, or -1. */
    long localStateSerializedSize();

    /** Send an ECHO_REQ to the peer; the callback fires when the response arrives (possibly never). */
    void sendEcho(String peerName, EchoCallback cb);

    void subscribeX1(X1Listener l);
}
