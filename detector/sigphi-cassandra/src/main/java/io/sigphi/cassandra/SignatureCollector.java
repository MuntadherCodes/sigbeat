package io.sigphi.cassandra;

import io.sigphi.core.Signature;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Sender side of SIG-φ (ALGORITHM.md §5): once per second read the nine resource signals from /proc,
 * stamp each with its own collection time, encode the 28-byte signature and hand it to a
 * {@link Publisher} (gossip X1 in production). The un-aged values are kept for the /metrics endpoint
 * that the phi-oob baseline scrapes. Thread CPU time is accounted for the overhead measurement.
 */
public final class SignatureCollector implements Runnable {
    /** Where encoded signatures go. */
    public interface Publisher { void publish(String base64Signature); }

    public static final int NFIELDS = Signature.NFIELDS;
    private static final long SOURCE_TIMEOUT_MS = 200;

    private final String iface;
    private final String dataDev;
    private final int nproc = Math.max(1, Runtime.getRuntime().availableProcessors());
    private final Publisher publisher;
    private final AtomicBoolean signatureEnabled;
    private final Thread thread;
    private final ThreadMXBean threads = ManagementFactory.getThreadMXBean();
    private volatile long threadId = -1;

    // previous counter snapshots for rates
    private long[] prevCpu = null;      // {total, steal}
    private long prevSwapIn = -1;
    private long[] prevDisk = null;     // {reads, writes, inflight, weighted}
    private long prevDrops = -1, prevRtx = -1;
    private long prevT = -1;

    // latest signature (physical values, NaN = absent), collection times
    private final double[] values = new double[NFIELDS];
    private final long[] collectedAt = new long[NFIELDS];
    private volatile long lastTs = 0;
    private volatile String lastSignature = null;
    private volatile int publishedVersion = 0;

    public SignatureCollector(String iface, String dataDev, Publisher publisher, AtomicBoolean signatureEnabled) {
        this.iface = iface;
        this.dataDev = dataDev;
        this.publisher = publisher;
        this.signatureEnabled = signatureEnabled;
        Arrays.fill(values, Double.NaN);
        Arrays.fill(collectedAt, -1L);
        this.thread = new Thread(this, "sigphi-collector");
        this.thread.setDaemon(true);
    }

    public void start() { thread.start(); }

    public long threadCpuNanos() {
        long id = threadId;
        if (id < 0 || !threads.isThreadCpuTimeSupported()) return -1;
        return threads.getThreadCpuTime(id);
    }

    public String lastSignature() { return lastSignature; }
    public long lastTs() { return lastTs; }

    /** Un-aged current values for /metrics (JSON object of field -> number or null). */
    public Map<String, Object> metrics() {
        Map<String, Object> m = new LinkedHashMap<>();
        synchronized (values) {
            for (int i = 0; i < NFIELDS; i++) m.put(Signature.FIELDS[i], Double.isNaN(values[i]) ? null : values[i]);
            m.put("ts_ms", lastTs);
        }
        return m;
    }

    @Override
    public void run() {
        threadId = Thread.currentThread().getId();
        long next = System.currentTimeMillis();
        while (!Thread.currentThread().isInterrupted()) {
            try {
                collectOnce();
            } catch (Throwable e) {
                System.err.println("[sigphi] collector error: " + e);
            }
            next += 1000;
            long sleep = next - System.currentTimeMillis();
            if (sleep < 0) { next = System.currentTimeMillis(); sleep = 0; }
            try { Thread.sleep(sleep); } catch (InterruptedException e) { return; }
        }
    }

    /** One collection round; package-private for tests. Returns the encoded signature. */
    String collectOnce() {
        long now = System.currentTimeMillis();
        double[] v = new double[NFIELDS];
        long[] at = new long[NFIELDS];
        Arrays.fill(v, Double.NaN);
        Arrays.fill(at, -1L);

        // cpu: PSI, run queue per core, steal %
        timed(() -> { v[0] = ProcReader.psiSomeAvg10("/proc/pressure/cpu"); }, at, 0);
        timed(() -> { double r = ProcReader.runnableTasks(); v[1] = Double.isNaN(r) ? r : r / nproc; }, at, 1);
        timed(() -> {
            long[] c = ProcReader.cpuTotalAndSteal();
            if (c != null && prevCpu != null && c[0] > prevCpu[0]) v[2] = 100.0 * (c[1] - prevCpu[1]) / (double) (c[0] - prevCpu[0]);
            if (c != null) prevCpu = c;
        }, at, 2);
        // mem: PSI, swap-in KiB/s
        timed(() -> { v[3] = ProcReader.psiSomeAvg10("/proc/pressure/memory"); }, at, 3);
        timed(() -> {
            long s = ProcReader.vmstat("pswpin");
            if (s >= 0 && prevSwapIn >= 0 && prevT > 0 && now > prevT) v[4] = (s - prevSwapIn) * 4.0 * 1000.0 / (now - prevT);
            if (s >= 0) prevSwapIn = s;
        }, at, 4);
        // disk: weighted io time per completed io (ms), in flight
        timed(() -> {
            long[] d = dataDev == null ? null : ProcReader.diskstats(dataDev);
            if (d != null) {
                if (prevDisk != null) {
                    long ios = (d[0] - prevDisk[0]) + (d[1] - prevDisk[1]);
                    long wt = d[3] - prevDisk[3];
                    v[5] = ios > 0 ? wt / (double) ios : 0.0;
                }
                v[6] = (double) d[2];
                prevDisk = d;
            }
        }, at, 5);
        at[6] = at[5];
        // net: drops/s, retransmits/s on the internode interface
        timed(() -> {
            long dr = iface == null ? -1 : ProcReader.netDrops(iface);
            if (dr >= 0 && prevDrops >= 0 && prevT > 0 && now > prevT) v[7] = (dr - prevDrops) * 1000.0 / (now - prevT);
            if (dr >= 0) prevDrops = dr;
        }, at, 7);
        timed(() -> {
            long r = ProcReader.tcpRetrans();
            if (r >= 0 && prevRtx >= 0 && prevT > 0 && now > prevT) v[8] = (r - prevRtx) * 1000.0 / (now - prevT);
            if (r >= 0) prevRtx = r;
        }, at, 8);
        prevT = now;

        long ts = System.currentTimeMillis();
        long[] agesMs = new long[NFIELDS];
        for (int i = 0; i < NFIELDS; i++) {
            if (Double.isNaN(v[i]) || at[i] < 0) { v[i] = Double.NaN; agesMs[i] = -1; }
            else agesMs[i] = Math.max(0, ts - at[i]);
        }
        String sig = Signature.encode(ts, v, agesMs);
        synchronized (values) {
            System.arraycopy(v, 0, values, 0, NFIELDS);
            System.arraycopy(at, 0, collectedAt, 0, NFIELDS);
            lastTs = ts;
            lastSignature = sig;
        }
        if (signatureEnabled.get() && publisher != null) {
            publisher.publish(sig);
            publishedVersion++;
        }
        return sig;
    }

    /** Run a source read on this thread with a wall-clock budget; on overrun or error the field stays absent. */
    private static void timed(Runnable r, long[] at, int idx) {
        long t0 = System.currentTimeMillis();
        try {
            r.run();
            long t1 = System.currentTimeMillis();
            at[idx] = (t1 - t0) <= SOURCE_TIMEOUT_MS ? t1 : -1;
        } catch (RuntimeException e) {
            at[idx] = -1;
        }
    }
}
