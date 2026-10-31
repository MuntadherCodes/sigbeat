# EXPLORE-11: setting F11's and LINKR's thresholds on the training days alone — plan (exploratory, labelled; decides nothing)

**Written 2026-10-31, committed before any computation for this exploration.** Author's request of 31 October, after
the F11 false-alarm answer (`sigphi/LOG.md`, 31 Oct; `CONFIRM_REPORT_ERRATA.md`, 31 Oct).

Exploratory. It changes no registered word, verdict, frozen model, stage file, config or report; `ktlib/`, the
frozen model and the archive are read only. Its question is practical: how the campaign could set the two count
fields' thresholds honestly, given that the registered implied-rate check did not predict their alarms. Five
variants, fixed here and not tuned afterwards. Nothing here touches DigitalOcean or GitHub.

## 0. What was read before this plan (disclosure)

Everything in the F11 answer of 31 October (`sigphi/tests/out/f11-fa-gap/report.md`, reported in `sigphi/LOG.md`):
the 518 F11 and 579 LINKR frozen-threshold alarms on days 7–10 and their rates; that 83 % of F11's alarms begin
in the first 60 s after a load step and 81 % cross on a single interval; the frozen CUSUM run on `usable` rows
alone (109 alarms, 354× the budget); the grid of F11's training-day excursions by k (1,263 at k = 2, 17 at k = 50,
11 at k = 100, 1 at k = 157–166, 0 at k = 167); that the eight largest training-day excursions (peak φ 110–166)
all start 6–16 s into the daily repair step and last 75–140 rows; **k\* = 166.3 for V1-F11** and its day-7–10 and
day-11 results (0 alarms; the four network faults detected by F11 in 92.7–116.9 s instead of 6.0–12.7 s, every
named resource unchanged). Nothing about LINKR beyond its registered false-alarm line and `faults.json`. No variant
other than V1-F11 has been computed in any form.

## 1. Data and definitions (common to every variant)

- Arm `dedicated`; frozen model `work/frozen/model.json` (F11 and LINKR: count CUSUMs, r0 = 3, F11 NB size per
  node, LINKR Poisson; frozen curves per unit; `mu_min` 0.1). Units: F11 one per node (6); LINKR one per link
  `m>t` (30). Increments `ℓ_g` exactly as `cusum.count_increments` on the frozen expected counts (`PartSet` with the
  frozen curves, `winsorise=False`), path `G_g = max(0, G_{g−1} + ℓ_g)` from G = 0 at the first row of each run,
  `φ = G / ln 10`, alarm = onset while armed at `φ ≥ k`, re-arm below `k − 1` (`cusum.excursions`).
