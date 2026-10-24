# Amendment A10: redesign after the kill test, and the confirmatory test

**Amendment A10, committed 12 October 2026 (from draft v3.2 with citation corrections; see the commit message).** Changes since earlier drafts:

- **v2** added local Claude's check of v1 against the repository and the user's three decisions of 12 October: no knee rule; the mean of the peers as the peer reference; no disk-contention hypothesis.
- **v3** adds EXPLORE-06, the power calculations (runs 27–29) and the user's decision of 12 October: CPU is reported but not tested, and the test is sized for the network and disk-delay hypotheses.
- **v3.1** corrects three statements and two wordings that local Claude found when checking v3 before commit.
- **v3.2** lists two more changed `PREREG.md` lines (213 and 214), found in the same check, and states amendment A5's rule explicitly.

After review, this goes into the repository next to `PREREG.md`, with a dated pointer from `PREREG.md`, before anything is provisioned. Once committed, any change is a dated deviation, as in the kill test. Every change from `PREREG.md` (as amended by A2–A9) is listed in section 2 and in the exceptions in section 4. Anything not listed there follows `PREREG.md`, which local Claude quotes verbatim at commit.

## Summary

The kill test's verdict (8 October) and fault checks (9 October) stopped CPU for redesign, dropped memory and disk, and kept the network. Exploratory analysis of the archived data (EXPLORE-01 to -06, 10–12 October) suggested why the curves failed and what might fix it. Those ideas were chosen on days the verdict had already seen, so they are hypotheses, not results. This amendment fixes them in advance and tests them on new data in one confirmatory test on fresh droplets.

- **Primary hypothesis:** network, through retransmits (F11) and link retransmits (LINKR).
- **Secondary hypothesis:** disk delay, through peer-relative latency per I/O on the data device (F7-rel).
- **CPU is reported, not tested.**
  - No design of up to 6 training days and 8 test days gives F3-rel's bias check the power to pass a perfectly stable field with probability 0.9; the best is 0.81 (run 29).
  - The limit is the high-load bins, above all the 90% bin, which has few rows (317 per node per day) and high noise. Bins up to 50% pass with probability at least 0.995.
  - F3-rel is still computed and judged on every check, and reported. A labelled exploratory analysis below 50% load informs the campaigns, which run each node below 20% of capacity.
- **No claims:**
  - Memory.
  - Disk contention. In the kill test, fio's extra I/O on vda matched its configured rate, and the latency per I/O of Cassandra's own disk traffic (loop0) did not rise (EXPLORE-06).

  CPU, memory and contention faults are still injected, and their attribution is scored.
- **Testbed:**
  - One arm of six dedicated-vCPU Cassandra nodes, RF 3.
  - A 48-hour burn-in, then 3 training days, 4 test days and a fault day.
  - 11 droplet days, about $134 ($149 if the load generator must be resized).
- **Decision rules:** the kill test's checks and lines, with these declared changes:
  - The detection line moves from 2 to 10 minutes. The synthetic detection window moves from 600 to 1,200 s, which also doubles the run of intervals required after each onset.
  - With no confirmation day, a conditional result means not confirmed.
  - Training and test days are fixed in advance at 3 and 4, from the power calculation, instead of being set by the sample-size rule.
  - Episodes are gated on the target node's own CUSUMs.
  - Real faults, disk delay included, are judged at 60% and 85% load, with two nodes pooled at each. Real-fault T_D is censored at 15 minutes.
  - Attribution is scored by an operationalized version of the proposal's rule.
  - As in the frozen model, no knee rule is used.

The kill test's verdict stands as pre-registered. Nothing here re-judges it.

## 1. What was known when this was written

Everything below was decided after seeing:

- all of the kill test's data, its verdict and its fault checks;
- the exploration reports EXPLORE-01 to -06;
- local Claude's check of v1;
- the power calculations.

That is why it must be tested on new data. The findings that shaped it:

- **Verdict, days 4–7** (`kt verdict`, commit `67e74f9`; model frozen at `65c5f51`, code `504a7b2`):
  - Kill on both arms: F2, F3, F5, F7 and LINK.
  - Go on both arms: F4.
  - F11: conditional on both arms.
  - LINKR: go on the shared arm, conditional on the dedicated arm.
  - F10: undecided (constant zero).
  - The frozen model used no knee for F3 or F7: none passed day 3's check.
- **Real faults, day 8** (`ba1ee9c`):
  - Go: F3 for CPU co-tenants (dedicated arm); F7 for dm-delay; F11 and LINK for the network fault.
  - Kill: F5 for the memory hog; F7 for fio contention.
  - LINKR had no real-fault check.
- **Burn-in** (EXPLORE-02, model A: trained on days 3–4, tested on days 5–7):
  - F2 moves from kill to conditional; F5 from kill to go.
  - F11 and LINKR become go on the dedicated arm.
  - F3 is still killed by false alarms.
- **Peer-relative F3** (EXPLORE-04, dedicated arm, model A; `explore/tables/q4_peer_dedicated.json`). It was computed with the mean of two peers and no knee.

  | Check | Status | Numbers |
  | --- | --- | --- |
  | Bias | Between | Largest pooled bias 0.25Δ₀; largest single node 0.64Δ₀ (d03, bins 9–10); no cell killed; operating-characteristic pass probability 0.0 |
  | Noise | Go | Ratio 0.997 |
  | False alarms | Between | The rate-ratio half passes (159 against 61 excursions; upper bound 1.07, line 2.08). The implied-rate half fails: 14.3× the per-CUSUM budget at the frozen threshold (d01 2.5, d02 0.07, d03 40.2). At the kill-line threshold 0.45, so not killed |
  | Detection | Kill under the 2-minute line | Median T_D 570 s at a 25% loss (47% censored at the 600-s window); 150 s at 50%; no median at 10% (87% censored) |
  | Coverage | Fine | 0.999 |
  | Real faults | Not computed | EXPLORE-04 graded CPU episodes on the non-peer F3 only |

  On the shared arm, the false-alarm factor at the kill-line threshold was 209, because the shared nodes drift individually.
- **Power of the bias check** (runs 27 and 29, `explore/tables/q6_power*.csv`). This is the probability that a perfectly stable field passes, computed with the sample-size rule's own simulation (`oc.bias_pass_prob`), six nodes, amendment A5's per-node rule, and the dedicated arm's measured noise under model A.
  - **F3-rel:**

    | Training days | 3 test days | 4 test days | 6 test days | 8 test days |
    | --- | --- | --- | --- | --- |
    | 2 | 0.000 | 0.006 | 0.024 | 0.038 |
    | 4 | 0.069 | 0.182 | 0.382 | 0.540 |
    | 6 | 0.178 | 0.388 | 0.672 | 0.810 |

    It never reaches 0.9. The limiting bin is 90% load (317 rows per node per day, SD 0.37), followed by 80%, 95% and 70%. Bins up to 50% pass with probability at least 0.995.
  - **F7-rel:** 0.954 with 3 training days and 4 test days; 0.958 with 4 + 3; 0.894 with 3 + 3; 0.916 with 2 + 7. Its inputs include d01's centring artefact, so these are probably on the low side.
  - EXPLORE-04's "0.0" is the same quantity estimated by bootstrap. That was for 3 nodes, 2 training days and k = 3; the parametric simulation gives 0.004 there.
- **Fitting defect:** the centring step in the curve fit (EXPLORE-03/-04).
  - It affects the frozen model's shared F7 (n03), shared LINK (n01>n03 and n02>n03) and dedicated LINK.
  - In model A it also affects several LINK units and d01's F7.
  - It does not affect F2 or F3.
- **Disk contention** (EXPLORE-05; EXPLORE-06, run 28).
  - The rise in vda's I/O rate minus loop0's matched fio's configured rate (0.989–1.001×) in all 8 episodes. vda's extra I/O was fio's.
  - vda's raw latency per I/O fell in every episode (for example from 0.79 to 0.29 ms on d02 at 30% load). Raw D7's "rise" in the four dedicated contention episodes (shifts of 3.8–5.7Δ₀, one-sided lower bounds of 3.5–4.9Δ₀) was a load-axis effect: fio's I/O moved D7's load to where the curve predicts lower latency.
  - loop0 carries only Cassandra's I/O through dm-0.
    - Its latency per I/O moved by −0.31 to +0.04 ms, and graded kill in every episode as EXPLORE-05's D5.
    - Its I/O rate fell 3–41% in 7 of 8 episodes and rose 6% in the eighth; why was not examined.
  - In the contention episodes where the node slowed, its local read latency rose 8% and 15% on the dedicated arm and 49% and 75% on the shared arm. The path of that slowdown is not established.
- **Disk delay:** F7 responds to dm-delay (day 8, both arms).
- **Memory** (EXPLORE-05; day-8 side check):
  - No candidate is both stable and responsive.
  - Disk candidates reach go in three of the four dedicated memory episodes where the node slowed.
  - At 85% load the hog moves F3 by 2.00Δ₀ on the dedicated arm and 2.66Δ₀ on the shared arm.

## 2. Changes from the kill test

