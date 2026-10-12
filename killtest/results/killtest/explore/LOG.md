# Exploratory analysis log: kill-test data (EXPLORATORY, not pre-registered)

Step 1 of the redesign plan. Nothing here is a test of the pre-registered hypotheses. Every analysis run is
logged below, in order, including ones that show nothing. The frozen code (`ktlib/`, `bin/`, `config/`) and
the stage files are read only. All new code and outputs are in `results/killtest/explore/`.

Δ₀ = 0.2877 (`stages.delta0(cfg)`). Times are UTC.

---

## 2026-10-09 23:25: Q1 plan, written before looking at any residual

**Question 1:** does the healthy-day drift track compaction state?

**Residuals.** Days 2–7, from the frozen model (`work/frozen/model.json`), computed the same way as in
`judge_field`:
- `ArmData(days 2..7)`, then `part_frame`, then `PartSet(train [2,3], test [2..7])`;
- the point curves are replaced by the frozen curves, and `residuals(winsorise=False)` is taken;
- only rows that are usable and valid are kept (and in `fa_set`, which PartSet requires for its rows).

Fields F2, F3, F7 (continuous; residual e in units of Δ₀) and F5 (count; the summary is log(Σn / Σμ)).
Residuals on days 2–3 are in-sample: the frozen curves were fitted on them.

**(a) Hourly plots.** For each node:
- the hourly mean residual (continuous fields: mean e/Δ₀; F5: log(Σn/Σμ)), against
  - the hourly mean data-disk use (raw `dsk.used_frac`, every 60 s), and
  - the hourly mean live SSTable count (`j_tbl_live_sstables`);
- hours with fewer than 60 kept intervals are dropped;
- Spearman ρ is reported as a description only. Hourly values are autocorrelated, so no p-values are given.

Sensitivity check: the same ρ after removing each day's mean (within-day). It is there because both the
residuals and the disk use can trend over the six days.

**(b) Event study, fixed now.**
- **Events:** compactions of `keyspace1.standard1` with `bytes_in` ≥ 2.0e9 bytes (`nodetool
  compactionhistory`), ending inside the healthy run (2026-10-02 21:00 to 2026-10-08 21:00).
  - End = `compacted_at`. Start = end − the duration from the matching debug.log "Compacted (<id>)" line.
  - An event with no duration found is listed and dropped.
- **Windows:** before = [start − 2 h, start), after = [end, end + 2 h). The merge itself, [start, end), is
  reported separately and not used in the comparison.
- **Statistic, per event and field, on the node that merged:**
  - for each load bin with at least 20 kept intervals on both sides, take mean(after) − mean(before)
    (continuous) or log(O/E after) − log(O/E before) (F5);
  - combine the bins with weights min(n_before, n_after);
  - continuous fields are in Δ₀.
- **Control:** the same statistic on the other two nodes of the same arm, over the same windows.
  Difference = merging node − mean of the controls.
- **Overlap:** an event whose before or after window contains another qualifying event on the same node is
  flagged. Results are given for all events and for unflagged events only.
- **Across events:** mean and median of the per-event differences, and the number positive out of the total.
  These are descriptive; the events are not independent.
- **Confounders checked the same way:** steal fraction (`d_cpu_steal`, mainly the shared nodes) and offered
  load (`load_pct`).

---

## 2026-10-09 23:24: run 1, `q1_build.py`: FAILED, no result

The rotated `debug.log.*.zip` files are zip archives, not gzip (`BadGzipFile: b'PK'`). `state.csv.gz` and
`inventory.csv` were written before the failure. Fixed by reading them with `zipfile` in `q1_build.py`. No
residual had been computed.

## 2026-10-09 23:27: run 2, `q1_build.py`: OK

- 311,007 state rows (6 nodes, days 2–7), 54,005 raw `dsk` samples, 1,006,394 residual rows (about 125.7k per arm
  and field).
- 5,703 `standard1` compactions in the history; 5,258 end inside the healthy run, of which 434 have
  `bytes_in` ≥ 2e9. Every one of the 434 has a debug.log duration.
- **Inventory** (`tables/inventory.csv`): every measure is present in 100% of intervals.
  - Per interval (10 s): `j_tbl_live_sstables` (2–36), `j_tbl_live_disk_bytes` and `j_storage_load` (2.9–11.7
    GB), `j_tbl_pending_compactions` (0–1 only, so of little use), `j_cp_pending` (0–5), `d_j_cp_bytes`
    (compacted bytes; max 1.1e10 in one interval, which looks like a counter jump), compaction-thread CPU
    (`d_thr_compaction_ut/st/run/wait`), `disk_util` (up to 3.48, above 1: device time, not a fraction).
  - Per minute from raw `dsk`: data-file-system `used_frac` (0.14–0.69), `data_bytes`,
    `largest_sstable_bytes` (1.3–2.65 GB).
- **Compaction history** (`nodetool compactionhistory`): id, keyspace, table, `compacted_at` (end time),
  `bytes_in`, `bytes_out`, `rows_merged`.
  - Coverage starts 2026-10-02 23:13–23:15 on every node (the table keeps 7 days), so the first ~2.2 h of day 2
    are missing from the history.
  - No start time and no duration in the history: those come from debug.log "Compacted (id) … in N ms".
- **Large merges** (≥ 2e9 in, in the run): 64–81 per node, 3.2–7.4 GB in, all of 4 SSTables. Median duration
  200–280 s, longest 564 s. The median gap between large merges on a node is 2.7 h, and many come in pairs about
  5 min apart.

## 2026-10-09 23:30: run 3, `q1_analyze.py`: OK

**(a) Hourly, Spearman ρ of hourly mean residual vs data-disk use** (`tables/q1a_spearman.csv`). Plan as
written.
- F2, F3, F5: ρ 0.68–0.94 on every node; within-day 0.61–0.89.
- F7: −0.07 to 0.40; within-day −0.10 to 0.12.
- Against live SSTable count: F2, F3, F5 ρ 0.28–0.64 (within-day 0.51–0.74); F7 −0.29 to 0.30.
- Against steal:
  - shared F7 0.63–0.94 (within-day 0.53–0.86); shared F2/F3 0.44–0.82;
  - dedicated near 0 (steal about 0.0002 there).

**(b) Event study as fixed in the plan** (`tables/q1b_events.csv`, `q1b_summary.csv`).
- 434 events: 240 shared, 194 dedicated. **400 of 434 are flagged as overlapping** (another large merge
  inside the 4 h window). **All 434 have a large merge on a control node inside the window.**
- Merging node, after − before, all events: residuals lower after, by
  - F2 −0.10 / −0.23 Δ₀ (shared / dedicated, mean);
  - F3 −0.73 / −0.86 Δ₀;
  - F5 −0.18 / −0.24 log O/E;
  - F7 about 0.
  Disk use −0.05 / −0.07 and SSTables −1.6 / −2.1 after. Positive: F3 33/240 and 12/194.
- Unflagged events only (18 shared, 16 dedicated): the sign reverses.
  - F3 +0.50 / +0.07 Δ₀ (18/18 and 9/16 positive); F2 +0.06 / +0.03; F5 +0.25 / +0.10.
  - Disk use is also higher after on these events: +0.047 / +0.019, 18/18 and 16/16 positive.
  - In both subsets the residuals move with disk use, not with the merge itself.
- Control difference (merging − controls): about 0 everywhere (|mean| ≤ 0.05, except unflagged shared F3
  +0.08). It cannot be read as a null result, because the controls merge at the same time (see run 4).
- During the merge (only events with ≥ 20 intervals per bin inside the merge: 39 shared, 27 dedicated):
  F2 +0.59 / +0.75 Δ₀, F3 +0.97 / +1.16, F7 +0.43 / +0.64 above the before window; F5 −0.09 / −0.34.
- Confounders, after − before (all events): steal +0.001 / 0.000; offered load −1.7 / −0.1 percentage points
  (unflagged: −1.8 / +2.0).

## 2026-10-09 23:33: run 4, checks added after run 3 (not in the plan; labelled as such)

- **Cross-node timing:** for each large merge, the nearest large merge on each other node of the same arm ends
  within a median of 0.5 min (dedicated) and 1.0 min (shared); 90% within 2.6 min and 7.4 min. Same-arm nodes
  merge in step, so the planned control is not a control.
- **Hourly confounding:** ρ(disk use, steal) per node −0.03 to 0.38; ρ(disk use, load) −0.06 to 0.13;
  ρ(disk use, SSTables) 0.54–0.71.
- **Without day 2** (the fill from 0.19 to 0.5 after the day-1 major compaction): ρ(residual, disk use) on days 3–7
  is still 0.47–0.90 for F2, F3, F5 and 0.03–0.30 for F7.

---

## 2026-10-09 23:39: Q2 (EXPLORE-02) plan, written before any Q2 computation

Already seen: everything in EXPLORE-01. Nothing below has been computed yet.

### (1) Size of the disk-use effect, days 3–7 only

- **Data:** frozen-model residuals from `tables/residuals.csv.gz` (usable, valid). Disk use `used_frac` from
  `tables/state.csv.gz`, joined on node and interval start (t = 10·g).
- **Continuous fields (F2, F3), per node:** OLS of e/Δ₀ on load-bin fixed effects + b·used_frac.
  - Effect = b × (P95 − P5 of used_frac on that node, days 3–7), in Δ₀, compared with the bias kill line
    (0.20 Δ₀) and with half of that effect (the bias at either end of the range relative to its middle).
  - Variance explained: the partial R² of used_frac beyond the bin effects, (a) on 10-s intervals and (b) on
    hourly means of the bin-demeaned residual.
  - Uncertainty: bootstrap over clock hours, 500 replicates, seed 4242; a 90% interval for b and the effect.
- **F5 (counts), per node:** Poisson regression of n with offset log μ (the frozen expected count), load-bin
  fixed effects + b·used_frac.
  - Effect = exp(b × (P95 − P5)) as a rate ratio. Explained: the share of the bin-only deviance removed by
    used_frac.
  - The same hour bootstrap. The 0.20 Δ₀ line does not apply to counts; the count check's R (1.33 shared /
    1.41 dedicated, verdict) is given for scale.

### (2) Burn-in refit, days 3–4 train, days 5–7 test

- **Method copied, not changed:** `explore/q2_lib.py` copies `stage_freeze` (model building) and `judge_field`
  (checks) with the days as parameters; `ktlib` is imported, never edited. Mapping from the frozen version:
  - day-2 curve → day-3 curve;
  - day-3 residuals (threshold model and references) → day-4 residuals;
  - curves refitted on days 2–3 → days 3–4;
  - count floor from days 2–3 → days 3–4;
  - PartSet training days in the checks [2, 3] → [3, 4];
  - test days → [5, 6, 7].
  - Same variants as frozen (all `primary`, no knee); same CI (0.90), `bootstrap_reps` (1000) and rng salts
    (`verdict/<arm>/<field>`).
- **Check of the copy first:** run the copied `judge_field` with the frozen model, training [2, 3], tests
  [4–7]. It must reproduce `stages/verdict.json` (each field's verdict and each check's status) exactly.
  Otherwise stop and log it.
