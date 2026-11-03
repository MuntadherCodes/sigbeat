package io.sigphi.cassandra;

import java.net.InetAddress;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Maps endpoint addresses to short node names (n07) and back (September's class). Sources: the explicit
 * {@code -Dsigphi.nodemap=n01=10.0.1.11,n02=10.0.1.12,...} property, else the bare IP text — never a DNS lookup on the
 * address side (review finding 5). {@link #addressFor} may resolve a name; it runs off the gossip threads (the HTTP bind
 * at bootstrap, the ECHO prober).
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

    /**
     * The nodemap's name, else the address text itself. No DNS: this runs on Cassandra's gossip threads (the wrapper's
     * report()/interpret(), the X1 subscriber) and must never block (review finding 5; the first version did a reverse
     * lookup for an address outside the nodemap).
     */
    private String nameForIp(String ip, InetAddress addr) {
        String n = addrToName.get(ip);
        if (n != null) return n;
        addrToName.put(ip, ip);
        nameToAddr.putIfAbsent(ip, ip);
        return ip;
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