| # | Item | Kill test | Confirmatory test | Why |
| --- | --- | --- | --- | --- |
| 1 | Nodes | Two arms of three: shared (s-2vcpu-4gb) and dedicated (c2-2vcpu-4gb) | One arm of six dedicated c2-2vcpu-4gb | Shared nodes drift individually, and peer comparison cannot remove that (EXPLORE-04). With six nodes and RF 3, peers hold different data, as in a real cluster |
| 2 | Data | 2.5 million 1 KB partitions; every node holds all of them | 5 million; each node holds half, still about 2.75 GB | Keeps the data per node, the page-cache ratio and the compaction cycle |
| 3 | Start | Major compaction and 2 h of settling, then training | No major compaction; a 48-h burn-in before training; a larger data device (25 GiB loop file) | The curves were trained while the disks refilled (EXPLORE-01). A burn-in moved F2 from kill to conditional and F5 from kill to go (EXPLORE-02) |
| 4 | Training and test days | 2 training days; k = 4 test days from the sample-size rule | 3 training days and 4 test days, fixed in advance | F7-rel's bias check then passes a stable field with probability 0.954 (run 29), in fewer days than any design with 2 training days: 2 + 7 days gives 0.916 |
| 5 | CPU | F2 and F3 judged; CPU stopped | F3-rel reported, not tested; a labelled exploratory analysis below 50% load | No affordable design gives F3-rel's bias check power (runs 27, 29) |
| 6 | Field definitions | A primary plus up to three alternatives, chosen on day 3 | Fixed here (section 3), with no choice step | No forking paths on the new data |
| 7 | Peer comparison | A pre-registered alternative (amendment A1), mean of the other nodes' residuals | The same code, used for F2, F3, F7 and D7, now with at least 3 of the 5 peers | Removes drift that all nodes share; brought F3's false alarms below the kill line (EXPLORE-04) |
| 8 | Curve fit | Centring step solves an ill-conditioned system | Fixed (section 8) | Caused the shared-F7 and LINK artefacts (EXPLORE-03/-04) |
| 9 | LINK (link RTT) | In Φ_slow | Reported only | Killed on both arms and still biased after the burn-in (EXPLORE-02) |
| 10 | Disk fields | F7 on dm-0 | F7-rel; plus D7-rel on loop0 (F7's pre-registered "slave" alternative), descriptive | loop0 carries only Cassandra's I/O; raw vda counters include fio's |
| 11 | Disk contention | Judged on F7 (kill on both arms) | A descriptive control; no hypothesis | Cassandra's own latency per I/O did not rise under contention (EXPLORE-06) |
| 12 | Knee rule | s* chosen on day 3; none passed, so none was used | Not used for decisions; the plan's knee variant is reported only | Keeps the test on what was explored; no choice left to make |
| 13 | Detection line | 2 min, 600-s synthetic window (`checks.py:786`), 60 contiguous intervals required after an onset (PREREG:188–192) | 10 min for every field; 1,200-s window, so 120 contiguous intervals are required and fewer onsets qualify | Section 5. A 600-s window would censor at the line itself |
| 14 | Conditional results | Re-judged on a confirmation day, where failing go with enough power kills (none was left with k = 4) | No confirmation day: a result between the lines is conditional, which means not confirmed | All test days are pooled from the start |
| 15 | Episode gate | Every φ below 1 (35 of 36 day-8 gates timed out) | The target node's CUSUMs below 1 | Dozens of CUSUMs on six nodes will rarely all be below 1 |
| 16 | Real-fault loads and pooling | Two nodes pooled at 60%, one node at 85% (PREREG:209). Single-level faults (large CPU co-tenant, disk delay) judged at 60% alone (PREREG:213) | Every judged fault, disk delay included, at 60% and 85% with two nodes pooled at each. Only the large CPU co-tenant stays single-level at 60%, reported only | Equal evidence at both loads. Disk delay is now a hypothesis, and the go line needs both loads |
| 17 | Fault sizes | A share of device capacity | Disk contention sized by its measured effect on local read latency; disk-delay and memory checks counted only where the node measurably slowed (ungated results also reported) | fio at 25% of IOPS slowed the node in only half its episodes (EXPLORE-05) |
| 18 | Fault windows and T_D censoring | 5-min fault window; real-fault T_D censored at 300 s (PREREG:214) | 15-min fault window; real-fault T_D censored at 15 min | So that detection times up to the 10-minute line can be observed |
| 19 | Attribution | Logged as a preview | An operationalized version of the proposal's rule; descriptive only | Section 6. The memory hog shows up in disk and CPU fields |
| 20 | Day-1 deviations | Swap off; extended calibration ladder (deviations 1–2) | Part of the design from the start | — |

## 3. Fields

The deployed CUSUM set keeps nine members. As in the kill test, each gets 1/9 of the false-alarm budget of one per monitor–target pair per week.

| Resource | Field | Definition | Role |
| --- | --- | --- | --- |
| CPU | F2-rel | CPU-seconds per request, peer-relative | Descriptive |
| CPU | F3-rel | Run-queue wait per request, peer-relative | Descriptive: judged and reported, not tested |
| CPU | F4 | Steal ticks ÷ (user + system + steal) | Descriptive |
| Memory | F5 | (pgmajfault + pswpin) ÷ requests | Descriptive; no claim |
| Disk | F7-rel | Mean latency per I/O on dm-0, peer-relative | **Secondary (disk delay)** |
| Disk | D7-rel | Mean latency per I/O on loop0, peer-relative | Descriptive |
| Network | F10 | eth1 drops + errors ÷ packets | Descriptive |
| Network | F11 | Retransmitted ÷ sent segments | **Primary (network)** |
| Network | LINKR | Link retransmissions per segment sent, monitor side | **Primary (network)** |

The following are reported but stay outside Φ_slow:

- LINK.
- The non-peer versions of F2, F3, F7 and D7.
- Raw vda latency per I/O, which includes fio's own I/O.
- EXPLORE-05's memory candidates M1–M7.
- The knee variants of F3-rel and F7-rel.

**D7's source.** loop0 is dm-0's only underlying device on every node. The collector logged its diskstats every second, and the kill-test code already ingests it as F7's slave alternative (`sl`, `ingest.py:116`). dm-delay sits above the loop, so D7 cannot see it. For diagnostics, fio also logs its own I/O count and mean completion latency every 10 s (`--write_iops_log`, `--write_lat_log`, `--log_avg_msec=10000`).

**Peer-relative residual.** This is the kill-test code's peer alternative (`checks.py:300`, `peer_transform`). Each node's curve is fitted as in the kill test, with the fixed centring step, and its residuals are winsorised. For node i and interval t:

e_rel,i(t) = e_i(t) − mean of e_j(t) over the other nodes j with a valid residual in t.

At least 3 peers are needed; otherwise the interval adds no evidence. Test runs on the three-node archive use 2 peers.

**The bias check for these fields.** With the mean as reference, the peer-relative residuals of one interval sum to zero when every node is valid. Per load bin they need not sum to zero, because each node's bins follow its own load and validity differs between nodes; F3-rel's pooled bias reached 0.25Δ₀ in EXPLORE-04. Still, the pooled half no longer measures what it measures for non-peer fields. For peer variants, the kill test's amendment A5 replaces the pooled condition with "every node's interval inside ±0.15Δ₀" (`peer_rule: node_interval`). That rule applies here unchanged. A10 adopts A5's rule, not its stated reason: A5 says the pooled mean is zero by construction, which holds per interval but not per load bin.

**What peer comparison costs.** These are stated now so the paper cannot discover them later:

- **Assumption A5 widens.** The proposal's assumption that only a minority of nodes is faulty at once (§3.3) now underpins detection by peer-relative fields, not only the node-versus-link rule. This assumption is unrelated to the kill test's amendment A5.
- **Correlated faults cancel.** A slowdown that hits most nodes at once largely cancels in peer-relative fields. Such cases are outside any claim resting on them; the non-peer fields are reported for them.
- **One odd node shifts its peers.** A node that drifts by d shifts each other node's reference by d/5. That pushes the others downward, so it causes no upward alarms, but it shows in their bias. In the exploration, d03 drifted this way.
- **Positioning changes.** SIG-φ now combines per-node load conditioning with peer comparison of residuals, so the proposal's distinction from Kasick et al. ("per-node load conditioning without peers") must be restated.
- **Merges may stop cancelling.** On the kill test's dedicated arm, the three nodes held identical data, and their 194 large merges were nearly simultaneous. With each node holding half the data, merges may fall out of step, and merge-driven drift may no longer cancel. Two diagnostics are reported beside the verdict: per-node data-disk use with merge times, and the hourly cross-node correlation of F3 residuals.

## 4. Hypotheses and decision rules

A field is go only if it passes every check below. A resource is confirmed only by a go on the healthy checks together with a go on its real-fault check. Every other outcome means not confirmed:

- **Conditional:** between the lines, or coverage below 95% (below 80% in a load range, no claim is made there).
- **Undecided:** if the sample-size rule, re-run on the training days' noise, gives a field power below 0.9 at 3 + 4 days, a result between the lines is undecided rather than conditional.
- **Not evaluable:** a fault type with no qualifying episode at 60% or at 85% load. Both loads are needed.
- **Kill:** meeting a kill line refutes the field.

The hypotheses:

- **H-NET (primary):** F11 or LINKR is go on every healthy check and on the network fault at 60% and 85% load.
- **H-DISK (secondary):** F7-rel is go on every healthy check and on dm-delay at 60% and 85% load. The claim covers delay faults only.

**CPU is not a hypothesis here.** F3-rel's bias check cannot pass a perfectly stable field with probability 0.9 in any design up to 6 training and 8 test days (section 1), so a CPU hypothesis could not be decided. F3-rel is still computed, judged on every check below and on the CPU co-tenant episodes, and reported.

**Checks.** These are the kill test's checks and lines as in `PREREG.md`. The training days are days 4–6 and the test days are days 7–10. The exceptions are:

Where `PREREG.md`'s lines are quoted below, they are quoted verbatim (`PREREG.md`, line numbers as of commit `7e1c986`, its last change before this amendment; list markers dropped inside the table); "day 3" in them means day 6 here, and "day 2" means days 4–5 (see *Fixed procedures*).

1. **The detection line and window:** 10 minutes instead of 2, and a 1,200-s window instead of 600 s, with 120 contiguous intervals after each onset instead of 60 (PREREG:188–192). They replace:
   > - A shift ln(1/(1 − s)), for s = 10, 25 and 50%, is added to the held-out residuals from 200 random onsets per unit (seed 4242). Onsets must be followed by 60 contiguous intervals.
   > - T_D runs from onset to φ ≥ k at the frozen h. A window of 600 s is used; beyond it the onset counts as censored.
   > - *Go:* a median T_D of at most 120 s at 25%.
   > - *Kill:* a median T_D above 120 s at 50%.
2. **Real-fault loads and pooling:**
   - Every judged fault, disk delay included, is judged at both 60% and 85% load, with two target nodes pooled at each.
   - In the kill test, two nodes were pooled at 60% and one node used at 85% (PREREG:209), and single-level faults (large CPU co-tenant and disk delay) were judged at 60% alone (PREREG:213). They replace:
     > - The 60% episodes of n02 and n03 are pooled: the mean of their shifts, or for count fields, their pooled counts.
     > - **Single-level faults** (large CPU, disk delay) are judged at 60% alone.
   - Only the large CPU co-tenant stays single-level, at 60%, and it is reported only.
3. **Real-fault T_D** is censored at 15 minutes instead of 300 s (PREREG:214–215). It is descriptive only. It replaces:
   > - **T_D.** The frozen CUSUM runs from the baseline start; T_D is censored at 300 s and summarised by the Kaplan–Meier median.

| Check | Measured on the test days | Go | Kill |
| --- | --- | --- | --- |
| Bias (continuous fields) | Residual mean per load bin against the curve refitted on days 4–6. The 90% interval resamples whole 7-minute segments of training and test days | Interval pooled over the nodes inside ±0.1Δ₀ in every bin, and every node's estimate inside ±0.15Δ₀. For peer-relative fields, “the pooled condition is replaced by "every node's interval inside ±0.15 Δ₀" (amendment A5)” (PREREG:151–152, rule clause only) | One node's interval entirely outside ±0.2Δ₀ in some bin, Holm-adjusted over bins and nodes |
| Count rates | Rate per unit of work against the field's negative-binomial model | “*Cost:* the alarm rate at h0 under misfit R, as a multiple of the per-CUSUM budget 1/T. This is amendment A3: measured against the budget, not against the field's own rate, so sparse fields are judged meaningfully.” “*Go:* the cost at the upper bound of R is at most 11.4×, the cost of a 0.1 Δ₀ bias.” (PREREG:162–164) | “*Kill:* the cost at the lower bound of R is at least 118×, the cost of a 0.2 Δ₀ bias.” (PREREG:165) |
| Noise | Pooled, time-weighted residual SD, against day 6's residuals of the days 4–5 curve | At most 10% higher | None |
| False alarms | Excursions at k = 2 and 3 on the test days, against day 6. Also the rate at the frozen threshold implied by the measured bias, noise, autocorrelation and tails | Ratio line, “*Go:* the upper bound is at most the ratio go line. Under amendment A2 the line is max(1.3, the k = 2 excursion ratio that a 0.1 Δ₀ bias causes under the frozen model); `fa_check.ratio_go_mode: fixed` restores the plan's 1.3.” (PREREG:177–178, A2); “If day 3 has fewer than 10 excursions at k = 2 across the field's CUSUMs, the ratio line is n/a (A3).” (PREREG:179, A3). Implied rate, “*Implied rate:* the rate at the frozen h under the measured per-bin mean and SD of the standardised innovations and the measured tails, as a multiple of the budget, time-weighted over units. Count fields use the count check's bounds of R: the upper bound for go, the lower bound for kill.” “*Go:* at most 2.0.” (PREREG:180–183) | Target missed even with a threshold 70% higher |
| **Detection** | Median T_D of a 25% loss added to held-out residuals at the frozen threshold, 200 onsets per node, **1,200-s window** (kill test: 600 s), so each onset must be followed by 120 contiguous intervals (kill test: 60) | **At most 10 min** (kill test: 2 min) | **Over 10 min even for a 50% loss** (kill test: 2 min) |
| Real faults | Shift in fault minutes 2–5 against the episode's 5-minute baseline, **two target nodes pooled at each of 60% and 85%** | One-sided 90% lower bound at least 1.0Δ₀ at both loads; for count fields, rate-ratio lower bound at least 3 | Lower bound below 0.75Δ₀ at both loads (count fields: below 1.82) |

- **Fixed procedures.** Thresholds are set as in the kill test, with day 6 in the role of the kill test's day 3 and days 4–5 in the role of day 2:
  - fitted from day 6's residuals against the curve of days 4–5 (AR(1) with t innovations, Brook–Evans chains);
  - cross-checked by block bootstrap;
  - raised 27%.

  The curves are then refitted on days 4–6. No knee rule is used for decisions.
- **LINKR's real-fault shift** is computed as in the kill-test code (`stages.py:788`, `:837`). Observed counts and expected counts (the curve's rate × segments) are summed over all monitors' links to the target. The shift is (Σobs/Σexp) in the fault window divided by the same in the baseline.
- **Ground truth for disk-delay and memory episodes.** These count only where the faulted node measurably slowed: the 90% interval of the change in its local read latency (Jolokia, fault minutes 2–5 against the baseline) lies wholly above zero. Results without this gate are reported beside them. Network and CPU episodes all count, as in the kill test.
- **No family-wise adjustment across resources.** Each resource is decided on its own. "Primary" and "secondary" say how much weight the paper puts on each.

