package org.apache.cassandra.net;
import org.apache.cassandra.locator.InetAddressAndPort;
public class MessagingService {
    public static final int current_version = 12;
    public static MessagingService instance() { return new MessagingService(); }
    public <REQ, RSP> void sendWithCallback(Message<REQ> message, InetAddressAndPort to, RequestCallback<RSP> cb) {}
}
