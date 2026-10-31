package io.sigphi.core;

import java.util.ArrayDeque;
import java.util.Map;

/** The four baseline detectors of ALGORITHM.md §3. */
public final class Baselines {
    private Baselines() {}

    /** Fixed-timeout heartbeat: level = seconds since the last arrival. */
    public static final class Timeout extends Detector {
        public Timeout(double timeoutS) { super(timeoutS); }
        @Override public String key() { return "timeout"; }
        @Override protected void arrive(long t, String sig, String prev) { tLast = t; }
        @Override protected double computeLevel(long t, Map<String, Object> extra) {
            if (tLast == Long.MIN_VALUE) return 0.0;
            return (t - tLast) / 1000.0;
        }
    }

    /**
     * org.apache.cassandra.gms.FailureDetector (4.1): exponential inter-arrival model, window 1000,
     * INITIAL_VALUE 2000 ms, intervals above MAX_INTERVAL (2000 ms) ignored, PHI_FACTOR 1/ln 10,
     * strict inequality at the threshold. No trust gate (Cassandra has none).
     */
    public static final class PhiCassandra extends Detector {
        public static final int INITIAL_VALUE = 2000;
        public static final int MAX_INTERVAL = 2000;
        public static final int WINDOW = 1000;
        private final long[] win = new long[WINDOW];
        private int head = 0, n = 0;
        private long sum = 0;

        public PhiCassandra(double threshold) { super(threshold); }
        @Override public String key() { return "phi-cassandra"; }

        private void append(long interval) {
            if (n == WINDOW) { sum -= win[head]; win[head] = interval; head = (head + 1) % WINDOW; }
            else { win[(head + n) % WINDOW] = interval; n++; }
            sum += interval;
        }

        @Override protected void arrive(long t, String sig, String prev) {
            long interval = tLast == Long.MIN_VALUE ? INITIAL_VALUE : t - tLast;
            if (interval <= MAX_INTERVAL) append(interval);
            tLast = t;
        }

        public double mean() { return (double) sum / n; }

        @Override protected double computeLevel(long t, Map<String, Object> extra) {
            if (tLast == Long.MIN_VALUE || n == 0) return 0.0;
            return ((t - tLast) / mean()) / Numerics.LN10;
        }

        @Override protected boolean suspect(double level, Map<String, Object> extra) { return level > threshold; }
    }

    /** akka.remote.PhiAccrualFailureDetector with Akka cluster defaults (logistic CDF approximation). */
    public static final class PhiNormal extends Detector {
        public static final double SIGMA_MIN = 100.0;
        public static final double ACCEPTABLE_PAUSE = 3000.0;
        public static final int WINDOW = 1000;
        final NormalAccrual acc = new NormalAccrual(WINDOW, SIGMA_MIN, 0, new double[]{750.0, 1250.0});

        public PhiNormal(double threshold) { super(threshold); }
        @Override public String key() { return "phi-normal"; }

        @Override protected void arrive(long t, String sig, String prev) {
            if (tLast != Long.MIN_VALUE && T.equals(prev)) acc.append((double) (t - tLast));
            tLast = t;
        }

        public static double phiLogistic(double tDiff, double mu, double sigma, double acceptablePause) {
            double meanMs = mu + acceptablePause;
            double y = (tDiff - meanMs) / sigma;
            double e = Math.exp(-y * (1.5976 + 0.070566 * y * y));
            if (tDiff > meanMs) {
                double p = e / (1.0 + e);
                if (Double.isNaN(p)) return Numerics.PHI_CAP;
                return p <= 0.0 ? Numerics.PHI_CAP : Math.min(Numerics.PHI_CAP, -Math.log10(p));
            }
            return -Math.log10(1.0 - 1.0 / (1.0 + e));
        }

        @Override protected double computeLevel(long t, Map<String, Object> extra) {
            if (tLast == Long.MIN_VALUE) return 0.0;
            return phiLogistic((double) (t - tLast), acc.mean(), acc.sigma(), ACCEPTABLE_PAUSE);
        }
    }

    /** phi-cassandra OR an out-of-band static metric threshold from scrapes (< 15 s old). */
    public static final class PhiOob extends Detector {
        public static final int MAX_SCRAPE_AGE_MS = 15000;
        private final double scale;
        private final PhiCassandra inner;
        private long scrapeT = Long.MIN_VALUE;
        private boolean scrapeOk = false;
        private Map<String, Double> scrapeMetrics = Map.of();

        public PhiOob(double threshold, double scale) {
            super(threshold);
            this.scale = scale;
            this.inner = new PhiCassandra(threshold);
        }
        @Override public String key() { return "phi-oob"; }

        @Override protected void arrive(long t, String sig, String prev) {
            inner.arrive(t, sig, prev);
            tLast = inner.tLast;
        }

        @Override public void onScrape(long t, boolean ok, Map<String, Double> metrics) {
            scrapeT = t; scrapeOk = ok; scrapeMetrics = metrics == null ? Map.of() : metrics;
        }

        private boolean ge(String name, double thr) {
            Double v = scrapeMetrics.get(name);
            return v != null && v >= thr * scale;
        }

        public boolean oobFlag(long t) {
            if (scrapeT == Long.MIN_VALUE || !scrapeOk) return false;
            if (t - scrapeT >= MAX_SCRAPE_AGE_MS) return false;
            return ge("cpu_psi", 50.0) || ge("mem_psi", 30.0) || ge("disk_lat", 100.0) || ge("net_rtx", 5.0);
        }

        @Override protected double computeLevel(long t, Map<String, Object> extra) {
            extra.put("oob_flag", oobFlag(t));
            return inner.computeLevel(t, extra);
        }

        @Override protected boolean suspect(double level, Map<String, Object> extra) {
            return level > threshold || Boolean.TRUE.equals(extra.get("oob_flag"));
        }
    }

    /** IASO-style peer-timeout ratio over the last window_s seconds of ECHO probes to the target. */
    public static final class Iaso extends Detector {
        public static final int MIN_PROBES = 5;
        private final long windowMs;
        private final ArrayDeque<long[]> probes = new ArrayDeque<>(); // {t, timeout?1:0}

        public Iaso(double ratio, double windowS) {
            super(ratio);
            this.windowMs = Math.round(windowS * 1000);
        }
        @Override public String key() { return "iaso"; }
        @Override protected void arrive(long t, String sig, String prev) { tLast = t; }

        @Override public void onProbe(long t, boolean timeout) {
            probes.addLast(new long[]{t, timeout ? 1 : 0});
        }

        @Override protected double computeLevel(long t, Map<String, Object> extra) {
            long lo = t - windowMs;
            while (!probes.isEmpty() && probes.peekFirst()[0] <= lo) probes.pollFirst();
            int n = 0, k = 0;
            for (long[] p : probes) {
                if (p[0] > t) continue;
                n++;
                if (p[1] == 1) k++;
            }
            if (n < MIN_PROBES) return 0.0;
            return (double) k / n;
        }
    }
}
