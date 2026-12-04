# EXPLORE-18: the revised dynamic design (RD), the held-out check on the kill-test archive — results (exploratory, labelled; decides nothing)

## Erratum after the independent review, 2026-12-04 (`REVIEW-17-18.md`, commit `1472d17`)

**What was wrong.** Two things the report left out. The review rebuilt the walk from the plan and found every number of this report as reported, on every row of both arms at every m (`REVIEW-17-18.md` §2). It added how the one onset behind "I2 holds" on the dedicated arm arose (§3.1), and one onset of day 8 that lies outside the fault windows and was in no table (§3.2). Nothing was re-run for this erratum: the figures below are the review's. No number of the report changes. The verdict stands: RD does not carry over, on H2 for F7-rel's λ_M on the dedicated arm.

1. **The one onset on a first row after a refit comes from the end of calibration.** It is d03's F7-rel onset of 3 October 04:16:10 UTC (day 2; the first row of the table in §1.2).
   - At the refit of 02:16:10 the unit was calibrating (1,741 window rows) and stood at φ 14.77 under a rule k of 9.77, so R3 set a floor of 15.77.
   - A calibrating unit cannot alarm. φ rose through the floor to the cap (20.77) and stayed at 19.0–20.8 for two hours. §11 point 9 sets the floor once, so k stayed at 15.77.
   - At 04:16:10 the window passed 2,160 rows (2,461) and the first row became an onset. On that row φ went from 19.013 to 19.032.
   - I2 as written asks only that φ rose, so it holds, by 0.02 φ. The code follows R3, §11 point 9 and item 6 of EXPLORE-17's readings exactly; the plan and its notes did not foresee the floor and the calibrating flag together.
   - The suspicion is real by this report's own measure (1,800 s at +1.40 Δ0, at design size). Only its onset time is set by the refit clock. It is on day 2, so H2 is not touched.
   - Under a stricter reading of I2 (φ crossed k on that row) I2 would fail on this arm, and H3 with it. The verdict is the same either way.
   - It is the only onset of this kind on either arm and on the development archive.
2. **One onset of day 8 on the dedicated arm lies outside the fault windows and was in no table.** F11 on d03, 9 October 15:57:00 UTC, suspected for 640 s at k 11.8.
   - It starts 9 min 14 s after the end of episode 8 (network loss on d02 at 30 %), 4 min after that episode's recovery ended and 13 min before episode 9's baseline. Its size was not computed.
   - It is the fifth of the "5 long node suspicions on day 8" in §1.4. The other four are the network faults; episode 7's suspicion was short.
   - "No other unit had an onset inside any of the 18 fault windows" is true as worded. No criterion counts transitions on day 8, so H2 and the verdict are not touched.
   - The shared arm has no such onset on day 8.

**Changed statements (old → new; each is the old sentence followed by the words in bold):**
- The verdict table, H3. I2: "holds: one onset falls on a first row after a refit, and φ rose on it" → the same, followed by "**(by 0.02 φ; φ already stood at 19.0 above a k of 15.8, and the onset comes from the end of calibration: erratum, point 1)**".
- §1.4, I2: "One onset falls on a first row after a refit, and φ rose on it." → the same, followed by "**It is d03's F7-rel onset of 3 October 04:16:10 (day 2). φ rose from 19.013 to 19.032 and had stood above k (15.77, R3's floor) for two hours while the unit was calibrating; the onset comes from the end of calibration. I2 holds as written, by 0.02 φ (erratum, point 1).**"
- §1.4, I1: "15 long node suspicions (10 on days 2–7, 5 on day 8); 1–802 rows withdrawn before the onset." → the same, followed by "**The five of day 8 are the four network faults and d03's F11 suspicion of 15:57:00, which lies outside every episode; episode 7's suspicion was short (erratum, point 2).**"
- §1.3, the other thirteen episodes: "No other unit had an onset inside any of the 18 fault windows." → the same, followed by "**Outside the windows there is one onset on day 8: F11 on d03 at 15:57:00 UTC, suspected for 640 s at k 11.8, 9 min 14 s after the end of episode 8 (erratum, point 2).**"
- §5, first bullet: "One short transition in four days, four network faults within 35 s, and no faulted row in a later window." → the same, followed by "**On day 8 it also had one suspicion of 640 s on d03, a node with no fault at the time (erratum, point 2).**"

