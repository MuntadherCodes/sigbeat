# EXPLORE-17: the revised dynamic design (RD), development on the confirmatory archive — results (exploratory, labelled; decides nothing)

## Erratum after the independent review, 2026-12-04 (`REVIEW-17-18.md`, commit `1472d17`)

**What was wrong.** One thing the report left out. The review rebuilt the walk from the plan and found every number of this report as reported, on every row of the thirteen runs it compared (`REVIEW-17-18.md` §2; RD without R7 at m = 1, 1.5 and 2 was not run again). It added three onsets of day 11 that lie outside the fault windows and were in no table (§3.2). Nothing was re-run for this erratum: the figures are the review's, and for the first run they were read from the review's saved rows of RD without R7. No number of the report changes. The bar stands as reported: not met for RD as first run, met for RD with R7 at m = 1.25.

1. **Three short F11 onsets of day 11 lie outside the fault windows.** The suspicion tables stop at day 10 and the day-11 tables list the faulted node inside its window, so they appeared nowhere. RD with R7 (27 October, UTC):

   | unit | onset | suspected | k | where |
   | --- | --- | --- | --- | --- |
   | d03 | 10:59:10 | 80 s | 12.1 | between episodes 4 and 5 |
   | d01 | 13:40:50 | 40 s | 9.9 | between episodes 8 and 9 |
   | d06 | 16:45:50 | 70 s | 10.4 | in the first interval of episode 14's baseline, 293 s before the fault on d02 |

   - RD as first run (without R7) has the same three onsets with the same lengths, at k 12.1, 9.9 and 10.3.
   - "No other unit had an onset inside any of the 22 fault windows" is true as worded. No condition of the bar counts transitions on day 11, so D1 to D3 are not touched.
   - F7-rel has no onset on day 11 outside the four disk-delay faults, in either run.

**Changed statements (old → new; each is the old sentence followed by the words in bold):**
- §2.4, the other 14 episodes: "No other unit had an onset inside any of the 22 fault windows. The full table is in `tables/x17_report.md`." → the same, followed by "**Outside the fault windows three short F11 onsets fall on day 11, in this run too: d03 at 10:59:10 UTC (80 s), d01 at 13:40:50 (40 s) and d06 at 16:45:50 (70 s) (erratum).**"
- R1.7, the other 14 episodes: "… no other unit had an onset inside any of the 22 fault windows (`tables/x17r7_report.md`)." → the same, followed by "**Outside the fault windows three short F11 onsets fall on day 11: d03 at 10:59:10 UTC (80 s), d01 at 13:40:50 (40 s) and d06 at 16:45:50 (70 s) (erratum).**"

**Unchanged:** both bar tables, every measure, both lists of suspicions on days 2–10, the tables of the eight claimed faults, the trade-off, and every other statement. `tables/x17_report.md`, `x17_summary.json`, `x17r7_report.md` and `x17r7_summary.json` are as generated and are not touched. The review's other points on this stage (§3.3: H2's limits moved with the revision; §3.5: D2's count is met through R7, with C1 9, R7 alone 6, RD 10 and RD with R7 7, as R1.3's table shows) change no statement here; the first is taken up in the author's note `PLAN-17-18.md` §14.

