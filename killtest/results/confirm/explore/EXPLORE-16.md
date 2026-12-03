# EXPLORE-16 (Part C1): the dynamic design, a walk-forward replay with no training days — results (exploratory, labelled; decides nothing)

## Erratum after the independent review, 2026-12-03 (`REVIEW-14-16.md`, commit `0b065cf`)

**What was wrong.** One attribution in the text. The review rebuilt the walk-forward from the plan and found every number of this report as reported, on every row at m = 1.25 and W = 8,640 (`REVIEW-14-16.md` §2). It corrected the reason §3 gives for d01's six F7-rel onsets of day 9 (§3.3), and added two precisions (§3.4 and §3.5). Nothing was re-run for this erratum: the figures below are the review's. No number of the report changes. The gate verdict stands: not met, on condition 1 for both signals.

1. **§3 put d01's six F7-rel onsets of 25 October down to the cap. The cap accounts for one of them.** The review's own walk without the cap gives 5 onsets on d01's day 9 against 6, and on days 7–10 3 for F11 and 8 for F7-rel against 3 and 9, with F7-rel suspected for 29,860 s against 18,200 s. The uncapped walk is not the plan's design: its windows and thresholds differ, since longer suspicions keep more rows out.
2. **One of the six was raised by the threshold falling at a refit, not by evidence.** The onset at 11:16:10 UTC is the first row after a refit that lowered k from 52.3 to 31.7. The unit was re-armed and stood at φ 50.1, below the old k; the new cap (k + 5 = 36.7) cut φ to 36.7, above the new k, so the row counts as an onset. Its size is +0.03 Δ0, the smallest in the list. This follows from the plan as written ("G carries over; φ is compared with the new k", §5), so it is not an error of the run. None of the other 23 onsets on days 2–10 is of this kind. The review does not say whether this is the onset the uncapped walk lacks.
3. **What does explain the repeats.** At the first five of the six onsets k was 39.3, 36.0, 43.1, 53.4 and 52.3, and the path crossed from less than 1 φ below (39.2 to 39.4, 35.2 to 36.2, 42.6 to 43.4, 52.9 to 53.8, 51.5 to 52.5). Most of the repeats come from φ standing near a threshold that moves every hour, with a re-arm margin of one φ.
4. **Condition 1 is not affected.** Uncapped, or without the onset of point 2, F7-rel has 8 onsets against a limit of 3. Condition 1 does not fail because the cap splits excursions.

**Changed statements (old → new):**
- §3, "What the list shows", second bullet: "The cap re-arms the CUSUM within minutes, so one slow stretch gives several onsets." → "**The cap accounts for one of the six: the same walk without the cap gives 5 on d01's day 9, and 3 (F11) and 8 (F7-rel) on days 7–10. One, the last (11:16:10), was raised by k falling from 52.3 to 31.7 at a refit, not by evidence. At the other five the path crossed from less than 1 φ below a threshold that moves every hour, with a re-arm margin of one φ.**"
- §5, first bullet under the frozen design's curve: "The counts are not like for like in one respect: the dynamic design is capped, which can split one excursion into several onsets." → the same sentence, followed by "**At m = 1.25 and W = 8,640 that accounts for one of the 9: the same walk without the cap gives 8.**"
- §8 and C3.8, "EXPLORE-15 … is not in the repository" and "is still not in the repository": true when written. **EXPLORE-15 is now in the repository** (`EXPLORE-15.md`, commit `196982a`, with its tables and script; accepted deviation in `PLAN-14-16.md` §16). A bracket is added to each of the two lines.

**Precisions (added; nothing old is replaced):**
- **Condition 4, how much the result depends on the statistic** (review §3.4; added under the gate table). The report's measure is the largest change. The review summarised the change at the first refit after the fault's end in two more ways. F11 in episode 1: 0.233 largest, +0.135 median (signed), 0.173 mean absolute, so above 0.1 Δ0 by all three and the outcome does not depend on the choice. F7-rel in episode 2: 0.099 largest, +0.010 median, 0.019 mean absolute, so it passes by 0.001 Δ0 on the largest value while its typical movement is a tenth of that; in the uncapped walk of point 1 the same measure gives 0.112. PLAN §15 point 3 leaves condition 4 undefined, and the gate fails on condition 1 either way.
- **Faulted rows that entered later windows** (review §3.5; added in §4). "The rows before each onset did" is, in counts, of the 91–92 rows of each fault window on the faulted node: F11 1, 1, 2 and 3 rows (episodes 1, 5, 11, 14); F7-rel 7, 10, 9 and 10 rows (episodes 2, 7, 12, 16). The rest were in state S and never entered a window. Each fault was one unbroken suspicion of the signal, from the detection to 958–1,712 s after the fault's start. For F7-rel about a tenth of each fault is in the next day's baseline.

**Unchanged:** the gate table and its verdict, the list of onsets, every table and every other statement, and Part C3. `tables/x16_report.md`, `x16_summary.json` and the C3 tables carry none of the changed sentences and are not touched. The review's other point on this work, that each script was committed together with its results (§3.6), is a limit of the record and changes no statement here.

**Run 2026-12-02 23:59 to 2026-12-03 00:27 UTC** (the author's 3 December; `sigphi/tests/x16_walkforward.py`; plan `PLAN-14-16.md` §5 C1 with the author's notes §12–§14, committed before any computation). The run at m = 1.25 and W = 8,640 took 121 s and 0.26 GB; the other 13 runs of the plan's grid ran side by side in 575–1,047 s each, at most 0.30 GB. Full output: `tables/x16_report.md`, `tables/x16_summary.json`, `tables/x16_replication.md`; per-row paths, every refit's curves and models, and the alarm rows of each run are in `sigphi/tests/out/explore-16/` (git-ignored). ktlib, the frozen model, the stage files and the archive were read only. Nothing registered changed, and nothing here decides anything. C2 and C3 were not run.

