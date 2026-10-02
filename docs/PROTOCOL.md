# SIG-φ Evaluation — Pre-registered Experimental Protocol

Version 1.0 · 15 September 2026 · Target venue: Future Generation Computer Systems

This document fixes, before any data are collected, the hypotheses, factors, run matrix, metrics, statistical tests and stopping rules of the SIG-φ evaluation. Everything downstream (fault scripts, orchestration, analysis) is generated from the definitions here; the JSONL schemas that tie the pieces together are in `DATA_FORMATS.md`, and the day-by-day execution plan is in `RUNBOOK.md`.

## 1. Hypotheses

The paper's target result is decomposed into four falsifiable hypotheses. Each names the metric that decides it and the pre-registered decision rule.

H1 (earlier detection). For every resource class r ∈ {cpu, mem, disk, net} and severity s ∈ {low, med, high}, the median detection time T_D of SIG-φ is lower than that of standard φ-accrual at matched mistake rate. Decision: the paired bootstrap 95% CI of the median difference T_D(φ) − T_D(SIG-φ) excludes zero in at least 10 of the 12 (r, s) cells, Holm-corrected, and the mistake-rate-versus-detection-time curve of SIG-φ lies below that of φ over the operating range λ_M ∈ [0, 2 h⁻¹].

H2 (bounded overhead). Extra heartbeat bytes attributable to the signature are ≤ Y % of the baseline gossip payload per node per second, with Y measured, and sender-side CPU for signature collection is < 0.5 % of one core.

H3 (no false-positive penalty). Under healthy load spikes SIG-φ is non-inferior to φ-accrual in mistake rate: the one-sided 95 % upper confidence bound of λ_M(SIG-φ) − λ_M(φ) is below the pre-registered margin Δ = 1 mistake per monitor-hour. A conventional two-sided paired permutation test at α = 0.05 is reported alongside.

H4 (attribution). Among fail-slow episodes that SIG-φ detects, the dominant component of Φ names the injected resource in ≥ 80 % of cases (Wilson 95 % CI lower bound ≥ 0.70).

If H1 holds but H3 fails, the paper's claim is reframed as a trade-off and the curve becomes the primary result; this is decided by the rules above, not after looking at the data.

## 2. Experimental units and design

The experimental unit is an episode: one fault (or control) injected on one target node while every other node monitors it. Within an episode all five detectors observe the identical heartbeat stream at each monitor (shadow mode, §5), so comparisons between detectors are paired at the (episode, monitor) level. This is the single most important design decision: it removes run-to-run variance of the cluster from the between-detector comparison and makes the sensitivity sweeps (window size, fusion weights, thresholds) an offline replay of recorded traces rather than new cluster runs.

Factors of the main matrix:

| Factor | Levels |
| --- | --- |
| Resource | cpu, mem, disk, net |
| Severity | low, med, high (definitions in §4) |
| Detector (within-episode) | timeout, phi-cassandra, phi-normal, phi-oob, iaso, sigphi |
| Repetition | 5 per (resource, severity) cell, target node rotated |

Controls: 10 fail-stop crash episodes (kill -9) and 10 healthy load-spike episodes (workload burst, no fault). Crash episodes verify that all detectors agree on the crash-stop case and give the T_D floor; load spikes measure H3.

Total per campaign: 4 × 3 × 5 + 10 + 10 = 80 episodes. Episode duration is 60 s baseline + 120 s fault + 90 s recovery = 4.5 min, so one campaign is about 6 hours of wall-clock time. Three campaigns are run on different days with different random orderings and seeds; campaign is a blocking factor. The full matrix is therefore 240 episodes, 180 of them faults, giving 15 replicates per cell and 11 monitors per replicate.

Episode order within a campaign is a random permutation (seeded, recorded in the manifest). Target nodes are assigned round-robin over the 12 Cassandra nodes so every node is targeted 20 times per campaign and no cell is confounded with a node.

## 3. Testbed

Fourteen cloud VMs on one private network, sized for modest hardware:

| Role | Count | Size | Notes |
| --- | --- | --- | --- |
| Cassandra node n01–n12 | 12 | 2 vCPU, 4 GB RAM, 40 GB disk | Cassandra 4.1, heap 1 GB, one token range each, RF = 3 |
| Controller c0 | 1 | 2 vCPU, 4 GB | Runs the orchestrator, collects traces, hosts NTP-chrony peer |
| Workload w0 | 1 | 3 vCPU, 4 GB | cassandra-stress background load and spikes |

