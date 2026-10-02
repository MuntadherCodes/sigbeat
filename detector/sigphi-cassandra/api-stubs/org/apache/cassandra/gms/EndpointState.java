package org.apache.cassandra.gms;
import org.apache.cassandra.io.IVersionedSerializer;
public class EndpointState {
    public static final IVersionedSerializer<EndpointState> serializer = null;
    public HeartBeatState getHeartBeatState() { return null; }
    public long getUpdateTimestamp() { return 0; }
    public VersionedValue getApplicationState(ApplicationState key) { return null; }
    public boolean isAlive() { return false; }
}