## The gate (PLAN §6), at m = 1.25 and W = 8,640

**The gate is not met. Frozen stays primary.** Condition 1 fails for both signals, and condition 4 fails for F11 as measured here.

| condition | F11 (comparator: A1 on the frozen curves, k 24.6) | F7-rel (comparator: A0 on the frozen curves, pooled k 183.3) |
| --- | --- | --- |
| 1. Alarm onsets on days 7–10 exceed the comparator's by at most 2 | 3 against 0: **not met** | 9 against 1: **not met** |
| 2. The claimed faults are detected within 600 s, CUSUM running continuously | 4 of 4, in 18.2, 16.0, 22.7 and 36.9 s: met | 4 of 4, in 71.3, 106.1, 91.8 and 109.9 s: met |
| 3. Median detection time at most 1.5 times the comparator's | 20.4 s against 26.4 s: met | The comparator detected none of the four disk-delay faults, so no ratio was measured. By the author's note (§13) the condition holds because condition 2 does. |
| 4. No faulted unit's curve moves more than 0.1 Δ0 in the faulted bins during a detected episode | 0.23, 0.06, 0.07 and 0.01 Δ0: **not met** (episode 1) | 0.10, 0.02, 0.05 and 0.01 Δ0: met (the largest is 0.099) |

- **Condition 1** counts every onset as written. The comparators' counts are EXPLORE-14's, reproduced by this script: A1 0 and A0 1, the same capped and uncapped.
- **Condition 4, how it was measured.** The plan does not define the measure. Here it is the largest change in the curve's value at the fault window's own rows, from the curve in force at the onset to each hourly refit up to the first one after the fault's end. For F11 the curve is a rate, so the change is in the log of the rate, held against the same 0.1 Δ0 (0.029 log units, a 2.9 % change in the rate).
- **Condition 4, how much it depends on the statistic** (added by the erratum; `REVIEW-14-16.md` §3.4). The change at the first refit after the fault's end, as the largest value (the measure above), the signed median and the mean absolute value: F11 in episode 1 0.233, +0.135 and 0.173 Δ0, above 0.1 by all three; F7-rel in episode 2 0.099, +0.010 and 0.019 Δ0, so it passes by 0.001 Δ0 on the largest value. In the review's walk without the cap the report's measure gives 0.112 for F7-rel in episode 2.
- **Condition 4 for F11 is within ordinary refit movement.** By the same measure, on days 7–10 the F11 curve of a unit moves more than 0.1 Δ0 from one hourly refit to the next in 76 % of unit-hours (median 0.19 Δ0, 576 unit-hours), with no fault. F7-rel's does in 17 % (median 0.04 Δ0). On the faulted node of the 18 episodes that are not network faults, the F11 curve moved up to 0.17 Δ0.
- **Episode 1's 0.23 Δ0 has a second ingredient.** The refit after that fault is the first to hold a full hour of day 11, whose opening rows (08:07–08:30 UTC, before the fault) carry the F11 burst common to all six nodes that EXPLORE-14 describes: 4.6–7.3 retransmits per 10,000 segments over those rows, against a healthy 2.7–3.8 at the frozen curves' upper end (PLAN §0). The peer adjustment keeps that burst out of the CUSUM, but its rows are trusted and enter the curve.
- Whether a limit set for a latency curve should apply to a log rate is the author's call. Against the count signal's own design ratio (0.1 ln 3 = 0.11 log units) all four would be inside. The gate fails on condition 1 either way.
- **For session 5:** C3 runs. C2 does not, because the gate is not met.

## Replication first

Before any walk-forward result was read, the script's own replay loop (hourly chunks, state carried across them), given the frozen model's curves and thresholds and no refit, reproduced:

- `verdict.json`'s alarms and exposure on days 7–10 per unit: F11 518 / 197,815; F7 95 / 197,359 (d01 37, d02 4, d03 0, d04 24, d05 30, d06 0);
- the 44 `td_unit` records of `faults.json` for F11 and F7 in the 22 episodes;
- EXPLORE-14's comparators through the same loop from day 7 to day 11: A1 at k 24.6 and A0 at k 183.3, their onsets, suspected time, detection times (restarted, continuous uncapped, continuous capped) and time to trust (`tables/x14_summary.json`).

Identical. The grid's peer transform and expected counts equal `checks.PartSet.residuals`; the path and span helpers agree with `cusum.cusum_path` and `cusum.excursions`.

A second script, `sigphi/tests/x16_selfcheck.py`, checks what the frozen replication cannot reach. On four runs (W 8,640 at m 0.5, 1.25 and 3; W 25,920 at m 1.25) it recomputed φ and the state from the saved increments, the trusted rows from the state, and six refits from scratch with ktlib (windows, bins, curves, models, the A1 adjustment, k). All agree: curves exactly, models and k to 1e-9.

## Scope of the result

- **What C1 keeps from the runner's schedule.** The window and the alarm count use the registered exposure, the false-alarm set. That set still takes `excluded` from the schedule: the buffers, the idle trough and the two mix steps.
- **What C1 drops.** The training days, the capacity calibration (`x100`), the host load bin and the transient flag.
- **The shares, from the interval tables.** 4.6 % of scheduled rows are excluded (9,480 of 207,348 on days 7–10; 21,270 of 466,463 on days 2–10). 15.4 % of false-alarm-set rows are flagged `transient` (30,414 of 197,868 on days 7–10), and the windows in force on days 7–10 held 13.9–17.1 % such rows, 15.4 % on average. Both match the schedule's 4.6 % and 15.4 %.
- **Signals.** C1 ran F11 and F7-rel, the two judged signals and the two the gate names. LINKR was not run: §5 gives it no peer rule and §6 no comparator.
- **The days have been seen before.** Every number here is from archived days that earlier analyses read.