Cassandra settings fixed across all runs: `phi_convict_threshold: 8` (default), gossip interval 1 s (Cassandra constant), `cross_node_timeout: true`, `hinted_handoff_enabled: false` (so recovery does not create a second load event), `num_tokens: 16`, `SimpleSnitch`, RF = 3, CL = QUORUM for the workload. JVM: G1, `-Xms1G -Xmx1G`. All nodes run chrony against the controller with the controller against public NTP; the orchestrator refuses to start an episode if any node's reported offset exceeds 5 ms, because T_D is computed across clocks.

Background workload: `cassandra-stress mixed ratio(write=1,read=3) duration=... -rate fixed=1500/s` cluster-wide for the entire campaign. This keeps request paths active so IASO-style peer timeouts and the disk fault have something to act on. Spike control: `-rate threads=64` unthrottled for 60 s.

Provisioning is in `infra/` (Terraform for Hetzner Cloud by default; the Ansible playbook is provider-agnostic and works from any inventory of Ubuntu 22.04/24.04 hosts).

## 4. Fault injection

Faults follow the resource taxonomy of Gunawi et al. (FAST 2018): a single resource of a single node is degraded while the node stays up and keeps gossiping. All faults are applied to the Cassandra process only (through its systemd cgroup) where possible, so the injection itself does not disturb the signature collector or the OS. The three severities are chosen so that "low" is below what standard φ can see from timing alone, "high" is within reach of timing-based detection (so the comparison is not trivially won), and "med" is in between. Each is a single, reversible command in `faults/inject.sh`.

| Resource | Mechanism | low | med | high |
| --- | --- | --- | --- | --- |
| cpu | cgroup v2 `cpu.max` quota on `cassandra.service` (2 vCPU host, 200 ms period) | quota `100000 200000` (50 % of the host, i.e. one core) | quota `50000 200000` (25 %) | quota `20000 200000` (10 %) |
| mem | cgroup v2 `memory.high` on `cassandra.service` with a 2 GB swapfile active | memory.high = 90 % of current RSS | 70 % | 50 % |
| disk | `dm-delay` on the device under `/var/lib/cassandra` | 20 ms read/write delay | 100 ms | 500 ms |
| net | `tc qdisc netem` on the internode interface | 100 ms ± 20 ms | 500 ms ± 100 ms, 1 % loss | 2000 ms ± 500 ms, 5 % loss |

Secondary mechanisms from the taxonomy (`stress-ng --cpu` contention, `stress-ng --vm` pressure, `fio` contention) are implemented in the same script under `--mechanism alt` and are run in the optional extension campaign only (§9); they are not part of the main matrix because the time budget is weeks, not months.

Controls: `crash` sends `kill -9` to the Cassandra JVM and restarts it at the end of the fault window; `spike` runs the unthrottled workload burst against the whole cluster and touches no node.

Ground truth is the orchestrator's record of the instant the injection command returned on the target (`t_start`) and the instant the revert command returned (`t_end`), both in the target's chrony-synchronised clock, together with the resource and parameters. Injection commands are idempotent and verified: the script reads back `cpu.max`, `memory.high`, `dmsetup table` or `tc qdisc show` and fails loudly if the state does not match, so a silent no-op cannot produce a "not detected" outcome.

## 5. Detectors under test

All detectors are implemented in `detector/sigphi-core` (pure Java, no dependencies) and driven inside Cassandra by `detector/sigphi-cassandra`. Inside Cassandra each detector receives, at every monitor, the same sequence of (arrival time, heartbeat version, signature) tuples for every target; this is the shadow-mode evaluator. Each detector also exposes a threshold and a `suspect(target)` state, logs every state transition and a 1 Hz sample of its suspicion level to `events.jsonl`, and the raw tuples go to `trace.jsonl` so that every detector can be re-run offline with different parameters. SIG-φ additionally ships as a drop-in `IFailureDetector` that can replace Cassandra's convict decision; the drop-in is used in the validation run (§9) and not in the main matrix, where convictions must not perturb the cluster.

