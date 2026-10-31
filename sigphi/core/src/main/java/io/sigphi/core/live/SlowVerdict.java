package io.sigphi.core.live;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Φ_slow after a capacity evaluation of a target (SPEC.md 5.2, 5.3): the fused level, the state, the named
 * resource and scope, the per-field components, φ_stale and φ_proc (carried whether or not they are components),
 * and the capacity estimates. {@code partial} marks the early evaluation of the peer-free fields of an interval
 * still waiting for its peers (SPEC 1.5 phase 3); the complete evaluation of the same interval follows. It has no
 * member a convict path could consume: no isAlive, no listener hook.
 */
public final class SlowVerdict {
    public static final class Component {
        public final String field, unit;
        public final double phi, k, excess;          // excess = phi - k
        public final boolean suspected, inSlowSet;
        public final double peakExcess;              // since the target's suspicion onset (attribution)
        public final boolean alarmAtOnset;
        Component(String field, String unit, double phi, double k, boolean suspected, boolean inSlowSet, double peakExcess, boolean alarmAtOnset) {
            this.field = field; this.unit = unit; this.phi = phi; this.k = k; this.excess = phi - k; this.suspected = suspected;
            this.inSlowSet = inSlowSet; this.peakExcess = peakExcess; this.alarmAtOnset = alarmAtOnset;
        }
    }

    public final String target;
    public final long tMs, g;
    public final double phiSlow;
    public final boolean suspected;
    public final String resource;                    // cpu | memory | disk | network | unattributed | null (trusted)
    public final String scope;                       // node | link | unknown | null
    public final Map<String, Component> components = new LinkedHashMap<>();
    public final Map<String, Double> resourceComponents = new LinkedHashMap<>();
    public final double phiStale, phiProc;
    public final boolean staleSuspected;
    public final Map<String, Double> capacity = new LinkedHashMap<>();   // field -> exp(-e) for per-unit fields
    public final int peersUsed, peersExpected;
    public final boolean partial;

    SlowVerdict(String target, long tMs, long g, double phiSlow, boolean suspected, String resource, String scope,
                double phiStale, boolean staleSuspected, double phiProc, int peersUsed, int peersExpected, boolean partial) {
        this.target = target; this.tMs = tMs; this.g = g; this.phiSlow = phiSlow; this.suspected = suspected;
        this.resource = resource; this.scope = scope; this.phiStale = phiStale; this.staleSuspected = staleSuspected;
        this.phiProc = phiProc; this.peersUsed = peersUsed; this.peersExpected = peersExpected; this.partial = partial;
    }

    void add(Component c) { components.put(c.unit.equals(target) ? c.field : c.field + "@" + c.unit, c); }

    @Override public String toString() {
        return "SlowVerdict{" + target + " g=" + g + " phi=" + String.format("%.3f", phiSlow) + (suspected ? " S " + resource + "/" + scope : " T") + (partial ? " partial" : "") + "}";
    }
}
