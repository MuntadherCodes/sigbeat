# EXPLORE-03: what precedes the F3 and F7 false alarms; dedicated F7 under A; disk-use slopes (EXPLORATORY)

**Exploratory, step 3 of the redesign plan. Not a pre-registered result and not a change to any verdict.**

- **Plan and expectation first.** The plan and the author's expectation were written in `LOG.md` (10:10) and
  committed as `dd972fa` (10:11:17), before any Q3 run.
- **Runs.** Every run is logged (runs 11–14), including one added check (run 14). Model A from EXPLORE-02
  (training days 3–4, tests 5–7) is used throughout.
- **Code.** `q3_alarms.py` (parts 1 and 2), `q3_platform.py`, `q3_slopes.py`, and `q3_recon.py` (the added
  check). `ktlib/`, `bin/`, `config/`, `frozen/` and the stage files were only read.
- **Check of the setup.** The alarms at h, the k = 2 excursions and the implied factors rebuilt here equal
  EXPLORE-02's A results exactly in all four field/arm cells (`tables/q3_check_vs_q2.csv`).

## 1. F3 and F7 alarms on days 5–7 at A's thresholds

### Alarms

| | Shared, at h | Shared, k = 2 | Dedicated, at h | Dedicated, k = 2 |
| --- | --- | --- | --- | --- |
| F3 | 25 (n01 7, n02 4, n03 14) | **37** | **76** (d01 34, d02 20, d03 22) | 104 |
| F7 | **46** (n01 3, n02 36, n03 7) | 102 | **140** (d01 86, d02 4, d03 50) | 492 |

**Bold** marks the primary set. Shared F3 has fewer than 30 alarms at h, so, as planned, its k = 2 excursions
(the ones the false-alarm check counts) are primary. Both sets are in `tables/q3_alarms.csv`, with every tag per
alarm.

### Tags: share of alarms against share of exposure time

Tags are taken over the 5 minutes ending at the alarm interval. The share of time uses the same window for every
exposure interval on days 5–7.
- **merge:** compacted bytes of at least 25 MB in some 10-s interval, a threshold fixed in the plan.
- **large merge:** inside a ≥ 2 GB merge from EXPLORE-01, or up to 5 minutes after it.
- **steal:** the 5-minute mean steal is above the node's day 3–4 median.

| Field, arm (alarm set) | Merge: alarms / time (ratio) | Large merge | Steal | Steal, among alarms without the merge tag | Merge or steal |
| --- | --- | --- | --- | --- | --- |
| F3 shared (k2, 37) | 46% / 50% (0.93) | 51% / 48% (1.08) | 65% / 75% (0.86) | 90% / 77% (1.18), n = 20 | 95% / 88% |
| F3 shared (h, 25) | 84% / 50% (1.69) | 80% / 48% (1.69) | 68% / 75% (0.90) | 3 of 4 | 96% / 88% |
| F3 dedicated (h, 76) | 53% / 42% (1.26) | 49% / 37% (1.30) | 71% / 67% (1.07) | 64% / 67% (0.96), n = 36 | 83% / 81% |
| F3 dedicated (k2, 104) | 64% / 42% (1.54) | 57% / 37% (1.52) | 71% / 67% (1.07) | 70% / 67% (1.05) | 89% / 81% |
| F7 shared (h, 46) | 61% / 50% (1.23) | 65% / 48% (1.37) | 98% / 75% (1.30) | 94% / 77% (1.23), n = 18 | 98% / 88% |
| F7 dedicated (h, 140) | 61% / 42% (1.47) | 54% / 37% (1.45) | 64% / 67% (0.96) | 72% / 67% (1.08), n = 54 | 89% / 81% |

- **Merges are not rare.** Some merge is under way in the 5 minutes before 42–50% of all exposure intervals. So a
  merge tag cannot be "far above" its time share by much: the most it could reach is about 2.0–2.4.
- **Steal is above its day 3–4 median for 67–75% of the time on days 5–7**, so steal was higher on the test days
  than on the training days.
- **Load level** (`tables/q3_tag_shares.csv`, tag `bin`):
  - F3 alarms gather in the lower-middle load bins: shared bins 1–4 at 1.6–1.9× their time share; dedicated bin 1
    at 3.3× and bin 6 at 1.9×.
  - They are rare in bin 0, in shared bins 5–7 and in dedicated bins 4 and 10 (0–0.5×).
  - F7 shows no clear pattern (0.2–1.7×).
