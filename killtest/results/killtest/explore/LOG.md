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