## How the plan was carried out where it leaves a choice

None of these was changed after a result was seen. The script was written and replicated first; the m = 1.25, W = 8,640 run was read first; the other 13 runs were then started unchanged.

1. **Refit clock.** Every 360 intervals from the first interval of day 2 (17 October, 21:16:10 UTC): 231 refits to the end of day 11.
2. **Window.** A unit's last W rows that are in the false-alarm set, valid for the signal and trusted (§12).
3. **Node suspicion.** A node is suspected while F11 or F7-rel on it is in state S. One suspicion runs from the first onset to the row where both are re-armed. If that is at most 300 s, its rows join the window from then on; otherwise never. A peer's suspicion does not withhold a node's rows, and a suspected peer still counts as a peer.
4. **Calibrating.** Checked at each refit, per unit and signal. While the window holds fewer than 2,160 rows there is no onset and no state S; φ is computed. Alarms became possible 6 hours after the cold start on every unit.
5. **Threshold.** The window is replayed in time order from G = 0, uncapped, through the refitted model, with the peers' values at those rows under their own refitted curves.
6. **At a refit.** G carries over and the cap acts at the next increment. The previous row's residual is recomputed under the new curve, so the first AR(1) innovation after a refit carries no step.
7. **ρ and σ are in-sample.** They come from the window's residuals against the curve fitted on the same window, as §5 says. The freeze estimated them out of sample (day 6 against the days 4–5 curve).
8. **F11's floor rate.** The freeze's rule, one event per node-day of exposure, with a node-day taken as 8,640 intervals at the window's mean sent segments (the median over the six units).
9. **μ0 per bin** is computed on the host-independent bin and stored. In ktlib it enters only the chain-solved threshold, which C1 replaces, so it changes no F11 increment. The host-independent bin does act on F7-rel, through `fit_cont`'s centring and σ per bin.
10. **Restarted comparison.** The CUSUM restarted at each baseline uses the continuous run's models and thresholds.
11. **Alarm sizes (§14).** As §14's last paragraph fixes them.
12. **For scale.** The `scale` stage was added after the m = 1.25 run showed condition 4 exceeded in episode 1. It reads the saved refits and applies condition 4's measure to every unit and hour. It is information; it changes no condition's outcome.

## 1. Readiness

| | F11 | F7-rel |
| --- | --- | --- |
| First evidence, every unit | 1.0 h after the cold start (the first refit) | 1.0 h |
| Alarms possible from | 6.0 h | 6.0 h |
| Load bins with evidence within 2 h / 4 h / 8 h of the start, of 61 unit × bin pairs visited in the first 24 h | 43 / 58 / 61 | 48 / 58 / 61 |
| Evidence on days 7–10, C1 against the frozen design | 197,419 / 197,815 = 99.8 % | 196,659 / 197,359 = 99.6 % |
| Share of rows with evidence on day 2, C1 / frozen | 93.9 % / 85.6 % | 92.3 % / 78.7 % |
| Day 3 | 99.1 % / 94.9 % | 99.3 % / 91.1 % |
| Days 4–11 | 99.6–100.0 % / 99.9–100.0 % | 98.9–99.5 % / 99.5–99.9 % |

- The load bins are the frozen `bin` column, used here only to report. Every bin had evidence within 4 hours of its first visit.
- On the burn-in days C1 has more evidence than the frozen design. Why the frozen design has less there was not examined; the cluster ran saturated on day 2 (PLAN §10 item 1).
- **F7's noise against the frozen model's** (median over the rows of days 7–10 of σ_u in force over the frozen σ_u at the same row): d01 0.92, d02 1.08, d03 1.12, d04 1.08, d05 1.38, d06 1.10.

## 2. The threshold

One k per signal at each hourly refit, the maximum over the six units:

| signal | days 2–3 | days 4–6 | days 7–10 | day 11 |
| --- | --- | --- | --- | --- |
| F11, k min / median / max | 5.0 / 5.0 / 7.4 | 5.0 / 10.6 / 14.2 | 7.5 / 10.3 / 12.9 | 10.1 / 14.5 / 16.9 |
| F7-rel | 5.0 / 13.4 / 24.1 | 18.5 / 53.7 / 62.4 | 11.6 / 34.3 / 53.4 | 10.9 / 12.3 / 14.1 |

- On days 7–10 F11's k is 7.5–12.9 against the frozen comparator's 24.6, and F7-rel's is 3 to 16 times below the pooled 183.3.
- **d01 sets F7-rel's k** at 60 of the 72 refits of days 4–6 and 51 of the 96 of days 7–10. Its own k has a median of 53.7 on days 4–6; d02 to d06 have 5.0–14.3.
- **The rule ratchets on a detected fault.** The rows before an onset stay trusted and carry φ just under k into the window, so the next k is about m times the old one. At m = 1.25 F11's k went from 10.3 before episode 1 to as much as 16.9 later on day 11. At m = 3 it rose from 24.7 to 383, and the four network faults were detected in 38, 76, 363 and 797 s in the order they came.

## 3. Healthy alarms