## 5. The detection line: 10 minutes

The kill test's line came from the plan's assumed noise, not from a requirement:

- **Old line:** go if a 25% loss is detected in a median of at most 2 minutes; kill if a 50% loss takes longer than 2 minutes.
- **Its origin:** at the assumed noise (0.1 per 10-s interval, autocorrelation 0.5), a 25% loss is detected in a median of about 90 s.
- **What changed:** `kt power` measured noise at 1.2–6 times the assumed value; F3-rel's was about 0.26. By the delay law (proposal, T4), the time to detect a given loss grows roughly with the square of the noise.

**New line, fixed by this amendment for every field:**

- **Go:** the median T_D of a 25% loss is at most 10 minutes.
- **Kill:** the median T_D of a 50% loss is over 10 minutes.
- **Window:** the synthetic detection window is widened from 600 to 1,200 s, so that the median is not estimated at the censoring point.

**Why 10 minutes:**

- **Fail-slow faults most commonly persist.** In Gunawi et al.'s study of 114 reports from 14 institutions, the most common symptom was a permanent slowdown: performance does not return to normal until the problem is fixed by hand.
- **Today they are found slowly.** In the same study, detection took:

  | Time to detect | Share of incidents |
  | --- | --- |
  | Minutes | 1% |
  | Hours | 10% |
  | Days | 11% |
  | Weeks | 18% |
  | Months | 23% |
  | Unknown | 37% |

- **IASO,** a fail-slow detector deployed in production:
  - scores peers over a 10-minute sliding window, which its authors call an upper bound on the time to isolate a fail-slow peer;
  - mitigates on the order of 10 minutes;
  - lists isolating a node faster than this 10-minute interval as future work.
- **HDFS's slow-peer detection,** when enabled (it is off by default), reports peer latencies to the NameNode every 30 minutes (`dfs.datanode.outliers.report.interval`) and collects slow peers on the same interval (`dfs.namenode.slowpeer.collect.interval`).
- **Perseus** builds its latency-versus-throughput models from one 3-hour window of 15-second samples per day.

**What that supports.** A 10-minute median for the smallest designed loss is comparable to IASO's production bound and far shorter than how long such faults last. Larger losses are detected faster.

**Faster detectors exist:**

- ADR detected an injected 100 ms network delay in HBase in about 1 s on average (1.3 s mixed, 0.9 s write-only).
- Kasick et al. diagnose in about 90 s.

So the line is a bar for usefulness in this test, not the paper's claim about speed. The campaigns compare detectors on λ_M–T_D curves at matched severities. Every field is also reported against the old 2-minute line, labelled as such.

**Disclosure.** This line was set after the kill test. On the exploration data, F3-rel's median T_D was 570 s at a 25% loss, with 47% of onsets censored at the 600-s window, and 150 s at a 50% loss. CPU is not tested in this amendment (section 4).

## 6. Attribution (descriptive in this test)

This operationalizes the proposal's rule (section 5.5) for an offline replay.

