# SIG-φ analysis pipeline

Offline replay of every detector from the recorded traces, the Chen–Toueg metrics of
`docs/PROTOCOL.md` §6, the pre-registered statistics of §7, the threshold sweeps of §5,
the figures, and `RESULTS.md` with the §10 sentence filled in. Python 3.10+, only
numpy / scipy / pandas / matplotlib / pyyaml (+ pytest for the tests).

```
analysis/
  sigcodec.py          28-byte signature encode/decode (ALGORITHM §1), pure functions
  detectors.py         one class per detector (ALGORITHM §2–§4.5): Timeout, PhiCassandra, PhiNormal,
                       PhiOob, Iaso, SigPhi, SigPhiRel (+ PeerRegistry, NormalAccrual, erfc, Q, phi_from_tail)
  replay.py            CLI + replay_campaign(): trace.jsonl (+ oob/echo) -> events.jsonl (ALGORITHM §0)
  metrics.py           T_D, censoring, λ_M / healthy time (incl. spike-single), T_M, T_MR, P_A, attribution
                       (per SIG-φ configuration), iaso-majority, overhead
  stats.py             BCa bootstrap, Wilcoxon, Holm, Kaplan–Meier, non-inferiority bound, permutation test, Wilson
  sweeps.py            threshold sweeps, SIG-φ / SIG-φ-rel sensitivity by replay (cached CSV), default-configuration rule
  plots.py             figures (PDF + PNG, Okabe–Ito palette, no titles)
  run_analysis.py      end-to-end driver, decision rules H1–H4 for both configurations, RESULTS.md from results_template.md
  make_synthetic.py    generates tests/synthetic/ (3 nodes, 7 episodes incl. one spike-single)
  tests/               pytest suite incl. Java/Python equivalence (skips without the jar)
```

## Commands

```bash
cd analysis && pip install -r requirements.txt

# regenerate the synthetic campaign (seeded; committed under tests/synthetic/)
python3 make_synthetic.py

# replay one campaign at the manifest's parameters (default out: <campaign>/replay/)
python3 replay.py --campaign /opt/sigphi/results/c1-2026-09-22 --out /tmp/replay-c1 --jobs 11
python3 replay.py --campaign tests/synthetic --out /tmp/r --detectors sigphi \
        --sigphi window=100,fusion=fisher,tau_s=3,gamma=0.5,threshold=6
python3 replay.py --campaign tests/synthetic --out /tmp/r2 --detectors sigphi sigphi-rel --sigphi-rel min_peers=2

# sweeps only
python3 sweeps.py --campaign tests/synthetic --out /tmp/sw --quick --jobs 4

# everything: replay -> metrics -> stats -> sweeps -> figures -> RESULTS.md
python3 run_analysis.py --campaigns /opt/sigphi/results/c1-* /opt/sigphi/results/c2-* /opt/sigphi/results/c3-* \
        --out ../results --sweeps full --jobs 11
python3 run_analysis.py --campaigns tests/synthetic --out /tmp/res --sweeps quick   # pipeline check

# tests (the Java equivalence test runs when ../detector/sigphi-core/target/sigphi-core-1.0.0.jar
# exists or $SIGPHI_JAR points at the jar; otherwise it is skipped)
python3 -m pytest tests -q
SIGPHI_JAR=/path/to/sigphi-core.jar python3 -m pytest tests/test_replay_equivalence.py -q
```

Results live in `/opt/sigphi/results/<campaign-id>/` on the controller (orchestration
README); `run_analysis.py` takes any number of campaign directories that contain a
`manifest.json`. `ground_truth.jsonl` is append-only: per `episode_id` the last `ok` line
wins, else the last line (`metrics.dedupe_ground_truth`).

## Amendment A1: `sigphi-rel`, spike-single, default configuration (PROTOCOL §11)

The detector set has seven keys: the six of PROTOCOL §5 plus `sigphi-rel`, the peer-relative
SIG-φ configuration of ALGORITHM §4.5 (same parameters as `sigphi` plus `min_peers`, default 3;
`replay.py` creates one `PeerRegistry` per monitor and passes it to every `SigPhiRel` instance).
The analysis treats the two as *configurations* of SIG-φ (`metrics.SIG_CONFIGS`) and evaluates
both against every hypothesis:

* **H1** — one 12-cell table per configuration (`tables/h1_cells.csv` has a `config` column and
  24 rows); the Wilcoxon p-values are Holm-corrected over the 24 cells *combined*; the curve
  condition is checked per configuration (`sweeps.curve_dominates`).
* **H3** — four rows, one per (configuration, spike kind): `sigphi/spike`, `sigphi/spike-single`,
  `sigphi-rel/spike`, `sigphi-rel/spike-single`, each with the pre-registered margin
  Δ = 1 mistake per monitor-hour, the one-sided 95 % bootstrap upper bound and the paired
  permutation p (`tables/h3.csv`). A configuration "passes H3" only if both of its rows hold.
  `tables/h3_coordinator_split.csv` separates spike-single mistakes on the coordinator from those
  on the other nodes (appendix bookkeeping of A1 change 3).
* **H4** — attribution accuracy for both configurations (`tables/h4.csv`,
  `tables/confusion_<config>.csv`; `confusion.csv` stays the sigphi matrix).
* **H2** is unchanged (the signature is the same for both configurations).
* **Default configuration rule** (`sweeps.default_configuration`, PROTOCOL §11 A1): the two
  configurations are compared *directly* — no baseline is involved. Every sweep point carries
  `lambda_M_spike_union` (mistakes in spike ∪ spike-single windows per healthy monitor-hour of
  those windows); for each configuration the curve of median fail-slow T_D against that λ_M is
  reduced to its lower envelope and interpolated on the common grid `{0} ∪ 20 log-spaced points in
  [0.01, 2] h⁻¹` (`sweeps.DEFAULT_RULE_GRID`; λ_M = 0 is the best T_D with no spike mistakes).
  `sigphi-rel` becomes the default iff its interpolated T_D is strictly lower at every grid point
  where both envelopes are defined (at least one such point); any tie, any point where `sigphi` is
  lower, no overlap of the two λ_M ranges, or no sweeps (`--sweeps none`) gives `sigphi` and a flag.
  RESULTS.md states the chosen default in its own section, fills the §10 sentence with the
  default's X / D / U / Z (the sentence carries both spike kinds' D and U) and reports the other
  configuration as an ablation in every decision row; the grid comparison is written to
  `tables/default_rule_points.csv`; `summary.json` carries `default_configuration`,
  `ablation_configuration`, `default_rule` (counts, grid, points, description), `H1_by_config`,
  `H3_rows` (four entries), `H3_by_config`, `H4_by_config`, `D_single` / `U_single` and
  `n_spike_episodes`.

`spike-single` episodes (`fault: "spike-single"`, `target` = the healthy coordinator) are treated
exactly like `spike` episodes: their windows are healthy time and every T→S inside them is a
mistake. They get their own healthy-time category `spike_single` (code 5, same precedence as
`spike`) so that λ_M and P_A tables show `spike` and `spike_single` as separate columns;
`metrics.spike_episodes()` returns both kinds (filter with `kinds=`) and `spike_mistakes()` adds
`spike_kind`, `coordinator`, `mistakes_coord` / `mistakes_other` and `pair_seconds_coord` /
`pair_seconds_other` (NaN for cluster-wide spikes).

Sweeps: `sigphi-rel` is swept over the same threshold grid and the same one-factor-at-a-time axes
as `sigphi` (fusion, window, τ, γ) plus `min_peers ∈ {2, 3, 5}`; in `--sweeps quick` its
non-threshold grid is reduced (fusion max/fisher, min_peers 2/3/5 at the default window/τ/γ) so
the test grid stays under a minute. Figures: `sigphi-rel` uses the same vermillion hue family as
`sigphi` but a darker dashed line with filled triangles (hatched boxes in the boxplots);
`fig_sensitivity` gains a fifth panel for `min_peers`; `fig_spike_kinds` shows mistakes per
monitor-hour per detector during the two spike kinds side by side; the confusion heatmap is
drawn for the default and for the ablation (`fig_attribution_confusion_<ablation>`).

The synthetic campaign has a seventh episode, `spike-single` through coordinator `n02`, in which
only n02's `cpu_psi` rises (no fault, no timing change); the first six episodes keep their exact
timing. On three nodes the peer median of `sigphi-rel` never applies at `min_peers ≥ 2` (each
monitor has one peer per target), so `sigphi` and `sigphi-rel` coincide there at the defaults —
the equivalence test lowers `min_peers` to 1 to exercise the subtraction.

## Outputs of `run_analysis.py --out results/`

