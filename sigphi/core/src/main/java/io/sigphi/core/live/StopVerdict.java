package io.sigphi.core.live;

/**
 * Φ_stop at an interpret instant: the only verdict a convict path may consume (SPEC.md 5.4). {@code phi} is in
 * Cassandra's scaled units (PHI_FACTOR × t / mean, comparable with phi_convict_threshold); {@code suspected} is
 * the strict inequality {@code phi > threshold}; {@code pauseGuard} says the local-pause guard skipped the
 * interpretation (then {@code suspected} is false and {@code phi} is the last reported value).
 */
public final class StopVerdict {
    public final String target;
    public final long tMs;
    public final double phi;
    public final boolean suspected;
    public final boolean pauseGuard;

    StopVerdict(String target, long tMs, double phi, boolean suspected, boolean pauseGuard) {
        this.target = target; this.tMs = tMs; this.phi = phi; this.suspected = suspected; this.pauseGuard = pauseGuard;
    }

    @Override public String toString() { return "StopVerdict{" + target + " t=" + tMs + " phi=" + phi + (suspected ? " S" : " T") + (pauseGuard ? " pause" : "") + "}"; }
}