- **Fields:** all CUSUM fields with a variant (F2, F3, F4, F5, F7, F11, LINK, LINKR; F10 has none).
- **Version A:** as above, no new input.
- **Version B:** A plus data-disk use as a second input, for F2, F3 and F5 only. Other fields are as in A; F7
  already uses its one covariate slot (log I/O size), and Q1 showed no disk-use link for it.
  - F2, F3: `used_frac` is passed as the fitter's own linear covariate `z` (ContFitter backfit; slope and
    reference fitted on the training days of each fit, per node).
  - F5: CountFitter has no covariate. Exposure adjustment, not part of the frozen method (labelled so):
    - on the training days of each fit, alternate 3 times: (i) fit the curve; (ii) estimate b by Poisson ML of
      n with offset log(pred·w) on (used_frac − median);
    - then w′ = w·exp(b·(used_frac − zref)) for training and test rows, with b and zref from training only.
- **Report:** per arm and field, the verdict and the status of each check (bias/counts, noise, FA,
  detection) for A and B, next to the frozen verdict on days 4–7. "Still fails" = verdict kill.

## 2026-10-09 23:40–23:46: run 5, `q2_size.py` (Q2 part 1): OK

As planned. Output: `tables/q2_size.csv`. P5–P95 of disk use, days 3–7: about 0.41–0.42 to 0.57–0.58 on every
node. Effect over P5→P95, with the 90% interval from the hour bootstrap:

| Arm | Field | Effect per node (n01–n03 / d01–d03) | × kill line 0.20 | Partial R², 10-s / hourly |
| --- | --- | --- | --- | --- |
| shared | F2 | 0.37, 0.45, 0.42 Δ₀ (intervals within 0.32–0.49) | 1.8–2.3 | 0.10–0.14 / 0.32–0.58 |
| shared | F3 | 2.08, 2.46, 2.13 Δ₀ (1.84–2.66) | 10.4–12.3 | 0.14–0.17 / 0.44–0.66 |
| shared | F5 | rate × 1.31, 1.42, 1.45 (1.28–1.53) | – | deviance 0.12–0.30 |
| dedicated | F2 | 0.58, 0.57, 0.61 Δ₀ (0.51–0.64) | 2.9–3.1 | 0.14–0.23 / 0.46–0.77 |
| dedicated | F3 | 1.73, 1.80, 2.21 Δ₀ (1.60–2.31) | 8.6–11.1 | 0.22–0.37 / 0.65–0.85 |
| dedicated | F5 | rate × 1.46, 1.40, 1.45 (1.36–1.52) | – | deviance 0.10–0.41 |

Half of each effect (the bias at either end of the range relative to its middle) is 0.18–0.31 Δ₀ for F2 and
0.87–1.23 Δ₀ for F3.

## 2026-10-09 23:47: run 6, `q2_burnin.py V1` (added check, not in the plan)

Rebuilds the frozen model from days 2–3 with `freeze_like`, as a check of the copied model-building steps.

- **Result (23:42–00:21): PASS.** 0 differences on both arms between `freeze_like(curve day 2, reference day 3,
  final days [2, 3])` and `frozen/model.json`. Every numeric value was compared (curves including the covariate
  slope and reference, CUSUM models with their thresholds, references, floors, coefficients) at a relative
  tolerance of 1e-9. Shared took 1281 s, dedicated 1072 s.
- The +27% threshold allowance (`threshold_allowance` 0.27) is applied inside `C.fit_cont_model` and
  `C.fit_count_model` (`checks.py:646, 663`: h = h0 × 1.27). `freeze_like` calls these, so A and B rebuild their
  thresholds the frozen way.

## 2026-10-10 00:13: expectations stated by the author before the A/B results exist

Recorded before any A or B output was produced or read (no `q2_result_A_*`/`q2_result_B_*` file exists yet):
- A may fix some bias, but F3 still fails the false-alarm check on both arms.
- B cuts the F2 and F3 false alarms by a large factor, most on the dedicated arm.
- Shared F7 improves in neither A nor B.

(Time from the session record: written 00:13:41 UTC, while V1 was running, before run 9 started at 00:38:35.
The header first had no time and the V1 result had been appended under it. Both fixed at 01:38; no wording changed.)

## 2026-10-10 00:22: run 7, `q2_coverage.py` (added descriptive check, not in the plan)

Share of the day 5–7 intervals (F2 rows, usable and valid) whose data-disk use lies inside the days 3–4 range, per
node (`tables/q2_coverage.csv`):
- inside min–max: d01 1.0000, d02 0.9994, d03 1.0000, n01 1.0000, n02 0.9977, n03 0.9989;
- inside P1–P99: 0.979–0.987.

Training range per node: min 0.28–0.38, max 0.67–0.69. At interval level, disk use reaches 0.69 during merges
(the hourly means stay below 0.57).

## 2026-10-10 00:22: run 8, `q2_burnin.py V2` (planned check of the patched checks)
- **Result (00:21–00:38): PASS.** With the frozen model, training [2, 3] and tests [4–7], the frozen
  `judge_field` run through the patched PartSet and part_frame (override and hook off) reproduces
  `stages/verdict.json`. 0 verdicts or check statuses differ, and 0 numeric differences in any field result
  (relative tolerance 1e-9). Shared took 482 s, dedicated 521 s.

## 2026-10-10 00:39: run 9, `q2_burnin.py A B`

- **Result (00:38:35–01:58:50): completed, exit 0.** Shared took 2410 s, dedicated 2403 s. Output files:
  `tables/q2_burnin_A_B.csv`, `tables/q2_model_{A,B}_<arm>.json`, `tables/q2_result_{A,B}_<arm>.json`. A/B output
  was first read at about 01:59, after commit `75ab990` (01:39:49).
- Verdicts are the same in A and B on both arms:
  - shared: F2 conditional, F3 kill, F4 go, F5 go, F7 kill, F10 undecided, F11 conditional, LINK kill, LINKR go;
  - dedicated: F2 conditional, F3 kill, F4 go, F5 go, F7 kill, F10 undecided, F11 go, LINK kill, LINKR go.
- B's fitted disk-use slopes (curve units per unit of used_frac, final fit on days 3–4):
  - F2: n01 0.728, n02 0.884, n03 0.772; d01 1.058, d02 1.019, d03 1.028;
  - F3: n01 4.049, n02 4.517, n03 3.599; d01 3.369, d02 3.429, d03 4.001.
  - Divided by Δ₀ they give 2.5–3.7 (F2) and 11.7–15.7 (F3), the same size as run 5's slopes in Δ₀
    (2.3–3.8 and 11.5–14.8).
- F5 exposure b (log rate ratio per unit of used_frac), on days 3–4:
  - n01 1.901, n02 2.572, n03 2.484; d01 2.593, d02 2.199, d03 2.530;
  - on the day-3 curve only: 2.03–3.19.
- Model checks:
  - A and B use the same variant and knee as `frozen/model.json` for every field.
  - All 30 thresholds per arm and version have h/h0 = 1.27 exactly.
  - 56 of 60 thresholds differ from the frozen ones. The 4 that equal the frozen value to the bit are all
    count-chain thresholds: shared F11 n02 and n03, shared LINKR n03>n01, dedicated F4 d01. Discrete count chains
    can land on the same solution; these values were rebuilt, not copied.

## 2026-10-10 01:59: run 10, `q2_compare.py` (reporting step, not in the plan)

Puts the frozen verdict (`stages/verdict.json`), A and B side by side per field and arm. Bias, counts, noise,
false alarms and detection are kept as separate columns, with the numbers behind them. Writes
`tables/q2_burnin_compare.csv`. Results are in EXPLORE-02.md, section 4.
- Against the expectations recorded at 00:13 (details in EXPLORE-02.md, section 5):
  - (1) held;
  - (2) mostly not supported: relative to A, B cuts the F3 implied FA factor ×1.39 shared and ×1.92 dedicated;
    both still kill. F2 shows no status change;
  - (3) held at the verdict level.

## 2026-10-10 10:10: Q3 (EXPLORE-03) plan, written before any Q3 computation

Already seen: everything in EXPLORE-01 and EXPLORE-02 (summary statuses, implied FA factors and per-unit alarm
counts of A and B). No alarm time, alarm tag, F7 day/bin mean or platform record has been looked at.
Model A (`tables/q2_model_A_<arm>.json`, training [3, 4], tests [5, 6, 7]) is used throughout.

### Expectation recorded by the author (verbatim), before any Q3 run

> "Most F3 false alarms on both arms fall during or within 5 minutes after a large merge, far above the share of
> time merges take up; on the shared arm, steal explains most of the rest."

Fixed now, to judge it:
- "most" means more than 50% of alarms carry the merge tag;
- "far above" means the share of alarms divided by the share of exposure time is at least 2;
- "steal explains most of the rest" (shared): among alarms without the merge tag, more than 50% carry the steal
  tag, and that share is at least 2 times the steal tag's share of the non-merge exposure.

### (1) Alarms of F3 and F7, both arms, days 5–7, at A's thresholds

- **Alarms:** the frozen CUSUM path the false-alarm check builds (`checks.unit_series`, `cusum_path`/LN10), with
  the PartSet and residuals that `judge_field` builds under A (`q2_lib` override, train [3, 4], tests [5–7]).
  - Primary: alarms at A's h (`excursions(phi, h/LN10)`, the `frozen_alarms` count).
  - If fewer than 30 alarms in a field and arm, the k = 2 excursions that the false-alarm check counts are used
    for that field and arm. Both sets are reported in any case.
  - Alarm time = start of the interval where φ first crosses.
- **Tags, from the 5 minutes before the alarm (the 30 intervals ending at the alarm interval, inclusive):**
  - **merge:** any interval with compacted bytes `d_j_cp_bytes` ≥ 25 MB in 10 s (2.5 MB/s).
    - The threshold is fixed from EXPLORE-01 only: large merges move 3.2–7.4 GB in 200–560 s, at least
      5.7 MB/s, so 2.5 MB/s sits below every large merge's mean rate.
    - Secondary tag, **large merge:** the alarm falls inside [start, end + 5 min] of a merge in
      `tables/events.csv` (≥ 2 GB in, same node).
  - **steal:** the mean `steal_frac` over the 5 minutes is above that node's median `steal_frac` on days 3–4
    (usable rows).
  - **load level:** the load bin of the alarm interval.
  - **minutes since the last schedule step:** (t0 − `step_start`)/60 at the alarm. Classes 0–5, 5–15, 15–30,
    30–60, ≥ 60.
- **Share of time:** each tag is computed the same way for every exposure interval (finite CUSUM increment) on
  days 5–7. Per field and arm, report the share of alarms against the share of time, and their ratio, per tag.
  Also report each alarm with all its tags (`tables/q3_alarms.csv`).
- **Merge windows carrying no evidence (as the knee rule does):** set the residual to NaN in every exposure
  interval that carries the merge tag, so the CUSUM holds there, as for a knee-excluded interval. Then recount:
  - alarms at h and k = 2 excursions;
  - the implied FA factor at the kill threshold (the frozen `implied_factor` with the frozen kill settings);
  - the exposure removed.
  - Repeated with the large-merge tag.
  - Descriptive only: the CUSUM models and thresholds of A are not refitted.

### (2) Dedicated F7

- **Per node d01–d03:** the mean A residual (e/Δ₀) by day (3–7) and load bin. Days 3–4 are in-sample for A.
  - Also hourly bin-demeaned means, as a figure.
