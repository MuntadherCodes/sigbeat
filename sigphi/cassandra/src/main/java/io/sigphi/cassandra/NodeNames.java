package io.sigphi.cassandra;

import java.net.InetAddress;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Maps endpoint addresses to short node names (n07) and back (September's class, unchanged in substance). Sources,
 * in order: the explicit {@code -Dsigphi.nodemap=n01=10.0.1.11,n02=10.0.1.12,...} property, then a reverse lookup,
 * then the bare IP text. The local three-node test (SPEC 7.4) must give the nodemap: every loopback alias resolves to
 * "localhost".
 */
public final class NodeNames {
    private final Map<String, String> addrToName = new ConcurrentHashMap<>();
    private final Map<String, String> nameToAddr = new ConcurrentHashMap<>();

    public NodeNames(String nodemapProperty) {
        if (nodemapProperty != null && !nodemapProperty.isBlank()) {
            for (String item : nodemapProperty.split(",")) {
                int eq = item.indexOf('=');
                if (eq <= 0) continue;
                String n = item.substring(0, eq).trim(), a = item.substring(eq + 1).trim();
                addrToName.put(a, n);
                nameToAddr.put(n, a);
            }
        }
    }

    public String nameFor(InetAddress addr) { return nameForIp(addr.getHostAddress(), addr); }

    /** The node name of an IP text (the agent's link rows carry IPs). */
    public String nameForIp(String ip) { return nameForIp(ip, null); }

    private String nameForIp(String ip, InetAddress addr) {
        String n = addrToName.get(ip);
        if (n != null) return n;
        String host = ip;
        try {
            InetAddress a = addr != null ? addr : InetAddress.getByName(ip);
            host = a.getCanonicalHostName();
        } catch (Exception ignored) { }
        if (host == null || host.equals(ip)) host = ip;
        int dot = host.indexOf('.');
        if (dot > 0 && !Character.isDigit(host.charAt(0))) host = host.substring(0, dot);
        addrToName.put(ip, host);
        nameToAddr.putIfAbsent(host, ip);
        return host;
    }

    public String addressFor(String name) {
        String a = nameToAddr.get(name);
        if (a != null) return a;
        try {
            a = InetAddress.getByName(name).getHostAddress();
            nameToAddr.put(name, a);
            addrToName.putIfAbsent(a, name);
            return a;
        } catch (Exception e) {
            return name;
        }
    }

    public Map<String, String> snapshot() { return new LinkedHashMap<>(nameToAddr); }
}
