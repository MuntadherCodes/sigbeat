package io.sigphi.cassandra;

import java.net.InetAddress;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Maps endpoint addresses to short node names (n07) and back. Sources, in order: the explicit
 * {@code -Dsigphi.nodemap=n01=10.0.1.11,n02=10.0.1.12,...} property, then /etc/hosts reverse lookup
 * (Ansible populates it), then the bare IP text.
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

    public String nameFor(InetAddress addr) {
        String ip = addr.getHostAddress();
        String n = addrToName.get(ip);
        if (n != null) return n;
        String host = addr.getCanonicalHostName();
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
