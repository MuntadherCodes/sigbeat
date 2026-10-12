# SIG-φ kill test — pre-registration

This file, `config/killtest.yaml` and the code under `ktlib/`, `bin/` and `node/` together are the pre-registration
of the kill test. They are frozen by the day-0 commit (tag `killtest-prereg`). The rules come from the "SIG-φ
Kill-Test Plan" document (1 October 2026). This file adds what that document leaves to the implementation, and
records the amendments made on day 0, before any data exist.

After the tag, a change to any of these is a **deviation**. Write it in the Deviations section below, with the
reason, before the affected data are analysed. `kt verdict`, `kt confirm` and `kt faults` refuse to run when the
code, the configuration, the frozen model or the load-bin scale differ from the freeze, unless the deviation is
declared with `--deviation`, which is printed in the report.

## 1. Question and decision

Do healthy Cassandra nodes stay on their learned performance curves on days the curves never saw? The tolerance is
±0.1 Δ₀ (Δ₀ = ln(1/0.75) = 0.288, so ±0.029 in log units) across 5–95% demand. Each field gets a verdict per arm:
**go**, **conditional**, **kill** or **undecided** (section 9).

## 2. Data and intervals

- Raw counters come from kt-collector v2:
  - system files every second;
  - per-thread files, one Jolokia bulk read and `ss -ti` on port 7000 at every 10-second boundary.
- Only boundary records are used. Each field is a ratio of counter deltas over consecutive boundaries
  ("intervals").
- An interval is valid when the Cassandra PID and the data device are the same at both ends and 5 s ≤ Δt ≤ 15 s.
- Per-thread sums keep the values of threads that have exited, so they never step down. Each raw file's header
  (devices) applies to that file's records.
- Each interval takes its step from the runner log (`steps.jsonl`) at its midpoint.
- **Flags.**
  - *Transient*: within 60 s of a step start.
  - *Excluded*: the write-heavy burst minutes, the mix change, the buffer, and idle time.
  - *Hot*: the hotspot coordinator's own intervals.
- **What enters what.**
  - Curve fitting and the bias, noise, count and coverage checks use *usable* intervals: not transient, not excluded
    and not hot (amendment A7).
  - The false-alarm replay and detection use the *FA set*: every valid interval that is not excluded, transients and
    hotspots included.
  - Repair intervals enter both and are flagged.
- **Load bins.**
  - An interval's demand is x_req / x100.
  - x_req is the node's request rate: local table reads and writes plus coordinated client requests.
  - x100 is that node's rate at 100%, measured by `kt-calibrate` at 95% and divided by 0.95. It is pinned in the
    frozen model.
  - The bin is the nearest of the 11 levels (5, 10, 20, …, 90, 95%) on a log scale.
- **Segments (bootstrap unit).**
  - A segment is 42 consecutive intervals within one runner step, counted from the end of the step's 60-s transient,
    so an 8-minute block step is one segment.
  - Segment keys are shared by all nodes of an arm, so resampling keeps the correlation between nodes.

## 3. Fields and pre-registered alternatives

The alternatives and their order are fixed in `ktlib/analysis/fields.py::registry()`, as in the plan's measurement
table:

- F2: primary, then request threads, then the cost model (NNLS fitted on the training days), then peer-relative.
- F3: primary, then request threads, then cgroup CPU pressure, then peer-relative (knee field).
- F4: primary, then steal per request.
- F5: primary, then swap-ins + anonymous refaults, then file refaults per read, then cgroup major faults per read.
- F7: primary, then the read/write split (two parts), then the device under dm-0, then peer-relative (knee field).
- F10: primary only.
- F11: primary only.
- LINK RTT: primary, then peer-relative (knee field). It is computed from the monitor's outbound connections that
  sent data in the interval; an inbound connection's RTT is a stale handshake value.
- LINK retransmits: primary only, same connections.

A pair has |C| = 9 CUSUMs: F2, F3, F4, F5, F7, F10, F11, LINK and LINKR. If F7 is split, each part gets half the
false-alarm budget of one CUSUM.

**Peer-relative residuals** (amendment A1 of the campaign protocol): for a node, its residual minus the mean residual
of the arm's other nodes in the same interval; for a link m→t, its residual minus the mean of m's other links.

Per-request fields need at least 50 requests per interval. Disk latency needs at least 10 I/Os.

## 4. Healthy curves

- **Continuous fields.**
  - Binned medians of y = ln P over ln x: bins 0.1 wide, at least 6 intervals per bin.
  - Smoothed by weighted isotonic regression in the data's direction (Spearman sign).
  - Disk latency carries a linear covariate z = ln(bytes per I/O), fitted in three passes.
  - **Centring (amendment A4):** the curve's level is moved so that, in each load bin, the winsorised training
    residuals average to zero. The offsets sit at the bins' mean ln x and are solved so that the interpolated offset
    averages exactly to each bin's winsorised mean; the curve stays continuous.
  - Winsorisation bounds are the bin median ± max(3 robust SD, 0.15), with robust SD = 1.4826·MAD. The floor of 0.15
    log units keeps a real shift of 0.2 Δ₀ measurable even on very quiet fields.
  - The learned range is the outermost bin centres ± ln 1.1. Outside it, an interval gives no evidence and counts
    against coverage.
