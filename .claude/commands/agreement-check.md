Verify that the online detectors and the offline replay agree on campaign $ARGUMENTS (PROTOCOL §8: ≥ 99 % of state samples must match, otherwise there is a bug to fix before any result is used).

1. Ensure `results/$ARGUMENTS/nodes/*/trace.jsonl` and `events.jsonl` exist locally (see /collect-and-analyze).
2. `cd analysis && python3 replay.py --campaign ../results/$ARGUMENTS --out ../results/$ARGUMENTS-replay --jobs 4`
3. Optionally also the Java replayer: `java -jar ../detector/sigphi-core/target/sigphi-core-1.0.0.jar replay --campaign ../results/$ARGUMENTS --out ../results/$ARGUMENTS-replay-java`, then compare Java vs Python transitions the way `analysis/tests/test_replay_equivalence.py` does.
4. Compare online `events.jsonl` with the replayed one per monitor: join `sample` lines on (t, target, detector) and count agreement of `suspect`; list the (monitor, detector) pairs below 99 % and show three example disagreements with their levels. The `metrics.py` module has an agreement helper — use it if it fits, otherwise write a short python snippet.
5. Explain likely causes for disagreement (poll quantisation of arrivals at 25 ms, samples emitted while the online tick lagged, missed side inputs) and whether they are benign (< 1 %) or a bug.
