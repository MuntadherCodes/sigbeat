# REVIEW-14-16: independent review of EXPLORE-14, EXPLORE-15 and EXPLORE-16

**Review only; decides nothing.** Written 2026-12-03 (UTC) by a Claude session that took no part in sessions 1–5, at
the author's request (session 6 of the replay sessions; pattern `REVIEW-07-09.md`). It changes no file other than this
one. Reviewed at `0a3a8da`.

**What was read.** The plan `PLAN-14-16.md` with the notes §12–§16; the scripts in `sigphi/tests`:
`x14_frozen_curves.py` in full, `x16_walkforward.py` in full but for its table-writing stage, and of `x16_ramps.py` and
`x15_learning.py` the header, the ramp injection, one ramp's run, the onset draws and the replay command
(`x16_selfcheck.py` was not read); the tables
`tables/x14_*`, `x15_*`, `x16_*`, `x16c3_*`; the reports `EXPLORE-14.md` (`60f2e0e`), `EXPLORE-16.md` (`0564e51`,
`f265114`) and `EXPLORE-15.md` (`196982a`); the outputs under `sigphi/tests/out/explore-14`, `-15` and `-16`; the
frozen library the scripts import (`ktlib/analysis/{cusum,checks,curves,chains,fields,stages}.py`); the frozen model
and the stage files.

**How the numbers were recomputed.** With the review's own scripts (appendix), which import nothing from the
`x14`–`x16` scripts. The frozen library was called for the data assembly, the frozen residuals and the estimators the
plan names (`fit_cont`, `fit_count`, `fit_ar1`, `innovations`, `fit_scale_df`). The increments, the path, the alarm
rule, rule R0, the repair mask, the A1 adjustment, the cap, the walk-forward loop, the window, the bins, the threshold
rule and the trust bookkeeping were written again here.

**Laptop rules.** `killtest/.venv/bin/python`; `OPENBLAS`, `OMP` and `MKL_NUM_THREADS` at 1; `ulimit -v` 10 GB;
detached jobs with log files. Part A took 43 s and 2.5 GB. One walk-forward run took 123–485 s (the longer ones ran eight at a time), with 2.6 GB
on the first run, which builds the grid, and 0.2 GB after. The two Java replays took 592 s and 633 s with `-Xmx10g` and no `ulimit -v`,
for the reason `EXPLORE-15.md` gives. Outputs are in `sigphi/tests/out/review-14-16/` (git-ignored). `ktlib/`, the
frozen model, the stage files, the configs, the registered reports and both archives were read only. Nothing touched
DigitalOcean or GitHub.

## 1. Result

- **Every headline number recomputed here equals the reported one.** That covers A0's and A1's thresholds, the alarms
  on days 7–10, the eight claimed faults' detection times, the times to trust and each gate condition.
- **The gate verdict stands: not met at m = 1.25 and W = 8,640.** Condition 1 fails for both signals (F11 3 onsets
  against 0, F7-rel 9 against 1; the limit is the comparator's count plus 2).
- **The scripts do what the plan and its notes say.** The review's own walk-forward, written from the plan's text,
  gives the same state on every row as the saved run of `x16_walkforward.py`.
- **Nothing was found that was chosen after a result was seen and not disclosed.** The reports disclose five
  after-the-fact additions; each was checked and none touches a criterion, the gate or a headline number (section 5).
- **Six small points** are in section 3. None changes a result. Three concern the reports' wording (3.1–3.3).

## 2. Summary table

| Check | Reported | Recomputed here | Match |
| --- | --- | --- | --- |
| **Part A.** Frozen thresholds, days 7–10 | F11 518 / 197,815; F7 95 / 197,359 (d01 37, d02 4, d03 0, d04 24, d05 30, d06 0); LINKR 579 / 989,029 | the same alarms, exposure and per-unit counts | yes |
| EXPLORE-11's thresholds by rule R0 | F11 V1 166.3, V3 41.2; LINKR V1 41.4 | 166.3 (largest training φ 166.291), 41.2 (41.174), 41.4 (one excursion allowed; largest φ 42.513) | yes |
| A0 pooled k | 183.3; training exposure 148,023; 0 excursions allowed; excursions at k = 3 / 10 / 20 / 50: 127 / 20 / 7 / 2 | 183.3 (largest training φ 183.272, on d01); 148,023; 0; 127 / 20 / 7 / 2 | yes |
| A0 per-unit k, d01–d06 | 183.3 / 15.4 / 73.2 / 23.2 / 7.8 / 4.8 | the same | yes |
| A0, alarms on days 7–10 | pooled k: 1 (d04); per-unit k: 24 (d02 3, d04 1, d05 20) | the same | yes |
| A0, disk-delay detection (ep 2 / 7 / 12 / 16) | frozen k 31.3 / 36.1 / 31.8 / 39.9 s; pooled k none (peaks 145–171 φ); per-unit k 381.3 / 146.1 / 381.8 / 149.9 s | the same times; peaks 170.8 / 148.9 / 171.0 / 144.8 φ | yes |
| A0, reduced set | 5 of 22 detected: four network faults by F11 in 92.7–116.9 s; episode 4 by one LINKR link at 725.9 s | F11 at 166.3 alarms on the faulted node in episodes 1, 5, 11, 14 (98.2 / 116.0 / 92.7 / 116.9 s) and in no other; F7 at 183.3 in none; among the judged links only `d03>d05` in episode 4, at 725.9 s | yes (the naming rule was not written again) |
| A1 threshold | 24.6; excursions 93 / 5 / 1 / 0; with the repair mask 13.6 | 24.6 (largest training φ 24.553); 93 / 5 / 1 / 0; 13.6 | yes |
| A1, alarms on days 7–10 | 0; with the mask 1 (d05) | the same | yes |
| A1, network faults (ep 1 / 5 / 11 / 14) | 28.2 / 26.0 / 22.7 / 26.9 s | the same | yes |
| A1 criterion | k ≤ 60 and all four within 60 s: met | met | yes |
| A1, mean μ0′/μ0 in the fault windows | 1.395 / 1.102 / 1.022 / 1.088; 5 peers on every row | 1.395 / 1.102 / 1.022 / 1.088; 91 rows each, never fewer than 5 peers | yes |
| V1 and V3, network faults | V1 98.2 / 116.0 / 92.7 / 116.9; V3 28.2 / 36.0 / 22.7 / 36.9 s; days 7–10 alarms 0 and 2 | the same | yes |
| A2, time to trust, uncapped (min) | V1 287.9 / 224.6 / 115.8 / 222.4; V3 322.6 / 239.6 / 126.3 / 244.4; A1 134.4 / 183.1 / 102.2 / 149.9 | the same to the second | yes |
| A2, time to trust, capped (s) | V1 and V3 76 / 75 / 30 / 46; A1 66 / 75 / 30 / 46 | the same | yes |
| A2, days 7–10, uncapped → capped | onsets V1 0 → 0, V3 2 → 2, A1 0 → 0, A0 1 → 1; suspected V3 1,410 → 1,150 s, A0 12,690 → 5,450 s | the same | yes |
| A2, detection times under the cap | 15 of 16 unchanged; V3 episode 1 goes from "alarm at onset" to 8.2 s | the same; V3 episode 1 stands at φ 128.2 at onset uncapped and 29.1 capped | yes |
| **Part B.** Replication | 2,503 alarms on days 7–10 over 108 units; F2 87, F3 70, F4 30, F5 133, F7 95, D7 104, F10 0, F11 518, LINKR 579, LINK 887 | the same, counted from the saved per-unit files | yes |
| Derived model | F7, F11 and LINKR only; h = k ln 10 with k 183.3, 166.3, 41.4; nothing else differs; SHA-256 `67480160…` | own comparison with `model.json`: 6 + 6 + 30 units, every h as stated, every other entry equal; both hashes as reported | yes |
| Alarms on days 7–10, nine runs | comparator 0 / 1 / 0 (F11 / F7 / LINKR); learning 0–1 / 1 / 2–4; the same with re-baselining | the same in all nine runs, rebuilt from φ and k; the files' own alarm flag equals the rule on every unit | yes |
| Suspected time on days 7–10 | e.g. comparator F7 12,680 s; with re-baselining F7 1,210 s | the same in all nine runs (rows × 10 s) | yes |
| Detection times, day 11 | comparator 28.2 / 116.0 / 92.7 / 116.9; learning 38.2–58.2 / 106.0–116.0 / 82.7–92.7 / 116.9; no disk-delay fault in any run | the same in all nine runs | yes |
| Time to trust | comparator 4.8 / 3.7 / 1.9 / 3.7 h; learning 3.3–4.7 / 3.7–4.2 / 2.1–2.2 / 3.8–4.0 h; re-baselining 346–366 / 415–425 / 390–400 / 426 s | the same | yes |
| Re-baselining records | days 7–10: 6; day 11: 43–44, of them 24 F11 and 19–20 LINKR; all at 1,200 s | the same | yes |
| Learning updates per monitor | 608,695–631,755; with re-baselining 643,691–647,590 | the same | yes |
| Two replays run again | — | the comparator and `R-3600-0.05`: all 42 per-unit files and `summary.json` identical to the saved runs | yes |
| Core tests | 70, no failure | `mvn -q -o test`: 70, no failure; the jar's hash unchanged (`efae4f42…`) | yes |
| **Part C1.** The walk at m = 1.25, W = 8,640, row by row | `out/explore-16/W8640_m1.25/rows.npz` | own walk: the same 79,443-row grid, the same rows with evidence (472,314 for F11, 469,753 for F7), increments within 7e-14, φ within 3e-12, k within 5e-12 at all 231 refits, the same state S, calibrating flag and trusted flag on every row | yes |
| Onsets, days 2–3 / 4–6 / 7–10 | F11 1 / 2 / 3; F7-rel 4 / 5 / 9 | the same, and the same per unit | yes |
| Suspected time, days 7–10 | F11 150 s; F7-rel 18,200 s | the same | yes |
| k, days 7–10 (min / median / max) | F11 7.5 / 10.3 / 12.9; F7-rel 11.6 / 34.3 / 53.4; d01 sets F7-rel's k at 51 of 96 refits | the same | yes |
| Detection, continuous | F11 18.2 / 16.0 / 22.7 / 36.9 s; F7-rel 71.3 / 106.1 / 91.8 / 109.9 s; restarted equal | the same; every faulted unit at φ 0.0–0.4 at onset | yes |
| Time to trust | F11 56 / 95 / 90 / 106 s; F7-rel 190 / 335 / 811 / 99 s | the same | yes |
| Curve movement, the report's measure (Δ0) | F11 0.233 / 0.061 / 0.065 / 0.011; F7-rel 0.099 / 0.024 / 0.051 / 0.007 | the same | yes |
| Node suspicions | 36 closed, 12 within 300 s; rows never trusted d01 2,218, d02 236, d03 373, d04 917, d05 103, d06 0 | the same | yes |
| Readiness | first evidence 1.0 h, alarms from 6.0 h on every unit; evidence on days 7–10 197,419 and 196,659 rows; day 2 93.9 % and 92.3 % | the same | yes (C1's figures; the frozen design's day-2 and day-3 shares were not recomputed) |
| Scope shares | excluded 9,480 of 207,348 and 21,270 of 466,463; transient 30,414 of 197,868 | the same, counted from the interval tables | yes |
| Three more cells of the trade-off table | m = 1: 7 and 14 onsets, medians 20.4 and 75.8 s. m = 3: 0 and 1; F11 38 / 76 / 363 / 797 s; F7-rel 271 / 666 / none / none. W = 25,920, m = 1.25: 0 and 2; F7-rel 441 / 526 / 642 / 590 s | the same in all three | yes |
| **Part C3.** The table | 30 cells of detected, stricter count and median time | tallied again from the 1,440 per-ramp records: the same | yes |
| Seven ramps run again with the own walk (C1, W = 8,640) | F7: d03 0.1 32,160 s; d01 0.05 9,170 s; d05 0.2 11,720 s; d06 0.02 none. F11: d02 0.5 18,180 s; d04 0.2 none; d06 0.2 none | identical, with the same Poisson totals added (42,190; 11,360; 11,869) | yes |

## 3. Findings

None of these changes a number in the summary table or the gate verdict.

### 3.1 `EXPLORE-14.md` §4, expectation 3: the tally is 6 longer and 2 shorter, not 7 and 1

The row reads "4 of 12 inside the range (A1 three, V3 one, V1 none); 7 longer, 1 shorter". The twelve uncapped times
to trust, in hours, against the expected 2–3.5:

| variant | ep 1 | ep 5 | ep 11 | ep 14 |
| --- | --- | --- | --- | --- |
| V1 | 4.80 | 3.74 | 1.93 | 3.71 |
| V3 | 5.38 | 3.99 | 2.10 | 4.07 |
| A1 | 2.24 | 3.05 | 1.70 | 2.50 |

Four are inside, as reported. Six are longer (V1 three, V3 three) and two are shorter (episode 11 under V1 and under
A1). The table of §3 and the ranges in the same row ("A1 1.7–3.1 h; V1 1.9–4.8 h") are right; only the count is off.

### 3.2 `EXPLORE-14.md` §1: "LINKR alarms in no network episode" holds for the judged links only

The 22-episode table judges LINKR on the links that point at the faulted node (`faults.json`: episode 1 lists
`d02>d01` … `d06>d01`). None of those alarms at k = 41.4, as reported. The faulted node's own outgoing links do: all
five in each of the four network episodes, 46.9–512.7 s after the fault's start (episode 1: `d01>d03` 78.2 s, `d01>d04`
and `d01>d05` 68.2 s, `d01>d06` 88.2 s, `d01>d02` 338.2 s). That fits an egress-only fault (PLAN §2), and
`EXPLORE-15.md` §5 reports the same from the core. The sentence in EXPLORE-14 is correct as the registered analysis
counts and reads too broadly without that qualifier.

