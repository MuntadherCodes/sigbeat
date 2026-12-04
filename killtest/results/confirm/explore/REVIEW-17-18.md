# REVIEW-17-18: independent review of EXPLORE-17 and EXPLORE-18

**Review only; decides nothing.** Written 2026-12-04 (UTC) by a Claude session that took no part in sessions 1–3, at
the author's request (session 4 of the RD sessions; pattern `REVIEW-14-16.md`). It changes no file other than this
one. Reviewed at `2c45533`.

**What was read.** The plan `PLAN-17-18.md` with its notes §11–§13; `sigphi/tests/x17_rd.py` at the tag `rd-frozen`
in full, `x17_heldout.py` and `x17_r7check.py` in full (`x17_selfcheck.py` was not read); the tables `tables/x17_*`,
`x17r7_*` and `x18_*`; the reports `EXPLORE-17.md` (`007cba3`, `c14394c`, `4b96443`) and `EXPLORE-18.md`
(`2c45533`); the outputs under `sigphi/tests/out/explore-17` and `-18`; `ktlib/analysis/cusum.py` and the parts of
`checks.py`, `stages.py` and `config.py` the script calls; the two `faults.json` stage files for the disk-delay
sizes; `REVIEW-14-16.md` and its walk `rv_c.py`.

**How the numbers were recomputed.** With the review's own scripts (appendix), which import nothing from the `x16`
or `x17` scripts. The frozen library was called for the data assembly (`ArmData`, `part_frame`) and for the
estimators the plan names (`fit_cont`, `fit_count`, `fit_ar1`, `innovations`, `fit_scale_df`). Written here: the
grid, the bins, the peer transform, the A1 adjustment, both increments with R7's clip, the path with the cap, the
alarm and re-arm rule, node suspicion and trust, the window, R1–R6, the excursion bookkeeping, the two records of
R5, the refit clock, the measures, the detection rule and I1–I3. The C1 base is the walk of REVIEW-14-16 (`rv_c.py`),
made general in the archive, the arm and the node count.

**A limit of this independence.** The walk was written after `x17_rd.py` had been read, and where the plan leaves a
choice it takes the readings the reports list. So it tests the code against the plan and those readings; it is not a
second, blind reading of the plan. Section 3.4 varies the readings that could touch a verdict.

**Laptop rules.** `killtest/.venv/bin/python`; `OPENBLAS`, `OMP` and `MKL_NUM_THREADS` at 1; `ulimit -v` 10 GB;
detached jobs with a log file each. One walk on the confirmatory archive took 186 s alone (2.58 GB on the first run,
which builds the grid) and 311–352 s with six running at a time (0.25 GB). One walk on a kill-test arm took 65–72 s
alone (0.67 GB with the grid build) and 90–122 s in the batch (0.18 GB). Outputs are in
`sigphi/tests/out/review-17-18/` (git-ignored). `ktlib/`, the frozen models, the stage files, the configs, the
registered reports, every earlier script and report, and both archives were read only. Nothing was written under
`killtest/results/killtest/`. Nothing touched DigitalOcean or GitHub.

## 1. Result

- **Every headline number recomputed here equals the reported one.** That covers the bar D1–D3 for RD with R7 and
  for RD as first run, the criteria H1–H3 on both arms, the transitions, exposures, suspected times and detection
  times behind them, and I1–I3.
- **The review's own walk gives the same state on every row as the saved runs**, in 21 runs: C1, each of R1–R6
  alone, R7 alone, RD, and RD with R7 at four values of m on the development archive and on both kill-test arms.
- **Both verdicts stand.** The bar is met for RD with R7 at m = 1.25 on the development archive. RD does not carry
  over: on the dedicated arm F7-rel has 9 transitions on days 4–7, a λ_M of 0.800 against 0.616. That outcome holds
  under every reading the review varied (section 3.4).
- **The script does what the plan and its notes say for each of R1–R7**, R7's arithmetic included (section 4).
- **The held-out run used the tagged script.** The review ran the tag's file again with EXPLORE-18's arguments; the
  output is identical in every array (section 5).
- **Nothing was found that was chosen after a result was seen and not disclosed.** R7 was chosen from the
  development results, and §12 and §13 say so. Two consequences of that choice are left for the reader to work out
  (section 6).
- **Five points** are in section 3. None changes a number or a verdict. Two are things the reports leave out: how
  the one onset behind "I2 holds" on the dedicated arm arose (3.1), and four onsets on the fault days that fall
  outside the fault windows (3.2).

## 2. Summary table

"Rows identical" means: the same grid, the same rows with evidence, the same state S, calibrating flag, trusted
flag, excursion start and window membership on every row, the same node suspicions and live excursions, and
increments, φ and k within 7 × 10⁻¹¹.

| Check | Reported | Recomputed here | Match |
| --- | --- | --- | --- |
| **Development.** C1, every change off (the limits of D2) | F11 3 transitions, 150 s; F7-rel 9, 18,200 s (0.925 %) | rows identical to the saved run; 3 and 9; 150 s and 18,200 s | yes |
| RD as first run (without R7), the bar | F11 1, 0.003 %; F7-rel 10, 27,400 s, 1.393 %; T_D 18.2 / 16.0 / 22.7 / 16.9 and 61.3 / 176.1 / 61.8 / 159.9 s; I1–I3 hold, 31 long suspicions | rows identical; the same numbers | yes |
| Each of R1–R6 alone | the table of EXPLORE-17 §1 | rows identical in all six; the same transitions, suspected time, detection times and I1 / I2 / I3 | yes |
| R7 alone on C1 | F7-rel 6, 7,130 s, 0.363 %; T_D 41.3 / 56.1 / 51.8 / 69.9 s; F11's third fault 32.7 s | rows identical; the same | yes |
| **RD with R7, m = 1.25: D1** | F11 18.2, 16.0, 22.7, 16.9 s; F7-rel 21.3, 86.1, 21.8, 89.9 s | the same; φ 0.0 at each start, no signal in S | yes |
| D2, transitions on days 7–10 | F11 1 against 3; F7-rel 7 against 9 (d01 3, d02 1, d04 3) | the same, per unit and per day | yes |
| D2, suspected-time share | 0.003 % (50 s of 197,827 rows); 0.446 % (8,770 s of 196,651 rows) | the same | yes |
| D3 | I1 holds, 24 long node suspicions (16 + 8); I2 holds, no onset on a first row after a refit; I3 1.000 in all eight | the same; 2–430 rows withheld before an onset | yes |
| Measures, days 2–3 and 4–6 | F11 1 and 0; F7-rel 3 (3,990 s, 0.468 %) and 10 (13,180 s, 0.897 %) | the same | yes |
| Development values §13 takes | λ_M 0.044 and 0.308; shares 0.003 % and 0.446 % | 1 / 22.90 = 0.0437; 7 / 22.76 = 0.3076; 0.0025 % and 0.4460 % | yes |
| k in force, median per node, days 7–10 | F11 15.5 / 8.2 / 15.9 / 14.0 / 14.1 / 12.5; F7-rel 15.4 / 8.6 / 5.0 / 14.8 / 11.3 / 5.0 | the same, and for days 2–3, 4–6 and 11 | yes |
| Node suspicions | 33 closed, 9 within 300 s; rows never trusted 2,000 / 369 / 250 / 1,476 / 0 / 0 | the same | yes |
| Suspicions on days 2–10 and their sizes | F7-rel 20, of them 5 below Δ0 and 9 at design size (3 on days 7–10); F11 2 | the same list; every size equal to three decimals | yes |
| Time to trust, the eight claimed faults | 76 / 95 / 100 / 86 s and 70 / 95 / 21 / 19 s | the same | yes |
| R7's arithmetic | 469,683 rows; 263,172 with d above 3; 14,136 with d of 6 or more; largest increment 4.5 nats; d 0.33–7.34 | own increment function: the same rows and counts, within 6 × 10⁻¹⁴ nats | yes |
| R3 floors | two, both on day 2 on d01 | the same two | yes |
| Trade-off, m = 1, 1.5, 2 | the table of R1.8 | rows identical in all three; the same | yes |
| **Held-out, dedicated arm: H1** | F11 35.0, 31.1, 26.8, 13.6 s; F7-rel 172.8 s | the same | yes |
| H2, λ_M on days 4–7 | F11 0.087 (1 over 11.45); F7-rel 0.800 (9 over 11.25; d01 6, d02 2, d03 1) | 1 / 98,915 rows; 9 / 97,161 rows; the same | yes |
| H2, suspected-time share | 0.016 % (160 s); 0.270 % (2,620 s) | the same | yes |
| H3 | I1 holds, 15 long (10 + 5); I2 holds, one onset on a first row after a refit; I3 0.982 / 0.991 / 1.010 / 1.000, not applied to episode 7 | the same (3.1 and 3.2 say what the one onset and the fifth suspicion are) | yes |
| Episode 7 | suspicion 210 s; k 20.0 to 43.9; replay peak 35.1 φ against 25.0 live; 31 faulted rows back in the windows | 20.05 to 43.93; 35.15 and 25.05; 31 of 31 | yes |
| Days 2–3; k per node; node suspicions | F11 3, F7-rel 2; 21 closed, 6 short; rows never trusted 591 / 211 / 1,177 | the same | yes |
| Suspicions on days 2–7 and sizes | 15; F7-rel's nine: seven at 0.44–0.87 Δ0, two at 1.12 and 1.38 Δ0, none at design size | the same | yes |
| d on days 4–7 | medians 1.77 / 2.12 / 2.11; above 3 on 0.0 / 2.1 / 3.2 % of rows | the same | yes |
| **Shared arm** | H1: 193.9, 35.0, 48.3, 42.8 s and 276.2 s; H2: F11 0; F7-rel 32, 2.822, 5.948 % (58,280 s); H3 holds, 49 long | the same; n01 28 of 32, 49,020 s, 15.0 % of its exposure | yes |
| Trade-off on both arms | the table of EXPLORE-18 §3 | rows identical in all six runs; the same | yes |
| The frozen replication | pass on both arms | run again with the tagged script: pass, the same registered numbers | yes (not written again; section 7) |
| The disk-delay sizes of §12's disclosure | 5.9–6.2 Δ0; 2.0 and 3.4 Δ0 | `faults.json`, `shift_D0`: 5.87, 6.04, 6.13, 6.22; 1.995 (dedicated), 3.398 (shared) | yes |
| Committed tables | — | all ten `tables/x17*` and `x18*` files are byte for byte the files under `sigphi/tests/out/` | yes |

## 3. Findings

None of these changes a number in the summary table, the bar or the verdict.

### 3.1 `EXPLORE-18.md`, H3: the one onset behind "I2 holds" comes from the end of calibration