- **Minutes since the last schedule step:**
  - Steps are short: 66% of exposure is within 5 minutes of a step start.
  - Alarms are not concentrated just after a step (0–5 min: 0.69–1.02× their time share; 5–15 min: 0.90–1.17×).
  - 16% of shared F3 k2 alarms fall outside any step (no `step_start`), against about 1% of exposure.

### Merge windows carrying no evidence (as the knee rule does)

Here the residual is set to NaN in every merge-tagged interval, so the CUSUM holds there. A's models and
thresholds are not refitted (`tables/q3_merge_masked.csv`).

| Field, arm | Exposure removed | Alarms at h: before → after (per exposure ×) | Implied FA factor at kill threshold |
| --- | --- | --- | --- |
| F3 shared | 51% | 25 → 12 (×0.98) | 1271 → **957** |
| F3 dedicated | 43% | 76 → 39 (×0.90) | 636 → **398** |
| F7 shared | 51% | 46 → 27 (×1.19) | 1356 → **968** |
| F7 dedicated | 43% | 140 → 58 (×0.72) | 63 → **27** |

With the large-merge tag instead: F3 858 / 364, F7 798 / 31.

- Dropping merge windows takes away about half the evidence.
- The alarm rate per unit of remaining exposure barely changes for F3.
- The implied factor stays 27–968 times above the kill threshold's level, so every one of these still kills.

**The false alarms are not a merge-window effect.** They are spread across merge and non-merge time almost in
proportion.

## 2. Dedicated F7 under A

### Mean residual by day (bin-matched, Δ₀)

Bins present on every day, equal weight per bin (`tables/q3_f7_dedicated_daybin.csv`):

| Node | Day 3 | Day 4 | Day 5 | Day 6 | Day 7 | Days 5–7 minus days 3–4 |
| --- | --- | --- | --- | --- | --- | --- |
| d01 | 0.12 | 0.09 | 0.02 | 0.26 | 0.42 | +0.13 |
| d02 | 0.01 | 0.11 | 0.03 | 0.04 | −0.02 | −0.04 |
| d03 | 0.02 | 0.06 | 0.06 | 0.06 | 0.11 | +0.04 |

### Step, trend, or one node? (rules fixed in the plan)

- **None of the three applies as defined.** No node's change exceeds 0.20 Δ₀, so it is not "one node".
  - There is no flat new level after a jump, so it is not a "step".
  - d01 falls from day 3 to day 5, so it is not a "trend".
- **Descriptively, any rise is on d01, on days 6–7:** +0.24 and +0.17 Δ₀ day on day, up to 0.98 Δ₀ in bin 2 on
  day 7. d03 rises slightly on day 7 (+0.05).
- **d01's residuals under A are much noisier than the others':** hourly sd 0.33–0.64 Δ₀ against 0.06–0.12 on
  d02 and d03, on every day including the training days.

### Why the bias check sees 1.42 Δ₀ pooled and up to 4.3 Δ₀ per cell (run 14, added check)

These numbers do not come from a rise in the residuals. They come from the winsorisation inside the frozen bias
check, applied to A's d01 curve.
- **d01's centring offsets swing from bin to bin under A.** The offsets go 0.42, −0.71, 0.59, −1.57, 1.35, −1.40,
  1.14 (log units) across bins 0–6.
  - Frozen d01 is smooth: −0.04 to 0.11. So are A d02 and d03.
  - The frozen code moves the winsorisation bounds with these offsets (`ktlib/analysis/curves.py:301`).
  - In several bins the moved bounds no longer contain the residuals at all. Every day 5–7 residual in the bin is
    clipped to one value: bin 3 to +1.22, bin 4 to −1.10, bin 5 to −0.93, bin 6 to +1.08 (log units).
  - Those clipped values are exactly the bias-check cells: 1.24, −1.10, −0.94, 1.08 (raw), that is ±3.3–4.3 Δ₀.
  - The unwinsorised day 5–7 means per bin on d01 are 0.01–0.17 (raw), at most 0.58 Δ₀.
- **What coincides with it:** two of A's d01 knots lie 0.034 apart (6.934 and 6.968). The frozen d01 knots
  include pairs 0.06–0.14 apart without any oscillation, so the root cause is not established. Not traced
  further.
- **The swing also makes A's d01 curve itself wiggly.** That likely explains d01's large residual noise and its
  86 of 140 alarms at h. This is an inference, not checked separately.
- **This is a property of the frozen fitting code on d01's day 3–4 data.** It is not a change in the process.
  Under the frozen days (2–3) the same code gives smooth offsets.

### Platform (run 13, `tables/q3_platform.csv`)

