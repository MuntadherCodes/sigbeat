package org.apache.cassandra.locator;
import java.net.InetAddress;
public final class InetAddressAndPort {
    private final InetAddress a; private InetAddressAndPort(InetAddress a) { this.a = a; }
    public InetAddress getAddress() { return a; }
    public static InetAddressAndPort getByAddress(InetAddress a) { return new InetAddressAndPort(a); }
}