- **Count fields.** Rate per unit of exposure in each ln-x bin, with isotonic smoothing, a floor of 1 event per
  node-day of exposure, and negative-binomial overdispersion estimated by the method of moments.
- **Knee rule (F3, F7, LINK).** Intervals where the curve's slope d ln P / d ln x exceeds s* give no evidence.

## 5. Choice of definitions (day 3, against the day-2 curve)

Definitions are tried in registry order. For knee fields each one is tried with s* = none, 5, 3, 2, in that order.
The first that passes the day-3 check is chosen:

- for a continuous field, the bias check at 90% (section 7);
- for a count field, the count check (section 7).

If none passes, the primary is kept with no knee and is judged as it is. `analysis.choice_rule: go_column` is the
plan's rule; open choice C1 in section 11 offers `kill_column` instead.

## 6. Freeze (early day 4, before day 4 is opened)

- **Frozen curves:** the chosen definitions, refitted on days 2–3.
- **CUSUM model**, from the day-3 residuals of the day-2 curve (one model per node or link):
  - lag-1 autocorrelation ρ (clipped to [−0.5, 0.95]);
  - innovations u = e_t − ρ e_{t−1};
  - innovation SD σ_u per load bin, from the MAD rescaled by a Student-t fit with the tails df shared across bins
    (df ≥ 2.5; above 200 counts as Gaussian);
  - weights: each bin's share of FA-set intervals that carry evidence.
- **Deployed increments.**
  - Continuous fields: ℓ = d_b·(clip(u/σ_u(b), ±3) − d_b/2), with d_b = (1 − ρ)·Δ₀/σ_u(b).
  - Count fields: the negative-binomial LLR for a rate ratio r0 = 3, with the LLR's healthy mean floored at 0.1
    events per interval (amendment A3).
  - g = max(0, g + ℓ) and φ = g / ln 10. An interval without evidence holds g.
- **Threshold.** h0 is the smallest h whose time-weighted alarm rate Σ_b w_b / ARL_b(h) is at most 1/T.
  - ARL_b(h) comes from a Brook–Evans chain (600 states, 400 for counts) under the fitted model.
  - For count chains, which are step functions of h, the solver returns the first point that meets the target.
  - T = 9 × 60,480 intervals: one false alarm per monitor–target pair per week, split over the 9 CUSUMs. It is
    doubled for a split part.
  - The frozen threshold is h = 1.27 × h0.
  - An alarm re-arms when φ falls below k − 1.
- **Recorded references:**
  - the noise SD of the day-3 residuals;
  - excursions at k = 2 and 3 on day 3, with their exposure;
  - the chain-predicted excursion counts (the k = 2–3 cross-check of the threshold model);
  - the false-alarm ratio go line (section 7).
- The day-3 reference is in-sample for the CUSUM scale, because the model is fitted on day 3. This biases the
  test/reference ratio up by a few percent (3–12% in simulation); the bias-equivalent line (A2) absorbs it.
- `frozen/model.json` records:
  - the SHA-256 of `ktlib/**/*.py`, `bin/*` and `node/*`, and of the configuration;
  - the git commit;
  - x100 per node;
  - the append-only ingest log.
- `frozen/model.sha256` holds the model's own hash. Commit both at once: `kt ingest` refuses a test day until the
  model is committed.

## 7. Checks on the held-out day(s)

Days 4 (and 5) are judged against the days 2–3 curves. Two-sided intervals are at 90% on the first verdict and 95%
at confirmation; the same level `ci` is used one-sided for upper and lower bounds.

**Bias (continuous).** The statistic is the mean of winsorised residuals per node and load bin, using the training
bounds of the bin.

