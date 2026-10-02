package org.apache.cassandra.gms;
import org.apache.cassandra.locator.InetAddressAndPort;
public interface IFailureDetector {
    boolean isAlive(InetAddressAndPort ep);
    void interpret(InetAddressAndPort ep);
    void report(InetAddressAndPort ep);
    void remove(InetAddressAndPort ep);
    void forceConviction(InetAddressAndPort ep);
    void registerFailureDetectionEventListener(IFailureDetectionEventListener listener);
    void unregisterFailureDetectionEventListener(IFailureDetectionEventListener listener);
}
