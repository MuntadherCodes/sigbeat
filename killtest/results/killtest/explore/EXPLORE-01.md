# EXPLORE-01: does the healthy-day drift track compaction state? (EXPLORATORY)

**Exploratory, step 1 of the redesign plan. Not a pre-registered result, and not a change to any verdict.**
Every run, including the failed one, is in `LOG.md`. The analysis plan was written there (2026-10-09 23:25) before
any residual was looked at. Code: `q1_build.py`, `q1_analyze.py`, `q1_checks.py` (run 4, added after run 3).
Frozen code, configuration, the frozen model and the stage files were only read.

## Data

- **Residuals:** frozen-model residuals on days 2–7 (usable, valid rows), computed the same way as the verdict
  stage does. F2, F3, F7: e/Δ₀ (Δ₀ = 0.2877). F5: log(Σn/Σμ). Days 2–3 are in-sample, because the frozen curves
  were fitted on them.
- **Compaction state per 10-s interval:**
  - live SSTables (`j_tbl_live_sstables`, 2–36);
  - live disk bytes and storage load (2.9–11.7 GB);
  - pending compactions (0–1 only, so of no use here);
  - compaction-thread CPU, compacted bytes, `disk_util`.
- **Data-disk use:** the data file system's `used_frac` (0.14–0.69), from the raw `dsk` record every 60 s. It is
  not in the interval tables. Every measure is present in 100% of intervals.
- **Compaction history:** `nodetool compactionhistory` gives id, table, end time, bytes in and out, and rows
  merged; it starts 2026-10-02 23:13 (7-day retention). Merge durations come from the debug.log "Compacted" lines.
- **Large merges:** 434 with ≥ 2 GB in during the healthy run, 3.2–7.4 GB each, 4 SSTables each, 200–560 s
  long. That is about one every 2.7 h per node, often in pairs about 5 min apart.

## (a) Hourly residuals vs compaction state

![timeline](figs/q1a_timeline.png)

Scatter plots, one panel per node and field: [shared vs disk use](figs/q1a_shared_used_frac.png),
[dedicated vs disk use](figs/q1a_dedicated_used_frac.png), [shared vs SSTables](figs/q1a_shared_sstables.png),
[dedicated vs SSTables](figs/q1a_dedicated_sstables.png), [shared vs steal](figs/q1a_shared_steal.png),
[dedicated vs steal](figs/q1a_dedicated_steal.png).

![dedicated vs disk use](figs/q1a_dedicated_used_frac.png)

Spearman ρ of the hourly mean residual against each measure, range over the three nodes of each arm (descriptive;
hourly values are autocorrelated):

| Field | vs disk use, shared / dedicated | within-day | days 3–7 only | vs SSTables (within-day) | vs steal, shared (within-day) |
| --- | --- | --- | --- | --- | --- |
| F2 | 0.68–0.76 / 0.79–0.88 | 0.61–0.87 | 0.47–0.81 | 0.51–0.65 | 0.48–0.64 |
| F3 | 0.74–0.83 / 0.86–0.91 | 0.74–0.87 | 0.58–0.85 | 0.62–0.68 | 0.36–0.61 |
| F5 | 0.80–0.89 / 0.80–0.94 | 0.71–0.89 | 0.66–0.90 | 0.59–0.74 | −0.17–0.10 |
| F7 | 0.02–0.40 / −0.07–0.07 | −0.10–0.12 | 0.03–0.30 | −0.09–0.10 | **0.53–0.86** |

## (b) Event study around large merges

![events](figs/q1b_events.png)

As planned: 2 h before the merge starts vs 2 h after it ends, matched by load bin, on the merging node.

- **The design does not work on this data.**
  - 400 of the 434 events have another large merge inside their windows.
  - Every event has a large merge on a "control" node in the same window, because nodes of the same arm merge
    within a median of 0.5–1 min of each other.
  - So the merging-minus-control difference (≈ 0 everywhere) is not a null result.
- **All events:** residuals are lower after the merge (F3 −0.73 / −0.86 Δ₀, shared / dedicated; F2 −0.10 / −0.23;
  F5 −0.18 / −0.24). Disk use is also lower after (−0.05 / −0.07).
- **The 34 events with no other merge in their windows:** the signs reverse (F3 +0.50 / +0.07 Δ₀; F5 +0.25 /
  +0.10). Disk use is also *higher* after on every one of them (+0.047 / +0.019; 18/18 and 16/16).
- **During a merge** (39 / 27 events long enough to measure): F2, F3 and F7 are 0.4–1.2 Δ₀ above the before
  window.
- Steal does not change across merges (+0.001 / 0.000). Offered load differs by −1.7 / −0.1 percentage points.

## Summary

1. **F2, F3 and F5 drift with the amount of data on disk.** The drift has two parts:
   - the fill on days 2–3, from 0.19 to about 0.5 used after the day-1 major compaction. This is in the training
     days; F3 moves from about −3 to +1.5 Δ₀;
   - from day 3 on, an hourly rise and fall with disk use as data accumulates and is merged (ρ 0.47–0.90).

   The relation holds within each day and on the dedicated arm, where steal is about zero, so steal does not
   explain it. SSTable count tracks it less closely than disk use.
2. **The merge itself is not the driver.** Before and after a merge, the residuals move in the direction disk use
   moved. During a merge, F2, F3 and F7 are briefly higher, which looks like contention with the merge rather
   than a level shift.
3. **F7 does not track compaction state.** On the shared arm it tracks steal (within-day ρ 0.53–0.86). Steal is
   the confounder to watch for F7, and in part for F2 and F3 on the shared arm.
4. **Limits:**
   - correlation only;
   - days 2–3 mix data growth with any other warm-up effect (page cache, JIT), which this data cannot separate;
   - hourly values and overlapping events are not independent;
   - the same-arm control failed by design; a real control would need a node whose merges are out of step.

Large derived tables (`tables/residuals.csv.gz`, `tables/state.csv.gz`) are not committed; `q1_build.py` rebuilds
them from `work/` and `raw/`.
