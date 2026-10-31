package io.sigphi.cassandra;

import java.util.Arrays;
import java.util.Random;

/** Fixed-size sample reservoir of nanosecond latencies with p50/p99 (September's; for overhead.jsonl and /status). */
public final class LatencyReservoir {
    private final long[] buf = new long[8192];
    private int n = 0;
    private long calls = 0;
    private final Random rnd = new Random(7);

    public synchronized void record(long ns) {
        calls++;
        if (n < buf.length) buf[n++] = ns;
        else { int i = rnd.nextInt((int) Math.min(Integer.MAX_VALUE, calls)); if (i < buf.length) buf[i] = ns; }
    }

    /** {p50, p99, max, calls}. */
    public synchronized long[] percentiles() {
        if (n == 0) return new long[]{0, 0, 0, 0};
        long[] c = Arrays.copyOf(buf, n);
        Arrays.sort(c);
        return new long[]{c[(int) Math.floor(0.50 * (n - 1))], c[(int) Math.floor(0.99 * (n - 1))], c[n - 1], calls};
    }
}