| Key | Detector | Signal | Suspicion | Default threshold | Sweep grid (replay) |
| --- | --- | --- | --- | --- | --- |
| timeout | fixed-timeout heartbeat | time since last heartbeat | binary | 5 s | 2, 3, 5, 8, 10, 15, 20 s |
| phi-cassandra | Cassandra's φ (exponential inter-arrival model, window 1000, PHI_FACTOR 1/ln 10) | inter-arrival | φ | 8 | 1..16 step 0.5 |
| phi-normal | Hayashibara φ (normal model, window 1000, min σ 100 ms), as in Akka / reference library | inter-arrival | φ | 8 | 1..16 step 0.5 |
| phi-oob | phi-cassandra OR out-of-band metric threshold, metrics scraped over HTTP every 5 s | inter-arrival + scraped metrics | φ, plus binary metric flag | φ ≥ 8 or any metric over static threshold (cpu PSI ≥ 50 %, mem PSI ≥ 30 %, disk latency ≥ 100 ms, net retransmits ≥ 5 /s) | metric thresholds scaled ×0.5..×2 |
| iaso | IASO-style peer-timeout score: 1 Hz ECHO probe per peer, timeout ratio over a 10 s window, culprit if a majority of peers agree | RPC timeouts | ratio ∈ [0, 1] | ratio ≥ 0.5, deadline 100 ms | ratio 0.1..0.9, deadline 50..500 ms |
| sigphi | SIG-φ (this paper) | inter-arrival + in-heartbeat signature | Φ (fused), vector kept | Φ ≥ 8 | 1..16 step 0.5 × fusion ∈ {max, wsum, fisher} × window ∈ {50, 100, 200, 500} × τ_stale ∈ {1, 3, 10 s} × γ_contradict ∈ {0, 0.5, 1} |

SIG-φ specifics (the reference for both the Java and Python implementations, which must agree bit-for-bit on the synthetic trace in `analysis/tests`):

Signature fields collected once per second on the sender from `/proc`: `cpu_psi` (PSI cpu some avg10, %), `cpu_rq` (runnable tasks per core ×10), `cpu_steal` (%), `mem_psi` (PSI memory some avg10, %), `mem_swap` (swap-in rate, log-encoded), `disk_lat` (weighted I/O time per completed I/O, ms), `disk_qd` (in-flight I/Os ×10), `net_drop` (rx+tx drops/s, log-encoded), `net_rtx` (TCP retransmits/s, log-encoded). Each field carries its own age in 100 ms units, and the whole signature carries a 64-bit collection timestamp. Wire format is a 28-byte packed struct, base64-encoded to 40 characters and carried in gossip `ApplicationState.X1` (`ALGORITHM.md` §1).

Per-field accrual: a sliding window of N = 200 samples, updated only while the target is trusted (so a fault does not train the model on itself). φ_f = −log10(1 − F(x)) where F is the normal CDF fitted to the window after a per-field transform: identity for percentages and rq, log1p for latency, queue depth and rates. A per-field σ floor (e.g. 1 % for PSI, 1 ms for latency) prevents infinite φ on constant signals. Resource component φ_r = max over the resource's fields of the staleness-discounted φ_f.

Staleness-aware corroboration: age_f = signature age at collection + (monitor now − signature timestamp). Discount w_f = exp(−age_f / τ) with τ = 3 s; fields older than 10 s are treated as absent. A separate component φ_stale is the accrual of the signature age itself (a node that cannot collect or ship its own signature on time is evidence). Contradiction rule: if φ_time ≥ 3 while every fresh resource component is below 1, the fused score receives an additional γ · φ_time (γ = 0.5) — timing drift that the node's own report does not explain is evidence in its own right.

Fusion (Φ): `max` (default) = max over components; `wsum` = Σ w_i φ_i with default weights time 0.4, cpu/mem/disk/net 0.125 each, stale 0.1; `fisher` = −log10 P(χ²_{2k} ≥ −2 Σ ln p_i) over the k available components with p_i = 10^(−φ_i), i.e. Fisher's combined-probability statistic expressed on the φ scale, which keeps the accrual meaning "−log10 of a probability under the healthy hypothesis". Attribution = argmax over {cpu, mem, disk, net} of φ_r, reported only when Φ ≥ threshold and the margin to the runner-up is ≥ 1.0; otherwise "unattributed" (counts as incorrect in H4).

Thresholds are compared on the same φ scale where possible, but the only fair comparison is at matched mistake rate, which is why the primary figure is the curve, not the point at threshold 8.

## 6. Metrics (Chen, Toueg & Aguilera 2002, adapted)

Let a monitor m observe a target t. The detector output is a binary state S (suspect) / T (trust) plus a real-valued suspicion level, sampled at 1 Hz and logged at every transition.

Detection time T_D. For a fault episode with injection instant t_start, T_D(m) = time of the first T→S transition at m after t_start, minus t_start. If no transition occurs within the fault window (120 s), the observation is right-censored at 120 s; censored observations are kept, counted, and handled by Kaplan–Meier when medians are estimated. The episode-level T_D is the median over the 11 monitors; the first-monitor time is reported as a secondary statistic because it is what a membership protocol would act on.