**Unchanged:** the verdict and both verdict tables' outcomes, every measure, the list of suspicions, the day-8 tables, the trade-off, and every other statement. `tables/x18_heldout.md` and `.json`, `x18_report_*.md` and `x18_summary_*.json` are as generated and are not touched; the dedicated report's I2 line there ("1 onsets fall on a first row after a refit; φ rose on each") is the same statement without the precision of point 1. The review's other points (§3.3 to §3.5: H2's limits moved with the revision; the verdict under the disputed readings; D2's count met through R7) change no statement here; the first is taken up in the author's note `PLAN-17-18.md` §14.

**Run 2026-12-04 00:12 to 00:15 UTC** (session 3 of the RD sessions; plan `PLAN-17-18.md` §4, with the author's readings in §11, revision 1 in §12 and the freeze in §13). The design is the frozen one: `sigphi/tests/x17_rd.py` at the tag `rd-frozen` (`4b96443`), run by arguments alone with `--changes RD --r7`. The criteria H1–H3 are read from its saved summaries by `sigphi/tests/x17_heldout.py`, committed at `2e41633` before the replication and before any run of RD on this archive. Tables: `tables/x18_heldout.md` and `.json` (the criteria), `tables/x18_report_dedicated.md` and `tables/x18_report_shared.md` (the frozen script's full tables), `tables/x18_summary_dedicated.json` and `tables/x18_summary_shared.json`. Per-row paths, refits and suspicion rows of each run are in `sigphi/tests/out/explore-18/` (git-ignored). ktlib, both frozen models, the stage files, both archives and every earlier script were read only; nothing was written under `killtest/results/killtest/`. Nothing registered changed, and nothing here decides anything.

The kill-test archive is held out from the replay, not unseen: EXPLORE-01 to -06 studied it, and A10's choices came from them (PLAN §11 point 13). Its network faults include one at 30 % load, a level the development faults did not have.

## The verdict (PLAN §4)

**RD does not carry over. H2 is not met on the dedicated arm: F7-rel has 9 S-transitions on days 4–7, a λ_M of 0.800 per node-day against a limit of 0.616.** Every other condition holds on that arm. By the plan, frozen stays primary. Nothing in RD was changed after the result.

