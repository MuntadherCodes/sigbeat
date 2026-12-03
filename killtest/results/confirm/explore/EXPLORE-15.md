# EXPLORE-15 (Part B): the learning mode as built — results (exploratory, labelled; decides nothing)

**Run 2026-12-03 12:13–13:17 UTC** (`sigphi/tests/x15_learning.py`; ten replays of `replay-raw --core`, 350–424 s each, 63 minutes in all, peak resident memory 7.7–8.9 GB per replay; report stage 35 s, 1.6 GB; plan `PLAN-14-16.md` §4 with §12–§15). Full output: `tables/x15_report.md`, `tables/x15_summary.json`; per-unit CSVs of every run in `sigphi/tests/out/explore-15/` (git-ignored). ktlib, the frozen model, the stage files, the configs and the archive were read only; the Java core was run as it stands at the head, with no source change; nothing registered changed; nothing here decides anything.

Sessions 4 and 5 (EXPLORE-16) were run before this one. Nothing in this part depends on them, and the grid, the model rule and the report list are the plan's.

## The short answers

1. **Learning alone changes little.** On days 7–10 the comparator raises 1 alarm over the 42 units; the four learning runs raise 3 to 5. The four network faults are detected at most 30 s from the comparator's times, and no disk-delay fault is detected in any run.
2. **The learning gate holds.** In all eight runs no offset moved by a learning step while its node was suspected.
3. **Re-baselining at 1,200 s adopts each network fault as the new baseline.** Trust returns 5.8–7.1 minutes after the fault's end instead of 1.9–4.8 hours, because F11's expected count in the fault's load bins has been raised by up to 2.35 log units, a factor of about 10. On days 7–10 it acted once.
4. **Expectation 4 held in part** (section 6).

## Build and replication first