- **Step, trend, or one node?** Fixed now:
  - **one node:** only one node's days 5–7 minus days 3–4 change (bin-matched) exceeds 0.20 Δ₀;
  - **step:** the change appears at a day boundary or within one day, then the level is flat (each later day
    within 0.10 Δ₀ of the new level);
  - **trend:** the day means keep rising across days 3–7, each by more than 0.05 Δ₀.
  - Otherwise: "none of these", with the numbers given.
- **Platform:** the `plat` records (every 60 s) from the raw collector files, days 2–8, d01–d03, and for
  comparison n01–n03.
  - Any change in `model` or `kernel`, or in the set of `cpu MHz` values, is listed with its time.
  - Unchanged values are reported as such.
- **Added descriptive check** (motivated by EXPLORE-02's guess): the range of F7's covariate (log I/O size, the
  `z` that A's curve uses) on days 3–4 against days 5–7, per node, as the share of test intervals inside the
  training range.

### (3) Disk-use slopes

- B's final β for F2 and F3 (days 3–4, curve units), divided by Δ₀, against part 1's b (days 3–7 OLS of the
  frozen residuals with bin effects, in Δ₀ per unit of used_frac). Per node:
  - the ratio;
  - whether B's β/Δ₀ falls inside part 1's 90% interval (effect_lo/hi divided by P95 − P5).
- The two are not the same estimand: B is fitted jointly with the curve on 2 days, part 1 on frozen-model
  residuals with bin effects on 5 days. Reported as is.

## 2026-10-10 10:12: run 11, `q3_alarms.py` (Q3 parts 1 and 2)

- **Result (10:12:36–10:16:00): OK.** Writes `tables/q3_alarms.csv`, `q3_tag_shares.csv`, `q3_merge_masked.csv`,
  `q3_check_vs_q2.csv` and `q3_f7_dedicated_{daybin,hourly,zrange}.csv`.
- **Check:** alarms at h, k = 2 excursions and the implied factor at the kill threshold equal EXPLORE-02's A
  results exactly in all four field/arm cells (`q3_check_vs_q2.csv`).
- **Alarms at h** (k = 2 in brackets):

  | | Shared | Dedicated |
  | --- | --- | --- |
  | F3 | 25 (37) | 76 (104) |
  | F7 | 46 (102) | 140 (492) |

  Shared F3 has fewer than 30 at h, so the plan's k = 2 set is primary there.
- **Merge tag** (≥ 25 MB in 10 s, inside the 5-min look-back):
  - covers 50% of exposure on shared and 42% on dedicated;
  - share of F3 alarms: shared k2 46% (ratio 0.93; at h 84%, 1.69); dedicated h 53% (1.26; k2 64%, 1.54).
- **Steal tag:** above the day 3–4 median in 67–75% of exposure. Among shared F3 k2 alarms without the merge tag
  (20): 90% vs 77% of exposure (1.18).
- **Merge windows carrying no evidence:**
  - removes 43–51% of exposure;
  - alarms per exposure change ×0.90–0.98 for F3, ×1.19 shared F7, ×0.72 dedicated F7;
  - implied factor: F3 1271 → 957 shared and 636 → 398 dedicated; F7 1356 → 968 shared and 63 → 27 dedicated.
- **Dedicated F7:**
  - bin-matched change of days 5–7 against days 3–4: d01 +0.13, d02 −0.04, d03 +0.04 Δ₀;
  - d01 day means 0.12, 0.09, 0.02, 0.26, 0.42 Δ₀;
  - covariate z: 97–98% of test intervals inside the training P1–P99; median the same every day.

## 2026-10-10 10:12: run 12, `q3_slopes.py` (Q3 part 3): OK

`tables/q3_slopes.csv`. B's final β/Δ₀ (days 3–4) against part 1's b (days 3–7, 90% hour-bootstrap interval):
- F3: B/part 1 = 1.03–1.07 shared, 1.01–1.02 dedicated; all 6 inside part 1's interval.
- F2: 1.09–1.14 shared (n01 inside; n02 3.07 vs [2.41, 2.93] and n03 2.68 vs [2.07, 2.66] just outside),
  0.94–0.96 dedicated (all inside).
- zref (training median of used_frac) 0.486–0.498.

## 2026-10-10 10:13–10:15: run 13, `q3_platform.py` (Q3 part 2, platform): OK

`tables/q3_platform.csv`, `tables/q3_platform_changes.csv`. `plat` records 2026-10-02 21:00 to 2026-10-09 20:59,
10080 per node (one a minute, none missing).
- **0 changes** in CPU model, kernel or MHz set on any of the six nodes.
- d01–d03: "Intel(R) Xeon(R) Platinum 8168 CPU @ 2.70GHz", 2693.666 / 2693.666 / 2693.664 MHz.
- n01–n03: "DO-Regular", 2099.996 / 1995.307 / 2294.608 MHz.
- Kernel 6.8.0-142-generic throughout.
- Limit: a migration to a host with the same CPU model and the same reported MHz would not show here.

## 2026-10-10 10:17: run 14, `q3_recon.py` (added check, not in the plan): OK

Why: A's dedicated F7 bias cells for d01 reach 4.3 Δ₀, but the plain bin means of its residuals stay below 0.6 Δ₀.
- **The bias check uses winsorised residuals (frozen code).** For d01 under A, the winsorisation bounds of
  several bins do not contain the residuals. Every day 5–7 residual in a bin is clipped to the same value:
  bin 3 to +1.223, bin 4 to −1.099, bin 5 to −0.925, bin 6 to +1.076 (log units).
- **Cause in the A curve:** d01's F7 centring offsets swing from bin to bin (−1.57 to +1.35). The bounds move with
  the offsets (`curves.py:301`).
  - The A knots at 6.934 and 6.968 lie 0.034 apart.
  - Frozen d01, and A d02/d03, have smooth offsets (within ±0.17). The frozen d01 knots include pairs 0.06–0.14
    apart without oscillation, so close knots alone do not explain it. Not traced further.
- The unwinsorised residual means of d01, days 5–7 (raw), are 0.01–0.17 per bin.

## 2026-10-10 10:45: Q4 (EXPLORE-04) plan, written before any Q4 computation

Already seen: everything in EXPLORE-01 to -03 (including the d01 F7 offsets and clipping in A; A's F3 bias and FA
summaries; the frozen `faults.json` episode table shown on 9 October). No other curve's offsets or clipping, no
design-shift run and no peer-variant run under A have been looked at.
Model A's burn-in is used throughout (training days 3–4: curve on day 3, thresholds from day-4 residuals, ×1.27,
final curves on days 3–4; tests 5–7). Every variant is reported, passing or not.

### Expectation recorded by the author (verbatim), before any Q4 run

> "With a 2Δ₀ design shift, F3's false-alarm factor falls at least tenfold on both arms; peer-relative F3 under the
> burn-in has less than half the primary's noise."

Fixed now, to judge it:
- **"FA factor falls at least tenfold":** the implied FA factor at the kill threshold (the number the frozen FA
  check kills on) at design shift 2Δ₀ is ≤ 1/10 of its value at 1Δ₀ (A as is: shared 1271, dedicated 636), on
  each arm.
- **"Less than half the primary's noise":** peer F3's pooled test-residual sd (`noise.sd_test`) under the burn-in
  is < 0.5 × primary F3's `sd_test` under A, on each arm.

### (1) Audit (run first; stop rule below)

- **Scope:** every continuous field and node (F2, F3, F7, LINK; count fields have no offsets or winsorisation) in
  `frozen/model.json` and in `q2_model_A_<arm>.json`.
- **Offset jump:** the largest |Δ off_v| between neighbouring knots (sorted by off_x), in log units and in Δ₀.
- **All-clipped bin:** a load bin with ≥ 50 test residuals of which ≥ 99% sit at one winsorisation bound.
  - Residuals: the frozen model on days 4–7, and A on days 5–7, from the curve as stored.
  - Also reported for every bin: the largest share clipped at one bound.
- **Artefact:** a curve with any all-clipped bin, or an offset jump > 0.5 log units (1.7 Δ₀).
  - For scale: frozen d01 F7 has jumps ≤ 0.06; A d01 F7 has 2.92.
- **Root cause of d01's F7 oscillation:**
  - Rebuild the centring step (`curves._centre_offsets`) for A d01 F7 from A's training data (days 3–4) by
    calling the frozen fitter, not a copy.
  - Report per bin: weight, mean ln x (the knot), the spread of ln x, and the winsorised mean (the target), plus
    the linear system's condition number.
  - Compare with frozen d01 F7 and A d02/d03 F7.
  - Hypothesis to test, not assumed: bins whose ln x ranges overlap, or whose means nearly coincide, while their
    target means differ, make the system ill-conditioned.
- **F3 per-node bias by load bin under A,** beside the pooled bias: point and 90% interval, from
  `q2_result_A_<arm>.json` (no new computation).
- **STOP RULE:** if the artefact appears in any F2 or F3 curve (frozen or A), stop after the audit, log it, report,
  and do not run (2) or (3).

### (2) F3 design shift (only if the audit passes)

- **Design shifts c·Δ₀, c ∈ {1, 1.5, 2}.**
  - c = 1 must reproduce A's F3 results exactly; that is the check.
  - Thresholds are rebuilt the frozen way for each c: `q2_lib.freeze_like` for F3 only. Inside
    `checks.fit_cont_model`, the CUSUM's design shift (`ContModel.delta0`) is set to c·Δ₀ for that call alone.
  - h0 is solved for the same target, h = 1.27·h0, references come from day-4 residuals, and the curves are
    unchanged.
- **The go line of the FA check** (`bias_equivalent_ratio`) scales the bias go line by `model.delta0`. To keep it
  at go_pooled × Δ₀ (the frozen meaning), go_pooled/c is passed for that call.
  - Every other Δ₀ in the checks (bias lines, detection losses, kill lines) stays at the frozen Δ₀.
- **Judged with the frozen `judge_field`:**
  - bias, noise, FA and detection statuses, with the implied factors and k = 2 counts;
  - all statuses are reported, although bias and noise do not depend on c.
- **Detection times for injected shifts of 1, 2 and 3 Δ₀:** losses s = 1 − 0.75^k = 0.25, 0.4375, 0.578. Uses
  the frozen `checks.detection` with its rng salt and 200 onsets per node; median, quartiles and the censored share.
- **Day-8 CPU episodes** (faults `cpu` and `cpu_large`, both arms):
  - F3's one-sided lower bound `lb_D0` per episode, recomputed with the frozen `_fault_field` and the A curves
    (no stage written), beside the frozen value from `stages/faults.json`;
  - for each c, whether lb_D0 ≥ c.

### (3) Peer-relative F2 and F3 under the burn-in (only if the audit passes)

- **Variant `peer`** (the pre-registered alternative), F2 and F3, both arms, at the frozen design shift.
  - Built the A way (`freeze_like` with the variant set to `peer`, knee as chosen for the primary: none).
  - Judged with the frozen `judge_field`: training [3, 4], tests [5–7], the frozen peer rule (A5).
- **Report:** every check's status and numbers next to primary A, including `noise.sd_test`. The verdict rules on
  `alternative_used` are the frozen ones (an alternative can at best be conditional).

## 2026-10-10 10:47: run 15, `q4_audit.py` (Q4 part 1, planned audit): OK, 10:47:13–10:48:53

Writes `tables/q4_audit_curves.csv`, `q4_audit_bins.csv`, `q4_centring_f7_dedicated.csv` and `q4_f3_bias_A.csv`.
- **Stop rule: not triggered.** No F2 or F3 curve, frozen or A, has an all-clipped bin or an offset jump above
  0.5.
  - Largest F3 jumps: frozen shared n02 0.37 and n01 0.33; frozen dedicated d02 0.38; A ≤ 0.23.
  - Largest F2 jumps: ≤ 0.09.
  - Worst clipped share in any F2/F3 bin: 0.18.
- **Artefacts elsewhere** (jump > 0.5; no bin reaches the 99% clipping line anywhere):
  - **Frozen:** shared F7 n03 (1.76, worst clipped share 0.46); shared LINK n01>n03 and n02>n03 (0.58, 0.53);
    dedicated LINK d01>d02 (3.31, 0.92 clipped) and d02>d03 (2.65, 0.89).
  - **A:** dedicated F7 d01 (2.92, 0.97 clipped); shared LINK n01>n02, n01>n03, n02>n03 (0.55–0.60);
    dedicated LINK d01>d02, d02>d01, d03>d01, d03>d02 (0.66–2.98, up to 0.97 clipped).
  - So the frozen verdict's F7 and LINK curves also carry the artefact, on some units.
- **A d01 F7 centring system,** rebuilt with the frozen fitter's data. It reproduces the stored offsets exactly.
  - Diagonal weights 0.10–0.29 in bins 2–9: the ln x ranges of neighbouring bins overlap heavily, for example
    bin 3 P10–P90 3.94–7.13 and bin 6 5.38–7.85.
  - The knots of bins 6 and 5 are out of order (6.934 < 6.968). The condition number is 209.
  - Frozen d01 has condition number 3393, yet smooth offsets.

## 2026-10-10 10:50: run 16, `q4_rootcause.py` (added check, not in the plan): OK

Solves the centring system without the frozen fallback (dedicated F7, A and frozen, d01–d03). Writes
`tables/q4_rootcause.csv`.

| Model, node | max \|raw solution\| | cap 10·(max\|target\| + 0.001) | Returned |
| --- | --- | --- | --- |
| A d01 | 1.573 | 1.722 | raw (oscillating) |
| A d02 | 3.141 | 1.695 | fallback |
| A d03 | 0.078 | 0.378 | raw (small) |
| frozen d01 | 6.000 | 1.150 | fallback |
| frozen d02 | 4.900 | 1.151 | fallback |
| frozen d03 | 1.487 | 1.247 | fallback |

**Root cause.** The ill-conditioned system, with heavily overlapping ln x per load bin, gives oscillating
solutions on most units. `_centre_offsets` replaces a solution with the plain bin means only when its largest
offset exceeds 10 × (largest target + 0.001). On A d01 the largest target (0.171, bin 10) sets the cap at 1.72,
and the oscillating solution (1.57) falls just under it, so it is kept. The frozen fits were saved by the same
fallback.

## 2026-10-10 10:51: run 17, `q4_design.py design peer` (Q4 parts 2 and 3): OK, 10:51:50–11:30:19

Writes `tables/q4_design.csv`, `q4_design_detection.csv`, `q4_cpu_lower_bounds.csv`, `q4_peer.csv`,
`q4_design_<arm>_c<c>.json` and `q4_peer_<arm>.json`.

**Check:** c = 1 reproduces EXPLORE-02's A F3 result exactly on both arms (0 differences at 1e-9).

**F3 at design shift c·Δ₀.** The verdict is kill at every c on both arms. Bias and noise do not change with c.

| | c | Implied FA factor at kill threshold | FA | Detection | k2 test / ref | h |
| --- | --- | --- | --- | --- | --- | --- |
| Shared | 1 | 1271 | kill | go | 37 / 10 | 7.5–8.1 |
| Shared | 1.5 | 1003 | kill | go | 60 / 21 | 8.2–8.8 |
| Shared | 2 | 682 | kill | between | 109 / 35 | 8.9–9.5 |
| Dedicated | 1 | 636 | kill | kill | 104 / 41 | 8.0–9.4 |
| Dedicated | 1.5 | 455 | kill | kill | 170 / 71 | 8.9–10.7 |
| Dedicated | 2 | 300 | kill | kill | 196 / 80 | 9.8–11.7 |

From c = 1 to c = 2 the implied factor falls ×0.54 (shared) and ×0.47 (dedicated).

**Detection medians for injected 1 / 2 / 3 Δ₀** (frozen `checks.detection`, fresh rng with the verdict salt, 600
onsets):
- shared: c = 1: 10 / 10 / 10 s; c = 1.5: 10 / 10 / 10 s; c = 2: 160 / 80 / 70 s;
- dedicated: c = 1: 440 / 170 / 120 s; c = 1.5: censored (50%) / 200 / 120 s; c = 2: censored (60%) / 210 / 120 s.

**Day-8 CPU episodes, F3 lb_D0 (A curves; frozen in brackets):**
- shared: n1 −0.03 (−0.45), n2 0.81 (0.60), n3 cpu_large 3.20 (2.64), n11 0.89 (0.56), n14 0.75 (0.77);
- dedicated: n1 2.19 (2.04), n2 0.70 (0.28), n3 cpu_large 2.40 (2.07), n11 2.30 (2.09), n14 1.83 (1.30).
- Reaching 1 / 1.5 / 2 Δ₀:
  - shared: 1 / 1 / 1 (only cpu_large);
  - dedicated under A: 4 / 4 / 3;
  - dedicated frozen: 4 / 3 / 3.

**Peer-relative F2 and F3 under the burn-in** (alternative, so conditional at best):

| | Field | Verdict | Bias | Noise (sd_test vs primary) | FA (implied at kill) | Detection |
| --- | --- | --- | --- | --- | --- | --- |
| Shared | F2 | conditional | between | go (0.102 vs 0.102) | between (0.038) | go |
| Shared | F3 | kill | kill (6 cells, pooled 0.18 Δ₀) | go (0.323 vs 0.440, ×0.73) | kill (209) | kill (50% loss median 150 s) |
| Dedicated | F2 | conditional | between | go (0.106 vs 0.103) | between (0.025) | between |
| Dedicated | F3 | kill | between | go (0.259 vs 0.286, ×0.91) | between (0.45) | kill (150 s) |

## 2026-10-10 11:31: run 18, `q4_detcheck.py` (added check, not in the plan): OK

Why: shared F3's detection medians are 10 s at every injected shift. `tables/q4_detcheck.csv` gives the share of
day 5–7 exposure at which the undisturbed CUSUM already sits at or above h:
- shared n01 / n02 / n03: 0.76 / 0.90 / 0.40 at c = 1; 0.67 / 0.59 / 0.12 at c = 2;
- dedicated: 0.14–0.37 at c = 1; 0.04–0.10 at c = 2.

The frozen detection check starts each onset from the running CUSUM. Where that is already above h, the onset is
"detected" in the first interval. The shared F3 detection times reflect the standing bias, not sensitivity.

## 2026-10-10 11:42: Q5 (EXPLORE-05) plan, written before any Q5 computation

Already seen: everything in EXPLORE-01 to -04; the frozen `faults.json` episode table (shown on 9 October); the
settings header and the first ~140 lines of `d8-s9000.out` (dedicated), read only to learn the file format.
- Those lines show two cassandra-stress runs interleaved in one file. One had reached 2234–2244 s, while a new one
  started at 1 s with a start-up spike to about 800 ms.
- No day-8 latency, candidate or correlation number has been computed.

Model A's burn-in is used throughout (training days 3–4, tests 5–7). Every result is reported. No F3 variants.

### Expectation recorded by the author (verbatim), before any Q5 run

> "(a) On the dedicated arm, F3's cross-node residual correlation rises with the averaging window, to above 0.8 at
> 1 h; it is lower on the shared arm. (b) The fio episodes barely slowed Cassandra (mean client latency up less
> than 10%), while the memory hog slowed it clearly at 60% and 85%. (c) At least one memory candidate reaches the
> real-fault go line at 60% and 85% on the dedicated arm."

Fixed now, to judge it:
- **(a)** On dedicated, the mean pairwise correlation increases at each step 10 s → 1 min → 10 min → 1 h, and is
  > 0.8 at 1 h. Shared's mean pairwise correlation at 1 h is below dedicated's.
- **(b)** For every `disk` (fio) episode on both arms, the load generator's mean latency in the fault window is
  < 1.10 × baseline. For the `mem` episodes at 60% and 85% on both arms it is ≥ 1.25 × baseline ("clearly").
- **(c)** On dedicated, one and the same memory candidate (M1–M7 below) reaches the real-fault go line in both the
  60% and the 85% `mem` episode. Go lines: continuous lb ≥ 1.0 Δ₀ (`go_lb`); counts rate-ratio lb ≥ 3.0
  (`count_go_lb`).

### (1) Ground truth, every day-8 episode (both arms, all six faults, all levels)

- **Windows:** the real-fault check's own (`stages._episode_windows`): baseline [baseline_start, fault_start];
  fault [fault_start + 60 s, fault_end].
- **Client latency (load generator):** `runner/<arm>/stress/d8-s9000.out` on w1/w2, per-second `total,` lines.
  - Runs are separated by elapsed time: a line continues the run whose last time is t − 1; a line at t ≤ 2 with
    no such run starts a new run.
  - Run k is matched to the arm's k-th episode by `load_start` order, and wall time = load_start + t.
  - Start-up delay (ssh + JVM, a few s) is not corrected; error ≲ 10 s against 240–300-s windows.
  - If the number of runs per arm is not 18, this sub-part stops and is logged.
  - Per window: the ops-weighted mean of the per-second mean latency, and the median of the per-second p99. Both
    are arm-wide (all three coordinators).
- **Local read and write latency (Jolokia), faulted node:** Σ Δ`j_tbl_{read,write}_total_us` / Σ
  Δ`j_tbl_{read,write}_count` over the window's intervals. Coordinator latency (`j_cr_*`) on the faulted node is
  reported as an extra.
- **Report:** fault/baseline ratios and differences for each.

### (2) Explanation only: cross-node correlation of A's F3 residuals

- A's F3 residuals (unwinsorised, usable, finite) on days 5–7, per node.
- Averaged over clock-aligned windows of 10 s, 1 min, 10 min, 1 h; a window counts if it holds ≥ 1/3 of its
  intervals.
- Pearson correlation per node pair over windows present on both nodes; per arm the three pairs and their mean.

### (3) Memory and disk-contention candidates (defined here, before looking)

Each is a per-request (or per-I/O) cost, like the pre-registered fields:
- **continuous:** y = ln(P), x = the field's load, `ok` as F2/F3 (≥ 50 requests per 10 s), or as F7 (≥ 10 I/Os)
  for device fields;
- **count:** n events with exposure w, like F5.

"sys" means `/proc/pressure`; "cg" means the Cassandra cgroup. PSI is in µs per interval.

| Id | Kind | P or n / w | x |
| --- | --- | --- | --- |
| M1 | cont | sys PSI memory some s / request | x_req |
| M2 | cont | sys PSI memory full s / request | x_req |
| M3 | cont | cg PSI memory some s / request (`d_cg_mem_some_us`) | x_req |
| M4 | cont | cg PSI memory full s / request (raw `cg.memory_psi[1]`) | x_req |
| M5 | count | reclaim scans (`pgscan_kswapd` + `pgscan_direct`) / requests | x_req |
| M6 | count | sys file refaults / local reads (= F5 `filerefault`) | x_req |
| M7 | count | cg file refaults (`d_cg_ws_ref_file`) / local reads | x_req |
| D1 | cont | sys PSI io some s / request | x_req |
| D2 | cont | sys PSI io full s / request | x_req |
| D3 | cont | cg PSI io some s / request (raw `cg.io_psi[0]`) | x_req |
| D4 | cont | cg PSI io full s / request (raw `cg.io_psi[1]`) | x_req |
| D5 | cont | loop device (dm-0's slave, `sl`) ms per I/O, z = ln bytes/I/O (= F7 `slave`) | I/Os per s |
| D6 | cont | loop device mean in-flight I/Os = Δweighted-ms / (dt·1000) | I/Os per s |
| D7 | cont | vda (the disk holding the loop file, DAY1.md A6) ms per I/O, z = ln bytes/I/O (raw diskstats) | I/Os per s |
| D8 | cont | vda mean in-flight I/Os (raw diskstats) | I/Os per s |

Notes:
- **Raw-derived inputs** (M4, D3, D4, D7, D8): per-second cumulative counters in `raw/<node>/*.jsonl.gz`. For an
  interval [10g, 10g + 10) the value is the counter at the last record ≤ 10g + 10 minus that at the last record
  ≤ 10g. Days 3–8 only.
- **Zero values:** where P = 0 (likely for PSI full), the continuous definition marks the interval invalid, as the
  frozen `_cont` does. Coverage is reported by the checks.
- **Each candidate is built the A way:** `q2_lib.freeze_like` (curve day 3, models and references from day 4,
  h = 1.27·h0, curves on days 3–4) and judged by the frozen `judge_field` (training [3, 4], tests [5–7], CI 0.90,
  1000 reps, rng salt `verdict/<arm>/<id>`).
  - The candidates enter as extra registry entries inside the Python process only. No knee, no peer, no
    alternatives.
- **Day-8 shift:** the frozen `stages._fault_field` with the candidate's A model and curves, on the faulted node,
  for every `mem` and `disk` episode. Continuous: shift and one-sided lb in Δ₀; count: rate ratio and its lb.
  Reported against go (1.0 / 3.0) and kill (0.75 / 1.82) lines.

## 2026-10-10 11:43: run 19, `q5_raw.py` (Q5 part 3 inputs): OK, 11:43:35–11:46:25

Writes `tables/q5_raw.csv.gz` (not committed; rebuilt by the script).
- Per-interval deltas from 508–520 k raw records per node (days 3–8): 46.6 k of 46.8 k intervals per node.
- Raw span per interval 10.0 s on average (8.7–30 s).
- Inputs: cgroup PSI memory full and io some/full, and `vda` diskstats.

## 2026-10-10 11:47: run 20, `q5_candidates.py shared` and `dedicated` (Q5 part 3), started in the background

## 2026-10-10 11:47: run 21, `q5_truth.py` (Q5 part 1): PARTLY STOPPED by the plan's rule, 11:47:42–11:48:53

Writes `tables/q5_truth.csv` and `q5_truth_runs.csv`.
- **Client latency (load generator): stopped.** Each arm's `d8-s9000.out` and `.log` hold one cassandra-stress
  run only (1 "Running" line, 1 settings block, runs starting at t ≤ 2: 1).
  - Each episode's hold wrote the same file name (`--seq 9000`, `bin/kt-runner:145`), so every episode overwrote
    the previous one.
  - What survives is the last episode's run (episode 18 on each arm: mem 60% on n03 / d03, elapsed 1–2337 s
    shared, 1–2311 s dedicated), plus the last ~100 s of episode 17's run interleaved at the top.
  - Per the plan, no client latency is assigned to any episode.
- **Jolokia local read/write and coordinator latency, faulted node: complete for all 36 episodes.** Fault/baseline
  ratios:
  - **disk (fio):** local read 0.93 / 1.49 / 1.76 (shared 30/60/85% on n02), 0.72 (n03 60%); dedicated 1.08 /
    1.00 / 1.15, 1.08 (d03). Coordinator read: shared 1.03 / 1.31 / 2.41, 0.76; dedicated 0.64 / 1.04 / 1.13,
    0.92.
  - **mem:** local read shared 0.82 / 1.40 / 2.00, 1.06 (n03); dedicated 1.45 / 1.30 / 1.69, 1.55 (d03).
    Coordinator read: shared 0.75 / 0.68 / 2.27, 0.63; dedicated 1.17 / 1.41 / 1.05, 1.15.
  - All episodes are in `tables/q5_truth.csv`.

## 2026-10-10 11:49: run 22, `q5_corr.py` (Q5 part 2): OK, 11:49:38–11:51:33

`tables/q5_corr.csv`, `q5_corr_summary.csv`. Mean pairwise r of A's F3 residuals on days 5–7 (range over pairs):

| Window | Shared | Dedicated |
| --- | --- | --- |
| 10 s | 0.68 (0.67–0.68) | 0.45 (0.37–0.57) |
| 1 min | 0.66 (0.62–0.69) | 0.57 (0.47–0.72) |
| 10 min | 0.73 (0.70–0.78) | 0.79 (0.74–0.88) |
| 1 h | 0.75 (0.72–0.79) | 0.87 (0.85–0.91) |

On dedicated the pair d02–d03 is the highest at every window.

## 2026-10-10 12:07: switch from client latency to Jolokia (author's instruction, after the loss was found)

- **Why:** the author switched ground truth (1) from the load generator's client latency, lost for 17 of 18
  episodes per arm (run 21), to Jolokia on the faulted node. This was decided **after** the loss was found.
- **Judging expectation (b):** on coordinator latency, the closest to what the client sees, with the criteria
  fixed at 11:42 applied unchanged:
  - every `disk` episode: fault < 1.10 × baseline, both arms;
  - `mem` at 60% and 85%: ≥ 1.25 × baseline, both arms.
- **Jolokia results seen before the switch: yes.** Run 21 had already printed the fault/baseline ratios of local
  read, local write, coordinator read and coordinator write for all 36 episodes, and the disk and mem ratios were
  written into this log (run 21 entry) before the instruction.
  - The author's instruction came after that. The criteria for (b) were fixed at 11:42, before any of it.
- **Defined now, before the new computation:**
  - **Coordinator latency** = (Σ Δ`j_cr_read_total_us` + Σ Δ`j_cr_write_total_us`) / (Σ Δ`j_cr_read_count` +
    Σ Δ`j_cr_write_count`) over the window; read and write are also given separately.
  - **Local read / write** as in run 21.
  - **Percent change** = 100 × (fault / baseline − 1).
  - **90% interval:** moving-block bootstrap over the window's 10-s intervals (blocks of 6 = 1 min), baseline and
    fault resampled independently, ratio of sums each time; 2000 reps, seed 4242.
  - **Grouping:** by fault type, then load level, then node.

## 2026-10-10 12:07: run 23, `q5_jolokia.py` (Q5 part 1 after the switch): OK, 12:07:49–12:11:40

Writes `tables/q5_jolokia.csv`: % change, fault vs own baseline, faulted node, with 90% moving-block bootstrap
intervals, all 36 episodes.

**Coordinator latency (read + write)** on the episodes that bear on (b):

| Episode | Shared | Dedicated |
| --- | --- | --- |
| disk 30% | −5 [−26, +86] | −35 [−56, −15] |
| disk 60% | +29 [−32, +162] (n02); −23 [−39, +14] (n03) | +4 [−6, +21] (d02); −8 [−24, +5] (d03) |
| disk 85% | +137 [+119, +276] | +13 [+3, +22] |
| mem 30% | −28 [−57, +29] | +17 [+10, +29] |
| mem 60% | −32 [−62, +33] (n02); −37 [−62, +27] (n03) | +40 [+31, +63] (d02); +15 [+10, +23] (d03) |
| mem 85% | +120 [+2, +341] | +6 [−6, +15] |

**Expectation (b), judged on coordinator latency** with the 11:42 criteria: **not held**, in both halves.
- **disk below +10%:** fails on shared (+29 at 60% on n02; +137 at 85%) and on dedicated (+13 at 85%).
- **mem at 60% and 85% at or above +25%:** fails on 4 of 6. Only dedicated 60% on d02 (+40) and shared 85% (+120)
  reach it.

**Caveat:** the shared intervals are wide (baseline and fault windows of 24–30 intervals with heavy-tailed
latency). In a few rows the percentile interval does not contain the point estimate (for example dedicated cpu
30%: −20 [−21, −14]; shared disk 85%: +137 [+119, +276]). The resampled ratio of sums is skewed there, so those
intervals are only rough.

## 2026-10-10 12:16: correction to run 23's caveat (pointed out by the author)

The caveat's examples were wrong: −20 lies inside [−21, −14] and +137 inside [+119, +276].
- A check over all 36 episodes × 5 measures (local read, local write, coordinator, coordinator read, coordinator
  write) finds **no** estimate outside its 90% interval.
- The claim is withdrawn. What stands is that the shared intervals are wide.

## 2026-10-10 12:16: added view (author's instruction, not in the plan), defined before any run-20 result exists

Run 20 is still running and has printed nothing; no candidate result has been seen.
- **"Node clearly slowed"** = the episode's local read latency change on the faulted node has its 90% interval
  above zero (`local_read_pct_lo` > 0, run 23).
- **The view:** each memory and disk candidate's day-8 shift (lb, against go and kill lines) on the `mem` and
  `disk` episodes that clearly slowed only. A candidate is not judged on an episode where the node did not
  measurably slow.
- **Qualifying episodes:**
  - mem: dedicated 30% d02, 60% d02, 60% d03, 85% d02; shared 85% n02;
  - disk: dedicated 60% d03, 85% d02; shared 60% n02, 85% n02.
- The planned view over all mem/disk episodes is reported as well.

## 2026-10-10 13:35: run 20 stopped (no result); rerun as run 24, single-threaded and per candidate

**Stopped at 13:35:09** after 1 h 48 min (started 11:47:17), on the author's instruction, with nothing written: neither
arm had finished building its 15 candidates, and no candidate result was produced or seen.
- **Reason:** a read-only check of `/proc/<pid>/environ` found neither `OPENBLAS_NUM_THREADS` nor `OMP_NUM_THREADS`
  set in either process (pids 20372, 20373). Each ran 23 threads at ~480–490% CPU.
  - `bin/kt` sets both to 1 before numpy is imported, because on a many-core machine OpenBLAS's idle threads spin and
    make the analysis several times slower; results do not change (`bin/kt:27–30`). Run 20 was started outside
    `bin/kt` without them.
  - Run 20 was also a child of the Claude Code session, not detached, and wrote nothing until an arm was complete.
- **Code change (the only one):** `q5_candidates.py` `main` now loops over the candidates one at a time
  (`ST.CUSUM_FIELDS = [cid]` → `freeze_like` → `judge(fields=[cid])` → `fault_shifts`), and after each one writes
  `tables/q5_cand_<arm>_<cid>.json` and rewrites `q5_cand_checks_<arm>.csv` and `q5_cand_day8_<arm>.csv` with all
  candidates done so far.
  - Candidate definitions, `fault_shifts`, `summary` and the days are unchanged.
  - Results equal the all-at-once version: `freeze_like` builds each field independently, and `judge` seeds its rng
    per field (`ST._rng(cfg, f"verdict/{arm}/{fid}")`). The stages functions that loop over `CUSUM_FIELDS` (power,
    choose, freeze, verdict) are not called.
- **Run 24:** both arms in parallel, `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`, detached with `nohup setsid`, logs in
  `explore/logs/q5_cand_<arm>.log`.
- Started 13:35:46: pids 22743 (shared) and 22744 (dedicated), parent pid 1. Checked: both variables are 1 in each
  process's environment and each runs 1 thread at ~99% CPU.

## 2026-10-10 14:04: run 24 stopped by a container restart after M4; resumed at M5

**Stop:** both arms' logs end at `M4: done at 439s` (the last file write was 13:43:14, `q5_cand_day8_<arm>.csv`), with
no `M5: built` line, no `done in` line and no traceback. stderr was going to the same log (`> log 2>&1`), and no
`nohup.out` exists. No q5_candidates process was alive at 14:02.
- **Saved, both arms:** M1–M4 (`tables/q5_cand_<arm>_M1..M4.json`; 4 rows in `q5_cand_checks_<arm>.csv`, 32 in
  `q5_cand_day8_<arm>.csv`). **Next:** M5, which was being built when the run stopped.

**Cause: the container was restarted from outside, not a crash in the script.**
- PID 1 (`docker-init -- sleep infinity`) started at **13:47:24**. All container processes started at or after that
  time, so the run-24 pids 22743/22744 were killed with the container. The WSL kernel was not rebooted
  (`uptime -s` 2026-10-09 20:16:07). `/tmp` files from 10-02 are still there, so the container was restarted, not
  recreated.
- **Not an OOM kill** *(conclusion corrected at 14:40 below: the cause was memory; the kernel counter stands)*:
  `/proc/vmstat` `oom_kill 0` since that kernel boot, which covers 13:43–13:47. 15.8 GB RAM, of
  which 1.3 GB is used now. dmesg cannot be read in the container (`Operation not permitted`), and there is no
  journal or docker socket, so the host-side reason for the restart cannot be seen from inside.
- No Python exception (none in the logs), so there was no bug to fix.

**Code change (resume only, no candidate definition changed):** `main(arm, start=None)` takes an optional second
argument, the first unsaved candidate. It reloads the earlier candidates' rows from `q5_cand_checks_<arm>.csv` and
`q5_cand_day8_<arm>.csv` (read with `float_precision="round_trip"`), so the rewritten CSVs keep them, and loops from
`start`. Checked before launch: reading and rewriting these four CSVs gives byte-identical files. Without
`round_trip`, pandas changed a last digit (`fa_ratio_k2` …173 → …171). `CANDS`, `fault_shifts`, `summary`, the days and
the per-candidate loop are unchanged. Pre-resume copies of the four CSVs and the script are in the session scratchpad.

**Resumed 14:03:56:** `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 nohup setsid .venv/bin/python -W ignore
results/killtest/explore/q5_candidates.py <arm> M5 >> explore/logs/q5_cand_<arm>.log 2>&1`. The logs are appended
to, after a `=== run 24 resumed at M5 ... ===` line. Pids 364 (shared) and 365 (dedicated), parent pid 1. Each has
both variables at 1 and runs 1 thread at ~98% CPU. Both logged `resuming at M5; kept 4 check rows and 32 day-8 rows
of ['M1', 'M2', 'M3', 'M4']`.
- A detached process does not survive a container restart. If the container restarts again, resume at the first
  candidate with no `tables/q5_cand_<arm>_<cid>.json`.

## 2026-10-10 14:40: run 24 stopped twice more; the cause is memory; bounded cache, checked identical, resumed one arm at a time

**Three events, recorded separately.**
- **13:47:24 (correction of the 14:04 entry, wording agreed with the author):** the cause was memory. Both arms had
  started building M5 at about 13:43, and two M5 builds need about 19 GB of the container's 15.5 GB (measured below).
  The kernel recorded no OOM kill (`/proc/vmstat` `oom_kill 0` on that same kernel, a counter that includes cgroup
  kills), so what restarted the container is not visible from inside. Docker reports `OOMKilled` true (author).
- **About 14:10:** both run-24 processes (pids 364 shared, 365 dedicated) were gone with no traceback, while the
  container stayed up (author). This was before the memory cap existed. The dedicated log ends at `M5: done at 344s`
  (last write 14:09:43, `q5_cand_day8_dedicated.csv`). The shared log's last line is `resuming at M5` (14:03:58), so
  shared was still in M5. Docker reports `OOMKilled` true (author). This matches the measurement below: dedicated was
  holding about 10.4 GB of M5 tables when it started M6, while shared was building M5.
  - **Saved, dedicated:** M1–M5. **Saved, shared:** M1–M4.
- **14:16:16:** the whole WSL VM restarted (`uptime -s` 2026-10-10 14:16:16; container PID 1 started 14:16:27), with
  nothing heavy running. The cause is not visible from inside. The counters read after it (`/proc/vmstat`
  `oom_kill 0`; cgroup `memory.events` `oom 0`, `oom_kill 0`; `memory.peak` 0.81 GB) cover only the time since
  14:16, so they say nothing about the earlier stops.

**What M5 brought that M1–M4 did not: no new data, but the count chains' cache.**
- The inputs are small (`work/intervals` 131 MB, `work/links` 7.4 MB, `q5_raw.csv.gz` 10.8 MB, read once at import).
- M5 is the first `count` candidate (M6 and M7 are the others). Count candidates go through `arl_count`, which builds
  a cumulative table of length `nbinom.ppf(1 − 1e-13)` (`ktlib/analysis/cusum.py:89–93`). These tables are memoised in
  a process-wide `@lru_cache(maxsize=4096)` (`cusum.py:84`) that is never cleared between candidates.
  - M5 counts pgscan **pages**, with healthy counts `mu0` of 2.2e4–1.1e6 per interval, so each table is ~31–33 MB at
    ratio 1 and ~100 MB at ratio 3.
  - The go/kill ratio search (`count_go_ratio`, `checks.py:715`) calls the chain with many distinct ratios, each
    adding new tables.
- M1–M4 are `cont` and never use this cache.

**Measured (probe `q5_memprobe.py`, log `logs/q5_memprobe_dedicated.log`, 14:19:57–14:26:07).** Dedicated alone, the
same steps as `main`, nothing written, under `ulimit -v 13000000` (KiB = 13.3 GB):

| step | peak RSS | count tables cached |
| --- | --- | --- |
| M5 built (241 s) | 9.70 GB | 583, 9.45 GB (largest 49 MB, 34 distinct ratios) |
| M5 judged (289 s) | 10.82 GB | 649, 10.44 GB |
| M5 day 8 (300 s) | 10.83 GB | 649, 10.44 GB |
| M6 build | `MemoryError: Unable to allocate 14.9 MiB` in `count_go_ratio` | |

- One arm alone did not fit: the M5 tables stay alive into M6. The cap made it fail with a Python error instead of
  the OOM killer. The probe's M5 verdict was `go`, as saved.

**Code change (author's choice: maxsize 64 plus clear; no candidate definition changed).** In `q5_candidates.py`
only; `ktlib/` is unchanged:
- `K._count_table_cached = lru_cache(maxsize=64)(K._count_table)`: the same function in a smaller cache.
  `arl_count` looks the name up at call time, so the swap takes effect. This bounds the cache at about
  64 × 49 MB ≈ 3 GB.
- `K._count_table_cached.cache_clear()` after each candidate.
- Per-candidate peak memory: `VmHWM` is reset via `/proc/self/clear_refs` ← `5` at the start of each candidate and
  printed with the cache counts in the `done` line.
- For the check run only: an output directory `Q5_OUT` (default `tables/`) and an optional last candidate
  (`<arm> <first> <last>`).
- The pre-change copy is in the session scratchpad.

**Check: dedicated M5 rerun with the new cache, into `tables/q5_verify_cache/`** (14:32:07–14:39:27, pid 824, log
`logs/q5_verify_cache_dedicated_M5.log`):
- `q5_cand_dedicated_M5.json`, `q5_cand_checks_dedicated.csv` and `q5_cand_day8_dedicated.csv` are **byte-identical**
  to the saved files (sha256 08363b64…, 3de50f4b…, 166ea2df…).
- The saved dedicated files were unchanged afterwards (sha256 checked against copies taken before the run).
- Cost: 433 s instead of 344 s (1375 tables built, 1628 reused). **Peak memory 2.31 GB** instead of 10.83 GB.

**Resume, one arm at a time:** `ulimit -v 13000000`, `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 nohup setsid`, logs
appended after a `=== run 24 resumed at ... ===` line.
- **Dedicated from M6:** started 14:39:43, pid 1133, parent pid 1. Checked: 1 thread at ~100% CPU, both variables at
  1, no `Q5_OUT`, `Max address space` 13312000000 bytes.
- **Shared from M5:** to start when dedicated has finished.
- **Per-candidate peak memory:** reported below as each arm finishes.

**Found after dedicated resumed (14:46): two defects in `main`; no result number affected.**
- **`n/a` lost on resume** (from the 14:04 resume code): `read_csv` reads the text `n/a` as missing by default. A
  count candidate's `detection` status is `n/a`, so the kept M5 row was written back with that cell blank:
  - saved: `…,2.4873124198580457e-05,n/a,,`
  - rewritten at 14:44:28: `…,2.4873124198580457e-05,,,`
  - Every other byte of M1–M5 is unchanged, and the day-8 CSV's M1–M5 bytes are identical. The 14:04 byte-identity
    check had passed because M1–M4 (`cont`) have no `n/a` cell.
  - **Fix:** `keep_default_na=False, na_values=[""]`, so only blank cells are missing. Checked: with the fix, reading
    and rewriting each of the six q5 checks/day-8 CSVs (both arms, plus the pre-resume copies) is byte-identical. With
    the old reader, the two files containing `n/a` differ.
  - Dedicated (pid 1133) still runs the old code and keeps the blank M5 cell in memory. When it finishes, its M5 row
    will be restored from the pre-resume copy (only that line, checked to differ only in that cell). Shared starts
    with the fixed code.
- **Resume line not printed** (my slip in this change): the new `if last:` lines went in above the resume `print`,
  which placed the print under `if last:`. As a result, the dedicated M6 resume logged no `resuming at M6; kept …`
  line. It affects the log only. Fixed by moving the print back.

**Dedicated finished M6–D8 at 14:59:24 (`dedicated done in 1172s`, no error).** Peak memory per candidate (`VmHWM`,
from the `done` lines of `logs/q5_cand_dedicated.log`):

| cand | time (s) | peak memory | count tables built / reused |
| --- | --- | --- | --- |
| M5 (check run, 14:32) | 433 | 2.31 GB | 1375 / 1628 |
| M6 | 292 | 1.85 GB | 1353 / 1628 |
| M7 | 286 | 1.93 GB | 1375 / 1606 |
| D1–D8 | 71–79 each | 1.38 GB each | 0 / 0 (`cont`) |

- **M5 row restored at 14:59:** line 6 of `q5_cand_checks_dedicated.csv` was replaced by the pre-resume line (checked
  first: the two lines differed only in the `n/a` cell).
  - Now bytes 1–1080 (header and M1–M5) are identical to the pre-resume file.
  - The file has 15 rows, and `q5_cand_day8_dedicated.csv` has 8 rows for each of the 15 candidates. There are 15
    `q5_cand_dedicated_<cid>.json` files.
  - Pre-repair copy in the session scratchpad.
- **Shared from M5:** started 14:59:42 with the fixed code, pid 2244, parent pid 1. Checked: 1 thread at ~100% CPU,
  both variables at 1, `Max address space` 13312000000 bytes. It logged `resuming at M5; kept 4 check rows and 32
  day-8 rows of ['M1', 'M2', 'M3', 'M4']`.

**Shared finished M5–D8 at 15:33:16 (`shared done in 2008s`, no error).** Run 24 is complete on both arms: for each
arm, 15 `q5_cand_<arm>_<cid>.json`, 15 rows in `q5_cand_checks_<arm>.csv`, and 8 rows for each candidate in
`q5_cand_day8_<arm>.csv`. Peak memory per candidate (`VmHWM`, `logs/q5_cand_shared.log`):

| cand | time (s) | peak memory | count tables built / reused |
| --- | --- | --- | --- |
| M5 | 568 | 2.80 GB | 1375 / 1617 |
| M6 | 368 | 2.23 GB | 1309 / 1672 |
| M7 | 403 | 2.29 GB | 1375 / 1606 |
| D1–D8 | 79–92 each | 1.66 GB each | 0 / 0 (`cont`) |

- The largest peak on either arm is 2.80 GB (shared M5), against the 13.3 GB cap and 15.5 GB of RAM.
- **Consistency check (15:36):** each arm's checks CSV was rebuilt from its 15 JSONs with the script's own
  `summary()` and compared cell by cell.
  - All cells of all 30 rows match, except `det_median_25/50` cells that are `inf` in the CSVs and blank in the
    rebuild (15 cells). The JSON dump stores `inf` as `null`, so that is the rebuild's limitation.
  - This covers the shared M1–M4 rows kept on resume, the restored dedicated M5 row, and the `n/a` cells
    (dedicated M5–M7, shared M5–M7).
  - The pre-resume copies of the shared CSVs from the 14:04 session's scratchpad no longer exist, so this rebuild is
    the check for shared.
- No candidate result has been looked at beyond what the logs print; the analysis of run 24 is the next step.

## 2026-10-10 15:44: run 25, `q5_view.py` (Q5 report step): OK; EXPLORE-05.md written

Writes `tables/q5_view.csv` and `q5_view_summary.csv` from run 24's day-8 and checks CSVs and run 23's Jolokia
table.
- **Episode check:** the episodes whose faulted node clearly slowed (`local_read_pct_lo` > 0) equal the 12:16 list
  (asserted in the script).
- **Grading:** each episode is graded with the frozen real-fault lines (`config/killtest.yaml` `real_faults`: go_lb
  1.0, kill_lb 0.75, count_go_lb 3.0, count_kill_lb 1.82).
- **Defined in the report, after run 24's log printouts had been seen:**
  - "stable" = burn-in verdict go;
  - "moves clearly" = graded go;
  - each candidate is judged on its own kind of fault.
- **Answer: none.** Only M5–M7 are stable, and they are kill in every view `mem` episode. Only D7 reaches go in
  the view's `disk` episodes, and it is kill at burn-in.
- **(c): not held.** No memory candidate reaches go in any dedicated `mem` episode.
- **(a): held**, with the 11:42 criteria on run 22.
- **Found:** the raw-derived inputs (`q5_raw.csv.gz`) end at 2026-10-09 21:09:50 on all six nodes, so M4, D3, D4,
  D7 and D8 have no data in episode 18 on either arm.

## 2026-10-10 16:00: correction to the reader `q5_raw.py` (run 19); run 26 refills episode 18

**Found (read-only check, after EXPLORE-05):** the raw-derived inputs ended at 2026-10-09 21:09:50 on all six nodes.
- **The data is complete.** The six `<node>-20261009T210000.jsonl.gz` files run to 21:59:59.
  - On the laptop and in the archive (`/out/killtest-data-20261009T223458Z.tar`) they have the same sha256.
  - Episode 18's windows hold 599 (d03) and 598 (n03) records, every one with cgroup PSI and vda stats.
- **The reader cut it off.** `q5_raw.py` had `T_TO = 2026-10-09 21:00 + 600 s` and dropped every record after
  21:10:00, so every interval after that was left NaN.
  - The only episode affected is episode 18 on both arms (from 21:21:52 dedicated, 21:29:37 shared).
  - The five raw-derived candidates (M4, D3, D4, D7, D8) had no data there.

**Correction (author's instruction):** `T_TO = 2026-10-09 22:00 + 600 s`, past the last interval (21:49:30) and the
end of the raw files.

**Run 26, all detached, `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`, `ulimit -v 13000000`:**
- **`q5_raw.py`** (log `logs/q5_raw_rerun.log`, finished 16:02:11): every interval of every node now has values
  (e.g. d01 46779 of 46779).
  - Compared with the run-19 table, 1289 rows changed, all after 21:10:00, every one from NaN to finite.
  - No row up to the old cutoff changed, and no NaN remains.
- **`q5_candidates.py` with a new option `Q5_ONLY=M4,D3,D4,D7,D8`**, which reruns just those candidates, keeps
  every other candidate's saved rows, and writes rows in `CANDS` order. Checked before the run: reading, reordering
  and rewriting the four checks/day-8 CSVs is byte-identical.
  - **Dedicated:** 16:03:07–16:10:06, pid 4403.
  - **Shared:** 16:10:22–16:17:24, pid 4588.
  - Each was checked at start: parent pid 1, 1 thread, both variables at 1, `Max address space` 13312000000.
  - Peak memory per candidate (`VmHWM`) was 0.68–0.72 GB on both arms. That is lower than the 1.38–1.66 GB of run
    24, where earlier candidates had left memory in the same process.
- **Checked:**
  - the ten candidate JSONs (models and burn-in results) and both checks CSVs are byte-identical to the committed
    files;
  - in the day-8 CSVs, exactly the five episode-18 rows per arm changed, from no data to values.

**Episode 18 now (point / lb in Δ₀, grade):**

| Cand | Dedicated mem 60% d03 (slowed) | Shared mem 60% n03 (not slowed) |
| --- | --- | --- |
| M4 | −1.85 / −2.10 kill | −2.42 / −3.10 kill |
| D3 | 0.80 / 0.53 kill | −2.89 / −9.38 kill |
| D4 | 0.16 / −0.18 kill | −3.11 / −10.39 kill |
| D7 | −2.41 / −2.55 kill | −0.15 / −0.76 kill |
| D8 | 1.49 / 1.29 **go** | 0.95 / 0.28 kill |

- **`q5_view.py` rerun.** In `q5_view.csv`, only these ten rows changed. In `q5_view_summary.csv`, only M4's
  episode-18 grade changed (no data → kill on both arms).
- **The answer is unchanged:** no candidate both stays stable at burn-in and moves clearly in the view's episodes.
- **(c) is unchanged:** not held. M4 at 60% on d03 is kill, so no memory candidate reaches go in any dedicated
  `mem` episode.
- **New go:** D8 in dedicated mem 60% on d03. It is a disk candidate in a `mem` episode, and kill at burn-in.
- **EXPLORE-05.md updated:** the ten cells, the "no data" note (now describing the correction), the M4 summary row,
  the D6/D8 sentence, the Limits bullet, and the runs list.

## 2026-10-12 07:44: run 27, `q6_power.py`, design calculation for amendment A10 (section 13 item 3), planned before running

**A design calculation, not an exploration question.** It uses only noise estimates (per-bin residual SD,
autocorrelation, rows per bin, cross-node correlation) from data already open. It computes no verdict, threshold,
fault shift or field value beyond those. No expectation is recorded, because nothing is being tested. Asked by the
author on 12 October.

- **Question:** for a perfectly stable peer-relative field on six nodes, what is the probability of passing the bias
  go line with A5's per-node rule (`peer_rule: node_interval`), for k = 1 to 8 test days? Asked for F3-rel and
  F7-rel.
- **Inputs:** dedicated arm, model A (final curves days 3–4, `q2_model_A_dedicated.json`; test days 5–7). They are
  computed as the frozen `judge_field` and `stage_power` compute them:
  - per-bin SD: `pooled_sd`, checked equal to `q2_result_A_dedicated.json` `noise.sd_bin`;
  - ρ: mean of the per-unit `fit_ar1`;
  - rows: `row_counts('test')` / 3 per day;
  - cross-node correlation: `node_correlation`, on 7-minute segment means.
- **Simulation:** the pre-registered sample-size rule's `oc.bias_pass_prob`, called as `stage_power` calls it, with
  `nodes = 6` and `peer = True`. The function differences the peers itself; `oc_reps` is 2000 and the seed is
  fixed.
  - **A (main):** the primary F3 and F7 noise, ρ and cross-node correlation.
  - **B (F3 sensitivity):** the measured F3-rel SD, which has 2 peers, converted to an independent per-node SD
    (÷ √1.5), with r = 0 and the peer residuals' ρ.
  - **C (cross-check):** A with 3 nodes and k = 3, the configuration behind EXPLORE-04's 0.0.
- **Also to state:** which quantity EXPLORE-04's "OC pass probability 0.0" is. It is `stages._oc` →
  `oc.bias_pass_prob_boot`: the run's own bootstrap replicates re-centred at zero, with the interval half-widths the
  check actually used. That is 3 nodes, 2 training days and k = 3 test days (5–7), under the peer rule. It is not
  the parametric `bias_pass_prob` of the sample-size rule.
- **How it runs:** detached (`nohup setsid`), single-threaded (BLAS variables at 1), with
  `ulimit -v 13312000`, logging to `logs/q6_power.log`. Outputs are `tables/q6_power.json` and `q6_power.csv`.

### Run 27 result: OK, 07:45–07:46 (31 s), pid 4188, 1 thread, BLAS variables at 1, address space capped

`tables/q6_power.json`, `q6_power.csv`, `logs/q6_power.log`. Per-bin SDs equal `q2_result_A_dedicated.json`
`noise.sd_bin` for F3 and F7 (checked in the script).

**Inputs** (dedicated, model A, test days 5–7):

| Field | SD (pooled) | ρ (per unit) | Cross-node r of 7-min segment means | Rows per node per day, by bin |
| --- | --- | --- | --- | --- |
| F3 | 0.286 (0.16–0.38 by bin) | 0.581 (0.56, 0.58, 0.60) | 0.760 | 317–918 |
| F7 | 0.112 (0.08–0.16 by bin) | 0.424 (d01 0.76, d02 0.24, d03 0.28) | 0.032 | 317–916 |
| F3-rel (2 peers) | 0.259 | 0.363 | (not used: r = 0) | 317–918 |

**P(bias go | stable), six nodes, A5 per-node rule, `oc.bias_pass_prob`, 2000 reps:**

| k (test days) | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F3-rel, A (primary noise, r = 0.76) | 0.000 | 0.000 | 0.000 | 0.006 | 0.017 | 0.024 | 0.033 | 0.039 |
| F3-rel, B (measured F3-rel noise, r = 0) | 0.000 | 0.000 | 0.000 | 0.001 | 0.002 | 0.003 | 0.006 | 0.008 |
| F7-rel, A (primary noise, r = 0.03) | 0.040 | 0.459 | 0.700 | 0.806 | 0.857 | 0.893 | 0.917 | 0.926 |

- **Cross-check C** (3 nodes, k = 3): F3 0.004 and F7 0.659.
- **Why F3 stays low:** the per-cell error has a curve term from the 2 training days, and test days do not
  shrink it. For F3 at the top bin (SD 0.38, ρ 0.58, 665 rows a day), z·SE alone is 0.020 at k = 8, against a line
  of 0.043. Across 66 node-bin cells, the chance that every cell's |error| + z·SE stays inside the line is small.
- **F7** first reaches 0.9 at k = 7. Its d01 ρ (0.76) and SD carry model A's d01 centring artefact (EXPLORE-04).
- **EXPLORE-04's 0.0** is `oc.bias_pass_prob_boot`, the bootstrap version: 3 nodes, 2 training days, k = 3, peer
  rule. The parametric rule gives 0.004 for the same configuration. Both are P(bias go | stable), estimated
  differently.

## 2026-10-12 07:54: Q6 (EXPLORE-06) plan, written before any Q6 computation

**Question:** in the day-8 disk-contention (fio) episodes, does raw D7's response come from fio's own I/O on vda,
rather than from slower Cassandra I/O?

**Already seen:**
- everything in EXPLORE-01 to -05;
- in particular, EXPLORE-05's D5 (loop0's ms per I/O) graded kill in every day-8 contention episode on both arms,
  while D7 (vda's ms per I/O) graded go in 4 of 4 on dedicated and 3 of 4 on shared;
- day-8 vda and loop0 I/O counts and rates have not been computed or looked at.

### Expectation recorded by the author (verbatim), before any Q6 run, written after D5 was seen

> "In every contention episode, the rise in vda's completed I/Os per second minus the rise in loop0's (fault minutes
> 2–5 against the 5-minute baseline) is within ±20% of fio's configured rate for that node, so raw D7's response is
> explained by fio's own I/O, not by slower Cassandra I/O."

Fixed now, to judge it:
- **Episodes:** every day-8 episode with fault `disk`, both arms (8 in all: dedicated 4, 5, 6 on d02 and 12 on
  d03; shared 4, 5, 6 on n02 and 12 on n03).
- **Windows:** the frozen `stages._episode_windows`: baseline [baseline_start, fault_start]; fault
  [fault_start + 60 s, fault_end], which is fault minutes 2–5.
- **Completed I/Os per second, per device and window:** Δ(reads + writes) between the last raw record at or before
  each window edge, divided by the time between those two records. The source is raw per-second diskstats,
  `disk.vda` and `disk.loop0`.
- **Rise:** fault minus baseline.
- **Configured rate:** int(frac × `KT_DISK_IOPS`) (`kt-fault.sh:92`). frac is the episode's `params[0]` (0.25);
  `KT_DISK_IOPS` is from DAY1.md:326. That gives d02 5492, d03 5687, n02 5856 and n03 1548.
- **Held** if (rise in vda − rise in loop0) / configured rate is in [0.8, 1.2] in all 8 episodes. The count is
  reported either way.
- **Also reported, descriptive:** each window's vda and loop0 ms per I/O.

Run 28: `q6_contention.py`, detached and single-threaded, logging to `logs/q6_contention.log`, writing
`tables/q6_contention.csv`.

## 2026-10-12 07:54: run 29, `q6_power_train.py`, design calculation extending run 27, planned before running

A design calculation from noise estimates only, with no expectation (nothing is tested). Asked by the author on
12 October.
- **Grid:** P(bias go | stable) for F3-rel and F7-rel, six nodes, A5's per-node rule (`oc.bias_pass_prob`,
  `peer=True`), for t = 2 to 6 training days and k = 1 to 8 test days.
  - n_train = t × rows per day, so the curve's error shrinks with the training data; n_test = k × rows per day.
  - The inputs are run 27's case A, read from `tables/q6_power.json`.
  - t = 2 reproduces run 27's A row (same seed).
- **Cheapest combination:** for each field, the smallest t + k reaching 0.90 (ties broken by fewer training days),
  or none.
- **Limiting bins:** for F3-rel, each load bin's own pass probability (the simulation restricted to that bin), at
  (t, k) = (2, 4) and (6, 8).
- **Outputs:** `tables/q6_power_train.csv`, `q6_power_bins.csv` and `logs/q6_power_train.log`.

## 2026-10-12 07:55: run 28, `q6_contention.py` (EXPLORE-06): OK; expectation held in 8 of 8 episodes

Detached as pid 4587, 1 thread, BLAS variables at 1, address space capped. Writes `tables/q6_contention.csv` and
`logs/q6_contention.log`.

| Arm | Ep | Load | Node | Configured fio IOPS | vda I/O/s base → fault | loop0 I/O/s base → fault | (Δvda − Δloop0) / configured | vda ms/IO base → fault | loop0 ms/IO base → fault |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dedicated | 4 | 30 | d02 | 5492 | 1977 → 6648 | 1954 → 1147 | 0.998 | 0.790 → 0.291 | 0.786 → 0.788 |
| dedicated | 5 | 60 | d02 | 5492 | 2257 → 7039 | 2241 → 1533 | 1.000 | 0.722 → 0.324 | 0.723 → 0.708 |
| dedicated | 6 | 85 | d02 | 5492 | 2859 → 8278 | 2843 → 2766 | 1.001 | 0.660 → 0.414 | 0.675 → 0.714 |
| dedicated | 12 | 60 | d03 | 5687 | 3918 → 9058 | 3898 → 3351 | 1.000 | 0.643 → 0.412 | 0.643 → 0.631 |
| shared | 4 | 30 | n02 | 5856 | 1760 → 7453 | 1749 → 1585 | 1.000 | 0.414 → 0.244 | 0.510 → 0.395 |
| shared | 5 | 60 | n02 | 5856 | 5596 → 10621 | 5571 → 4743 | 1.000 | 0.354 → 0.281 | 0.429 → 0.395 |
| shared | 6 | 85 | n02 | 5856 | 8035 → 11448 | 8008 → 5567 | 1.000 | 0.409 → 0.302 | 0.470 → 0.422 |
| shared | 12 | 60 | n03 | 1548 | 3525 → 5274 | 3489 → 3707 | 0.989 | 1.152 → 0.716 | 1.160 → 0.846 |

Window spans: baseline 301–303 s, fault 241 s, between raw records.

- **Expectation: held in 8 of 8.** The ratio is 0.989–1.001 everywhere: fio ran at its configured rate, and vda's
  extra I/O is fio's.
- **Not part of the expectation, descriptive:**
  - vda's raw ms per I/O *fell* in every episode (fio's 4 KB reads are faster than the mix). So D7's positive
    residual shift comes from the load axis: x (vda I/O/s) jumped by fio's rate, and the curve predicts lower
    latency there. It does not come from slower I/O.
  - loop0's ms per I/O stayed within −0.31 to +0.04 ms of baseline.
  - loop0's I/O rate fell in 7 of 8 episodes (by 3–41%; first written as 3–43%, corrected 2026-10-12 08:41, see below) and rose 6% in the eighth. Why was not examined.