1. **Which episodes:** detected episodes, meaning those with an alarm on the target during the fault window. Undetected episodes are reported separately. Scope (node or link) is not scored in this test.
2. **What counts as an alarm:** the first threshold crossing after onset by a field whose CUSUM was below its threshold at onset. For LINKR this means any monitor's link CUSUM to the target.
3. **How resources are compared:** each resource's component is the largest excess over threshold, φ − k, among its fields. Using the excess, rather than raw φ, puts fields with different thresholds on one scale.
4. **Attribution:** the resource with the largest component, if it exceeds the runner-up by at least 1.0. Otherwise the episode is unattributed, which counts as wrong.
5. **Scoring:** correct only if the named resource is the injected one.
   - Memory episodes: only naming memory is correct; naming disk or CPU is a correct detection with a wrong attribution.
   - Contention episodes are scored as disk episodes.
   - CPU, memory and contention episodes carry no claim.

**Differences from the proposal's set:**

- LINK and φ_stale are not in the set.
- Disk has two fields (F7-rel and D7-rel).
- LINKR is observed by five monitors.

These differences can favour disk and network, so the report shows the confusion matrix by fault type. This test has no go or kill line for attribution. The campaigns' attribution hypothesis will use this rule.

## 7. The confirmatory test

### Testbed

| Role | Count | Plan | $ per hour each | Note |
| --- | --- | --- | --- | --- |
| Cassandra | 6 (d01–d06) | c2-2vcpu-4gb, dedicated, 50 GB | 0.0700 | Implied by the kill test's list-price total of $0.478 an hour |
| Load generator | 1 (w1) | s-4vcpu-8gb | 0.0714 | Resized to c-4, the kill-test plan's target, before the healthy run if its CPU passes 0.70 at the calibrated 95% step. Agreed in advance; not a deviation. The c-4 rate is taken as about $0.125 (twice the plan's c-2 rate) and checked against the list price at provisioning |
| Controller | 1 (c0) | s-1vcpu-2gb | 0.0179 | |
| **Total** | **8** | | **0.509** | |

**Kept from the kill test:**

- Cassandra 4.1.9 with the kill test's settings and 1 GB heap; RF 3; QUORUM.
- Size-tiered compaction; commitlog capped at 1 GiB.
- Swap off.
- dm-delay on a loop device with direct I/O (A9); `fstrim.timer` masked.
- Collector v2 and Jolokia.
- The load schedule: the kill test's 24-hour day, including its daily `nodetool repair -full -pr` step, with new seeds. The single-node hotspot rotates over the six nodes across days.

**Changed:**

- **Data:** 5 million 1 KB partitions. The workload mix and the shape of the key popularity are as in the kill test, scaled to the larger key range.
- **Data device:** a 25 GiB loop file. Commitlog and metadata on the data file system (peak 1.28 GB in the kill test), plus five copies of a node's 2.75 GB, fill about 57% of it. The rule is at most 60%; the kill test reached 67.5%. The root disk then sits at about 64%, under its 80% rule.
- **Calibration:** as in the kill test, with the extended ladder from the start.

### Schedule

| Day | What |
| --- | --- |
| 0 | Laptop: implement, test on the kill-test archive and dry-run (section 12); tag `confirm-prereg` |
| 1 | Provision; populate; calibrate capacity and the hotspot level; fault probes; size disk contention; the schedule starts at the day boundary (21:00 UTC) |
| 2–3 | Burn-in on the normal schedule. Data are kept, not used for training |
| 4–5 | Training: curves |
| 6 | Training: thresholds from day 6's residuals against the days 4–5 curves; curves refitted on days 4–6; the sample-size rule re-run for reporting. The model and code are frozen and committed before day 7 is opened |
| 7–10 | Sealed test days |
| 11 | Verdict on the test days, then the fault run, report, data archive, teardown |

**Cost:** 11 droplet days at $0.509 an hour is about $134, or about $149 if the load generator is resized to c-4. A long fault run can add up to half a day, about $6. The earlier estimates for this test (about a week, $70–80; then 7–10 days) were too low or assumed fewer training days.

### Faults (day 11)

Every episode follows the same pattern:

- 5 minutes of baseline, 15 minutes of fault, then at least 10 minutes of recovery (15 after memory episodes).
- It starts once every CUSUM of the target node is below φ = 1, counting its own fields and the monitors' LINKR CUSUMs for links to it. After 15 minutes it starts anyway and is flagged.
- Each episode writes its own client output file.

| Fault | How | Size | Loads × target nodes | Judged on |
| --- | --- | --- | --- | --- |
| Network | netem on eth1 | 1 ms delay and 0.5% loss | 60, 85% × 2 nodes | F11, LINKR |
| Disk delay | dm-delay | 1 ms nominal, real delay measured on day 1 | 60, 85% × 2 nodes | F7-rel |
| CPU co-tenant | `stress-ng --cpu 2` in its own cgroup, `cpu.max` 100000 200000 | 0.5 vCPU (25%) | 60, 85% × 2 nodes | F3-rel, descriptive |
| CPU co-tenant, large | The same, `cpu.max` 200000 200000 | 1 vCPU (50%) | 60% × 2 nodes | F3-rel, descriptive |
| Disk contention (control) | fio 4 KB random reads, `--direct=1`, on the root disk (A6), with per-interval logs | The lowest of 25, 50 and 75% of measured IOPS that raises local read latency by at least 25% in a 5-minute day-1 probe at 60% load (75% if none does, flagged) | 60, 85% × 2 nodes | Descriptive: all fields, vda − loop0 split, attribution |
| Memory hog | As in the kill test | MemAvailable − 300 MB | 60, 85% × 2 nodes | No claim; attribution only |