| condition, dedicated arm (d01–d03), m = 1.25 | F11 | F7-rel |
| --- | --- | --- |
| H1. Claimed faults within the limit (network 60 s; disk delay 300 s, the fault's length) | 35.0, 31.1, 26.8 and 13.6 s (episodes 8, 9, 10, 13): met | 172.8 s (episode 7): met |
| H2. λ_M on days 4–7 | 0.087 (1 transition over 11.45 node-days) against 0.25: met | 0.800 (9 over 11.25) against 0.616: **not met** |
| H2. Suspected-time share on days 4–7 | 0.016 % (160 s) against 0.5 %: met | 0.270 % (2,620 s) against 0.892 %: met |
| H3. I1 | holds: 15 long node suspicions, no row from an excursion's start to the re-arm in any later window or record | |
| H3. I2 | holds: one onset falls on a first row after a refit, and φ rose on it **(by 0.02 φ; φ already stood at 19.0 above a k of 15.8, and the onset comes from the end of calibration: erratum, point 1)** | |
| H3. I3 | holds in the four network faults, each with a long suspicion (k after over k at onset 0.98–1.01). Not applied to episode 7, whose suspicion was short (§11 point 12; below) | |

- The limit of 0.616 allows 6 transitions over this exposure (6 give 0.534, 7 give 0.622). RD had 9.
- H2's limits are §13's. The unrounded ones (twice the development values: 0.6151 and 0.8919 %) give the same outcome for every condition on both arms.

**The shared arm (n01–n03), the harder case, reported beside it; it does not decide.** H1 and H2 are not met; H3 holds.

| condition, shared arm, m = 1.25 | F11 | F7-rel |
| --- | --- | --- |
| H1 | 193.9, 35.0, 48.3 and 42.8 s: **not met** (episode 8, the fault at 30 % load) | 276.2 s: met |
| H2. λ_M on days 4–7 | 0.000 (no transition over 11.45 node-days): met | 2.822 (32 over 11.34) against 0.616: **not met** |
| H2. Suspected-time share | 0.000 %: met | 5.948 % (58,280 s) against 0.892 %: **not met** |
| H3 | I1 holds (49 long node suspicions), I2 holds (no onset on a first row after a refit), I3 holds in all five claimed faults (ratio 1.000, all suspicions long) | |

## Before the runs

- **The freeze note and the tag exist.** PLAN §13 holds the author's freeze; `rd-frozen` is on `4b96443`. `x17_rd.py` in the working tree is the tag's file (blob `e32ed2c`, the same as at `c160f45`; sha256 `ed64d357…`), and it ran without an edit.
- **Replication first, both arms: pass.** Given the kill test's frozen model and no refit, the loop reproduced that test's registered alarms and exposure per unit on days 4–7 and its registered `td_s` for F7 `primary` and F11. The registered numbers, quoted from the stage files:
  - dedicated: F7 85, 65 and 101 alarms over 98,679 intervals; F11 34, 46 and 47 over 98,854; `td_s` F7 42.8 s in episode 7 and none in episodes 4, 5, 6 and 12; F11 15.0, 11.1, 16.8 and 13.6 s in episodes 8, 9, 10 and 13.
  - shared: F7 2, 118 and 10 over 98,517; F11 57, 52 and 59 over 98,909; `td_s` F7 8.8, 6.4, 5.8 and 6.2 s in episodes 4 to 7 and none in episode 12; F11 83.9, 25.0, 18.3 and 22.8 s.
  - 10 s per arm, peak 0.67 GB. The grid caches built here are byte for byte those session 2 built.
- **The reader's own check.** `x17_heldout.py selftest`, on the development run, gives §13's development values (λ_M 0.044 and 0.308, shares 0.003 % and 0.446 %), its limits, and EXPLORE-17's eight detection times and counts.

## How the plan was carried out where it leaves a choice

Fixed before the first run on this archive; none was changed after a result was seen.

1. **The command,** per arm: `x17_rd.py run --archive killtest --arm <arm> --nodes 3 --peer-min 2 --changes RD --r7 --m 1.25 --out sigphi/tests/out/explore-18`, then the same at m = 1, 1.5 and 2; `report --r7 --label 18` per arm. m = 1.25 ran first on both arms and was read before the other values of m were started.
2. **H1–H3 are not in the frozen script,** whose `report` stage prints the development bar. A reader, `x17_heldout.py`, computes them from each run's `summary.json`. It imports neither `x17_rd.py` nor ktlib and runs nothing of the design.
3. **H1's limits.** 60 s for a network fault. For disk delay the 600 s acts as 300 s, the kill test's censor (§11 point 11). A signal in S at a fault's start would count as not met (§11 point 8); that did not occur for a claimed signal.
4. **H2's limits** are the four numbers §13 states. The reader also computes the unrounded ones and would flag a value between the two; there is none.
5. **I3** is applied to long suspicions only (§11 point 12), as the frozen script has it.
6. **The measures** are the frozen script's: a node-day is 8,640 intervals of exposure, and the design's analysis settings are the confirmatory config's on this archive too (EXPLORE-17, "How the plan was carried out", item 2).

**Deviations from the plan: none.** Two things to record:

- The frozen script's `report` stage carries two sections written for the development stage: "One change at a time against C1" and "The bar (PLAN §3 item 5)", with C1's counts of the confirmatory archive (3 and 9) as limits. They are in `tables/x18_report_*.md` as generated and are not criteria of this check. The dedicated table's "9 against 9: met" is that development layout, not H2.
- The first launch of the two replications used `setsid` without `--wait`, so both ran in the background at once and their logs were read a few seconds later. Nothing else differs.

## 1. Dedicated arm: RD at m = 1.25

154 refits; 47 s; peak 0.19 GB. Windows: F7-rel 8,640 rows, F11 25,920. Peer minimum 2.

### 1.1 Measures (PLAN §2)

| signal | days | S-transitions | per unit d01–d03 | node-days | λ_M (per node-day) | suspected time (s) | mean (s) | share | P_A | at design size | transitions without them |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 2–3 | 3 | 0 / 2 / 1 | 4.82 | 0.623 | 1,160 | 387 | 0.279 % | 0.99721 | 1 | 2 |
| F11 | 4–7 | 1 | 0 / 1 / 0 | 11.45 | 0.087 | 160 | 160 | 0.016 % | 0.99984 | 0 | 1 |
| F7-rel | 2–3 | 2 | 1 / 0 / 1 | 4.64 | 0.431 | 2,250 | 1,125 | 0.562 % | 0.99438 | 1 | 1 |
| F7-rel | 4–7 | 9 | 6 / 2 / 1 | 11.25 | 0.800 | 2,620 | 291 | 0.270 % | 0.99730 | 0 | 9 |

F7-rel's nine on days 4–7 fall on day 4 (5), day 6 (3) and day 7 (1); day 5 has none.

**The threshold in force** (min / median / max per node over the hourly refits):

| signal | days | d01 | d02 | d03 |
| --- | --- | --- | --- | --- |
| F11 | 2–3 | 5.0 / 12.6 / 12.8 | 5.0 / 10.7 / 15.6 | 5.0 / 11.3 / 12.5 |
| F11 | 4–7 | 12.6 / 13.6 / 14.6 | 15.6 / 17.1 / 29.4 | 11.3 / 11.8 / 14.4 |
| F11 | 8 | 13.9 / 14.3 / 14.6 | 24.0 / 25.5 / 28.6 | 11.8 / 11.8 / 12.0 |
| F7-rel | 2–3 | 5.0 / 19.5 / 52.5 | 5.0 / 8.7 / 9.1 | 5.0 / 9.8 / 15.8 |
| F7-rel | 4–7 | 21.6 / 27.1 / 39.5 | 8.7 / 12.7 / 15.5 | 9.8 / 12.2 / 26.4 |
| F7-rel | 8 | 32.0 / 32.0 / 38.6 | 15.3 / 41.9 / 50.4 | 17.4 / 17.4 / 25.6 |

- 21 node suspicions closed, 6 of them within 300 s; none was open at the end. Rows never trusted: d01 591, d02 211, d03 1,177. One R3 floor was set (F7-rel, d03, day 2).
- **The standardised design shift d of F7-rel** on days 4–7 has a median of 1.77, 2.12 and 2.11 on d01, d02 and d03, and is above 3 on 0.0 %, 2.1 % and 3.2 % of rows. On the confirmatory archive d02–d06 had medians of 2.8–4.8 on days 7–10. On this arm the widened clip of R7 almost never acts.

### 1.2 Every suspicion on days 2–7

| signal | unit | day | onset (UTC) | suspected (s) | k | step | rows with evidence | size | at design size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F7-rel | d03 | 2 | 3 Oct 04:16:10 | 1,800 | 15.8 | block 95 % | 166 | +0.404 (+1.40 Δ0) | yes |
| F11 | d02 | 2 | 3 Oct 14:36:10 | 390 | 10.7 | block 95 %, transient | 39 | 7.62 (μ0′: 1.62) | |
| F11 | d03 | 2 | 3 Oct 14:36:10 | 630 | 11.3 | block 95 %, transient | 62 | 6.60 (μ0′: 1.73) | yes |
| F7-rel | d01 | 3 | 3 Oct 23:33:00 | 450 | 19.2 | diurnal 76 % | 45 | +0.294 (+1.02 Δ0) | |
| F11 | d02 | 3 | 4 Oct 00:21:00 | 140 | 10.7 | diurnal 26 %, transient | 14 | 2.34 (μ0′: 2.16) | |
| F7-rel | d01 | 4 | 4 Oct 23:32:40 | 310 | 21.6 | diurnal 76 % | 31 | +0.321 (+1.12 Δ0) | |
| F7-rel | d02 | 4 | 5 Oct 01:44:40 | 30 | 8.7 | block 60 % | 3 | +0.250 (+0.87 Δ0) | |
| F7-rel | d02 | 4 | 5 Oct 01:52:20 | 50 | 8.7 | block 70 % | 5 | +0.245 (+0.85 Δ0) | |
| F7-rel | d01 | 4 | 5 Oct 08:37:10 | 390 | 21.6 | block 90 % | 39 | +0.398 (+1.38 Δ0) | |
| F7-rel | d01 | 4 | 5 Oct 08:45:50 | 350 | 21.6 | block 70 % | 35 | +0.194 (+0.67 Δ0) | |
| F7-rel | d01 | 6 | 6 Oct 23:32:50 | 420 | 27.1 | diurnal 76 % | 42 | +0.232 (+0.81 Δ0) | |
| F7-rel | d01 | 6 | 7 Oct 07:16:20 | 310 | 27.1 | block 70 % | 31 | +0.187 (+0.65 Δ0) | |
| F11 | d02 | 6 | 7 Oct 09:22:30 | 160 | 18.2 | block 10 %, transient | 16 | 0.77 (μ0′: 0.71) | |
| F7-rel | d01 | 6 | 7 Oct 12:43:10 | 670 | 27.1 | sweep 50 % | 67 | +0.234 (+0.81 Δ0) | |
| F7-rel | d03 | 7 | 7 Oct 23:10:20 | 90 | 12.2 | block 30 % | 7 | +0.127 (+0.44 Δ0) | |

- **F7-rel's nine on days 4–7 are short and small.** They last 30–670 s (one of 600 s or more), and seven have a size below Δ0 (0.44–0.87 Δ0); the other two are at 1.12 and 1.38 Δ0 and last 310 and 390 s. None is at design size. Six are on d01, at k of 21.6 and 27.1.
- **The count fails H2 and the share does not.** 2,620 s is 0.27 % of the exposure, a third of the limit.
- d01 has an onset at 23:32–23:33 UTC in the diurnal 76 % step on days 3, 4 and 6.
- F11's two onsets of 3 October at 14:36:10 are simultaneous on d02 and d03; against the peer-adjusted μ0′ their sizes are 1.62 and 1.73. F11's one transition on days 4–7 has observed over expected below 1 (0.77) over its span.

### 1.3 Day 8: the eighteen episodes

The five claimed faults (the faulted unit; no claimed signal was in S at a start):

| ep | signal | load | node | k at onset | T_D (s) | limit (s) | registered `td_s` at the frozen threshold | time to trust (s) | node suspicion (s) | k at the first refit after the re-arm | faulted rows in later windows |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 7 | F7-rel | 60 | d02 | 20.0 | 172.8 | 300 | 42.8 (F7 `primary`) | 81 | 210 (short) | 43.9 | 31 |
| 8 | F11 | 30 | d02 | 25.7 | 35.0 | 60 | 15.0 | 323 | 590 | 25.2 | 0 |
| 9 | F11 | 60 | d02 | 25.7 | 31.1 | 60 | 11.1 | 140 | 410 | 25.5 | 0 |
| 10 | F11 | 85 | d02 | 25.2 | 26.8 | 60 | 16.8 | 185 | 460 | 25.5 | 0 |
| 13 | F11 | 60 | d03 | 11.8 | 13.6 | 60 | 13.6 | 162 | 450 | 11.8 | 0 |

- **Episode 7 is the case §11 point 12 names.** The disk-delay fault was detected 173 s into a fault of 301 s, so the node's suspicion lasted 210 s and the 300 s rule treated it as a short mistake: all 31 rows of the fault returned to the windows. d02's F7-rel k then went from 20.0 to 43.9 at the next refit (a factor of 2.19) and stayed at 41.9–50.4 to the end of the day. The rise comes from R5's in-sample replay, which is uncapped: with the fault's rows back in the window its largest closed peak is 35.1 φ, against 25.0 (k + 5) in the live record. I3 is not applied to it, by that reading. No later disk-delay fault tests the raised threshold.
- **The network faults on d02 cross a k of 25.2–25.7,** which d02's own record put there on days 4–7 (its k rose from 15.6 to as much as 29.4). They take 27–35 s against 11–17 s registered. d03's, at k 11.8, takes 13.6 s, the registered time.
- **The other thirteen episodes** (CPU 1, 2, 3, 11 and 14; disk contention 4, 5, 6 and 12; memory 15 to 18): neither signal went into S on the faulted node in any of them. No other unit had an onset inside any of the 18 fault windows. **Outside the windows there is one onset on day 8: F11 on d03 at 15:57:00 UTC, suspected for 640 s at k 11.8, 9 min 14 s after the end of episode 8 (erratum, point 2).** The kill test's registered F7 `primary` likewise has no detection in the four disk-contention episodes on this arm.

### 1.4 The checks on the rules

- **I1 holds.** 15 long node suspicions (10 on days 2–7, 5 on day 8); 1–802 rows withdrawn before the onset. **The five of day 8 are the four network faults and d03's F11 suspicion of 15:57:00, which lies outside every episode; episode 7's suspicion was short (erratum, point 2).**
- **I2 holds.** One onset falls on a first row after a refit, and φ rose on it. **It is d03's F7-rel onset of 3 October 04:16:10 (day 2). φ rose from 19.013 to 19.032 and had stood above k (15.77, R3's floor) for two hours while the unit was calibrating; the onset comes from the end of calibration. I2 holds as written, by 0.02 φ (erratum, point 1).**
- **I3 holds** in the four network faults (0.982, 0.991, 1.010 and 1.000). Episode 7: not applied; k before and after are above.