| signal | days 2–3 | days 4–6 | days 7–10 | per day 7 / 8 / 9 / 10 | per unit d01–d06, days 7–10 | per pair-week, days 7–10 | suspected time, days 7–10 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 1 | 2 | **3** | 0 / 1 / 0 / 2 | 0 / 0 / 1 / 1 / 1 / 0 | 0.92 | 150 s |
| F7-rel | 4 | 5 | **9** | 1 / 1 / 6 / 1 | 7 / 0 / 0 / 1 / 1 / 0 | 2.77 | 18,200 s |

The budget allows 0.36 alarms per signal over the exposure of days 7–10. The comparators on days 7–10: A1 0 onsets; A0 1 onset, suspected 12,690 s uncapped and 5,450 s capped.

Over the whole run 36 node suspicions closed, 12 of them within 300 s. Rows never trusted: d01 2,218, d04 917, d03 373, d02 236, d05 103, d06 0.

**Every alarm onset of the dynamic design on days 2–10** (PLAN §14, for information). The span is the capped one, from the onset to the re-arm. The size is against the model in force at the onset, over the span's rows with evidence. None was still open at the end of day 10.

| signal | unit | day | onset (UTC) | suspected (s) | k | step | size |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F7 | d02 | 2 | 18 Oct 03:33:30 | 20 | 7.0 | block 50 % | +0.383 (+1.33 Δ0), 2 rows |
| F7 | d01 | 2 | 18 Oct 04:22:40 | 670 | 6.6 | block 95 % | +0.112 (+0.39 Δ0) |
| F7 | d01 | 2 | 18 Oct 05:03:30 | 80 | 6.6 | repair 50 %, in repair | −0.049 (−0.17 Δ0) |
| F11 | d03 | 2 | 18 Oct 10:55:30 | 760 | 5.0 | sweep 95 % | 4.05 (against μ0′: 1.49) |
| F7 | d04 | 2 | 18 Oct 17:45:30 | 600 | 19.9 | block 10 % | +0.157 (+0.55 Δ0) |
| F7 | d02 | 4 | 19 Oct 22:30:20 | 410 | 25.5 | block 10 % | +0.166 (+0.58 Δ0) |
| F7 | d02 | 4 | 20 Oct 20:01:30 | 100 | 18.5 | block 40 % | +0.136 (+0.47 Δ0) |
| F7 | d03 | 5 | 20 Oct 22:21:30 | 330 | 19.2 | block 20 % | +0.570 (+1.98 Δ0) |
| F7 | d01 | 5 | 21 Oct 03:15:50 | 8,220 | 57.2 | spikes 40 % | +0.563 (+1.96 Δ0) |
| F7 | d01 | 5 | 21 Oct 05:39:20 | 760 | 57.6 | block 60 %, transient | −0.059 (−0.20 Δ0) |
| F11 | d05 | 6 | 22 Oct 10:47:20 | 30 | 7.5 | repair 50 %, in repair | 7.20 (against μ0′: 1.75) |
| F11 | d03 | 6 | 22 Oct 10:48:30 | 120 | 7.5 | repair 50 %, in repair | 6.65 (against μ0′: 2.31) |
| F7 | d04 | 7 | 23 Oct 12:28:00 | 6,560 | 38.9 | block 80 % | +0.332 (+1.15 Δ0) |
| F11 | d03 | 8 | 24 Oct 01:51:00 | 70 | 8.4 | block 10 %, transient | 6.83 (against μ0′: 6.73) |
| F7 | d05 | 8 | 24 Oct 09:08:00 | 1,030 | 35.1 | diurnal 84 % | +0.157 (+0.54 Δ0) |
| F7 | d01 | 9 | 25 Oct 00:54:00 | 430 | 39.3 | diurnal 55 % | +0.140 (+0.49 Δ0) |
| F7 | d01 | 9 | 25 Oct 01:16:40 | 2,210 | 36.0 | diurnal 81 % | +0.209 (+0.73 Δ0) |
| F7 | d01 | 9 | 25 Oct 07:38:10 | 2,080 | 43.1 | block 40 %, transient | +0.124 (+0.43 Δ0) |
| F7 | d01 | 9 | 25 Oct 10:06:30 | 1,090 | 53.4 | block 10 % | +0.070 (+0.24 Δ0) |
| F7 | d01 | 9 | 25 Oct 10:25:20 | 2,850 | 52.3 | block 95 % | +0.062 (+0.22 Δ0) |
| F7 | d01 | 9 | 25 Oct 11:16:10 | 1,120 | 31.7 | block 30 % | +0.008 (+0.03 Δ0) |
| F11 | d05 | 10 | 26 Oct 06:56:00 | 50 | 7.5 | block 30 %, transient | 2.91 (against μ0′: 2.90) |
| F7 | d01 | 10 | 26 Oct 09:28:30 | 840 | 11.6 | repair 50 %, transient, in repair | −0.054 (−0.19 Δ0) |
| F11 | d04 | 10 | 26 Oct 09:30:50 | 30 | 10.2 | repair 50 %, in repair | 6.77 (against μ0′: 2.27) |

F7's size is the median peer-relative residual in log units and in design shifts. F11's is observed over expected retransmits, against the curve's μ0 and against the peer-adjusted μ0′.

**The comparators' onsets on days 7–10.** A1: none. A0: one, d04 on day 7 at 12:46:00 UTC in a 70 % diurnal step. Uncapped it lasts 12,690 s with a median residual of +0.116 (+0.40 Δ0) over 1,267 rows; capped, 5,450 s with +0.318 (+1.10 Δ0) over 543 rows. The dynamic design's d04 alarm of day 7 (12:28:00, 6,560 s, +1.15 Δ0) is the same event, 18 minutes earlier.

