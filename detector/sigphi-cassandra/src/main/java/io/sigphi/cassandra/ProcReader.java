package io.sigphi.cassandra;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/** Small helpers for reading /proc and /sys files. Every method returns NaN / -1 on any failure. */
final class ProcReader {
    private ProcReader() {}

    static List<String> lines(String path) {
        try {
            return Files.readAllLines(Path.of(path), StandardCharsets.UTF_8);
        } catch (IOException | RuntimeException e) {
            return List.of();
        }
    }

    static String first(String path) {
        List<String> l = lines(path);
        return l.isEmpty() ? null : l.get(0);
    }

    /** PSI "some avg10" of /proc/pressure/{cpu,memory,io}. */
    static double psiSomeAvg10(String path) {
        for (String l : lines(path)) {
            if (l.startsWith("some ")) {
                for (String tok : l.split("\\s+")) if (tok.startsWith("avg10=")) return parse(tok.substring(6));
            }
        }
        return Double.NaN;
    }

    /** Runnable tasks from /proc/loadavg field 4 ("r/total"), minus this reader. */
    static double runnableTasks() {
        String l = first("/proc/loadavg");
        if (l == null) return Double.NaN;
        String[] f = l.split("\\s+");
        if (f.length < 4) return Double.NaN;
        int slash = f[3].indexOf('/');
        double r = parse(slash > 0 ? f[3].substring(0, slash) : f[3]);
        return Double.isNaN(r) ? r : Math.max(0.0, r - 1.0);
    }

    /** {total jiffies, steal jiffies} from the aggregate cpu line of /proc/stat. */
    static long[] cpuTotalAndSteal() {
        String l = first("/proc/stat");
        if (l == null || !l.startsWith("cpu ")) return null;
        String[] f = l.trim().split("\\s+");
        if (f.length < 9) return null;
        long total = 0;
        for (int i = 1; i < f.length; i++) total += parseLong(f[i]);
        return new long[]{total, parseLong(f[8])};
    }

    /** Value of a /proc/vmstat key (e.g. pswpin), -1 if absent. */
    static long vmstat(String key) {
        for (String l : lines("/proc/vmstat")) {
            if (l.startsWith(key + " ")) return parseLong(l.substring(key.length() + 1).trim());
        }
        return -1;
    }

    /**
     * /proc/diskstats for a device name: {reads completed, writes completed, in flight, weighted io time ms}.
     * Fields (1-based after major/minor/name): 1 reads, 5 writes, 9 in_flight, 11 weighted time.
     */
    static long[] diskstats(String dev) {
        for (String l : lines("/proc/diskstats")) {
            String[] f = l.trim().split("\\s+");
            if (f.length >= 14 && f[2].equals(dev)) {
                return new long[]{parseLong(f[3]), parseLong(f[7]), parseLong(f[11]), parseLong(f[13])};
            }
        }
        return null;
    }

    /** rx_drop + tx_drop of an interface from /proc/net/dev, -1 if absent. */
    static long netDrops(String iface) {
        for (String l : lines("/proc/net/dev")) {
            int c = l.indexOf(':');
            if (c < 0 || !l.substring(0, c).trim().equals(iface)) continue;
            String[] f = l.substring(c + 1).trim().split("\\s+");
            if (f.length < 16) return -1;
            return parseLong(f[3]) + parseLong(f[11]);
        }
        return -1;
    }

    /** Tcp RetransSegs from /proc/net/snmp, -1 if absent. */
    static long tcpRetrans() {
        List<String> ls = lines("/proc/net/snmp");
        for (int i = 0; i + 1 < ls.size(); i++) {
            if (ls.get(i).startsWith("Tcp:") && ls.get(i + 1).startsWith("Tcp:")) {
                String[] h = ls.get(i).split("\\s+");
                String[] v = ls.get(i + 1).split("\\s+");
                for (int k = 1; k < h.length && k < v.length; k++) if (h[k].equals("RetransSegs")) return parseLong(v[k]);
            }
        }
        return -1;
    }

    /** Interface whose address is the given IPv4/IPv6 text, from /proc/net/fib_trie fallback to `ip -o addr` is avoided; uses NetworkInterface. */
    static String ifaceForAddress(String addr) {
        try {
            java.util.Enumeration<java.net.NetworkInterface> en = java.net.NetworkInterface.getNetworkInterfaces();
            while (en.hasMoreElements()) {
                java.net.NetworkInterface ni = en.nextElement();
                for (java.net.InterfaceAddress ia : ni.getInterfaceAddresses()) {
                    if (ia.getAddress().getHostAddress().equals(addr)) return ni.getName();
                }
            }
        } catch (Exception ignored) { }
        return null;
    }

    /** Block device name (as in /proc/diskstats) that backs a directory, via /proc/mounts and /sys. */
    static String deviceForPath(String dir) {
        String best = null, bestDev = null;
        for (String l : lines("/proc/mounts")) {
            String[] f = l.split("\\s+");
            if (f.length < 2) continue;
            if (dir.startsWith(f[1]) && (best == null || f[1].length() > best.length())) { best = f[1]; bestDev = f[0]; }
        }
        if (bestDev == null || !bestDev.startsWith("/dev/")) return null;
        try {
            Path p = Path.of(bestDev).toRealPath();   // /dev/mapper/cass-delay -> /dev/dm-0
            return p.getFileName().toString();
        } catch (IOException e) {
            return bestDev.substring(5);
        }
    }

    static double parse(String s) {
        try { return Double.parseDouble(s); } catch (RuntimeException e) { return Double.NaN; }
    }

    static long parseLong(String s) {
        try { return Long.parseLong(s); } catch (RuntimeException e) { return -1; }
    }
}