**Run 2026-12-03 22:44 to 23:12 UTC** (session 2 of the RD sessions; `sigphi/tests/x17_rd.py`, self-check `sigphi/tests/x17_selfcheck.py`; plan `PLAN-17-18.md`, committed before any computation at `4a3c8fa`, with the author's readings in its §11, `d872c4d`). The script was committed at `28ab0bc` after both replications passed and before its first full run; the self-check at `c9fcf45` before its first run. Full tables: `tables/x17_report.md` and `tables/x17_summary.json`. Per-row paths, every refit's curves and models, the excursion lists and the suspicion rows of each run are in `sigphi/tests/out/explore-17/` (git-ignored). ktlib, both frozen models, the stage files, both archives and `x16_walkforward.py` were read only. Nothing registered changed. Nothing here decides anything, and these are development numbers: they are not evidence for RD.

*(Pointer added 3 December 2026 with the section at the end: RD was revised once by the author's note PLAN §12 (R7). The results of RD with R7 are in "Revision 1" at the end of this report; everything from here to that section is the first run, RD without R7, unchanged.)*

## The bar (PLAN §3 item 5), RD at m = 1.25

**The bar is not met.** D2 fails for F7-rel on both of its conditions. D1 and D3 hold, and F11 meets every condition. RD was not revised and nothing was tagged: freezing or revising is the author's decision (PLAN §3 items 6 and 7).

| condition | F11 | F7-rel |
| --- | --- | --- |
| D1. Claimed faults within the limit (network 60 s, disk delay 600 s) | 18.2, 16.0, 22.7 and 16.9 s: met | 61.3, 176.1, 61.8 and 159.9 s: met |
| D2. S-transitions on days 7–10 no more than C1 had | 1 against 3: met | 10 against 9: **not met** |
| D2. Suspected-time share on days 7–10 at most 1 % | 0.003 % (50 s): met | 1.393 % (27,400 s): **not met** |
| D3. I1 | holds: 31 long node suspicions, no row from an excursion's start to the re-arm in any later window or record (both signals) | |
| D3. I2 | holds: no onset falls on a first row after a refit | |
| D3. I3 | holds: k at the first refit after the re-arm is 1.000 times k at the onset in all eight claimed faults; all eight suspicions were long | |

- The criteria count every transition. One of F7-rel's ten on days 7–10 is at design size (d04, 23 October 12:22:50, 7,090 s, +1.17 Δ0); without it there are 9, and its span is 7,090 of the 27,400 s.
- C1's own values, from this script with every change off: F11 3 transitions and 0.008 %; F7-rel 9 and 0.925 %.

## Replication first (PLAN §3 item 2 and §11 point 14)

Both passed before the script was committed.

1. **Every change off, against EXPLORE-16's saved run** at m = 1.25 and W = 8,640 (`sigphi/tests/out/explore-16/W8640_m1.25/rows.npz`): identical on every row and unit for the increments, φ, the state S, k, the calibrating flag, the trusted rows and the refit index, with 231 refits. The grid built by this script's `prep` equals EXPLORE-16's grid cache column by column. Onsets on days 7–10 are 3 and 9, suspected time 150 s and 18,200 s, exposure as saved. The eight detection times equal the saved ones under both rules (the first row with φ ≥ k, and RD's first row in state S). 150 s, peak 2.58 GB (the grid build).
2. **The kill test's registered records, frozen model, no refit, both arms.** Pass on both. The registered numbers, which the loop reproduces per unit:
   - dedicated: F7 `primary` alarms on days 4–7 85, 65 and 101 over 98,679 intervals; F11 34, 46 and 47 over 98,854; `td_s` F7 42.8 s in episode 7 and none in episodes 4, 5, 6 and 12; F11 15.0, 11.1, 16.8 and 13.6 s in episodes 8, 9, 10 and 13.
   - shared: F7 2, 118 and 10 over 98,517; F11 57, 52 and 59 over 98,909; `td_s` F7 8.8, 6.4, 5.8 and 6.2 s in episodes 4 to 7 and none in episode 12; F11 83.9, 25.0, 18.3 and 22.8 s.
   - 9 s per arm, peak 0.67 GB. Nothing else was computed from the kill-test tables. The grid cache of each arm (days 2–8) was built for this and lies in the git-ignored output folder.
3. The same frozen path on the confirmatory archive reproduces `verdict.json` (F11 518, F7 95 alarms on days 7–10) and the 44 `td_unit` records, as EXPLORE-16 did.

**Self-check** (`x17_selfcheck.py`, written apart from the loop, from the saved rows alone). On the runs RD, R2 alone, R4 alone and C1 it recomputed φ from the increments, the state from φ and k, each node suspicion's excursion start and the trusted rows; on RD also the live record and k at all 2,772 unit-refits. No difference in any of them.

## How the plan was carried out where it leaves a choice

Fixed in the script before its commit; none was changed after a result was seen.

1. **Arguments.** `--archive`, `--arm`, `--nodes` (the arm's first n nodes), `--peer-min` (one value for the F7 peer reference and for A1), `--changes` (C1, RD, or a list of R1 to R6) and `--m`.
2. **Two configs.** The design's analysis settings are always `config/confirm.yaml`'s. The archive's own config loads its tables and gives its day roles, episode windows and censor. The two configs differ in one setting the fits use: `centring: per_unit`, which `killtest.yaml` does not have. PLAN §4 says the only differences on the kill-test archive are the archive, the arm, three nodes and the peer minimum, so RD keeps the confirmatory setting there.
3. **F7's raw columns** are the same for the variants `primary` and `peer` (`fields.f7_primary`; asserted). The dynamic design always uses the peer-relative residual.
4. **R2, when and what** (§10 points 1 and 2). At a node suspicion's first row the rows from the excursion's start to the onset are withdrawn, and they are returned with the suspicion's own rows if it closes within 300 s. If the other signal enters S during the same suspicion and its excursion started earlier, the withdrawal is extended. Rows after the re-arm are trusted again, though the excursion may still be open.
5. **An excursion's rows** run from the zero row that starts it up to, not including, the zero row that closes it. Without this, a clean excursion would be disqualified by the next one's withdrawal, because they share that row.
6. **R3** (§11 point 9, §10 point 5). It applies to every unit that is not in S, calibrating or not. At one refit the steps run in this order: drop the floor if φ is below the rule's k; set a floor of φ + 1 if there is none and the rule's k is below φ + 1; k is the larger of the rule's k and the floor. A floor could therefore be dropped and set again at the same refit. That did not occur: RD set two floors, both on day 2.
7. **I1.** "Later" is every refit after the onset row; a refit at the onset's own row comes before that row is seen. The check is made from a per-row record of the last refit whose window held the row, and a per-excursion record of the last refit that counted it, not from R2's own bookkeeping. With R2 off, the excursion start is computed the same way, so I1 is defined for every run.
8. **I2.** "φ rose" means φ on the onset row is above φ on the unit's previous row.
9. **I3** uses the faulted unit's k in force (under R1 its own; otherwise the pooled k), at the first refit after the claimed signal's re-arm. It is applied to long suspicions only (§11 point 12).
10. **Detection** (§11 points 8 and 11): from the fault's start to the first row in state S; no time if the signal is in S at the last row before the start; censored at the archive's censor (900 s here).
11. **Measures** (§11 point 6). Exposure is the rows with evidence where an alarm is possible. Suspected time is the false-alarm-set rows in state S, times 10 s. The mean is over the suspicions whose onset lies in the days, each from its onset to its re-arm.
12. **At design size** (§10 point 7): at least 600 s, and F7-rel's median residual at least Δ0, or F11's observed over expected against μ0 at least 3.

**Deviations from the plan: none.** Two things to record:

- The plan as committed held no §11. Session 2 stopped before any script; the author gave the note in the session and it was committed word for word (`d872c4d`, pushed at the author's word).
- After the runs, one line of the `report` stage was edited: the bar table's column header carried C1's count, which differs by signal and left a cell empty. No run and no number is affected. The edit is in the results commit, so the script at that commit differs from `28ab0bc` in that line only.

## 1. One change at a time against C1 (m = 1.25)

Days 7–10 unless stated. k is the median per node of the k in force, d01 to d06; one value where k is pooled.

| run | signal | transitions | suspected time (s) | k, days 7–10 | detection times (s) | I1 / I2 / I3 |
| --- | --- | --- | --- | --- | --- | --- |
| C1 | F11 | 3 | 150 | 10.3 | 18.2 / 16.0 / 22.7 / 36.9 | fails / fails / fails |
| C1 | F7-rel | 9 | 18,200 | 34.3 | 71.3 / 106.1 / 91.8 / 109.9 | |
| R1 | F11 | 16 | 2,320 | 5.1 / 6.0 / 7.8 / 8.3 / 9.0 / 8.4 | 8.2 / 16.0 / 22.7 / 16.9 | fails / fails / holds |
| R1 | F7-rel | 33 | 34,750 | 16.9 / 5.7 / 5.0 / 7.6 / 5.7 / 5.0 | 31.3 / 76.1 / 31.8 / 79.9 | |
| R2 | F11 | 4 | 200 | 11.0 | 18.2 / 16.0 / 22.7 / 36.9 | holds / holds / fails |
| R2 | F7-rel | 48 | 59,860 | 10.8 | 61.3 / 126.1 / 81.8 / 119.9 | |
| R3 | F11 | 3 | 150 | 10.3 | 18.2 / 16.0 / 22.7 / 36.9 | fails / holds / fails |
| R3 | F7-rel | 8 | 17,010 | 34.3 (d01 34.5) | 81.3 / 126.1 / 111.8 / 129.9 | |
| R4 | F11 | 3 | 190 | 10.3 | 18.2 / 16.0 / 22.7 / 36.9 | fails / holds / fails |
| R4 | F7-rel | 6 | 21,790 | 35.5 | 91.3 / 136.1 / 131.8 / 149.9 | |
| R5 | F11 | 0 | 0 | 17.8 | 28.2 / 26.0 / 52.7 / 66.9 | fails / holds / fails |
| R5 | F7-rel | 2 | 7,300 | 55.9 | 511.3 / 636.1 / none / none | |
| R6 | F11 | 0 | 0 | 13.2 | 18.2 / 16.0 / 22.7 / 26.9 | fails / fails / fails |
| R6 | F7-rel | 9 | 18,200 | 34.3 | 71.3 / 106.1 / 91.8 / 109.9 | |
| RD | F11 | 1 | 50 | 15.5 / 8.2 / 15.9 / 14.3 / 14.0 / 12.5 | 18.2 / 16.0 / 22.7 / 16.9 | holds / holds / holds |
| RD | F7-rel | 10 | 27,400 | 28.1 / 19.5 / 9.5 / 18.8 / 9.6 / 5.9 | 61.3 / 176.1 / 61.8 / 159.9 | |

What each change did to the finding it answers:

- **R1.** d01 no longer sets the other nodes' F7-rel threshold: theirs fall to 5.0–7.6 and d01's own to 16.9 (10.8–46.9). The count rises to 33 for F7-rel (d01 10, d04 10, d05 12) and 16 for F11. Disk delay is found in 31–80 s.
- **R2.** I1 holds: no row from an excursion's start to the re-arm enters a later window. F7-rel then has 48 transitions (d01 35), because its pooled k falls to 10.8. Under C1 the rows before each onset carried φ just under k into the window and held k at 34.3; that is the ratchet, and it was also what kept the threshold above d01's slow stretches.
- **R2 and I3.** I3 fails for F11 in episode 5: k goes from 10.1 to 14.8. The rise does not come from the faulted node d02. At the refit of 11:16:10 UTC, inside the fault (11:09:34 to 11:24:35), the peer d03's own k rises from 8.1 to 15.6 and sets the pooled k. The same happens with d06 at 17:16:10, after episode 14 on d02. F11's pooled k on day 11 reaches 17.0, against 10.3 before episode 1.
- **R3.** The onset of 25 October 11:16:10 on d01 is gone; the other five of that day stand. I2 holds. Four floors were set, two of them on day 9 on d01 (φ 35.0 under a rule k of 36.0, and φ 50.1 under 31.7).
- **R4.** d01 has 3 F7-rel onsets on day 9 against 6. Suspected time rises by 20 % for F7-rel and by 27 % for F11 (40 s).
- **R5.** F7-rel's pooled k stays at 50.5–68.0 on days 7–10 and is 68.0 on day 11; it no longer falls within a day. Two disk-delay faults are found in 511 and 636 s and two are not found within 900 s. F11's k is 17.8 on days 7–10 and 28.5 on day 11 from episode 5 on.
- **R6.** F11 has no onset on days 4–10, and its detection times have a median of 20.4 s. F7-rel's transitions, suspected time and k are the same as C1's in every group of days.

## 2. RD at m = 1.25

231 refits; 136 s; peak 0.30 GB. Windows: F7-rel 8,640 rows, F11 25,920. Peer minimum 3.

### 2.1 Measures (PLAN §2)

A node-day is 8,640 intervals of exposure.

| signal | days | S-transitions | per unit d01–d06 | node-days | λ_M (per node-day) | suspected time (s) | mean (s) | share | P_A | at design size | transitions without them |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 2–3 | 1 | 0 / 0 / 1 / 0 / 0 / 0 | 9.90 | 0.101 | 280 | 280 | 0.033 % | 0.99967 | 0 | 1 |
| F11 | 4–6 | 0 | — | 17.16 | 0.000 | 0 | — | 0.000 % | 1.00000 | 0 | 0 |
| F11 | 7–10 | 1 | 0 / 0 / 0 / 1 / 0 / 0 | 22.90 | 0.044 | 50 | 50 | 0.003 % | 0.99997 | 0 | 1 |
| F7-rel | 2–3 | 3 | 0 / 1 / 0 / 2 / 0 / 0 | 9.86 | 0.304 | 5,850 | 1,950 | 0.687 % | 0.99313 | 1 | 2 |
| F7-rel | 4–6 | 14 | 3 / 3 / 3 / 4 / 1 / 0 | 17.01 | 0.823 | 23,210 | 1,658 | 1.579 % | 0.98421 | 2 | 12 |
| F7-rel | 7–10 | 10 | 3 / 1 / 0 / 4 / 2 / 0 | 22.76 | 0.439 | 27,400 | 2,741 | 1.393 % | 0.98607 | 1 | 9 |

Over days 2–10: F11 2 transitions (none at design size), 330 s, λ_M 0.040; F7-rel 27 (4 at design size), 56,460 s, λ_M 0.544, share 1.317 %.

### 2.2 The threshold in force (median per node over the hourly refits)

| signal | days | d01 | d02 | d03 | d04 | d05 | d06 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 2–3 | 15.5 | 5.0 | 15.9 | 5.0 | 7.1 | 12.5 |
| F11 | 4–6 | 15.5 | 5.6 | 15.9 | 5.0 | 7.1 | 12.5 |
| F11 | 7–10 | 15.5 | 8.2 | 15.9 | 14.3 | 14.0 | 12.5 |
| F11 | 11 | 18.7 | 11.9 | 21.4 | 14.3 | 14.0 | 10.3 |
| F7-rel | 2–3 | 18.2 | 12.5 | 5.0 | 16.0 | 5.0 | 5.0 |
| F7-rel | 4–6 | 25.7 | 19.5 | 9.5 | 18.1 | 8.9 | 5.0 |
| F7-rel | 7–10 | 28.1 | 19.5 | 9.5 | 18.8 | 9.6 | 5.9 |
| F7-rel | 11 | 31.9 | 10.7 | 9.5 | 18.8 | 9.6 | 5.9 |

- k moves in steps: it changes only when a closed excursion without a withheld row sets a new largest peak, or when the largest one leaves the 7-day record. On days 7–10 F7-rel's k is constant on d02 (19.5), d03 (9.5), d04 (18.8) and d06 (5.9). The min, median and max per group of days are in `tables/x17_report.md`.
- d01's F7-rel k reached 70.7 on days 4–6 and is 27.4–31.9 on days 7–10.
- A long suspicion leaves k as it was. d04's four F7-rel onsets of day 7 and d01's three of day 9 all crossed the same k (18.8 and 28.1).
- 40 node suspicions closed, 9 of them within 300 s; none was open at the end. Rows never trusted: d01 3,783, d04 3,117, d05 675, d02 657, d03 351, d06 0. Under C1 they were 2,218, 917, 103, 236, 373 and 0.

### 2.3 Every suspicion on days 2–10

The span runs from the onset to the re-arm (φ below 0.75 k). The size is against the model in force at the onset, over the span's rows with evidence: for F7-rel the median peer-relative residual in log units and design shifts, for F11 observed over expected retransmits against μ0, with the ratio against the peer-adjusted μ0′ beside it. None was open at the end of day 10.

| signal | unit | day | onset (UTC) | suspected (s) | k | step | size | at design size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | d03 | 2 | 18 Oct 11:02:40 | 280 | 11.0 | sweep 80 % | 3.43 (μ0′: 1.35) | |
| F7-rel | d04 | 2 | 18 Oct 17:45:30 | 1,340 | 20.0 | block 10 % | +0.095 (+0.33 Δ0) | |
| F7-rel | d04 | 3 | 19 Oct 10:54:10 | 4,430 | 16.0 | diurnal 40 %, transient | +0.397 (+1.38 Δ0) | yes |
| F7-rel | d02 | 3 | 19 Oct 20:31:20 | 80 | 13.0 | block 50 % | +0.100 (+0.35 Δ0) | |
| F7-rel | d04 | 4 | 19 Oct 22:14:30 | 1,280 | 16.0 | block 80 % | +0.196 (+0.68 Δ0) | |
| F7-rel | d02 | 4 | 19 Oct 22:30:50 | 410 | 19.5 | block 10 % | +0.144 (+0.50 Δ0) | |
| F7-rel | d04 | 4 | 19 Oct 22:44:20 | 2,640 | 16.0 | repair 50 %, transient, in repair | +0.146 (+0.51 Δ0) | |
| F7-rel | d05 | 4 | 19 Oct 23:56:40 | 150 | 5.0 | block 90 % | +0.064 (+0.22 Δ0) | |
| F7-rel | d04 | 4 | 20 Oct 09:38:10 | 960 | 16.0 | diurnal 76 % | +0.157 (+0.54 Δ0) | |
| F7-rel | d04 | 4 | 20 Oct 19:23:50 | 2,190 | 16.0 | burst 40 % | +0.141 (+0.49 Δ0) | |
| F7-rel | d02 | 4 | 20 Oct 20:00:00 | 330 | 19.7 | block 40 % | +0.137 (+0.48 Δ0) | |
| F7-rel | d03 | 5 | 20 Oct 22:16:20 | 640 | 5.0 | block 70 % | +0.920 (+3.20 Δ0) | yes |
| F7-rel | d03 | 5 | 20 Oct 22:36:40 | 20 | 5.0 | block 95 %, transient | +0.250 (+0.87 Δ0) | |
| F7-rel | d03 | 5 | 20 Oct 22:37:10 | 20 | 5.0 | block 95 % | +0.499 (+1.73 Δ0) | |
| F7-rel | d01 | 5 | 21 Oct 03:15:30 | 10,030 | 56.8 | spikes 40 % | +0.380 (+1.32 Δ0) | yes |
| F7-rel | d01 | 5 | 21 Oct 16:39:50 | 2,650 | 25.7 | block 5 % | +0.187 (+0.65 Δ0) | |
| F7-rel | d02 | 5 | 21 Oct 18:13:20 | 1,030 | 19.5 | hotspot 20 % | +0.193 (+0.67 Δ0) | |
| F7-rel | d01 | 6 | 22 Oct 16:06:10 | 860 | 27.4 | block 95 % | +0.085 (+0.30 Δ0) | |
| F7-rel | d04 | 7 | 23 Oct 01:09:50 | 560 | 18.8 | block 20 % | +0.121 (+0.42 Δ0) | |
| F7-rel | d04 | 7 | 23 Oct 11:46:40 | 810 | 18.8 | block 50 %, transient | +0.120 (+0.42 Δ0) | |
| F7-rel | d04 | 7 | 23 Oct 12:22:50 | 7,090 | 18.8 | block 40 % | +0.335 (+1.17 Δ0) | yes |
| F7-rel | d04 | 7 | 23 Oct 14:49:40 | 580 | 18.8 | diurnal 76 %, transient | +0.114 (+0.40 Δ0) | |
| F11 | d04 | 8 | 24 Oct 04:55:00 | 50 | 9.4 | block 5 % | 1.90 (μ0′: 1.52) | |
| F7-rel | d05 | 8 | 24 Oct 05:36:50 | 1,150 | 9.6 | block 90 % | +0.096 (+0.33 Δ0) | |
| F7-rel | d05 | 8 | 24 Oct 08:54:50 | 1,890 | 9.6 | diurnal 81 % | +0.181 (+0.63 Δ0) | |
| F7-rel | d02 | 8 | 24 Oct 11:18:20 | 380 | 19.5 | hotspot 20 % | +0.137 (+0.48 Δ0) | |
| F7-rel | d01 | 9 | 25 Oct 00:47:50 | 4,340 | 28.1 | block 20 % | +0.206 (+0.72 Δ0) | |
| F7-rel | d01 | 9 | 25 Oct 07:27:10 | 3,010 | 28.1 | block 5 % | +0.142 (+0.49 Δ0) | |
| F7-rel | d01 | 9 | 25 Oct 09:25:50 | 7,600 | 28.1 | block 10 % | +0.098 (+0.34 Δ0) | |

- The four at design size are the d04 slowdown of day 3, d03 on day 5, the d01 slowdown of day 5 that PLAN-14-16 §14 describes, and the d04 slowdown of day 7.
- The risk named in expectation 8 occurred: at k = 5.0 d05 has one onset on day 4 and d03 three on day 5.
- Day 10 has no F7-rel onset.

### 2.4 Day 11: the 22 episodes

The eight claimed faults (the faulted unit; φ stood at 0.0–0.4 at each fault's start, and no signal was in S at a start):

| ep | signal | load | node | k at onset | T_D (s) | limit (s) | time to trust (s) | node suspicion (s) | k at the first refit after the re-arm | faulted rows in later windows |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | F11 | 60 | d01 | 9.9 | 18.2 | 60 | 86 | 970 | 9.9 | 0 |
| 5 | F11 | 60 | d02 | 10.5 | 16.0 | 60 | 95 | 980 | 10.5 | 0 |
| 11 | F11 | 85 | d01 | 18.7 | 22.7 | 60 | 100 | 980 | 18.7 | 0 |
| 14 | F11 | 85 | d02 | 11.9 | 16.9 | 60 | 86 | 970 | 11.9 | 0 |
| 2 | F7-rel | 60 | d03 | 9.5 | 61.3 | 600 | 210 | 1,050 | 9.5 | 0 |
| 7 | F7-rel | 60 | d04 | 18.8 | 176.1 | 600 | 525 | 1,250 | 18.8 | 0 |
| 12 | F7-rel | 85 | d03 | 9.5 | 61.8 | 600 | 811 | 1,650 | 9.5 | 0 |
| 16 | F7-rel | 85 | d04 | 18.8 | 159.9 | 600 | 149 | 890 | 18.8 | 0 |

- Under C1 the same faults took 18.2, 16.0, 22.7 and 36.9 s (F11) and 71.3, 106.1, 91.8 and 109.9 s (F7-rel). The disk-delay faults on d04 are slower under RD (176 and 160 s) because d04's own k is 18.8 against C1's pooled 11.3–12.1.
- No faulted row is in a later window: under C1, 1 to 3 rows per network fault and 7 to 10 per disk-delay fault were.
- d01's F11 k rose from 9.9 to 18.7 between episode 1 and episode 11. Its faulted rows are not the cause (none is in a window, and k was 9.9 at the first refit after episode 1's re-arm). Which closed excursion raised it was not examined.
- **The other 14 episodes.** Neither signal went into S on the faulted node in any of them. No other unit had an onset inside any of the 22 fault windows. The full table is in `tables/x17_report.md`. **Outside the fault windows three short F11 onsets fall on day 11, in this run too: d03 at 10:59:10 UTC (80 s), d01 at 13:40:50 (40 s) and d06 at 16:45:50 (70 s) (erratum).**

### 2.5 The checks on the rules

- **I1 holds.** 31 long node suspicions over the run (23 on days 2–10, 8 on day 11). The rows withdrawn before the onset number 2–3 per network fault, 7–18 per disk-delay fault and 3–320 per long suspicion on healthy days.
- **I2 holds.** No onset falls on a first row after a refit.
- **I3 holds** in all eight claimed faults, each with a long suspicion.

## 3. Trade-off over m (RD; for information)

| m | F11: k, median per node, days 7–10 | transitions | λ_M | share | median T_D (s) | F7-rel: k | transitions | λ_M | share | median T_D (s) | T_D (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 6.6–11.2 | 4 | 0.175 | 0.033 % | 17.5 | 5.0–15.4 | 28 | 1.230 | 3.055 % | 58.9 | 51.3 / 66.1 / 51.8 / 69.9 |
| **1.25** | 8.2–15.9 | **1** | 0.044 | 0.003 % | 17.5 | 5.9–28.1 | **10** | 0.439 | 1.393 % | 110.8 | 61.3 / 176.1 / 61.8 / 159.9 |
| 1.5 | 9.8–20.8 | 0 | 0.000 | 0.000 % | 22.5 | 7.1–37.3 | 7 | 0.308 | 1.267 % | 170.8 | 71.3 / 296.1 / 81.8 / 259.9 |
| 2 | 13.1–32.9 | 0 | 0.000 | 0.000 % | 27.5 | 9.8–85.7 | 2 | 0.088 | 0.415 % | 320.8 | 101.3 / 596.1 / 101.8 / 539.9 |

- All eight claimed faults are within their limits at every m, and I1 to I3 hold at every m. F11's four times are 18.2, 16.0, 22.7 and 16.9 s at m = 1 and 1.25; 18.2, 16.0, 32.7 and 26.9 s at 1.5; 28.2, 26.0, 52.7 and 26.9 s at 2.
- The bar is stated at m = 1.25. For information only: at m = 1.5 F7-rel has 7 transitions and a share of 1.267 %, and at m = 2 it has 2 and 0.415 %, with the slowest disk-delay fault at 596 s.
- **Beside it, the frozen curves' over k** (quoted from EXPLORE-16's replication, not recomputed: uncapped, CUSUM restarted at each baseline, F11 with A1; alarms on days 7–10 per node-day of exposure):

| k | F11: alarms | λ_M | median T_D (s) | F7-rel: alarms | λ_M | median T_D (s) |
| --- | --- | --- | --- | --- | --- | --- |
| 10 | 11 | 0.480 | 14.3 | 38 | 1.664 | 58.9 |
| 15 | 1 | 0.044 | 16.4 | 22 | 0.963 | 83.9 |
| 20 | 0 | 0.000 | 16.4 | 12 | 0.525 | 113.9 |
| 40 | 0 | 0.000 | 36.4 | 9 | 0.394 | 228.9 |
| 50 | 0 | 0.000 | 37.5 | 5 | 0.219 | 283.9 |
| 100 | 0 | 0.000 | 76.4 | 5 | 0.219 | 573.9 |

  At m = 1.25 RD's F11 point (0.044, 17.5 s) lies on the frozen curve (k = 15: 0.044, 16.4 s). Its F7-rel point (0.439, 110.8 s) lies between the frozen k = 20 (0.525, 113.9 s) and k = 40 (0.394, 228.9 s). The counts are not like for like: RD is capped and re-arms at 0.75 k.

## 4. The expectations of PLAN §5, items 1 to 8

| | Expectation | Result | Held? |
| --- | --- | --- | --- |
| 1 | Replication is exact | Identical on every row; the kill test's registered records reproduced on both arms | yes |
| 2 | R1 alone: quiet nodes' k falls to 5–15 | F7-rel 5.0–7.6 on d02–d06 (medians, days 7–10) | yes |
| | d01's stays above 30 | median 16.9, range 10.8–46.9 | **no** |
| | F7-rel's onsets on days 7–10 do not fall (8–14) | 33 | **no**: they do not fall, but they are far above the range |
| | Disk delay in under 100 s | 31.3, 76.1, 31.8 and 79.9 s | yes |
| 3 | R2 alone: I1 holds | holds | yes |
| | I3 holds | fails in episode 5 (F11 k 10.1 to 14.8, a factor of 1.465), through a peer's k | **no** |
| | F11's k on day 11 stays within 10 % of its value before episode 1 | 10.3 before episode 1; up to 17.0 later | **no** |
| 4 | R3 alone: one onset fewer, d01 on 25 October at 11:16:10 | 8 against 9; that onset is the one gone | yes |
| 5 | R4 alone: d01's onsets on day 9 fall from 6 to 2–3 | 3 | yes |
| | Suspected time on days 7–10 rises by less than half | F7-rel +20 % (18,200 to 21,790 s); F11 +27 % (150 to 190 s) | yes |
| 6 | R5 alone: F7-rel's pooled k stays at 50–70 on days 7–10 | 50.5–68.0 | yes |
| | Its onsets fall to 1–4 | 2 | yes |
| | The disk-delay faults take 400–700 s | 511 and 636 s; two not detected within 900 s | **no** for two of four |
| 7 | R6 alone: F11 no onset and a median of 20.4 s | no onset on days 7–10; median 20.4 s | yes |
| 8 | RD, days 7–10: F11 0–2 transitions | 1 | yes |
| | F7-rel 2–6 | 10 | **no** |
| | Suspected share under 0.6 % | F11 0.003 %; F7-rel 1.393 % | **no** for F7-rel |
| | Network faults in 15–40 s | 16.0–22.7 s | yes |
| | Disk delay in 60–400 s | 61.3–176.1 s | yes |
| | The bar is met | not met (D2, F7-rel) | **no** |
| | Risk: at k = 5 a quiet node alarms on small excursions in its first days | d05 once on day 4 and d03 three times on day 5, at k = 5.0 | occurred |

## 5. Reading (decides nothing)

- **F11 under RD does what the plan asked.** One short transition on days 7–10, four network faults in 16–23 s, and no faulted row in a later window.
- **F7-rel fails D2 with the count spread over four nodes.** d04 has 4, d01 3, d05 2 and d02 1. Under C1, d01 had 7 of 9.
- **Two of the fixes pull against the alarm count.** Each of R1 and R2 alone raises F7-rel's count several times over (33 and 48 against 9), because each removes something that held thresholds high: the noisiest node's k for everyone, and the pre-onset rows in the window. R5 alone lowers it to 2 by keeping a pooled k of 50–68, at which two disk-delay faults are missed. In RD, R5's record is per node and excludes every excursion that held a long suspicion, so a node's k stays where its short excursions put it (5.9–28.1), and its long slow stretches cross it again.
- **I3 measures the faulted unit only.** In the run of R2 alone a network fault raised a peer's threshold while the fault was on, and with a pooled k that reached the faulted unit. Under R1 the peer's rise stays with the peer. Whether peers' records should hold what they saw during another node's fault is not something this plan defines.
- **The trade-off is where the frozen curves' is for F7-rel.** RD's point at m = 1.25 sits on the frozen curve between k = 20 and k = 40. For this signal the gain of the dynamic design is that it needs no training days, not a better operating point.

## 6. For the next sessions

- **Session 3 must not run** until the author's freeze note is in the plan and the tag exists (PLAN §3 item 6). The bar is not met, so the next step is the author's under item 7: a revision by dated note with a full re-run, or the plan stops.
- **If RD is frozen as it is or revised**, H2's limits take "twice RD's development value on days 7–10". Today's values are λ_M 0.044 (F11) and 0.439 (F7-rel), and shares 0.003 % and 1.393 %.
- **The kill-test path is tested as far as it may be.** The frozen replication ran on both arms with this script. The dynamic loop was run on three nodes with a peer minimum of 2 only as a crash test, on the first two days of the confirmatory archive, and its output was not read. RD has not been run on the kill-test tables.
- **For the kill-test run by arguments alone:** `--archive killtest --arm dedicated --nodes 3 --peer-min 2 --changes RD --m 1.25 --out <explore-18 folder> --label 18`. The censor there is 300 s, so `report` shows the disk-delay limit as 300 s (§11 point 11). The frozen trade-off table is quoted only for the confirmatory archive.
- **For the review (session 4).** The readings under "How the plan was carried out" are where a reviewer may disagree, most of all items 2, 5, 6 and 7. `x17_selfcheck.py` shares no loop code with `x17_rd.py`, but the same author wrote both.
- **To recompute:** each run takes 2–6 minutes and 0.3 GB; `replicate-c1` needs EXPLORE-16's saved run, which exists on this laptop only.

---

# Revision 1: RD with R7 (added 3 December 2026 UTC; exploratory, decides nothing)

**Run 2026-12-03 23:34 to 23:48 UTC** (the continuation of session 2). The author revised RD once under PLAN §3 item 7 by the note recorded word for word as PLAN §12 (`1f4f383`), before any script change or computation for it. The script with R7 as a switch was committed at `c160f45` after the replication below and before the first run with R7 on. Full tables: `tables/x17r7_report.md` and `tables/x17r7_summary.json`. Everything above this section is the first run and is unchanged. Nothing was tagged. These are development numbers: R7 was chosen after EXPLORE-17's results on this archive were read, so they are not evidence for RD.

**R7, for F7-rel only.** The design shift of its CUSUM is 2 Δ0 (0.5754 log units). The clip stays 3 where the standardised design shift d = (1 − ρ) · 2Δ0 / σ_u is at most 3, and is d/2 + 4.5/d above it. Everything else is RD as run. "RD" below means RD with R7.

## R1.1 The bar (PLAN §3 item 5), RD with R7 at m = 1.25

**The bar is met.** Freezing is the author's decision (PLAN §3 item 6).

| condition | F11 | F7-rel |
| --- | --- | --- |
| D1. Claimed faults within the limit (network 60 s, disk delay 600 s) | 18.2, 16.0, 22.7 and 16.9 s: met | 21.3, 86.1, 21.8 and 89.9 s: met |
| D2. S-transitions on days 7–10 no more than C1 had | 1 against 3: met | 7 against 9: met |
| D2. Suspected-time share on days 7–10 at most 1 % | 0.003 % (50 s): met | 0.446 % (8,770 s): met |
| D3. I1 | holds: 24 long node suspicions, no row from an excursion's start to the re-arm in any later window or record | |
| D3. I2 | holds: no onset falls on a first row after a refit | |
| D3. I3 | holds: k at the first refit after the re-arm is 1.000 times k at the onset in all eight claimed faults; all eight suspicions were long | |

Three of F7-rel's seven transitions on days 7–10 are at design size; without them there are 4.

## R1.2 Replication and how R7 was carried out

- **With R7 off the script reproduces RD's saved run** at m = 1.25 on every row and unit: increments, φ, state, k, calibrating flag, trusted rows, excursion starts and window membership (130 s, 0.31 GB). It also still equals EXPLORE-16's saved run with every change off.
- **Off is ktlib's own function.** With the switch off the loop calls `cusum.cont_increments` as before. With it on it calls a copy of that function with the clip per row. On random data with d at most 3 and the registered design shift, the copy equals the original exactly (200 cases).
- **The clip is two-sided,** as the registered one is: the standardised innovation is cut at ± the clip. The note states the upper side only.
- **d and the clip are per row.** σ_u is per load bin, so d differs by bin; the clip follows the row's d. The 3 and the 4.5 are the registered clip c and c²/2.
- **The threshold rule sees R7 too:** the in-sample replay behind M_u uses the same increments.
- **"At design size"** stays at Δ0, and F7-rel's sizes below are still given in Δ0.
- **Self-check.** `x17_selfcheck.py` on RD with R7 at m = 1.25: no difference in φ, the state, the trusted rows, the live record or k at any of the 2,772 unit-refits. It takes the increments as saved, so it does not check R7's arithmetic. The comparison with ktlib above covers d at most 3; above 3 the copy was checked on a small example only (rows at the clip add 4.500 nats at d = 9.2 and 23.0).
- **Runs.** R7 alone on C1 133 s; RD with R7 157 s at m = 1.25 and 216–217 s at m = 1, 1.5 and 2; peak 0.31 GB.

**Deviations from the note: none.** One slip, corrected before anything was pushed: the first commit of §12 dated the note 4 December; the clock read 3 December 23:33 UTC, and the commit was amended.

## R1.3 Against C1 and against RD without R7 (m = 1.25, days 7–10)

| run | signal | transitions | per unit d01–d06 | suspected time (s) | share | k, median per node | detection times (s) | I1 / I2 / I3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | F7-rel | 9 | 7 / 0 / 0 / 1 / 1 / 0 | 18,200 | 0.925 % | 34.3 (pooled) | 71.3 / 106.1 / 91.8 / 109.9 | fails / fails / fails |
| R7 alone on C1 | F7-rel | 6 | 3 / 0 / 0 / 3 / 0 / 0 | 7,130 | 0.363 % | 14.9 (pooled) | 41.3 / 56.1 / 51.8 / 69.9 | fails / holds / fails |
| RD without R7 | F7-rel | 10 | 3 / 1 / 0 / 4 / 2 / 0 | 27,400 | 1.393 % | 28.1 / 19.5 / 9.5 / 18.8 / 9.6 / 5.9 | 61.3 / 176.1 / 61.8 / 159.9 | holds / holds / holds |
| **RD with R7** | F7-rel | **7** | 3 / 1 / 0 / 3 / 0 / 0 | 8,770 | 0.446 % | 15.4 / 8.6 / 5.0 / 14.8 / 11.3 / 5.0 | 21.3 / 86.1 / 21.8 / 89.9 | holds / holds / holds |
| RD without R7 | F11 | 1 | 0 / 0 / 0 / 1 / 0 / 0 | 50 | 0.003 % | 15.5 / 8.2 / 15.9 / 14.3 / 14.0 / 12.5 | 18.2 / 16.0 / 22.7 / 16.9 | |
| **RD with R7** | F11 | **1** | 0 / 0 / 0 / 1 / 0 / 0 | 50 | 0.003 % | 15.5 / 8.2 / 15.9 / 14.0 / 14.1 / 12.5 | 18.2 / 16.0 / 22.7 / 16.9 | |

- F11's increments are untouched. Its thresholds differ slightly on d04 and d05 (14.0 and 14.1 against 14.3 and 14.0) because node-level withholding follows F7-rel's suspicions; its transition, suspected time and detection times are the same.
- R7 alone on C1 has 16 F7-rel transitions on days 2–10 against C1's 18, and its pooled k is 7.9–30.6 on days 7–10. In that run I3 still fails for F11 in episode 5 (the peer effect of §1 above), and F11's third network fault takes 32.7 s against 22.7 s.

## R1.4 Measures (PLAN §2), RD with R7 at m = 1.25

| signal | days | S-transitions | per unit d01–d06 | node-days | λ_M (per node-day) | suspected time (s) | mean (s) | share | P_A | at design size | transitions without them |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 2–3 | 1 | 0 / 0 / 1 / 0 / 0 / 0 | 9.90 | 0.101 | 280 | 280 | 0.033 % | 0.99967 | 0 | 1 |
| F11 | 4–6 | 0 | — | 17.16 | 0.000 | 0 | — | 0.000 % | 1.00000 | 0 | 0 |
| F11 | 7–10 | 1 | 0 / 0 / 0 / 1 / 0 / 0 | 22.90 | 0.044 | 50 | 50 | 0.003 % | 0.99997 | 0 | 1 |
| F7-rel | 2–3 | 3 | 0 / 1 / 0 / 2 / 0 / 0 | 9.86 | 0.304 | 3,990 | 1,330 | 0.468 % | 0.99532 | 2 | 1 |
| F7-rel | 4–6 | 10 | 5 / 2 / 1 / 1 / 1 / 0 | 17.01 | 0.588 | 13,180 | 1,318 | 0.897 % | 0.99103 | 4 | 6 |
| F7-rel | 7–10 | 7 | 3 / 1 / 0 / 3 / 0 / 0 | 22.76 | 0.308 | 8,770 | 1,254 | 0.446 % | 0.99554 | 3 | 4 |

Over days 2–10: F11 2 transitions (none at design size), 330 s, λ_M 0.040; F7-rel 20 (9 at design size), 25,940 s, λ_M 0.403, share 0.605 %. Without R7 F7-rel had 27 (4 at design size) and 56,460 s.

**The threshold in force** (median per node over the hourly refits):

| signal | days | d01 | d02 | d03 | d04 | d05 | d06 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 7–10 | 15.5 | 8.2 | 15.9 | 14.0 | 14.1 | 12.5 |
| F11 | 11 | 18.6 | 11.8 | 21.4 | 14.0 | 14.1 | 10.4 |
| F7-rel | 2–3 | 14.9 | 8.0 | 5.0 | 12.5 | 5.0 | 5.0 |
| F7-rel | 4–6 | 15.2 | 8.6 | 5.0 | 12.5 | 9.7 | 5.0 |
| F7-rel | 7–10 | 15.4 | 8.6 | 5.0 | 14.8 | 11.3 | 5.0 |
| F7-rel | 11 | 15.4 | 9.5 | 5.0 | 14.8 | 11.3 | 5.0 |

On days 7–10 F7-rel's k ranges over 15.4–19.9 on d01, 8.6–12.5 on d02, 5.0–5.2 on d03, 12.5–14.8 on d04, 9.7–11.3 on d05 and is 5.0 on d06. 33 node suspicions closed over the run, 9 of them within 300 s; none was open at the end. Rows never trusted: d01 2,000, d04 1,476, d02 369, d03 250, d05 0, d06 0.

## R1.5 The standardised design shift d of F7-rel, per node

d = (1 − ρ) · 2Δ0 / σ_u in force, over the rows with evidence: min / median / max, and the share of rows with d above 3 (where the clip is widened).

| days | d01 | d02 | d03 | d04 | d05 | d06 | largest clip | rows with d of 6 or more |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2–3 | 0.33 / 1.18 / 2.11; 0 % | 1.55 / 3.08 / 4.40; 55 % | 1.55 / 3.43 / 5.87; 72 % | 1.07 / 2.54 / 6.12; 8 % | 1.23 / 3.48 / 5.55; 70 % | 1.43 / 3.44 / 5.32; 74 % | 3.80 | 86 |
| 4–6 | 0.68 / 1.69 / 2.72; 0 % | 1.07 / 3.82 / 5.76; 79 % | 1.66 / 4.48 / 7.34; 89 % | 1.13 / 3.14 / 4.33; 59 % | 1.59 / 4.16 / 6.54; 84 % | 1.75 / 4.37 / 6.70; 87 % | 4.28 | 5,777 |
| 7–10 | 0.53 / 1.44 / 2.73; 0 % | 0.83 / 3.29 / 5.81; 61 % | 1.73 / 4.76 / 6.85; 85 % | 0.86 / 2.77 / 4.37; 39 % | 1.11 / 3.41 / 6.47; 70 % | 1.59 / 4.70 / 6.73; 90 % | 4.08 | 8,273 |
| 11 | 0.74 / 1.27 / 1.65; 0 % | 2.10 / 2.75 / 3.81; 30 % | 1.59 / 3.07 / 3.92; 56 % | 1.57 / 2.41 / 3.38; 17 % | 1.17 / 2.94 / 3.82; 45 % | 1.64 / 2.65 / 3.66; 20 % | 3.11 | 0 |

- d01 never has d above 3; its noise is the largest (median d 1.2–1.7). On d02, d03, d05 and d06 most rows have d above 3, so the widened clip acts on most of their rows.
- 8,273 rows of days 7–10 (4.2 % of 196,651) have d of 6 or more. Under a clip of 3 they could add no evidence; they are on d03, d05 and d06.
- With d above 3 a row at the clip adds 4.5 nats, which is 1.95 φ. A threshold of k = 5 is then crossed by three consecutive rows at the clip.

## R1.6 Every suspicion on days 2–10, RD with R7

| signal | unit | day | onset (UTC) | suspected (s) | k | step | rows with evidence | size | at design size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F7-rel | d02 | 2 | 18 Oct 03:32:00 | 10 | 5.0 | block 50 % | 1 | +2.605 (+9.05 Δ0) | |
| F11 | d03 | 2 | 18 Oct 11:02:40 | 280 | 11.0 | sweep 80 % | 28 | 3.43 (μ0′: 1.35) | |
| F7-rel | d04 | 2 | 18 Oct 17:39:20 | 750 | 16.4 | block 20 % | 46 | +0.422 (+1.47 Δ0) | yes |
| F7-rel | d04 | 3 | 19 Oct 10:53:40 | 3,230 | 12.5 | diurnal 47 % | 313 | +0.507 (+1.76 Δ0) | yes |
| F7-rel | d01 | 4 | 19 Oct 21:28:10 | 410 | 14.9 | block 60 % | 41 | +0.236 (+0.82 Δ0) | |
| F7-rel | d04 | 4 | 19 Oct 22:13:50 | 610 | 12.5 | block 80 % | 61 | +0.365 (+1.27 Δ0) | yes |
| F7-rel | d05 | 4 | 19 Oct 23:56:40 | 60 | 5.0 | block 90 % | 3 | +2.499 (+8.69 Δ0) | |
| F7-rel | d03 | 5 | 20 Oct 22:16:30 | 560 | 5.0 | block 70 % | 33 | +0.996 (+3.46 Δ0) | |
| F7-rel | d01 | 5 | 21 Oct 02:58:00 | 8,750 | 15.1 | spikes 40 %, transient | 873 | +0.661 (+2.30 Δ0) | yes |
| F7-rel | d01 | 5 | 21 Oct 16:34:10 | 1,280 | 14.9 | block 5 %, transient | 126 | +0.312 (+1.08 Δ0) | yes |
| F7-rel | d01 | 5 | 21 Oct 17:04:00 | 240 | 14.9 | block 30 % | 24 | +0.246 (+0.85 Δ0) | |
| F7-rel | d02 | 5 | 21 Oct 18:09:50 | 70 | 8.6 | hotspot 20 % | 7 | +0.230 (+0.80 Δ0) | |
| F7-rel | d02 | 5 | 21 Oct 18:13:00 | 640 | 8.6 | hotspot 20 % | 64 | +0.399 (+1.39 Δ0) | yes |
| F7-rel | d01 | 6 | 22 Oct 16:03:10 | 560 | 14.9 | block 95 % | 56 | +0.615 (+2.14 Δ0) | |
| F7-rel | d04 | 7 | 23 Oct 12:20:30 | 3,820 | 12.5 | block 40 % | 382 | +0.367 (+1.28 Δ0) | yes |
| F7-rel | d04 | 7 | 23 Oct 13:30:10 | 320 | 12.5 | diurnal 63 % | 32 | +0.303 (+1.05 Δ0) | |
| F7-rel | d04 | 7 | 23 Oct 13:40:10 | 1,650 | 12.5 | diurnal 47 % | 163 | +0.318 (+1.10 Δ0) | yes |
| F11 | d04 | 8 | 24 Oct 04:55:00 | 50 | 9.3 | block 5 % | 5 | 1.90 (μ0′: 1.52) | |
| F7-rel | d02 | 8 | 24 Oct 11:13:00 | 560 | 8.6 | hotspot 20 % | 56 | +0.372 (+1.29 Δ0) | |
| F7-rel | d01 | 9 | 25 Oct 00:46:40 | 710 | 18.7 | block 20 % | 71 | +0.424 (+1.47 Δ0) | yes |
| F7-rel | d01 | 9 | 25 Oct 01:40:40 | 570 | 18.0 | diurnal 76 % | 57 | +0.259 (+0.90 Δ0) | |
| F7-rel | d01 | 9 | 25 Oct 07:32:30 | 1,150 | 19.8 | block 70 % | 115 | +0.223 (+0.78 Δ0) | |

- **Sizes.** Of F7-rel's 20 suspicions, 5 have a size below Δ0 (0.78–0.90 Δ0); without R7 22 of 27 did (0.22–0.87 Δ0). Fifteen are at or above Δ0, and nine of those also last 600 s or more, which is the plan's "at design size".
- **d04's slowdown of 23 October** is three transitions here (12:20:30, 13:30:10 and 13:40:10; 5,790 s together). Without R7 it was one span of 7,090 s, with three shorter ones around it.
- **Days 7–10:** d04 3 (all on 23 October), d01 3 (all on 25 October), d02 1. d03, d05 and d06 have none; day 10 has none.
- **The risk the note names occurred on days 2 and 4, not on days 7–10:** d02 with one row of evidence (10 s) and d05 with three (60 s), both at k = 5.0 and with sizes near 9 Δ0.

## R1.7 The eight claimed faults, RD with R7

φ stood at 0.0 at each fault's start and no signal was in S at a start.

| ep | signal | load | node | k at onset | T_D (s) | limit (s) | time to trust (s) | node suspicion (s) | k at the first refit after the re-arm | faulted rows in later windows |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | F11 | 60 | d01 | 9.9 | 18.2 | 60 | 76 | 960 | 9.9 | 0 |
| 5 | F11 | 60 | d02 | 10.6 | 16.0 | 60 | 95 | 980 | 10.6 | 0 |
| 11 | F11 | 85 | d01 | 18.6 | 22.7 | 60 | 100 | 980 | 18.6 | 0 |
| 14 | F11 | 85 | d02 | 11.8 | 16.9 | 60 | 86 | 970 | 11.8 | 0 |
| 2 | F7-rel | 60 | d03 | 5.0 | 21.3 | 600 | 70 | 950 | 5.0 | 0 |
| 7 | F7-rel | 60 | d04 | 14.8 | 86.1 | 600 | 95 | 910 | 14.8 | 0 |
| 12 | F7-rel | 85 | d03 | 5.0 | 21.8 | 600 | 21 | 900 | 5.0 | 0 |
| 16 | F7-rel | 85 | d04 | 14.8 | 89.9 | 600 | 19 | 830 | 14.8 | 0 |

- The disk-delay faults on d03, at k = 5.0, are found in 21 and 22 s; those on d04, at k = 14.8, in 86 and 90 s. Without R7 they took 61, 176, 62 and 160 s.
- Time to trust after disk delay is 19–95 s, against 149–811 s without R7.
- **The other 14 episodes.** Neither signal went into S on the faulted node in any of them, and no other unit had an onset inside any of the 22 fault windows (`tables/x17r7_report.md`). **Outside the fault windows three short F11 onsets fall on day 11: d03 at 10:59:10 UTC (80 s), d01 at 13:40:50 (40 s) and d06 at 16:45:50 (70 s) (erratum).**
- **I1** holds (24 long node suspicions: 16 on days 2–10 and 8 on day 11; 2–3 rows withdrawn before the onset per network fault, 3–9 per disk-delay fault, 3–430 on healthy days). **I2** holds (no onset on a first row after a refit). **I3** holds in all eight. Two R3 floors were set, both on day 2 on d01.

## R1.8 Trade-off over m, RD with R7 (for information)

| m | F11: k, median per node, days 7–10 | transitions | λ_M | share | median T_D (s) | F7-rel: k | transitions | λ_M | share | median T_D (s) | T_D (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 6.5–11.3 | 4 | 0.175 | 0.032 % | 17.5 | 5.0–12.3 | 10 | 0.439 | 0.486 % | 45.8 | 21.3 / 76.1 / 21.8 / 69.9 |
| **1.25** | 8.2–15.9 | **1** | 0.044 | 0.003 % | 17.5 | 5.0–15.4 | **7** | 0.308 | 0.446 % | 53.9 | 21.3 / 86.1 / 21.8 / 89.9 |
| 1.5 | 9.8–20.8 | 1 | 0.044 | 0.002 % | 22.5 | 5.9–24.3 | 6 | 0.264 | 0.354 % | 65.6 | 31.3 / 106.1 / 21.8 / 99.9 |
| 2 | 13.1–32.9 | 0 | 0.000 | 0.000 % | 27.5 | 7.8–54.0 | 3 | 0.132 | 0.311 % | 85.8 | 41.3 / 136.1 / 41.8 / 129.9 |

- All eight claimed faults are within their limits at every m, and I1 to I3 hold at every m. F11's times are those of §3 above.
- F7-rel's count falls from 10 to 3 as m goes from 1 to 2, while the suspected share stays at 0.31–0.49 % and the slowest disk-delay fault goes from 76 to 136 s. Without R7 the same range of m gave 28 to 2 transitions and 70 to 596 s.
- **Beside the frozen curves' over k** (the table of §3 above, quoted from EXPLORE-16): at m = 1.25 RD's F7-rel point is λ_M 0.308 with a median of 53.9 s. The frozen curves, which use the registered design shift, need k = 40 for λ_M 0.394, at a median of 228.9 s, and at k = 10 (58.9 s) have λ_M 1.664. The two are not like for like: RD is capped, re-arms at 0.75 k, and under R7 tests for a larger shift.

## R1.9 The expectations of PLAN §12 (RD with R7 at m = 1.25, days 7–10)

| Expectation | Result | Held? |
| --- | --- | --- |
| F7-rel: 1–3 transitions | 7 | **no** |
| among them d04's slowdown of 23 October | it is among them, as three transitions (12:20:30, 13:30:10, 13:40:10) | yes |
| suspected share 0.3–0.6 % | 0.446 % | yes |
| k at 5–10 on d02–d06 | medians 8.6, 5.0, 14.8, 11.3 and 5.0 | **no** for d04 and d05 |
| k under 20 on d01 | 15.4–19.9 | yes |
| Disk-delay faults detected in 20–60 s | 21.3 and 21.8 s on d03; 86.1 and 89.9 s on d04 | **no** for d04's two |
| F11: 0–2 transitions | 1 | yes |
| Network faults in 15–40 s | 16.0, 16.9, 18.2 and 22.7 s | yes |
| The bar is met | met | yes |
| Risk: at k = 5 a quiet node alarms on a few consecutive rows at the clip | d02 on day 2 (1 row) and d05 on day 4 (3 rows); none on days 7–10 | occurred, outside days 7–10 |

## R1.10 Reading (decides nothing)

- **R7 does what the note's reason says.** Suspicions below one design shift fall from 22 of 27 to 5 of 20, and the five left are at 0.78–0.90 Δ0. The suspected share falls by two thirds.
- **The count falls less than expected** because the slow stretches that remain are real shifts above Δ0, and each breaks into several transitions: d04's on 23 October into three, d01's on 25 October into three. Seven transitions on days 7–10 come from three node-days.
- **The margin under the bar is two transitions.** D2's count is 7 against a limit of 9; the share has more room (0.446 % against 1 %).
- **d04's thresholds decide the slower detections.** Its k of 14.8 comes from its own record, and its two disk-delay faults take 86 and 90 s against 21 s on d03 at k = 5.
- **This archive can no longer test R7.** It was chosen from this archive's results, and the author's disclosure in §12 covers the fault sizes on both archives.

## R1.11 For the next sessions

- **Nothing is tagged.** Session 3 runs only after the author's freeze note is in the plan and the tag exists.
- **If RD with R7 is frozen as it stands,** H2's "twice RD's development value on days 7–10" takes λ_M 0.044 (F11) and 0.308 (F7-rel), and shares 0.003 % and 0.446 %. With the floors of §4 that gives limits of 0.25 and 0.616 per node-day, and 0.5 % and 0.892 %.
- **The kill-test command now needs the switch:** `--archive killtest --arm dedicated --nodes 3 --peer-min 2 --changes RD --r7 --m 1.25 --out <explore-18 folder> --label 18`, and `report --r7`. `--changes RD` alone is RD without R7.
- **RD with R7 has not been run on the kill-test tables,** and the R7 path has not been run on three nodes.
- **For the review.** Points a reviewer may dispute: the two-sided clip, d and the clip per row, and that the self-check does not cover R7's arithmetic.
- **PLAN §3 item 7 allows one more revision.**

---

# The freeze of RD and the two checks before the tag (added 4 December 2026 UTC)

The author froze RD by the note recorded as PLAN §13 (`a9a5901`): R1–R7, m = 1.25, `sigphi/tests/x17_rd.py` run with `--changes RD --r7`. The commit that adds this section carries the tag `rd-frozen`. Nothing above this section is changed.

- **The frozen script.** `x17_rd.py` at the tag is byte for byte the file of `c160f45` and of `c14394c`; it has not changed since before the first run with R7 on.
- **H2's development values** (days 7–10): λ_M 0.044 (F11) and 0.308 (F7-rel) per node-day; shares 0.003 % and 0.446 %. Limits on each arm: λ_M 0.25 and 0.616; shares 0.5 % and 0.892 %.
- **The second revision is not used.**

**Check 1, R7's arithmetic on the whole run: pass.** `sigphi/tests/x17_r7check.py increments` (committed at `d844a6d` before its run) does not import `x17_rd.py`. It rebuilds F7-rel's residuals of the saved run of RD with R7 at m = 1.25 from the grid and the saved refits, with the curves evaluated by ktlib's `Curve.predict`, and computes the innovation, the bin, σ, d, the clip and the increment in scalar Python from §12's text.

| | |
| --- | --- |
| rows with a saved increment | 469,683 |
| rows with a recomputed increment | 469,683, the same rows |
| largest absolute difference | 1.4 × 10⁻¹⁴ nats (tolerance 10⁻⁹, set before the run) |
| rows with d above 3 | 263,172 (d01 0, d02 49,770, d03 64,206, d04 29,446, d05 56,504, d06 63,246); largest difference the same |
| of these, innovation beyond ±3 | 4,992; 1,031 at the upper clip |
| rows with d of 6 or more | 14,136 |
| largest increment | 4.5 nats |
| d over the run | 0.33–7.34; equal to the saved d on every row |

This closes the gap named in R1.2 above (the self-check did not cover R7's arithmetic, and d above 3 had been compared on a small example only).

**Check 2, the three-node path with R7: pass, on the whole archive.** `x17_rd.py run --archive confirm --arm dedicated --nodes 3 --peer-min 2 --changes RD --r7 --m 1.25` on days 2–11 ran to the end (exit code 0, `summary.json` written, 63 s). Its output was not read and is not reported.

**Deviation, accepted by the author on 4 December 2026 (PLAN §13's dated line).** The note ordered check 2 on the first two days. `x17_rd.py` has no argument to limit days, so a copy of the grid cut to days 2–3 was used first. That run stopped with exit code 1: the three-node walk finished, and the measures code then raised an `IndexError` at line 987 on the day group 4–6, which the cut copy does not hold. Only the traceback was read. The author replaced "the first two days" by the whole archive; the mode `crash3-full` was added to the check script at `967127e` before its run. The failure belongs to the two-day cut; an archive that holds every day of its groups does not meet it.

**For session 3.** The tagged script is run by arguments alone: `--changes RD --r7`, and `report --r7`. RD with R7 has still not been run on the kill-test tables.
