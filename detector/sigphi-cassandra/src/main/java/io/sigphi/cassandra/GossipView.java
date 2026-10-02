package io.sigphi.cassandra;

import java.util.List;

/**
 * The narrow view of the host system that the shadow monitor, prober and collector need. The only
 * implementation in production is {@link CassandraGossip}; keeping the surface small makes the rest of
 * the module testable without a Cassandra runtime and documents exactly which Cassandra APIs are used.
 */
public interface GossipView {
    /** Snapshot of one peer's gossip state. */
    final class Peer {
        public final String name;          // short node name (n07)
        public final String address;       // textual IP
        public final int generation;
        public final int heartbeatVersion; // HeartBeatState.getHeartBeatVersion()
        public final long updateNanos;     // EndpointState.getUpdateTimestamp() (System.nanoTime domain)
        public final String x1;            // ApplicationState.X1 value or null
        public final int x1Version;
        public final boolean alive;

        public Peer(String name, String address, int generation, int heartbeatVersion, long updateNanos,
                    String x1, int x1Version, boolean alive) {
            this.name = name; this.address = address; this.generation = generation;
            this.heartbeatVersion = heartbeatVersion; this.updateNanos = updateNanos;
            this.x1 = x1; this.x1Version = x1Version; this.alive = alive;
        }
    }

    /** Outcome of an ECHO probe. */
    interface EchoCallback { void onResponse(long rttNanos); }

    boolean isEnabled();

    String localNode();

    /** All known endpoints other than this node. */
    List<Peer> peers();

    void publishX1(String value);

    /** Serialized size in bytes of this node's own EndpointState at the current messaging version, or -1. */
    long localStateSerializedSize();

    /** Send an ECHO_REQ to the peer; the callback fires when the response arrives (possibly never). */
    void sendEcho(String peerName, EchoCallback cb);
}