Mistake rate λ_M. A mistake is a T→S transition at m for a target that is healthy at that instant. Healthy time excludes, for the target, the fault window plus a 30 s grace after revert, and for every node the 30 s after a crash restart. λ_M = mistakes / healthy monitor-hours, reported per detector and separately for baseline periods, load-spike windows, and fault windows of other targets (the last catches cross-talk, e.g. a disk fault on n03 causing suspicion of n07).

Mistake duration T_M and recurrence T_MR. T_M = mean duration of S periods that are mistakes; T_MR = mean time between consecutive mistakes for the same (m, t).

Query accuracy probability P_A. Fraction of 1 Hz samples during healthy time in which the state is T; equals 1 − E[T_M]/E[T_MR] in the steady state, and is computed directly from samples.

Attribution accuracy. Over detected fail-slow episodes, the fraction where SIG-φ's attribution at the first T→S transition matches the injected resource; also reported at the instant of maximum Φ within the fault window, and as a confusion matrix.

Overhead. (a) Heartbeat bytes: signature length in bytes per gossip round and, empirically, internode bytes/s on port 7000 on an idle cluster with the signature enabled versus disabled (60 s windows, 5 repeats, `nstat`/`ss` counters). (b) Sender CPU: CPU time of the signature-collector thread per second via `ThreadMXBean`. (c) Monitor compute: nanoseconds per `interpret()` call per detector, p50 and p99.

Curves. For each detector, the threshold sweep in §5 is replayed against the recorded traces; each threshold yields one (λ_M during healthy time, median T_D over fault episodes) point. The curve is plotted with λ_M on the x-axis (log scale) and T_D on the y-axis; a detector dominates where its curve is lower. Sensitivity of SIG-φ to window size, fusion and τ is a family of such curves.

## 7. Statistical analysis (pre-registered)

Resampling unit: episode. Monitors within an episode are not independent and are never treated as replicates for confidence intervals; they are summarised per episode first.

H1: per cell, median T_D with 95 % BCa bootstrap CI (10 000 resamples over episodes, stratified by campaign). Paired difference φ − SIG-φ per episode, bootstrap CI of the median difference; Wilcoxon signed-rank p-values reported and Holm-corrected across the 12 cells. Censoring: if any cell has more than 20 % censored episodes for a detector, the median is replaced by the Kaplan–Meier median and the cell is flagged.

H2: descriptive; the bound Y is the 95th percentile of the ratio signature bytes / total gossip bytes per node per second over the campaign.

H3: for each load-spike episode and each monitor–target pair, count mistakes; sum over the episode to get one paired observation (SIG-φ, φ). Non-inferiority: one-sided 95 % upper bound of the mean paired difference (bootstrap) compared with Δ = 1 mistake per monitor-hour expressed in the same units. Secondary: exact paired permutation test, 20 000 permutations. Also report P_A during spikes for all detectors.

H4: proportion with Wilson 95 % CI; confusion matrix; the "unattributed" outcome counts as incorrect.

Everything is computed by `analysis/run_analysis.py` from the JSONL files with no manual step; the script writes `results/RESULTS.md` from the template `analysis/results_template.md`, replacing X, Y and Z.

## 8. Validity threats and how the design addresses them

Clock skew across monitors: chrony with a 5 ms gate before every episode; T_D is dominated by seconds, so 5 ms is negligible.

Self-training on a fault: window updates are frozen while the target is suspected by that detector, for all detectors alike.

Timing-only detectors advantaged by network faults: expected and reported per resource; the paper's claim is "across all resource classes", so net is a cell like any other, and attribution still distinguishes net from cpu.

Contamination between episodes: 90 s recovery, verified reverts, and the orchestrator waits until every monitor trusts every node and the target's signature is back to baseline (all φ_r < 1) before starting the next episode; if that takes more than 5 min the episode is aborted, logged and re-scheduled at the end of the campaign.

Selective reporting: thresholds, grids, tests and margins are fixed here; the analysis script is committed before the first campaign; the manifest records the git hash of the code that produced every trace.

Simulation instead of system: not applicable; all traces come from real Cassandra gossip on real VMs. The replay is a re-computation, not a simulation, and its fidelity is verified by comparing the online events with the replayed events on the same trace (must agree in ≥ 99 % of state samples; any discrepancy is a bug to fix before results are used).

## 9. Campaign schedule and stopping rules

