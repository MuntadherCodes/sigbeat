package org.apache.cassandra.gms;
import java.util.*; import org.apache.cassandra.locator.InetAddressAndPort;
/** STUB for offline compile checks only — mirrors the 4.1 signatures used by sigphi-cassandra. Never shipped. */
public class Gossiper {
    public static final Gossiper instance = new Gossiper();
    public static final int intervalInMillis = 1000;
    public boolean isEnabled() { return false; }
    public Set<Map.Entry<InetAddressAndPort, EndpointState>> getEndpointStates() { return Collections.emptySet(); }
    public EndpointState getEndpointStateForEndpoint(InetAddressAndPort ep) { return null; }
    public void addLocalApplicationState(ApplicationState state, VersionedValue value) {}
    public void register(IEndpointStateChangeSubscriber s) {}
}