- **Training**: days 4–6. **Judged on**: days 7–10 (one run from the first row of day 7, as `judge_field` runs
  it) and day 11 (per episode, from the episode's baseline start, as `_fault_field` runs it).
- **Exposure** on days 7–10: rows of the registered false-alarm set (`fa_set = ok ∧ ¬excluded`) with a finite
  increment after the variant's masks. The same rows on days 4–6 for the training exposure. "No evidence" for an
  interval means `ℓ_g = NaN`: the path holds, the interval leaves the exposure (SPEC §4.3).
- **Threshold rule (every variant)**: the budget per CUSUM is 1/9 alarm per pair-week = one per 544,320
  intervals (`config/confirm.yaml`, `target_arl`). Allowed training excursions = `floor(training exposure /
  544,320)` summed over the field's units (F11: 148,369 rows → 0; LINKR about 740,000 → 1, before any mask). k is
  the smallest value in steps of 0.1, searched upward from 2.0, whose excursion count over all units on days 4–6
  (hysteresis k − 1) does not exceed the allowed count. Nothing from days 7–11 enters the choice.
- **Judgement on days 7–10**: alarm onsets over all units, exposure, rate per pair-week (= alarms / exposure ×
  60,480; F11's pair rate equals its node rate since every monitor computes it from the same signature), and that
  rate against the budget (× 1/9), per field and per unit.
- **Judgement on day 11**: for each of the 22 episodes, F11's and LINKR's `td_unit` recomputed as `_fault_field`
  does (CUSUM from the baseline start; T_D the first crossing after onset by a CUSUM below threshold at onset;
  censored at 900 s; `max_excess_phi` over the fault window) with the variant's increments and k; then the
  episode's T_D (judged fields / any field) by `_episode_td` and the named resource by the attribution rule, with
  F11's and LINKR's records replaced and every other field's as frozen (`faults.json`). The frozen-threshold
  recomputation must reproduce `faults.json` and `attribution.json` exactly before any variant is read. The four
  network faults (episodes with `fault = net`) are reported first.
- **Share of healthy exposure removed**: masked rows among the `fa_set` rows with a finite frozen increment, days
  7–10 and days 4–6, per field.

## 2. The variants (fixed; the same masks and clipping apply on the training days, days 7–10 and day 11)

- **V1 — as registered, threshold from the training days.** No mask, no clipping. For F11 this is k = 166.3.
- **V2 — count increments clipped at h/3.** Each interval's increment is `min(ℓ_g, h/3)` with `h = k ln 10` the
  threshold in use, so no single interval can carry more than a third of the way to the threshold and a crossing
  needs at least three positive intervals. Because the threshold is itself chosen by the budget rule, each
  candidate k is evaluated with its own clip `k ln 10 / 3`, and the first k (upward from 2.0) that meets the rule
  is taken. (The kill-test plan's Huber clipping is `±3 σ̂_u` on continuous increments, `cusum.cont_increments`;
  ktlib applies none to counts.) For information only, the same with the clip fixed at the frozen `h/3` is also
  reported.
- **V3 — no evidence while Cassandra's repair runs.** A repair run is a `start`–`end` pair of
  `runner/dedicated/repairs.jsonl` (one `nodetool repair` per node per day, days 2–10, 54 runs, 18–105 s each,
  about 37 s on average, run one node after another). An interval `[10g, 10g + 10)` overlapping **any node's**
  run is masked, for every unit: a full-range repair on one node streams from and validates on its replicas, and
  that is what a host could report in the `work` message (SPEC §1.3). Day 11 has no repair run, so V3 changes
  nothing on the fault day.
- **V4 — no evidence for 60 s after a load change.** For a node, an interval g is a change when `x_req_{g−1}`
  is finite and positive, g − 1 is the previous interval of the node, and `|x_req_g / x_req_{g−1} − 1| > 0.10`.
  The change interval and the six after it (its own 10 s and the 60 s that follow) are masked. For a link `m>t`
  the mask is the union of the two ends' masks. `x_req` is the node's own request rate (`ingest.py`, the load
  bins' input).
- **V5 — V2 + V3 + V4.**

## 3. Outputs

- Script `sigphi/tests/x11_thresholds.py` (ktlib imported read-only; the variants are implemented in the script,
  on `count_increments`' output). Tables `sigphi/tests/out/explore-11/` (git-ignored) and the committed summary
  `results/confirm/explore/tables/x11_summary.json`; the report `results/confirm/explore/EXPLORE-11.md`; a LOG
  entry. Runtime expected under 10 minutes, memory under 3 GB.

## 4. Expectations (Claude's, written before running; V1-F11 is already known from the F11 answer)

1. **V1.** F11: k = 166.3, 0 alarms on days 7–10, the four network faults detected by F11 in 93–117 s, all 22
   named resources unchanged (known). LINKR: one training excursion allowed; k between 15 and 60; at most 10
   alarms on days 7–10 (still above the budget of 0.0 allowed → any alarm is over budget, but within 10× the
   budget's rate); the network faults' LINKR detections lengthen or are censored; no named resource changes, since
   the network component is F11's excess in all four.
2. **V2.** Clipping removes the single-interval crossings (81 % of the frozen alarms). F11's k falls to between
   12 and 40; days 7–10 show between 1 and 30 alarms (the step bursts last a median of 3 rows, so some still
   cross three clipped increments); the network faults are detected by F11 in 30–60 s (at least three intervals);
   named resources unchanged. The frozen-h/3 clip, for information, gives a lower k than the self-consistent clip.
3. **V3.** Removes under 0.5 % of the healthy exposure (about 4 minutes of repair runs in a day). The eight
   largest training excursions start inside the first node's run, so F11's k falls, but only to the largest
   training excursion outside the runs: I expect k between 40 and 110, and between 5 and 40 alarms on days 7–10
   (the step transients are untouched). Day 11 unchanged relative to V1 except through k (shorter T_D than V1's).
4. **V4.** Removes between 5 % and 15 % of the healthy exposure (every step start plus noise-driven changes at
   low load). F11's k stays high (between 60 and 170) because the repair-step excursions are not load changes;
   alarms on days 7–10 fewer than V1's k would give at V4's k — I expect under 20. Risk: a fault that moves the
   node's own `x_req` by more than 10 % masks its own first 60–70 s, so the network faults' T_D under V4 may
   exceed V1's.
5. **V5.** The lowest k of the five (between 8 and 25 for F11); between 0 and 5 alarms on days 7–10, so still
   at or over the budget's 0.33 allowed; the network faults detected in 30–90 s and named network; the other 18
   episodes' named resources unchanged in every variant. Share of exposure removed: that of V3 + V4, under 16 %.
6. **LINKR** behaves like F11 in direction in every variant but with smaller effects, because its alarms are
   spread over 30 links and it is Poisson (no `size`): k between 10 and 60 in every variant; V5 brings it within
   10× the budget.
7. **Non-monotonicity.** With V2's self-consistent clip the excursion count need not fall monotonically in k; if
   the upward search finds a k whose count is met while a larger k's is not, the report says so.