**Run size:** 22 episodes, about 12 hours (including each stress run's 120-s settle) plus gate waits of at most 15 minutes each. Target nodes are fixed in the configuration before the tag. Each of the six nodes gets exactly two fault types.

**T_D per episode** is measured at the frozen thresholds, from onset to the first crossing by a CUSUM that was below its threshold at onset. It is taken twice:

- by the field the fault is judged on;
- by any field.

A field already above its threshold at onset is reported as "alarm at onset" and left out of the T_D summary. T_D is censored at 15 minutes (kill test: 300 s), summarised with Kaplan–Meier and reported against the 10-minute line. It is descriptive only.

## 8. Analysis

- **Code:**
  - The kill test's frozen pipeline (`65c5f51`) with the changes in section 2, tagged `confirm-prereg`.
  - Intervals, curves, residuals, CUSUMs, thresholds and bootstrap work as in the kill test unless listed here.
- **Centring fix:** use the smooth bin means, today's fallback, for every unit. Acceptance on the kill-test archive:
  - no offset jump between neighbouring bins above 0.5 log units on any unit (the largest F3 jump was 0.38);
  - on units without the defect (largest jump under the old fit below 0.5 log units), fitted curve values change by less than 0.01 log units at every bin centre. That is about a third of the ±0.029 bias tolerance.

  If the fallback fails, a ridge penalty towards the bin means is used instead. Its strength is the smallest that passes, judged on fit quality only, never on a verdict, and fixed before the tag. If neither passes, local Claude flags it before the tag.
- **Sensitivity re-run:** the kill test's frozen verdict is re-run with the fix and reported as a labelled sensitivity check. It does not change the kill test's verdict.
- **Freeze:** after day 6 and before day 7 is opened; the report carries the commit hash.
- **Figures** are drawn outside the verdict code, with estimates and intervals drawn separately.
- **Exploratory, labelled, deciding nothing here: CPU below 50% load.**
  - F3-rel's checks are recomputed with only the load bins up to 50% entering them.
  - That restricted bias check's power is reported as well.
  - Its purpose is to inform whether the campaign protocol pre-registers a CPU hypothesis at the campaigns' operating load (below 20% of capacity per node).
- **Also reported:**
  - everything in the kill test's report, for all fields;
  - every field against the old 2-minute detection line, labelled;
  - the knee variants of F3-rel and F7-rel, with s* chosen on day 6 by the plan's rule;
  - disk-delay and memory results without the slowed-node gate;
  - the contention episodes, with the vda − loop0 split of I/O counts and latency;
  - the attribution table (section 6);
  - the peer-comparison diagnostics (section 3);
  - the burn-in days' residuals against the final curves.

## 9. Pre-flight requirements (from the kill test's lessons)

1. Before the fault run, the controller's code matches the tagged commit by hash; the runner refuses to start otherwise.
2. A gate failure is logged with its exit code and reason. A crash never counts as "φ not below 1".
3. One client output file per episode, with its wall-clock start logged. After episode 2, check that episode 1's file is still there.
4. Readers derive their time window from the data and stop if a node's last record falls outside it.
5. A day is synced only after its last hourly raw file has closed. `system.compaction_history` is captured daily through Jolokia/JMX or `/opt/cassandra/bin/cqlsh` (as `kt-probe` uses it), not through nodetool.
6. No nodetool on the nodes from day 4 through the fault run, except the schedule's own daily repair step and anything logged in the day notes.
7. Before provisioning, check the public IP against `ssh_allow_cidrs` (use the /21 that held from 5 October), and get a new DigitalOcean token (the current one expires around 1 November).
8. Laptop analysis runs with single-threaded BLAS, detached jobs that write each unit when done, per-process memory caps and the bounded memo cache.

## 10. Outcomes and what follows

| Result | What follows |
| --- | --- |
| Network confirmed | Campaigns with the network as the primary claim; disk delay added if confirmed. A CPU hypothesis restricted to the campaigns' operating load may be pre-registered in the campaign protocol, if this test's exploratory low-load analysis supports it; that origin is disclosed |
| Network not confirmed | Stop. No further variants are tried on these data, and the project's direction is decided before more money is spent |

Resources that are not confirmed are reported as limitations, with their numbers. The campaign protocol is written and pre-registered after this test and before campaign 1. It must:

- make claims only for confirmed resources and fault types, plus any CPU hypothesis it pre-registers itself, stating assumption A5 where peer-relative fields carry them;
- inject and report memory and disk-contention faults without claims;
- use dedicated vCPUs, a burn-in before training, and the confirmed field definitions;
- give the mildest severity a fault window of at least 15 minutes;
- compute the detection and attribution hypotheses over the claimed resources, with other faults in rows of their own.

## 11. Expectations, stated before any data

1. **F11 and LINKR:** both pass the healthy checks, as they did after the burn-in on the dedicated arm. F11 passes the network fault, as on day 8. LINKR's real-fault response is untested.
2. **Disk delay:**
   - F7-rel responds to dm-delay; F7 did on both arms.
   - Its bias check has power 0.954 in this design.
   - Whether its centring-fixed, peer-relative curves hold steady is uncertain.
3. **CPU (descriptive):**
   - F3-rel's full-range bias check ends between the lines; its power in this design is 0.072.
   - It responds to the CPU co-tenant, as F3 did on day 8.
   - In the exploratory analysis below 50% load, its bias check passes.
4. **Contention (control):** loop0's latency does not rise. Any alarms come from CPU fields.
5. **Memory:** where memory episodes raise an alarm, the attribution names disk or CPU, not memory.

These are recorded so that the report can say which held. They decide nothing.

## 12. Before the tag

1. Commit this amendment (text only) with a dated pointer in `PREREG.md`. Nothing is implemented or provisioned before that commit.
2. Implement:
   - the six-node configuration and Terraform profile, with the 25 GiB loop file;
   - 3 training days and 4 test days, with thresholds from the third training day;
   - the peer minimum of 3;
   - D7 from loop0 (`sl`), and fio's per-interval logs;
   - the centring fix and its acceptance check;
   - LINK out of Φ_slow;
   - the 10-minute line and the 1,200-s detection window;
   - `kt power` changed to simulate the peer rule (amendment A5's per-node condition) on six nodes, for reporting; the frozen `stage_power` simulates the non-peer pooled rule (`stages.py:246`);
   - no knee for decisions, plus the knee-variant report;
   - real faults pooled over two nodes at both loads;
   - the target-node gate and the T_D definition;
   - the fault table and the contention-sizing probe;
   - attribution scoring;
   - the exploratory CPU analysis below 50% load;
   - the diagnostics, the repair exemption, compaction-history capture without nodetool, and the other pre-flight checks.
3. Run on the kill-test archive:
   - the centring-fix acceptance check;
   - a dry run with the old centring step, which must reproduce the frozen verdict exactly, as V2 did in EXPLORE-02;
   - the sensitivity re-run.
4. All tests pass; tag `confirm-prereg`; then provision.

## 13. Checked against the repository (12 October)

**Confirmed by local Claude:**

- The verdicts, day-8 grades, EXPLORE numbers, hashes, A6/A8/A9, the deviations and the cost arithmetic.
- F3-rel's EXPLORE-04 results, and the power calculations (runs 27 and 29).
- The frozen model has no knee for F3 or F7.
- The peer code uses the mean of the other nodes' residuals.
- loop0 is logged and ingested as `sl`.
- LINKR is pooled across monitors as observed over expected counts.
- Sections 7 and 9 are feasible.
- The data-device size.
- EXPLORE-06 (run 28): its expectation held in all 8 episodes.

**Also found at commit (12 October):** two changed lines that v3.1 did not list, PREREG:213 (single-level faults judged at 60% alone) and PREREG:214 (real-fault T_D censored at 300 s). v3.2 lists them as exceptions in section 4.

**At commit:** quote `PREREG.md`'s exact lines into section 4 without changing their meaning:

- A2 (PREREG:177–178);
- A3 (162–163 and 179);
- A5's rule clause only;
- lines 180–183, 188–192, 209, 213 and 214–215.

## Sources

- Gunawi, H. S. et al. [Fail-slow at scale: evidence of hardware performance faults in large production systems](https://ucare.cs.uchicago.edu/pdf/tos18-failSlowHw.pdf). ACM Transactions on Storage, 2018 (114 reports, 14 institutions; extended from FAST 2018). §3.3 for symptoms; §3.5 for time to detect.
- Panda, B. et al. [IASO: a fail-slow detection and mitigation framework for distributed storage services](https://www.usenix.org/conference/atc19/presentation/panda). USENIX ATC 2019. §2.2.2 for the 10-minute window; §4.2.5 for mitigation time; §6 for future work.
- Lu, R. et al. [Perseus: a fail-slow detection framework for cloud storage systems](https://www.usenix.org/conference/fast23/presentation/lu). FAST 2023. §2.2 for the 15-s samples and the daily 3-hour window.
- Apache Hadoop. [hdfs-default.xml](https://hadoop.apache.org/docs/stable/hadoop-project-dist/hadoop-hdfs/hdfs-default.xml): `dfs.datanode.peer.stats.enabled` (false), `dfs.datanode.outliers.report.interval` and `dfs.namenode.slowpeer.collect.interval` (both 30m).
- Lu, R. et al. [One-size-fits-none: understanding and enhancing slow-fault tolerance in modern distributed systems](https://www.usenix.org/conference/nsdi25/presentation/lu). NSDI 2025. §6.3 for ADR's time to detect a 100 ms network delay in HBase.
- Kasick, M. P. et al. [Black-box problem diagnosis in parallel file systems](https://www.pdl.cmu.edu/PDL-FTP/associated/kasick-FAST10_abs.shtml). FAST 2010. About 90 s to diagnose, as cited in the proposal.
- Project documents, outside the repository: the kill-test plan, the proposal (sections 3–6) and the kill-test status document. In the repository: `PREREG.md`, EXPLORE-01 to -06 and `LOG.md` (runs 27–29) in `results/killtest/explore/`.

## Clarifications, 12 October 2026

Recorded after A10 was committed (`4e64338`) and before any implementation. Implementation planning
(`results/confirm/IMPLEMENT_A10.md`) found these points, which A10 does not specify. They are decided by the user.
No data from the confirmatory test exist, and no rule or line above changes.

1. **Real-fault shift window.** The shift is measured over fault minutes 2–5, as section 4 says: from onset + 60 s
   to onset + 300 s, against the 5-minute baseline. The rest of the 15-minute fault window enters only T_D.
   - Why record it: the kill-test code measures from onset + 60 s to the end of the fault. With 15-minute faults
     that would have meant minutes 2–15.
2. **Gate crash (section 9, item 2).**
   - A gate run that exits with an error is logged with its exit code and reason, and is retried at the normal poll
     interval.
   - After three consecutive crashes, the episode starts, flagged `gate_crashed`. This flag is distinct from the
     timeout flag `gate_flagged`.
   - A crash never counts as "φ not below 1".
3. **Power input for the undecided rule (section 4).** "The sample-size rule, re-run on the training days' noise"
   means:
   - inputs: day 6's residuals against the days 4–5 curves (the threshold reference). These give each field's
     per-bin SD, lag-1 autocorrelation, cross-node correlation of 7-minute segment means, and rows per bin;
   - simulation: the six nodes, amendment A5's per-node rule, 3 training days and 4 test days.
4. **LINK (reported only).**
   - LINK keeps CUSUM thresholds set as for every other field, at the same per-CUSUM budget, so its alarms can be
     reported.
   - It stays outside Φ_slow, the episode gate and attribution, and it decides nothing.

## Clarification, 12 October 2026 (WP1)

Recorded after WP1's acceptance check (commit `78e5386`) and before the rule below was implemented. Decided by the
user. Section 8's centring fix and its fallback failed their own acceptance check, so this rule replaces them. No data
from the confirmatory test exist. The acceptance conditions (a) and (b) of section 8 are unchanged, except that LINK
does not count toward (a).

1. **Why.** These are the acceptance results on the kill-test archive (`results/confirm/LOG.md`, WP1;
   `results/confirm/centring/`).
   - **Scope:** 72 continuous units (F2, F3, F7, LINK, D7; frozen model and model A; both arms). Refitting with the
     kill-test step reproduces the 60 stored curves exactly.
   - **Bin means for every unit** fail both conditions:
     - (a) fails on 5 shared LINK units, with jumps of 0.53–0.60. These jumps are the bin means themselves: the
       kill-test fit had already fallen back to them on these units.
     - (b) fails on 15 of the 57 units without the defect, every F3 unit among them. Changes at the bin centres
       are 0.011–0.121 log units.
     - They also leave F3 off-centre in-sample by up to 0.235 Δ₀, against a bias tolerance of ±0.1 Δ₀.
   - **No single ridge strength passes:** 33 strengths from 1e-4 to 1e4 were tried.
     - At large strengths the ridge equals the bin means.
     - At small strengths the defect units oscillate again.
   - **Condition (b) holds only where the old fit already was the bin means.** It assumed that the bin means barely
     move clean units. Every unit where the kill-test solution was kept moves by more than 0.01.
2. **The rule** (`analysis.centring: per_unit`; the default stays `solve`, the kill test):
   - **Keep the kill-test solution** (`solve`, with its fallback) unless the unit's largest jump between neighbouring
     knot offsets (knots sorted by ln x) exceeds 0.5 log units.
   - **Otherwise use the weakest ridge** towards the bin means, from the fixed grid of 33 strengths 10^-4,
     10^-3.75, …, 10^4, that brings the largest jump to 0.5 or below.
   - **If none does,** use the bin means and flag the unit.
   - **The choice is made once per unit, on the point fit.** Bootstrap refits of that unit use the same mode and
     strength, as they already reuse the point fit's direction and covariate.
   - **It applies to every continuous field.** LINK is report-only (Clarification 4), so it does not count toward
     condition (a), and its flags are reported.
3. **What it does on the archive,** as measured in WP1 (`centring/diag_unit_ridge.csv`):
   - **All 57 units without the defect (44 non-LINK, 13 LINK) keep the kill-test solution,** so condition (b)
     holds with zero change, by construction.
   - **4 non-LINK units have the defect:** frozen shared F7 n03, frozen dedicated D7 d03, model A dedicated F7 d01
     and D7 d01. Each gets a ridge (strength 1e-4 to 3.2e-3) with its largest jump 0.41–0.50. Their in-sample bias
     is at most 0.07 Δ₀; the kill-test solution left 0. Condition (a) holds on every non-LINK unit.
   - **LINK, 11 units with the defect:**
     - 7 get a ridge (strength 1e-4 to 0.032; jumps 0.38–0.50). In-sample bias is 0.005–0.09 Δ₀, except model A
       shared n01>n02 at 1.05 Δ₀.
     - 4 are flagged and use the bin means, which jump by 0.53–0.60: frozen shared n01>n03 and n02>n03, and
       model A shared n01>n03 and n02>n03.
   - The acceptance check is re-run on the implemented rule, and the result is logged.

## Deviations

### 16 October 2026 (day 1, before any data): region fra1 → lon1

Agreed by the user. No data from the confirmatory test exist: the partial apply created only w1, c0 and the VPC,
unconfigured, and no node.

- **Why.** The day-1 `terraform apply` (11:20 UTC) created the VPC, w1 and c0 in fra1, and all six Cassandra
  droplets d01–d06 failed with "422 … Size is not available in this region": c2-2vcpu-4gb was no longer offered in
  fra1 on 16 October. The only 2-vCPU, 4 GB sizes with at least 50 GB in fra1 are Basic (shared CPU), which section 7
  rules out. lon1 offered all four sizes the test may use (c2-2vcpu-4gb, s-4vcpu-8gb, s-1vcpu-2gb and c-4 for the
  pre-agreed resize), checked read-only through the API that day.
- **Change.** The whole testbed moves from fra1 to lon1: the region in `infra/terraform-confirm` (the `region`
  default in `variables.tf`, `confirm.tfvars.example` and the local `confirm.tfvars`); the VPC is named
  `sigphi-confirm-lon1`. `config/confirm.yaml` keeps `region: fra1`: no code reads the key, it is not one of the
  values pre-flight P1 checks, and leaving it keeps the tagged code manifest (`confirm-prereg`) unchanged. This entry
  supersedes it. A10's text does not name a region; the change is recorded here because the region is set in frozen
  setup files.
- **Unchanged.** Sizes and counts (six c2-2vcpu-4gb, w1 s-4vcpu-8gb, c0 s-1vcpu-2gb; c-4 for the resize), prices
  (lon1 list prices 0.06994, 0.07143 and 0.01786 $/h, $0.509/h in all; c-4 0.125 $/h), the VPC range 10.131.0.0/20,
  the SSH range, the schedule, every other setting in `config/confirm.yaml` and every analysis setting, threshold,
  line and rule of this amendment.
- **Hardware.** The CPU behind c2-2vcpu-4gb in lon1 may differ from the kill test's fra1 nodes, whose collectors
  logged "Intel(R) Xeon(R) Platinum 8168 CPU @ 2.70GHz" (`results/killtest/raw/d01–d03`, `platform.model`, 2 October).
  The collector logs each node's CPU model (`platform.model`) and clock (`platform.mhz`). The model on each node is
  recorded in the day-1 notes and the report. The verdict uses only this test's own training and test days, so no
  kill-test number enters it.

### 16 October 2026 (day 1, before any data): two environment steps so that cqlsh runs (A10 9.5)

Agreed by the user. No data from the confirmatory test exist: the cluster was populated and idle; no calibration
had run.

- **Why.** cqlsh of Cassandra 4.1.9 fails on Ubuntu 24.04's Python 3.12 (`ModuleNotFoundError: No module named
  'six.moves'`): cqlsh.py loads the bundled `six-1.12.0` zip, which does not import on Python 3.12, and the bundled
  driver needs `asyncore`, which Python 3.12 removed. 9.5's daily capture of `system.compaction_history`
  (`kt-sync --captures`) and `kt-probe`'s replication-factor check both use this cqlsh, so every capture would have
  failed. The frozen setup files (`infra/ansible`) do not provide for it. The synthetic dry run could not show it.
- **Change.** The frozen setup was supplemented by two environment steps on day 1, on w1 and d01–d06 (the hosts
  where cqlsh runs): `python3-pyasyncore` (1.0.2-2) installed from Ubuntu's archive, and the bundled
  `lib/six-1.12.0-py2.py3-none-any.zip` moved, not deleted, to `lib/cqlsh-disabled/`, so that cqlsh uses the system's
  six 1.16.0. Cassandra's JVM reads neither, and it was not restarted. The exact commands and the checks are in
  `results/confirm/DAY1.md`.
- **Unchanged.** The code, the code manifest (`confirm-prereg`) and 9.5's method (cqlsh, never nodetool) are
  unchanged.
- **Verified** before this entry was committed: the exact capture command and `kt-sync --captures` end to end, into
  a scratch folder, with no day marked synced; kt-probe's RF check passes.

### 17 October 2026 (day 1, before any schedule data): the hold stop of `kt-faults` and `kt-probe`

Agreed by the user. No schedule data exist: the runner has not started (start 2026-10-17 21:00 UTC). Day-1 data
open at the time: the calibration and the probe results (`capacity-dedicated.json`, `probe-dedicated-*.json`), which
this change does not touch; the fault probe's round 2 and the contention probe ran with the old code.

- **Why.** `kt-faults` (`stop_load` after every fault-day episode, and `revert-all`) and `kt-probe` (the cleanup of
  the faults and contention probes) stopped the load generator's hold with `pkill -TERM -f 'kt-runner hold --arm
  <arm>'`. Two faults:
  1. *The pattern.* Since WP8 these tools pass the run's config to the hold (`kt-runner --config <file> hold …`),
     so the pattern no longer matched the hold; it matched only the ssh shell that carried it. Found on day 1
     (16 October): the fault probe's hold ran to its own end (1,740 s). On the fault day a hold lasts
     `stress_settle_s + gate_timeout_s + baseline_s + fault_s + recovery + 120`; when the gate passes early it would
     have outlived its episode by up to about 17 minutes and overlapped the next episode's load.
  2. *The process group.* Even when the pattern matched (the kill test), SIGTERM reached only `kt-runner`, whose
     handler terminates its child, the `cassandra-stress` sh wrapper; the wrapper's Java load ran on until its own
     duration ended (`results/killtest/DAY1.md:284`). On 17 October the live hold on w1 showed the same tree:
     `kt-runner` → `sh cassandra-stress` → `java`, all in the process group of the ssh shell that started them.
- **Change.** One helper, `ktlib/remote.py` `stop_hold_cmd` / `stop_hold`, used at all four sites (`bin/kt-faults`
  `stop_load` and `revert_all`, `bin/kt-probe` faults and contention cleanups). On the load generator it:
  - matches the hold with `[k]t-runner( --config [^ ]+)? hold --arm <arm>( |$)`: with or without `--config`, not
    another arm, not the main `kt-runner … run`, and (the bracket) not the shell that carries the pattern;
  - sends SIGTERM to each matched process's whole process group, de-duplicated, never to a group ≤ 1 or its own;
  - waits up to 30 s for the groups to empty, then sends SIGKILL to any group still running;
  - prints what it matched, what it signalled and what survived; the callers print these lines in their logs.
  The search of every process-matching command in `bin/`, `ktlib/` and `node/` (`results/confirm/DAY1.md`, 16
  October) found no other site with this fault. `kt-runner` itself is unchanged. From this commit on, the code
  manifest that A10 section 9 item 1 and pre-flight P2 check against is this commit's CODE_MANIFEST.sha256, which
  replaces confirm-prereg's as the reference.
- **Unchanged.** The schedule, the episode table, the gate, every analysis setting, threshold, line and rule. The
  kill test's command line (no `--config`) is still matched, so the kill-test behaviour of stopping the hold is kept;
  it now also stops the Java load.
- **Verified** before this entry was committed: `tests/test_stop_hold.py` (9 tests, real processes, sh and bash): a
  fake hold with an sh wrapper and a grandchild ends completely, with and without `--config`; a fake main runner
  (`kt-runner --config … run --arm …`) and another arm's hold in other groups survive; a caller whose own command
  line matches the pattern is not signalled and goes on; a group that ignores SIGTERM is killed after the wait. The
  new pattern matched the live round-2 hold on w1 and not its own shell (`pgrep`, read-only). R0–R5 harness
  (`results/confirm/repro/day1-holdstop.json`, on the working tree with this change, code hash `0c426ce3…`): ALL
  PASS, R1 134 tests, R2–R4 0 differences, R5 12 of 12 tables identical. Two real stops on w1
  with the exact `stop_hold_cmd("dedicated")` string, sent over ssh from the laptop (the deployed code was still the
  old one):
  1. the contention probe's leftover hold (60% load; kt-runner 25946 → sh 25947 → java 25981, process group 25945;
     41 min into its 4,680 s) at 10:50:20 UTC: matched pid 25946, SIGTERM to group 25945, nothing running after it,
     no SIGKILL needed; the step closed at 10:50:20 with "cassandra-stress exit code -15";
  2. a 300 s hold at 20% started as `kt-faults` `start_load` starts one (kt-runner 27781 → sh 27782 → java 27816,
     group 27780), stopped after 20 s at 10:51:17: the same result, the step closed 23 s after its start.
  After each, w1 had no kt-runner, no cassandra-stress sh wrapper and no stress Java (`pgrep` counts 0, 0, 0; the
  three pids gone). The dry run, the manifest and pre-flight on the commit are recorded in `results/confirm/DAY1.md`.

### 17 October 2026 (day 1, before any schedule data): the code manifest copied to c0 (A10 9.1)

Agreed by the user. No schedule data exist.

- **Why.** `kt-faults run` checks c0's code against `faults.code_manifest` (`results/confirm/CODE_MANIFEST.sha256`,
  relative to `/opt/sigphi/killtest`) and refuses to start if the file is missing or any listed file differs
  (`bin/kt-faults:72–90, 330–336`). The Ansible `kt` roles copy the package without `results/`, so the manifest never
  reached c0, and the fault day would have stopped with "manifest … missing". The synthetic dry run could not show
  it, because it points the setting into its own folder.
- **Change.** The committed manifest (`cbb78ca`, SHA-256 `41f552f4…`) copied with `scp` to
  `/opt/sigphi/killtest/results/confirm/CODE_MANIFEST.sha256` on c0, a setup step on day 1. The code, the manifest's
  content and A10 9.1's rule are unchanged. The `kt` deploy excludes `results/`, so it neither overwrites nor removes
  the copy; any later manifest change is copied the same way.
- **Verified.** `kt-faults`' own `check_manifest` on c0, run before the hold-stop deploy, reported exactly the three
  files that deploy changes (`bin/kt-faults`, `bin/kt-probe`, `ktlib/remote.py`: differs), the refusal working as
  designed; after the deploy it must report none (recorded in `results/confirm/DAY1.md`).

### 19 October 2026 (day 3, burn-in; before any training data): 100% re-derived from the burn-in

Agreed by the user. Data open at the time: day 1 (calibration, probes), day 2 (burn-in, read in full:
`results/confirm/DAY2.md`) and day 3 up to the switch (burn-in; its runner log read for the rule below). No training
day (4–6) and no test day (7–10) has started.

- **Finding.**
  - The day-1 calibration (`capacity-dedicated.json`, 16 October) ran about an hour after the populate, on freshly
    loaded data. Its 95% step cost 0.955 ms of cluster CPU and 49 KB of disk reads per client op.
  - By day 2 the cost of a request cycles with size-tiered compaction. Each node runs a cycle of about 5 hours that
    ends in a merge of the whole table (about 8.5 GB in, 2.6 GB out). Between merges, the cost climbs from about
    1.1 ms and 100–180 KB per op to about 1.65 ms and 500 KB per op near each cycle's end.
  - In 8 of the 49 day-2 steps at 80–95% (block 90%, sweep 80/90/95/90%, diurnal 85/84/81%), the whole cluster
    saturated: CPU busy 0.96–0.99 on d02–d06, achieved/offered 0.81–0.98, p99 up to 55 s. All 8 fell 16–38 minutes
    before the next merge.
  - Steal, iowait, disk latency, GC, dropped messages and pending compactions were the same as in passing steps.
  - In those steps the primary claim fields rose; F7-rel did not (day-2 intervals, guard steps against passing steps
    at the same offered level; `results/confirm/tools/day2_claimfields.py`):

    | Field | Guard median | Passing median | Share of guard intervals above the passing 95th percentile |
    | --- | --- | --- | --- |
    | F11 | 0.00160 | 0.00068 (×2.4) | 0.52 |
    | LINKR | 0.00345 | 0.00147 (×2.3) | 0.41 |
    | F7 | 0.259 | 0.256 (×1.01) | 0.26 |
    | F7-rel | — | — | 0.06 |
- **Pre-agreed remedies: not triggered.**
  - Load-generator resize: w1's CPU was at most 0.563 on day 2, against a 0.70 limit (plan Risks row "Load
    generator saturates"; A10 section 7, w1 row).
  - Top level to 90%: pending compactions cycle and do not trend up (plan Risks row "Compaction backlog grows
    near 95%"). Guard steps also fell at 80–85%.
- **Rule (fixed before it was computed).**
  - The new 100% is the highest offered level L, as a fraction of day 1's 9,144.59 op/s, such that every day-2 and
    day-3 load step so far at L and at every lower level met the registered calibration criterion: achieved/offered
    at least 0.98 and p99 below 100 ms (plan, "Capacity calibration").
  - Load steps only; the repair step and the idle trough are left out.
  - New 100% = L × 9,144.59 op/s.
  - The rule would have stopped for author review if L were below 0.50 or above 0.80.
- **Result.**
  - Day-2 and day-3 steps up to 06:02 UTC, 255 load steps in all.
  - **L = 0.50.** 22 steps at 50%, worst p99 96.4 ms, lowest ratio 0.9994. Every lower level also passed.
  - First failures at 55% (day-2 seq 140, p99 118.3 ms; seq 152, 100.1 ms) and at 60% (day-2 seq 92, 102.0 ms;
    day-3 seq 37, 103.6 ms).
  - **New 100% = 4,572.30 op/s** (`client_ops_100` 4572.295387453874).
- **What used burn-in data.** The decision used burn-in data only, including the claim fields in the saturated
  steps. The rule itself uses only the achieved ratio and p99.
- **Files.**
  - `results/confirm/capacity-dedicated-day1.json` is a byte copy of the day-1 calibration output (SHA-256
    `96538a5d…`). The same copy is kept on w1 as `/var/lib/sigphi-kt/capacity-dedicated-day1.json`.
  - `capacity-dedicated.json` (SHA-256 `d72529f1…`, on the laptop and on w1) has `client_ops_100` = 4572.295387453874
    and no `x100` block. Every other key is as measured on day 1, including `hotspot_pct` 20. A record of this rule
    is added under `a10_deviation_2026_10_19`.
  - `kt-sync` copies both files from w1 to c0.
- **x100 (the analysis's load bins): the registered fallback.**
  - With no `x100` in the capacity file, ingest sets each node's 100% from the final training days' 95% blocks: their
    median request rate divided by 0.95 (`ingest.py:411–415`).
  - Option a (day-1 `x100` × 0.50) was not used. It would assume day 1's work per op, which day 2 showed cycles.
  - Shown before this entry on day-2 and day-3 data, with the code unchanged and a scratch configuration in which
    day 2 played the training day (`results/confirm/tools/x100_fallback_check.py`, ALL PASS):
    1. The training ingest derives each node's value from its 95% blocks, equal to an independent recomputation.
    2. Ingesting training and test days together gives the same values. A test day ingested alone would not (every
       stage ingests the training days with the others: 2–6, 2–10, 2–11).
    3. The freeze check raises no x100 issue. It does raise one against the test-only control.
    4. `gate.py` reads the values from `ingest.json`, which goes to c0 with the frozen model for the fault day
       (README:187). It gets the same values, so nothing has to be written into c0's capacity file.
    5. Days 2–3 still ingest for the burn-in report. They are binned with the training-derived values once days 4–6
       are ingested.
- **Unchanged.**
  - Levels, segments, seeds, the hotspot fraction (20%), the repair step and the schedule's UTC times.
  - The analysis code and every threshold, line and rule of this amendment.
  - The code manifest: no file under `CODE_MANIFEST.sha256` changes, and the capacity file is not in it.
  - The fio contention sizes stay as measured on day 1 (`probe-dedicated-contention.json`, at day 1's 60% load).
- **What follows.**
  - Offered rates from the switch on are level × 4,572.30 op/s.
  - Day 3's remaining hours run at the new load as burn-in.
  - Training (days 4–6) and test (days 7–10) run at the new load.
  - The fault day's 60% and 85% episodes use the new 100%: `kt-faults` starts each hold with w1's
    `/var/lib/sigphi-kt/capacity-dedicated.json` (`bin/kt-faults:152–159`).
- **Switch.**
  - `kt-runner` reads the capacity file once at start (`bin/kt-runner:175–186`), so it is stopped with
    `systemctl stop` a few seconds after a step boundary. It is then re-armed with the same command line, the same
    `--capacity` path (now the new file) and the same `--start`/`--days`.
  - A re-armed runner joins the step in progress for its remaining time, so that step can be logged in two parts.
  - The times and the split step are recorded in `results/confirm/DAY3.md` and below.
  - **Done on 19 October, during day 3:**
    - Seq 70 (trough 5%) ran at the old rate and ended at 07:34:00.
    - The runner was stopped at 07:34:20, during seq 71 (idle). It was in its idle sleep, so systemd SIGKILLed it
      after the 90-s stop timeout (07:35:50); no load was running.
    - It was re-armed at 07:36:09 with the identical command line. Seq 71 is logged once, from 07:36:10.
    - Seq 72 (diurnal 55%) started on time at 07:44:00 at 2,514.76 op/s and reached a ratio of 1.0001, p99 25.3 ms.
    - The new file was in place on w1 from 07:13.
- **Wording addition, 19 October 2026, evening (day 3, before day 4 starts at 21:00 UTC).** Wording only; no number,
  rule or result changes.
  - **F7 row.** The claim-field table above now has the F7 row (mean latency per I/O on dm-0, ms): guard median 0.259,
    passing median 0.256, share 0.26 (`results/confirm/day2-checks/day2_claimfields.json`, `F7`).
  - **How F7-rel was computed there.** On raw peer-relative values: each node's ln F7 minus the mean ln F7 of the
    other nodes in the same interval (at least 3 peers), compared at a fixed offered level
    (`results/confirm/tools/day2_claimfields.py:9–11`). Not on residuals: the registered F7-rel uses residuals
    against curves fitted on the training days, which did not exist yet. At a fixed offered level the curve term is
    close to constant, so the raw value stands in for it. This is a burn-in check, not the registered field.
  - **Day 3's guard steps before the switch.** Two day-3 steps fell under the achieved guard, both at the old 100%
    (9,144.59 op/s): seq 28 (block 95%, 01:14 UTC, ratio 0.973) and seq 34 (block 90%, 02:02 UTC, ratio 0.917)
    (`runner/dedicated/steps.jsonl`, `achieved_ratio`; `health.jsonl`). Both are in the rule's step set and lie
    above L, so they do not change the result. No day-3 step after the switch fell under the guard.
  - **Which steps "up to 06:02 UTC" covers.** The 255 load steps are all 187 day-2 load steps (189 minus the repair,
    seq 57, and the idle trough, seq 165) and the 68 day-3 load steps seq 0–67: every step logged in w1's
    `steps.jsonl` when it was copied at 06:43 UTC. The last of them, seq 67 (block 90%), ran 06:26:03–06:34:03.
    "06:02" understated the end: 06:02:04 is when seq 63 ended and seq 64 began. With only the steps ended by 06:02
    (250 steps, day-3 seq 0–62, 21 at 50%), the result is the same: L = 0.50, worst p99 at 50% 96.4 ms, the same
    first failures.

### 24 October 2026 (day 8; test days 7–10 sealed): a reported-only analysis of load-generator stalls

Agreed by the user. It adds a reported-only analysis and changes nothing in the registered analysis. The registered
verdict (sections 8 and 10, frozen model `3235309d…`) stays the decision. This analysis is labelled "load-generator
stalls, reported only". No threshold, line, load bin or day count changes, and no result from it can change the
verdict's word.

**Data open when this was written:**
- runner and cassandra-stress outputs for days 1–8, to day 8 seq 158 (client data);
- w1's kernel journal and sysstat CPU history since 16 October;
- collector data for days 1–6, including the freeze's look at the day-6 16:12:10 window (`results/confirm/DAY7.md` §8).

No collector data from days 7–10 had been read, ingested or summarised.

- **Why.**
  - On 22 Oct at 16:12:10, w1 stopped sending for about 6 s (day 6 seq 157). At the same second its kernel marked the
    TSC clocksource unstable and switched to kvm-clock. It is the only clocksource change since boot (16 Oct). From
    22 Oct on, the kernel journal has no hung task, RCU stall or soft lockup.
  - w1 is an s-4vcpu-8gb Basic droplet, with shared vCPUs. Its steal time per day, from sysstat 10-minute averages:
    - 0.4–0.5% on 16–17 Oct;
    - 4.2–6.0% on 18–22 Oct (largest 10-minute value 21.0%, on 21 Oct);
    - 1.9% on 23 Oct and 1.2% on 24 Oct.

    10-minute averages cannot resolve pauses of 1–7 s.
  - A client stall changes the load the nodes see. The detectors may then alarm on load that was never sent, not on a
    fault in the node.
- **Descriptive facts** (`results/confirm/stalls/stalls-d4-8.json`, `per_day` and `events_before_after_tsc_switch`).
  - An event is a cluster of stress intervals that are not in a step's first or last 10 s and have a max latency of at
    least 800 ms or op/s below 50% of the step's rate. A gap of more than 10 s starts a new cluster.
  - Events per day: day 4 3, day 5 0, day 6 7, day 7 16, day 8 11 (to seq 158).
  - Days 4–6 have 4 events before the clocksource switch (day 4 seq 34 twice and seq 174, day 6 seq 40) and 33 after
    it, to day 8 seq 158.
- **Stall rule (option D).** It uses client data only: w1's `steps.jsonl` and the cassandra-stress stdout of each step.
  `results/confirm/tools/stall_rule.py` implements it, and is committed with its output for days 4–8 (`52c2cbc`).
  - **Steps:** every step that is not idle, is not a dry run and has an `offered_rate` above 0. Each step runs at one
    fixed rate (`-rate fixed`, `bin/kt-runner:213`, `ktlib/stress.py:43`), so `offered_rate` is the scheduled rate of
    every interval in it. Spike steps are separate steps, so this holds for them too.
  - **Rows:** every stdout line that starts with `total,` and has a numeric op/s (field 3), `max` (field 11, ms) and
    `time` (field 12, s). The run's closing summary line is also a `total,` line and counts as a row. A row covers the
    interval from the previous row's `time` to its own; the first row starts at 0. T is the last row's `time`.
  - **Edges:** a row is considered only if its interval starts at 10 s or later and ends at T − 10 s or earlier.
  - **Slow rows and runs:** a slow row has `max` ≥ 500 ms. A slow run is a maximal sequence of consecutive slow rows,
    counted over all rows, edges included.
  - **Flagged row:** a considered row that meets either of two conditions:
    - op/s below 50% of the step's `offered_rate` (the rate condition);
    - `max` ≥ 1,000 ms, in a slow run of at most 5 rows (the latency condition).
  - **Wall clock:** stress `time` 0 lies between the runner's logged `start` and `end` − T, because of JVM start-up and
    shutdown. On days 4–8 that gap was 5.6–16.0 s. So a flagged row's window opens at `start` + the start of its
    interval, the earliest it can be, and closes at (`end` − T) + the end of its interval + 60 s, the latest it can be.
  - **Windows:** a window that opens at or before the previous one closes is merged with it. Windows are merged in time
    order over all steps.
- **How option D was chosen.** It was chosen after the first version of the rule missed stalls that show only as
  latency. All the work used client data only: runner logs, stress outputs, w1's kernel journal and sysstat.
  - *First version:* the rate condition alone. On days 4–8 it caught 11 steps and missed day 7 seq 7, 35, 37, 58, 84,
    176 and 186 and day 8 seq 65, 105 and 155. In each of these, every interval kept at least 70% of the scheduled rate.
    The stall showed as one or a few intervals with a latency of 1.1–3.7 s, followed by a catch-up at 1.02–1.74×.
  - *Latency without a run limit:* `max` ≥ 1,000 ms alone would flag all 10 guard steps of days 2–3 (3,188 intervals).
    Those steps are server-side saturation, with achieved/offered below 0.98. It would remove real server slowness.
  - *Option D on days 4–8:* 24 windows in 24 steps (day 4 2, day 5 0, day 6 2, day 7 12, day 8 8). They include every
    stall above.
  - *Option D on days 2–3:* it flags none of the 10 guard steps, because their slow intervals come in long runs. It
    flags one interval elsewhere: day 2 seq 170, block 95%, op/s at 49.7% of the scheduled rate.
  - *Steps without a stall:* every step option D flags has an event, so no step without a stall is flagged.
    - One flagged row is not a stall in itself: day 4 seq 34 at t = 409 s (op/s at 41%, max 41 ms), 30 s before that
      step's stall.
    - Not flagged: events whose max latency is 0.8–1.0 s and whose rate stays at or above 50% (day 6 seq 40, 162, 164,
      169 and 184; day 7 seq 60 and 100; day 8 seq 4, 48 and 110).
- **Days 9, 10 and the fault day** get their windows from the same script, unchanged, once each day has ended.
  - For days 9 and 10: w1's `steps.jsonl` and stress outputs.
  - For the fault day: the load holds' steps on w1 (seq 9000 + episode, `bin/kt-faults:154–164`) and their client
    output files.
- **Reported, for every field (LINKR and LINK per link):**
  - (a) **Alarms in stall windows.** An alarm is the start of a frozen-threshold excursion, as the false-alarm count has
    it (`excursion_counts`, `stages.py:609, 756`). For each field: how many alarms start inside a stall window, out of
    all alarms, with the exposure inside windows in intervals. Once for the reference day (day 6), once for the test
    days (7–10).
  - (b) **Freeze and verdict without stall intervals.** The freeze and the verdict are re-run with every 10-s interval
    that overlaps a stall window on days 4–10 set to `usable` and `fa_set` false. The results are shown side by side
    with the registered result.
    - The re-run uses the frozen code.
    - A separate script applies the mask to the ingested tables and writes to `results/confirm/work-stall/`.
    - `ktlib/`, `bin/` and `results/confirm/work/` are not changed.
  - (c) **Fault day.** The episodes whose baseline window (`baseline_start`–`fault_start`) or fault window
    (`fault_start`–`fault_end`, `faults.jsonl`) overlaps a stall window, with the windows. `stall_rule.py --faults`
    lists them.
- **Unchanged.** The schedule, the frozen model and code, the code manifest, every analysis setting, threshold, line
  and rule, and the verdict's procedure and words.