| Path | Content |
| --- | --- |
| `RESULTS.md` | filled template: validity check (≥ 90 % ok episodes), default configuration, §10 sentence, H1–H4 decisions for the default and the ablation, per-cell tables (two H1 tables, four H3 rows), figure list, flagged cells |
| `summary.json` | machine-readable decisions and X / Y / Z for the default, plus per-configuration and per-spike-kind entries |
| `tables/*.csv` | every table (td_pairs, td_episodes, h1_cells, mistakes*, query_accuracy*, spike_mistakes, h3, h3_coordinator_split, h4, pa_spike, attribution_*, confusion, confusion_<config>, overhead, monitor_compute, curves, sweep_points, agreement, validity) |
| `figures/*.pdf, *.png` | curves per resource + overall, T_D boxplots per cell, attribution confusion heatmaps (default + ablation), overhead bars, spike-kind bars, SIG-φ sensitivity family (incl. min_peers), Kaplan–Meier curves for flagged cells |
| `replay/<campaign>/nodes/<m>/events.jsonl` | replayed events at manifest parameters (reused on the next run unless `--force`) |
| `sweeps/<campaign>/points_<mode>.csv` | sweep cache |

If the campaign directory contains the nodes' online `events.jsonl`, the replayed samples
are compared with them and the agreement is reported (PROTOCOL §8 requires ≥ 99 %;
lower values are flagged). `--use-online` analyses the online events instead of replaying.

## Runtime expectations

Measured on the synthetic campaign (3 monitors × 2 targets × 33 min): full replay of all
seven detectors ≈ 6 s single-core, i.e. ≈ 0.5 ms per target-second. A real campaign
(12 monitors × 11 targets × 6 h ≈ 2.9 M target-seconds) therefore takes ≈ 20–25 min
single-core, 2–4 min with `--jobs 11` (one process per monitor; ~1 GB RAM for the
sample DataFrame of one campaign). `run_analysis.py` processes campaigns one after the
other and keeps only the per-episode tables in memory.

Sweeps replay the campaign once per (config, threshold) for the trust-gated detectors
(phi-normal, sigphi, sigphi-rel) and once per config for the gate-free ones (timeout, phi-cassandra,
phi-oob, iaso — their transitions for every threshold are derived from one recorded
level series). `--sweeps full` = §5 thresholds with SIG-φ one-factor-at-a-time around
the default (≈ 370 gated replays per campaign for sigphi, ≈ 370 more for sigphi-rel with the
min_peers axis; several hours on 12 cores);
`--sweeps factorial` = the full 3 × 4 × 3 × 3 × 31 SIG-φ grid (3348 replays per
campaign; days — run it on a subset of monitors or thresholds if needed); `--sweeps
quick` is the small grid used by the tests (< 1 min on the synthetic data).

## How to add a detector

1. `detectors.py`: subclass `Detector`, set `key`, implement `_arrive(t, sig, prev_state)`
   (update state from a heartbeat arrival; `prev_state` is the binary state before the
   update for the trust gate) and `_level(t) -> (level, extra_dict)`; override
   `_suspect` if the state is not `level >= threshold` (`strict = True` gives `>`).
   Side inputs go through `on_scrape` / `on_probe`. Add the key to `DETECTOR_KEYS`,
   defaults to `DEFAULT_PARAMS`, and a branch in `make_detector`.
2. `replay.py` needs nothing unless the detector needs a new side input (add a loader and
   an input kind in `replay_monitor`).
3. `sweeps.py`: add the grid to `GRID_FULL` / `GRID_QUICK` and the swept parameter to
   `SWEEP_PARAM`; add the key to `GATE_FREE` if the level does not depend on the threshold
   and add its rule to `_suspect`.
4. `plots.py`: add a colour/marker to `DETECTOR_STYLE` and the key to `DETECTOR_ORDER`. A new SIG-φ
   configuration (one that carries `components` / `attribution`) is added to `metrics.SIG_CONFIGS`
   and `sweeps.SIG_FACTORS` so that H1 / H3 / H4 and the sensitivity figure pick it up.
5. Add a hand-computed test to `tests/test_detectors.py` and mirror the class in the Java
   `sigphi-core` (the equivalence test will then cover it).

## Spec ambiguities and how they are resolved here (the Java side must copy these)

* **Summation order in window statistics.** Two-pass mean / sample variance as in
  ALGORITHM §2; Python sums with numpy (pairwise), Java sequentially in insertion order.
  Differences are ≈ 1e-13 relative, far inside the 1e-6 level tolerance.
