package io.sigphi.core;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * One detector instance monitors ONE target from ONE monitor (ALGORITHM.md §0).
 * <p>
 * {@link #onArrival(long, String)} feeds a heartbeat (with optional signature) and re-evaluates;
 * {@link #evaluate(long)} re-evaluates at a tick. Both return a {@link Transition} when the binary
 * state changed, else null. {@link #level()} / {@link #state()} / {@link #extra()} expose the last
 * evaluation. Not thread-safe; the caller serialises access per (monitor, target).
 */
public abstract class Detector {
    public static final String T = "T";
    public static final String S = "S";

    /** Result of a state change. */
    public static final class Transition {
        public final String from;
        public final String to;
        public final double level;
        public final double threshold;
        public final Map<String, Object> extra;

        Transition(String from, String to, double level, double threshold, Map<String, Object> extra) {
            this.from = from; this.to = to; this.level = level; this.threshold = threshold; this.extra = extra;
        }
    }

    protected final double threshold;
    protected String state = T;
    protected double level = 0.0;
    /** ms timestamp of the last heartbeat arrival; Long.MIN_VALUE before the first. */
    protected long tLast = Long.MIN_VALUE;
    protected Map<String, Object> lastExtra = new LinkedHashMap<>();

    protected Detector(double threshold) { this.threshold = threshold; }

    /** Detector key as used in events.jsonl. */
    public abstract String key();

    protected abstract void arrive(long t, String sig, String prevState);

    /** Compute the level at t; extra output fields go into {@code extra}. */
    protected abstract double computeLevel(long t, Map<String, Object> extra);

    protected boolean suspect(double level, Map<String, Object> extra) {
        return level >= threshold;
    }

    /** Feed a heartbeat arrival and re-evaluate. SIG-φ overrides this for post-state learning. */
    public Transition onArrival(long t, String sig) {
        String prev = state;
        arrive(t, sig, prev);
        return evaluate(t);
    }

    public final Transition evaluate(long t) {
        Map<String, Object> extra = new LinkedHashMap<>();
        double lv = computeLevel(t, extra);
        level = lv;
        String ns = suspect(lv, extra) ? S : T;
        Transition tr = null;
        if (!ns.equals(state)) tr = new Transition(state, ns, lv, threshold, extra);
        state = ns;
        lastExtra = extra;
        return tr;
    }

    /** Side input for phi-oob: an out-of-band metric scrape of the target. */
    public void onScrape(long t, boolean ok, Map<String, Double> metrics) {}

    /** Side input for iaso: outcome of an ECHO probe sent to the target. */
    public void onProbe(long t, boolean timeout) {}

    public final double level() { return level; }
    public final String state() { return state; }
    public final boolean isSuspected() { return S.equals(state); }
    public final double threshold() { return threshold; }
    public final long tLast() { return tLast; }
    public final Map<String, Object> extra() { return lastExtra; }
}