## 2026-10-12 07:55: run 29, `q6_power_train.py` (design calculation): OK

Detached as pid 4588, 1 thread, BLAS variables at 1. Writes `tables/q6_power_train.csv`, `q6_power_bins.csv` and
`logs/q6_power_train.log`. The t = 2 row equals run 27's A row to 3 decimals.

**P(bias go | stable), six nodes, A5 per-node rule; rows are training days t, columns test days k:**

F3-rel:

| t \ k | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | 0.000 | 0.000 | 0.000 | 0.006 | 0.016 | 0.024 | 0.032 | 0.038 |
| 3 | 0.000 | 0.000 | 0.018 | 0.072 | 0.129 | 0.182 | 0.234 | 0.274 |
| 4 | 0.000 | 0.002 | 0.069 | 0.182 | 0.292 | 0.382 | 0.478 | 0.540 |
| 5 | 0.000 | 0.006 | 0.123 | 0.292 | 0.436 | 0.560 | 0.646 | 0.706 |
| 6 | 0.000 | 0.013 | 0.178 | 0.388 | 0.564 | 0.672 | 0.754 | 0.810 |

F7-rel:

| t \ k | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | 0.040 | 0.458 | 0.700 | 0.806 | 0.856 | 0.892 | 0.916 | 0.926 |
| 3 | 0.114 | 0.696 | 0.894 | 0.954 | 0.976 | 0.986 | 0.989 | 0.992 |
| 4 | 0.171 | 0.806 | 0.958 | 0.986 | 0.995 | 0.998 | 0.999 | 0.999 |
| 5 | 0.218 | 0.862 | 0.978 | 0.996 | 0.999 | 0.999 | 0.999 | 0.999 |
| 6 | 0.256 | 0.900 | 0.988 | 0.998 | 0.999 | 1.000 | 1.000 | 1.000 |