## 2. Shared arm: RD at m = 1.25

154 refits; 52 s; peak 0.20 GB.

### 2.1 Measures

| signal | days | S-transitions | per unit n01–n03 | node-days | λ_M (per node-day) | suspected time (s) | mean (s) | share | P_A | at design size | transitions without them |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 2–3 | 4 | 2 / 2 / 0 | 4.87 | 0.822 | 770 | 192 | 0.183 % | 0.99817 | 0 | 4 |
| F11 | 4–7 | 0 | — | 11.45 | 0.000 | 0 | — | 0.000 % | 1.00000 | 0 | 0 |
| F7-rel | 2–3 | 17 | 7 / 1 / 9 | 4.77 | 3.567 | 19,620 | 1,154 | 4.765 % | 0.95235 | 5 | 12 |
| F7-rel | 4–7 | 32 | 28 / 1 / 3 | 11.34 | 2.822 | 58,280 | 1,897 | 5.948 % | 0.94052 | 15 | 17 |

**The threshold in force** (min / median / max):

| signal | days | n01 | n02 | n03 |
| --- | --- | --- | --- | --- |
| F11 | 4–7 | 14.8 / 17.9 / 22.5 | 10.0 / 12.9 / 16.3 | 5.0 / 5.0 / 5.3 |
| F11 | 8 | 17.5 / 17.7 / 18.6 | 10.3 / 10.3 / 10.3 | 5.3 / 5.9 / 6.8 |
| F7-rel | 4–7 | 10.8 / 13.2 / 18.7 | 10.0 / 13.1 / 17.6 | 10.3 / 15.5 / 61.4 |
| F7-rel | 8 | 16.4 / 17.0 / 17.6 | 17.6 / 19.8 / 19.8 | 17.1 / 19.8 / 20.7 |