### 3.3 `EXPLORE-16.md` §3: two points on d01's six F7-rel onsets of day 9

**One was raised by the threshold falling, not by evidence.** The onset on d01 on 25 October at 11:16:10 UTC is the first row after a refit. The refit lowered k from 52.3 to 31.7.
The unit was re-armed and stood at φ 50.1, below the old k. The new cap (k + 5 = 36.7) cut φ to 36.7, which is above
the new k, so the row counts as an onset. Its reported size is +0.03 Δ0, the smallest in the list.

- This follows from the plan as written ("G carries over; φ is compared with the new k", §5), so it is not an error.
- None of the other 23 onsets on days 2–10 is of this kind. All 23 crossed a threshold that was already in force.
- It does not change condition 1. Without it F7-rel has 8 onsets against a limit of 3.

**The cap explains less of d01's day 9 than the report says.** §3 puts d01's six onsets of 25 October down to the cap
("The cap re-arms the CUSUM within minutes, so one slow stretch gives several onsets"). For information, the same walk
without the cap:

| | F11, days 7–10 | F7-rel, days 7–10 | d01's F7-rel onsets on day 9 | F7-rel suspected time |
| --- | --- | --- | --- | --- |
| capped (the gate's run) | 3 | 9 | 6 | 18,200 s |
| uncapped | 3 | 8 | 5 | 29,860 s |

The net difference on d01's day 9 is one onset. In the capped run k was 39.3, 36.0, 43.1, 53.4, 52.3 and 31.7 at the
six onsets, and at the first five the path crossed from less than 1 φ below (39.2 to 39.4, 35.2 to 36.2, 42.6 to 43.4,
52.9 to 53.8, 51.5 to 52.5). So most of the repeats come from φ standing near a threshold that moves every hour, with
a re-arm margin of one φ. Condition 1 does not fail because the cap splits excursions. The uncapped run is not the
plan's design: its windows and thresholds differ, since longer suspicions keep more rows out.

### 3.4 Condition 4: how much the result depends on the statistic

The report's measure takes the largest change over the fault window's rows and over the refits up to the first one
after the fault's end. The change at that refit, summarised three ways, in Δ0:

| ep | signal | largest (the report's) | median, signed | mean absolute |
| --- | --- | --- | --- | --- |
| 1 | F11 | 0.233 | +0.135 | 0.173 |
| 5 | F11 | 0.061 | +0.052 | 0.048 |
| 11 | F11 | 0.065 | −0.065 | 0.065 |
| 14 | F11 | 0.011 | −0.011 | 0.011 |
| 2 | F7-rel | 0.099 | +0.010 | 0.019 |
| 7 | F7-rel | 0.024 | +0.019 | 0.018 |
| 12 | F7-rel | 0.051 | +0.006 | 0.011 |
| 16 | F7-rel | 0.007 | +0.001 | 0.002 |

- F11 in episode 1 is above 0.1 Δ0 by all three, so that outcome does not depend on the choice.
- F7-rel in episode 2 passes by 0.001 Δ0 on the largest value; its typical movement is a tenth of that. In the
  uncapped walk of section 3.3 the same measure gives 0.112.
- PLAN §15 point 3 leaves condition 4 undefined, and the gate fails on condition 1 either way. This is for the plan
  that defines it.

### 3.5 Faulted rows that entered later windows: the counts

`EXPLORE-16.md` §4 says the rows before each onset stayed trusted. The counts, of the 91–92 rows of each fault window
on the faulted node: F11 1, 1, 2 and 3 rows (episodes 1, 5, 11, 14); F7-rel 7, 10, 9 and 10 rows (episodes 2, 7, 12,
16). The rest were in state S and never entered a window. Each fault was one unbroken suspicion of the signal, from
the detection to 958–1,712 s after the fault's start. For F7-rel that is about a tenth of each fault in the next
day's baseline.

### 3.6 Provenance: the scripts were committed together with their results

Each script entered the repository in the same commit as its report, so git cannot show that a script was fixed
before its run. Two were edited after their runs: `x16_walkforward.py` was last written at 00:29:13 UTC on 3 December,
after all fourteen runs (00:01–00:19), and `x15_learning.py` at 13:20:14, after its replays (12:13–13:17). What
stands in for the missing record:

- The review's own walk, written from the plan, equals the saved run of 00:01:31 on every row, day 11 included. So
  the saved run is what the plan describes, whatever the script's later edits were.
- `x16_ramps.py` imported the committed `x16_walkforward.py` ten hours later and reproduced the saved runs on every
  row of days 2–10 (`EXPLORE-16.md` C3.5).
- `x15_learning.py`'s replays are Java runs whose command lines are in each run's `run.json`. Two of them, run again
  here from those command lines, give identical files.
- `x14_frozen_curves.py` was last written at 23:27:09 and its final run ended at 23:28:12.

This is a limit of the record, not a finding against any number. Committing the script before its first run would
close it next time.

## 4. Did each script do what the plan says?

**Part A (`x14_frozen_curves.py`): yes.**

- Data, days, signals and arithmetic are §2's. The frozen curves and models are read from `model.json`; increments,
  paths and excursions come from `cusum`.
- Rule R0 is searched upward from 2.0 in steps of 0.1, pooled and per unit. The review's search, written separately,
  gives the same k for all six variants.
- A1 follows the formula, with a = 5 and r = 1 below 3 peers. "Finite increment" is read as a finite frozen increment,
  which the report states. The repair mask is V3's: an interval is masked when it overlaps a repair run.
- A2 runs one CUSUM per unit from the first row of day 7 to the end of day 11, capped at (k + 5) ln 10. Time to trust
  runs from the fault's end to the end of the interval in which the unit re-arms.
- The reported items of §3 are all present. The naming rule of the 22-episode table is `stages`' own, copied into the
  script and checked there against `attribution.json`; the review checked what each field detected, not the naming.

**Part B (`x15_learning.py`): yes, with the one accepted deviation.**

- The replay command is §4's, with `work/config.json` in place of the YAML file (accepted, PLAN §16).
- The order is as planned: the replication run ended at 12:20:09, before the comparator (12:26:40) and the learning
  runs.
- The grid is the plan's: τ 3,600 and 21,600; drift rate 0.05 and 0.2; re-baselining off, then on at 1,200 s. The four
  re-baselining runs' `summary.json` record `t_rebase_s` 1,200, `n_min` 30 and `n_bin` 6.
- The derived model differs from the registered one in the field set and in h only (own comparison).

**Part C1 (`x16_walkforward.py`): yes.** Each item of §5 C1 and of the notes was checked in the code and by the
review's own implementation:

- Window: the last W rows that are in the false-alarm set, valid for the signal and trusted (§12 points 2 and 3).
- Bins: eleven equal-width bins over the window's 1st–99th percentile of ln x, end bins beyond (§12 point 4), passed
  to `fit_cont`, to σ per bin and to μ0 per bin (§12 point 1).
- Fits: `fit_cont` and `fit_count` with the freeze's arguments (§10 item 2); ρ by `fit_ar1`, σ by `fit_scale_df`;
  `size` from the curve's moment estimate.
- Threshold: max(5, m × the window's largest φ), the maximum over units.
- State: G carries over a refit; the cap is (k + 5) ln 10 for both signals (§13 point 1).
- Trust: a node is suspected while either signal is in S; a suspicion of at most 300 s returns its rows.
- Cold start: no evidence before the first refit; no alarm below 2,160 window rows.
- F11 uses A1 and no repair mask, as `EXPLORE-14.md` settled.
- LINKR is not run (confirmed by PLAN §15 point 2).
- The twelve readings under "How the plan was carried out" describe the code correctly. The review's walk adopted
  them and matches; none contradicts the plan.

**Part C3 (`x16_ramps.py`): yes.** Rates, the 8 seeded onsets, the 12-hour limit and both ramp formulas are §5's.
"Frozen design" is read as the gate's comparators (A0 at 183.3, A1 at 24.6), which C3.6 states. The F11 ramp
multiplies the frozen curve's expected count, taken at the nearest end of the curve's range where ln x lies outside
it; the script says so in a comment, the report does not, and it affects no result checked here.

## 5. Was anything chosen after the results were seen?

**The plan was committed before every output.**

| Committed | Time (UTC) | First output that depends on it |
| --- | --- | --- |
| Plan, `51970c3`; §12, `9315e47` | 2 Dec 22:57; 23:07 | Part A's first run, 23:24 |
| §13, `ce31a49`; §14, `ef1d2f2` | 2 Dec 23:36; 23:45 | Part C1's replication, 23:59; first walk, 3 Dec 00:01 |
| §15, `4fd5823` | 3 Dec 00:36 | Part C3, 10:17 |
| — | — | Part B, 12:13 (§16 at 13:29 accepts its deviation afterwards, as the note says) |

**The fixed values in the scripts are the plan's.** m 0.5, 0.75, 1, 1.25, 1.5, 2, 3; W 8,640 and 25,920; 2,160
calibrating rows; 300 s; a = 5; 3 peers; cap k + 5; k at least 5; Part B's grid; C3's five rates and eight onsets.

**Five things were added or changed after a first look. All are disclosed, and each was checked:**

| Where | What | Check |
| --- | --- | --- |
| `EXPLORE-14.md`, Disclosure | The `A0u` rows of A2, added after the first run | The first run's report (`out/explore-14-run1`) and the final one are identical outside A2. Inside A2 the four planned variants carry the same numbers; the final one adds the `A0u` rows and three columns. No criterion uses `A0u`. |
| `EXPLORE-16.md`, item 12 | The `scale` stage, added after the m = 1.25 run | It reads saved refits and feeds no condition. |
| `EXPLORE-16.md`, C3.6 item 9 | Two information columns redefined; a second run | The second run's 960 records equal the first's in detection time, unramped detection time, counts added and final k. |
| `EXPLORE-15.md`, Deviation and disclosure | The cross-check compares rows instead of seconds | Both count 1,268 rows; 12,680 s is rows × 10 and 12,690 s is the clock span. Confirmed. |
| `EXPLORE-15.md`, Deviation and disclosure | The end point of "offset movement inside the fault window" | Sections 1 and 2 of `report-run1.md` and of the final table file are identical, so no alarm or detection time moved. |

**What the repository cannot show.**

- The measure for condition 4 was the session's own, and nothing records whether it was fixed before the m = 1.25 run
  was read. Section 3.4 shows the F11 outcome does not depend on it, and PLAN §15 leaves the condition undefined.
- The C3 seed (1603) gives eight onsets of which two are 11 minutes apart and one falls beside a real slowdown; the
  report says so (C3.4). The output folder holds one run and the recount; nothing there points to a second seed.
- Section 3.6 covers the scripts' commit order.

## 6. The gate, condition by condition (m = 1.25, W = 8,640), recomputed

| Condition | F11 (comparator A1, frozen curves, k 24.6) | F7-rel (comparator A0, frozen curves, k 183.3) |
| --- | --- | --- |
| 1. Onsets on days 7–10 at most the comparator's + 2 | 3 against 0 (d03, d04, d05; 70, 30 and 50 s): **not met** | 9 against 1 (d01 7, d04 1, d05 1): **not met** |
| 2. Claimed faults within 600 s, continuous | 18.2, 16.0, 22.7, 36.9 s: met | 71.3, 106.1, 91.8, 109.9 s: met |
| 3. Median at most 1.5 times the comparator's | 20.4 s against 26.4 s, ratio 0.77: met | The comparator detected none of the four (peaks 145–171 φ against 183.3), so there is no ratio; by PLAN §13 it holds with condition 2 |
| 4. Curve movement at most 0.1 Δ0 (the report's measure) | 0.233, 0.061, 0.065, 0.011: **not met** in episode 1 | 0.099, 0.024, 0.051, 0.007: met |

The comparators' counts were recomputed in Part A's script, capped and uncapped: A1 0 and 0, A0 1 and 1. The gate is
not met. Frozen stays primary, as PLAN §6 and §15 say.

## 7. What the review did not do

- **Part A.** The naming rule of the 22-episode table and the six largest training excursions were not recomputed.
  A1f (the other reading of μ0_j) was not run.
- **Part B.** Eight of the ten replays were not run again; their numbers were recomputed from the saved files.
  Offsets, offset movement inside the fault windows, the learning-gate check and the adoption sizes (sections 3–5 of
  `EXPLORE-15.md`) were not recomputed. The jar was not rebuilt.
- **Part C1.** Eleven of the fourteen grid cells were not run again. Not recomputed: the load-bin acquisition counts,
  F7's noise ratios, μ0′/μ0 inside the faults, the alarm sizes of PLAN §14, the frozen design's curve over k, and the
  `scale` stage's 76 % and 17 %. `x16_selfcheck.py` was not run.
- **Part C3.** Seven of 1,440 ramps were run again, all for C1 at W = 8,640. No frozen-design ramp and none at
  W = 25,920 was run. The curve-followed shares of C3.2 were not recomputed.
- **Not written.** No entry was added to `results/confirm/LOG.md` or `sigphi/LOG.md`, because this session's
  instruction is to change no other file. `REVIEW-07-09` has a LOG entry; the author may want one for this review.

## Appendix: the review's scripts, as run

All under `sigphi/tests/out/review-14-16/` (git-ignored), run with `killtest/.venv/bin/python`, the three thread variables at 1 and
`ulimit -v 10485760`, detached with a log file each. Logs and outputs are beside the scripts (`rv_a.log`, `rv_a.json`,
`rv_b.log`, `rv_c_<tag>/summary.json`, `rows.npz`, `refits.pkl`, `java-comp/`, `java-R-3600-0.05/`).

| Script | What it gives | Run |
| --- | --- | --- |
| `rv_a.py` | Part A: every row of the summary table above the Part B rows | `rv_a.py` |
| `rv_b.py` | Part B: alarms, suspected time, detection, time to trust, re-baselining records, updates, from per-unit files | `rv_b.py sigphi/tests/out/explore-15`; `… repl`; `rv_b.py sigphi/tests/out/review-14-16 comp`; `… R-3600-0.05` |
| `rv_b_java.sh` | Two replays run again | as is |
| `rv_b_model.py` | The derived model against the registered one | as is |
| `rv_c.py` | Part C1: the review's own walk-forward | `--tag base` (m 1.25, W 8,640); `--variant nocap`; `--m 1`; `--m 3`; `--W 25920`; seven `--ramp` runs (`rv_c_spot.sh`, `rv_c_more.sh`) |
| `rv_c_cmp.py` | The own walk against a saved run of `x16_walkforward.py`, row by row | `rv_c_cmp.py rv_c_base ../explore-16/W8640_m1.25` |
| `rv_c_read.py`, `rv_c_read2.py` | Sections 3.3 and 3.5; readiness and k | as is |
| `rv_c_same.py` | The base walk of the first version of `rv_c.py` against the final version's | as is: identical |
| `rv_c3_tally.py` | The C3 table from the per-ramp records | as is |
| `rv_scope.py` | The scope shares; the judged LINKR units | as is |

`rv_c.py` was extended once after its first base walk (the F11 ramp and the `nocap` switch). The base walk was run again
with the final version and is identical in every saved array (`rv_c_same.py`). The comparisons of the committed tables
with the files under `sigphi/tests/out/` (all eight equal) and of the first-run reports with the final ones (section 5)
were made with `cmp`, `diff` and a JSON comparison in the shell.

### rv_a.py

```python
#!/usr/bin/env python3
"""REVIEW-14-16, Part A (EXPLORE-14): the review's own recomputation. Reads only.

From ktlib it takes the data assembly and the frozen residuals (ArmData, part_frame, PartSet with the frozen curves,
PartSet.residuals). Everything after that is written here: the increments (count LLR, AR(1) innovations with the Huber
clip), the path, the alarm rule, rule R0, the repair mask, the A1 peer adjustment, the cap, spans, detection times and
time to trust. Nothing from sigphi/tests/x14_frozen_curves.py is imported.
"""
import json, math, os, sys, time, resource
import numpy as np
import pandas as pd

ROOT = "/home/kt/sigphi-experiment"
sys.path.insert(0, os.path.join(ROOT, "killtest"))
from ktlib import config as KC
from ktlib.analysis import checks as C
from ktlib.analysis import fields as FD
from ktlib.analysis.curves import Curve

LN10 = math.log(10.0)
CONF = os.path.join(ROOT, "killtest/results/confirm")
WORK = os.path.join(CONF, "work")
OUT = os.path.join(ROOT, "sigphi/tests/out/review-14-16")
TRAIN, TEST, FAULT = [4, 5, 6], [7, 8, 9, 10], 11
ALL = TRAIN + TEST + [FAULT]
NET, DD = [1, 5, 11, 14], [2, 7, 12, 16]
t00 = time.time()

cfg = KC.load(os.path.join(ROOT, "killtest/config/confirm.yaml"))
an = cfg["analysis"]
model = json.load(open(os.path.join(WORK, "frozen/model.json")))
ARL = 7 * 24 * 360 * float(an["n_cusums_per_pair"]) / float(an["target_fa_per_pair_week"])
assert ARL == 544320.0
D0 = math.log(1 / (1 - float(an["design_loss"])))
CLIP = float(an["huber_c"])
eps = [json.loads(l) for l in open(os.path.join(CONF, "faults/faults.jsonl")) if l.strip()]
EP = {e["n"]: e for e in eps if e.get("event") == "episode"}
CENSOR = float(an["real_faults"]["censor_s"])
reps = [json.loads(l) for l in open(os.path.join(CONF, "runner/dedicated/repairs.jsonl")) if l.strip()]
reps = [(float(r["start"]), float(r["end"])) for r in reps if r.get("event") == "end" and r.get("end")]


# ------------------------------------------------------------------ own arithmetic
def path(ell, cap=math.inf):
    out = np.empty(len(ell)); g = 0.0
    for i, x in enumerate(ell.tolist()):
        if not math.isnan(x):
            g = min(cap, max(0.0, g + x))
        out[i] = g
    return out


def spans(phi, k):
    """[(onset index, re-arm index or None)]: onset at phi >= k while armed, re-arm at the first phi < k - 1."""
    out, i, n = [], 0, len(phi)
    while i < n:
        hit = np.flatnonzero(phi[i:] >= k)
        if not len(hit):
            break
        on = i + int(hit[0])
        low = np.flatnonzero(phi[on:] < k - 1.0)
        if not len(low):
            out.append((on, None)); break
        off = on + int(low[0])
        out.append((on, off)); i = off
    return out


def count_ell(n, mu, ok, r0, size, mu_min):
    mu = np.maximum(mu, mu_min)
    if math.isinf(size):
        e = n * math.log(r0) - mu * (r0 - 1.0)
    else:
        e = n * np.log(r0 * (size + mu) / (size + r0 * mu)) + size * np.log((size + mu) / (size + r0 * mu))
    return np.where(ok & np.isfinite(e), e, np.nan)


def cont_ell(e, bins, ok, g, rho, sigma, n_bins=11):
    known = sorted(sigma)
    sv = np.array([sigma[min(known, key=lambda q: (abs(q - b), q))] for b in range(n_bins)])
    ok = ok & np.isfinite(e) & (bins >= 0)
    u = np.full(len(e), np.nan)
    pr = ok[1:] & ok[:-1] & (np.diff(g) == 1)
    u[1:] = np.where(pr, e[1:] - rho * e[:-1], np.nan)
    s = sv[np.clip(bins, 0, n_bins - 1)]
    d = (1 - rho) * D0 / s
    ell = d * (np.clip(u / s, -CLIP, CLIP) - d / 2)
    return np.where(ok & np.isfinite(ell), ell, np.nan)


def r0_rule(ells):
    """ells: unit -> training increments. Smallest k on the 0.1 grid from 2.0 whose excursion count <= allowed."""
    expo = int(sum(np.isfinite(e).sum() for e in ells.values()))
    allowed = int(expo // ARL)
    phis = {u: path(e) / LN10 for u, e in ells.items()}
    j = 0
    while True:
        k = round(2.0 + 0.1 * j, 1)
        c = sum(len(spans(p, k)) for p in phis.values())
        if c <= allowed:
            return dict(k=k, exposure=expo, allowed=allowed, count=c, peak={u: float(p.max()) for u, p in phis.items()},
                        grid={kk: sum(len(spans(p, kk)) for p in phis.values()) for kk in (3, 10, 20, 50)})
        j += 1


# ------------------------------------------------------------------ data (ktlib: assembly and frozen residuals only)
ad = C.ArmData(WORK, cfg, "dedicated", days=ALL)
U = {}
for fid in ("F11", "F7", "LINKR"):
    fm = model["arms"]["dedicated"][fid]
    v = next(x for x in FD.registry()[fid] if x.name == fm["variant"])
    assert len(v.parts) == 1 and fm["knee"] is None, (fid, fm["knee"])
    pm = fm["parts"][v.parts[0].name]
    F = C.part_frame(ad, v, v.parts[0], fm.get("coef"))
    ps = C.PartSet(F, v.kind, cfg, TRAIN, ALL, peer=v.peer, scope=v.scope, floor_rate=pm.get("floor_rate", 0.0))
    for u in ps.units:
        ps.point[u] = Curve.from_dict(pm["units"][u]["curve"])
    E = ps.residuals(ps.point, winsorise=False)
    U[fid] = {}
    for u, X in ps.units.items():
        md = pm["units"][u]["model"]
        size = float(md.get("size", "inf")) if fid != "F7" else None
        d = dict(g=X.g, t=X.g * 10.0, day=X.day, bin=X.bin, ok=np.isfinite(E[u]) & (X.bin >= 0), E=E[u], md=md,
                 kfro=float(md["h"]) / LN10, kind=v.kind)
        if v.kind == "count":
            d["n"] = X.n
            d["ell"] = count_ell(X.n, E[u], d["ok"] & np.isfinite(X.n), float(md["r0"]), size, float(md.get("mu_min", 0.1)))
        U[fid][u] = d
    print(fid, v.name, v.kind, len(U[fid]), "units", flush=True)
nodes = sorted(U["F11"])


def f7_ell(u, idx):
    x = U["F7"][u]; md = x["md"]
    return cont_ell(x["E"][idx], x["bin"][idx], x["ok"][idx], x["g"][idx], float(md["rho"]),
                    {int(k): float(s) for k, s in md["sigma_u"].items()})


# A1: peers = the other nodes with a finite frozen increment in the interval; fewer than 3 -> r = 1
tab_n = pd.DataFrame({u: pd.Series(np.where(np.isfinite(U["F11"][u]["ell"]), U["F11"][u]["n"], np.nan), index=U["F11"][u]["g"]) for u in nodes})
tab_m = pd.DataFrame({u: pd.Series(np.where(np.isfinite(U["F11"][u]["ell"]), U["F11"][u]["E"], np.nan), index=U["F11"][u]["g"]) for u in nodes})
for u in nodes:
    x = U["F11"][u]; md = x["md"]
    others = [v for v in nodes if v != u]
    pn = tab_n[others].reindex(x["g"]); pm_ = tab_m[others].reindex(x["g"])
    cnt = pn.notna().sum(axis=1).to_numpy()
    r = (pn.sum(axis=1).to_numpy() + 5.0) / (pm_.sum(axis=1).to_numpy() + 5.0)
    r = np.where(cnt >= 3, r, 1.0)
    x["ratio"] = np.maximum(1.0, r); x["peers"] = cnt
    x["ell_a1"] = count_ell(x["n"], x["E"] * x["ratio"], x["ok"] & np.isfinite(x["n"]), float(md["r0"]), float(md.get("size", "inf")),
                            float(md.get("mu_min", 0.1)))
    t0 = x["t"]; m = np.zeros(len(t0), bool)
    for a, b in reps:
        m |= (t0 < b) & (t0 + 10.0 > a)
    x["rep"] = m


def inc(fid, var, u, idx):
    x = U[fid][u]
    if fid == "F7":
        return f7_ell(u, idx)
    if fid == "LINKR":
        return x["ell"][idx]
    e = (x["ell_a1"] if var.startswith("A1") else x["ell"])[idx].copy()
    if var in ("V3", "A1m"):
        e[x["rep"][idx]] = np.nan
    return e


def rows(fid, u, days):
    return np.flatnonzero(np.isin(U[fid][u]["day"], days))


def healthy(fid, var, kmap):
    """One run from the first row of day 7 over days 7-10: onsets per unit and exposure."""
    per, expo = {}, 0
    for u in U[fid]:
        e = inc(fid, var, u, rows(fid, u, TEST))
        per[u] = len(spans(path(e) / LN10, kmap[u])); expo += int(np.isfinite(e).sum())
    return per, expo


def td_restart(fid, var, u, k, ep):
    """CUSUM from the first row at or after the baseline start; T_D to the end of the alarming interval."""
    x = U[fid][u]
    idx = np.arange(np.flatnonzero(x["t"] >= ep["baseline_start"])[0], len(x["t"]))
    phi = path(inc(fid, var, u, idx)) / LN10
    return td_of(phi, x["t"][idx], k, ep)


def td_of(phi, t, k, ep):
    fs, fe = ep["fault_start"], ep["fault_end"]
    pre = np.flatnonzero(t + 10.0 <= fs)
    at_onset = bool(len(pre) and phi[pre[-1]] >= k)
    hit = np.flatnonzero((t + 10.0 > fs) & (phi >= k))
    td = float(t[hit[0]] + 10.0 - fs) if len(hit) else math.inf
    inw = (t + 10.0 > fs) & (t < fe)
    return dict(td=None if (at_onset or td > CENSOR) else td, at_onset=at_onset, peak=float(phi[inw].max()),
                phi_onset=float(phi[pre[-1]]) if len(pre) else 0.0)


R = {}
# ------------------------------------------------------------------ replication: frozen thresholds on days 7-10
for fid in ("F11", "F7", "LINKR"):
    per, expo = healthy(fid, "frozen", {u: U[fid][u]["kfro"] for u in U[fid]})
    R[f"frozen_{fid}"] = dict(alarms=sum(per.values()), exposure=expo, per_unit=per if fid != "LINKR" else None)
    print("frozen", fid, sum(per.values()), expo, per if fid != "LINKR" else "", flush=True)
R["frozen_dd_td"] = {n: td_restart("F7", "A0", EP[n]["node"], U["F7"][EP[n]["node"]]["kfro"], EP[n]) for n in DD}

# ------------------------------------------------------------------ R0 thresholds
TH = {}
for fid, var in (("F7", "A0"), ("F11", "V1"), ("F11", "V3"), ("F11", "A1"), ("F11", "A1m"), ("LINKR", "V1")):
    tr = {u: inc(fid, var, u, rows(fid, u, TRAIN)) for u in U[fid]}
    TH[(fid, var)] = r0_rule(tr)
    x = TH[(fid, var)]
    print(f"R0 {fid} {var}: k {x['k']} exposure {x['exposure']} allowed {x['allowed']} grid {x['grid']} max phi {max(x['peak'].values()):.3f}", flush=True)
    if fid == "F7":
        TH["F7u"] = {u: r0_rule({u: tr[u]}) for u in tr}
        print("  per unit:", {u: (v["k"], round(v["peak"][u], 2)) for u, v in TH["F7u"].items()})
R["k"] = {f"{a}/{b}": v["k"] for (a, b), v in ((k, v) for k, v in TH.items() if isinstance(k, tuple))}
R["k_detail"] = {f"{k[0]}/{k[1]}": {q: v[q] for q in ("exposure", "allowed", "count", "grid")} for k, v in TH.items() if isinstance(k, tuple)}
R["k_F7_per_unit"] = {u: v["k"] for u, v in TH["F7u"].items()}
KM = {("F7", "A0"): {u: TH[("F7", "A0")]["k"] for u in nodes}, ("F7", "A0u"): {u: TH["F7u"][u]["k"] for u in nodes}}
for var in ("V1", "V3", "A1", "A1m"):
    KM[("F11", var)] = {u: TH[("F11", var)]["k"] for u in nodes}
KM[("LINKR", "V1")] = {u: TH[("LINKR", "V1")]["k"] for u in U["LINKR"]}

# ------------------------------------------------------------------ days 7-10 and the claimed faults, restarted
R["healthy"], R["td_restarted"] = {}, {}
for (fid, var), km in KM.items():
    v2 = "A0" if var == "A0u" else var
    per, expo = healthy(fid, v2, km)
    R["healthy"][f"{fid}/{var}"] = dict(alarms=sum(per.values()), exposure=expo, per_unit=per if fid != "LINKR" else None)
    if fid == "LINKR":
        continue
    R["td_restarted"][f"{fid}/{var}"] = {n: td_restart(fid, v2, EP[n]["node"], km[EP[n]["node"]], EP[n]) for n in (NET if fid == "F11" else DD)}
    print(fid, var, "days 7-10:", sum(per.values()), per, "| T_D restarted:",
          {n: (None if r["td"] is None else round(r["td"], 1)) for n, r in R["td_restarted"][f"{fid}/{var}"].items()}, flush=True)
# LINKR in the 22 episodes at k 41.4 (links whose monitor or target is the faulted node; every link reported)
lk = {}
for n, ep in sorted(EP.items()):
    hits = []
    for u in U["LINKR"]:
        r = td_restart("LINKR", "V1", u, KM[("LINKR", "V1")][u], ep)
        if r["td"] is not None and r["td"] <= ep["fault_end"] - ep["fault_start"]:
            hits.append((u, round(r["td"], 1)))
    if hits:
        lk[n] = hits
R["linkr_alarms_in_fault_windows"] = lk
print("LINKR links alarming inside a fault window at k 41.4:", lk)
# the reduced set: which episodes have an alarm in the fault window on the faulted node by F11 (V1) or F7 (pooled)
red = {}
for n, ep in sorted(EP.items()):
    a = td_restart("F11", "V1", ep["node"], KM[("F11", "V1")][ep["node"]], ep)
    b = td_restart("F7", "A0", ep["node"], KM[("F7", "A0")][ep["node"]], ep)
    red[n] = dict(fault=ep["fault"], node=ep["node"], f11=a["td"], f7=b["td"])
R["reduced_set_faulted_node"] = red
print("reduced set, faulted node:", {n: (r["fault"], r["f11"] and round(r["f11"], 1), r["f7"] and round(r["f7"], 1)) for n, r in red.items() if r["f11"] or r["f7"]})

# gain inside the disk-delay faults (phi per interval) and the A1 ratio inside the network faults
R["f7_gain"] = {}
for n in DD:
    ep = EP[n]; x = U["F7"][ep["node"]]
    i = np.flatnonzero((x["t"] + 10.0 > ep["fault_start"]) & (x["t"] < ep["fault_end"]))
    e = f7_ell(ep["node"], np.arange(i[0] - 1, i[-1] + 1))[1:]
    R["f7_gain"][n] = (float(np.nanmean(e) / LN10), float(np.nanmax(e) / LN10))
R["a1_ratio"] = {}
for n in NET:
    ep = EP[n]; x = U["F11"][ep["node"]]
    m = (x["t"] + 10.0 > ep["fault_start"]) & (x["t"] < ep["fault_end"]) & np.isfinite(x["ell"])
    R["a1_ratio"][n] = dict(rows=int(m.sum()), mean=float(x["ratio"][m].mean()), max=float(x["ratio"][m].max()), min_peers=int(x["peers"][m].min()),
                            own=float(x["n"][m].sum() / x["E"][m].sum()))
print("F7 gain:", R["f7_gain"]); print("A1 ratio:", R["a1_ratio"])
allr = np.concatenate([x["ratio"][np.isin(x["day"], TEST) & np.isfinite(x["ell"])] for x in U["F11"].values()])
R["a1_ratio_days_7_10"] = dict(mean=float(allr.mean()), above_1=float((allr > 1).mean()))

# ------------------------------------------------------------------ A2: one continuous run, days 7-11, uncapped and capped
R["A2"] = {}
for (fid, var), km in KM.items():
    if fid == "LINKR" or var == "A1m":
        continue
    v2 = "A0" if var == "A0u" else var
    res = dict(healthy={}, faults={})
    P = {}
    for u in nodes:
        idx = rows(fid, u, TEST + [FAULT])
        e = inc(fid, v2, u, idx)
        P[u] = dict(t=U[fid][u]["t"][idx], day=U[fid][u]["day"][idx], unc=path(e) / LN10, cap=path(e, (km[u] + 5.0) * LN10) / LN10)
    for mode in ("unc", "cap"):
        ons = 0; susp = 0.0
        for u in nodes:
            p = P[u]; last = np.flatnonzero(p["day"] <= 10)[-1]
            for on, off in spans(p[mode], km[u]):
                if on > last:
                    continue
                ons += 1
                end = last if (off is None or off > last) else off
                susp += p["t"][end] - p["t"][on]
        res["healthy"][mode] = dict(onsets=ons, suspected_s=susp)
    for n in (NET if fid == "F11" else DD):
        ep = EP[n]; u = ep["node"]; p = P[u]; k = km[u]
        fr = {}
        for mode in ("unc", "cap"):
            d = td_of(p[mode], p["t"], k, ep)
            ie = np.flatnonzero(p["t"] < ep["fault_end"])[-1]
            cur = [s for s in spans(p[mode], k) if s[0] <= ie and (s[1] is None or s[1] > ie)]
            if not cur:
                d["trust_s"] = None
            elif cur[0][1] is None:
                d["trust_s"] = ("open", float(p["t"][-1] + 10.0 - ep["fault_end"]))
            else:
                d["trust_s"] = float(p["t"][cur[0][1]] + 10.0 - ep["fault_end"])
                later = [q for q, e2 in EP.items() if e2["node"] == u and ep["fault_end"] < e2["fault_start"] < p["t"][cur[0][1]]]
                d["later_same_node"] = later
            fr[mode] = d
        res["faults"][n] = fr
    R["A2"][f"{fid}/{var}"] = res
    print(f"A2 {fid}/{var}: days 7-10 onsets unc/cap {res['healthy']['unc']['onsets']}/{res['healthy']['cap']['onsets']}, suspected "
          f"{res['healthy']['unc']['suspected_s']:.0f}/{res['healthy']['cap']['suspected_s']:.0f} s")
    for n, fr in res["faults"].items():
        print("   ep", n, "T_D unc/cap", fr["unc"]["td"] and round(fr["unc"]["td"], 1), fr["cap"]["td"] and round(fr["cap"]["td"], 1),
              "at onset", fr["unc"]["at_onset"], fr["cap"]["at_onset"], "phi at onset %.1f/%.1f" % (fr["unc"]["phi_onset"], fr["cap"]["phi_onset"]),
              "peak %.0f" % fr["unc"]["peak"], "trust unc/cap", fr["unc"]["trust_s"], fr["cap"]["trust_s"], fr["unc"].get("later_same_node"), flush=True)

R["seconds"] = time.time() - t00
R["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
json.dump(R, open(os.path.join(OUT, "rv_a.json"), "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
print(f"done {R['seconds']:.0f} s, peak {R['peak_rss_mb']:.0f} MB")
```

### rv_b.py

```python
#!/usr/bin/env python3
"""REVIEW-14-16, Part B (EXPLORE-15): headline numbers recomputed from the replays' per-unit CSVs with the review's own
reader (the alarm rule is rebuilt from phi and k; the CSV's alarm flag is compared, not used). Reads only.
usage: rv_b.py <dir holding the run folders> [run ...]"""
import gzip, json, math, os, sys, hashlib
import numpy as np
import pandas as pd
ROOT = "/home/kt/sigphi-experiment"
CONF = ROOT + "/killtest/results/confirm"
base = sys.argv[1]
runs = sys.argv[2:] or ["comp", "L-3600-0.05", "L-3600-0.2", "L-21600-0.05", "L-21600-0.2", "R-3600-0.05", "R-3600-0.2", "R-21600-0.05", "R-21600-0.2"]
K = {"F11": 166.3, "LINKR": 41.4, "F7": 183.3}
EP = {e["n"]: e for e in (json.loads(l) for l in open(CONF + "/faults/faults.jsonl") if l.strip()) if e.get("event") == "episode"}


def spans(phi, k):
    out, on = [], None
    for i, p in enumerate(phi.tolist()):
        if on is None and p >= k:
            on = i
        elif on is not None and p < k - 1.0:
            out.append((on, i)); on = None
    if on is not None:
        out.append((on, None))
    return out


def load(run, pref=""):
    d = os.path.join(base, pref + run, "units")
    U = {}
    for f in sorted(os.listdir(d)):
        fid, _, unit = f[:-7].split("__")
        U[(fid, unit)] = pd.read_csv(os.path.join(d, f), usecols=["g", "day", "phi", "alarm", "ell", "e_raw", "bin"])
    return U


def digest(run, pref=""):
    h = hashlib.sha256()
    d = os.path.join(base, pref + run, "units")
    for f in sorted(os.listdir(d)):
        h.update(f.encode()); h.update(gzip.open(os.path.join(d, f)).read())
    return h.hexdigest()[:16]


if runs == ["repl"]:
    U = load("repl"); tot = {}
    for (fid, u), X in U.items():
        tot[fid] = tot.get(fid, 0) + int(X.loc[X["day"] <= 10, "alarm"].sum())
    print("repl: alarms days 7-10 per field", tot, "total", sum(tot.values()), "units", len(U)); sys.exit()
for run in runs:
    pref = "java-" if os.path.isdir(os.path.join(base, "java-" + run)) else ""
    U = load(run, pref)
    al = {f: 0 for f in K}; sus = {f: 0 for f in K}; expo = {f: 0 for f in K}; flag_same = True; who = []
    for (fid, u), X in U.items():
        k = K[fid]; phi = X["phi"].to_numpy(); d = X["day"].to_numpy(); g = X["g"].to_numpy()
        sp = spans(phi, k)
        flag_same &= [s[0] for s in sp] == np.flatnonzero(X["alarm"].to_numpy() == 1).tolist()
        last = np.flatnonzero(d <= 10)[-1]
        for on, off in sp:
            if on > last:
                continue
            al[fid] += 1; who.append((fid, u, int(d[on])))
            sus[fid] += (min(off, last) if off is not None else last) - on           # rows
        expo[fid] += int((np.isfinite(X["ell"].to_numpy()) & (d <= 10)).sum())
    tds, trust = {}, {}
    for n, fid in ((1, "F11"), (5, "F11"), (11, "F11"), (14, "F11"), (2, "F7"), (7, "F7"), (12, "F7"), (16, "F7")):
        ep = EP[n]; X = U[(fid, ep["node"])]; k = K[fid]
        t = X["g"].to_numpy() * 10.0; phi = X["phi"].to_numpy(); sp = spans(phi, k)
        pre = np.flatnonzero(t + 10.0 <= ep["fault_start"])[-1]
        if any(on <= pre and (off is None or off > pre) for on, off in sp):
            tds[n] = "S at onset"
        else:
            c = [on for on, _ in sp if t[on] + 10.0 > ep["fault_start"] and t[on] < ep["fault_end"]]
            tds[n] = round(float(t[c[0]] + 10.0 - ep["fault_start"]), 1) if c else None
        ie = np.flatnonzero(t < ep["fault_end"])[-1]
        cur = [s for s in sp if s[0] <= ie and (s[1] is None or s[1] > ie)]
        trust[n] = None if not cur else ("open" if cur[0][1] is None else round(float(t[cur[0][1]] + 10.0 - ep["fault_end"])))
    S = json.load(open(os.path.join(base, pref + run, "summary.json")))
    rb = {"7-10": 0, "11": 0}; ad11 = {}; durs = set()
    for mon, c in S.get("counts", {}).items():
        for r in c.get("rebaseline_records", []):
            rb["11" if r["day"] == 11 else "7-10"] += 1; durs.add(r["suspicion_s"])
            if r["day"] == 11:
                for q in r["adopted"]:
                    ad11[q.split("@")[0]] = ad11.get(q.split("@")[0], 0) + 1
    upd = [c.get("learn_updates") for c in S.get("counts", {}).values()]
    print(f"{pref}{run}: alarms 7-10 {al} (CSV flag equal: {flag_same}) {who}; suspected rows {sus}; exposure {expo}\n    T_D {tds}\n    trust s {trust}\n"
          f"    rebaselines {rb} adopted on day 11 {ad11} suspicion_s {sorted(durs)}; learn updates per monitor {min(upd) if upd and upd[0] is not None else None}-{max(upd) if upd and upd[0] is not None else None}; units digest {digest(run, pref)}")
```

### rv_b_java.sh

```bash
#!/bin/bash
# REVIEW-14-16, Part B: two of the ten replays run again by the review (the comparator and one re-baselining run),
# with the command x15_learning.py logs (java.log / run.json), into the review's own folder.
cd /home/kt/sigphi-experiment
C=killtest/results/confirm
O=sigphi/tests/out/review-14-16
run() { name=$1; shift; mkdir -p $O/java-$name
  /usr/bin/env java -Xmx10g -jar sigphi/core/target/sigphi-core-0.1.0.jar replay-raw --raw $C/raw --runner $C/runner --hosts $C/hosts.json \
    --model sigphi/tests/out/explore-15/model-derived.json --config $C/work/config.json --out $O/java-$name \
    --days 7,8,9,10 --fault-day 11 --arm dedicated --core --threads 6 "$@" > $O/java-$name/java.log 2>&1
  echo "$name rc $? $(date -u +%H:%M:%S)"; }
date -u +%H:%M:%S
run comp
run R-3600-0.05 --learn --tau-s 3600 --drift-rate 0.05 --rebase --t-rebase-s 1200
```

### rv_b_model.py

```python
#!/usr/bin/env python3
"""REVIEW-14-16, Part B: the derived model against the registered one (own comparison). Reads only."""
import json, math
R = "/home/kt/sigphi-experiment/"
a = json.load(open(R + "killtest/results/confirm/work/frozen/model.json")); b = json.load(open(R + "sigphi/tests/out/explore-15/model-derived.json"))
print("top-level entries other than arms equal:", [k for k in a if k != "arms" and a[k] != b[k]] == [], "| arms", list(a["arms"]), list(b["arms"]))
print("registered fields", sorted(a["arms"]["dedicated"]), "-> derived", sorted(b["arms"]["dedicated"]))
for f, k in {"F11": 166.3, "LINKR": 41.4, "F7": 183.3}.items():
    A = json.loads(json.dumps(a["arms"]["dedicated"][f])); B = b["arms"]["dedicated"][f]; hs = set()
    for pn, pm in B["parts"].items():
        for u, d in pm["units"].items():
            hs.add(d["model"]["h"]); assert abs(d["model"]["h"] - k * math.log(10)) < 1e-9, (f, u)
            A["parts"][pn]["units"][u]["model"]["h"] = d["model"]["h"]
    print(f, "units", sum(len(pm["units"]) for pm in B["parts"].values()), "h", hs, "| everything but h equal:", A == B)
```

### rv_c.py

```python
#!/usr/bin/env python3
"""REVIEW-14-16, Part C1 (EXPLORE-16): the review's own walk-forward replay, written from PLAN-14-16 §5 C1 with the
notes §12-§14 and the readings EXPLORE-16 lists ("How the plan was carried out"). Reads only.

From ktlib: the data assembly (ArmData, part_frame), and the estimators the plan names (curves.fit_cont, fit_count;
cusum.fit_ar1, innovations, fit_scale_df). Written here: the grid, the bins, the peer transform, the A1 adjustment, the
increments, the path with the cap, the alarm rule, node suspicion and trust, the window, the threshold rule, the
refit clock. Nothing from sigphi/tests/x16_*.py is imported.

    rv_c.py --W 8640 --m 1.25 --tag base [--ramp F7,d03,<onset_g>,0.1] [--variant <name>]
"""
import argparse, json, math, os, sys, time, resource
import numpy as np
import pandas as pd

ROOT = "/home/kt/sigphi-experiment"
sys.path.insert(0, os.path.join(ROOT, "killtest"))
from ktlib import config as KC
from ktlib.analysis import checks as C
from ktlib.analysis import cusum as K
from ktlib.analysis import fields as FD
from ktlib.analysis.curves import fit_cont, fit_count

LN10 = math.log(10.0)
CONF = os.path.join(ROOT, "killtest/results/confirm")
WORK = os.path.join(CONF, "work")
OUT = os.path.join(ROOT, "sigphi/tests/out/review-14-16")
ap = argparse.ArgumentParser()
ap.add_argument("--W", type=int, default=8640)
ap.add_argument("--m", type=float, default=1.25)
ap.add_argument("--tag", default="base")
ap.add_argument("--ramp", default=None)              # signal,node,onset_g,rate (F7 only: deterministic)
ap.add_argument("--variant", default="")             # readings the review varies, comma separated (see below)
ap.add_argument("--stop-day", type=int, default=11)
a = ap.parse_args()
VAR = set(x for x in a.variant.split(",") if x)
t00 = time.time()

cfg = KC.load(os.path.join(ROOT, "killtest/config/confirm.yaml"))
an = cfg["analysis"]
D0 = math.log(1 / (1 - float(an["design_loss"])))
CLIP = float(an["huber_c"]); R0 = float(an["count_design_ratio"]); MU_MIN = float(an.get("count_llr_min_mu", 0.1))
PEER_MIN = int(an["peer_min"]); assert PEER_MIN == 3
WIDTH, MIN_N, MARGIN = an["bin_width_lnx"], an["min_intervals_per_curve_bin"], an["range_margin_frac"]
NB = 11

# ------------------------------------------------------------------ the archive on one grid (own assembly)
cache = os.path.join(OUT, "rv_c_grid.npz")
if os.path.exists(cache):
    Z = np.load(cache, allow_pickle=True)
    G, day, nodes = Z["G"], Z["day"], list(Z["nodes"])
    pres, v7, x7, y7, z7, v11, x11, n11, w11 = (Z[k] for k in ("pres", "v7", "x7", "y7", "z7", "v11", "x11", "n11", "w11"))
else:
    ad = C.ArmData(WORK, cfg, "dedicated", days=list(range(2, 12)))
    nodes = sorted(ad.iv)
    fr = {}
    for fid, vname in (("F7", "peer"), ("F11", "primary")):
        v = next(x for x in FD.registry()[fid] if x.name == vname)
        F = C.part_frame(ad, v, v.parts[0], None)
        fr[fid] = F[F["fa_set"]]
    G = np.unique(np.concatenate([fr["F7"]["g"].to_numpy(float), fr["F11"]["g"].to_numpy(float)]))
    N = len(G)
    pos = pd.Series(np.arange(N), index=G)

    def lay(fid, col, fill=np.nan, dtype=float):
        out = np.full((6, N), fill, dtype)
        for i, u in enumerate(nodes):
            X = fr[fid][fr[fid]["unit"] == u]
            out[i, pos.loc[X["g"].to_numpy(float)].to_numpy()] = X[col].to_numpy(dtype)
        return out
    pres = lay("F7", "fa_set", False, bool)
    assert np.array_equal(pres, lay("F11", "fa_set", False, bool))
    dd = lay("F7", "day", -1, float)
    day = np.max(dd, axis=0).astype(int)
    v7, x7, y7, z7 = lay("F7", "valid", False, bool), lay("F7", "lnx"), lay("F7", "y"), lay("F7", "z")
    v11, x11, n11, w11 = lay("F11", "valid", False, bool), lay("F11", "lnx"), lay("F11", "n"), lay("F11", "w")
    np.savez_compressed(cache, G=G, day=day, nodes=np.array(nodes), pres=pres, v7=v7, x7=x7, y7=y7, z7=z7, v11=v11, x11=x11, n11=n11, w11=w11)
N = len(G); T = G * 10.0
print(f"grid {N:,} rows, days {sorted(set(day.tolist()))}, rows per node {pres.sum(axis=1).tolist()}", flush=True)

if a.ramp:                                           # C3 spot check: signal,node,onset row,rate[,onset index j,rate index q]
    rp = a.ramp.split(",")
    sig, node, o, rate = rp[0], rp[1], int(rp[2]), float(rp[3])
    i = nodes.index(node); e = int(np.searchsorted(G, G[o] + 4320))
    lam = rate * D0 * (G[o:e] - G[o]) / 360.0
    if sig == "F7":                                  # y + s D0 t
        y7 = y7.copy(); y7[i, o:e] += lam
    else:                                            # n + Poisson((exp(s D0 t) - 1) mu0), mu0 the frozen curve's expected count,
        from ktlib.analysis.curves import Curve      # drawn as x16_ramps.py draws it (seed 1603, node, onset, rate index)
        fm = json.load(open(os.path.join(WORK, "frozen/model.json")))["arms"]["dedicated"]["F11"]["parts"]["F11"]["units"][node]
        c = Curve.from_dict(fm["curve"])
        mu = np.nan_to_num(np.where(v11[i], c.predict(np.clip(x11[i], c.lo, c.hi)) * w11[i], 0.0), nan=0.0)[o:e]
        add = np.random.default_rng([1603, i, int(rp[4]), int(rp[5])]).poisson(np.expm1(lam) * mu).astype(float)
        n11 = n11.copy(); n11[i, o:e] += add
        print("ramp added", float(add.sum()))
    RAMP = (sig, i, o, e)


# ------------------------------------------------------------------ own arithmetic
def hbin(x, lo, hi):
    if not (np.isfinite(lo) and np.isfinite(hi)) or hi <= lo:
        return np.zeros(np.shape(x), int)
    b = np.floor((np.where(np.isfinite(x), x, lo) - lo) / (hi - lo) * NB)
    return np.clip(b, 0, NB - 1).astype(int)


def peer_rel(r):
    """r: [6, n] own residuals (NaN = none). The node's residual less the mean of the other nodes' finite ones (>= 3)."""
    out = np.full(r.shape, np.nan)
    for i in range(6):
        o = np.delete(r, i, axis=0)
        c = np.isfinite(o).sum(axis=0)
        with np.errstate(invalid="ignore"):
            out[i] = np.where(c >= PEER_MIN, r[i] - np.nansum(o, axis=0) / np.maximum(c, 1), np.nan)
    return out


def a1(n, mu, fin):
    out = np.ones(n.shape)
    for i in range(6):
        f = np.delete(fin, i, axis=0)
        c = f.sum(axis=0)
        sn = np.where(f, np.delete(n, i, axis=0), 0.0).sum(axis=0)
        sm = np.where(f, np.delete(mu, i, axis=0), 0.0).sum(axis=0)
        out[i] = np.maximum(1.0, np.where(c >= 3, (sn + 5.0) / (sm + 5.0), 1.0))
    return out


def count_ell(n, mu, ok, size):
    mu = np.maximum(mu, MU_MIN)
    if math.isinf(size):
        e = n * math.log(R0) - mu * (R0 - 1.0)
    else:
        e = n * np.log(R0 * (size + mu) / (size + R0 * mu)) + size * np.log((size + mu) / (size + R0 * mu))
    return np.where(ok & np.isfinite(e), e, np.nan)


def cont_ell(e, bins, ok, g, rho, sigma):
    known = sorted(sigma)
    if not known:
        return np.full(len(e), np.nan)
    sv = np.array([sigma[min(known, key=lambda q: (abs(q - b), q))] for b in range(NB)])
    ok = ok & np.isfinite(e)
    u = np.full(len(e), np.nan)
    if len(e) > 1:
        pr = ok[1:] & ok[:-1] & (np.diff(g) == 1)
        u[1:] = np.where(pr, e[1:] - rho * e[:-1], np.nan)
    s = sv[bins]
    d = (1 - rho) * D0 / s
    ell = d * (np.clip(u / s, -CLIP, CLIP) - d / 2)
    return np.where(ok & np.isfinite(ell), ell, np.nan)


def own_values(sig, curves, lo, hi):
    """F7: y - F(ln x, z); F11: rate(ln x) x sent segments. NaN where invalid, no curve, or outside its range."""
    out = np.full((6, hi - lo), np.nan)
    for i in range(6):
        c = curves[i]
        if c is None or not c.ok:
            continue
        if sig == "F7":
            out[i] = np.where(v7[i, lo:hi], y7[i, lo:hi] - c.predict(x7[i, lo:hi], z7[i, lo:hi]), np.nan)
        else:
            out[i] = np.where(v11[i, lo:hi], c.predict(x11[i, lo:hi]) * w11[i, lo:hi], np.nan)
    return out


def increments(sig, M, lo, hi):
    """Increments of rows [lo, hi) for the six units under the model set M (curves, edges, rho/sigma or size)."""
    o = own_values(sig, M["curves"], lo, hi)
    ell = np.full((6, hi - lo), np.nan)
    if sig == "F7":
        e = peer_rel(o)
        for i in range(6):
            if M["par"][i] is None:
                continue
            b = hbin(x7[i, lo:hi], *M["edges"][i])
            ell[i] = cont_ell(e[i], b, np.isfinite(e[i]), G[lo:hi], M["par"][i]["rho"], M["par"][i]["sigma"])
        return ell, dict(e=e)
    fin = np.isfinite(o) & np.isfinite(n11[:, lo:hi])
    ratio = a1(n11[:, lo:hi], o, fin)
    for i in range(6):
        if M["par"][i] is None:
            continue
        ell[i] = count_ell(n11[i, lo:hi], o[i] * ratio[i], fin[i], M["par"][i]["size"])
    return ell, dict(mu0=o, ratio=ratio, fin=fin)


def path_max(ell):
    g = mx = 0.0
    for x in ell.tolist():
        if x == x:
            g = max(0.0, g + x)
            if g > mx:
                mx = g
    return mx / LN10


# ------------------------------------------------------------------ the walk
SIGS = ("F11", "F7")
VALID = {"F7": v7, "F11": v11}
LNX = {"F7": x7, "F11": x11}
M = {s: dict(curves=[None] * 6, edges=[(np.nan, np.nan)] * 6, par=[None] * 6) for s in SIGS}
k = {s: math.inf for s in SIGS}
cal = {s: np.ones(6, bool) for s in SIGS}
Gs = {s: np.zeros(6) for s in SIGS}
inS = {s: np.zeros(6, bool) for s in SIGS}
ELL = {s: np.full((6, N), np.nan) for s in SIGS}
PHI = {s: np.full((6, N), np.nan) for s in SIGS}
ST = {s: np.zeros((6, N), bool) for s in SIGS}
KROW = {s: np.full((6, N), np.nan) for s in SIGS}
CALROW = {s: np.ones((6, N), bool) for s in SIGS}
trusted = np.zeros((6, N), bool)
open_on = [-1] * 6
node_spans = []
refits = []                                           # one record per refit
refit_of_row = np.full(N, -1, int)
end = int(np.flatnonzero(day <= a.stop_day)[-1]) + 1


def refit(row):
    rec = dict(row=int(row), t=float(T[row]), sig={})
    for s in SIGS:
        win = []
        for i in range(6):
            c = np.flatnonzero(trusted[i, :row] & VALID[s][i, :row])
            win.append(c[-a.W:])
        if not any(len(x) for x in win):
            continue
        if s == "F11":
            per = [float(np.mean(w11[i, x])) * 8640.0 for i, x in enumerate(win) if len(x)]
            med = float(np.median(per))
            floor = (1.0 / med if med > 0 else 0.0) * float(an["count_floor_per_node_day"])
        curves, edges = [], []
        for i in range(6):
            x = win[i]
            lx = LNX[s][i, x]
            lo, hi = (np.percentile(lx, [1.0, 99.0]) if len(x) else (np.nan, np.nan))
            edges.append((float(lo), float(hi)))
            if s == "F7":
                zz = z7[i, x]
                zz = zz if len(zz) and np.isfinite(zz).any() else None
                curves.append(fit_cont(lx, y7[i, x], zz, hbin(lx, lo, hi), WIDTH, MIN_N, MARGIN, center=C.centre_curves(cfg),
                                       centring=KC.optional(cfg, ("analysis", "centring")),
                                       centring_ridge=KC.optional(cfg, ("analysis", "centring_ridge"))))
            else:
                curves.append(fit_count(lx, n11[i, x], w11[i, x], WIDTH, MIN_N, MARGIN, floor))
        first = min(int(x[0]) for x in win if len(x))
        o = own_values(s, curves, first, row)
        if s == "F7":
            val = peer_rel(o)
        else:
            fin = np.isfinite(o) & np.isfinite(n11[:, first:row])
            ratio = a1(n11[:, first:row], o, fin)
        par, ku, info = [], [], []
        for i in range(6):
            x = win[i] - first
            if not len(x) or not curves[i].ok:
                par.append(None); ku.append(5.0); info.append(dict(n_win=int(len(x)), max_phi=0.0)); continue
            if s == "F7":
                E = val[i, x]; ok = np.isfinite(E); g = G[win[i]]; b = hbin(x7[i, win[i]], *edges[i])
                rho = K.fit_ar1(E, ok, g)
                sig_, df, _ = K.fit_scale_df(K.innovations(E, ok, g, rho), b)
                p = dict(rho=float(rho), sigma={int(q): float(v_) for q, v_ in sig_.items()}, df=float(df))
                ell = cont_ell(E, b, ok, g, p["rho"], p["sigma"])
            else:
                p = dict(size=float(curves[i].nb_size), floor=floor)
                ell = count_ell(n11[i, win[i]], o[i, x] * ratio[i, x], fin[i, x], p["size"])
            mx = path_max(ell)
            par.append(p); ku.append(max(5.0, a.m * mx)); info.append(dict(n_win=int(len(x)), max_phi=mx))
        M[s] = dict(curves=curves, edges=edges, par=par)
        k[s] = max(ku)
        cal[s] = np.array([q["n_win"] < 2160 for q in info])
        rec["sig"][s] = dict(k=k[s], k_unit=ku, n_win=[q["n_win"] for q in info], max_phi=[q["max_phi"] for q in info],
                             curves=curves, edges=edges, par=par, cal=cal[s].copy())
    refits.append(rec)


g0 = G[0]
r = 0
last_a = None
while True:
    lo_r = int(np.searchsorted(G, g0 + 360 * r)); hi_r = min(int(np.searchsorted(G, g0 + 360 * (r + 1))), end)
    if lo_r >= end:
        break
    if hi_r > lo_r:
        if r > 0 and lo_r != last_a:
            refit(lo_r); last_a = lo_r
        refit_of_row[lo_r:hi_r] = len(refits) - 1
        back = lo_r - 1 if lo_r > 0 else lo_r
        for s in SIGS:
            ell, _ = increments(s, M[s], back, hi_r)
            ell = ell[:, lo_r - back:]
            ELL[s][:, lo_r:hi_r] = ell
            KROW[s][:, lo_r:hi_r] = k[s]
            cap = math.inf if "nocap" in VAR else (k[s] + 5.0) * LN10
            for i in range(6):
                CALROW[s][i, lo_r:hi_r] = cal[s][i]
                g_, s_ = float(Gs[s][i]), bool(inS[s][i])
                ee = ell[i].tolist(); pp = pres[i, lo_r:hi_r].tolist()
                for j in range(hi_r - lo_r):
                    if pp[j]:
                        x = ee[j]
                        if x == x:
                            g_ = min(cap, max(0.0, g_ + x))
                        p = g_ / LN10
                        if s_:
                            if p < k[s] - 1.0:
                                s_ = False
                        elif p >= k[s] and not cal[s][i]:
                            s_ = True
                    PHI[s][i, lo_r + j] = g_ / LN10
                    ST[s][i, lo_r + j] = s_
                Gs[s][i], inS[s][i] = g_, s_
        for i in range(6):
            for row in (lo_r + np.flatnonzero(pres[i, lo_r:hi_r])).tolist():
                sus = bool(ST["F11"][i, row] or ST["F7"][i, row])
                if sus:
                    if open_on[i] < 0:
                        open_on[i] = row
                else:
                    if open_on[i] >= 0:
                        dur = (G[row] - G[open_on[i]]) * 10.0
                        if dur <= 300.0:
                            trusted[i, open_on[i]:row] = pres[i, open_on[i]:row]
                        node_spans.append((i, open_on[i], row, dur))
                        open_on[i] = -1
                    trusted[i, row] = True
    r += 1
print(f"walk done: {len(refits)} refits, {time.time() - t00:.0f} s", flush=True)

# ------------------------------------------------------------------ what the review reads from it
def spans(s, i):
    out, on, prev = [], None, False
    for j in np.flatnonzero(pres[i, :end]).tolist():
        cur = bool(ST[s][i, j])
        if cur and not prev:
            on = j
        elif prev and not cur:
            out.append((on, j)); on = None
        prev = cur
    if on is not None:
        out.append((on, None))
    return out


R = dict(W=a.W, m=a.m, refits=len(refits), variant=sorted(VAR))
R["onsets"] = {}
for s in SIGS:
    R["onsets"][s] = {}
    for grp, days in (("2-3", (2, 3)), ("4-6", (4, 5, 6)), ("7-10", (7, 8, 9, 10))):
        rows_ = [(nodes[i], int(day[on]), float(T[on]), None if off is None else float((G[off] - G[on]) * 10.0), float(KROW[s][i, on]),
                  bool(refit_of_row[on] != refit_of_row[np.flatnonzero(pres[i, :on])[-1]]))
                 for i in range(6) for on, off in spans(s, i) if day[on] in days]
        R["onsets"][s][grp] = dict(n=len(rows_), per_unit={u: sum(1 for q in rows_ if q[0] == u) for u in nodes},
                                   per_day={d: sum(1 for q in rows_ if q[1] == d) for d in days}, rows=sorted(rows_, key=lambda q: q[2]))
    R["onsets"][s]["suspected_s_7_10"] = float(sum((ST[s][i] & pres[i] & np.isin(day, (7, 8, 9, 10))).sum() for i in range(6)) * 10.0)
    R["onsets"][s]["exposure_7_10"] = int((np.isfinite(ELL[s]) & np.isin(day, (7, 8, 9, 10))[None, :]).sum())
    ks = np.array([q["sig"][s]["k"] for q in refits if s in q["sig"]]); kd = np.array([day[q["row"]] for q in refits if s in q["sig"]])
    R["onsets"][s]["k_7_10"] = [float(ks[np.isin(kd, (7, 8, 9, 10))].min()), float(np.median(ks[np.isin(kd, (7, 8, 9, 10))])), float(ks[np.isin(kd, (7, 8, 9, 10))].max())]
R["node_spans"] = dict(n=len(node_spans), mistakes=sum(1 for q in node_spans if q[3] <= 300.0),
                       untrusted={nodes[i]: int((pres[i, :end] & ~trusted[i, :end]).sum()) for i in range(6)})

if a.stop_day >= 11:
    eps = [json.loads(l) for l in open(os.path.join(CONF, "faults/faults.jsonl")) if l.strip()]
    EP = {e["n"]: e for e in eps if e.get("event") == "episode"}
    CENSOR = float(an["real_faults"]["censor_s"])
    R["faults"] = {}
    for n, s in ((1, "F11"), (5, "F11"), (11, "F11"), (14, "F11"), (2, "F7"), (7, "F7"), (12, "F7"), (16, "F7")):
        ep = EP[n]; i = nodes.index(ep["node"]); fs, fe = ep["fault_start"], ep["fault_end"]
        p = pres[i]
        pre = np.flatnonzero((T + 10.0 <= fs) & p)[-1]
        hit = np.flatnonzero((T + 10.0 > fs) & p & (PHI[s][i] >= KROW[s][i]))
        td = float(T[hit[0]] + 10.0 - fs) if len(hit) else None
        # the state machine's own first onset after the fault's start (what an operator would see)
        on_s = [on for on, _ in spans(s, i) if T[on] + 10.0 > fs]
        td_state = float(T[on_s[0]] + 10.0 - fs) if on_s else None
        # restarted at the baseline start: the same increments, G = 0, capped
        b0 = int(np.flatnonzero((T >= ep["baseline_start"]) & p)[0])
        g_ = 0.0; td_r = None
        for j in range(b0, N):
            if not p[j]:
                continue
            x = ELL[s][i, j]
            if j == b0 and s == "F7":
                x = np.nan
            if x == x:
                g_ = min((KROW[s][i, j] + 5.0) * LN10, max(0.0, g_ + x))
            if T[j] + 10.0 > fs and g_ / LN10 >= KROW[s][i, j]:
                td_r = float(T[j] + 10.0 - fs); break
        ie = np.flatnonzero((T < fe) & p)[-1]
        if ST[s][i, ie]:
            later = np.flatnonzero(p & (np.arange(N) > ie) & ~ST[s][i])
            trust = float(T[later[0]] + 10.0 - fe)
        else:
            trust = None
        inw = (T + 10.0 > fs) & (T < fe) & p
        # curve movement, EXPLORE-16's measure: at the fault window's own valid rows, from the curve in force at the
        # onset to each refit up to the first one at or after the fault's end; the largest absolute change
        rows_ = np.flatnonzero(inw & VALID[s][i])
        r0 = int(refit_of_row[np.flatnonzero((T + 10.0 > fs) & p)[0]])
        r1 = next(q for q in range(r0 + 1, len(refits)) if refits[q]["t"] >= fe)

        def pred(q):
            c = refits[q]["sig"][s]["curves"][i]
            return c.predict(x7[i, rows_], z7[i, rows_]) if s == "F7" else np.log(c.predict(x11[i, rows_]))
        base = pred(r0)
        mv_max = max(float(np.nanmax(np.abs(pred(q) - base))) for q in range(r0 + 1, r1 + 1))
        dl = pred(r1) - base
        R["faults"][n] = dict(signal=s, node=ep["node"], k=float(KROW[s][i, np.flatnonzero(inw)[0]]), td=td, td_state=td_state, td_restarted=td_r,
                              phi_at_onset=float(PHI[s][i, pre]), in_S_at_onset=bool(ST[s][i, pre]), trust_s=trust,
                              gain=float(np.nanmean(ELL[s][i][inw]) / LN10), movement_max_d0=mv_max / D0,
                              movement_median_d0=float(np.nanmedian(dl)) / D0, movement_mean_abs_d0=float(np.nanmean(np.abs(dl))) / D0,
                              refits_spanned=r1 - r0)
    # onsets of either signal on any unit inside any of the 22 fault windows, other than the eight claimed ones
    oth = []
    for n, ep in sorted(EP.items()):
        for s in SIGS:
            for i in range(6):
                for on, _ in spans(s, i):
                    if ep["fault_start"] <= T[on] + 10.0 and T[on] < ep["fault_end"]:
                        oth.append((n, ep["fault"], ep["node"], s, nodes[i], float(T[on] + 10.0 - ep["fault_start"])))
    R["onsets_in_fault_windows"] = oth

R["seconds"] = time.time() - t00
R["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
od = os.path.join(OUT, f"rv_c_{a.tag}")
os.makedirs(od, exist_ok=True)
json.dump(R, open(os.path.join(od, "summary.json"), "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
np.savez_compressed(os.path.join(od, "rows.npz"), G=G, day=day, refit_of_row=refit_of_row, trusted=trusted, pres=pres,
                    **{f"{s}_{q}": v_ for s in SIGS for q, v_ in (("ell", ELL[s]), ("phi", PHI[s]), ("S", ST[s]), ("krow", KROW[s]), ("cal", CALROW[s]))})
import pickle
pickle.dump([dict(row=q["row"], t=q["t"], sig={s: dict(k=x["k"], k_unit=x["k_unit"], n_win=x["n_win"], max_phi=x["max_phi"], edges=x["edges"],
                                                       par=x["par"], curves=[c.to_dict() for c in x["curves"]]) for s, x in q["sig"].items()})
             for q in refits], open(os.path.join(od, "refits.pkl"), "wb"))
if a.ramp:
    sig, i, o, e = RAMP
    on = [q for q, _ in spans(sig, i) if o <= q < e]
    was = bool(ST[sig][i, np.flatnonzero(pres[i, :o])[-1]])
    print("RAMP", a.ramp, "suspected at onset" if was else ("detected td_s %.1f" % (T[on[0]] + 10.0 - T[o]) if on else "not detected in 12 h"))
for s in SIGS:
    print(s, {g_: (v_["n"], v_["per_unit"]) for g_, v_ in R["onsets"][s].items() if isinstance(v_, dict)}, "k 7-10", R["onsets"][s]["k_7_10"],
          "suspected 7-10", R["onsets"][s]["suspected_s_7_10"])
if "faults" in R:
    for n, f in R["faults"].items():
        print(n, {q: (round(v_, 3) if isinstance(v_, float) else v_) for q, v_ in f.items()})
    print("onsets inside fault windows:", R["onsets_in_fault_windows"])
print(R["node_spans"], f"{R['seconds']:.0f} s, peak {R['peak_rss_mb']:.0f} MB")
```

### rv_c_cmp.py

```python
#!/usr/bin/env python3
"""REVIEW-14-16: the review's walk (rv_c.py) against the saved rows of an EXPLORE-16 run, row by row."""
import sys, numpy as np
mine = np.load(sys.argv[1] + "/rows.npz"); theirs = np.load(sys.argv[2] + "/rows.npz")
print("grid equal:", np.array_equal(mine["G"], theirs["G"]), len(mine["G"]), "| day equal:", np.array_equal(mine["day"], theirs["day"]))
pres = mine["pres"]; day = mine["day"]
print("trusted equal:", np.array_equal(mine["trusted"], theirs["trusted"]), "| refit row equal:", np.array_equal(mine["refit_of_row"], theirs["refit_row"]))
for s in ("F11", "F7"):
    a, b = mine[s + "_ell"], theirs[s + "_ell"]
    fin_same = np.array_equal(np.isfinite(a), np.isfinite(b))
    f = np.isfinite(a) & np.isfinite(b)
    dphi = np.abs(mine[s + "_phi"] - theirs[s + "_phi"])[pres]
    dk = np.abs(mine[s + "_krow"] - theirs[s + "_krow"])
    dk = dk[np.isfinite(dk)]
    print(f"{s}: evidence rows {int(np.isfinite(a).sum()):,} / {int(np.isfinite(b).sum()):,} (same rows: {fin_same}); max |d ell| {np.abs(a - b)[f].max():.3g}; "
          f"max |d phi| {np.nanmax(dphi):.3g}; max |d k| {dk.max():.3g}; state S equal on every row: {np.array_equal(mine[s + '_S'][pres], theirs[s + '_S'][pres])}; "
          f"calibrating flag equal: {np.array_equal(mine[s + '_cal'][pres][np.isfinite(mine[s + '_krow'][pres])], theirs[s + '_calrow'][pres][np.isfinite(mine[s + '_krow'][pres])])}")
    for d in sorted(set(day.tolist())):
        m = (day == d)
        x = np.abs(mine[s + "_phi"] - theirs[s + "_phi"])[:, m][pres[:, m]]
        if np.nanmax(x) > 1e-6:
            print("   day", d, "max |d phi|", float(np.nanmax(x)))
```

### rv_c_read.py

```python
#!/usr/bin/env python3
"""REVIEW-14-16: further readings of the review's base walk (rv_c_base) and of the interval tables. Reads only."""
import json, math, os, sys, pickle
import numpy as np, pandas as pd
ROOT = "/home/kt/sigphi-experiment"; sys.path.insert(0, ROOT + "/killtest")
CONF = ROOT + "/killtest/results/confirm"
tag = sys.argv[1] if len(sys.argv) > 1 else "rv_c_base"
Z = np.load(tag + "/rows.npz"); G, day, pres, trusted, rr = Z["G"], Z["day"], Z["pres"], Z["trusted"], Z["refit_of_row"]
T = G * 10.0; N = len(G); nodes = ["d01", "d02", "d03", "d04", "d05", "d06"]
refits = pickle.load(open(tag + "/refits.pkl", "rb"))
EP = {e["n"]: e for e in (json.loads(l) for l in open(CONF + "/faults/faults.jsonl") if l.strip()) if e.get("event") == "episode"}
utc = lambda t: pd.Timestamp(t, unit="s").strftime("%d %b %H:%M:%S")


def spans(S, p):
    out, on, prev = [], None, False
    for j in np.flatnonzero(p).tolist():
        c = bool(S[j])
        if c and not prev: on = j
        elif prev and not c: out.append((on, j)); on = None
        prev = c
    if on is not None: out.append((on, None))
    return out


print("== every onset on days 2-10: was it raised by the evidence, or by the threshold falling at a refit?")
for s in ("F11", "F7"):
    phi, S, kr = Z[s + "_phi"], Z[s + "_S"], Z[s + "_krow"]
    for i in range(6):
        for on, off in spans(S[i], pres[i]):
            if day[on] > 10: continue
            prev = np.flatnonzero(pres[i, :on])[-1]
            at_refit = rr[on] != rr[prev]
            by_k = at_refit and phi[i, on] < kr[i, prev]          # would not have crossed the threshold in force one row earlier
            print(f"  {s} {nodes[i]} day {day[on]} {utc(T[on])} k {kr[i, on]:.1f} (k one row earlier {kr[i, prev]:.1f}) phi {phi[i, prev]:.1f} -> {phi[i, on]:.1f} "
                  f"suspected {'open' if off is None else int((G[off] - G[on]) * 10)} s{'  <- first row after a refit' if at_refit else ''}{'; raised by the fall of k' if by_k else ''}")

print("== the eight claimed faults: rows of the fault window on the faulted node, and what became of them")
for n, s in ((1, "F11"), (5, "F11"), (11, "F11"), (14, "F11"), (2, "F7"), (7, "F7"), (12, "F7"), (16, "F7")):
    ep = EP[n]; i = nodes.index(ep["node"])
    w = (T + 10.0 > ep["fault_start"]) & (T < ep["fault_end"]) & pres[i]
    S = Z[s + "_S"][i]; nodeS = Z["F11_S"][i] | Z["F7_S"][i]
    sp = [(on, off) for on, off in spans(S, pres[i]) if off is None or T[off] > ep["fault_start"]]
    sp = [(on, off) for on, off in sp if T[on] < ep["fault_end"]]
    last = np.flatnonzero(pres[i])[-1]
    print(f"  ep {n} {s} {ep['node']}: window rows {int(w.sum())}, in state S {int((w & S).sum())}, trusted (in later windows) {int((w & trusted[i]).sum())}, "
          f"spans of the signal touching the window {len(sp)}: " + ", ".join(f"{T[on] + 10 - ep['fault_start']:.0f}..{(T[off] if off else T[last]) + 10 - ep['fault_start']:.0f} s" for on, off in sp)
          + f"; k at the refits after: {[round(q['sig'][s]['k'], 1) for q in refits if ep['fault_start'] < q['t'] < ep['fault_end'] + 7300]}")

print("== k of the signal, and which unit sets it, days 7-10")
for s in ("F11", "F7"):
    q = [x for x in refits if s in x["sig"] and day[min(x["row"], N - 1)] in (7, 8, 9, 10)]
    by = np.array([int(np.argmax(x["sig"][s]["k_unit"])) for x in q])
    print(" ", s, len(q), "refits; set by", {nodes[i]: int((by == i).sum()) for i in range(6)}, "k min/median/max",
          [round(float(f([x["sig"][s]["k"] for x in q])), 1) for f in (np.min, np.median, np.max)])
print("== per pair-week on days 7-10 (onsets / exposure x 60,480)")
for s, n_on in (("F11", 3), ("F7", 9)):
    ex = int((np.isfinite(Z[s + "_ell"]) & ~Z[s + "_cal"] & np.isin(day, (7, 8, 9, 10))[None, :]).sum())
    print(" ", s, n_on, "/", ex, "=", round(n_on / ex * 60480, 3))
```

### rv_c_read2.py

```python
#!/usr/bin/env python3
"""REVIEW-14-16: readiness and threshold figures of EXPLORE-16 from the review's base walk; one C3 median."""
import json, pickle, statistics as st
import numpy as np
Z = np.load("rv_c_base/rows.npz"); G, day, pres = Z["G"], Z["day"], Z["pres"]
refits = pickle.load(open("rv_c_base/refits.pkl", "rb"))
for s in ("F11", "F7"):
    ev = np.isfinite(Z[s + "_ell"])
    first = [(G[np.flatnonzero(ev[i])[0]] - G[0]) / 360 for i in range(6)]
    alarmable = [(G[np.flatnonzero(pres[i] & ~Z[s + "_cal"][i])[0]] - G[0]) / 360 for i in range(6)]
    print(s, "first evidence h", np.round(first, 2).tolist(), "alarms possible from h", np.round(alarmable, 2).tolist())
    print("   evidence share per day:", {int(d): round(float(ev[:, day == d].sum() / pres[:, day == d].sum()), 3) for d in range(2, 12)})
    for grp, days in (("2-3", (2, 3)), ("4-6", (4, 5, 6)), ("7-10", (7, 8, 9, 10)), ("11", (11,))):
        ks = [q["sig"][s]["k"] for q in refits if s in q["sig"] and day[min(q["row"], len(G) - 1)] in days]
        print(f"   k days {grp}: {min(ks):.1f} / {st.median(ks):.1f} / {max(ks):.1f} ({len(ks)} refits)")
print("refit clock starts", G[0] * 10, "first refit row t", refits[0]["t"], "refits", len(refits))
A = [json.loads(l) for l in open("/home/kt/sigphi-experiment/sigphi/tests/out/explore-16/c3/results.jsonl")]
x = [r["td_s"] for r in A if r["design"] == "frozen" and r["signal"] == "F7" and r["rate"] == 0.5 and r["td_s"] is not None and not r["at_onset"]]
print("C3 F7 0.5 frozen: median td", st.median(x), "s =", st.median(x) / 3600, "h")
```

### rv_c_same.py

```python
#!/usr/bin/env python3
"""REVIEW-14-16: the base walk of the first version of the walk script against the final version's, array by array."""
import numpy as np
a = np.load("rv_c_base/rows.npz"); b = np.load("rv_c_base2/rows.npz")
print("first base walk == base walk of the final script:", all(np.array_equal(a[k], b[k], equal_nan=(a[k].dtype.kind == "f")) for k in a.files))
```

### rv_c_spot.sh

```bash
#!/bin/bash
# REVIEW-14-16: C3 spot checks and the uncapped variant, each a full walk from day 2 with the review's own code
cd /home/kt/sigphi-experiment/sigphi/tests/out/review-14-16
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
ulimit -v 10485760
P=/home/kt/sigphi-experiment/killtest/.venv/bin/python
$P rv_c.py --stop-day 10 --tag ramp_F7_d03_3_0.1 --ramp F7,d03,49660,0.1,3,2 > rv_c_ramp_F7_d03_3_0.1.log 2>&1 &
$P rv_c.py --stop-day 10 --tag ramp_F7_d01_5_0.05 --ramp F7,d01,58025,0.05,5,1 > rv_c_ramp_F7_d01_5_0.05.log 2>&1 &
$P rv_c.py --stop-day 10 --tag ramp_F7_d05_7_0.2 --ramp F7,d05,69479,0.2,7,3 > rv_c_ramp_F7_d05_7_0.2.log 2>&1 &
$P rv_c.py --stop-day 10 --tag ramp_F7_d06_0_0.02 --ramp F7,d06,44115,0.02,0,0 > rv_c_ramp_F7_d06_0_0.02.log 2>&1 &
$P rv_c.py --stop-day 10 --tag ramp_F11_d02_4_0.5 --ramp F11,d02,54141,0.5,4,4 > rv_c_ramp_F11_d02_4_0.5.log 2>&1 &
$P rv_c.py --stop-day 10 --tag ramp_F11_d04_6_0.2 --ramp F11,d04,64967,0.2,6,3 > rv_c_ramp_F11_d04_6_0.2.log 2>&1 &
$P rv_c.py --stop-day 10 --tag ramp_F11_d06_2_0.2 --ramp F11,d06,46547,0.2,2,3 > rv_c_ramp_F11_d06_2_0.2.log 2>&1 &
$P rv_c.py --tag nocap --variant nocap > rv_c_nocap.log 2>&1 &
wait
```

### rv_c_more.sh

```bash
#!/bin/bash
# REVIEW-14-16: two more cells of EXPLORE-16's trade-off table with the review's own walk
cd /home/kt/sigphi-experiment/sigphi/tests/out/review-14-16
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
ulimit -v 10485760
P=/home/kt/sigphi-experiment/killtest/.venv/bin/python
$P rv_c.py --W 8640 --m 1 --tag W8640_m1 > rv_c_W8640_m1.log 2>&1 &
$P rv_c.py --W 25920 --m 1.25 --tag W25920_m1.25 > rv_c_W25920_m1.25.log 2>&1 &
$P rv_c.py --W 8640 --m 3 --tag W8640_m3 > rv_c_W8640_m3.log 2>&1 &
wait
```

### rv_c3_tally.py

```python
#!/usr/bin/env python3
"""REVIEW-14-16: the C3 table tallied again from the per-ramp records (c3/results.jsonl, c3/recount.jsonl)."""
import json, statistics as st
D = "/home/kt/sigphi-experiment/sigphi/tests/out/explore-16/c3/"
A = [json.loads(l) for l in open(D + "results.jsonl")]; B = [json.loads(l) for l in open(D + "recount.jsonl")]
key = lambda r: (r["design"], r["signal"], r["unit"], r["onset"], r["q"])
a = {key(r): r for r in A}; b = {key(r): r for r in B}
same = sum(1 for k_ in b if all(a[k_].get(f) == b[k_].get(f) for f in ("td_s", "base_td_s", "added", "k_end", "at_onset")))
print("records", len(A), len(B), "| null ramps (q < 0)", sum(1 for r in A if r["q"] < 0), "all identical to base:", all(r.get("null_identical") for r in A if r["q"] < 0),
      "| second run equal to the first in td, base td, added, k_end:", same, "of", len(b))
for sig in ("F7", "F11"):
    for rate in (0.02, 0.05, 0.1, 0.2, 0.5):
        cells = []
        for d in ("frozen", "C1_W8640", "C1_W25920"):
            rr = [r for r in A if r["design"] == d and r["signal"] == sig and r["q"] >= 0 and r["rate"] == rate and not r["at_onset"]]
            det = [r for r in rr if r["td_s"] is not None]
            strict = [r for r in det if r["base_td_s"] is None]
            cells.append(f"{d}: {len(det)} of {len(rr)} ({len(strict)}) median {st.median(r['td_s'] for r in det) / 3600:.1f} h" if det else f"{d}: 0 of {len(rr)}")
        print(sig, rate, " | ".join(cells))
```

### rv_scope.py

```python
#!/usr/bin/env python3
"""REVIEW-14-16: the scope shares of EXPLORE-16 from the interval tables (own count), and the judged LINKR units."""
import json, sys
import numpy as np
ROOT = "/home/kt/sigphi-experiment"; sys.path.insert(0, ROOT + "/killtest")
from ktlib import config as KC
from ktlib.analysis.ingest import load_intervals
cfg = KC.load(ROOT + "/killtest/config/confirm.yaml")
tb = lambda s: s.astype(str).str.lower().isin(["true", "1", "1.0"])
tot = {}
for n in cfg["arms"]["dedicated"]["nodes"]:
    df = load_intervals(ROOT + "/killtest/results/confirm/work", n)
    for grp, days in (("7-10", (7, 8, 9, 10)), ("2-10", tuple(range(2, 11)))):
        x = df[df["day"].isin(days)]
        t = tot.setdefault(grp, dict(rows=0, excluded=0, fa=0, fa_tr=0, usable=0))
        t["rows"] += len(x); t["excluded"] += int(tb(x["excluded"]).sum()); t["fa"] += int(tb(x["fa_set"]).sum())
        t["fa_tr"] += int((tb(x["fa_set"]) & tb(x["transient"])).sum()); t["usable"] += int(tb(x["usable"]).sum())
for g, t in tot.items():
    print(g, t, "excluded share %.4f" % (t["excluded"] / t["rows"]), "transient share of fa_set %.4f" % (t["fa_tr"] / t["fa"]))
F = json.load(open(ROOT + "/killtest/results/confirm/work/stages/faults.json"))
for e in F["episodes"]:
    if e["n"] in (1, 4):
        print("ep", e["n"], e["fault"], e["node"], "LINKR units judged:", e["fields"]["LINKR"]["units"])
```