- **Build.** `mvn -q test` in `sigphi/core` passed: 70 tests, no failure. The jar was rebuilt with `mvn -q clean package` at head `f265114` (the core's sources last changed in `5f3c427`, 3 November); its SHA-256 is `efae4f42…9313`.
- **Replication.** `replay-raw --core` at the frozen setting on the registered model gives 2,503 alarms on days 7–10 over 108 units, as on 31 October: F2 87, F3 70, F4 30, F5 133, F7 95, D7 104, F10 0, F11 518, LINKR 579, LINK 887. All 108 per-unit files are identical in content to the 31 October run's (`out/core-frozen2/units`, still on this disk).
- **The comparator against EXPLORE-14.** The derived model in the frozen setting reproduces EXPLORE-14's uncapped continuous run (`x14_summary.json`, A2): F11 at 166.3 raises 0 alarms on days 7–10 and detects the four network faults in 28.2, 116.0, 92.7 and 116.9 s; F7 at 183.3 raises 1 alarm (d04, day 7, 1,268 suspected rows) and detects no disk-delay fault. This check is the script's own addition; it ties the Java core to the Python of Part A.
- **The derived model** is `sigphi/tests/out/explore-15/model-derived.json`, SHA-256 `674801603cf8888e8085722412e000531afe6c7eae62b189b0f0d82868975ef5`. It keeps the F7, F11 and LINKR entries of arm `dedicated` (6, 6 and 30 units) and sets every unit's `h` to k ln 10 with k = 166.3, 41.4 and 183.3; nothing else differs. The registered `model.json` hashed to `3235309d…30f9` before and after every stage.

## Deviation and disclosure

- **Deviation, 3 December 2026, for the author to accept.** The plan gives `--config killtest/config/confirm.yaml`. The program reads JSON only (`Config.java`), and the first launch failed on the YAML file in 2 s. The runs passed `work/config.json`, the frozen JSON rendering that the 31 October runs used (`sigphi/LOG.md`, 30 October). The script checks it equal in content to `confirm.yaml` before running. The replication above was made with it.
- **One stop of the run stage.** After the comparator, the script's cross-check against EXPLORE-14 stopped the run: suspected time on days 7–10 was 12,680 s here against 12,690 s there. Both count the same 1,268 rows; EXPLORE-14's seconds are the clock span from onset to re-arm, which includes one interval missing from the false-alarm set. The check now compares rows. No learning run had been started. The first attempt's files are kept (`crosscheck-run1.json`, `explore-15-run1.log`).
- **One measure changed after the first tables were read.** Offset movement "inside the fault window" was first taken up to the bin's next row after the fault's end. In episodes 1 and 11 that row came after the re-baselining, so the first table put the adoption inside the fault. The measure now ends at the bin's last row inside the window. The first values stay in `x15_summary.json` as `move_to_next`, and the first tables in `report-run1.md`. A table of the offsets left at the end of day 11 was added at the same time. No alarm, detection time or count changed.
- **Which units the program writes.** Node units (F7, F11) come from monitor d01's core, and each LINKR unit m>t from monitor m's core. Under learning the six cores can differ on node units, because each core's gate includes its own links. Counters and re-baselining records are from all six cores.
- **Memory rule.** The Java replays ran with `-Xmx10g` and without `ulimit -v`, since a 10 GB heap cannot be reserved under a 10 GB address limit. The report stage ran under `ulimit -v` 10 GB.
- **Readings where the plan leaves a choice** (fixed in the script's header before the first run):
  - an alarm is the program's own `alarm` flag;
  - detection on day 11 is the first alarm after the fault's start, with the CUSUM running continuously from day 7, which is how the core runs;
  - a unit already suspected at the fault's start has no detection time;
  - time to trust runs from the fault's end to the first re-armed row.
- **How offsets were read.** The program does not write offsets. They are recovered per row from the raw residual of the run and of the comparator, which differ only by the offset: a difference for F7, a log ratio for the count fields.

## 1. Alarms on days 7–10

Thresholds: F11 166.3, LINKR 41.4, F7 183.3. Exposure in the comparator: 197,815, 989,029 and 197,359 rows.

| run | F11 | F7 | LINKR (30 links) | suspected time F11 / F7 / LINKR (s) |
| --- | --- | --- | --- | --- |
| comparator | 0 | 1 | 0 | 0 / 12,680 / 0 |
| learn, τ 3,600, drift 0.05 | 0 | 1 | 2 | 0 / 13,030 / 610 |
| learn, τ 3,600, drift 0.2 | 0 | 1 | 4 | 0 / 11,070 / 690 |
| learn, τ 21,600, drift 0.05 | 1 | 1 | 3 | 20 / 12,260 / 370 |
| learn, τ 21,600, drift 0.2 | 1 | 1 | 3 | 50 / 12,090 / 1,420 |
| + re-baselining, τ 3,600, drift 0.05 | 0 | 1 | 2 | 0 / 1,210 / 610 |
| + re-baselining, τ 3,600, drift 0.2 | 0 | 1 | 4 | 0 / 1,210 / 690 |
| + re-baselining, τ 21,600, drift 0.05 | 1 | 1 | 3 | 30 / 1,210 / 370 |
| + re-baselining, τ 21,600, drift 0.2 | 1 | 1 | 3 | 50 / 1,210 / 1,420 |

- **F7.** The one alarm is the comparator's: d04 on day 7, in every run. Re-baselining ends it after 1,200 s by adopting +0.38 and +0.32 log units in two load bins (1.3 and 1.1 Δ0), which matches the hourly values of the author's note in PLAN §14.
- **F11.** The one new alarm, at τ 21,600, is d04 on day 10. The comparator's path peaks there at 165.8, half a unit under the threshold; at τ 21,600 it peaks at 166.4–169.0, and at τ 3,600 at 164.6–165.4.
- **LINKR.** The new alarms are on d01>d05 on day 9, and one on d01>d03 at τ 21,600 with drift 0.2. The comparator's largest φ on any link is 41.1 against k = 41.4; with learning it is 42.9–49.9.
- So every added alarm is a path that grazed its threshold in the comparator and crossed it once the baseline had moved. All changes are increases.

## 2. Day 11: detection times

Detection times in seconds, the CUSUM running continuously from day 7.

| run | ep 1 (net, d01) | ep 5 (net, d02) | ep 11 (net, d01) | ep 14 (net, d02) | ep 2, 7, 12, 16 (disk delay) |
| --- | --- | --- | --- | --- | --- |
| comparator | 28.2 | 116.0 | 92.7 | 116.9 | none |
| τ 3,600, drift 0.05 | 38.2 | 116.0 | 92.7 | 116.9 | none |
| τ 3,600, drift 0.2 | 58.2 | 116.0 | 82.7 | 116.9 | none |
| τ 21,600, drift 0.05 | 38.2 | 116.0 | 92.7 | 116.9 | none |
| τ 21,600, drift 0.2 | 38.2 | 106.0 | 92.7 | 116.9 | none |

The four runs with re-baselining give the same times as their learning runs, row for row.

- **Episode 1 is slower with learning** (38–58 s against 28 s). The comparator enters the fault at φ 128.2, left by the common burst before the baseline (EXPLORE-14 §3); with learning it enters at 80.2–113.4.
- **Disk delay.** F7 peaks at 144.5–171.0 in the four faults, below 183.3, in every run. Learning does not change that.
- **All 22 episodes.** Five have an alarm on the faulted node in every run: the four network faults by F11, and episode 4 by one LINKR link after 546–726 s.

**Time to trust after the four network faults** (F11, faulted node):

| run | ep 1 | ep 5 | ep 11 | ep 14 |
| --- | --- | --- | --- | --- |
| comparator | 4.8 h | 3.7 h | 1.9 h | 3.7 h |
| learning, four runs | 3.3–4.7 h | 3.7–4.2 h | 2.1–2.2 h | 3.8–4.0 h |
| with re-baselining, four runs | 346–366 s | 415–425 s | 390–400 s | 426 s |

The comparator's four times are EXPLORE-14's uncapped V1 times.

## 3. Learning updates and offsets

- **Updates.** 608,695–631,755 per monitor over the five days without re-baselining, and 643,691–647,590 with it. Monitor d01 makes 136,190–140,086 a day on days 7–10 and 52,742–55,993 on day 11 (84,343–84,406 with re-baselining).
- **The drift cap binds at τ 3,600.** With drift 0.05, 89% of F11's steps, 83% of LINKR's and 38% of F7's are at the cap. At τ 21,600 with drift 0.2 the shares are 2%, 0.6% and 0.4%.

Offsets at the end of day 10, per unit and load bin, in log units (min / median / max):

| run | F11 | LINKR | F7 |
| --- | --- | --- | --- |
| τ 3,600, drift 0.05 | −0.276 / −0.013 / +0.057 | −0.540 / −0.040 / +0.087 | −0.046 / −0.009 / +0.036 |
| τ 3,600, drift 0.2 | −0.500 / −0.025 / +0.105 | −1.045 / −0.075 / +0.160 | −0.051 / +0.004 / +0.095 |
| τ 21,600, drift 0.05 | −0.100 / −0.016 / +0.046 | −0.271 / −0.027 / +0.070 | −0.030 / +0.001 / +0.039 |
| τ 21,600, drift 0.2 | −0.122 / −0.019 / +0.044 | −0.232 / −0.060 / +0.078 | −0.030 / +0.005 / +0.097 |

- The median offset is small for all three signals: 1–3% for F11, 3–7% for LINKR, under 0.01 log units for F7.
- The count fields drift downwards: on these days the healthy rates sat a little under the frozen curves. A lower expected count gives more evidence in a burst, which is why the added alarms of section 1 are count alarms.
- F7's largest offset on days 7–10 is 0.046–0.100 log units (0.16–0.35 Δ0) without re-baselining.

## 4. Offset movement inside the fault windows

The faulted unit, between its first and last row inside the 15-minute window.

- **F11, the four network faults:** at most 0.006 log units in any run. The unit is suspected for 80–88 of the 91 rows, and the gate stops the learning there.
- **F7, the four disk-delay faults:** up to 0.0125 log units (0.043 Δ0) at drift 0.05 and 0.050 (0.174 Δ0) at drift 0.2. That is the drift cap times a quarter of an hour. F7 is never suspected at k = 183.3, so the learning runs through the whole fault. An undetected shift is absorbed at the capped rate.
- **Episode 2 without re-baselining shows no movement at all.** In monitor d01's core d03 was already suspected through the link d01>d03, so its learning was frozen for the whole fault.
- **All 22 episodes:** the largest movement of any bin of the faulted node is 0.005–0.019 log units for F11 and 0.0125–0.050 for F7 without re-baselining (0.012–0.048 for F11 with it). The per-run rows are in `tables/x15_report.md` §4.

## 5. Re-baselining (`--rebase --t-rebase-s 1200`)

| | records, all six monitors | of them |
| --- | --- | --- |
| days 7–10 | 6 | one event, d04's F7 alarm on day 7, recorded once in each core |
| day 11 | 43–44 | 24 adopt F11 (the four network faults, in each core); 19–20 adopt LINKR on the own links of monitors d01 and d02 (9 and 10–11) |

Every record was executed at a suspicion length of exactly 1,200 s.

- **Each network fault is adopted.** The suspicion starts 38–117 s into the fault, so the 1,200 s end 5.8–7.1 minutes after the fault's end. The shadow baseline then holds about 13 minutes of the fault and 6–7 minutes of healthy rows.
- **Size of the adoption** (monitor d01's core, τ 3,600, drift 0.05; the other three runs are in the table file):
  - episode 1 (d01): +1.78, +2.22 and +2.32 log units in three load bins;
  - episode 5 (d02): +2.20 in one bin;
  - episode 11 (d01): +2.24 and +2.29 in two bins, +0.62 in a third, and −2.35 in a bin that episode 1 had raised;
  - episode 14 (d02): +2.24 and +1.20, and −0.20 in a third bin.
- **What is left at the end of day 11.** F11's offset is still +0.56 to +2.23 in five bins of d01 and +1.13 to +2.17 in three bins of d02 at drift 0.05, and +0.36 to +2.07 at drift 0.2. The expected count there is 1.4 to 9 times the frozen curve's.
- **Not measured.** No later network fault falls on the same node at the same load, so the cost of the raised baseline to a second detection was not observed. Episodes 11 and 14 run at 85%, in bins the 60% episodes had not raised, and their detection times are unchanged.
- **The faulted node's own links.** The network fault shaped d01's and d02's outgoing traffic. In each of the four episodes the faulted node's own core suspected three to five of the five healthy targets through LINKR, 30–390 s after the fault's start, and re-baselined those links 20 minutes later by up to 2.4 log units. Two more LINKR adoptions, on d01>d05 and d02>d05, began at 08:16–08:28 UTC, before episode 1, in the burst EXPLORE-14 §3 describes.

## 6. Expectation 4 of PLAN-14-16 §7, checked

| Expectation | Result | Held? |
| --- | --- | --- |
| Alarms change little | F11 0 → 0 or 1; F7 1 → 1; LINKR 0 → 2–4; total 1 → 3–5 | yes in size; every change is an increase |
| since F11's healthy bias was small | F11's median offset at the end of day 10 is −0.013 to −0.025 log units; single bins reach −0.50 | yes at the median |
| d01's F7 alarms fall | d01 has no F7 alarm at k = 183.3 in the comparator, so there is nothing to fall | **not evaluable** as planned |
| | For information: d01's largest φ on days 7–10 falls from 57.0 to 29.8–45.3 with learning alone. Its excursions at k = 3 / 10 / 20 / 50 go from 56 / 13 / 6 / 2 to 53–62 / 11–17 / 5–12 / 0 | a fall only at k = 50 |
| Re-baselinings are near zero | days 7–10: one event (6 records over six cores); day 11: 43–44 records | yes on the healthy days; **no** on day 11 |
| No offset moves while a node is suspected | Learning steps: none in any of the eight runs. Checked on 20,769–22,548 unit rows in S without re-baselining and 3,280–3,523 with it, and on 36,640–40,431 and 5,251–5,563 unit rows of monitor d01's core with the target's Φ_slow in S | yes for learning |
| | With re-baselining on, 49–52 steps fall on suspected rows, each at a re-baselining record | by design, the adoption |

## 7. Reading (decides nothing)

- **As built, the learning mode is safe but does little here.** The gate works as specified. On four healthy days the slow learning moved the baselines by a few percent and bought no fewer alarms; it added two to four grazing ones. At these thresholds there was little for it to fix.
- **The thresholds decide the result, not the learning.** With F7 at 183.3 no disk-delay fault is detected with or without learning, and with F11 at 166.3 the network faults take 83–117 s in three of the four episodes.
- **Re-baselining at 1,200 s cannot tell a fault from a new normal.** A 15-minute fault that is detected early is adopted 20 minutes after its detection. That restores trust quickly, which answers finding 1 of the plan, but by raising the expected count about tenfold where the fault occurred, and the raise is still there hours later. The evidence cap of Part A restores trust in 30–76 s without moving the baseline.
- **An undetected fault is learned at the drift cap.** At 0.2 log units an hour, 0.17 Δ0 is absorbed in a 15-minute disk-delay fault.

## 8. For the next sessions

- **Session 6 (review).** The numbers to recompute are sections 1, 2 and 5 from the per-unit CSVs under `sigphi/tests/out/explore-15/<run>/units/` and each run's `summary.json`. Node units are monitor d01's. The offsets need the comparator's CSV beside the run's.
- **Rerunning.** `x15_learning.py model`, then `run` (detached, about 65 minutes, skips replays already present), then `report`. The config is `work/config.json`.
- **`EXPLORE-16.md` says twice that EXPLORE-15 is not in the repository.** That was true when it was written; it is left unchanged.
- **Open for the author:** whether the config deviation is accepted; and whether re-baselining should stay in the design as specified, given section 5.