What the list shows:

- **F11's three alarms on days 7–10 are short**: 30, 50 and 70 s. Two start in a step transient and one in a repair run. All three are under 300 s, so their rows re-joined the window.
- **Seven of F7-rel's nine are on d01**, six of them on day 9 between 00:54 and 11:16 UTC, with sizes from +0.03 to +0.73 Δ0. The cap accounts for one of the six: the same walk without the cap gives 5 on d01's day 9, and 3 (F11) and 8 (F7-rel) on days 7–10. One, the last (11:16:10), was raised by k falling from 52.3 to 31.7 at a refit, not by evidence. At the other five the path crossed from less than 1 φ below a threshold that moves every hour, with a re-arm margin of one φ (erratum above).
- The d01 alarm of day 5 (03:15:50, 8,220 s, +1.96 Δ0) is the excursion that sets A0's pooled k, which the author's note (§14) describes.

## 4. Day 11

**The eight claimed faults** (the faulted unit; continuous and restarted times are equal in all eight):

| ep | signal | load | node | k | T_D (s) | comparator T_D (s) | mean gain, φ per interval | time to trust (s) | comparator, capped (s) | curve movement (Δ0) | the refit before the onset's (Δ0) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | F11 | 60 | d01 | 10.3 | 18.2 | 28.2 | 10.7 | 56 | 66 | 0.233 | 0.242 ¹ |
| 5 | F11 | 60 | d02 | 10.1 | 16.0 | 26.0 | 7.8 | 95 | 75 | 0.061 | 0.085 |
| 11 | F11 | 85 | d01 | 13.5 | 22.7 | 22.7 | 5.8 | 90 | 30 | 0.065 | 0.033 |
| 14 | F11 | 85 | d02 | 12.7 | 36.9 | 26.9 | 4.6 | 106 | 46 | 0.011 | 0.013 |
| 2 | F7 | 60 | d03 | 11.3 | 71.3 | none | 1.22 | 190 | — | 0.099 | 0.022 |
| 7 | F7 | 60 | d04 | 11.3 | 106.1 | none | 1.08 | 335 | — | 0.024 | 0.067 |
| 12 | F7 | 85 | d03 | 12.5 | 91.8 | none | 1.05 | 811 | — | 0.051 | 0.029 |
| 16 | F7 | 85 | d04 | 12.1 | 109.9 | none | 1.06 | 99 | — | 0.007 | 0.007 |

¹ That refit is the first to include day 11's rows (08:07:20 to 08:16:10 UTC), which carry the common burst.

- **Detection.** The network faults are found in 16–37 s and the disk-delay faults in 71–110 s. At the frozen threshold the registered analysis found the disk-delay faults in 31–40 s, with 95 alarms on days 7–10; A0 found none.
- **Continuous equals restarted.** Every faulted unit stood at φ 0.0–0.4 at its onset. The case §13 allowed for, a capped path crossing later than a restarted one, did not occur.
- **Episode 14 is slower than the comparator** (36.9 s against 26.9 s) at half the threshold: the gain inside the fault is 4.6 φ per interval, the lowest of the four.
- **Time to trust** is 56–106 s after a network fault and 99–811 s after disk delay. All eight suspicions lasted longer than 300 s, so no row from an onset to its re-arm entered a window. The rows before each onset did. In counts (added by the erratum; `REVIEW-14-16.md` §3.5), of the 91–92 rows of each fault window on the faulted node: F11 1, 1, 2 and 3 rows (episodes 1, 5, 11, 14); F7-rel 7, 10, 9 and 10 rows (episodes 2, 7, 12, 16), about a tenth of each fault.
- **μ0′/μ0 on the faulted node** inside the four network faults averaged 1.28, 1.03, 1.02 and 1.08.
- **The other 14 episodes.** Neither signal crossed its threshold on the faulted node in any of them, and no other unit had an onset inside any of the 22 fault windows. The full table is in `tables/x16_report.md`.

## 5. Trade-off curves

Alarm onsets on days 7–10 against the median detection time of the signal's four claimed faults (continuous). The full table, with per-episode times and days 2–6, is in `tables/x16_report.md`.

