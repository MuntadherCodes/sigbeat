package io.sigphi.core.live;

/**
 * Φ_stop's arrival window: Cassandra 4.1.9's {@code ArrivalWindow} over {@code ArrayBackedBoundedStats}
 * (gms/FailureDetector.java:405-530), line for line (SPEC.md 5.1, D15: no gate of any kind is added). Time units
 * are the caller's (the core uses milliseconds; Cassandra nanoseconds); the formula is scale-free except for the
 * two constants: the first arrival seeds the window with {@code initialValue}, and an inter-arrival above
 * {@code maxInterval} is not learned (Cassandra: both 2 × the gossip interval = 2,000 ms, or
 * {@code -Dcassandra.fd_initial_value_ms} / {@code -Dcassandra.fd_max_interval_ms}). Synchronised, as the original.
 */
public final class StopWindow {
    private final long[] arrivalIntervals;
    private long sum = 0;
    private int index = 0;
    private boolean isFilled = false;
    private double mean = 0;
    private long tLast = 0L;
    private final long initialValue, maxInterval;
    private double lastReportedPhi = Double.MIN_VALUE;

    public StopWindow(int size, long initialValue, long maxInterval) {
        this.arrivalIntervals = new long[size];
        this.initialValue = initialValue;
        this.maxInterval = maxInterval;
    }

    private void addInterval(long interval) {           // ArrayBackedBoundedStats.add
        if (index == arrivalIntervals.length) {
            isFilled = true;
            index = 0;
        }
        if (isFilled) sum = sum - arrivalIntervals[index];
        arrivalIntervals[index++] = interval;
        sum += interval;
        mean = (double) sum / size();
    }

    private int size() { return isFilled ? arrivalIntervals.length : index; }

    /** ArrivalWindow.add: the first arrival (tLast == 0) seeds the window with the initial value. */
    public synchronized void add(long value) {
        if (tLast > 0L) {
            long interArrivalTime = value - tLast;
            if (interArrivalTime <= maxInterval) addInterval(interArrivalTime);
        } else {
            addInterval(initialValue);
        }
        tLast = value;
    }

    public synchronized double mean() { return mean; }

    /** ArrivalWindow.phi: (tnow - tLast) / mean, unscaled (the detector multiplies by PHI_FACTOR = 1 / ln 10). */
    public synchronized double phi(long tnow) {
        if (!(mean > 0 && tLast > 0)) throw new IllegalStateException("phi before any arrival");
        long t = tnow - tLast;
        lastReportedPhi = t / mean();
        return lastReportedPhi;
    }

    public synchronized boolean hasArrivals() { return tLast > 0L; }

    public synchronized long tLast() { return tLast; }

    public synchronized double lastReportedPhi() { return lastReportedPhi; }

    public synchronized int count() { return size(); }

    /** Oldest-first copy of the learned intervals (state file). */
    public synchronized long[] intervals() {
        int n = size();
        long[] out = new long[n];
        if (!isFilled) { System.arraycopy(arrivalIntervals, 0, out, 0, n); return out; }
        for (int i = 0; i < n; i++) out[i] = arrivalIntervals[(index + i) % n];
        return out;
    }

    /** Restore from a state file: the intervals oldest-first and tLast. */
    public synchronized void restore(long[] intervals, long tLast) {
        this.sum = 0; this.index = 0; this.isFilled = false; this.mean = 0;
        for (long v : intervals) addInterval(v);
        this.tLast = tLast;
    }
}
