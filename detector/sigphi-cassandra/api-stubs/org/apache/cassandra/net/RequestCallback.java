package org.apache.cassandra.net;
import org.apache.cassandra.locator.InetAddressAndPort;
public interface RequestCallback<T> {
    void onResponse(Message<T> msg);
    default void onFailure(InetAddressAndPort from, RequestFailureReason failureReason) {}
    default boolean invokeOnFailure() { return false; }
}