The report says "one onset falls on a first row after a refit, and φ rose on it". That is true. What it leaves out
is that φ had stood above k for two hours before that row.

| refit (UTC, 3 October) | d03, F7-rel | window rows | k in force | φ over the hour |
| --- | --- | --- | --- | --- |
| 01:16:10 | calibrating | 1,381 | 9.77 | 0.0 to 14.77 |
| 02:16:10 | calibrating; R3 sets a floor of 15.77 (φ 14.77, the rule's k 9.77) | 1,741 | 15.77 | 15.55 to 20.77, the cap |
| 03:16:10 | calibrating; floor held | 2,101 | 15.77 | 20.77 to 19.01 |
| 04:16:10 | alarms possible from here (2,461 rows) | 2,461 | 15.77 | first row 19.03: onset |

- A calibrating unit cannot alarm, so φ rose through the floor and sat at the cap. §11 point 9 sets the floor once
  and does not let it follow the path, so k stayed at 15.77 while φ was 19.0. At 04:16:10 the window passed 2,160
  rows and the first row became an onset.
- On that row φ went from 19.013 to 19.032. I2 as written asks only that φ rose, so it holds, by 0.02 φ. Had the row
  added nothing or a small negative increment, the same onset would have counted against I2.
- The code follows R3, §11 point 9 and the report's item 6 ("calibrating or not") exactly. The case is one neither
  the plan nor the notes foresaw: R3's floor and the calibrating flag together.
- It does not touch H2 (the onset is on day 2). The suspicion itself is real by the report's own measure: 1,800 s
  at +1.40 Δ0, at design size (§1.2, first row). Only its onset time is set by the refit clock.
- Under a stricter reading of I2 (φ crossed k on that row) I2 would fail on the dedicated arm, and H3 with it. The
  verdict is "does not carry over" either way.
- It is the only onset of this kind in the runs checked: none on the shared arm, none on the development archive
  with or without R7.

### 3.2 Four onsets on the fault days fall outside the fault windows and are in neither report

Both reports say that no other unit had an onset inside any fault window. That is true as worded. The suspicion
tables stop at the last healthy day and the fault-day tables list the faulted node inside its window, so an onset
on a fault day outside the windows appears nowhere.

| archive | signal | unit | onset (UTC) | suspected | k | where |
| --- | --- | --- | --- | --- | --- | --- |
| kill-test, dedicated, day 8 | F11 | d03 | 9 Oct 15:57:00 | 640 s | 11.8 | 9 min 14 s after the end of episode 8 (network loss on d02, 30 %), 4 min after its recovery ended; 13 min before episode 9's baseline |
| development, day 11 | F11 | d03 | 27 Oct 10:59:10 | 80 s | 12.1 | between episodes 4 and 5 |
| development, day 11 | F11 | d01 | 27 Oct 13:40:50 | 40 s | 9.9 | between episodes 8 and 9 |
| development, day 11 | F11 | d06 | 27 Oct 16:45:50 | 70 s | 10.4 | in the first interval of episode 14's baseline, 293 s before the fault on d02 |

- The first is the fifth of the "5 long node suspicions on day 8" in EXPLORE-18 §1.4. The other four are the network
  faults; episode 7's suspicion was short. A reader would take the five for the five claimed faults.
- No criterion counts transitions on a fault day, so D2, H2 and the verdicts are untouched.
- It bears on one sentence of EXPLORE-18 §5: "F11 carries over on the dedicated arm. One short transition in four
  days". On day 8 F11 also had a 640 s suspicion on a node with no fault. Its size was not computed here.
- The shared arm has no such onset on day 8.

### 3.3 H2's limits for F7-rel were moved by the revision, and no document says so in one place

§4 sets each limit as the larger of a floor and twice RD's development value. R7 changed the development values, so
it changed the limits the held-out check is read against:

| | development λ_M, days 7–10 | H2 limit | development share | H2 limit |
| --- | --- | --- | --- | --- |
| RD as first run (EXPLORE-17 §6) | 0.439 | 0.878 | 1.393 % | 2.786 % |
| RD with R7 (§13) | 0.308 | 0.616 | 0.446 % | 0.892 % |
| held-out, dedicated arm, RD with R7 | 0.800 | | 0.270 % | |

- §13 states the limits in force, correctly, and they are the ones the plan's text gives for the frozen design.
- The held-out λ_M of 0.800 lies between the two limits. That is not a like-for-like statement: RD without R7 was
  never run on the kill-test archive, and the review did not run it either (section 7).
- The direction matters for section 6. The revision made the held-out criterion stricter. A design choice made
  after the development results did not make H2 easier to pass.

### 3.4 The verdicts under the readings a reviewer might dispute (for information)

EXPLORE-17 and -18 name the readings where a reviewer may disagree. The review varied the ones that could move a
criterion. The runs on the kill-test archive below are checks of the reported verdict. They are not results of the
plan, and nothing should be chosen from them.

| reading | development: F7-rel on days 7–10 | dedicated arm: F7-rel on days 4–7 | outcome |
| --- | --- | --- | --- |
| as run | 7; 0.308; 0.446 % | 9; 0.800 against 0.616; 0.270 % | bar met; H2 not met |
| node-day as a calendar day of a node (§10 point 6, the reading not taken) | 7 / 24 = 0.292, so a limit of 0.583 | 9 / 12 = 0.750 | the same |
| suspected time over rows with evidence only (the numerator as run also counts rows in S without evidence) | 0.445 % | 0.268 % | the same |
| R5 (a): a withheld row counts only up to the excursion's last row before the closing zero row | identical: 7; 0.446 %; the same eight T_D | identical: 9; 0.270 %; 172.8 s | the same |
| the design's analysis settings taken from `killtest.yaml` (no per-unit centring) in place of `confirm.yaml` (item 2 of EXPLORE-17) | — | 8; 0.711 against 0.616; 0.265 %; T_D unchanged | the same |
| H1's disk-delay limit at 600 s in place of 300 s (§11 point 11) | — | 172.8 s | the same |
| I3 applied to episode 7 (§11 point 12 exempts it) | — | ratio 2.19: I3 would fail | one more failing condition |
| I2 as "φ crossed k on that row" (3.1) | holds | fails | one more failing condition |

- On the shared arm with `killtest.yaml`'s settings F7-rel still has 32 transitions (5.946 %), and its disk-delay
  fault is found at 286.2 s in place of 276.2 s.
- F11's numbers do not move in any of these.
- The exemption of episode 7 from I3 was fixed on 3 December at 22:36 UTC (§11, `d872c4d`), before any script
  existed. It was not made after the result.

### 3.5 The count condition of the bar is met through R7, not through R1–R6

F7-rel's transitions on days 7–10: C1 9; R7 alone on C1 6; RD 10; RD with R7 7. D2's limit is C1's 9, a number the
plan fixed before R7 existed. With the same increment on both sides, RD has one transition more than C1 (7 against
6). The four numbers are in the table of EXPLORE-17 R1.3, and the bar is met as written. R1.10's reading ("R7 does
what the note's reason says") does not put it this way.

## 4. Did the script do what the plan says?

**Yes, for each of R1–R7.** Each was checked in the code of `x17_rd.py` at the tag and by a run of the review's own
walk with that change alone, which is identical on every row to the saved run of the same arguments.

| | The plan and its notes | In the script | Own walk, change alone |
| --- | --- | --- | --- |
| R1 | k_u = max(5, m × M_u), no maximum over units | `refit`: the unit's own `k_unit` when R1 is on, the maximum otherwise | identical |
| R2 | withheld from the excursion's first row (§10 points 1 and 2 as proposed): withdrawn at the onset, returned if the suspicion closes within 300 s; the earliest start among the signals in S | `advance`: at each suspected row the earliest `xstart` of the signals in S; trust withdrawn back to it, the earlier trust saved and restored for a short suspicion. Done at the end of each hour's paths, which is the same thing because refits fall on hour boundaries | identical |
| R3 | no k below φ + 1 for an armed unit; the floor set once (§11 point 9), dropped on an alarm or at a refit where φ is below the rule's k; with R1 off it lifts that unit alone (§10 point 5) | `refit`: drop, then set, then k = max(rule, floor); dropped in `advance` when the unit alarms. Applied to calibrating units too (3.1) | identical |
| R4 | re-arm when φ < 0.75 k; the cap stays (k + 5) ln 10 | `run_path` with the re-arm level as an argument | identical |
| R5 | the largest peak among closed excursions without a withheld row, over (a) the in-sample replay and (b) the live record of 7 days (§10 points 3 and 4) | `replay_closed_peak`: runs of positive G that end inside the window, clean when no withheld row lies between the starting and the closing zero row. `live_record_peak`: live, capped φ; closed within 60,480 intervals of the refit; no row withheld at the refit. The replay is uncapped, as C1's was | identical |
| R6 | F7-rel 8,640 rows, F11 25,920 | `Wd` per signal | identical |
| R7 | F7-rel only: design shift 2 Δ0; clip 3 where d ≤ 3, d/2 + 4.5/d above | `cont_increments_r7`: `model.delta0` holds 2 Δ0; the clip per row from the row's d; two-sided. With the switch off the loop calls `cusum.cont_increments` itself | identical (R7 alone on C1, and in RD) |

**R7's arithmetic.**

- By hand: with c = d/2 + 4.5/d a row at the clip adds d (c − d/2) = 4.5 nats. At d = 3 the two branches meet
  (c = 3). Under a clip of 3 the largest increment is d (3 − d/2), which is at most 4.5 and is zero or negative from
  d = 6. So §12's three statements hold.
- By recomputation: the review's increment function, written from §12 and sharing nothing with the script's or with
  `x17_r7check.py`, gives the saved increments on all 469,683 rows with evidence of the development run (263,172 of
  them with d above 3) within 6 × 10⁻¹⁴ nats. The same holds on both kill-test arms (152,307 and 154,539 rows;
  8,736 and 0 with d above 3).
- The two readings the report names stand. The clip is two-sided, as the registered one is, and §13's check 1 says
  so in the author's words. d follows the row's load bin because σ_u does.
- The threshold rule sees R7 as well: the in-sample replay uses the same increment. That follows from "M_u from the
  replay of the curve window" and is stated in R1.2.

**The rest of the loop.**

- The measures are §2's with §11 point 6: transitions by the day of the onset; exposure as rows with evidence where
  an alarm is possible; a node-day of 8,640 such rows.
- Detection is §11 points 8 and 11: the first row in state S after the fault's start, no time if the signal is in S
  on the last row before it, censored at 900 s and 300 s.
- I1 is checked from a per-row record of the last refit whose window held the row and a per-excursion record of the
  last refit that counted it. The review kept the same two records in its own walk; they are equal.
- I3 takes the faulted unit's own k at the first refit after the claimed signal's re-arm.
- The twelve readings under "How the plan was carried out" in EXPLORE-17 and the six in EXPLORE-18 describe the code
  correctly. None contradicts the plan or a note.
- `x17_heldout.py` reads H1–H3 from the frozen script's summaries with the limits of §4 and §13. Its numbers equal
  the review's, which come from the review's own rows.

**The change of the script between its commits.** `28ab0bc` to `007cba3`: one line of the report stage, as
disclosed. `007cba3` to `c160f45`: the R7 switch, the per-row d, the `replicate-saved` stage and report layout;
nothing else in the loop. `c160f45`, `c14394c`, the tag and the working tree hold the same blob (`e32ed2c`).

## 5. Did the held-out run use the tagged script?

**Yes, as far as files can show.**

- `git rev-parse rd-frozen:sigphi/tests/x17_rd.py` is `e32ed2c`, the blob in the working tree and at `2e41633` and
  `2c45533`. Its SHA-256 begins `ed64d357`, as EXPLORE-18 says.
- The review ran that file again with EXPLORE-18's command on both arms at m = 1.25, into its own folder. Every
  array of `rows.npz` is identical to the saved run's, and `summary.json` is identical but for run time and memory.
- The frozen replication, run again the same way, passes on both arms with the same registered numbers.
- The saved runs' times fit the record: the reader was committed at 00:12:02, the replications ended at 00:12:17,
  the two runs at m = 1.25 at 00:13:30 and 00:13:35, and the other six between 00:15:16 and 00:15:27 (82–93 s each,
  so started about 20 s after m = 1.25 was done).
- The grid caches of session 3 are byte for byte those of session 2.
- The output folders hold one run per arm and m. No folder holds a run of RD on the kill-test tables from before
  the tag. A run is deterministic, so the files cannot show that it was made once; nothing points to a second.

## 6. Was anything chosen after the results were seen?

**Each plan text and each script was committed before the output that depends on it.** REVIEW-14-16 §3.6 asked for
this; git now shows it.

| Committed | Time (UTC) | First output that depends on it |
| --- | --- | --- |
| Plan, `4a3c8fa`; §11, `d872c4d` | 3 Dec 22:25; 22:36 | the grid, 22:45; the replications, 22:47–22:48 (before the script's commit, as §11 point 14 orders) |
| `x17_rd.py`, `28ab0bc` | 22:51:32 | the first runs (C1 and R1–R6 alone) started at 22:51:33; RD at 22:58; m = 1, 1.5, 2 at 23:08 |
| §12, `1f4f383` | 23:33 | the replication with R7 off, 23:34–23:38 |
| `x17_rd.py` with R7, `c160f45` | 23:39:05 | R7 alone on C1 started at 23:39:06; RD with R7 at 23:41; the other m at 23:44 |
| §13, `a9a5901`; `x17_r7check.py`, `d844a6d` | 4 Dec 00:01:16; 00:01:57 | check 1, 00:02:01; the two-day crash test, 00:02:15 |
| the dated line, `bac3ae1`; `967127e` | 00:06:48 | the full crash test, 00:06:48–00:07:51 |
| the tag, `4b96443` | 00:08:15 | — |
| `x17_heldout.py`, `2e41633` | 00:12:02 | the replications, 00:12:07–00:12:17; RD on the kill-test tables from 00:12:43 |

**The fixed values in the script are the plan's.** m = 1.25 (and 1, 1.5, 2 for the trade-off); k at least 5; 300 s;
the cap k + 5; the hourly refit; 2,160 calibrating rows; a = 5; 0.75; 60,480 intervals; 8,640 and 25,920 rows; 60 s
and 600 s; the limits of §13 in the reader, with the unrounded ones beside them (0.6152 and 0.8919 %; the same
outcome).

**What was chosen or changed after a first look. All of it is disclosed.**

| Where | What | Check |
| --- | --- | --- |
| PLAN §12 | R7, chosen from EXPLORE-17's results | below |
| EXPLORE-17, deviations | one header line of the report stage edited after the runs | the diff is that line; no number depends on it |
| EXPLORE-17 R1.2 | the first commit of §12 carried the wrong date and was amended | `1f4f383` has an author time of 23:33:23 and a commit time of 23:33:28 |
| PLAN §13, dated line | check 2 on the whole archive in place of the first two days | the author's words are in the plan; `967127e` precedes the run; the output is a development-archive run on three nodes and was not opened here |
| EXPLORE-18, second note | the two replications were started at once | their logs end in the same second; nothing depends on it |

**Revision 1. Do §12 and §13 disclose it fully?** They disclose what was chosen, when, and from what.

- §12 gives the reason with its source (22 of 27 suspicions below Δ0; the review counts the same 22, at
  0.22–0.87 Δ0). It says R7 came after `EXPLORE-17.md` and before any script change. The commit order confirms that.
- §12 says what the author knew of the fault sizes on both archives and how 2 Δ0 relates to them. The numbers are
  the stage files'.
- The expectations for R7 were written before its run and are reported one by one, three of them as not held.
- The Revision 1 section of EXPLORE-17 says in its header that the numbers are not evidence for RD because R7 was
  chosen on this archive, and R1.10 says the archive can no longer test R7.
- §13 records the freeze, the development values, the limits and the unused second revision. The values equal the
  recomputed ones.
- Nothing in the output folders suggests that another candidate revision was computed before R7 was chosen. No run
  lies between the first report (23:13) and the replication with R7 off (23:34).
- The clip's constants were not tuned: 3 is the registered clip and 4.5 is half its square.

Two consequences are not spelled out, and a reader of the paper would want both:

1. **The held-out H1 for disk delay is not blind to R7's size.** The design shift was set "no larger than the
   smallest" known fault size, and the smallest is the kill-test dedicated arm's (1.995 Δ0 against a design shift of
   2 Δ0). §12 states the fact. It does not say that the held-out archive's fault size therefore entered the design.
   The held-out check of H2 is not affected by this.
2. **H2's limits moved with the revision** (3.3). The move was against RD.

## 7. The bar and the criteria, recomputed

**The bar (PLAN §3 item 5), RD with R7 at m = 1.25, development archive: met.**

| condition | F11 | F7-rel |
| --- | --- | --- |
| D1. Network faults within 60 s, disk-delay faults within 600 s | 18.2, 16.0, 22.7, 16.9 s: met | 21.3, 86.1, 21.8, 89.9 s: met |
| D2. Transitions on days 7–10 at most C1's | 1 against 3: met | 7 against 9: met |
| D2. Suspected-time share at most 1 % | 0.003 %: met | 0.446 %: met |
| D3. I1–I3 | I1 holds (24 long node suspicions, no row in a later window or record); I2 holds (no onset on a first row after a refit); I3 holds (1.000 in all eight, all long) | |

For RD as first run the bar is not met, as reported: F7-rel 10 against 9 and 1.393 % against 1 %.

**The criteria (PLAN §4), frozen RD at m = 1.25, kill-test archive.**

| condition | dedicated: F11 | dedicated: F7-rel | shared: F11 | shared: F7-rel |
| --- | --- | --- | --- | --- |
| H1 | 35.0, 31.1, 26.8, 13.6 s: met | 172.8 s: met | 193.9, 35.0, 48.3, 42.8 s: **not met** | 276.2 s: met |
| H2, λ_M on days 4–7 | 0.087 against 0.25: met | 0.800 against 0.616: **not met** | 0.000: met | 2.822 against 0.616: **not met** |
| H2, share | 0.016 % against 0.5 %: met | 0.270 % against 0.892 %: met | 0.000 %: met | 5.948 % against 0.892 %: **not met** |
| H3 | I1 holds (15 long); I2 holds by the letter (3.1); I3 holds in the four network faults, not applied to episode 7 | | I1 holds (49 long); I2 holds (none on a first row); I3 1.000 in all five | |

**RD does not carry over.** The dedicated arm decides, and H2 fails there for F7-rel's λ_M. Frozen stays primary, as
PLAN §4 says.

## 8. What the review did not do

- **The kill test's registered record.** The frozen replication was run again with the tagged script, not written
  again. `verdict.json`'s alarm counts were not opened by the review; of `faults.json` only the disk-delay sizes and
  times were read.
- **RD without R7 on the kill-test archive** was not run. It is no part of the plan, and it would be a second design
  on the held-out data.
- **Not recomputed:** the frozen curves' trade-off over k (quoted in EXPLORE-17 from EXPLORE-16); the step labels of
  the suspicion tables; F11's sizes against μ0′; times to trust outside the claimed faults; the size of the day-8
  suspicion of 3.2.
- **Not run:** `x17_selfcheck.py` and `x17_r7check.py` (the review's own arithmetic covers what they check). The
  three-node crash test's output was not opened.
- **The readings** were adopted, not derived a second time (see the limit stated at the top).
- **Not written.** No entry was added to `results/confirm/LOG.md` or `sigphi/LOG.md`, because this session's
  instruction is to change no other file. The author may want one, as for REVIEW-14-16.

## Appendix: the review's scripts, as run

All under `sigphi/tests/out/review-17-18/` (git-ignored), with their logs and outputs beside them (`rv_<tag>.log`,
`rv_<tag>/summary.json`, `rows.npz`, `refits.pkl`, `rv_read.log`, `tagged/`).

| Script | What it gives | Run |
| --- | --- | --- |
| `rv_rd.py` | the review's own walk: C1 with R1–R7 as arguments, the measures, the detection rule, I1–I3, the suspicion sizes | 25 runs, listed in `rv_all.sh` |
| `rv_run.sh` | one walk under the laptop rules | called by `rv_all.sh` |
| `rv_all.sh` | every walk, six at a time | as is |
| `rv_cmp.py` | one review walk against a saved run of `x17_rd.py`, row by row | called by `rv_read.py` |
| `rv_read.py` | all 21 comparisons, the numbers beside the saved summaries, the tagged script's re-run, the first version against the final | as is |
| `rv_tagged.sh` | the tag's `x17_rd.py` run again on both kill-test arms: the frozen replication and RD with R7 at m = 1.25 | as is |

- `rv_rd.py` was extended once after its first three walks (the suspicion sizes and the count of rows with d above
  3). The three walks were run again with the final version and are identical in every saved array; the first
  version is kept as `rv_rd_v1.py`.
- `rv_cmp.py` was corrected once: it compared the live excursions' peaks after rounding to nine decimals, which
  flagged one run where a peak lay on a rounding boundary. It now uses a tolerance of 10⁻⁹.
- `rv_all.sh` lists one walk that was not run (`kt_ded_noR7`: RD without R7 on the kill-test dedicated arm). It was
  put on the list by mistake and taken off through `rv_run.sh` before it started; no output of it exists.
- The four runs with `--variant` are the readings of section 3.4. The inline reads behind 3.1, 3.2 and two
  sentences of the summary table (the fault-day onsets, the path of d03 on day 2, n01's share) were made in the
  shell from the saved `rows.npz` of the review's walks.

### rv_rd.py

```python
#!/usr/bin/env python3
"""REVIEW-17-18: the review's own walk-forward replay of RD, written from PLAN-17-18 §1 (R1-R6), §11 (the readings),
§12 (R7) and the readings EXPLORE-17 lists. Reads only. It imports nothing from sigphi/tests/x16_*.py or x17_*.py.
The C1 base (grid, window, bins, peer transform, A1, increments, path, trust) is the review of EXPLORE-14 to -16's
own walk (rv_c.py), made general in the archive, the arm and the node count; R1-R7, the excursion bookkeeping, the
measures, the detection rule and I1-I3 are written here.

From ktlib: the data assembly (ArmData, part_frame) and the estimators the plan names (curves.fit_cont, fit_count;
cusum.fit_ar1, innovations, fit_scale_df).

    rv_rd.py --archive confirm|killtest --arm dedicated|shared --peer-min 3|2 --changes RD|C1|R1,R2.. [--r7] --m 1.25
             [--variant ktcfg,strictlast,calday] --tag <name>
"""
import argparse, json, math, os, pickle, sys, time, resource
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
OUT = os.path.join(ROOT, "sigphi/tests/out/review-17-18")
ARCH = {"confirm": dict(work="killtest/results/confirm/work", config="killtest/config/confirm.yaml",
                        faults="killtest/results/confirm/faults/faults.jsonl", days=list(range(2, 12)),
                        groups={"2-3": [2, 3], "4-6": [4, 5, 6], "7-10": [7, 8, 9, 10]}, judged="7-10", fault_day=11),
        "killtest": dict(work="killtest/results/killtest/work", config="killtest/config/killtest.yaml",
                         faults="killtest/results/killtest/faults/faults.jsonl", days=list(range(2, 9)),
                         groups={"2-3": [2, 3], "4-7": [4, 5, 6, 7]}, judged="4-7", fault_day=8)}
ap = argparse.ArgumentParser()
ap.add_argument("--archive", default="confirm")
ap.add_argument("--arm", default="dedicated")
ap.add_argument("--peer-min", type=int, default=3)
ap.add_argument("--changes", default="RD")
ap.add_argument("--r7", action="store_true")
ap.add_argument("--m", type=float, default=1.25)
ap.add_argument("--variant", default="")             # readings the review varies (information only), comma separated
ap.add_argument("--tag", required=True)
a = ap.parse_args()
VAR = set(x for x in a.variant.split(",") if x)
RCH = set() if a.changes.upper() in ("C1", "") else ({"R1", "R2", "R3", "R4", "R5", "R6"} if a.changes.upper() == "RD"
                                                     else set(a.changes.upper().split(",")))
P = ARCH[a.archive]
t00 = time.time()

cfg_design = KC.load(os.path.join(ROOT, "killtest/config/confirm.yaml"))     # the design's analysis settings (PLAN §4)
cfg_arch = KC.load(os.path.join(ROOT, P["config"]))                          # loads the tables; the censor
cfg = cfg_arch if "ktcfg" in VAR else cfg_design                             # variant: the archive's own settings in the fits
an = cfg["analysis"]
D0 = math.log(1 / (1 - float(cfg_design["analysis"]["design_loss"])))
assert abs(D0 - math.log(1 / (1 - float(cfg_arch["analysis"]["design_loss"])))) < 1e-15
CLIP = float(an["huber_c"]); R0 = float(an["count_design_ratio"]); MU_MIN = float(an.get("count_llr_min_mu", 0.1))
WIDTH, MIN_N, MARGIN = an["bin_width_lnx"], an["min_intervals_per_curve_bin"], an["range_margin_frac"]
NB = 11
PEER_MIN = a.peer_min
DELTA7 = 2.0 * D0 if a.r7 else D0                                            # R7: F7-rel's design shift
WIN = {"F7": 8640, "F11": 25920 if "R6" in RCH else 8640}                    # R6
CENSOR = float(cfg_arch["analysis"]["real_faults"]["censor_s"])

# ------------------------------------------------------------------ the archive on one grid (own assembly)
cache = os.path.join(OUT, f"rv_grid_{a.archive}_{a.arm}.npz")
if os.path.exists(cache):
    Z = np.load(cache, allow_pickle=True)
    G, day, nodes = Z["G"], Z["day"], list(Z["nodes"])
    pres, v7, x7, y7, z7, v11, x11, n11, w11 = (Z[k] for k in ("pres", "v7", "x7", "y7", "z7", "v11", "x11", "n11", "w11"))
else:
    ad = C.ArmData(os.path.join(ROOT, P["work"]), cfg_arch, a.arm, days=P["days"])
    nodes = sorted(ad.iv)
    fr = {}
    for fid, vname in (("F7", "peer"), ("F11", "primary")):
        v = next(x for x in FD.registry()[fid] if x.name == vname)
        F = C.part_frame(ad, v, v.parts[0], None)
        fr[fid] = F[F["fa_set"]]
    G = np.unique(np.concatenate([fr["F7"]["g"].to_numpy(float), fr["F11"]["g"].to_numpy(float)]))
    pos = pd.Series(np.arange(len(G)), index=G)

    def lay(fid, col, fill=np.nan, dtype=float):
        out = np.full((len(nodes), len(G)), fill, dtype)
        for i, u in enumerate(nodes):
            X = fr[fid][fr[fid]["unit"] == u]
            out[i, pos.loc[X["g"].to_numpy(float)].to_numpy()] = X[col].to_numpy(dtype)
        return out
    pres = lay("F7", "fa_set", False, bool)
    assert np.array_equal(pres, lay("F11", "fa_set", False, bool))
    day = np.max(lay("F7", "day", -1, float), axis=0).astype(int)
    v7, x7, y7, z7 = lay("F7", "valid", False, bool), lay("F7", "lnx"), lay("F7", "y"), lay("F7", "z")
    v11, x11, n11, w11 = lay("F11", "valid", False, bool), lay("F11", "lnx"), lay("F11", "n"), lay("F11", "w")
    np.savez_compressed(cache, G=G, day=day, nodes=np.array(nodes), pres=pres, v7=v7, x7=x7, y7=y7, z7=z7, v11=v11, x11=x11, n11=n11, w11=w11)
NN = len(nodes); N = len(G); T = G * 10.0
print(f"{a.tag}: {a.archive}/{a.arm} nodes {nodes}, grid {N:,} rows, days {sorted(set(day.tolist()))}, changes {sorted(RCH)}, R7 {a.r7}, "
      f"m {a.m}, peer minimum {PEER_MIN}, windows {WIN}, variants {sorted(VAR)}", flush=True)


# ------------------------------------------------------------------ own arithmetic
def hbin(x, lo, hi):
    if not (np.isfinite(lo) and np.isfinite(hi)) or hi <= lo:
        return np.zeros(np.shape(x), int)
    b = np.floor((np.where(np.isfinite(x), x, lo) - lo) / (hi - lo) * NB)
    return np.clip(b, 0, NB - 1).astype(int)


def peer_rel(r):
    out = np.full(r.shape, np.nan)
    for i in range(NN):
        o = np.delete(r, i, axis=0)
        c = np.isfinite(o).sum(axis=0)
        with np.errstate(invalid="ignore"):
            out[i] = np.where(c >= PEER_MIN, r[i] - np.nansum(o, axis=0) / np.maximum(c, 1), np.nan)
    return out


def a1(n, mu, fin):
    out = np.ones(n.shape)
    for i in range(NN):
        f = np.delete(fin, i, axis=0)
        c = f.sum(axis=0)
        sn = np.where(f, np.delete(n, i, axis=0), 0.0).sum(axis=0)
        sm = np.where(f, np.delete(mu, i, axis=0), 0.0).sum(axis=0)
        out[i] = np.maximum(1.0, np.where(c >= PEER_MIN, (sn + 5.0) / (sm + 5.0), 1.0))
    return out


def count_ell(n, mu, ok, size):
    mu = np.maximum(mu, MU_MIN)
    with np.errstate(invalid="ignore", divide="ignore"):
        if math.isinf(size):
            e = n * math.log(R0) - mu * (R0 - 1.0)
        else:
            e = n * np.log(R0 * (size + mu) / (size + R0 * mu)) + size * np.log((size + mu) / (size + R0 * mu))
    return np.where(ok & np.isfinite(e), e, np.nan)


def cont_ell(e, bins, ok, g, rho, sigma):
    """F7-rel's increment. R7 off: d (clip(u / s, +-3) - d / 2) with d = (1 - rho) D0 / s. R7 on (PLAN §12): the design
    shift is 2 D0; the clip is 3 where d <= 3 and d / 2 + 4.5 / d above it, on both sides. Returns (ell, d)."""
    known = sorted(sigma)
    if not known:
        return np.full(len(e), np.nan), np.full(len(e), np.nan)
    sv = np.array([sigma[min(known, key=lambda q: (abs(q - b), q))] for b in range(NB)])
    ok = ok & np.isfinite(e)
    u = np.full(len(e), np.nan)
    if len(e) > 1:
        pr = ok[1:] & ok[:-1] & (np.diff(g) == 1)
        u[1:] = np.where(pr, e[1:] - rho * e[:-1], np.nan)
    s = sv[bins]
    d = (1 - rho) * DELTA7 / s
    if a.r7:
        c = np.where(d > 3.0, d / 2.0 + 4.5 / d, 3.0)
    else:
        c = np.full(len(e), CLIP)
    with np.errstate(invalid="ignore"):
        z = np.minimum(np.maximum(u / s, -c), c)
    ell = d * (z - d / 2)
    return np.where(ok & np.isfinite(ell), ell, np.nan), d


def own_values(sig, curves, lo, hi):
    out = np.full((NN, hi - lo), np.nan)
    for i in range(NN):
        c = curves[i]
        if c is None or not c.ok:
            continue
        if sig == "F7":
            out[i] = np.where(v7[i, lo:hi], y7[i, lo:hi] - c.predict(x7[i, lo:hi], z7[i, lo:hi]), np.nan)
        else:
            out[i] = np.where(v11[i, lo:hi], c.predict(x11[i, lo:hi]) * w11[i, lo:hi], np.nan)
    return out


def increments(sig, M, lo, hi):
    o = own_values(sig, M["curves"], lo, hi)
    ell = np.full((NN, hi - lo), np.nan)
    dd = np.full((NN, hi - lo), np.nan)
    if sig == "F7":
        e = peer_rel(o)
        for i in range(NN):
            if M["par"][i] is None:
                continue
            b = hbin(x7[i, lo:hi], *M["edges"][i])
            ell[i], dd[i] = cont_ell(e[i], b, np.isfinite(e[i]), G[lo:hi], M["par"][i]["rho"], M["par"][i]["sigma"])
        return ell, dd
    fin = np.isfinite(o) & np.isfinite(n11[:, lo:hi])
    ratio = a1(n11[:, lo:hi], o, fin)
    for i in range(NN):
        if M["par"][i] is None:
            continue
        ell[i] = count_ell(n11[i, lo:hi], o[i] * ratio[i], fin[i], M["par"][i]["size"])
    return ell, dd


def replay_record(ell, rows, withheld_cum):
    """The in-sample replay of a window (uncapped, G from 0 at the window's first row). Returns (the largest phi of the
    replay, R5 (a): the largest peak among its excursions that closed inside the window and hold no withheld row).
    An excursion runs from the last row with G = 0 (or the window's first row) to the next row with G = 0 (§10
    point 2); it holds a withheld row when one lies between those two rows in time (§10 point 3). Variant
    `strictlast`: only up to its last row before the closing zero row."""
    g = mx = 0.0
    best = 0.0
    s0 = 0                # the position that starts the excursion in progress
    pk = 0.0
    last_pos = 0
    ee = ell.tolist()
    for j in range(len(ee)):
        x = ee[j]
        if x == x:
            g = max(0.0, g + x)
        if g > mx:
            mx = g
        if g == 0.0:
            if pk > 0.0:
                hi_row = rows[last_pos] + 1 if "strictlast" in VAR else rows[j]
                if withheld_cum[hi_row] - withheld_cum[rows[s0] + 1] == 0 and pk > best:
                    best = pk
            s0, pk = j, 0.0
        else:
            if g > pk:
                pk = g
            last_pos = j
    return mx / LN10, best / LN10


# ------------------------------------------------------------------ the walk
SIGS = ("F11", "F7")
VALID = {"F7": v7, "F11": v11}
LNX = {"F7": x7, "F11": x11}
M = {s: dict(curves=[None] * NN, edges=[(np.nan, np.nan)] * NN, par=[None] * NN) for s in SIGS}
kU = {s: np.full(NN, math.inf) for s in SIGS}        # the threshold in force per unit
cal = {s: np.ones(NN, bool) for s in SIGS}
Gs = {s: np.zeros(NN) for s in SIGS}
inS = {s: np.zeros(NN, bool) for s in SIGS}
floorR3 = {s: np.full(NN, np.nan) for s in SIGS}
ELL = {s: np.full((NN, N), np.nan) for s in SIGS}
PHI = {s: np.full((NN, N), np.nan) for s in SIGS}
ST = {s: np.zeros((NN, N), bool) for s in SIGS}
KROW = {s: np.full((NN, N), np.nan) for s in SIGS}
CALROW = {s: np.ones((NN, N), bool) for s in SIGS}
DROW = np.full((NN, N), np.nan)
XST = {s: np.full((NN, N), -1, int) for s in SIGS}   # per row: the row that starts the excursion the row is in
x_start = {s: [-1] * NN for s in SIGS}
x_peak = {s: [0.0] * NN for s in SIGS}
EXC = {s: [[] for _ in range(NN)] for s in SIGS}     # closed live excursions: [start row, closing row, peak phi, last refit that counted it]
LASTWIN = {s: np.full((NN, N), -1, int) for s in SIGS}   # per row: the last refit (its row) whose window held the row
trusted = np.zeros((NN, N), bool)
open_on = [-1] * NN
open_e0 = [-1] * NN
open_saved = [[] for _ in range(NN)]
node_spans = []                                       # (unit, onset row, close row, seconds, short, excursion start)
refits = []
floors_set = []
refit_of_row = np.full(N, -1, int)
end = N


def refit(row, g_ref):
    rec = dict(row=int(row), t=float(g_ref * 10.0), sig={})
    wc = [np.concatenate([[0], np.cumsum(pres[i, :row] & ~trusted[i, :row])]) for i in range(NN)]   # withheld rows before the refit
    for s in SIGS:
        win = []
        for i in range(NN):
            c = np.flatnonzero(trusted[i, :row] & VALID[s][i, :row])
            win.append(c[-WIN[s]:])
        if not any(len(x) for x in win):
            continue
        if s == "F11":
            per = [float(np.mean(w11[i, x])) * 8640.0 for i, x in enumerate(win) if len(x)]
            med = float(np.median(per))
            floor = (1.0 / med if med > 0 else 0.0) * float(an["count_floor_per_node_day"])
        curves, edges = [], []
        for i in range(NN):
            x = win[i]
            LASTWIN[s][i, x] = row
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
        for i in range(NN):
            x = win[i] - first
            # R5 (b): the live record: closed within the 60,480 intervals before the refit, no row withheld at the refit
            live = 0.0
            if "R5" in RCH:
                for xc in reversed(EXC[s][i]):
                    if G[xc[1]] < g_ref - 60480:
                        break
                    if wc[i][xc[1]] - wc[i][xc[0]] == 0:
                        xc[3] = row
                        live = max(live, xc[2])
            if not len(x) or not curves[i].ok:
                mx = live if "R5" in RCH else 0.0
                par.append(None); ku.append(max(5.0, a.m * mx)); info.append(dict(n_win=int(len(x)), M=mx, live=live, replay=None)); continue
            if s == "F7":
                E = val[i, x]; ok = np.isfinite(E); g = G[win[i]]; b = hbin(x7[i, win[i]], *edges[i])
                rho = K.fit_ar1(E, ok, g)
                sig_, df, _ = K.fit_scale_df(K.innovations(E, ok, g, rho), b)
                p = dict(rho=float(rho), sigma={int(q): float(v_) for q, v_ in sig_.items()}, df=float(df))
                ell, _ = cont_ell(E, b, ok, g, p["rho"], p["sigma"])
            else:
                p = dict(size=float(curves[i].nb_size), floor=floor)
                ell = count_ell(n11[i, win[i]], o[i, x] * ratio[i, x], fin[i, x], p["size"])
            mx_all, mx_closed = replay_record(ell, win[i], wc[i])
            mx = max(mx_closed, live) if "R5" in RCH else mx_all
            par.append(p); ku.append(max(5.0, a.m * mx)); info.append(dict(n_win=int(len(x)), M=mx, live=live, replay=mx_closed, replay_all=mx_all))
        M[s] = dict(curves=curves, edges=edges, par=par)
        pooled = max(ku)
        kin = np.empty(NN)
        for i in range(NN):
            rule = ku[i] if "R1" in RCH else pooled                       # R1
            ki = rule
            if "R3" in RCH and not inS[s][i]:                             # R3 with §11 point 9
                ph = float(Gs[s][i]) / LN10
                fl = float(floorR3[s][i])
                if fl == fl and ph < rule:
                    fl = float("nan")
                if fl != fl and rule < ph + 1.0:
                    fl = ph + 1.0
                    floors_set.append(dict(row=int(row), signal=s, unit=nodes[i], phi=ph, rule_k=float(rule), floor=fl))
                if fl == fl:
                    ki = max(rule, fl)
                floorR3[s][i] = fl
            else:
                floorR3[s][i] = np.nan
            kin[i] = ki
        kU[s] = kin
        cal[s] = np.array([q["n_win"] < 2160 for q in info])
        rec["sig"][s] = dict(k_rule=ku, k=kin.copy(), info=info, curves=curves, edges=edges, par=par, cal=cal[s].copy())
    refits.append(rec)


g0 = G[0]
r = 0
last_a = None
while True:
    lo_r = int(np.searchsorted(G, g0 + 360 * r)); hi_r = min(int(np.searchsorted(G, g0 + 360 * (r + 1))), end)
    if lo_r >= end:
        break
    if hi_r > lo_r:                                   # hours without rows are skipped (§11 point 16)
        if r > 0 and lo_r != last_a:
            refit(lo_r, g0 + 360 * r); last_a = lo_r
        refit_of_row[lo_r:hi_r] = len(refits) - 1
        back = lo_r - 1 if lo_r > 0 else lo_r
        for s in SIGS:
            ell, dd = increments(s, M[s], back, hi_r)
            ell = ell[:, lo_r - back:]
            ELL[s][:, lo_r:hi_r] = ell
            if s == "F7":
                DROW[:, lo_r:hi_r] = dd[:, lo_r - back:]
            for i in range(NN):
                kk = float(kU[s][i])
                KROW[s][i, lo_r:hi_r] = kk
                CALROW[s][i, lo_r:hi_r] = cal[s][i]
                cap = (kk + 5.0) * LN10
                rearm = 0.75 * kk if "R4" in RCH else kk - 1.0             # R4
                g_, s_ = float(Gs[s][i]), bool(inS[s][i])
                xs, xp = x_start[s][i], x_peak[s][i]
                ee = ell[i].tolist(); pp = pres[i, lo_r:hi_r].tolist()
                for j in range(hi_r - lo_r):
                    row = lo_r + j
                    if pp[j]:
                        x = ee[j]
                        if x == x:
                            g_ = min(cap, max(0.0, g_ + x))
                        p = g_ / LN10
                        was = s_
                        if s_:
                            if p < rearm:
                                s_ = False
                        elif p >= kk and not cal[s][i]:
                            s_ = True
                        if s_ and not was:
                            floorR3[s][i] = np.nan                         # the floor is dropped when the unit alarms
                        # the live excursion: from the last row with G = 0 to the next row with G = 0
                        if g_ == 0.0:
                            if xp > 0.0:
                                EXC[s][i].append([xs, row, xp, -1])
                            xs, xp = row, 0.0
                        else:
                            if xs < 0:
                                xs = row
                            xp = max(xp, p)
                        XST[s][i, row] = xs
                    PHI[s][i, row] = g_ / LN10
                    ST[s][i, row] = s_
                Gs[s][i], inS[s][i] = g_, s_
                x_start[s][i], x_peak[s][i] = xs, xp
        for i in range(NN):
            for row in (lo_r + np.flatnonzero(pres[i, lo_r:hi_r])).tolist():
                in_s = [s for s in SIGS if ST[s][i, row]]
                if in_s:
                    if open_on[i] < 0:
                        open_on[i] = row; open_e0[i] = row; open_saved[i] = []
                    if "R2" in RCH:                                        # R2: withheld from the excursion's first row
                        e0 = min(int(XST[s][i, row]) for s in in_s)
                        if 0 <= e0 < open_e0[i]:
                            open_saved[i].append((e0, open_e0[i], trusted[i, e0:open_e0[i]].copy()))
                            trusted[i, e0:open_e0[i]] = False
                            open_e0[i] = e0
                else:
                    if open_on[i] >= 0:
                        dur = (G[row] - G[open_on[i]]) * 10.0
                        short = dur <= 300.0
                        if short:
                            trusted[i, open_on[i]:row] = pres[i, open_on[i]:row]
                            for lo_, hi_, sv_ in open_saved[i]:
                                trusted[i, lo_:hi_] = sv_
                        node_spans.append((i, open_on[i], row, dur, short, open_e0[i]))
                        open_on[i] = -1; open_saved[i] = []
                    trusted[i, row] = True
    r += 1
print(f"walk done: {len(refits)} refits, {time.time() - t00:.0f} s", flush=True)


# ------------------------------------------------------------------ what the review reads from it
def spans(s, i):
    out, on, prev = [], None, False
    for j in np.flatnonzero(pres[i]).tolist():
        cur = bool(ST[s][i, j])
        if cur and not prev:
            on = j
        elif prev and not cur:
            out.append((on, j)); on = None
        prev = cur
    if on is not None:
        out.append((on, None))
    return out


def utc(t):
    return time.strftime("%d %b %H:%M:%S", time.gmtime(t))


R = dict(tag=a.tag, archive=a.archive, arm=a.arm, nodes=nodes, m=a.m, changes=sorted(RCH), r7=a.r7, peer_min=PEER_MIN, variant=sorted(VAR), refits=len(refits))
SP = {s: [spans(s, i) for i in range(NN)] for s in SIGS}

# measures (PLAN §2, §11 point 6): transitions, exposure (rows with evidence where an alarm is possible), suspected time
R["measures"] = {}
for s in SIGS:
    R["measures"][s] = {}
    for grp, days in P["groups"].items():
        dm = np.isin(day, days)
        ons = [(i, on, off) for i in range(NN) for on, off in SP[s][i] if day[on] in days]
        expo = int((np.isfinite(ELL[s]) & ~CALROW[s] & dm[None, :]).sum())
        srows = int((ST[s] & pres & dm[None, :]).sum())
        srows_ev = int((ST[s] & pres & dm[None, :] & np.isfinite(ELL[s])).sum())
        cal_nd = float((pres & dm[None, :]).sum()) / 8640.0
        durs = [float((G[off] - G[on]) * 10.0) for i, on, off in ons if off is not None]
        R["measures"][s][grp] = dict(transitions=len(ons), per_unit={nodes[i]: sum(1 for q in ons if q[0] == i) for i in range(NN)},
                                     per_day={int(d): sum(1 for q in ons if day[q[1]] == d) for d in days},
                                     exposure=expo, node_days=expo / 8640.0, lambda_M=len(ons) / (expo / 8640.0),
                                     suspected_s=srows * 10.0, share=srows / expo, suspected_rows_with_evidence=srows_ev,
                                     share_rows_with_evidence=srows_ev / expo, mean_s=float(np.mean(durs)) if durs else None,
                                     fa_set_node_days=cal_nd, lambda_M_per_fa_set_node_day=len(ons) / cal_nd,
                                     calendar_node_days=NN * len(days), lambda_M_per_calendar_node_day=len(ons) / (NN * len(days)),
                                     onsets=[dict(unit=nodes[i], day=int(day[on]), utc=utc(T[on]), s=None if off is None else float((G[off] - G[on]) * 10.0),
                                                  k=float(KROW[s][i, on])) for i, on, off in sorted(ons, key=lambda q: q[1])])
    kd = np.array([day[min(q["row"], N - 1)] for q in refits if s in q["sig"]])
    ks = np.array([q["sig"][s]["k"] for q in refits if s in q["sig"]])
    R["measures"][s]["k_median_per_node"] = {grp: [float(np.median(ks[np.isin(kd, days), i])) for i in range(NN)]
                                             for grp, days in list(P["groups"].items()) + [("fault day", [P["fault_day"]])] if np.isin(kd, days).any()}

# every suspicion's size (PLAN §2; PLAN-14-16 §14): under the models in force at the onset, over the span's rows with
# evidence. F7-rel: the median peer-relative residual in Delta0. F11: observed over expected against mu0. "At design
# size": at least 600 s and the size at least the design size (Delta0; a ratio of 3).
REFM = {}                                             # the model set of each refit, kept by the walk (see refit())


def size_of(s, i, on, off):
    q = refit_of_row[on]
    Mq = REFM[(q, s)]
    o = own_values(s, Mq["curves"], on, off)
    ev = np.isfinite(ELL[s][i, on:off])
    if s == "F7":
        e = peer_rel(o)[i]
        ev = ev & np.isfinite(e)
        return (float(np.median(e[ev])) / D0, int(ev.sum())) if ev.any() else (None, 0)
    fin = np.isfinite(o[i]) & np.isfinite(n11[i, on:off]) & ev
    mu = float(np.sum(o[i][fin]))
    return (float(np.sum(n11[i, on:off][fin])) / mu if mu > 0 else None, int(fin.sum()))


for q, rec_ in enumerate(refits):
    for s in rec_["sig"]:
        REFM[(q, s)] = rec_["sig"][s]
R["suspicions"] = []
healthy = [d for g_ in P["groups"].values() for d in g_]
for s in SIGS:
    for i in range(NN):
        for on, off in SP[s][i]:
            if day[on] not in healthy:
                continue
            e_ = N if off is None else off
            sz, nr = size_of(s, i, on, e_)
            dur = float((G[e_ - 1 if off is None else off] - G[on]) * 10.0)
            big = sz is not None and sz >= (1.0 if s == "F7" else R0)
            R["suspicions"].append(dict(signal=s, unit=nodes[i], day=int(day[on]), utc=utc(T[on]), s=dur, k=float(KROW[s][i, on]), size=sz, rows=nr,
                                        at_design_size=bool(dur >= 600.0 and big), open=off is None))
R["suspicions"].sort(key=lambda q: (q["day"], q["utc"]))
for grp, days in P["groups"].items():
    for s in SIGS:
        xs_ = [q for q in R["suspicions"] if q["signal"] == s and q["day"] in days]
        R["measures"][s][grp]["at_design_size"] = sum(1 for q in xs_ if q["at_design_size"])
        if s == "F7":
            R["measures"][s][grp]["below_delta0"] = sum(1 for q in xs_ if q["size"] is not None and q["size"] < 1.0)
ev7 = np.isfinite(ELL["F7"]) & np.isfinite(DROW)
R["r7_rows"] = dict(evidence=int(ev7.sum()), d_above_3=int((ev7 & (DROW > 3.0)).sum()), d_from_6=int((ev7 & (DROW >= 6.0)).sum()),
                    d_min=float(DROW[ev7].min()), d_max=float(DROW[ev7].max()), largest_increment=float(np.nanmax(ELL["F7"])))

# node suspicions and the excursion start of each, from the saved paths
sus = [dict(unit=i, on=on, close=cl, dur=dur, short=short, e0_walk=e0) for i, on, cl, dur, short, e0 in node_spans]
for i in range(NN):
    if open_on[i] >= 0:
        last = int(np.flatnonzero(pres[i])[-1])
        sus.append(dict(unit=i, on=open_on[i], close=None, dur=float((G[last] - G[open_on[i]]) * 10.0), short=False, e0_walk=open_e0[i]))
for x in sus:
    i, on, cl = x["unit"], x["on"], N if x["close"] is None else x["close"]
    e0 = on
    for s in SIGS:
        rows = on + np.flatnonzero(ST[s][i, on:cl] & pres[i, on:cl])
        if len(rows):
            e0 = min(e0, int(XST[s][i, rows].min()))
    x["e0"] = e0
R["node_spans"] = dict(closed=len(node_spans), short=sum(1 for q in node_spans if q[4]), open_at_end=sum(1 for i in range(NN) if open_on[i] >= 0),
                       untrusted={nodes[i]: int((pres[i] & ~trusted[i]).sum()) for i in range(NN)})

# I1: no row between a long suspicion's excursion start and its re-arm is in any later window or record
v1 = []
longs = [x for x in sus if not x["short"]]
for x in longs:
    i, on, e0 = x["unit"], x["on"], x["e0"]
    cl = N if x["close"] is None else x["close"]
    for s in SIGS:
        w = int((LASTWIN[s][i, e0:cl] > on).sum())
        rc = sum(1 for e in EXC[s][i] if e[3] > on and e[0] < cl and e[1] > e0)
        if w or rc:
            v1.append(dict(unit=nodes[i], signal=s, onset=utc(T[on]), rows_in_later_windows=w, excursions_in_later_records=rc))
before = [int(pres[x["unit"], x["e0"]:x["on"]].sum()) for x in longs]
R["I1"] = dict(holds=not v1, long=len(longs), long_on_fault_day=sum(1 for x in longs if day[x["on"]] == P["fault_day"]), violations=v1,
               rows_before_onset_min_max=[min(before), max(before)] if before else None)
# I2: no onset on the first row after a refit unless phi rose on that row
v2, nfirst = [], 0
for s in SIGS:
    for i in range(NN):
        rows = np.flatnonzero(pres[i]); posn = {int(q): j for j, q in enumerate(rows)}
        for on, _ in SP[s][i]:
            j = posn[on]
            if j == 0 or refit_of_row[rows[j - 1]] == refit_of_row[on]:
                continue
            nfirst += 1
            if not PHI[s][i, on] > PHI[s][i, rows[j - 1]]:
                v2.append(dict(unit=nodes[i], signal=s, onset=utc(T[on])))
            else:
                R.setdefault("I2_first_row_onsets", []).append(dict(unit=nodes[i], signal=s, onset=utc(T[on]), day=int(day[on]),
                                                                    phi_before=float(PHI[s][i, rows[j - 1]]), phi_at=float(PHI[s][i, on]),
                                                                    k_before=float(KROW[s][i, rows[j - 1]]), k_at=float(KROW[s][i, on])))
R["I2"] = dict(holds=not v2, onsets_on_first_row_after_refit=nfirst, violations=v2)

# the fault day: detection by RD's rule (§11 points 8 and 11), time to trust, I3
eps = [json.loads(l) for l in open(os.path.join(ROOT, P["faults"])) if l.strip()]
eps = sorted([e for e in eps if e.get("event") == "episode" and e.get("arm", a.arm) == a.arm and e["node"] in nodes], key=lambda e: e["n"])
CLAIM = {"net": "F11", "ddelay": "F7"}
LIMIT = {"F11": 60.0, "F7": 600.0}
R["faults"], R["other_episodes"] = [], []
for ep in eps:
    i = nodes.index(ep["node"]); fs, fe = float(ep["fault_start"]), float(ep["fault_end"]); p = pres[i]
    inw = (T + 10.0 > fs) & (T < fe) & p
    for s in SIGS:
        pre = np.flatnonzero((T + 10.0 <= fs) & p)
        in_s0 = bool(len(pre) and ST[s][i, pre[-1]])
        hit = np.flatnonzero((T + 10.0 > fs) & p & ST[s][i])
        td = float(T[hit[0]] + 10.0 - fs) if len(hit) else None
        if in_s0 or td is None or td > CENSOR:
            td_ok = None
        else:
            td_ok = td
        others = sum(1 for j in range(NN) if j != i for on, _ in SP[s][j] if fs <= T[on] + 10.0 and T[on] < fe)
        if CLAIM.get(ep["fault"]) != s:
            R["other_episodes"].append(dict(n=ep["n"], fault=ep["fault"], node=ep["node"], signal=s, td=td_ok, in_s_at_start=in_s0, others=others))
            continue
        f = dict(n=ep["n"], fault=ep["fault"], load=ep["level_pct"], node=ep["node"], signal=s, fault_s=fe - fs, td=td_ok, in_s_at_start=in_s0,
                 phi_at_start=float(PHI[s][i, pre[-1]]), limit=min(LIMIT[s], CENSOR), others=others)
        f["met"] = td_ok is not None and td_ok <= f["limit"]
        if td_ok is not None:
            on = int(hit[0])
            off = next(o2 for o1, o2 in SP[s][i] if o1 == on)
            nsp = next(z for z in sus if z["unit"] == i and z["on"] <= on and (z["close"] is None or z["close"] > on))
            later = [q for q in refits if q["row"] > off and s in q["sig"]] if off is not None else []
            k_on = float(KROW[s][i, on]); k_af = float(later[0]["sig"][s]["k"][i]) if later else None
            ie = np.flatnonzero((T < fe) & p)[-1]
            trust = None
            if ST[s][i, ie]:
                lat = np.flatnonzero(p & (np.arange(N) > ie) & ~ST[s][i])
                trust = float(T[lat[0]] + 10.0 - fe) if len(lat) else None
            f.update(k_at_onset=k_on, k_after=k_af, ratio=None if k_af is None else k_af / k_on, node_suspicion_s=nsp["dur"], long=not nsp["short"],
                     time_to_trust=trust, faulted_rows_in_later_windows=int(((LASTWIN["F7"][i] > on) | (LASTWIN["F11"][i] > on))[inw].sum()),
                     faulted_rows=int(inw.sum()))
            f["I3"] = (None if nsp["short"] else (k_af is None or k_af / k_on <= 1.25))
        R["faults"].append(f)
R["I3"] = dict(holds=all(f.get("I3") is not False for f in R["faults"]), applied=sum(1 for f in R["faults"] if f.get("I3") is not None))
R["floors_set"] = floors_set
R["d_f7"] = {}
for grp, days in P["groups"].items():
    R["d_f7"][grp] = {}
    for i in range(NN):
        mk = np.isin(day, days) & np.isfinite(ELL["F7"][i]) & np.isfinite(DROW[i])
        if mk.any():
            R["d_f7"][grp][nodes[i]] = dict(median=float(np.median(DROW[i][mk])), max=float(DROW[i][mk].max()), share_above_3=float((DROW[i][mk] > 3).mean()),
                                            max_increment=float(np.nanmax(ELL["F7"][i][mk])))
R["seconds"] = time.time() - t00
R["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
od = os.path.join(OUT, f"rv_{a.tag}")
os.makedirs(od, exist_ok=True)
json.dump(R, open(os.path.join(od, "summary.json"), "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
np.savez_compressed(os.path.join(od, "rows.npz"), G=G, day=day, refit_of_row=refit_of_row, trusted=trusted, pres=pres, F7_d=DROW,
                    **{f"{s}_{q}": v_ for s in SIGS for q, v_ in (("ell", ELL[s]), ("phi", PHI[s]), ("S", ST[s]), ("krow", KROW[s]), ("cal", CALROW[s]),
                                                                  ("xstart", XST[s]), ("lastwin", LASTWIN[s]))})
pickle.dump(dict(refits=[dict(row=q["row"], t=q["t"], sig={s: dict(k=x["k"], k_rule=x["k_rule"], info=x["info"], edges=x["edges"], par=x["par"])
                                                           for s, x in q["sig"].items()}) for q in refits], exc=EXC, node_spans=node_spans),
            open(os.path.join(od, "refits.pkl"), "wb"))
j = P["judged"]
for s in SIGS:
    mm = R["measures"][s][j]
    print(f"{s} days {j}: transitions {mm['transitions']} {mm['per_unit']}, exposure {mm['exposure']:,} ({mm['node_days']:.2f} node-days), lambda_M {mm['lambda_M']:.3f}, "
          f"suspected {mm['suspected_s']:,.0f} s, share {100 * mm['share']:.3f} %; k median {['%.1f' % q for q in R['measures'][s]['k_median_per_node'][j]]}")
for f in R["faults"]:
    print({q: (round(v_, 3) if isinstance(v_, float) else v_) for q, v_ in f.items()})
for q in R["suspicions"]:
    if q["day"] in P["groups"][j]:
        print("  ", q)
print("r7 rows", R["r7_rows"])
print("I1", R["I1"]["holds"], R["I1"]["long"], "long;", "I2", R["I2"], "; I3", R["I3"], "; floors", len(floors_set))
print("other episodes with a time or in S at start:", [q for q in R["other_episodes"] if q["td"] is not None or q["in_s_at_start"] or q["others"]])
print(R["node_spans"], f"{R['seconds']:.0f} s, peak {R['peak_rss_mb']:.0f} MB")
```

### rv_run.sh

```bash
#!/bin/bash
# REVIEW-17-18: one walk of the review's own code, under the laptop rules; arguments are rv_rd.py's
cd /home/kt/sigphi-experiment
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
ulimit -v 10485760
tag=""; prev=""
for x in "$@"; do [ "$prev" = "--tag" ] && tag="$x"; prev="$x"; done
[ "$tag" = "kt_ded_noR7" ] && { echo "not run: RD without R7 on the kill-test archive is no part of the plan" > sigphi/tests/out/review-17-18/rv_$tag.log; exit 0; }
killtest/.venv/bin/python sigphi/tests/out/review-17-18/rv_rd.py "$@" > sigphi/tests/out/review-17-18/rv_$tag.log 2>&1
```

### rv_all.sh

```bash
#!/bin/bash
# REVIEW-17-18: every walk of the review, at most six at a time (each under rv_run.sh's laptop rules)
cd /home/kt/sigphi-experiment
R=sigphi/tests/out/review-17-18/rv_run.sh
D="--archive confirm --arm dedicated --peer-min 3"; KD="--archive killtest --arm dedicated --peer-min 2"; KS="--archive killtest --arm shared --peer-min 2"
xargs -P 6 -L 1 $R <<LIST
$D --changes RD --r7 --m 1.25 --tag dev_RDR7
$KD --changes RD --r7 --m 1.25 --tag kt_ded
$KS --changes RD --r7 --m 1.25 --tag kt_sh
$D --changes C1 --m 1.25 --tag dev_C1
$D --changes RD --m 1.25 --tag dev_RD
$D --changes C1 --r7 --m 1.25 --tag dev_C1R7
$D --changes R1 --m 1.25 --tag dev_R1
$D --changes R2 --m 1.25 --tag dev_R2
$D --changes R3 --m 1.25 --tag dev_R3
$D --changes R4 --m 1.25 --tag dev_R4
$D --changes R5 --m 1.25 --tag dev_R5
$D --changes R6 --m 1.25 --tag dev_R6
$D --changes RD --r7 --m 1 --tag dev_RDR7_m1
$D --changes RD --r7 --m 1.5 --tag dev_RDR7_m1.5
$D --changes RD --r7 --m 2 --tag dev_RDR7_m2
$KD --changes RD --r7 --m 1 --tag kt_ded_m1
$KD --changes RD --r7 --m 1.5 --tag kt_ded_m1.5
$KD --changes RD --r7 --m 2 --tag kt_ded_m2
$KS --changes RD --r7 --m 1 --tag kt_sh_m1
$KS --changes RD --r7 --m 1.5 --tag kt_sh_m1.5
$KS --changes RD --r7 --m 2 --tag kt_sh_m2
$KD --changes RD --r7 --m 1.25 --variant ktcfg --tag kt_ded_ktcfg
$KS --changes RD --r7 --m 1.25 --variant ktcfg --tag kt_sh_ktcfg
$KD --changes RD --r7 --m 1.25 --variant strictlast --tag kt_ded_strictlast
$D --changes RD --r7 --m 1.25 --variant strictlast --tag dev_RDR7_strictlast
$KD --changes RD --m 1.25 --tag kt_ded_noR7
LIST
echo all done
```

### rv_cmp.py

```python
#!/usr/bin/env python3
"""REVIEW-17-18: the review's own walk (rv_rd.py) against a saved run of x17_rd.py, row by row.
    rv_cmp.py <review run folder> <saved run folder>"""
import sys, json, pickle
import numpy as np

A = np.load(sys.argv[1] + "/rows.npz"); B = np.load(sys.argv[2] + "/rows.npz")
out = {}
out["grid"] = bool(np.array_equal(A["G"], B["G"]) and np.array_equal(A["day"], B["day"]))
out["refit_of_row"] = bool(np.array_equal(A["refit_of_row"], B["refit_row"]))
out["trusted"] = bool(np.array_equal(A["trusted"], B["trusted"]))
for s in ("F11", "F7"):
    ea, eb = A[f"{s}_ell"], B[f"{s}_ell"]
    out[f"{s}_evidence_rows"] = [int(np.isfinite(ea).sum()), int(np.isfinite(eb).sum()), bool(np.array_equal(np.isfinite(ea), np.isfinite(eb)))]
    both = np.isfinite(ea) & np.isfinite(eb)
    out[f"{s}_ell_maxdiff"] = float(np.max(np.abs(ea[both] - eb[both]))) if both.any() else None
    pa, pb = A[f"{s}_phi"], B[f"{s}_phi"]
    both = np.isfinite(pa) & np.isfinite(pb)
    out[f"{s}_phi_maxdiff"] = float(np.max(np.abs(pa[both] - pb[both])))
    out[f"{s}_phi_nan_same"] = bool(np.array_equal(np.isfinite(pa), np.isfinite(pb)))
    ka, kb = A[f"{s}_krow"], B[f"{s}_krow"]
    both = np.isfinite(ka) & np.isfinite(kb)
    out[f"{s}_k_maxdiff"] = float(np.max(np.abs(ka[both] - kb[both])))
    out[f"{s}_k_inf_same"] = bool(np.array_equal(np.isfinite(ka), np.isfinite(kb)))
    out[f"{s}_S"] = bool(np.array_equal(A[f"{s}_S"], B[f"{s}_S"]))
    pres = A["pres"]
    out[f"{s}_cal"] = bool(np.array_equal(A[f"{s}_cal"][pres], B[f"{s}_calrow"][pres]))
    out[f"{s}_xstart"] = bool(np.array_equal(A[f"{s}_xstart"][pres], B[f"{s}_xstart"][pres]))
    out[f"{s}_lastwin"] = bool(np.array_equal(A[f"{s}_lastwin"], B[f"{s}_used"]))
if "F7_drow" in B.files:                             # saved from the version with R7 as a switch (c160f45) on
    da, db = A["F7_d"], B["F7_drow"]
    both = np.isfinite(da) & np.isfinite(db) & np.isfinite(A["F7_ell"])
    out["F7_d_maxdiff"] = float(np.max(np.abs(da[both] - db[both]))) if both.any() else None
ra = pickle.load(open(sys.argv[1] + "/refits.pkl", "rb")); rb = pickle.load(open(sys.argv[2] + "/refits.pkl", "rb"))
out["refits"] = [len(ra["refits"]), len(rb["refits"])]
out["node_spans_same"] = [tuple(int(v) if not isinstance(v, (bool, np.bool_)) else bool(v) for v in x) for x in ra["node_spans"]] == \
                         [tuple(int(v) if not isinstance(v, (bool, np.bool_)) else bool(v) for v in x) for x in rb["node_spans"]]
ex_same = True
for s in ("F11", "F7"):
    for i in range(len(ra["exc"][s])):
        xa, xb = ra["exc"][s][i], rb["excursions"][s][i]         # [start row, closing row, peak phi, last refit that counted it]
        ex_same &= len(xa) == len(xb) and all((p[0], p[1], p[3]) == (q[0], q[1], q[3]) and abs(p[2] - q[2]) <= 1e-9 for p, q in zip(xa, xb))
out["live_excursions_same"] = bool(ex_same)
print(json.dumps(out, indent=1))
```

### rv_read.py

```python
#!/usr/bin/env python3
"""REVIEW-17-18: what the review reads. (1) every review walk against the saved run of x17_rd.py with the same
arguments, row by row (rv_cmp.py); (2) the review's numbers beside the saved summary's; (3) the tagged script's
re-run against the saved runs of EXPLORE-18; (4) the base walks of the first version of rv_rd.py against the final."""
import json, os, subprocess, sys
import numpy as np

ROOT = "/home/kt/sigphi-experiment"; O = os.path.join(ROOT, "sigphi/tests/out"); RV = os.path.join(O, "review-17-18")
PY = os.path.join(ROOT, "killtest/.venv/bin/python")
E17, E18 = "explore-17/confirm_dedicated_n6_", "explore-18/killtest_"
PAIRS = {"dev_RDR7": E17 + "RD+R7_m1.25", "dev_C1": E17 + "C1_m1.25", "dev_RD": E17 + "RD_m1.25", "dev_C1R7": E17 + "C1+R7_m1.25",
         **{f"dev_R{q}": E17 + f"R{q}_m1.25" for q in range(1, 7)},
         **{f"dev_RDR7_m{m}": E17 + f"RD+R7_m{m}" for m in ("1", "1.5", "2")},
         "kt_ded": E18 + "dedicated_n3_RD+R7_m1.25", "kt_sh": E18 + "shared_n3_RD+R7_m1.25",
         **{f"kt_ded_m{m}": E18 + f"dedicated_n3_RD+R7_m{m}" for m in ("1", "1.5", "2")},
         **{f"kt_sh_m{m}": E18 + f"shared_n3_RD+R7_m{m}" for m in ("1", "1.5", "2")}}
res = {}
for tag, saved in PAIRS.items():
    a, b = os.path.join(RV, "rv_" + tag), os.path.join(O, saved)
    if not os.path.exists(a + "/summary.json"):
        print(tag, "not there"); continue
    c = json.loads(subprocess.run([PY, os.path.join(RV, "rv_cmp.py"), a, b], capture_output=True, text=True, check=True).stdout)
    flags = [k for k, v in c.items() if v is False or (isinstance(v, list) and v and v[-1] is False)]
    mx = max(v for k, v in c.items() if k.endswith("maxdiff") and v is not None)
    R = json.load(open(a + "/summary.json")); S = json.load(open(b + "/summary.json"))
    j = "7-10" if R["archive"] == "confirm" else "4-7"; js = j.replace("-", "–")
    num = []
    for s in ("F11", "F7"):
        m_, ms = R["measures"][s][j], S["measures"][s][js]
        same = (m_["transitions"] == ms["transitions"] and m_["exposure"] == ms["exposure"] and m_["suspected_s"] == ms["suspected_s"]
                and list(m_["per_unit"].values()) == list(ms["per_unit"].values()))
        tds = [f["td"] for f in R["faults"] if f["signal"] == s]; tss = [e[s]["td"] for e in S["episodes"] if e["claimed"] == s]
        same_td = len(tds) == len(tss) and all((x is None and y is None) or (x is not None and y is not None and abs(x - y) < 1e-6) for x, y in zip(tds, tss))
        num.append(f"{s}: {m_['transitions']} / {m_['lambda_M']:.3f} / {100 * m_['share']:.3f} % / T_D {' '.join('none' if t is None else '%.1f' % t for t in tds)}"
                   + ("" if same and same_td else "  **DIFFERS from the saved summary**"))
        if R["suspicions"] and "suspicions" in S:
            sa = sorted((q["unit"], q["day"], round(q["s"]), q["at_design_size"], None if q["size"] is None else round(q["size"], 3)) for q in R["suspicions"] if q["signal"] == s)
            key = "size_in_delta0" if s == "F7" else "size_obs_over_exp"
            sb = sorted((q["unit"], q["day"], round(q["suspected_s"]), q["at_design_size"], None if q.get(key) is None or q[key] != q[key] else round(q[key], 3)) for q in S["suspicions"] if q["signal"] == s)
            if sa != sb:
                num.append(f"   {s} suspicion list or sizes differ: {len(sa)} vs {len(sb)}: {[x for x in sa if x not in sb][:4]} / {[x for x in sb if x not in sa][:4]}")
    ck = S["checks"]
    chk = (R["I1"]["holds"], R["I2"]["holds"], R["I3"]["holds"]) == (ck["I1"]["holds"], ck["I2"]["holds"], ck["I3"]["holds"]) and R["I1"]["long"] == ck["I1"]["long_suspicions"]
    res[tag] = dict(cmp=c, numbers=num)
    print(f"{tag:22s} rows: {'IDENTICAL' if not flags else 'DIFFER ' + str(flags)} (largest difference {mx:.1e}); I1 {R['I1']['holds']} ({R['I1']['long']} long) I2 {R['I2']['holds']} "
          f"({R['I2']['onsets_on_first_row_after_refit']}) I3 {R['I3']['holds']}{'' if chk else '  **checks differ from saved**'}; {R['seconds']:.0f} s, {R['peak_rss_mb'] / 1024:.2f} GB")
    for x in num:
        print("    " + x)
# the variants (no saved counterpart)
for tag in ("kt_ded_ktcfg", "kt_sh_ktcfg", "kt_ded_strictlast", "dev_RDR7_strictlast"):
    p = os.path.join(RV, "rv_" + tag, "summary.json")
    if not os.path.exists(p):
        continue
    R = json.load(open(p)); j = "7-10" if R["archive"] == "confirm" else "4-7"
    print(f"{tag:22s} (variant) " + "; ".join(f"{s}: {R['measures'][s][j]['transitions']} / {R['measures'][s][j]['lambda_M']:.3f} / {100 * R['measures'][s][j]['share']:.3f} % / T_D "
          + " ".join('none' if f['td'] is None else '%.1f' % f['td'] for f in R['faults'] if f['signal'] == s) for s in ("F11", "F7"))
          + f"; I1 {R['I1']['holds']} I2 {R['I2']['holds']} I3 {R['I3']['holds']}")
# the tagged script run again
for arm in ("dedicated", "shared"):
    a, b = os.path.join(RV, "tagged", f"killtest_{arm}_n3_RD+R7_m1.25"), os.path.join(O, E18 + f"{arm}_n3_RD+R7_m1.25")
    if not os.path.exists(a + "/summary.json"):
        continue
    A, B = np.load(a + "/rows.npz"), np.load(b + "/rows.npz")
    same = all(np.array_equal(A[k], B[k], equal_nan=A[k].dtype.kind == "f") for k in B.files) and set(A.files) == set(B.files)
    sa, sb = json.load(open(a + "/summary.json")), json.load(open(b + "/summary.json"))
    for d in (sa, sb):
        for k in ("seconds", "fit_seconds", "peak_rss_mb"):
            d.pop(k)
    print(f"tagged script again, {arm}: rows.npz {'identical in every array' if same else 'DIFFERS'}; summary.json {'identical but for the run time and memory' if sa == sb else 'DIFFERS'}")
    ra, rb = json.load(open(os.path.join(RV, "tagged", f"replication_frozen_killtest_{arm}.json"))), json.load(open(os.path.join(O, "explore-18", f"replication_frozen_killtest_{arm}.json")))
    print(f"   frozen replication again: mismatches {ra['mismatches']}; alarms and detection records equal to session 3's: {ra['alarms'] == rb['alarms'] and ra['detection_records'] == rb['detection_records']}")
# first version of rv_rd.py against the final one
for tag in ("dev_RDR7", "kt_ded", "kt_sh"):
    a, b = os.path.join(RV, "rv_v1_" + tag, "rows.npz"), os.path.join(RV, "rv_" + tag, "rows.npz")
    if os.path.exists(a) and os.path.exists(b):
        A, B = np.load(a), np.load(b)
        print(f"first version of rv_rd.py against the final, {tag}: " + ("identical in every saved array" if all(np.array_equal(A[k], B[k], equal_nan=A[k].dtype.kind == 'f') for k in A.files) else "DIFFERS"))
json.dump(res, open(os.path.join(RV, "rv_read.json"), "w"), indent=1)
```

### rv_tagged.sh

```bash
#!/bin/bash
# REVIEW-17-18: the tagged script (x17_rd.py, blob e32ed2c = rd-frozen) run again by the review on the kill-test archive,
# with EXPLORE-18's arguments, into the review's own folder; and the frozen replication
cd /home/kt/sigphi-experiment
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
ulimit -v 10485760
O=sigphi/tests/out/review-17-18/tagged
mkdir -p $O
[ "$(git rev-parse rd-frozen:sigphi/tests/x17_rd.py)" = "$(git hash-object sigphi/tests/x17_rd.py)" ] || { echo "the working file is not the tag's"; exit 1; }
for arm in dedicated shared; do
  killtest/.venv/bin/python sigphi/tests/x17_rd.py replicate-frozen --out $O --archive killtest --arm $arm --nodes 3
  killtest/.venv/bin/python sigphi/tests/x17_rd.py run --archive killtest --arm $arm --nodes 3 --peer-min 2 --changes RD --r7 --m 1.25 --out $O
done
echo tagged done
```