* **`n_min = 20` applies to SIG-φ's time accrual** (it is a `NormalAccrual`), so
  φ_time = 0 until 18 intervals have been learned on top of the {750, 1250} seed.
  phi-normal is Akka's formula "reproduced verbatim" and has no n_min.
* **phi-normal overflow.** When `exp(−y(1.5976 + 0.070566 y²))` overflows (y very
  negative, i.e. right after an arrival) the value is +∞ as in Java and the level is 0;
  when it underflows to 0 Akka returns +∞ — we clamp the level to 50 (the common cap) so
  JSON stays finite. Thresholds are ≤ 16 so states are unaffected.
* **phi-cassandra.** Interval window holds integer ms; mean = (long sum) / n in double;
  level = ((now − t_last) / mean) / ln 10 in that order; level 0 before the first arrival.
* **Signature ages are clamped at 0** everywhere they are used (arrival age for the stale
  window, query age for the discount and for φ_stale), so a sender clock ahead of the
  monitor never gives ln(1 + negative) or a discount > 1.
* **Undecodable / null signature** on an arrival: only the timing step runs and the
  previously stored signature stays current (it ages out through age_max).
* **A field with a value but age 255** is treated as absent (no φ_f, no learning, no
  t_collect). `min_f t_collect_f` for the stale component is over the present fields
  and falls back to ts_ms when none is present.
* **Fisher fusion.** Components are visited in the fixed order time, cpu, mem, disk, net,
  stale; p_i = pow(10, −φ_i) floored at 1e-50; the series Σ_{j<k} (X/2)^j / j! is
  accumulated as term_j = term_{j−1} · (X/2) / j starting from 1.
* **Components are rounded to 3 decimals for output only**; the level is written
  unrounded. Python's `round` and Java's `Math.round` can differ in the last digit, so
  the equivalence test compares components with tolerance 1.1e-3 and levels with 1e-6.
* **Replay schedule.** Ticks are every multiple of 1000 ms between the first and last hb
  line of the monitor's trace (inclusive). Inputs with t ≤ tick are processed before the
  tick; equal timestamps are ordered oob scrape, echo probe, hb arrival, then file order;
  scrapes and probes never trigger an evaluation. A target is sampled from the first tick
  after its first hb arrival at that monitor. Output lines are sorted by (t, target,
  detector) with transitions before samples at equal keys.
* **phi-oob** flag: most recent scrape with `t_scrape ≤ now`, `now − t_scrape < 15 000`,
  `ok == true`, any of cpu_psi ≥ 50·scale, mem_psi ≥ 30·scale, disk_lat ≥ 100·scale,
  net_rtx ≥ 5·scale (missing metric = not tripped). Level is phi-cassandra's.
* **iaso** window: probes with `t − 10 000 < t_probe ≤ now`; level = timeouts / probes
  if probes ≥ 5 else 0. For deadline sweeps a probe counts as a timeout if its logged
  `timeout` is true or `rtt_ms > deadline_ms`; a logged timeout stays a timeout even at a
  larger deadline (its rtt is unknown). `iaso-majority` is evaluated at 1 Hz ticks on the
  controller ("monitor": "controller") from all echo logs: S iff more than half of the
  other nodes' local iaso states are S; its `level` is the voting fraction.
* **Metrics.** Detection uses the first T→S with t_start < t ≤ t_start + fault_s·1000
  (fault_s from the manifest, so smoke campaigns censor at 60 s). Healthy time is
  measured from the 1 Hz samples (one sample = one second); categories baseline / spike /
  other-target fault window / (excluded) own fault window + 30 s grace / (excluded) 30 s
  after a crash restart for every target; a higher-priority window wins on overlap.
  Episode-level T_D is the median over monitors with censored values entered at fault_s;
  the H4 unit is the episode with a plurality vote over detecting monitors (tie →
  unattributed); the H2 CPU rule is tested on the median collector CPU. `spike-single`
  windows are category `spike_single` with the same precedence as `spike`; H3 pairs
  (configuration, φ-cassandra) per episode within each spike kind.
* **sigphi-rel peer registry.** One registry per monitor, shared by all of that monitor's
  `sigphi-rel` instances; the evaluation order is the §0 schedule, so the registry contents at
  any evaluation are deterministic and identical in the Java replayer.
