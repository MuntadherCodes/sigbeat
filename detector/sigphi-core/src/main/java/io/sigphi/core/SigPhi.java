package io.sigphi.core;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * SIG-φ: signature-enriched accrual failure detector (ALGORITHM.md §4).
 * <p>
 * Components: time (interval accrual, window 1000), cpu/mem/disk/net (max over the resource's
 * staleness-discounted per-field accruals), stale (accrual of the signature's own age). Fusion is
 * max, wsum or fisher; the contradiction rule adds gamma * phi_time when timing drifts while a fresh
 * self-report says "healthy"; attribution is the dominant resource when suspected with margin >= 1.
 */
public class SigPhi extends Detector {
    public static final int TIME_WINDOW = 1000;
    public static final double TIME_SIGMA_MIN = 100.0;
    public static final long AGE_MAX_MS = 10000;
    public static final double ATTR_MARGIN = 1.0;
    public static final double CONTRADICTION_PHI_TIME = 3.0;
    public static final double CONTRADICTION_RES_MAX = 1.0;
    public static final String[] COMPONENT_ORDER = {"time", "cpu", "mem", "disk", "net", "stale"};
    public static final double[] WSUM_WEIGHTS = {0.4, 0.125, 0.125, 0.125, 0.125, 0.1};

    public enum Fusion { MAX, WSUM, FISHER;
        public static Fusion of(String s) {
            switch (s.toLowerCase()) {
                case "max": return MAX;
                case "wsum": return WSUM;
                case "fisher": return FISHER;
                default: throw new IllegalArgumentException("unknown fusion " + s);
            }
        }
        public String key() { return name().toLowerCase(); }
    }

    public final int window;
    public final Fusion fusion;
    public final double tauS;
    public final double gamma;

    final NormalAccrual accTime = new NormalAccrual(TIME_WINDOW, TIME_SIGMA_MIN, 20, new double[]{750.0, 1250.0});
    final NormalAccrual[] accF = new NormalAccrual[Signature.NFIELDS];
    final NormalAccrual accStale;
    private Signature sig = null;
    private final long[] tCollect = new long[Signature.NFIELDS];     // Long.MIN_VALUE = undefined
    private final double[] phiArr = new double[Signature.NFIELDS];
    private long tCollectMin = Long.MIN_VALUE;

    /** Last computed components, in COMPONENT_ORDER; NaN = absent. Valid after evaluate(). */
    protected final double[] comp = new double[6];
    private String attribution = "unattributed";

    public SigPhi(int window, String fusion, double tauS, double gamma, double threshold) {
        super(threshold);
        this.window = window;
        this.fusion = Fusion.of(fusion);
        this.tauS = tauS;
        this.gamma = gamma;
        for (int i = 0; i < Signature.NFIELDS; i++) accF[i] = new NormalAccrual(window, Signature.SIGMA_MIN[i]);
        accStale = new NormalAccrual(window, 0.1);
        java.util.Arrays.fill(tCollect, Long.MIN_VALUE);
    }

    public static SigPhi withDefaults() { return new SigPhi(200, "max", 3.0, 0.5, 8.0); }

    @Override public String key() { return "sigphi"; }

    // ------------------------------------------------------------------ arrival (§4 steps 1-4, post-state gating)

    // samples pending until the post-arrival evaluation says the target is still trusted
    private boolean pendingInterval = false;
    private double pendingIntervalValue = 0.0;
    private final int[] pendingFieldIdx = new int[Signature.NFIELDS];
    private final double[] pendingFieldY = new double[Signature.NFIELDS];
    private int pendingFields = 0;
    private boolean pendingStale = false;
    private double pendingStaleValue = 0.0;

    /** Evaluate with the new observation first; learn it only if still trusted afterwards. */
    @Override
    public Transition onArrival(long t, String sig) {
        arrive(t, sig, state);
        Transition tr = evaluate(t);
        if (T.equals(state)) learn();
        return tr;
    }

    @Override
    protected void arrive(long t, String s, String prev) {
        pendingInterval = false;
        pendingFields = 0;
        pendingStale = false;
        if (tLast != Long.MIN_VALUE) {
            pendingInterval = true;
            pendingIntervalValue = (double) (t - tLast);
        }
        tLast = t;
        if (s == null) return;
        Signature d = Signature.decode(s);
        if (d == null) return;
        long[] tc = new long[Signature.NFIELDS];
        double[] pa = new double[Signature.NFIELDS];
        long tmin = Long.MIN_VALUE;
        boolean haveMin = false;
        for (int i = 0; i < Signature.NFIELDS; i++) {
            tc[i] = Long.MIN_VALUE;
            pa[i] = Double.NaN;
            if (!d.present(i)) continue;
            double y = d.y[i];
            long c = d.tCollect(i);
            pa[i] = accF[i].phi(y);
            tc[i] = c;
            if ((t - c) <= AGE_MAX_MS) { pendingFieldIdx[pendingFields] = i; pendingFieldY[pendingFields] = y; pendingFields++; }
            if (!haveMin || c < tmin) { tmin = c; haveMin = true; }
        }
        if (!haveMin) tmin = d.tsMs;
        long ageArr = t - tmin;
        if (ageArr < 0) ageArr = 0;
        pendingStale = true;
        pendingStaleValue = Math.log(1.0 + (double) ageArr);
        sig = d;
        System.arraycopy(tc, 0, tCollect, 0, Signature.NFIELDS);
        System.arraycopy(pa, 0, phiArr, 0, Signature.NFIELDS);
        tCollectMin = tmin;
    }

    private void learn() {
        if (pendingInterval) accTime.append(pendingIntervalValue);
        for (int k = 0; k < pendingFields; k++) accF[pendingFieldIdx[k]].append(pendingFieldY[k]);
        if (pendingStale) accStale.append(pendingStaleValue);
        pendingInterval = false; pendingFields = 0; pendingStale = false;
    }

    // ------------------------------------------------------------------ query (§4)

    /** Fills {@link #comp} with the base components of §4 (NaN = absent). */
    protected void components(long t) {
        java.util.Arrays.fill(comp, Double.NaN);
        comp[0] = tLast != Long.MIN_VALUE ? accTime.phi((double) (t - tLast)) : 0.0;
        if (sig == null) return;
        double k = 1000.0 * tauS;
        for (int r = 0; r < 4; r++) {
            double best = Double.NaN;
            boolean have = false;
            for (int i : Signature.GROUPS[r]) {
                long c = tCollect[i];
                if (c == Long.MIN_VALUE) continue;
                long age = t - c;
                if (age > AGE_MAX_MS) continue;
                if (age < 0) age = 0;
                double w = Math.exp(-age / k);
                double phiF = w * phiArr[i];
                if (!have || phiF > best) { best = phiF; have = true; }
            }
            if (have) comp[1 + r] = best;
        }
        long ageS = t - tCollectMin;
        if (ageS < 0) ageS = 0;
        comp[5] = accStale.phi(Math.log(1.0 + (double) ageS));
    }

    /** Fuse a component vector (NaN = absent) with the given rule. Exposed for tests. */
    public static double fuse(double[] c, Fusion fusion) {
        switch (fusion) {
            case MAX: {
                double m = Double.NEGATIVE_INFINITY;
                for (double v : c) if (!Double.isNaN(v) && v > m) m = v;
                return m;
            }
            case WSUM: {
                double num = 0.0, den = 0.0;
                for (int i = 0; i < c.length; i++) {
                    if (Double.isNaN(c[i])) continue;
                    num += WSUM_WEIGHTS[i] * c[i];
                    den += WSUM_WEIGHTS[i];
                }
                return num / den;
            }
            case FISHER: {
                int k = 0;
                double x = 0.0;
                for (double v : c) {
                    if (Double.isNaN(v)) continue;
                    k++;
                    x += Math.log(Math.max(Math.pow(10.0, -v), Numerics.P_FLOOR));
                }
                x = -2.0 * x;
                double half = x / 2.0;
                double term = 1.0, ssum = 1.0;
                for (int j = 1; j < k; j++) { term = term * half / j; ssum += term; }
                double q = Math.exp(-half) * ssum;
                return Numerics.phiFromTail(q);
            }
            default: throw new IllegalStateException();
        }
    }

    /** Attribution over the resource components c[1..4] (NaN = absent). Exposed for tests. */
    public static String attribute(double[] c, boolean suspect, double margin) {
        int r1 = -1;
        double v1 = Double.NaN, v2 = Double.NEGATIVE_INFINITY;
        for (int r = 0; r < 4; r++) {
            double v = c[1 + r];
            if (Double.isNaN(v)) continue;
            if (r1 < 0 || v > v1) {
                if (r1 >= 0) v2 = v1;
                r1 = r; v1 = v;
            } else if (v > v2) {
                v2 = v;
            }
        }
        if (r1 < 0 || !suspect) return "unattributed";
        return (v1 - v2) >= margin ? Signature.RESOURCES[r1] : "unattributed";
    }

    /** Fusion, contradiction rule, cap, state and attribution on {@link #comp} (§4). */
    protected double finish(long t, Map<String, Object> extra) {
        double phi = fuse(comp, fusion);
        double phiTime = comp[0];
        boolean anyRes = false, allLow = true;
        for (int r = 1; r <= 4; r++) {
            if (Double.isNaN(comp[r])) continue;
            anyRes = true;
            if (!(comp[r] < CONTRADICTION_RES_MAX)) allLow = false;
        }
        if (phiTime >= CONTRADICTION_PHI_TIME && anyRes && allLow) phi = phi + gamma * phiTime;
        phi = Math.min(phi, Numerics.PHI_CAP);
        boolean suspect = phi >= threshold;
        Map<String, Object> cm = new LinkedHashMap<>();
        for (int i = 0; i < 6; i++) if (!Double.isNaN(comp[i])) cm.put(COMPONENT_ORDER[i], Math.round(comp[i] * 1000.0) / 1000.0);
        attribution = attribute(comp, suspect, ATTR_MARGIN);
        extra.put("components", cm);
        extra.put("attribution", attribution);
        extra.put("sig_age_ms", sig != null ? Long.valueOf(t - sig.tsMs) : null);
        return phi;
    }

    @Override
    protected double computeLevel(long t, Map<String, Object> extra) {
        components(t);
        return finish(t, extra);
    }

    /** Component value by name at the last evaluation (NaN if absent). */
    public double component(String name) {
        for (int i = 0; i < 6; i++) if (COMPONENT_ORDER[i].equals(name)) return comp[i];
        return Double.NaN;
    }

    public String attribution() { return attribution; }

    public boolean hasSignature() { return sig != null; }
}