- **n01 has 28 of F7-rel's 32 transitions on days 4–7:** 18 on day 4, all at k = 10.8, 7 on day 6 and 3 on day 7. Of the 32, 15 are at design size (1.07–1.94 Δ0, 1,160–7,200 s) and 16 are below Δ0. All 53 suspicions of days 2–7 on this arm are listed with their sizes in `tables/x18_report_shared.md`.
- **A long suspicion leaves k as it was,** so n01's k stays at 10.8 through day 4 while it is suspected 18 times. 57 node suspicions closed, 8 within 300 s; none was open at the end. Rows never trusted: n01 6,717, n02 841, n03 3,148.
- **d is at most 3 on every row of this arm** (medians of 0.86–1.10 on days 4–7), so R7's widened clip never acts, and a shift of 2 Δ0 is about one standard deviation of the innovation.
- F11 has no transition on days 4–7. n03's F11 k stays at 5.0–5.3.

### 2.2 Day 8

| ep | signal | load | node | k at onset | T_D (s) | limit (s) | registered `td_s` | time to trust (s) | node suspicion (s) | k at the first refit after the re-arm | faulted rows in later windows |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 7 | F7-rel | 60 | n02 | 19.8 | 276.2 | 300 | 6.2 (F7 `primary`) | 2,375 | 2,400 | 19.8 | 0 |
| 8 | F11 | 30 | n02 | 10.3 | 193.9 | 60 | 83.9 | 62 | 2,400 | 10.3 | 0 |
| 9 | F11 | 60 | n02 | 10.3 | 35.0 | 60 | 25.0 | 54 | 320 | 10.3 | 0 |
| 10 | F11 | 85 | n02 | 10.3 | 48.3 | 60 | 18.3 | 86 | 340 | 10.3 | 0 |
| 13 | F11 | 60 | n03 | 6.8 | 42.8 | 60 | 22.8 | 71 | 330 | 6.8 | 0 |