| m | W 8,640: F11 onsets (per pair-week) | median T_D (s) | F7-rel onsets (per pair-week) | median T_D (s) | W 25,920: F11 onsets | median T_D (s) | F7-rel onsets | median T_D (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.5 | 31 (9.50) | 14.3 | 75 (23.06) | 40.8 | 28 | 10.4 | 27 | 45.6 |
| 0.75 | 19 (5.82) | 19.3 | 44 (13.53) | 40.8 | 4 | 17.5 | 18 | 165.8 |
| 1 | 7 (2.14) | 20.4 | 14 (4.31) | 75.8 | 0 | 20.4 | 12 | 310.8 |
| **1.25** | **3 (0.92)** | **20.4** | **9 (2.77)** | **98.9** | 0 | 20.4 | 2 | 558.0 ¹ |
| 1.5 | 1 (0.31) | 29.3 | 6 (1.85) | 223.9 | 0 | 30.4 | 2 | 783.0 ² |
| 2 | 0 | 59.3 | 4 (1.23) | 468.9 | 0 | 54.3 | 0 | none ³ |
| 3 | 0 | 219.3 ⁴ | 1 (0.31) | none ⁵ | 0 | 204.3 ⁴ | 0 | none |

¹ 3 of 4 within 600 s (441, 526, 642, 590 s). ² 1 of 4 within 600 s; one not detected in 900 s. ³ 1 of 4 detected, in 771 s. ⁴ 3 of 4 within 600 s. ⁵ 2 of 4 detected (271 and 666 s).

The frozen design's curve over k (frozen curves, uncapped, CUSUM restarted at each baseline; F11 with the A1 adjustment):

| k | F11-A1 alarms days 7–10 | median T_D (s) | F7-rel alarms | median T_D (s) |
| --- | --- | --- | --- | --- |
| 5 | 48 | 7.5 | 102 | 25.8 |
| 10 | 11 | 14.3 | 38 | 58.9 |
| 15 | 1 | 16.4 | 22 | 83.9 |
| 20 | 0 | 16.4 | 12 | 113.9 |
| 24.6 | 0 | 26.4 | 13 | 138.9 |
| 40 | 0 | 36.4 | 9 | 228.9 |
| 50 | 0 | 37.5 | 5 | 283.9 |
| 75 | 0 | 57.5 | 4 | 423.9 |
| 100 | 0 | 76.4 | 5 | 573.9 |
| 150 | 0 | 106.4 | 1 | none (2 of 4) |
| 183.3 | 0 | 131.4 | 1 | none (0 of 4) |

- **F7-rel: the dynamic design is ahead of the frozen curves at equal alarm counts.** At 9 onsets it detects in 99 s; the frozen curves need k = 40 for 9 alarms and detect in 229 s. At a comparable detection time (84–114 s) the frozen curves raise 12–22 alarms. The counts are not like for like in one respect: the dynamic design is capped, which can split one excursion into several onsets. At m = 1.25 and W = 8,640 that accounts for one of the 9: the same walk without the cap gives 8 (erratum above).
- **F11: the frozen curves with A1 are ahead.** At k = 20 they give no alarm and 16.4 s; the dynamic design at W = 8,640 needs m = 2 for no alarm, at 59 s.
- **The longer window helps F11 and hurts F7-rel.** At W = 25,920 and m = 1.25, F11 has no onset on days 7–10 and the same 20.4 s. F7-rel has 2 onsets, but its k is 62–67 on day 11 and one disk-delay fault is past 600 s. The gate's four conditions at that setting are in `tables/x16_report.md`, for information.

## 6. The expectations of PLAN-14-16 §7, item 5, checked

| Expectation | Result | Held? |
| --- | --- | --- |
| Most load bins are acquired within 2–4 hours | 43–48 of 61 within 2 h, 58 within 4 h, all within 8 h | yes |
| Evidence coverage on days 7–10 at least 95 % of the frozen design's | 99.8 % (F11), 99.6 % (F7-rel) | yes |
| F7's noise within 1.2 times the frozen model's | 0.92–1.12 on five nodes; 1.38 on d05 | **no** for d05 |
| The gate is met for F7-rel | 9 onsets against the comparator's 1; conditions 2 to 4 hold | **no** |
| For F11 the gate is met only if A1 works | A1 works, and the gate is still not met: 3 onsets against 0, and condition 4 in episode 1 | **no** |
| Otherwise the daily storm alarms on every node | not tested: A1 was used | not evaluable |
| Days 2–3 show more alarms than days 7–10 | F7-rel 4 in two days against 9 in four (2.84 against 2.77 per pair-week); F11 1 against 3 (0.71 against 0.92) | **no**: about the same |

## 7. Reading (decides nothing)

- **A cold start works.** One hour to first evidence, six hours to alarms, and from day 4 on the same evidence coverage as the frozen design without training days, a capacity calibration or a host load bin.
- **Detection is good; the alarm count is what fails the gate.** All eight claimed faults are found, the disk-delay ones at a counted threshold, which A0's pooled k could not do. But k = 1.25 times the last day's largest φ is a low threshold: F11 runs at 7.5–12.9 where the comparator needs 24.6 to hold days 7–10 at zero.
- **The threshold follows the noisiest node.** d01's disk sets F7-rel's k most of the time and then collects most of the alarms itself. The rule also forgets: an excursion long enough to alarm leaves the window, and k falls back within a day (from 53.4 on day 9 to 11.6 on day 10).
- **The rule ratchets on real faults** when m is well above 1, because the rows before an onset stay trusted. That is a property of the rule as written, visible at m = 2 and 3.
- **Condition 4 needs a definition before it is used again.** As measured here, an ordinary hour's refit of the F11 rate curve exceeds it three times in four.
- **A1 protects the CUSUM, not the curve.** Bursts common to the nodes cancel in the evidence but stay in the trusted window and move the F11 rate curve.

## 8. For the next sessions

- **Session 5.** C3 (slow ramps) runs. C2 (the kill-test archive) does not: the gate is not met. C3 can reuse `x16_walkforward.py`'s `Walk` class and the grid cache `sigphi/tests/out/explore-16/grid.pkl` (rebuilt by the `prep` stage in 31 s); the saved refits of each run are in `<tag>/refits.pkl`.
- **Session 6.** The readings in "How the plan was carried out" are the places where a reviewer may disagree; the measure for condition 4 is the one that touches a gate condition.
- **EXPLORE-15 (Part B, session 3) is not in the repository** at this commit. Nothing in C1 depends on it. (It is now: `EXPLORE-15.md`, commit `196982a`; erratum above.)

---

# Part C3: slow ramps on days 7–10 (added 3 December 2026; exploratory, decides nothing)

**Run 2026-12-03 10:17 to 11:17 UTC, with a second run 11:19 to 11:34 UTC** (`sigphi/tests/x16_ramps.py`; plan `PLAN-14-16.md` §5 C3 with the author's notes §12–§15, committed before any computation). 1,440 ramp runs on 10 processes took 60 minutes, at most 0.35 GB per process. Tables: `tables/x16c3_report.md` and `tables/x16c3_summary.json`, which lists every ramp. Full output is in `sigphi/tests/out/explore-16/c3/` (git-ignored). ktlib, the frozen model, the stage files and the archive were read only, and `x16_walkforward.py` was imported unchanged.

**Part C2 was not run.** The gate is not met (above, and PLAN §15 point 4), so the kill-test archive was not read.

## C3.1 Result

A ramp is a drift added to one node's data from an onset, growing at s design shifts (Δ0) an hour. Each cell below is 48 ramps: 6 nodes × 8 onsets. A ramp counts as detected when its unit's signal has an alarm onset within 12 hours.

| signal | rate (Δ0/h) | reaches at 12 h (Δ0) | frozen: detected | median time (h) | C1, W 8,640: detected | median time (h) | C1, W 25,920: detected | median time (h) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F7-rel | 0.02 | 0.24 | 4 of 48 (1) | 7.2 | 5 of 47 (0) | 7.0 | 5 of 48 (2) | 7.3 |
| F7-rel | 0.05 | 0.60 | 7 of 48 (4) | 7.3 | 18 of 47 (13) | 9.3 | 8 of 48 (5) | 7.4 |
| F7-rel | 0.1 | 1.20 | 45 of 48 (42) | 8.2 | 47 of 47 (42) | 7.1 | 48 of 48 (45) | 7.9 |
| F7-rel | 0.2 | 2.40 | 48 of 48 (45) | 4.6 | 47 of 47 (42) | 3.7 | 48 of 48 (45) | 4.3 |
| F7-rel | 0.5 | 6.00 | 48 of 48 (45) | 2.3 | 47 of 47 (42) | 1.6 | 48 of 48 (45) | 2.0 |
| F11 | 0.02 | 0.24 | 0 of 48 | — | 2 of 48 (0) | 2.8 | 0 of 48 | — |
| F11 | 0.05 | 0.60 | 0 of 48 | — | 2 of 48 (0) | 2.8 | 0 of 48 | — |
| F11 | 0.1 | 1.20 | 0 of 48 | — | 2 of 48 (0) | 2.8 | 0 of 48 | — |
| F11 | 0.2 | 2.40 | 32 of 48 (32) | 11.2 | 5 of 48 (3) | 6.9 | 16 of 48 (16) | 11.4 |
| F11 | 0.5 | 6.00 | 48 of 48 (48) | 4.9 | 48 of 48 (46) | 5.0 | 48 of 48 (48) | 5.0 |

- **The number in brackets** counts only units that have no alarm in the same 12 hours without the ramp. It is the stricter count. The first number includes alarms the unramped run raises anyway.
- **"Frozen"** is the gate's comparator: the frozen curves at A0's pooled k 183.3 for F7-rel and at A1's k 24.6 for F11.
- **The median time** is over the detected ramps. One C1 cell has 47 ramps because d04 was already suspected at onset 3.

What it shows:

- **Ramps of 0.02 Δ0 an hour are not detected by any design.** With the stricter count, 0 to 2 of 48 are found. The few detections are healthy excursions the ramp nudged over the threshold, not the ramp itself.
- **F7-rel: the dynamic design is no worse than the frozen one at any rate, and faster.** At 0.05 it finds 13 of 47 against 4 of 48. From 0.1 up, both find nearly all; C1 at W = 8,640 does so in 7.1, 3.7 and 1.6 hours against 8.2, 4.6 and 2.3.
- **F11: neither design sees a ramp until the rate has about doubled.** At 0.1 and below no design finds any. At 0.5 all three find all 48 in about 5 hours, when the ramp has reached 2.5 Δ0, a factor of 2.0 on the retransmit rate.
- **F11 at 0.2 is where the moving baseline costs detection.** The frozen curves find 32 of 48 in 11 hours. C1 finds 3 at W = 8,640 and 16 at W = 25,920.

## C3.2 Why the slow ramps go unseen: the 12-hour limit, not absorption

- **The curve followed a fifth of the ramp.** For the ramps not detected, the ramped unit's curve at 12 hours had moved by 21–24 % of the injected shift at W = 8,640 (median; range 4–35 %) and by 7–9 % at W = 25,920. The frozen curves do not move. So about three quarters of a slow ramp was still in the residual when the run ended.
- **The slow ramps end too small to detect.** A CUSUM designed for a shift of Δ0 gains evidence only once the shift passes Δ0/2. A ramp of 0.02 reaches 0.24 Δ0 in 12 hours and one of 0.05 reaches 0.60 Δ0. The frozen design misses them for the same reason.
- **F11's count test is designed for a threefold rate.** For a Poisson count it gains evidence only above 1.82 times the expected rate, which is 2.08 Δ0 in log units. A ramp of 0.1 reaches 1.20 Δ0 in 12 hours. One of 0.2 passes 2.08 Δ0 after 10.4 hours, which is why the frozen detections come at 9–12 hours. C1's curve has by then taken up 23 % of the ramp, and that is enough to keep most below the line.
- **The threshold barely ratchets.** At the end of an undetected ramp the signal's k was 1.00–1.01 times the unramped run's at the median, and at most 1.22 times.

## C3.3 Expectation 6 of PLAN-14-16 §7, checked

| Expectation | Result | Held? |
| --- | --- | --- |
| With the 24-hour window, ramps slower than about 0.04 Δ0 an hour are absorbed | Ramps of 0.02 are not detected (0 of 47 for F7-rel, 0 of 48 for F11, stricter count). But the curve took up only 22 % of them in 12 hours, and the frozen design misses them too (1 of 48, 0 of 48). | not evaluable within 12 hours; the measured absorption is partial |
| Ramps of 0.1 or more are detected within hours | F7-rel: all, in 7.1, 3.7 and 1.6 hours (medians). F11: none at 0.1, 3 of 48 at 0.2, all at 0.5 in 5.0 hours. | yes for F7-rel; **no** for F11 at 0.1 and 0.2 |
| The frozen design detects every ramp eventually | Within 12 hours it does not: F7-rel 1, 4 and 42 of 48 at 0.02, 0.05 and 0.1; F11 none up to 0.1 and 32 of 48 at 0.2. | not evaluable: the plan stops a ramp at 12 hours |

## C3.4 Other observations

- **Alarms on the other five nodes.** Summed over a cell's 48 ramps, the other nodes' onsets of the same signal during the ramp runs equal the unramped run's in most cells. The exceptions are F7-rel: the frozen design at 0.1 (21 against 13) and at 0.2 (8 against 7), and C1 at W = 8,640 at 0.02 (45 against 40) and 0.05 (43 against 40). Which units and why was not examined. This was not counted for W = 25,920.
- **The onsets are not evenly spread.** Onsets 1 and 2 are 11 minutes apart on day 7, so they are close to one case. Onset 3 (day 7, 12:33:40 UTC) falls 6 minutes after C1's d04 alarm and 12 minutes before the comparator's, which is the real slowdown PLAN §14 describes. Day 10 has one onset.
- **Per node.** The frozen design misses three F7-rel ramps at 0.1, all on d01. F11 at 0.2 is found by the frozen design on 3 to 8 of 8 onsets per node. The per-node and per-onset tables are in `tables/x16c3_report.md`.

## C3.5 Replication first

Before any ramp was read:

- the script's base runs of C1 reproduced EXPLORE-16's saved runs exactly on every row of days 2–10 (increments, φ, state, threshold), with 3 and 9 onsets on days 7–10 at W = 8,640 and 0 and 2 at W = 25,920;
- its base run of the frozen comparators reproduced their onsets and suspected time on days 7–10 (A1 0, A0 1);
- a ramp of rate 0 from each of the 8 onsets, run through the restore-and-continue path for the full 12 hours, reproduced the base run exactly for every design (48 runs).

The second run repeated the 960 ramps of the frozen design and of C1 at W = 8,640. Every field equalled the first run's.

## C3.6 How the plan was carried out where it leaves a choice

All of these were fixed in the script before the run, except item 9.

1. **Onsets.** Eight times drawn uniformly (seed 1603) between the first row of day 7 and 12 hours before the end of day 10, the same for every node, rate, signal and design: 23 Oct 05:18:20, 05:29:20 and 12:33:40; 23 Oct 21:58:20; 24 Oct 10:25:10 and 22:18:30; 25 Oct 18:15:20; 26 Oct 07:43:10 (UTC).
2. **The ramp.** t is the time since the onset in hours and the log rate is s·Δ0·t, with Δ0 = 0.2877. F7: that is added to the node's ln latency. F11: Poisson((e^{s·Δ0·t} − 1)·μ0) is added to its retransmit count, with μ0 the frozen curve's expected count, so that every design sees the same data. Sent segments and packets were left as they are.
3. **Designs.** The frozen design is the gate's comparator, capped as the gate ran it. C1 is at m = 1.25, at W = 8,640 (the gate's setting) and at W = 25,920.
4. **State at the onset.** Each design's unramped run supplies it: thresholds, CUSUM state, windows and trust. A ramp run then refits both signals on all six units every hour, as C1 does.
5. **Detection.** The first alarm onset of the ramped signal on the ramped unit. The run stops at the end of that hour, or at 12 hours. A unit already suspected at the onset is not timed (one case).
6. **Detection time** runs from the onset to the end of the interval that raised the alarm.
7. **Curve followed.** Over the last hour's rows, the curve in force in the ramp run less the curve in force in the unramped run, as a share of the injected shift at those rows. For F11 it is the log of the rate.
8. **Not run.** The registered frozen thresholds (the model's own h) were not run; the plan's comparator is the frozen design here.
9. **Two information columns were redefined after the first tables were read.** The stricter count first let through a detection that came one interval before an unramped alarm; it now requires that the unramped run has no alarm in the 12 hours. The other nodes' onsets were first counted by row, so an onset that moved by one interval counted as new; they are now plain counts, which needed the second run. No detection or time changed.

No deviation from the plan. Nothing was tuned after a result was seen.

## C3.7 Reading (decides nothing)

- **Twelve hours is too short to chart absorption at the slow end.** A ramp of 0.02 or 0.05 Δ0 an hour ends below or just above the size either design can detect. What the run does measure is how fast the curve follows: about a fifth of the shift in 12 hours with a 24-hour window, and under a tenth with a 72-hour one.
- **For the disk signal the moving baseline cost nothing here.** Its lower threshold more than made up for the curve following the ramp.
- **For the count signal it cost detection in a narrow band.** That band is where a ramp ends just above the test's break-even rate. The wider window halves the loss.
- **The count test is blind below a doubling of the rate**, in both designs. That is a property of the design ratio of 3, not of the baseline.

## C3.8 For session 6

- The readings in C3.6 are the places where a reviewer may disagree. Item 2's choice of μ0 and item 5's stopping rule matter most.
- To recompute: `x16_ramps.py run` rebuilds everything from `grid.pkl` and the saved runs of C1 in about an hour; `--designs frozen,C1_W8640` takes 15 minutes.
- EXPLORE-15 (Part B) is still not in the repository. (It is now: `EXPLORE-15.md`, commit `196982a`; erratum above.)
