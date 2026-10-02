package io.sigphi.core;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Per-monitor store of every target's last base resource components (ALGORITHM.md §4.5), shared by that
 * monitor's {@link SigPhiRel} instances. Not thread-safe; the monitor thread is the only writer and reader.
 */
public final class PeerRegistry {
    private static final class Entry {
        long t;
        final double[] res = new double[4];   // cpu, mem, disk, net; NaN = absent
    }

    private final Map<String, Entry> entries = new HashMap<>();

    public void put(String target, long t, double[] resBase) {
        Entry e = entries.computeIfAbsent(target, k -> new Entry());
        e.t = t;
        System.arraycopy(resBase, 0, e.res, 0, 4);
    }

    /** Fresh, present values of resource r (0..3) from every target other than {@code target}. */
    public List<Double> peers(String target, int r, long t, long maxAgeMs) {
        List<Double> out = new ArrayList<>();
        for (Map.Entry<String, Entry> e : entries.entrySet()) {
            if (e.getKey().equals(target)) continue;
            Entry en = e.getValue();
            if (t - en.t > maxAgeMs) continue;
            double v = en.res[r];
            if (!Double.isNaN(v)) out.add(v);
        }
        return out;
    }

    /** Middle value for odd n, mean of the two middle values for even n. */
    public static double median(List<Double> values) {
        double[] v = new double[values.size()];
        for (int i = 0; i < v.length; i++) v[i] = values.get(i);
        java.util.Arrays.sort(v);
        int n = v.length;
        if (n % 2 == 1) return v[n / 2];
        return (v[n / 2 - 1] + v[n / 2]) / 2.0;
    }
}