Week 1: provision, deploy, smoke test (one episode per resource at high severity), verify online/replay agreement and clock gate. Week 2: campaigns 1–3 of the main matrix, one per day, with the overhead measurements on the idle cluster between them. Week 3: analysis, figures, and the validation run — SIG-φ as the actual convict decision (drop-in mode) with one episode per cell to show the drop-in behaves as the shadow predicts. Optional week 4: the extension campaign with the alternative mechanisms.

Stopping rules. A campaign is valid only if ≥ 90 % of its episodes complete (verified inject and revert, no orchestrator error, no node restart outside crash episodes); otherwise it is repeated. The matrix is complete when three valid campaigns exist. No results are examined against the hypotheses until three valid campaigns exist; smoke-test data are used only to check the pipeline.

## 10. Quantified claims template

The sentence in the paper is filled by the analysis script:

"SIG-φ detects fail-slow faults X s earlier than φ-accrual (median over resource classes and severities; per-cell range X_min–X_max s) with ≤ Y % extra heartbeat bytes and no statistically significant increase in mistake rate under load spikes (paired difference D mistakes per monitor-hour, one-sided 95 % bound U < Δ = 1), plus correct resource attribution in Z % of injected cases (Wilson 95 % CI [Z_lo, Z_hi])."

## 11. Pre-registered amendments

Amendments are dated and appended here before the data they concern are collected; the rules above are not edited.

### A1 — 15 September 2026, before campaign 1: peer-relative SIG-φ and a single-node load-spike control

Motivation. The per-node baselines of §5 cannot distinguish a node whose resource signals rise because it is degraded from a node whose signals rise because the whole cluster is loaded. H3 is therefore at risk under cluster-wide spikes. The differential-observability view suggests the fix: suspect a node on resource r only to the extent that its component exceeds what its peers report at the same time.

Change 1 (detector configuration). A second SIG-φ configuration, `sigphi-rel` (ALGORITHM.md §4.5), is added to the detector set. It differs from `sigphi` only in subtracting, per resource, the median of the peers' base components as seen by the same monitor (minimum 3 peers, entries older than 5 s ignored). It is evaluated in shadow mode on the same traces and enters every table and curve alongside `sigphi`. Both configurations are evaluated against H1–H4. The paper's default is chosen by one pre-registered rule: for each configuration, take its threshold-sweep curve of median fail-slow T_D against λ_M, where λ_M for this rule is measured over the *union* of the two spike-control windows only (the false-positive exposure that motivates the variant); interpolate both curves' lower envelopes on a common λ_M grid over [0, 2 h⁻¹] (including λ_M = 0, i.e. the best T_D achievable with no spike mistakes); `sigphi-rel` becomes the default if its T_D is lower at every grid point where both curves are defined, otherwise `sigphi` stays the default (ties and non-evaluable cases resolve to `sigphi`). The comparison is between the two SIG-φ configurations directly and does not involve the baselines. The other configuration is reported as an ablation in every table. Holm correction in H1 now spans 24 cells (12 per configuration). The drop-in (convict-mode) validation run of §9 uses whichever configuration becomes the default.

Change 2 (control). Five `spike-single` episodes per campaign are added to the ten cluster-wide `spike` episodes: the workload node drives the 60 s unthrottled burst through a single coordinator node (the episode's target, rotated round-robin like fault targets) instead of all twelve. No fault is injected; the target is healthy throughout. H3 is evaluated separately on the two spike kinds and reported as two rows; the pre-registered non-inferiority margin Δ = 1 mistake per monitor-hour applies to each. The expected pattern, stated in advance: `sigphi-rel` has fewer mistakes than `sigphi` on cluster-wide spikes and no fewer on single-node spikes; a configuration that fails H3 on single-node spikes is reported as such, since that case marks the boundary of resource-signal detection rather than a defect of the detector.

Change 3 (accounting). Per campaign: 60 fault + 10 crash + 10 spike + 5 spike-single = 85 episodes, ≈ 6.4 h. Validity threshold stays at 90 % ok (≥ 77). Metric definitions in §6 treat `spike-single` windows exactly as `spike` windows (healthy time, mistakes counted), with the additional bookkeeping of which node was the coordinator so that mistakes on the coordinator and on the other nodes can be separated in the appendix.

Nothing else in §1–§10 changes. Implementation: detector/sigphi-core `SigPhiRel`, analysis/detectors.py `SigPhiRel`, orchestration/matrix.yaml `spike_single`, workload.sh `spike-single <coordinator>`; equivalence of the two replayers is enforced for the new configuration by the same test as for `sigphi`.
