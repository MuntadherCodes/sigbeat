package io.sigphi.core.live;

/** Where the core's outputs go (SPEC.md 1.1). Every method has an empty default so a sink implements what it needs. */
public interface VerdictSink {
    default void stop(StopVerdict v) {}
    default void slow(SlowVerdict v) {}
    default void transition(Records.Transition t) {}
    default void interval(Records.IntervalRecord r) {}
    default void rebaseline(Records.Rebaseline r) {}
    default void learn(Records.LearnSummary s) {}
    /** A `sample` at a tick: the target's current levels and states, and the peers of its last complete evaluation. */
    default void sample(String target, long tMs, double phiStop, boolean stopSuspected, double phiStale, boolean staleSuspected,
                        double phiProc, double phiSlow, boolean slowSuspected, String resource, String scope, int peersUsed, int peersExpected) {}
    default void baseline(String target, long tMs, String detector, double level, boolean suspected, boolean transition) {}
}