- *Interval:* 1,000 segment-bootstrap replicates. Each replicate resamples the training segments (and refits every
  node's curve, so curve error is included) and the test segments.
- *Go:* the pooled interval (mean over nodes) lies inside ±0.10 Δ₀ in every claimable bin, and every node's point
  estimate lies inside ±0.15 Δ₀. Only node-bin cells with at least 20 intervals are judged.
  - For a peer-relative definition the pooled mean is zero by construction, so the pooled condition is replaced by
    "every node's interval inside ±0.15 Δ₀" (amendment A5).
- *Kill:* some node-bin cell is beyond ±0.20 Δ₀, by a one-sided z-test with the bootstrap SE, Holm-adjusted over all
  node-bin cells at α = 0.10.
- A bin is *claimable* when its coverage is at least 0.80.

**Counts.**

- R = Σ observed / Σ expected over nodes and the test day(s). This is the time-weighted mean observed count over
  the time-weighted mean expected count. Per-bin ratios are not used, because single events would dominate them on
  sparse fields. The bootstrap is as for bias.
- *Cost:* the alarm rate at h0 under misfit R, as a multiple of the per-CUSUM budget 1/T. This is amendment A3:
  measured against the budget, not against the field's own rate, so sparse fields are judged meaningfully.
- *Go:* the cost at the upper bound of R is at most 11.4×, the cost of a 0.1 Δ₀ bias.
- *Kill:* the cost at the lower bound of R is at least 118×, the cost of a 0.2 Δ₀ bias.

**Noise (continuous).**

- The statistic is the pooled, time-weighted within-bin SD of the winsorised residuals, compared with the day-3
  reference.
- *Go:* a ratio of at most 1.10. There is no kill line.

**False alarms.** The deployed CUSUMs run over the test FA set.

- *Ratio line:* excursions at k = 2 on the test day(s) over day 3, with a conditional-binomial (Clopper–Pearson)
  upper bound.
  - *Go:* the upper bound is at most the ratio go line. Under amendment A2 the line is max(1.3, the k = 2 excursion
    ratio that a 0.1 Δ₀ bias causes under the frozen model); `fa_check.ratio_go_mode: fixed` restores the plan's 1.3.
  - If day 3 has fewer than 10 excursions at k = 2 across the field's CUSUMs, the ratio line is n/a (A3).
- *Implied rate:* the rate at the frozen h under the measured per-bin mean and SD of the standardised innovations
  and the measured tails, as a multiple of the budget, time-weighted over units. Count fields use the count check's
  bounds of R: the upper bound for go, the lower bound for kill.
  - *Go:* at most 2.0.
  - *Kill:* even at 1.70 × h it exceeds the budget.

**Detection (continuous).**

- A shift ln(1/(1 − s)), for s = 10, 25 and 50%, is added to the held-out residuals from 200 random onsets per unit
  (seed 4242). Onsets must be followed by 60 contiguous intervals.
- T_D runs from onset to φ ≥ k at the frozen h. A window of 600 s is used; beyond it the onset counts as censored.
- *Go:* a median T_D of at most 120 s at 25%.
- *Kill:* a median T_D above 120 s at 50%.
- Count fields are n/a here; they are judged on the real faults.

**Coverage.**

- Coverage is the share of usable test intervals that carry evidence (valid value, in range, knee-ok).
- Below 0.95 overall, the field is conditional.
- Below 0.80 in a bin, no claim is made in that bin.

## 8. Real faults (fault day, day 6 by default)

The episode matrix and order are in `ktlib/episodes.py` (18 per arm). The fault sizes are those of the
configuration.

- **Shift.** The residual mean over fault minutes 2–5 (the first 60 s are skipped) minus the mean over the 5-minute
  baseline. Only intervals wholly inside each window are used.
  - The SE uses an AR(1) factor (1+ρ)/(1−ρ).
  - The 60% episodes of n02 and n03 are pooled: the mean of their shifts, or for count fields, their pooled counts.
- **Go:** a one-sided 90% lower bound of at least 1.0 Δ₀ at both 60% and 85%. For a count field, a
  conditional-binomial lower bound on the rate ratio of at least 3.
- **Kill:** a lower bound below 0.75 Δ₀ (counts: 1.82) at both loads.
- **Single-level faults** (large CPU, disk delay) are judged at 60% alone.
- **T_D.** The frozen CUSUM runs from the baseline start; T_D is censored at 300 s and summarised by the
  Kaplan–Meier median.
- **Side checks:** field 3 must not move under the memory hog, and alarms on non-target nodes are logged.

## 9. Verdicts

- **kill**: any check of the field meets its kill column.
- **go**: every check meets its go column, coverage is at least 0.95, and the field uses the primary definition
  with no knee.
- **conditional**: anything else that is not killed.
- **undecided**: the field has no data or model.

Confirmation re-judges conditional fields, unchanged, on pooled days with 95% intervals. The pooled days must include
at least one day the first verdict did not use (days 4–5 after a one-day verdict).

- **go (confirmed)** if every check meets its go column.
- **kill** if it fails the go column and a stable field would pass this pooled test with probability ≥ 0.9.
- **undecided** otherwise; up to two more healthy days may then be added.

P(pass | stable) comes from the run's own bootstrap (`ktlib/analysis/oc.py`):

- The replicates, re-centred at zero, stand for point estimates under no bias.
- They use the interval widths and the rule (pooled or peer) that the check actually applied, so row counts, curve
  error and cross-node correlation are all included.
- The result is multiplied by the false-alarm-ratio pass probability.

**Final verdict** (`stages/final.json`, the report's headline): the healthy-day verdict after confirmation,
combined with the field's real-fault checks.

- A real-fault kill kills the field, and its fault type leaves the claims.
- A real-fault result between the columns makes a go conditional.

**Resources** (cpu: F2–F4; memory: F5; disk: F7; network: F10, F11, LINK, LINKR):

- A resource with no field at go or conditional is dropped.
- If F2 and F3 are both killed, stop and redesign before any campaign.

## 10. Sample-size rule (after day 2)

For each primary continuous field, `kt power` simulates P(go | stable) of the bias check. It uses the field's day-2
values, with two training days:

- noise per bin;
- lag-1 autocorrelation;
- usable intervals per bin;
- the measured correlation between nodes.

The test days are the smallest number k (1–4) for which the worst field reaches 0.9:

- k = 1 is day 4, and day 5 confirms.
- k = 2 is days 4–5; a confirmation then needs an added day.
- k = 3–4 add healthy days 6–7 before the faults, which move to day 8 (`--day 8`).

Day-2 residuals are in-sample, so noise is slightly understated.

## 11. Day-0 amendments and open choices

The plan document (`docs/SIG-phi_Kill_Test_Plan.md`) was written before the code. Building, dry-running and an
independent review of the code found the following. Accept or revert each before tagging `killtest-prereg`. Every
amendment and choice is one setting; the table gives the setting, the default (the amendment) and the value that
reverts to the plan. `ktlib/config.py` refuses any other value.

| Item | Setting | Default | Revert to the plan |
| --- | --- | --- | --- |
| A2 | `analysis.fa_check.ratio_go_mode` (config/killtest.yaml) | `bias_equivalent` | `fixed` |
| A3 | `analysis.count_llr_min_mu`; `analysis.counts.cost_reference`; `analysis.fa_check.min_ref_excursions` | `0.1`; `budget`; `10` | `0`; `own_rate`; `0` |
| A4 | `analysis.centre_curves` | `true` | `false` |
| A5 | `analysis.bias.peer_rule` | `node_interval` | `pooled` |
| A6 | `kt_fio_file` (infra/ansible/vars/killtest.yml) | `/var/lib/sigphi-kt/kt-fio.dat` | a path on the data file system, e.g. `/var/lib/cassandra/kt-fio.dat` |
| A7 | `analysis.exclude_hotspot_coordinator` | `true` | `false` |
| A8 | `arms.dedicated.droplet_size` (config/killtest.yaml) and `dedicated_size` (infra/terraform-killtest) | `c2-2vcpu-4gb` | `c-2` |
| A9 | `losetup` in the campaign's `infra/ansible/roles/cassandra/templates/cass-delay-setup.sh.j2` | `--direct-io=on` | without it (buffered loop, as in the campaign baseline commit) |
| C1 | `analysis.choice_rule` | `go_column` (the plan) | option: `kill_column` |
| C2 | `kt_jolokia_checksum` (infra/ansible/roles/kt_jolokia/defaults/main.yml) | empty | pin `sha256:<hash>` (no revert) |

- **A2 – false-alarm ratio line.**
  - *Problem:* under the deployed design (ρ = 0.5, σ = 0.1, prewhitened d = 1.66), excursions at k = 2 multiply by
    1.58 for a 0.05 Δ₀ bias, 2.46 for 0.1 Δ₀ and 2.14 for noise +10%. The plan's fixed go line of 1.3 is therefore
    stricter than its own bias and noise lines.
  - *Problem:* with about 47 excursions per day for a node field (3 CUSUMs), a perfect field has an upper bound
    ≤ 1.3 with probability only 0.45 (0.67 for a link field).
  - *Fix:* the line is the bias-equivalent ratio, about 2.5, and at least 1.3. This keeps "go means as good as a
    0.1 Δ₀ bias" and gives P(pass | perfect) ≈ 0.99.
  - Revert: `analysis.fa_check.ratio_go_mode: fixed`.
- **A3 – sparse counts.**
  - *Problem:* drops and per-link retransmits have healthy means of 10⁻⁴–10⁻² events per interval. The CUSUM's
    downward drift per interval is then far below one Brook–Evans cell, so thresholds and rates are numerically
    meaningless.
  - *Fix:* the LLR uses max(μ₀, 0.1). A sparse field alarms on bursts (several events within seconds), never on
    single events.
  - *Fix:* the count cost is measured against the budget.
  - *Fix:* the k = 2 ratio line is n/a below 10 reference excursions.
  - Revert, part by part: `analysis.count_llr_min_mu: 0`, `analysis.counts.cost_reference: own_rate` (cost relative
    to the field's own in-control rate; undefined when that rate is 0, which then reads as conditional),
    `analysis.fa_check.min_ref_excursions: 0`.
- **A4 – centred curves.** A median curve leaves a non-zero mean residual whenever ln P is skewed. The CUSUM and the
  bias check both assume mean-zero in-control residuals, so a perfectly stable but skewed field would read as bias.
  The fix is the centring of section 4. Revert: `analysis.centre_curves: false`.
- **A5 – peer bias rule.** Peer-relative residuals average to zero over the arm's nodes, so the pooled line would
  always pass. Section 7 replaces it with a per-node interval rule. That rule is harder, at roughly 1.4× the noise,
  and the OC reports it. Revert: `analysis.bias.peer_rule: pooled` (the operating characteristic follows the rule).
- **A6 – disk co-tenant outside dm-0.**
  - *Problem:* the plan puts the fio file "on the data file system", which is the dm-delay device whose counters
    field 7 reads. fio's own reads would then count as Cassandra's I/O. They raise field 7's x, often out of the
    learned range, so there is no evidence, and their latency dilutes the mean.
  - *Fix:* the co-tenant file sits outside dm-0, on the same physical disk (`/var/lib/sigphi-kt/kt-fio.dat` when
    dm-0 is a loop file on the root disk). `kt-fio-baseline.sh` measures the IOPS on that device and checks that it
    shares dm-0's physical disk.
  - Revert: set `kt_fio_file` in `infra/ansible/vars/killtest.yml` to a path on the data file system. The
    baseline script then records `cotenant_on_dm: true`.
- **A7 – hotspot coordinator.**
  - *Problem:* the coordinator rotates n01 → n02 → n03 over days 2–4, so the day-4 coordinator has no training
    example of coordinating everything.
  - *Fix:* its own hotspot intervals are left out of curve fitting and of the bias, noise and count checks. They stay
    in the false-alarm replay, as deployment would see them. The rule is applied when the interval tables are
    loaded, so the setting takes effect without a new ingest.
  - Revert: `analysis.exclude_hotspot_coordinator: false`.
- **A8 – dedicated arm on c2-2vcpu-4gb (50 GB disk) instead of c-2 (25 GB).**
  - *Problem:* the campaign's data device is ext4 inside a 20 GB sparse file on the root disk
    (`/var/lib/cassandra-backing.img`), mounted without discard. The file keeps every block ext4 has ever written,
    so under compaction it grows toward its full 20 GB. On the c-2's 25 GB disk, which also holds the OS, the 2 GB
    swapfile, logs and the raw data, it does not fit: the root disk would fill, the loop device would fail its writes
    and Cassandra would stop (`disk_failure_policy: stop`). The disk guards read only the 20 GB loop file system, so
    none of them would fire.
  - *Fix:* the dedicated arm runs on c2-2vcpu-4gb ("CPU-Optimized 2x SSD"): the same 2 dedicated vCPUs and 4 GB, with
    a 50 GB disk, offered in fra1 (DigitalOcean API, 2 October 2026). The set costs $0.478 an hour instead of $0.455,
    about $60 for 126 hours instead of $57.
  - *Also:* the collector reports the root disk (the file system that holds the loop file) as well as the data file
    system. The stop rule and `kt-health` judge the fuller of the two: the higher used fraction and the lower free
    space, so they are never less strict than before. The day-1 disk budget also checks the root disk, with the loop
    file counted at its full size.
  - Revert: `c-2` in both settings (the plan's hardware table); the root-disk budget check then fails on d01–d03.
- **A9 – direct I/O on the data device's loop file (a change to the campaign repository).**
  - *Problem:* the campaign's cassandra role attaches the backing file of the dm-delay data device
    (`/var/lib/cassandra-backing.img`, on the root disk) to a loop device without direct I/O. Reads that miss
    Cassandra's page cache can then be served from a second page cache, that of the backing file, so dm-0's latency
    (field 7) and the added dm-delay are not measured against the disk. The plan's day-1 list requires direct I/O
    for a loop-backed data device, and `kt-probe fio` checks it.
  - *Fix, at the source, so that the kill test checks the setup the campaign will run:*
    `losetup --find --show --direct-io=on` in `infra/ansible/roles/cassandra/templates/cass-delay-setup.sh.j2`
    (campaign repository, outside `killtest/`).
  - The day-1 check is unchanged: if the kernel cannot use direct I/O on these disks, `kt-probe fio` fails on day 1
    and the decision is taken then.
  - Revert: remove `--direct-io=on`; the loop is then buffered, as in the campaign baseline commit.
- **Sealing, enforced by the code.**
  - `kt ingest`:
    - never reads raw files beyond the last requested day (planned step ends);
    - refuses when no runner steps exist for the requested days;
    - appends every call to `work/ingest_log.jsonl`;
    - refuses a test day until `frozen/model.json` is committed;
    - keeps confirmation days sealed until the verdict on the test days exists.
  - `kt freeze` refuses after any ingest of day ≥ 4 (it reads the log, not only the current tables), and refuses to
    overwrite a model without `--force`, which is recorded.
  - Later stages refuse when the code (`ktlib`, `bin`, `node`), the configuration, the model file or x100 changed.
  - Stage files are never overwritten silently: earlier runs go to `stages/history/`, and the report counts them.
  - `--reps` other than 1,000, and `--unsealed-ok`, are refused outside synthetic dry runs.
- **Known blind spot.** The F7 "slave" alternative reads the device under dm-0, which dm-delay does not slow. If day 3
  chooses it, the disk-delay fault check fails by construction and that fault type leaves the claims.
- **Infrastructure.** The plan's "killtest.tfvars profile" of the campaign's Terraform module is replaced by a
  standalone configuration (`infra/terraform-killtest/`: own VPC 10.130.0.0/20, firewall and project; Ubuntu
  24.04 as in the campaign). The campaign module has one size for every Cassandra node and fixed names, and would
  overwrite the campaign's inventory. Ansible reuses the campaign's roles and variables, with the kill-test values
  loaded last (`infra/ansible/vars/killtest.yml`); the playbook's checks confirm the result on the hosts.
- **Implementation choices the plan left open** (all above):
  - time-based segments shared across nodes;
  - winsorised statistics;
  - rate-averaging over load bins for thresholds (alarms come from short excursions within one 8-minute step);
  - count fields judged on real faults only for detection;
  - single-level faults judged at 60%.
- **Open choice C1 – day-3 choice rule.**
  - *Problem:* on day 3 the curve has one training day, so the check has less power than on day 4. A stable primary
    then fails it more often than it will on day 4, and an alternative is chosen by noise. That makes the field
    conditional, though it is usually confirmed later.
  - In the quarter-scale synthetic dry run, 4 of 18 stable field-arms switched; at half scale, none did.
  - *Option:* `choice_rule: kill_column` keeps a definition unless day 3 shows it broken, which cuts these switches to
    the kill column's error rate.
  - The plan's rule is the default.
- **Open choice C2 – Jolokia version.** The 1.7.2 JVM agent is assumed. Pin the jar's SHA-256 in
  `infra/ansible/roles/kt_jolokia/defaults/main.yml` (`kt_jolokia_checksum: "sha256:<hash>"`), after checking the
  download against Maven Central's published `.sha1` and that its manifest names `Premain-Class:
  org.jolokia.jvmagent.JvmAgent`.

## 12. Seeds

- Day plans: `schedule.day_seeds` (days 2–7).
- Analysis randomness: `analysis.detection.seed` = 4242, salted per stage, arm and field with MD5 (not Python's
  per-process hash).
- Synthetic dry run: seed 7.

## Deviations

Dated entries: what changed, why, which data were already open.

- **2 October 2026 (day 1, before the healthy run): swap off on the six Cassandra nodes (first `vm.swappiness`
  60 → 1, which did not hold; then swap off).**
  - *Why:* the first calibration (13:36–14:12) failed every hold on both arms on the pre-registered client
    p99 < 100 ms: whole-hold p99 of 125–1,446 ms at 70, 60 and 50% of S, while every hold reached its offered rate.
    The tails came from GC pauses: on each node about one pause every 5 s (median about 40 ms, p90 67–98 ms) and
    G1 Remark pauses of 0.4–1.1 s, with 93–124 MB of Cassandra's memory in swap (Cassandra's mlockall at start-up
    does not cover memory allocated later, such as thread stacks). Cassandra's production advice is to disable
    swap, or to set `vm.swappiness=1` where a swapfile stays.
  - *Step 1, about 14:25: `vm.swappiness` 60 → 1* in the campaign's `infra/ansible/roles/common/templates/sysctl.conf.j2`
    and in the nodes' `/etc/sysctl.d/90-sigphi.conf`, applied live (`sysctl -w`); `swapoff -a && swapon -a` emptied
    swap (202–229 MB → 0 MB). It did not hold. The kernel (Ubuntu 24.04, 6.8.0-142-generic) runs the
    multi-generational LRU (`/sys/kernel/mm/lru_gen/enabled` = 0x0007), which went on evicting Cassandra's cold
    anonymous memory while its memory-mapped SSTables were re-read: under load Cassandra's `VmSwap` was back to
    111–124 MB within 10 minutes (swap used 161–248 MB per node). The re-run's first hold (70% of S) failed again:
    p99 1,041 ms on the shared arm (one 8-second stall with CPU steal up to 17%, swap-ins, and n03 near 100% CPU)
    and 256 ms on the dedicated arm, with Remark pauses of 0.45–0.65 s on every node. That run was stopped.
  - *Step 2, about 14:45: swap off.* `swapoff -a` on n01–n03 and d01–d03, and the `/swapfile` line in `/etc/fstab`
    commented out, so swap stays off after a reboot. Swap total 0 MB and Cassandra's `VmSwap` 0 on every node. The
    swapfile stays on disk, swappiness stays 1, the 1 GB heap and the on-heap memtables are unchanged, and Cassandra
    was not restarted (same PID and start time). The campaign's roles change only in the swappiness line.
  - *Data already open:* none from the healthy days; only day-1 populate, probe and calibration data. The
    calibration is re-run with the same saturation estimates (`--skip-saturation` 3595 shared, 6546 dedicated); the
    outputs of the two failed runs stay on w1 and w2 (`/var/lib/sigphi-kt/calibration/<arm>-run1`, `<arm>-run2`).
  - *For the kill test's own faults:* the memory hog does not need swap. It runs with `MemorySwapMax=0`, takes
    MemAvailable − 300 MB and squeezes the page cache, which F5 counts as major faults. Without swap, F5's swap-in
    term and the alternative "swap-ins + anonymous refaults" stay at or near zero.
  - *For the campaign (recommendation):* turn swap off as well (Cassandra's first-choice production advice; on this
    kernel swappiness 1 alone does not keep Cassandra out of swap), together with a re-check of its memory-fault
    severities: its sysctl comment said the mem fault relies on the 2 GB swapfile being used under `memory.high`
    pressure, and without swap that fault reclaims page cache instead. Until then its template sets only
    `vm.swappiness = 1`.
- **2 October 2026 (day 1, before the healthy run): calibration fallback ladder extended below 50% of S
  (procedure only).**
  - *What changed:* `calibration.fallback_fractions` in `config/killtest.yaml`, from `[0.6, 0.5]` to
    `[0.6, 0.5, 0.45, 0.40, 0.35, 0.30]`. No criterion changes: a hold still counts as sustained only with achieved
    ≥ 99% of offered, pending compactions not rising and client p99 < 100 ms, and S is kept (`--skip-saturation 6546`).
  - *Why:* with swap off (entry above) the shared arm sustained 70% of S (p99 81 ms), but the dedicated arm failed 70,
    60 and 50% of S (p99 203, 137 and 119 ms) while its GC pauses stayed at or below 121 ms. Its latency fell steadily
    with the load, so its limit is load, not pauses, and its closed-loop estimate S (6,546 op/s) overstates what it
    sustains. The plan defines 100% as the highest client rate the arm sustains for 10 minutes; searching lower finds
    that rate instead of stopping at 50%.
  - *Effect:* only the dedicated arm is calibrated again; kt-calibrate runs its ladder from the top (70%, then the
    fallbacks in order). The shared arm's result (100% = 70% of S) is unchanged: it never reached a fallback.
  - *Data already open:* none from the healthy days; only day-1 calibration data.
- **2 October 2026 (day 1, before the healthy run): major compaction on all six nodes, and the healthy run starts at
  least 2 hours after it.**
  - *What changed:* after both arms were calibrated, `nodetool compact -s keyspace1 standard1` (split output) on
    n01–n03 and d01–d03, as detached units, until no compaction is pending anywhere. Then `kt-probe faults` and
    `kt-probe static` (with the capacity files) are re-run on both arms. The 96-hour run starts at the first whole
    hour at least 2 hours after the compaction finished: the plan's settling rule after the populate, applied to the
    compaction. Day 1, so rule 4's ban on hand compaction (days 2–5) does not apply.
  - *Why:* the calibrations' overwrites (one run on the shared arm; four on the dedicated arm, at higher rates) were
    spread over SSTables that size-tiered compaction had not merged: 5 SSTables and 4.4 GB on disk per shared node,
    10 SSTables and 7.7 GB per dedicated node, for about 2.75 GB of distinct data per node. On the dedicated arm a read
    merged versions from several SSTables (7.7 disk reads per client read, against 1.8 on the shared arm; 1.06 major
    faults per request before any fault), so its day-1 memory-hog probe failed (field 5 ×1.4; the probe requires ×2),
    and the disk-budget projection (five times the on-disk size) failed on both arms (105–109% shared, 181–186%
    dedicated). The compaction gives both arms the same clean starting state.
  - *Why `-s`:* split output leaves SSTables in size tiers instead of one 2.75 GB SSTable that size-tiered compaction
    would not touch again for days, so compaction during the run is closer to its steady state.
  - *Second pass:* the first `-s` pass (18:16:56–18:25:58) sized its output files from the input estimate (about
    7.7 GB on the dedicated nodes, 4.4 GB on the shared nodes), which left one 2,529 MB SSTable on each dedicated node
    and 2,088 + 440 MB (n03: 2,170 + 358 MB) on the shared nodes. A second `nodetool compact -s keyspace1 standard1` on
    all six nodes, with the input now equal to the data, splits into tiers of about 1.25, 0.63 and 0.31 GB and so on;
    the layouts are checked to be the same on all six nodes before the probes, and the 2-hour settling time counts
    from the end of this second pass.
  - *Calibrations kept:* both were measured before the compaction. The dedicated arm's 100% (1,964 client op/s, 30% of
    S) was measured with 10 SSTables and is conservative: its healthy run covers less of its high-load range than
    intended. The shared arm's (2,516 client op/s, 70% of S) was measured with 5 SSTables.
  - *Data already open:* none from the healthy days; only day-1 data.
- **5 October 2026 (day 4, before `kt choose` and `kt freeze`): no confirmation day with k = 4 (clarification; no rule
  or code changed).**
  - *What:* `kt power` (`work/stages/power.json`) recommends `test_days` 4 (`extra_days` 2, `reached` false), so the
    first verdict uses days 4–7 (section 10: healthy days 6–7 are added and the faults move to day 8). Section 9
    requires the pooled confirmation days to include at least one day the first verdict did not use. Days 4–7 are all
    the verdict's and day 8 is the fault day, so no confirmation day is left: `kt confirm` is not run, and fields the
    verdict leaves conditional are reported as conditional. `stage_confirm` already refuses days the verdict used
    (`ktlib/analysis/stages.py`), so the code is unchanged.
  - *Why:* section 10 names a confirmation day for k = 1 (day 5) and an added day for k = 2, but says nothing for
    k = 3–4. Re-judging days 4–7 at 95% would re-test the verdict's own data, not confirm it on new data.
  - *Data already open:* days 2 and 3 (training and choice days), ingested on 4 and 5 October. No test day (4 or later)
    has been ingested or read.
- **5 October 2026 (day 4, after the first `kt choose`, before `kt freeze`): a definition with no variation on days
  2–3 is skipped at the choice; a field left without an informative definition is undecided.**
  - *What changed:* `kt choose` skips a definition when any of its parts is constant over every usable, valid
    interval of days 2–3; for a count part, that means no event at all. It then goes on to the next definition in the
    pre-registered order (section 3). If every definition of a field is skipped, the field gets no curve and no CUSUM
    at the freeze and is reported as **undecided** (section 9: "the field has no data or model"), not go. If no
    informative definition passes the day-3 check, the first informative one is kept (the primary, unless it was
    skipped). Code: `ktlib/analysis/stages.py` (`_uninformative`, `stage_choose`, `stage_freeze`, `judge_field`,
    `stage_faults`), `ktlib/analysis/gate.py` and the printout of `bin/kt choose`; commit 77a836d. No threshold, alternative,
    order of alternatives, interval level, load bin or false-alarm budget changes; each CUSUM's share of the budget
    (`|C|` = 9) stays as it was.
  - *Why:* the first `kt choose` (11:18–11:30 UTC) chose F5 = `swapanon` on both arms, and F10 passed with its primary,
    both on a count of zero (day-3 check ratio 0.0, `mult_hi` 0.0). Over the usable intervals of days 2–3 (41,806 on
    the shared arm, 42,021 on the dedicated arm), swap-ins plus anonymous refaults, and interface drops plus errors,
    are 0 on all six nodes. A count with no events has a zero rate on both days, so it passes the day-3 check whatever
    it could detect: the pass carries no evidence. For `swapanon` this follows from the swap-off deviation of
    2 October, which said this alternative would stay at or near zero; the memory hog (`MemorySwapMax=0`) cannot
    raise it either. The four `ConstantInputWarning` lines of that run come from exactly these fits: the curve
    direction of a zero rate, in 12 unit fits (F5/`swapanon` and F10/primary on n01–n03 and d01–d03).
  - *Effect:* F5 goes on to `filerefault` (non-zero in 41,105 of 41,106 shared and 41,903 of 41,903 dedicated
    intervals), then `cgmajor`. F10 has a primary only, so it is undecided on both arms; it is not the target of any
    real fault (`ktlib/episodes.py`, `TARGETS`: net → F11, LINK), and the network resource keeps F11, LINK and LINKR.
    Every other field follows the same path as in the first run (the same per-field seeds, nothing skipped), so its
    choice is unchanged. The first run's output is kept as `work/stages/choose.run1.json`.
  - *Data already open:* days 2 and 3 only, including the first choice's day-3 check results. No test day (4 or
    later) has been ingested or read. The rule was written after the first choice, but it depends only on whether a
    definition varies at all, not on any check's result.
- **9 October 2026 (day 8, during `kt-faults run --day 8`): c0 ran the pre-deviation `gate.py`, so the gate of
  episodes 1 and 2 crashed; c0 was brought to the frozen code at 12:33:52 UTC.**
  - *What happened:* the fault run started on c0 at 11:40:58 UTC (`kt-faults run --hosts … --work
    /opt/sigphi/results/killtest/work --day 8`, PID 32467). c0's `bin/kt`, `ktlib/analysis/gate.py` and
    `ktlib/analysis/stages.py` predated commit 77a836d (5 October deviation above): `gate.py` there had no skip for a
    field with no variant, and the frozen model has F10 = `None` on both arms, so every `kt gate` call ended in
    `StopIteration` (`gate.py`, line 65, `phi_from_frames`). `kt-faults` counts any non-zero exit as "φ not yet below
    1" and discards the output, so the gate of episodes 1 and 2 on both arms timed out after 15 minutes
    (`gate_wait_s` 928–929 s for episode 1; episode 2's gate 12:15:43–12:30:49 on the shared arm). Those episodes
    started anyway and are recorded with `gate_flagged: true`, as the plan provides for a timeout.
  - *Fix:* no code changed. c0's three files were replaced by their versions at the freeze commit 65c5f51 (sha256
    `bin/kt` 631d6941…, `gate.py` 84d7e4e5…, `stages.py` 9d8b16fd…); all 32 tracked files under `bin/`, `ktlib/`,
    `node/` and `config/` on c0 now match 65c5f51. The running `kt-faults` process was not touched: it imports only
    `ktlib.config`, `ktlib.remote` and `ktlib.episodes`, which were unchanged, and starts `bin/kt gate` as a new
    process at every poll. From episode 3 on, every gate is evaluated with the frozen code, as pre-registered.
  - *Why:* the 5 October deviation was committed and frozen but never copied to c0; only the laptop stages had used it.
  - *Data already open:* days 2–7 (ingested; verdict on days 4–7 written 8 October). Of day 8, only the gate's own
    output: two crash tracebacks (12:28 UTC) and one φ printout per arm at 12:34 UTC from the fixed gate
    (`max_phi` 22.30 shared, 34.25 dedicated, during episode 2's baseline load), which `kt-faults` computes at every
    poll anyway. No fault-stage statistic was computed. The treatment of flagged episodes is unchanged: `kt faults`
    carries `gate_flagged` into each episode record and does not use it in the summary or verdict.

## Amendment A10 (12 October 2026)

- **12 October 2026, after the kill test's verdict (8 October), fault checks (9 October) and the exploratory
  analyses EXPLORE-01 to -06: amendment A10, the confirmatory test.** It is in `AMENDMENT_A10.md`, next to this
  file. It redesigns the test after the kill test and pre-registers one confirmatory test on fresh droplets.
  - It changes no rule in this file and does not re-judge the kill test, whose verdict stands as pre-registered.
  - It governs the confirmatory test only. Its changes from this file are listed in its section 2 and in the
    exceptions in its section 4. Anything not listed there follows this file.