`plat` records were checked every minute from 2026-10-02 21:00 to 2026-10-09 20:59: 10080 per node, none
missing, and **0 changes** in CPU model, kernel or MHz on all six nodes.
- d01–d03: Intel Xeon Platinum 8168 @ 2.70 GHz, 2693.666 / 2693.666 / 2693.664 MHz.
- n01–n03: DO-Regular, 2100.0 / 1995.3 / 2294.6 MHz.
- Kernel 6.8.0-142-generic throughout.
- No sign of a live migration. One that kept the same CPU model and reported MHz would not show here.

### F7's covariate (log I/O size, `tables/q3_f7_dedicated_zrange.csv`)

- 97–98% of day 5–7 intervals fall inside the days 3–4 P1–P99 range (all but 0.1% inside min–max).
- The median is 11.08–11.10 on every day on every node.
- EXPLORE-02's guess, that the covariate range differs between training and test, is **not supported**.

## 3. Disk-use slopes: B (days 3–4) against part 1 (days 3–7)

B's final β ÷ Δ₀ is compared with part 1's b (OLS on frozen-model residuals with bin effects, 90% hour-bootstrap
interval), per node (`tables/q3_slopes.csv`):

| Field | Arm | B ÷ part 1 | B inside part 1's 90% interval |
| --- | --- | --- | --- |
| F3 | shared | 1.07 / 1.06 / 1.03 | 3 of 3 |
| F3 | dedicated | 1.02 / 1.01 / 1.02 | 3 of 3 |
| F2 | shared | 1.09 / 1.14 / 1.14 | n01 only; n02 3.07 vs [2.41, 2.93], n03 2.68 vs [2.07, 2.66] |
| F2 | dedicated | 0.96 / 0.94 / 0.95 | 3 of 3 |

The disk-use slope fitted on two days agrees with the one from five days to within 1–14%. The two estimands
differ (a joint curve fit against residuals with bin effects), so close agreement is not guaranteed.

## 4. Against the expectation recorded at 10:10

> "Most F3 false alarms on both arms fall during or within 5 minutes after a large merge, far above the share of
> time merges take up; on the shared arm, steal explains most of the rest."

Criteria from the plan:
- "most" means more than 50% of alarms carry the merge tag;
- "far above" means a ratio of at least 2;
- "steal explains most of the rest" means more than 50% of non-merge alarms carry the steal tag, at at least 2×
  its time share.

| Part | Outcome |
| --- | --- |
| Most F3 alarms in or just after a merge | **Mixed.**<br>• Shared F3 (primary k = 2): 46%, not most; at h, 84% of 25.<br>• Dedicated F3: 53% at h, 64% at k = 2.<br>• With the large-merge tag: 51% / 49%. |
| Far above the time share | **Not held.** Ratios 0.93–1.69 across sets and tags; none reach 2. Merges take up 42–50% of the time, so they could reach at most about 2.0–2.4. |
| Shared: steal explains most of the rest | **Not held as defined.** 90% of non-merge F3 alarms (18 of 20) have steal above median, but 77% of non-merge time does too (ratio 1.18, not ≥ 2). |

Overall, the expectation is not supported. F3 false alarms follow merges and steal roughly in proportion to how
often those conditions occur. Removing merge windows from the evidence leaves the alarm rate per unit of exposure
about where it was, and every implied factor still far above the kill line.

## Limits

- Three test days and three nodes per arm. Shared F3 has only 25 alarms at h.
- The tags overlap heavily: merge-or-steal covers 81–88% of all time. Neither can single out alarms.
- The merge threshold (25 MB per 10 s) and the 5-minute window were fixed before looking. Other choices were not
  tried.
- Masking merge windows reuses A's thresholds and models without refitting them. It shows where the evidence lies;
  it does not test a knee-like rule as it would be frozen.
- The d01 F7 centring swing was found, not explained. It affects A (and B, which shares F7) for dedicated F7 only.

## Files

- **Committed:**
  - `q3_alarms.py`, `q3_platform.py`, `q3_slopes.py`, `q3_recon.py`;
  - `tables/q3_alarms.csv` (110 KB), `q3_tag_shares.csv`, `q3_merge_masked.csv`, `q3_check_vs_q2.csv`;
  - `tables/q3_f7_dedicated_{daybin,hourly,zrange}.csv`, `q3_platform.csv`, `q3_platform_changes.csv` (empty),
    `q3_slopes.csv`.
- **Not committed:** `tables/residuals.csv.gz` and `state.csv.gz`.