- **The network fault at 30 % load takes 193.9 s,** against a limit of 60 s; it is also the slowest in the registered record (83.9 s). The other three are found in 35–48 s.
- **Disk delay is found 24 s before the fault ends** (276.2 s), and F7-rel then stays in S for 2,375 s more. That one node suspicion of 2,400 s covers episode 8: F7-rel was in S at episode 8's start, F11 was not (φ 0.0), so F11's time counts.
- **The other thirteen episodes:** neither signal went into S on the faulted node in any of them (F7-rel's "in S at onset" in episode 8 is the suspicion left from episode 7), and no other unit had an onset inside any fault window. The registered F7 `primary` detected three of the four disk-contention episodes on this arm in 5.8–8.8 s; F7-rel under RD detects none.

## 3. Trade-off over m (for information; the criteria are stated at m = 1.25)

| arm | m | F11: T_D (s) | transitions days 4–7 | λ_M | share | F7-rel: T_D (s) | transitions | λ_M | share |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dedicated | 1 | 25.0 / 21.1 / 16.8 / 13.6 | 4 | 0.349 | 0.118 % | 142.8 | 18 | 1.602 | 0.667 % |
| dedicated | **1.25** | 35.0 / 31.1 / 26.8 / 13.6 | **1** | 0.087 | 0.016 % | 172.8 | **9** | 0.800 | 0.270 % |
| dedicated | 1.5 | 45.0 / 41.1 / 36.8 / 23.6 | 0 | 0.000 | 0.000 % | 202.8 | 1 | 0.089 | 0.031 % |
| dedicated | 2 | 55.0 / 51.1 / 36.8 / 63.6 | 0 | 0.000 | 0.000 % | 272.8 | 0 | 0.000 | 0.000 % |
| shared | 1 | 163.9 / 25.0 / 28.3 / 42.8 | 0 | 0.000 | 0.000 % | 76.2 | 47 | 4.145 | 7.412 % |
| shared | **1.25** | 193.9 / 35.0 / 48.3 / 42.8 | **0** | 0.000 | 0.000 % | 276.2 | **32** | 2.822 | 5.948 % |
| shared | 1.5 | 223.9 / 75.0 / 98.3 / 52.8 | 0 | 0.000 | 0.000 % | none | 21 | 1.851 | 4.063 % |
| shared | 2 | 293.9 / 85.0 / 128.3 / 82.8 | 0 | 0.000 | 0.000 % | none | 6 | 0.528 | 1.672 % |

- I1 to I3 hold in every run.
- **Dedicated arm.** F7-rel's count falls from 9 to 1 between m = 1.25 and 1.5, while the disk-delay fault goes from 173 to 203 s of a 300 s fault. At m = 2 the network fault on d03 takes 63.6 s, past its limit. The numbers at m = 1.5 would satisfy H1 to H3, but the plan fixed m = 1.25 before this archive was read, and a value of m chosen from this table would be chosen on the held-out data.
- **Shared arm.** No m satisfies both H1 and H2. From m = 1.5 the disk-delay fault is not detected within the fault, and F7-rel's share stays above 1.6 %.
- **Beside it, the kill test's registered record at its frozen thresholds** (quoted, not recomputed): on days 4–7, dedicated F7 `primary` 251 alarms and F11 127; shared 130 and 168. Its detection times are in the tables of §1.3 and §2.2. Those thresholds were set from training days and are not a counted-alarm design, so the counts are not like for like with RD's.

## 4. Expectation 9 of PLAN §5

| Expectation | Result | Held? |
| --- | --- | --- |
| H1 to H3 hold on the dedicated arm | H1 and H3 hold; H2 fails for F7-rel's λ_M (0.800 against 0.616) | **no** |
| On the shared arm H1 holds | the network fault at 30 % load takes 193.9 s against 60 s | **no** |
| On the shared arm H2 is at risk, because that arm is noisier | not met for F7-rel on both conditions (2.822 and 5.948 %); met for F11 | the risk occurred |
| Two peers give A1 less to cancel on both arms | not measured as such. F11 has 3 and 4 transitions on days 2–3 and 1 and 0 on days 4–7; two of the dedicated arm's are simultaneous on d02 and d03 | not evaluable from these tables |
| A node whose level shifts for good would stay suspected | no suspicion was open at the end on either arm | did not occur |

## 5. Reading (decides nothing)

- **F11 carries over on the dedicated arm.** One short transition in four days, four network faults within 35 s, and no faulted row in a later window. **On day 8 it also had one suspicion of 640 s on d03, a node with no fault at the time (erratum, point 2).** It is slower than the registered record on d02 because d02's own threshold had risen to 25.
- **F7-rel does not, and it fails on the count alone.** On the dedicated arm its nine transitions are short (a mean of 291 s) and mostly below one design shift; the suspected share is well inside its limit. The development archive had the opposite pattern after R7: few transitions, long ones.
- **The noise differs between the archives.** For F7-rel a shift of 2 Δ0 is 1.8–2.1 standard deviations of the innovation on this arm (medians, days 4–7) and about 1 on the shared arm, against 2.8–4.8 on five of the six development nodes on days 7–10 (d01 there: 1.4). Whether that is why the count differs was not examined.
- **The 300 s rule and a 300 s fault interact as §10 point 12 foresaw, and more strongly.** A fault detected late is taken for a short mistake, its rows return, and the uncapped replay then more than doubles the threshold.
- **On the shared arm the design is not usable as it stands:** n01 is suspected 28 times in four days and spends about 15 % of its exposure in S (49,020 s; the arm's share is 5.9 %).

## 6. For the next sessions

- **Nothing in RD was changed, and nothing was tagged.** The check ran once. Frozen stays primary; what follows is the author's decision.
- **For the review (session 4).** Points a reviewer may dispute: that H1–H3 are computed by a separate reader from the frozen script's summaries; that the design's analysis settings on this archive are the confirmatory config's; that episode 7 on the dedicated arm is exempt from I3 under §11 point 12 with a ratio of 2.19; and that H1's disk-delay limit acts as 300 s. The reader shares no code with `x17_rd.py`, but it trusts that script's measures; an independent recomputation of λ_M, the share and the detection times from `rows.npz` is the review's.
- **To recompute:** each run takes 47–93 s and 0.2 GB; the replication 10 s per arm. The outputs are in `sigphi/tests/out/explore-18/`, on this laptop only.
