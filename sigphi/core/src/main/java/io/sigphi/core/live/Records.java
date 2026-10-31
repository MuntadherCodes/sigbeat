package io.sigphi.core.live;

import java.util.LinkedHashMap;
import java.util.Map;

/** The other things the core emits: transitions, interval records, re-baselining records, learning summaries. */
public final class Records {
    private Records() {}

    /** A state change of Φ_stop, Φ_slow, φ_stale, φ_proc or one field ("field:<id>[@unit]"). */
    public static final class Transition {
        public final String target, which, from, to;
        public final long tMs;
        public final double level;
        public final String resource, scope;
        public Transition(String target, long tMs, String which, String from, String to, double level, String resource, String scope) {
            this.target = target; this.tMs = tMs; this.which = which; this.from = from; this.to = to; this.level = level; this.resource = resource; this.scope = scope;
        }
    }

    /** One evaluated interval of one unit and field (--record-intervals; the equivalence test's input). */
    public static final class IntervalRecord {
        public final String target, unit, field;
        public final long g, tMs;
        public final int bin;
        public final boolean valid;
        public final double y, lnx, z, n, w, eRaw, e, ell, G, phi, k;
        public final boolean alarm, suspected;
        public final int peersUsed, peersExpected;
        public IntervalRecord(String target, String unit, String field, long g, long tMs, int bin, boolean valid, double y, double lnx, double z,
                              double n, double w, double eRaw, double e, double ell, double G, double phi, double k, boolean alarm, boolean suspected,
                              int peersUsed, int peersExpected) {
            this.target = target; this.unit = unit; this.field = field; this.g = g; this.tMs = tMs; this.bin = bin; this.valid = valid; this.y = y;
            this.lnx = lnx; this.z = z; this.n = n; this.w = w; this.eRaw = eRaw; this.e = e; this.ell = ell; this.G = G; this.phi = phi; this.k = k;
            this.alarm = alarm; this.suspected = suspected; this.peersUsed = peersUsed; this.peersExpected = peersExpected;
        }
    }

    /** S-A3d: the record written at a re-baselining. */
    public static final class Rebaseline {
        public final String target;
        public final long tMs, g;
        public final String attributionBefore, scopeBefore;
        public final Map<String, Double> componentsBefore = new LinkedHashMap<>();
        public final Map<String, Adopted> adopted = new LinkedHashMap<>();       // "field[@unit]" -> what changed
        public final java.util.List<String> cleared = new java.util.ArrayList<>(); // fields whose shadow was cleared without adoption
        public final double suspicionS;
        public Rebaseline(String target, long tMs, long g, String attributionBefore, String scopeBefore, double suspicionS) {
            this.target = target; this.tMs = tMs; this.g = g; this.attributionBefore = attributionBefore; this.scopeBefore = scopeBefore; this.suspicionS = suspicionS;
        }
        public static final class Adopted {
            public final Map<Integer, Double> oldOffset = new LinkedHashMap<>(), newOffset = new LinkedHashMap<>(), shift = new LinkedHashMap<>();
            public final Map<Integer, Integer> shadowCount = new LinkedHashMap<>();
            public double phiPeak, phiBefore, phiAfter, meanBin, capacity = Double.NaN;
            public int samples;
        }
    }

    /** Hourly summary of the live baseline's learning updates for one target (SPEC 4.4). */
    public static final class LearnSummary {
        public final String target;
        public final long tMs;
        public final Map<String, Integer> updates = new LinkedHashMap<>();        // field -> updates in the hour
        public final Map<String, Double> maxStep = new LinkedHashMap<>();
        public LearnSummary(String target, long tMs) { this.target = target; this.tMs = tMs; }
    }
}