- **Cheapest combination reaching 0.90:**
  - F3-rel: none in the grid; the best is 0.810 at t = 6, k = 8.
  - F7-rel: t = 3, k = 4 (7 days, 0.954). t = 4, k = 3 is also 7 days (0.958). No 6-day combination reaches 0.90:
    the best is t = 3, k = 3 at 0.894.
- **F3-rel's limiting bins**, each bin's own pass probability:

  | Bin | Load | SD | Rows per day | t = 2, k = 4 | t = 6, k = 8 |
  | --- | --- | --- | --- | --- | --- |
  | 9 | 90% | 0.366 | 317 | 0.028 | 0.812 |
  | 8 | 80% | 0.363 | 570 | 0.464 | 0.996 |
  | 10 | 95% | 0.380 | 665 | 0.535 | 0.998 |
  | 7 | 70% | 0.341 | 649 | 0.742 | 1.000 |
  | 6 | 60% | 0.296 | 697 | 0.958 | 1.000 |

  Bins 0–5 are at least 0.995 in both cases. Bin 9 is the binding one: it has the fewest rows of any bin and nearly
  the highest SD.

## 2026-10-12 08:41: correction to run 28's summary (found by local Claude while checking amendment v3)

Run 28's descriptive note said loop0's I/O rate fell "by 3–43%". The largest fall is 41.3%: d02 at 30% load, from
1954 to 1147 I/O/s (`tables/q6_contention.csv`, `base_loop0_iops` and `fault_loop0_iops`).
- **Falls:** 41.3, 31.6, 30.5, 14.9, 14.0, 9.4 and 2.7%. n03 (shared, episode 12) rose 6.3%.
- **Corrected to 3–41%** in run 28's entry above and in EXPLORE-06.md.
- The table, the expectation's result (8 of 8) and every other number are unchanged. The wrong figure had also
  reached the amendment draft v3, and is fixed in v3.1.
