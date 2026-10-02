# SIG-φ evaluation package

Everything needed to run the experiment of *SIG-φ: A Signature-Enriched Accrual Failure Detector for
Fail-Slow Fault Detection in Distributed Systems* (FGCS submission): a pre-registered protocol, the
detector and four baselines inside Apache Cassandra 4.1, a 14-VM testbed, fault injection, campaign
orchestration, and the analysis that fills the paper's quantified claim.

```
docs/        PROTOCOL.md (pre-registered design, metrics, statistics, decision rules)
             ALGORITHM.md (normative detector spec shared by Java and Python)
             DATA_FORMATS.md (JSONL schemas), RUNBOOK.md (week-by-week execution)
             DIGITALOCEAN_GUIDE.md (step-by-step on DigitalOcean), CLAUDE_CODE_GUIDE.md (supervising with Claude Code)
detector/    sigphi-core (Java, no deps: detectors + replayer), sigphi-cassandra (Java agent for Cassandra 4.1)
infra/       terraform-digitalocean (default), terraform (Hetzner, AWS sketch), ansible (provisioning, collect, reset), ssh-config.sh
faults/      inject.sh / revert.sh / status.sh / measure_port7000.sh (run on the nodes)
orchestration/ run_campaign.py + matrix.yaml (runs on the controller)
analysis/    Python: replay, metrics, statistics, sweeps, plots, run_analysis.py, synthetic campaign, tests
results/     campaigns land here (empty in the repository)
CLAUDE.md, .claude/   context, permissions and slash commands for Claude Code (see docs/CLAUDE_CODE_GUIDE.md)
```

Start with `docs/DIGITALOCEAN_GUIDE.md` (or `docs/RUNBOOK.md` for the provider-independent plan). The design decisions that matter most:

* **Shadow mode, paired comparison.** All six detectors (timeout, Cassandra φ, Akka φ, φ+out-of-band metrics,
  IASO-style, SIG-φ) observe the *same* gossip heartbeat stream at every monitor, so every comparison is
  paired at the (episode, monitor) level and the raw trace can be replayed offline for every parameter
  sweep. Cassandra keeps convicting with its own φ during the main matrix; the drop-in convict mode is a
  separate validation run.
* **Two implementations, one spec.** `docs/ALGORITHM.md` is normative; the Java core (online) and the Python
  replayer (analysis) are tested to agree on the synthetic campaign (identical transitions, levels within
  1e-6). Any change goes into the spec first, then both implementations, then the tests.
* **Pre-registration.** Hypotheses H1–H4, the run matrix, thresholds, sweep grids, tests and margins are
  fixed in `docs/PROTOCOL.md` before the first campaign; `run_analysis.py` applies the decision rules
  mechanically and writes `RESULTS.md` including the paper's X/Y/Z sentence.

Status of verification in this package (no cluster has been touched yet): Java self-test and JUnit,
Python test suite (43 tests) and the Java↔Python equivalence test pass; the orchestrator's dry-run test and
the fault scripts' DRYRUN mode pass; the Cassandra module compiles against 4.1 API stubs and was run
offline against a fake gossip view. The first real-cluster run is the week-1 smoke test in the runbook.
