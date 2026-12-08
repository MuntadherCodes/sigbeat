# REVIEW-19-20: independent review of EXPLORE-19 and EXPLORE-20

**Review only; decides nothing.** Written 2026-12-08 (UTC) by a Claude session that took no part in sessions 1 and 2, at the author's request (session 3 of the ledger sessions; pattern `REVIEW-17-18.md`). It changes no file other than this one. Reviewed at `aa37053`.

**What was read.** The plan `PLAN-19-20.md` with the author's notes 1 and 2 (§13, §14); `sigphi/tests/x19_ledger.py` and `sigphi/tests/x20_ledger_raw.py` in full; the reports `EXPLORE-19.md` (`00ba02c`) and `EXPLORE-20.md` (`aa37053`); the tables `tables/x19_*` and `tables/x20_*`; the figure; the saved outputs under `sigphi/tests/out/explore-19` and `-20`; the parts of `ktlib/analysis/ingest.py` and `stages.py` the scripts call; `DAY3.md` for the runner's switch; the commit history from `32c7824` to `aa37053`.

**How the numbers were recomputed.** With the review's own scripts (appendix). They import nothing from `x19_ledger.py`, `x20_ledger_raw.py` or `ktlib`. Written here: the reader of the interval tables and of the raw 1-s files, the measures, the windows of an episode, the rule and its runs, the detection time, the onset count, the finer windows, the reading of the journal lines, and the request-rate tables.

- **Interval tables:** all six confirmatory nodes and all six kill-test nodes, every healthy day and the fault day.
- **Raw 1-s files:** the fault day and one judged day of each of the twelve nodes (492 hourly files, 1.56 million records). The judged day is the one that holds a reported onset where there is one: confirmatory d01 day 10 (D-F's one 1-s onset), d05 day 7 and d06 day 10 (C-S's two 10-s onsets), kill test n03 day 5 (D-F's 1-s onset). The others are spread over the judged days: d02 8, d03 9, d04 8; kill test d01 6, d02 4, d03 7, n01 4, n02 7.
- **Journals:** the six nodes' `journal-full.txt` were read from `confirm-hostdata-20261028T105821Z.tar` through a filter that keeps only the lines naming a unit `kt-fault-*.service`. Of its 112 lines, the 74 inside the fault day's episodes were used. The other 38 (16 and 17 October) were not read further. The tool's sudo lines were not read.
- **The committed scripts run again** on the confirmatory archive into the review's folder (the full stages and the dry runs), and their outputs compared byte for byte with the saved ones.

**A limit of this independence.** The review's scripts were written after both reviewed scripts had been read, and where the plan leaves a choice they take the readings the reports list. So they test the code against the plan and those readings. They are not a second, blind reading of the plan.

**Laptop rules.** `killtest/.venv/bin/python`; `OPENBLAS`, `OMP` and `MKL_NUM_THREADS` at 1; `ulimit -v` 10 GB; the jobs that read the archives detached, with a log file each (the small comparison scripts ran in the foreground; appendix). Run times and peak memory: interval tables 12 s and 0.51 GB (confirmatory), 6 s and 0.32 GB per kill-test arm; raw files 15–20 s and 0.29–0.41 GB per node; the committed scripts run again about half a minute per stage, 2.6 GB at most. Outputs are in `sigphi/tests/out/review-19-20/` (git-ignored). `ktlib/`, the frozen models, the stage files, the configs, the registered reports, every earlier script and report, and both archives were read only. Nothing was installed. Nothing touched DigitalOcean or GitHub.

## 1. Result

- **Every headline number recomputed here equals the reported one.** That covers the go-on rule line by line on the confirmatory archive (CPU with C-S, C-U and C-I; memory with M-F and M-A; disk with D-F), the kill-test archive per arm, and the three recomputations the author asked for (§2).
- **The outcome stands as reported: go on by the rule.** CPU is met with C-S, memory with M-F, disk with D-F. The three things `EXPLORE-19.md` puts beside "met with C-S" also stand as reported (321 onsets on days 2–6; not quiet on either kill-test arm; fires in the `ddelay` and `disk` episodes).
- **The scripts do what the plan says** under the readings the reports list (§5). The committed scripts, run again, give the saved outputs byte for byte, the dry runs included.
- **Nothing was found that was chosen after a result was seen** and is not disclosed (§7).
- **Seven points** (§4). None changes a number of the go-on rule or an expectation. One is two digits in two sentences of `EXPLORE-20.md` (86% should read 85%; 1.4–1.5 MB should read 1.3–1.5 MB). One is a report gap: the 1-s and 2-s onsets on the fault day outside the faults are in the tables and not in the report.

## 2. The three recomputations the author asked for

### (a) CPU time of each fault unit and of fio, from the node journals: stands

From the units' own lines of 27 October. Each of the 14 episodes with a unit has one "Started", one "Stopping", one "Stopped" and one "Consumed … CPU time" line. All 74 lines fall to an episode. `net` and `ddelay` run no unit. The `disk` unit's command is fio itself (`/usr/bin/fio --name=kt-disk … --rate_iops=…`), so the unit's time is fio's.

| ep | fault, node | unit ran (s) | consumed (s) | share of two vCPUs, review | reported |
|---|---|---|---|---|---|
| 4 | cpu_large, d05 | 901.023 | 898.311 | 0.4985 | 0.4985 |
| 10 | cpu_large, d06 | 901.028 | 900.244 | 0.4996 | 0.4996 |
| 6 | cpu, d01 | 902.614 | 451.311 | 0.2500 | 0.2500 |
| 9 | cpu, d03 | 900.981 | 450.510 | 0.2500 | 0.2500 |
| 15 | cpu, d01 | 902.710 | 451.324 | 0.2500 | 0.2500 |
| 18 | cpu, d03 | 901.000 | 450.519 | 0.2500 | 0.2500 |
| 3 | disk (fio), d04 | 900.976 | 217.872 | 0.1209 | 0.1209 |
| 13 | disk (fio), d04 | 900.991 | 239.679 | 0.1330 | 0.1330 |
| 8 | disk (fio), d05 | 901.020 | 303.393 | 0.1684 | 0.1684 |
| 17 | disk (fio), d05 | 901.045 | 313.158 | 0.1738 | 0.1738 |
| 19–22 | mem | 901.2–902.2 | 1.252–1.663 | 0.0007–0.0009 | 0.0007–0.0009 |

- The share is consumed ÷ (2 × the unit's run from "Started" to "Stopped"). Divided by the time to "Stopping", or by `fault_end` − `fault_start`, it is the same to four decimals in every episode.
- The consumed seconds equal the reported ones to the millisecond. The run times differ by at most 0.003 s (point 6).
- The units' own arguments: `--vm-bytes` 1,426, 1,437, 1,440 and 1,445 MB; `--rate_iops` 8,293 (d04) and 18,480 (d05). As reported.
- Each unit is started 0.010–0.020 s before `fault_start`. As reported.
- fio ends with "Main process exited, status=128" and "Failed with result 'exit-code'" in all four episodes. That is the stop command ending it. The CPU and memory units end with "Deactivated successfully".

### (b) The 1-s rows of the finer-window tables for C-U, M-F and D-F: stand

From the raw files, read by the review's own reader. Detection times with 1-s windows, R(0.10, 2), confirmatory archive:

| measure | episodes | review | reported |
|---|---|---|---|
| C-U | 4, 6, 9, 10, 15, 18 | 1.9, at onset, 1.3, 0.6, 0.9, 1.8 | the same |
| C-U, count restarted at the onset window | the same | 1.9, 1.8, 1.3, 1.6, 1.9, 1.8 | the same |
| M-F | 19, 20, 21, 22 | 1.5, 1.7, 2.2, 1.7 | the same |
| D-F | 3, 8, 13, 17 | 2.5, 2.0, 2.3, 1.8 | the same |

Judged-day onsets with 1-s windows, on the one judged day read per node:

| node, day | C-U: review, reported | M-F | D-F |
|---|---|---|---|
| d01, day 10 | 4, 4 | 0, 0 | 1, 1 (26 October 15:26:10 UTC, 2 s, peak 0.118) |
| d02, day 8 | 3, 3 | 0, 0 | 0, 0 |
| d03, day 9 | 2, 2 | 0, 0 | 0, 0 |
| d04, day 8 | 2, 2 | 0, 0 | 0, 0 |
| d05, day 7 | 2, 2 | 0, 0 | 0, 0 |
| d06, day 10 | 4, 4 | 0, 0 | 0, 0 |
| kill test d01 day 6, d02 day 4, d03 day 7 | 2, 3, 2: equal | 0: equal | 0: equal |
| kill test n01 day 4, n02 day 7, n03 day 5 | 3, 2, 2: equal | 0: equal | 0, 0, 1: equal (n03, 6 October 18:07:36 UTC, 2 s, peak 0.371) |

- "Reported" is the node's and the day's entry in `tables/x20_*_finer_onset_counts.csv` (`by_day`). The six days read on the confirmatory archive hold 17 of C-U's 70 onsets.
- **More than was asked, at no cost:** all six measures at all four widths (1, 2, 5, 10 s) were compared. On the fault day every record of `tables/x20_*_finer_detection.csv` equals the review's: 528 on the confirmatory archive and 432 per kill-test arm (detection time, alarm at onset, run begun in the baseline, time with the count restarted). On the judged day read, every count of every measure and width equals the reported one on all twelve nodes.
- The kill test's 1-s rows for C-U (at onset, 1.1, 1.0, 0.9, 0.6 and 1.4, 1.5, 1.0, 0.2, 1.3), M-F and D-F are as reported.
- The other three judged days of each node were not read from the raw files by the review's reader (§8).

### (c) The request rate per load level, and C-S's onsets before the re-arm: stand

Median over the six nodes of the per-node medians of `x_req`, requests per second:

| nominal load % | day 2 | day 3 | days 4–10 (lowest to highest day) | reported |
|---|---|---|---|---|
| 50 | 2,627 | 1,433 | 1,280–1,354 | the same |
| 70 | 3,588 | 2,001 | 1,754–1,851 | the same |
| 80 | 4,145 | 3,919 | 2,054–2,115 | the same |
| 90 | 4,579 | 3,767 | 2,224–2,365 | the same |
| 95 | 4,892 | 3,373 | 2,350–2,520 | the same |

Split at the re-arm (19 October 07:36:09 UTC): at each of the 22 nominal levels the median over the nodes before is 1.90–2.06 times the median after. Per node, the median of `x_req` per nominal percent is 31.61–61.09 before and 14.07–32.73 after, a factor of 1.87–2.25 (reported: 31.6–61.1, 14.1–32.7, 1.9–2.2).

**C-S's 321 onsets on days 2–6:**

- 313 end before the runner was re-armed, 8 after. As reported.
- The count is the same whether "end" is the run's second interval (the onset) or its last interval. No run spans the re-arm.
- The last of the 313 ends at 06:33:40 UTC on 19 October, an hour before the last load step at the old rate ended (07:34:00).
- The 313 by day and node: day 2: d01 38, d03 42, d04 41, d05 50, d06 50; day 3: d01 11, d03 16, d04 23, d05 26, d06 16. d02 has none.
- The 8 after: d03 and d06 in the repair step of 19 October (16:45:40 and 16:47:40 UTC), and one on each node in the buffer step that opens day 6 (21 October 21:01–21:15 UTC).

## 3. Summary table

| what | reported | review |
|---|---|---|
| **EXPLORE-19, confirmatory archive** | | |
| C-S in the six CPU episodes: rise | 0.5182, 0.2598, 0.2450, 0.5463, 0.2527, 0.2813 | the same |
| C-U: rise | 0.5090, 0.2477, 0.2555, 0.5144, 0.2477, 0.2684 | the same |
| C-I: rise | 0.4598, 0.2327, 0.2239, 0.4662, 0.2225, 0.2311 | the same |
| detection, all three forms | 15.9, 19.8, 19.3, 16.6, 13.9, 17.8 s | the same |
| the ledger matrix, all 22 episodes (C-S, C-U, C-I, M-A, shortfall, steal; baseline, first full, mean, rise, after the end, whole fault) | `tables/x19_confirm_dedicated_ledger_matrix.csv` | 792 cells equal to the table's six digits |
| detection records, all 22 episodes × four measures | `…_detection.csv` | 88 of 88 equal |
| judged days 7–10: onsets of C-S, C-U, C-I, M-A | 2, 0, 311, 0 in 24.00 node-days | the same, in 207,348 valid intervals |
| per node, C-I | d03 146, d04 132, d06 28, d02 3, d05 2, d01 0 | the same |
| other healthy days 2–6 | 321, 5, 696, 0 in 29.99 node-days | the same |
| the onset list, one by one (node, time, length) | 323 C-S, 5 C-U, 1,007 C-I | all found, none besides |
| medians by node and load level, judged days | `…_levels.csv` | 396 cells equal |
| E3: C-U medians outside ±0.03 | 74 of 132 | 74 of 132 |
| fault day: onsets outside any fault | C-S 0, C-U 0, M-A 0, C-I 69 | the same |
| M-A in the four `mem` episodes | 297–310 MB; 16.5, 13.7, 12.2, 19.7 s | 297.5, 310.0, 299.3, 297.4 MB; the same times |
| **EXPLORE-19, kill-test archive** | | |
| dedicated arm: judged-day onsets of C-S, C-U, C-I | 240, 0, 1,207 | the same |
| shared arm | 980, 0, 1,829 | the same |
| the five CPU episodes per arm: rises and detection times of C-S and C-U | §6 of the report | the same |
| matrix cells and detection records, both arms | the tables | 1,296 cells and 144 records equal |
| fault day: C-S onsets outside any fault | 61 and 165 | the same |
| **EXPLORE-20, confirmatory archive (raw files)** | | |
| the review's 10-s grid against the interval tables | — | 83,302 rows on six nodes: `t0`, `t1`, the four CPU counters and `mem_avail` equal on every row |
| M-F in episodes 19–22: rise | 0.3645, 0.3673, 0.3681, 0.3693 | the same |
| rise ÷ (N ÷ MemTotal) | 1.0010, 1.0010, 1.0010, 1.0009 | the same |
| H by the plan (MB); rise ÷ that H | 1,403.5, 1,421.8, 1,427.4, 1,449.0; 1.0171, 1.0118, 1.0098, 0.9981 | the same |
| detection | 16.5, 13.7, 12.2, 19.7 s | the same |
| D-F in episodes 3, 8, 13, 17: rise | 0.2499, 0.5001, 0.2499, 0.5002 | the same |
| rise in I/Os per second | 8,289, 18,484, 8,290, 18,489 | the same |
| bytes form | +32.20, +72.26, +32.34, +72.22 MB/s | the same |
| the data device's rate | −880, +89, −878, −3 I/Os per s | the same |
| detection | 17.5, 21.0, 19.3, 17.8 s | the same |
| all 22 episodes: M-F, D-F and the four quantities beside | `tables/x20_confirm_dedicated_ledger_matrix.csv` | 660 cells equal to 15 digits |
| judged day read per node: M-F and D-F on the 10-s grid | 0 onsets; no interval at 0.10 | 0 onsets; largest interval M-F 0.051–0.069, D-F 0.009–0.036 |
| **EXPLORE-20, kill-test archive (raw files)** | | |
| M-F, eight `mem` episodes: rise ÷ H | 1.0002, 1.0008, 0.9968, 1.0018; 1.0002, 1.0053, 1.0028, 1.0027 | the same |
| D-F, eight `disk` episodes: rise | 0.2494, 0.2498, 0.2501, 0.2500; 0.2500, 0.2499, 0.2500, 0.2471 | the same |
| detection, both measures | §1 of the report | the same |
| matrix cells, both arms | the tables | 1,080 cells equal |
| **The committed scripts run again (confirmatory archive)** | | |
| `x19_ledger.py`: fault day, healthy days, and the two dry runs | saved outputs | 22 files identical, none different |
| `x20_ledger_raw.py`: the same four stages | saved outputs | 30 files identical, none different |
| `tables/x20_summary.json` and `x20_report.md` against the first full run's copies | "byte-identical" | identical |

## 4. Points

None changes a number of the go-on rule or an expectation.

### 4.1 Two digits in `EXPLORE-20.md`

- **§9, "C-I's rises are 75–86% of it" should read 75–85%.** C-I's rises in the four `disk` episodes are 0.0991, 0.1438, 0.0995 and 0.1345. fio's shares are 0.1209, 0.1684, 0.1330 and 0.1738. The ratios are 82.0%, 85.4%, 74.8% and 77.4%. The sentence beside it on C-S (79–95%) is right: 79.1%, 94.9%, 80.0%, 92.9%.
- **§4, "M-F's rise is 1.4–1.5 MB above N" should read 1.3–1.5 MB.** The rise of the anonymous memory outside Cassandra, less N, is 1.48, 1.47, 1.47 and 1.28 MB in episodes 19–22 (`tables/x20_confirm_dedicated_mem_H.csv`). The ratios 1.0010, 1.0010, 1.0010 and 1.0009 are right.

### 4.2 The 1-s and 2-s onsets on the fault day outside the faults are in the tables and not in the report

Plan §12 point 14 has the report list every onset of a primary rule on the fault day as inside or outside a fault. `EXPLORE-20.md` does this for M-F and D-F on the 10-s grid (§5: none outside). For the finer windows the counts are in `tables/x20_*_finer_fault_day_onsets.csv` and in `tables/x20_report.md`, and the report does not give them:

| | confirmatory | kill test, dedicated | kill test, shared |
|---|---|---|---|
| C-U, 1 s: onsets outside any fault | 10 | 8 | 4 |
| C-U, 2 s | 1 | 1 | 0 |
| C-S, 1 s | 19 | 674 | 2,082 |
| C-S, 2 s | 4 | 332 | 949 |
| D-F, 1 s | 0 | 0 | 1 |
| M-A, M-F at any width; D-F at 2, 5, 10 s | 0 | 0 | 0 |

The review recomputed the C-S, C-U and D-F rows from the raw files; they equal the tables. Where they fall, for the report's reading that the tool's own ssh calls make them:

- **C-U's 10 on the confirmatory archive:** three lie within 0.4 s of a `fault_start` or `fault_end` (episode 6's run begins 0.2 s before `fault_start` and is the "alarm at onset"; episode 11's start and end). Two lie 602 s after a `fault_end`, where the recovery ends. Five lie between 08:25 and 09:19 UTC, before the node's first episode, one on each of d02–d06. The review did not look for their cause.
- **C-U's 12 on the kill test:** six within 0.2 s of a fault's start or end, three at the end of a recovery (302 and 602 s after `fault_end`), two at 20:20 UTC on nodes that have no episode (d01, n01), one 367 s before episode 6.
- **D-F's one** is on n03, 9 October 17:37:43 UTC, 3 s, peak 0.196, 305 s after episode 11's `fault_end`. n03's measured IOPS is 6,193.

So most of them sit at the moments the fault tool or the orchestrator calls the node. This supports §7.1 of the report. It belongs in the report beside the judged-day counts.

### 4.3 The finer windows' onset lists are not committed

Plan §4 lists every onset of a primary rule with its node, time, length and peak, and §8 item 4 has the finer windows' judged-day onsets "as in §4". The lists exist only under `sigphi/tests/out/explore-20/*/healthy/finer_onsets.csv.gz` (git-ignored). Committed are the counts per node and day. `EXPLORE-20.md` §12 says so. The lists are large for C-I (8,047 at 1 s) and small for C-U (70) and C-S (84). Whether to commit the lists of C-S, C-U and D-F is the author's call.

### 4.4 The builder read more seconds than the days used

`day_span` takes one span from the first to the last day used. On the confirmatory archive this also reads 26 October 21:00 to 27 October 08:07 UTC, between day 10 and the fault day (870,221 records a node is the whole span). On the kill test it reads 8 October 21:00 to 9 October 11:41. Deviation 2 of the report names the other healthy days and not this. No measure uses these records: a window takes its day from a table row, and no row lies there. The review's own tables hold no record of that time and give the same numbers.

### 4.5 §10.2: the factor is on record exactly, and the day-3 column is a mix

- `DAY3.md` gives the offered rate as level × 9,144.59 before the switch and level × 4,572.30 after it: a factor of 2.000. The report's "about twice" and "1.9–2.2" are the nodes' served rate per nominal percent. They are right, and the cause is sharper than the report says.
- Per node and nominal level the ratio before ÷ after spreads wider, 1.61–2.62. The nodes do not share the load evenly.
- The table's "day 3" column mixes both periods. At 80% it is 3,919; before the re-arm day 3 reads 4,141 and after it 2,050. At 50%: 1,433, from 2,608 and 1,278. The split table is in `sigphi/tests/out/review-19-20/rv_load.log`.

### 4.6 §8: which line ends a unit's run

The report's "unit ran" is to the line "Deactivated successfully" where there is one (CPU and memory units) and to "Stopped" otherwise (fio). The review's is to "Stopped" in every episode. The difference is 0.001–0.003 s and changes no share. By "Stopped" the units end 0.016–0.026 s before `fault_end` (reported 0.017–0.026). The `mem` units take 0.3–0.5 s from "Stopping" to "Stopped".

### 4.7 The kill test's N can be read from the raw records (the review's reading; not asked for)

`EXPLORE-20.md` says the kill-test archive has no node journal, so H there is the plan's H. On the confirmatory archive Mlocked rises by N + 0.02 MB in each `mem` episode (1,426.02, 1,437.02, 1,440.02, 1,445.02). On the kill test Mlocked rises by 1,490.02, 1,515.02, 1,512.02 and 1,473.02 MB (dedicated) and 1,485.02, 1,483.02, 1,491.02 and 1,487.04 MB (shared). Read the same way, the kill test's N is 1,490, 1,515, 1,512, 1,473, 1,485, 1,483, 1,491 and 1,487 MB, against the plan's H of 1,491.2, 1,515.3, 1,518.3, 1,471.9, 1,486.2, 1,476.8, 1,488.6 and 1,484.8 MB. M-F's rise is 1.48–1.83 MB above that N in all eight (confirmatory archive: 1.28–1.48 MB above N). The size condition is met with either.

## 5. Do the scripts do what the plan says?

Read against plan §3–§5, §7, §8, §12, §13 and §14.

| plan | code | finding |
|---|---|---|
| §3 with §13 point 3: C-S, C-U ÷ K; K = dt × 2 × `clk_tck` | `x19_ledger.add_measures` | as written; C-S/T and C-U/T beside |
| §13 point 4: C-I | the same | as written; C-I = C-S + shortfall is checked in the self-test |
| §3: M-A, M-F, D-F | `add_measures`, `x20.add_raw_measures` | as written; D-F from reads + writes of `vda` and of the data device's slave (`loop0`), the IOPS from `iops_qd4.iops` |
| §3: a valid interval | `v_<m>`: the table's `ok` and the measure finite | as written (readings 2 and 4) |
| §4, §12 point 1: windows | `windows`, `inwin` (= `stages._in`), `episode_rows` | as written |
| §4, §12 point 2: R(c, m) on successive `g` | `Grid`, `runs_of`, `onsets` | as written; a missing row ends a run |
| §4, §12 point 3: detection time, alarm at onset | `detect` | as written |
| §4, §12 points 4 and 5: onset on the day that completes the run; the count decides | `cmd_healthy`, `conditions` | as written |
| §5: speed 30 s, size ±15%, quiet 3 (1 per arm) | `SPEED_S`, `SIZE_TOL`, `quiet_max` | as written |
| §13 point 5: the order C-S, C-U, C-I | `go_on_cpu` | as written |
| §5: the outcome | `x20.section` | CPU met and no class "not met"; a size that is not decidable is not counted as not met (reading 8; not needed) |
| §5: steal below 0.05 on the shared arm | `STEAL_MAX`, `size_read` | as written (0.008–0.048 in the 18 episodes, so every episode is read) |
| §7 item 2 with §13 point 6: replication | `x19.cmd_replicate` | as written; the idle-step check stops only on the confirmatory archive |
| §8 item 1: the builder's keys | `x20.flat` | the keys named and no other |
| §8 item 2: replication | `x20.cmd_replicate` | exact equality on the five named columns, eleven more beside; EXPLORE-06's ratios to six decimals |
| §8 item 4, §13 point 11: finer windows | `window_frame` | as written: window k from the record at s = k·w − w to the record at s = k·w, ÷ the window's own length × 2 × `clk_tck` |
| §14 point 2 | `cmd_note2` | as written |
| §14 point 3 | `cmd_note2`, `cmd_note2_load` | descriptive; `cmd_note2_load` added after the first full run and marked so |

Both self-tests pass, run again here. The primary levels, the grid and the tolerances stand in the code as constants equal to the plan's.

## 6. Is every episode and every onset reported?

- **Episodes.** All 22 of the confirmatory archive and all 18 of each kill-test arm are in the ledger matrices, the detection tables and the naming tables (22, 18 and 18 distinct episodes in each). `EXPLORE-19.md` §5 lists all 22; `EXPLORE-20.md` gives the class's episodes and points to `tables/x20_report.md` for the rest.
- **Onsets on the 10-s grid.** `tables/x19_*_onsets.csv` holds every onset of the healthy days: 1,669 on the confirmatory archive (C-S 323, C-U 5, C-I 1,007, with the ÷ T forms), each found by the review at the same node, time and length. `tables/x19_report.md` lists the same 1,669 rows. M-F and D-F have none on any healthy day of either archive; the review confirms this on the days it read, and the committed script confirms it on all days when run again.
- **Nothing is excluded.** No interval is dropped for load, repair or `transient`. The flags are listed beside each onset.
- **Two gaps,** both above: the finer windows' fault-day onsets outside the faults (4.2) and the finer windows' onset lists (4.3).

## 7. Was anything chosen after a result was seen?

**The order of the commits and the outputs** (file times, UTC, 8 December):

| time | what |
|---|---|
| 00:19:15 | `32c7824`: the plan |
| 00:25:28 | `11ec7b3`: the stop at the replication |
| 00:38:19 | `2d62fd6`: note 1 recorded; nine readings in `LOG.md` |
| 00:41–00:42 | replication and dry runs of `x19_ledger.py` (training days) |
| 00:42:55 | `f359fd2`: `x19_ledger.py` |
| 00:43:22–00:44:39 | its full runs: confirmatory fault day, healthy days, then the kill test |
| 01:02:27 | `c482046`: note 2 recorded; fifteen readings in `LOG.md` |
| 01:08–01:16 | dry build, dry replication, dry runs of `x20_ledger_raw.py`; the journal's fault-tool lines |
| 01:16:28 | `e1f69d5`: `x20_ledger_raw.py` |
| 01:17–01:29 | the full build of the 1-s tables; then replication, fault days, healthy days, note-2 tables |
| 01:42:07 | `aa37053`: the report |

- **The plan's text.** No line of §0–§12 was removed or changed after `32c7824`; §13 and §14 are additions. Both notes are in the plan word for word (every paragraph of the note in `/out/SIG-phi_Ledger_Note_1.md` and `_2.md` is found in it).
- **The dry runs before each commit were on training days only.** The dry 1-s tables hold confirmatory days 4–6 (19 October 20:59 to 22 October 21:00 UTC) and the kill test's shared arm, days 2–3. No file of the full build is older than the script's commit.
- **The scripts after their commits.** `x19_ledger.py` changed in two lines of the figure's layout. `x20_ledger_raw.py` gained the subcommand `note2-load` (56 lines added, one line of the argument parser changed) and nothing else. Both are disclosed.
- **The committed code is the code of the dry runs.** Run again by the review, the committed scripts give the saved dry-run outputs byte for byte (11 files of `x19_ledger.py`, 15 of `x20_ledger_raw.py`). So the fault and healthy code was not changed between the dry runs and the commit.
- **The levels.** 0.10, 500 MB, m = 2, 30 s, ±15% and the quiet counts are the plan's. Note 1 (K, C-I, the order of the forms, E11) was written after the training-day replication only, and its commit precedes the script's.
- **Chosen in session 2 after something was seen, all disclosed in `EXPLORE-20.md` §2:**
  - N from systemd's unit line, because the tool's own "mem: hog" line is in no archive (deviation 4). With the plan's H the size is 0.998–1.017, also met.
  - The arithmetic on the units' consumed CPU time (deviation 5). It enters no condition.
  - The table `note2-load` and its split at the re-arm (deviation 3). Descriptive.
  - The ad-hoc look at three episodes' 1-s windows (deviation 6).
- **The journal's fault-day lines were parsed before `x20_ledger_raw.py` was committed** (01:16, the commit at 01:16:28). §13 point 11 allows the reading, and the lines hold no ledger measure. Disclosed in §2 point 7.
- **What the review cannot check:** that no raw record of a judged or fault day was looked at outside the scripts before the commits. The file times and the saved outputs show no sign of it.

## 8. What the review did not do

- **The raw files of the other judged days.** The review's reader took one judged day per node (6 of 24 node-days on the confirmatory archive, 3 of 12 per arm). M-F's and D-F's "0 onsets on the judged days", and the finer windows' totals (C-U 70, C-S 84 at 1 s), rest for the other days on the committed script, which the review ran again with identical output, and on the review's code agreeing with it on every day both read.
- **The other healthy days (2–6, kill test 2–3) from the raw files.** Not read by the review's reader.
- **The trade-off grids, the dose-and-harm table and `stages._slowed`.** Not recomputed with own code. The committed script reproduces them.
- **EXPLORE-06's ratios and the replication against the interval tables on all days.** Not repeated in full. On the days the review read, its own grid equals the tables on every row.
- **The tool's sudo lines.** Not read, at the author's word. So the report's "0.05–0.31 s before `fault_start`" for the sudo call is not recomputed. The units' start times are (0.010–0.020 s).
- **The system-time tables of §9 and the request-rate bins of §10.3.** Read and checked against the tables for the numbers quoted in §4.1 and §2 (c); not recomputed in full.
- **The kernel's source.** Not read.
- **E1–E11.** The numbers behind them were recomputed where the table above says so. Whether each is "held" was read from those numbers and agrees with the reports. E6 (harm) was not recomputed.

## Appendix: the review's scripts, as run

In `sigphi/tests/out/review-19-20/` (git-ignored), so they are given here in full. Order of the runs: `rv19.py` on the three arms, `rv19_cmp.py`; `rv_journal.py`; `rv20_all.sh` (`rv20.py` on the twelve nodes), `rv20_cmp.py`; `rv_load.py`; `rv_rerun.sh`, `rv_rerun_cmp.sh`; `rv20_fd_all.sh` (`rv20_fd.py` on the twelve nodes), `rv20_fd_read.py`. The jobs that read the archives (`rv19.py`, `rv20.py`, `rv20_fd.py`) ran through `rv_run.sh` (the laptop rules) and `rv_wrap.py` (run time and peak memory; the container has no `/usr/bin/time`), and `rv_rerun.sh` sets the same rules itself. The comparison and reading scripts (`rv19_cmp.py`, `rv20_cmp.py`, `rv20_fd_read.py`), `rv_journal.py` and `rv_load.py` were run in the foreground without the wrapper: they read small files, and `rv_load.py` reads eight columns of the six confirmatory interval tables (a few seconds). `rv19.py` was run once per arm by hand: `rv_run.sh <log> rv19.py <archive> <arm> <outdir>`.

The journal lines were cut out of the backup with, per node:

```
tar -xOf /out/confirm-hostdata-20261028T105821Z.tar confirm-archive/final-hostdata/<node>/journal-full.txt | grep -a -E 'kt-fault-[a-z_]+\.service' > <scratch>/<node>.units.txt
```

### rv_run.sh

```bash
#!/bin/bash
# REVIEW-19-20: one job of the review under the laptop rules; arguments: log name, then the script and its arguments
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
ulimit -v 10485760
log=$1; shift
D=/home/kt/sigphi-experiment/sigphi/tests/out/review-19-20
/home/kt/sigphi-experiment/killtest/.venv/bin/python $D/rv_wrap.py "$@" > "$log" 2>&1
```

### rv_wrap.py

```python
#!/usr/bin/env python3
# REVIEW-19-20: runs one of the review's scripts and prints its run time and peak memory (there is no /usr/bin/time here)
import resource, runpy, sys, time
t = time.time()
sys.argv = sys.argv[1:]
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
finally:
    print(f"RUN {time.time() - t:.1f} s, peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576:.2f} GB")
```

### rv19.py

```python
#!/usr/bin/env python3
"""REVIEW-19-20: the review's own recomputation of EXPLORE-19 from the 10-s interval tables.
Imports nothing from x19_ledger.py, x20_ledger_raw.py or ktlib. Reads the tables, the fault logs; writes JSON/CSV
into the review's folder only.

    python rv19.py <archive> <arm> <outdir>
"""
import gzip
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = "/home/kt/sigphi-experiment/killtest"
A = {
    "confirm": dict(dir="confirm", judged=[7, 8, 9, 10], other=[2, 3, 4, 5, 6], fday=11, shift_end=300.0,
                    arms={"dedicated": ["d01", "d02", "d03", "d04", "d05", "d06"]}),
    "killtest": dict(dir="killtest", judged=[4, 5, 6, 7], other=[2, 3], fday=8, shift_end=None,
                     arms={"dedicated": ["d01", "d02", "d03"], "shared": ["n01", "n02", "n03"]}),
}
CPU8 = ["d_cpu_user", "d_cpu_nice", "d_cpu_sys", "d_cpu_idle", "d_cpu_iowait", "d_cpu_irq", "d_cpu_softirq", "d_cpu_steal"]
USE = ["t0", "t1", "dt", "g", "ok", "day", "level_pct", "idle", "in_repair", "transient", "clk_tck", "mem_avail",
       "d_proc_ut", "d_proc_st", "x_req", "x_disk", "step_start", "seg", "seq"] + CPU8
FORMS = ["C-S", "C-U", "C-I", "M-A"]
LEVEL = {"C-S": 0.10, "C-U": 0.10, "C-I": 0.10, "M-A": 500.0}
INJ = {"cpu": 0.25, "cpu_large": 0.50}


def table(arch, node):
    p = os.path.join(ROOT, "results", A[arch]["dir"], "work", "intervals", node + ".csv.gz")
    df = pd.read_csv(p, usecols=lambda c: c in USE, low_memory=False)
    df = df.sort_values("t0").reset_index(drop=True)
    ndup = int(df["g"].duplicated().sum())
    df = df.drop_duplicates("g", keep="last").reset_index(drop=True)
    f = lambda c: pd.to_numeric(df[c], errors="coerce").to_numpy(float)  # noqa: E731
    K = f("dt") * 2.0 * f("clk_tck")
    K[~(K > 0)] = np.nan
    un = f("d_cpu_user") + f("d_cpu_nice")
    own = f("d_proc_ut") + f("d_proc_st")
    T = sum(f(c) for c in CPU8)
    df["C-S"] = (un + f("d_cpu_sys") - own) / K
    df["C-U"] = (un - f("d_proc_ut")) / K
    df["C-I"] = (K - f("d_cpu_idle") - f("d_cpu_iowait") - f("d_cpu_irq") - f("d_cpu_softirq") - f("d_cpu_steal") - own) / K
    df["M-A"] = f("mem_avail") / 2 ** 20
    df["short"] = 1.0 - T / K
    df["steal"] = f("d_cpu_steal") / K
    okb = df["ok"].astype(str).str.lower().eq("true").to_numpy()
    df["okb"] = okb
    return df, ndup


def runs(df, m):
    """Every maximal run of valid rows at or beyond the level on successive g. Returns list of index arrays."""
    x = df[m].to_numpy(float)
    g = df["g"].to_numpy(float)
    ok = df["okb"].to_numpy() & np.isfinite(x)
    hit = ok & ((x <= LEVEL[m]) if m == "M-A" else (x >= LEVEL[m]))
    out, cur = [], []
    for i in np.flatnonzero(hit):
        if cur and g[i] == g[cur[-1]] + 1:
            cur.append(i)
        else:
            if cur:
                out.append(cur)
            cur = [i]
    if cur:
        out.append(cur)
    return out


def onsets(df, m, mm=2):
    x = df[m].to_numpy(float)
    res = []
    for r in runs(df, m):
        if len(r) >= mm:
            k = r[mm - 1]
            res.append(dict(day=int(df["day"].iat[k]), t_onset=float(df["t1"].iat[k]), t_run_start=float(df["t0"].iat[r[0]]),
                            t_run_end=float(df["t1"].iat[r[-1]]), n=len(r),
                            peak=float(x[r].min() if m == "M-A" else x[r].max()),
                            level_pct=df["level_pct"].iat[k], idle=bool(df["idle"].iat[k]),
                            in_repair=bool(df["in_repair"].iat[k]), transient=bool(df["transient"].iat[k]),
                            seq=df["seq"].iat[k], seg=df["seg"].iat[k]))
    return res


def detect(df, m, fs, fe, mm=2):
    """A live rule: the first run whose mm-th interval ends after fs and at or before fe. 'at onset' when the mm
    rows before the interval that holds fs all meet the rule."""
    t0, t1, g = df["t0"].to_numpy(float), df["t1"].to_numpy(float), df["g"].to_numpy(float)
    x = df[m].to_numpy(float)
    ok = df["okb"].to_numpy() & np.isfinite(x)
    hit = ok & ((x <= LEVEL[m]) if m == "M-A" else (x >= LEVEL[m]))
    first = int(np.flatnonzero(t1 > fs)[0])                    # the row that holds fs (or the first after it)
    cnt = np.zeros(len(df), int)                               # length of the run ending at each row
    for i in range(len(df)):
        if hit[i]:
            cnt[i] = cnt[i - 1] + 1 if (i > 0 and hit[i - 1] and g[i] == g[i - 1] + 1) else 1
    at_onset = first - mm >= 0 and all(cnt[first - 1 - j] >= 1 for j in range(mm)) and cnt[first - 1] >= mm
    td = None
    base = False
    if not at_onset:
        for i in range(first, len(df)):
            if t1[i] > fe:
                break
            if cnt[i] >= mm:
                td = t1[i] - fs
                base = (i - mm + 1) < first
                break
    return td, bool(at_onset), bool(base)


def main():
    arch, arm, out = sys.argv[1:4]
    a = A[arch]
    nodes = a["arms"][arm]
    os.makedirs(out, exist_ok=True)
    eps = [json.loads(l) for l in open(os.path.join(ROOT, "results", a["dir"], "faults", "faults.jsonl")) if l.strip()]
    eps = sorted([e for e in eps if e.get("event") == "episode" and e.get("arm") == arm and e.get("fault_start")], key=lambda e: e["n"])
    tabs, res = {}, {"archive": arch, "arm": arm, "dups": {}, "episodes": [], "healthy": {}}
    for n in nodes:
        tabs[n], res["dups"][n] = table(arch, n)
    # ---- the fault day
    for e in eps:
        df = tabs[e["node"]]
        df = df[df["day"] == a["fday"]].reset_index(drop=True)
        fs, fe, bs = float(e["fault_start"]), float(e["fault_end"]), float(e["baseline_start"])
        se = fe if a["shift_end"] is None else min(fe, fs + a["shift_end"])
        t0 = df["t0"].to_numpy(float)
        inb = (t0 >= bs) & (t0 + 10.0 <= fs)
        inf = (t0 >= fs + 60.0) & (t0 + 10.0 <= se)
        inw = (t0 >= fs) & (t0 + 10.0 <= fe)
        r = dict(n=e["n"], fault=e["fault"], level_pct=e["level_pct"], node=e["node"])
        for m in FORMS + ["short", "steal"]:
            x = df[m].to_numpy(float)
            v = df["okb"].to_numpy() & np.isfinite(x)
            b = float(x[inb & v].mean())
            s = float(x[inf & v].mean())
            ff = np.flatnonzero((t0 >= fs) & v)
            af = np.flatnonzero((t0 >= fe) & v)
            r[m] = dict(baseline=b, min2_5=s, rise=s - b, first_full=float(x[ff[0]]), after=float(x[af[0]]),
                        whole=float(x[inw & v].mean()), n_base=int((inb & v).sum()), n_shift=int((inf & v).sum()))
            if m in FORMS:
                td, ao, ub = detect(df, m, fs, fe)
                td1, ao1, _ = detect(df, m, fs, fe, 1)
                r[m].update(td=td, at_onset=ao, uses_baseline=ub, td_m1=td1)
        res["episodes"].append(r)
    # ---- every onset on the fault day, inside or outside a fault
    fd = []
    for n in nodes:
        df = tabs[n][tabs[n]["day"] == a["fday"]].reset_index(drop=True)
        for m in FORMS:
            for o in onsets(df, m):
                ins = [e["n"] for e in eps if e["node"] == n and e["fault_start"] < o["t_onset"] <= e["fault_end"]]
                fd.append(dict(node=n, measure=m, t_onset=o["t_onset"], inside=ins[0] if ins else None))
    res["fault_day_onsets"] = {m: dict(all=sum(1 for o in fd if o["measure"] == m),
                                       outside=sum(1 for o in fd if o["measure"] == m and o["inside"] is None)) for m in FORMS}
    # ---- the healthy days. Runs are found on the node's healthy days together (a run may cross a day's end) and an
    #      onset is counted on the day of the interval that completes it.
    allon = []
    for n in nodes:
        df = tabs[n][tabs[n]["day"].isin(a["judged"] + a["other"])].reset_index(drop=True)
        hn = {}
        for m in FORMS:
            os_ = onsets(df, m)
            x = df[m].to_numpy(float)
            v = df["okb"].to_numpy() & np.isfinite(x)
            d = df["day"].to_numpy(float)
            hn[m] = dict(judged=sum(1 for o in os_ if o["day"] in a["judged"]), other=sum(1 for o in os_ if o["day"] in a["other"]),
                         by_day={str(k): sum(1 for o in os_ if o["day"] == k) for k in sorted(set(a["judged"] + a["other"]))},
                         valid_judged=int((v & np.isin(d, a["judged"])).sum()), valid_other=int((v & np.isin(d, a["other"])).sum()),
                         at_level_judged=int((v & np.isin(d, a["judged"]) & ((x <= LEVEL[m]) if m == "M-A" else (x >= LEVEL[m]))).sum()))
            for o in os_:
                allon.append(dict(node=n, measure=m, **o))
            # medians by load level, judged days
            if m in ("C-S", "C-U", "C-I"):
                jd = v & np.isin(d, a["judged"])
                idle = df["idle"].astype(str).str.lower().eq("true").to_numpy()
                lv = df["level_pct"].to_numpy(float)
                hn[m]["median_all"] = float(np.median(x[jd]))
                hn[m]["max"] = float(x[jd].max())
                hn[m]["median_idle"] = float(np.median(x[jd & idle])) if (jd & idle).any() else None
                hn[m]["median_by_level"] = {str(int(L)): float(np.median(x[jd & ~idle & (lv == L)]))
                                            for L in sorted(set(lv[jd & ~idle & np.isfinite(lv)]))}
        res["healthy"][n] = hn
    pd.DataFrame(allon).to_csv(os.path.join(out, f"rv19_onsets_{arch}_{arm}.csv"), index=False)
    json.dump(res, open(os.path.join(out, f"rv19_{arch}_{arm}.json"), "w"), indent=1, default=lambda o: None if isinstance(o, float) and not np.isfinite(o) else (o.item() if hasattr(o, "item") else str(o)))
    # ---- printed
    print(f"== {arch}/{arm}: duplicate g rows dropped {res['dups']}")
    for r in res["episodes"]:
        if r["fault"] in INJ:
            for m in ("C-S", "C-U", "C-I"):
                q = r[m]
                print(f"ep {r['n']:2d} {r['fault']:9s} {r['level_pct']}% {r['node']} {m}: base {q['baseline']:+.4f} first {q['first_full']:.4f} "
                      f"mean {q['min2_5']:.4f} rise {q['rise']:.4f} td {q['td']} at_onset {q['at_onset']} base-run {q['uses_baseline']} m1 {q['td_m1']}")
    for m in FORMS:
        j = sum(res["healthy"][n][m]["judged"] for n in nodes)
        o = sum(res["healthy"][n][m]["other"] for n in nodes)
        vj = sum(res["healthy"][n][m]["valid_judged"] for n in nodes)
        vo = sum(res["healthy"][n][m]["valid_other"] for n in nodes)
        print(f"{m}: judged onsets {j} in {vj / 8640:.3f} node-days ({vj} valid); other {o} in {vo / 8640:.3f}; "
              f"per node judged {[res['healthy'][n][m]['judged'] for n in nodes]}; fault day {res['fault_day_onsets'][m]}")


if __name__ == "__main__":
    main()
```

### rv19_cmp.py

```python
#!/usr/bin/env python3
"""REVIEW-19-20: the review's rv19 results against the committed tables of EXPLORE-19 (tables/x19_*)."""
import json, sys
import numpy as np, pandas as pd
T = "/home/kt/sigphi-experiment/killtest/results/confirm/explore/tables/"
D = "/home/kt/sigphi-experiment/sigphi/tests/out/review-19-20/"
for arch, arm in (("confirm", "dedicated"), ("killtest", "dedicated"), ("killtest", "shared")):
    R = json.load(open(f"{D}rv19_{arch}_{arm}.json"))
    M = pd.read_csv(f"{T}x19_{arch}_{arm}_ledger_matrix.csv")
    De = pd.read_csv(f"{T}x19_{arch}_{arm}_detection.csv")
    C = pd.read_csv(f"{T}x19_{arch}_{arm}_onset_counts.csv")
    O = pd.read_csv(f"{T}x19_{arch}_{arm}_onsets.csv")
    worst, ncell, tdbad, ntd = 0.0, 0, 0, 0
    for e in R["episodes"]:
        for m, mine in (("C-S", "C-S"), ("C-U", "C-U"), ("C-I", "C-I"), ("M-A", "M-A"), ("shortfall", "short"), ("steal", "steal")):
            r = M[(M["n"] == e["n"]) & (M["measure"] == m)].iloc[0]
            for a, b in (("baseline", "baseline"), ("mean_min2_5", "min2_5"), ("rise", "rise"), ("first_full", "first_full"),
                         ("first_after_end", "after"), ("whole_fault", "whole")):
                d = abs(float(r[a]) - e[mine][b]); sc = max(1.0, abs(float(r[a])))
                worst = max(worst, d / sc); ncell += 1
            if m in ("C-S", "C-U", "C-I", "M-A"):
                d = De[(De["n"] == e["n"]) & (De["measure"] == m)].iloc[0]
                ntd += 1
                theirs = None if pd.isna(d["td_s"]) else float(d["td_s"])
                ok = (theirs is None) == (e[m]["td"] is None) and (theirs is None or abs(theirs - e[m]["td"]) <= 1e-5 * max(1.0, abs(theirs))) \
                    and bool(d["alarm_at_onset"]) == e[m]["at_onset"] and bool(d["uses_baseline"]) == e[m]["uses_baseline"]
                if not ok:
                    tdbad += 1; print("  DIFF", arch, arm, e["n"], m, theirs, d["alarm_at_onset"], d["uses_baseline"], e[m])
    print(f"{arch}/{arm}: {len(R['episodes'])} episodes; matrix cells compared {ncell}, largest relative difference {worst:.2e} "
          f"(the committed tables hold six digits); detection records {ntd}, different {tdbad}")
    nodes = list(R["healthy"])
    for m in ("C-S", "C-U", "C-I", "M-A"):
        for grp in ("judged", "other"):
            k = C[(C["measure"] == m) & (C["group"] == grp) & (C["c"] == (500 if m == "M-A" else 0.10)) & (C["m"] == 2)]
            theirs = {r["node"]: int(r["onsets"]) for _, r in k.iterrows()}
            mine = {n: R["healthy"][n][m][grp] for n in nodes}
            tv = int(k["valid"].sum()); mv = sum(R["healthy"][n][m]["valid_" + grp] for n in nodes)
            print(f"   {m} {grp}: reported {sum(theirs.values())} review {sum(mine.values())} per node equal {theirs == mine}; valid {tv} / {mv}")
    # the onset lists, one by one
    mineO = pd.read_csv(f"{D}rv19_onsets_{arch}_{arm}.csv")
    mineO["utc"] = pd.to_datetime(mineO["t_onset"], unit="s", utc=True).dt.strftime("%Y-%m-%d %H:%M:%S")
    for m in ("C-S", "C-U", "C-I", "M-A"):
        a = set(zip(O[O["measure"] == m]["node"], O[O["measure"] == m]["utc"], O[O["measure"] == m]["length_s"].astype(int)))
        b = set(zip(mineO[mineO["measure"] == m]["node"], mineO[mineO["measure"] == m]["utc"], (mineO[mineO["measure"] == m]["n"] * 10).astype(int)))
        print(f"   {m} onset list (node, time, length): reported {len(a)}, review {len(b)}, in both {len(a & b)}")
    # medians by level, judged
    L = pd.read_csv(f"{T}x19_{arch}_{arm}_levels.csv")
    w = 0.0; nc = 0; out03 = 0; ncu = 0
    for n in nodes:
        for m in ("C-S", "C-U", "C-I"):
            for lv, v in R["healthy"][n][m]["median_by_level"].items():
                r = L[(L["node"] == n) & (L["measure"] == m) & (L["group"] == "judged") & (L["level"].astype(str) == lv)]
                w = max(w, abs(float(r["median"].iloc[0]) - v)); nc += 1
                if m == "C-U":
                    ncu += 1; out03 += abs(v) > 0.03
    print(f"   medians by node and load level: {nc} cells, largest difference {w:.1e}; C-U cells outside ±0.03: {out03} of {ncu}")
    print("   fault-day onsets (all, outside any fault):", R["fault_day_onsets"])
```

### rv_journal.py

```python
#!/usr/bin/env python3
"""REVIEW-19-20 (a): the CPU time each fault unit consumed, from the node journals. Input: one file per node holding only
the journal lines that name a unit kt-fault-*.service (cut from confirm-hostdata-20261028T105821Z.tar with
tar -xO ... | grep -a -E 'kt-fault-[a-z_]+\\.service'). Only lines inside the fault day's episodes are used.
Imports nothing from the reviewed scripts.   python rv_journal.py <dir with dNN.units.txt>"""
import csv, datetime as dt, json, re, sys
FAULTS = "/home/kt/sigphi-experiment/killtest/results/confirm/faults/faults.jsonl"
REP = "/home/kt/sigphi-experiment/killtest/results/confirm/explore/tables/x20_journal_fault_lines.csv"
src = sys.argv[1]
eps = [json.loads(l) for l in open(FAULTS) if l.strip()]
eps = sorted([e for e in eps if e.get("event") == "episode" and e.get("day") == 11], key=lambda e: e["n"])
lo, hi = min(e["baseline_start"] for e in eps), max(e["recovery_end"] for e in eps)
print("fault day's episodes:", dt.datetime.fromtimestamp(lo, dt.timezone.utc), "to", dt.datetime.fromtimestamp(hi, dt.timezone.utc))


def secs(txt):
    m = re.search(r"Consumed (.+) CPU time", txt)
    tot = 0.0
    for part in m.group(1).split():
        q = re.fullmatch(r"([\d.]+)(h|min|ms|s|us|μs)", part)
        tot += float(q.group(1)) * {"h": 3600, "min": 60, "s": 1, "ms": 1e-3, "us": 1e-6, "μs": 1e-6}[q.group(2)]
    return tot


lines, used, skipped = {}, 0, 0
for n in ("d01", "d02", "d03", "d04", "d05", "d06"):
    L = []
    for line in open(f"{src}/{n}.units.txt", encoding="utf-8", errors="replace"):
        stamp, host, who, rest = line.rstrip("\n").split(" ", 3)
        t = dt.datetime.fromisoformat(stamp).timestamp()
        if not (lo <= t <= hi):
            skipped += 1
            continue
        used += 1
        L.append((t, who, rest))
    lines[n] = L
print(f"unit lines inside the fault day's episodes: {used}; lines of other days, not read further: {skipped}")
rep = {int(r["n"]): r for r in csv.DictReader(open(REP))}
rows = []
taken = set()
for e in eps:
    fs, fe = e["fault_start"], e["fault_end"]
    unit = "kt-fault-" + {"cpu_large": "cpu"}.get(e["fault"], e["fault"]) + ".service"
    L = [(i, x) for i, x in enumerate(lines[e["node"]]) if unit in x[2] and fs - 60 <= x[0] <= fe + 60]
    if not L:
        rows.append(dict(n=e["n"], fault=e["fault"], node=e["node"], unit=None))
        continue
    for i, _ in L:
        assert (e["node"], i) not in taken
        taken.add((e["node"], i))
    g = lambda pat: [x for _, x in L if re.search(pat, x[2])]  # noqa: E731
    st, sp_, sd, co = g(r"^Started "), g(r"^Stopping "), g(r"^Stopped "), g(r"Consumed ")
    assert len(st) == len(sp_) == len(sd) == len(co) == 1, (e["n"], len(st), len(sp_), len(sd), len(co))
    c = secs(co[0][2])
    run, run2, flen = sd[0][0] - st[0][0], sp_[0][0] - st[0][0], fe - fs
    q = re.search(r"CPUQuota|--cpu (\d+)|--vm-bytes (\d+)m|--rate_iops=(\d+)", st[0][2])
    r = dict(n=e["n"], fault=e["fault"], level=e["level_pct"], node=e["node"], unit=unit, lines=len(L),
             started_before_fs=fs - st[0][0], stopping_before_fe=fe - sp_[0][0], stopped_before_fe=fe - sd[0][0],
             run_s=run, consumed_s=c, share_run=c / (2 * run), share_to_stopping=c / (2 * run2), share_fault=c / (2 * flen),
             arg=q.group(0) if q else "", exit=" ".join(x[2].split(": ", 1)[1] for _, x in L if "exited" in x[2] or "Failed" in x[2] or "Deactivated" in x[2]))
    R = rep[e["n"]]
    r["rep_consumed"] = float(R["unit_consumed_cpu_s"]) if R["unit_consumed_cpu_s"] else None
    r["rep_run"] = float(R["unit_run_s"]) if R["unit_run_s"] else None
    rows.append(r)
print(f"lines matched to an episode: {len(taken)} of {used}")
for r in rows:
    if r["unit"] is None:
        print(f"ep {r['n']:2d} {r['fault']:9s} {r['node']}: no unit line (as expected for net and ddelay)")
        continue
    print(f"ep {r['n']:2d} {r['fault']:9s} {r['level']}% {r['node']} lines {r['lines']} started {r['started_before_fs']:.3f} s before fault_start, "
          f"stopping {r['stopping_before_fe']:.3f} / stopped {r['stopped_before_fe']:.3f} s before fault_end; ran {r['run_s']:.3f} s "
          f"(reported {r['rep_run']}); consumed {r['consumed_s']:.3f} s (reported {r['rep_consumed']}); share of two vCPUs: "
          f"{r['share_run']:.4f} over the unit's run, {r['share_to_stopping']:.4f} to 'Stopping', {r['share_fault']:.4f} over fault_start..fault_end; "
          f"{r['arg']}; {r['exit']}")
json.dump(rows, open("/home/kt/sigphi-experiment/sigphi/tests/out/review-19-20/rv_journal.json", "w"), indent=1)
```

### rv20.py

```python
#!/usr/bin/env python3
"""REVIEW-19-20: the review's own recomputation of EXPLORE-20 from the raw 1-s files, for the fault day and one judged
day of one node. Imports nothing from x19_ledger.py, x20_ledger_raw.py or ktlib; reads the raw files itself.

    python rv20.py <archive> <arm> <node> <judged day> <outdir> [<dir with dNN.units.txt>]

What is computed (plan §3, §4, §8 with §12, §13 point 11, §14 point 4, and the report's readings 2, 4-6 and 11):
  - the 10-s grid: for every row of the node's interval table on the two days, the raw boundary records at its t0 and
    t1; M-F at the end record, D-F over the interval; checked against the table's d_cpu_user, d_proc_ut, mem_avail;
  - the memory and disk episodes: baseline, first full interval, mean over fault minutes 2-5, rise, detection, H;
  - windows of 1, 2, 5 and 10 s for C-S, C-U, C-I, M-A, M-F, D-F: detection in all episodes of the node, and the
    onsets on the judged day.
"""
import glob
import gzip
import json
import os
import re
import sys
import calendar
import time

import numpy as np
import pandas as pd

ROOT = "/home/kt/sigphi-experiment/killtest"
A = {"confirm": dict(fday=11, judged=[7, 8, 9, 10], shift_end=300.0), "killtest": dict(fday=8, judged=[4, 5, 6, 7], shift_end=None)}
MEAS = ["C-S", "C-U", "C-I", "M-A", "M-F", "D-F"]
LEVEL = {"C-S": 0.10, "C-U": 0.10, "C-I": 0.10, "M-A": 500.0, "M-F": 0.10, "D-F": 0.10}
CLS = {"C-S": ("cpu", "cpu_large"), "C-U": ("cpu", "cpu_large"), "C-I": ("cpu", "cpu_large"), "M-A": ("mem",), "M-F": ("mem",), "D-F": ("disk",)}
F = ["t", "pid", "bnd", "dev", "user", "nice", "sys", "idle", "iowait", "irq", "softirq", "steal", "put", "pst",
     "MemTotal", "MemAvailable", "AnonPages", "Mlocked", "cganon", "vda_io", "vda_sec", "lo_io", "lo_sec", "dm_io"]
FI = {k: i for i, k in enumerate(F)}
MB = 2.0 ** 20


def read_raw(arch, node, spans):
    """Every 1-s record of the node with t inside one of the spans -> dict s -> row (the later record wins)."""
    files = sorted(glob.glob(os.path.join(ROOT, "results", arch, "raw", node, "*.jsonl.gz")))
    rows, nfiles, devs = {}, 0, {}
    for p in files:
        m = re.search(r"-(\d{8}T\d{6})\.jsonl\.gz$", p)
        f0 = calendar.timegm(time.strptime(m.group(1), "%Y%m%dT%H%M%S"))
        if not any(f0 <= hi and f0 + 7200 >= lo for lo, hi in spans):
            continue
        nfiles += 1
        data, slave = None, None
        try:
            with gzip.open(p, "rt", encoding="utf-8") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    try:
                        r = json.loads(line)
                    except json.JSONDecodeError:
                        break
                    if "hdr" in r:
                        d = r["hdr"].get("devices") or {}
                        data, slave = d.get("data"), (d.get("slaves") or [None])[0]
                        continue
                    t = r.get("t")
                    if t is None or not any(lo <= t <= hi for lo, hi in spans):
                        continue
                    key = (data, slave)
                    devs.setdefault(key, len(devs))
                    c, pr, me, dk = r.get("cpu") or [], r.get("proc") or {}, r.get("mem") or {}, r.get("disk") or {}
                    cg = ((r.get("cg") or {}).get("ms") or {})
                    nan = float("nan")

                    def io(name, i, j):
                        v = dk.get(name)
                        return (v[i] + v[j]) if v and len(v) > j else nan
                    row = [t, r.get("pid") if r.get("pid") is not None else nan, 1.0 if ("thr" in r or "jmx" in r) else 0.0, float(devs[key])]
                    row += [c[i] if i < len(c) else nan for i in range(8)]
                    row += [pr.get("ut", nan), pr.get("st", nan), me.get("MemTotal", nan), me.get("MemAvailable", nan),
                            me.get("AnonPages", nan), me.get("Mlocked", nan), cg.get("anon", nan),
                            io("vda", 0, 4), io("vda", 2, 6), io(slave, 0, 4), io(slave, 2, 6), io(data, 0, 4)]
                    s = int(r["s"])
                    if s not in rows or rows[s][0] <= t:
                        rows[s] = row
        except (EOFError, OSError):
            pass
    return rows, nfiles, devs


class Dense:
    def __init__(self, rows):
        self.s_lo, self.s_hi = min(rows), max(rows)
        self.M = np.full((self.s_hi - self.s_lo + 1, len(F)), np.nan)
        for s, r in rows.items():
            self.M[s - self.s_lo] = [np.nan if v is None else v for v in r]
        self.n_rec = len(rows)

    def at(self, s, k):
        """Column k at the seconds s (array); NaN where there is no record."""
        i = np.asarray(s, np.int64) - self.s_lo
        ok = (i >= 0) & (i < len(self.M))
        out = np.full(len(i), np.nan)
        out[ok] = self.M[i[ok], FI[k]]
        return out


def frame(Dn, s_end, w, clk, iops):
    """Windows that end at the records of the seconds s_end and begin w s earlier."""
    e, b = np.asarray(s_end, np.int64), np.asarray(s_end, np.int64) - w

    def d(k):
        x = Dn.at(e, k) - Dn.at(b, k)
        return np.where(x >= 0, x, np.nan)
    t1, t0 = Dn.at(e, "t"), Dn.at(b, "t")
    ln = t1 - t0
    with np.errstate(invalid="ignore", divide="ignore"):
        ok = np.isfinite(ln) & (Dn.at(e, "pid") == Dn.at(b, "pid")) & (Dn.at(e, "dev") == Dn.at(b, "dev")) & (ln >= 0.5 * w) & (ln <= 1.5 * w)
        K = np.where(ln > 0, ln * 2.0 * clk, np.nan)
        own = d("put") + d("pst")
        f = {"k": e // w, "s_end": e, "t0": t0, "t1": t1, "len": ln, "okw": ok}
        f["C-S"] = (d("user") + d("nice") + d("sys") - own) / K
        f["C-U"] = (d("user") + d("nice") - d("put")) / K
        f["C-I"] = (K - d("idle") - d("iowait") - d("irq") - d("softirq") - d("steal") - own) / K
        f["M-A"] = Dn.at(e, "MemAvailable") / MB
        f["M-F"] = (Dn.at(e, "AnonPages") - Dn.at(e, "cganon")) / Dn.at(e, "MemTotal")
        f["D-F"] = (d("vda_io") - d("lo_io")) / np.where(ln > 0, ln, np.nan) / iops
        f["DF_MB"] = (d("vda_sec") - d("lo_sec")) * 512.0 / np.where(ln > 0, ln, np.nan) / MB
        f["dm"] = d("dm_io") / np.where(ln > 0, ln, np.nan)
        f["mlocked"] = Dn.at(e, "Mlocked") / MB
        f["other_anon"] = (Dn.at(e, "AnonPages") - Dn.at(e, "cganon")) / MB
    return pd.DataFrame(f)


def hits(Fr, m, valid):
    x = Fr[m].to_numpy(float)
    v = valid & np.isfinite(x)
    return v & ((x <= LEVEL[m]) if m == "M-A" else (x >= LEVEL[m])), v


def runlen(Fr, m, valid):
    """Length of the run of hits that ends at each row; rows are consecutive only when k differs by one."""
    h, v = hits(Fr, m, valid)
    k = Fr["k"].to_numpy(np.int64)
    cnt = np.zeros(len(Fr), np.int64)
    for i in np.flatnonzero(h):
        cnt[i] = cnt[i - 1] + 1 if (i > 0 and h[i - 1] and k[i] == k[i - 1] + 1) else 1
    return cnt, h, v


def detect(Fr, m, valid, fs, fe, mm=2):
    cnt, h, _ = runlen(Fr, m, valid)
    t1 = Fr["t1"].to_numpy(float)
    k = Fr["k"].to_numpy(np.int64)
    idx = np.flatnonzero(np.isfinite(t1) & (t1 > fs))
    if not len(idx):
        return dict(td=None, at_onset=False, base=False, restart=None)
    first = int(idx[0])
    # the mm windows before the one that holds fs, on successive k, all at the level
    at_onset = first - mm >= 0 and cnt[first - 1] >= mm and k[first - 1] == k[first] - 1
    td, base, restart = None, False, None
    for i in range(first, len(Fr)):
        if np.isfinite(t1[i]) and t1[i] > fe:
            break
        if cnt[i] >= mm:
            if td is None and not at_onset:
                td, base = float(t1[i] - fs), (i - mm + 1) < first
            if restart is None and (i - mm + 1) >= first:
                restart = float(t1[i] - fs)
            if (td is not None or at_onset) and restart is not None:
                break
    return dict(td=td, at_onset=bool(at_onset), base=bool(base), restart=restart)


def onsets(Fr, m, valid, mm=2):
    cnt, h, v = runlen(Fr, m, valid)
    x = Fr[m].to_numpy(float)
    out = []
    for i in np.flatnonzero(cnt == mm):
        j = i
        while j + 1 < len(Fr) and cnt[j + 1] == cnt[j] + 1:
            j += 1
        seg = x[i - mm + 1:j + 1]
        out.append(dict(i=int(i), t_onset=float(Fr["t1"].iat[i]), n=int(j - i + mm), peak=float(seg.min() if m == "M-A" else seg.max())))
    return out, int(v.sum()), int(h.sum())


def main():
    arch, arm, node, jday, out = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
    units = sys.argv[6] if len(sys.argv) > 6 else None
    a = A[arch]
    t_start = time.time()
    tab = pd.read_csv(os.path.join(ROOT, "results", arch, "work", "intervals", node + ".csv.gz"),
                      usecols=["t0", "t1", "dt", "g", "ok", "day", "clk_tck", "mem_avail", "d_cpu_user", "d_cpu_sys", "d_proc_ut", "d_proc_st", "x_disk"],
                      low_memory=False).sort_values("t0").drop_duplicates("g", keep="last").reset_index(drop=True)
    tab["okb"] = tab["ok"].astype(str).str.lower().eq("true")
    clk = float(tab["clk_tck"].iloc[0])
    iops = float(json.load(open(os.path.join(ROOT, "results", arch, "fio", node + "-fio-baseline.json")))["iops_qd4"]["iops"])
    days = [a["fday"], jday]
    spans = [(float(tab[tab["day"] == d]["t0"].min()) - 30.0, float(tab[tab["day"] == d]["t1"].max()) + 30.0) for d in days]
    rows, nfiles, devs = read_raw(arch, node, spans)
    Dn = Dense(rows)
    del rows
    res = dict(archive=arch, arm=arm, node=node, judged_day=jday, files=nfiles, records=Dn.n_rec, iops=iops, devices={str(v): k for k, v in devs.items()})
    # ---- the 10-s grid: every table row of the two days, with its raw boundary pair
    T = tab[tab["day"].isin(days)].reset_index(drop=True)
    s0 = (T["g"].to_numpy(float) * 10).astype(np.int64)
    # the end record: the next boundary record after s0 (normally s0 + 10)
    bsec = np.flatnonzero(Dn.M[:, FI["bnd"]] == 1.0) + Dn.s_lo
    pos = np.searchsorted(bsec, s0, side="right")
    s1 = np.where(pos < len(bsec), bsec[np.clip(pos, 0, len(bsec) - 1)], -1)
    chk = dict(rows=int(len(T)),
               t0_equal=int((Dn.at(s0, "t") == T["t0"].to_numpy(float)).sum()), t1_equal=int((Dn.at(s1, "t") == T["t1"].to_numpy(float)).sum()))
    for col, k in (("d_cpu_user", "user"), ("d_cpu_sys", "sys"), ("d_proc_ut", "put"), ("d_proc_st", "pst")):
        mine = Dn.at(s1, k) - Dn.at(s0, k)
        theirs = pd.to_numeric(T[col], errors="coerce").to_numpy(float)
        both = np.isfinite(theirs)
        chk[col + "_different"] = int((mine[both] != theirs[both]).sum())
    chk["mem_avail_different"] = int((Dn.at(s1, "MemAvailable") != T["mem_avail"].to_numpy(float)).sum())
    res["grid_check"] = chk
    G = T[["g", "t0", "t1", "dt", "day"]].copy()
    G["k"] = G["g"].astype(np.int64)
    dtv = G["dt"].to_numpy(float)
    okt = T["okb"].to_numpy()
    G["M-F"] = (Dn.at(s1, "AnonPages") - Dn.at(s1, "cganon")) / Dn.at(s1, "MemTotal")
    dv = lambda k: np.where((Dn.at(s1, k) - Dn.at(s0, k)) >= 0, Dn.at(s1, k) - Dn.at(s0, k), np.nan)  # noqa: E731
    G["D-F"] = (dv("vda_io") - dv("lo_io")) / dtv / iops
    G["DF_MB"] = (dv("vda_sec") - dv("lo_sec")) * 512.0 / dtv / MB
    G["dm"] = dv("dm_io") / dtv
    G["mlocked"] = Dn.at(s1, "Mlocked") / MB
    G["other_anon"] = (Dn.at(s1, "AnonPages") - Dn.at(s1, "cganon")) / MB
    xd = pd.to_numeric(T["x_disk"], errors="coerce").to_numpy(float)
    b = np.isfinite(xd) & np.isfinite(G["dm"].to_numpy(float))
    chk["x_disk_max_rel_diff"] = float(np.max(np.abs(xd[b] - G["dm"].to_numpy(float)[b]) / np.maximum(1.0, np.abs(xd[b]))))
    # ---- episodes of this node
    eps = [json.loads(l) for l in open(os.path.join(ROOT, "results", arch, "faults", "faults.jsonl")) if l.strip()]
    eps = sorted([e for e in eps if e.get("event") == "episode" and e.get("arm") == arm and e.get("node") == node and e.get("fault_start")], key=lambda e: e["n"])
    Gf = G[G["day"] == a["fday"]].reset_index(drop=True)
    okf = okt[(T["day"] == a["fday"]).to_numpy()]
    # windows of 1, 2, 5, 10 s over the whole of what was read; a window takes its day from the table row that holds its
    # end second
    day_of_g = dict(zip(tab["g"].astype(np.int64), tab["day"].astype(float)))
    W = {}
    for w in (1, 2, 5, 10):
        ks = np.arange(-(-(Dn.s_lo + w) // w), Dn.s_hi // w + 1, dtype=np.int64)
        Fr = frame(Dn, ks * w, w, clk, iops)
        Fr["day"] = [day_of_g.get(int((s - 1) // 10), np.nan) for s in Fr["s_end"].to_numpy(np.int64)]
        W[w] = Fr
    res["episodes"] = []
    for e in eps:
        fs, fe, bs = float(e["fault_start"]), float(e["fault_end"]), float(e["baseline_start"])
        se = fe if a["shift_end"] is None else min(fe, fs + a["shift_end"])
        t0 = Gf["t0"].to_numpy(float)
        r = dict(n=e["n"], fault=e["fault"], level_pct=e["level_pct"], node=node, grid={}, windows={})
        for m in ("M-F", "D-F", "DF_MB", "dm", "mlocked", "other_anon"):
            x = Gf[m].to_numpy(float)
            v = okf & np.isfinite(x)
            inb, inf = (t0 >= bs) & (t0 + 10 <= fs) & v, (t0 >= fs + 60) & (t0 + 10 <= se) & v
            ff, af = np.flatnonzero((t0 >= fs) & v), np.flatnonzero((t0 >= fe) & v)
            q = dict(baseline=float(x[inb].mean()), min2_5=float(x[inf].mean()), first_full=float(x[ff[0]]), after=float(x[af[0]]))
            q["rise"] = q["min2_5"] - q["baseline"]
            if m in ("M-F", "D-F"):
                d2, d1 = detect(Gf, m, okf, fs, fe), detect(Gf, m, okf, fs, fe, 1)
                q.update(td=d2["td"], at_onset=d2["at_onset"], uses_baseline=d2["base"], td_m1=d1["restart"])
            r["grid"][m] = q
        if e["fault"] == "mem":
            sec = np.arange(Dn.s_lo, Dn.s_hi + 1)
            tt = Dn.M[:, FI["t"]]
            j = np.flatnonzero(np.isfinite(tt) & (tt < fs))[-1]
            ma, mt = Dn.M[j, FI["MemAvailable"]], Dn.M[j, FI["MemTotal"]]
            leave = float(e["params"][0]) if e.get("params") else 300.0
            h = dict(last_record_before_fs_s=float(fs - tt[j]), mem_avail_mb=ma / MB, mem_total_mb=mt / MB, H_plan_mb=ma / MB - leave)
            if units:
                N = None
                for line in open(os.path.join(units, node + ".units.txt"), encoding="utf-8", errors="replace"):
                    if "Started kt-fault-mem.service" in line:
                        import datetime as _dt
                        ts = _dt.datetime.fromisoformat(line.split(" ", 1)[0]).timestamp()
                        if abs(ts - fs) < 30:
                            N = float(re.search(r"--vm-bytes (\d+)m", line).group(1))
                h["N_journal_mb"] = N
            rise = r["grid"]["M-F"]["rise"]
            h["rise_over_H_plan"] = rise / (h["H_plan_mb"] * MB / mt)
            if h.get("N_journal_mb"):
                h["rise_over_N"] = rise / (h["N_journal_mb"] * MB / mt)
                h["N_share"] = h["N_journal_mb"] * MB / mt
            r["H"] = h
            del sec
        for w, Fr in W.items():
            Ff = Fr[Fr["day"] == a["fday"]].reset_index(drop=True)
            val = Ff["okw"].to_numpy()
            r["windows"][str(w)] = {m: detect(Ff, m, val, fs, fe) for m in MEAS}
        res["episodes"].append(r)
    # ---- the judged day: 10-s grid (M-F, D-F) and the windows. Runs are found over everything read of the judged days;
    #      an onset is counted on the day of the window that completes it.
    Gj = G[G["day"] == jday].reset_index(drop=True)
    okj = okt[(T["day"] == jday).to_numpy()]
    res["judged_grid"] = {}
    for m in ("M-F", "D-F"):
        os_, nv, nh = onsets(Gj, m, okj)
        x = Gj[m].to_numpy(float)[okj]
        res["judged_grid"][m] = dict(onsets=len(os_), valid=nv, at_level=nh, median=float(np.nanmedian(x)), max=float(np.nanmax(x)))
    res["judged_windows"] = {}
    for w, Fr in W.items():
        Fj = Fr[Fr["day"].isin(a["judged"])].reset_index(drop=True)
        val = Fj["okw"].to_numpy()
        dd = Fj["day"].to_numpy(float)
        res["judged_windows"][str(w)] = {}
        for m in MEAS:
            os_, _, _ = onsets(Fj, m, val)
            mine = [o for o in os_ if dd[o["i"]] == jday]
            x = Fj[m].to_numpy(float)
            v = val & np.isfinite(x) & (dd == jday)
            res["judged_windows"][str(w)][m] = dict(onsets=len(mine), valid=int(v.sum()),
                                                    list=[dict(utc=time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(o["t_onset"])), n=o["n"], peak=o["peak"]) for o in mine][:40])
    res["missing_seconds_in_ok_rows"] = int(sum(1 for a_, b_, o_ in zip(s0, s1, okt) if o_ and np.isfinite(Dn.at(np.arange(a_ + 1, b_ + 1), "t")).sum() < 10))
    res["run_s"] = round(time.time() - t_start, 1)
    json.dump(res, open(os.path.join(out, f"rv20_{arch}_{node}.json"), "w"), indent=1,
              default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(json.dumps({k: res[k] for k in ("archive", "node", "judged_day", "files", "records", "iops", "grid_check", "judged_grid", "run_s")}, default=str))
    for r in res["episodes"]:
        print(r["n"], r["fault"], {m: (round(q["rise"], 4), q.get("td")) for m, q in r["grid"].items() if m in ("M-F", "D-F")},
              "1 s:", {m: (None if d["td"] is None else round(d["td"], 1), d["at_onset"], d["base"]) for m, d in r["windows"]["1"].items() if m in ("C-U", "M-F", "D-F")})
    print("judged 1 s:", {m: q["onsets"] for m, q in res["judged_windows"]["1"].items()})


if __name__ == "__main__":
    main()
```

### rv20_all.sh

```bash
#!/bin/bash
# REVIEW-19-20: the raw-file recomputation, the fault day and one judged day of each node, four jobs at a time.
# Judged days: the day that holds a reported onset where there is one (confirmatory d01 day 10: D-F's 1-s onset; d05 day 7
# and d06 day 10: C-S's two 10-s onsets; kill test n03 day 5: D-F's 1-s onset), the others spread over the judged days.
D=/home/kt/sigphi-experiment/sigphi/tests/out/review-19-20; U=/tmp/claude-1001/s/489073762874/scratchpad/hostdata
run() { $D/rv_run.sh $D/rv20_$1_$3.log $D/rv20.py $1 $2 $3 $4 $D $5; }
( run confirm dedicated d01 10 $U; run confirm dedicated d02 8 $U; run confirm dedicated d03 9 $U ) &
( run confirm dedicated d04 8 $U;  run confirm dedicated d05 7 $U; run confirm dedicated d06 10 $U ) &
( run killtest dedicated d01 6; run killtest dedicated d02 4; run killtest dedicated d03 7 ) &
( run killtest shared n01 4; run killtest shared n02 7; run killtest shared n03 5 ) &
wait
```

### rv20_cmp.py

```python
#!/usr/bin/env python3
"""REVIEW-19-20: the review's rv20 results (raw files, own reader) against the committed tables of EXPLORE-20."""
import glob, json
import numpy as np, pandas as pd
T = "/home/kt/sigphi-experiment/killtest/results/confirm/explore/tables/"
D = "/home/kt/sigphi-experiment/sigphi/tests/out/review-19-20/"
ARM = {"confirm": {"dedicated": ["d01", "d02", "d03", "d04", "d05", "d06"]}, "killtest": {"dedicated": ["d01", "d02", "d03"], "shared": ["n01", "n02", "n03"]}}
num = lambda v: None if pd.isna(v) else float(v)  # noqa: E731
for arch, arms in ARM.items():
    for arm, nodes in arms.items():
        pre = f"{T}x20_{arch}_{arm}_"
        M, De, H = pd.read_csv(pre + "ledger_matrix.csv"), pd.read_csv(pre + "detection.csv"), pd.read_csv(pre + "mem_H.csv")
        FD, FC = pd.read_csv(pre + "finer_detection.csv"), pd.read_csv(pre + "finer_onset_counts.csv")
        ncell = worst = 0; ndet = baddet = 0; nfd = badfd = 0; neps = 0; rec = files = 0; grid = []
        print(f"\n== {arch}/{arm}")
        for n in nodes:
            R = json.load(open(f"{D}rv20_{arch}_{n}.json"))
            rec += R["records"]; files += R["files"]; g = R["grid_check"]
            grid.append((n, g["rows"], g["rows"] - g["t0_equal"], g["rows"] - g["t1_equal"], g["d_cpu_user_different"] + g["d_cpu_sys_different"] + g["d_proc_ut_different"] + g["d_proc_st_different"], g["mem_avail_different"], R["missing_seconds_in_ok_rows"]))
            for e in R["episodes"]:
                neps += 1
                for m, tm in (("M-F", "M-F"), ("D-F", "D-F"), ("DF_MB", "DF_MBps"), ("dm", "dm_rate"), ("mlocked", "mlocked_mb"), ("other_anon", "other_anon_mb")):
                    r = M[(M["n"] == e["n"]) & (M["measure"] == tm)].iloc[0]
                    for a, b in (("baseline", "baseline"), ("mean_min2_5", "min2_5"), ("rise", "rise"), ("first_full", "first_full"), ("first_after_end", "after")):
                        d = abs(float(r[a]) - e["grid"][m][b]) / max(1.0, abs(float(r[a]))); worst = max(worst, d); ncell += 1
                for m in ("M-F", "D-F"):
                    d = De[(De["n"] == e["n"]) & (De["measure"] == m)].iloc[0]; q = e["grid"][m]; ndet += 1
                    th = num(d["td_s"])
                    if not ((th is None) == (q["td"] is None) and (th is None or abs(th - q["td"]) < 1e-6) and bool(d["alarm_at_onset"]) == q["at_onset"]):
                        baddet += 1; print("  DIFF 10-s detection", e["n"], m, th, q)
                for w, ms in e["windows"].items():
                    for m, q in ms.items():
                        d = FD[(FD["n"] == e["n"]) & (FD["measure"] == m) & (FD["w"] == int(w))].iloc[0]; nfd += 1
                        th, tr = num(d["td_s"]), num(d["td_restart_s"])
                        ok = (th is None) == (q["td"] is None) and (th is None or abs(th - q["td"]) < 1e-6) and bool(d["alarm_at_onset"]) == q["at_onset"] \
                            and bool(d["uses_baseline"]) == q["base"] and (tr is None) == (q["restart"] is None) and (tr is None or abs(tr - q["restart"]) < 1e-6)
                        if not ok:
                            badfd += 1; print("  DIFF finer detection", e["n"], e["fault"], m, w, th, bool(d["alarm_at_onset"]), bool(d["uses_baseline"]), tr, q)
                if "H" in e:
                    h = H[H["n"] == e["n"]].iloc[0]; q = e["H"]
                    print(f"  ep {e['n']} mem {n}: H plan {q['H_plan_mb']:.1f} (reported {h['H_plan_mb']:.1f}), N {q.get('N_journal_mb')} (reported {num(h['N_journal_mb'])}), "
                          f"M-F baseline {e['grid']['M-F']['baseline']:.4f} min 2-5 {e['grid']['M-F']['min2_5']:.4f} rise {e['grid']['M-F']['rise']:.4f}; rise ÷ N "
                          f"{q.get('rise_over_N', float('nan')):.4f} (reported {float(h['mf_rise_over_H_used']):.4f}); rise ÷ H plan {q['rise_over_H_plan']:.4f} (reported {float(h['mf_rise_over_H_plan']):.4f}); "
                          f"detection {e['grid']['M-F']['td']:.1f} s; 1 s: {e['windows']['1']['M-F']['td']:.1f}; Mlocked rise {e['grid']['mlocked']['rise']:.2f} MB; other anon rise {e['grid']['other_anon']['rise']:.2f} MB")
                if e["fault"] == "disk":
                    q = e["grid"]
                    print(f"  ep {e['n']} disk {n}: D-F baseline {q['D-F']['baseline']:.4f} first full {q['D-F']['first_full']:.4f} min 2-5 {q['D-F']['min2_5']:.4f} rise {q['D-F']['rise']:.4f} "
                          f"(× IOPS {q['D-F']['rise'] * R['iops']:.0f}); bytes form {q['DF_MB']['rise']:+.2f} MB/s; data device {q['dm']['baseline']:.0f} → {q['dm']['min2_5']:.0f} ({q['dm']['rise']:+.0f}); "
                          f"detection {q['D-F']['td']:.1f} s; 1 s: {e['windows']['1']['D-F']['td']:.1f}; after {q['D-F']['after']:.4f}")
                if e["fault"] in ("cpu", "cpu_large"):
                    print(f"  ep {e['n']} {e['fault']} {n}: C-U 1 s: {e['windows']['1']['C-U']}; 2 s {e['windows']['2']['C-U']['td']:.1f}; 5 s {e['windows']['5']['C-U']['td']:.1f}; 10 s {e['windows']['10']['C-U']['td']:.1f}")
            # the judged day
            jd = str(R["judged_day"]); line = []
            for w in ("1", "2", "5", "10"):
                for m, q in R["judged_windows"][w].items():
                    k = FC[(FC["node"] == n) & (FC["measure"] == m) & (FC["w"] == int(w))].iloc[0]
                    th = json.loads(k["by_day"])[jd]
                    flag = "" if th == q["onsets"] else "  <-- DIFFERENT"
                    if flag or (w == "1" and m in ("C-U", "M-F", "D-F")):
                        line.append(f"{m} {w} s: review {q['onsets']} reported {th}{flag}")
            j = R["judged_grid"]
            print(f"  {n} day {jd}: " + "; ".join(line) + f" | 10-s grid: M-F onsets {j['M-F']['onsets']} max {j['M-F']['max']:.4f}, D-F onsets {j['D-F']['onsets']} max {j['D-F']['max']:.4f}"
                  + "".join(f" | {m} 1 s list: " + ", ".join(f"{o['utc']} ({o['n']} s, {o['peak']:.3f})" for o in R["judged_windows"]["1"][m]["list"]) for m in ("D-F",) if R["judged_windows"]["1"][m]["list"]))
        print(f"  files read {files}, 1-s records {rec}; grid rows (node, rows, t0 unequal, t1 unequal, counter differences, mem_avail differences, ok rows short of ten seconds): {grid}")
        print(f"  episodes {neps}; 10-s matrix cells {ncell}, largest relative difference {worst:.1e}; 10-s detection records {ndet}, different {baddet}; finer detection records {nfd}, different {badfd}")
```

### rv_load.py

```python
#!/usr/bin/env python3
"""REVIEW-19-20 (c): the request rate per nominal load level on days 2-3 against days 4-10 of the confirmatory archive,
and C-S's onsets of days 2-6 against the time the runner was re-armed (DAY3.md: 19 October 2026 07:36:09 UTC).
From the interval tables and the review's own onset list (rv19.py). Imports nothing from the reviewed scripts."""
import calendar, json, time
import numpy as np, pandas as pd
ROOT = "/home/kt/sigphi-experiment/killtest/results/confirm/"
D = "/home/kt/sigphi-experiment/sigphi/tests/out/review-19-20/"
RE = calendar.timegm(time.strptime("2026-10-19 07:36:09", "%Y-%m-%d %H:%M:%S"))
STOP = calendar.timegm(time.strptime("2026-10-19 07:34:00", "%Y-%m-%d %H:%M:%S"))      # the last step at the old rate ended
nodes = ["d01", "d02", "d03", "d04", "d05", "d06"]
cells = []
for n in nodes:
    df = pd.read_csv(ROOT + f"work/intervals/{n}.csv.gz", usecols=["t0", "t1", "day", "ok", "idle", "level_pct", "x_req", "seg"], low_memory=False)
    ok = df["ok"].astype(str).str.lower().eq("true") & ~df["idle"].astype(str).str.lower().eq("true") & df["level_pct"].notna() & df["x_req"].notna()
    df = df[ok & df["day"].between(2, 10)].copy()
    df["period"] = np.where(df["t1"] <= RE, "before", "after")
    df["grp"] = np.where(df["day"] == 2, "day 2", np.where(df["day"] == 3, "day 3", "days 4-10"))
    for (g, L), q in df.groupby(["grp", "level_pct"]):
        cells.append(dict(node=n, by="day", key=g, level=int(L), n=len(q), x_req=float(q["x_req"].median())))
    for (g, L), q in df.groupby(["period", "level_pct"]):
        cells.append(dict(node=n, by="period", key=g, level=int(L), n=len(q), x_req=float(q["x_req"].median())))
    for (d, L), q in df[df["day"] >= 4].groupby(["day", "level_pct"]):
        cells.append(dict(node=n, by="each day", key=int(d), level=int(L), n=len(q), x_req=float(q["x_req"].median())))
    for (g, L), q in df[df["day"] == 3].groupby(["period", "level_pct"]):
        cells.append(dict(node=n, by="day 3 split", key=g, level=int(L), n=len(q), x_req=float(q["x_req"].median())))
    for g, q in df.groupby("period"):
        cells.append(dict(node=n, by="per pct", key=g, level=-1, n=len(q), x_req=float((q["x_req"] / q["level_pct"]).median()), p999=float(np.percentile(q["x_req"], 99.9))))
C = pd.DataFrame(cells)
C.to_csv(D + "rv_load_cells.csv", index=False)
med = lambda q: float(np.median(q))  # noqa: E731
print("median over the six nodes of the per-node medians of x_req (requests per second), by nominal load level")
print("level | day 2 | day 3 | days 4-10 (lowest to highest single day) | before the re-arm | after | before ÷ after (lowest to highest node) | day 3 before | day 3 after")
by = lambda b, k, L: C[(C["by"] == b) & (C["key"] == k) & (C["level"] == L)]  # noqa: E731
for L in sorted(set(C[C["by"] == "day"]["level"])):
    d2, d3, dl = by("day", "day 2", L), by("day", "day 3", L), by("day", "days 4-10", L)
    ed = [med(by("each day", d, L)["x_req"]) for d in range(4, 11) if len(by("each day", d, L)) == 6]
    b, a = by("period", "before", L), by("period", "after", L)
    r = [float(b[b["node"] == n]["x_req"].iloc[0] / a[a["node"] == n]["x_req"].iloc[0]) for n in nodes if len(b[b["node"] == n]) and len(a[a["node"] == n])]
    f = lambda q: f"{med(q['x_req']):,.0f}" if len(q) == 6 else (f"({len(q)} nodes)" if len(q) else "–")  # noqa: E731
    s3b, s3a = by("day 3 split", "before", L), by("day 3 split", "after", L)
    print(f"{L:3d} | {f(d2)} | {f(d3)} | {f(dl)} ({min(ed):,.0f} to {max(ed):,.0f}) | {f(b)} | {f(a)} | "
          + (f"{min(r):.2f} to {max(r):.2f}" if r else "–") + f" | {f(s3b)} | {f(s3a)}" if ed else f"{L:3d} | {f(d2)} | {f(d3)} | {f(dl)} | {f(b)} | {f(a)}")
pp = C[C["by"] == "per pct"]
for n in nodes:
    b, a = pp[(pp["node"] == n) & (pp["key"] == "before")].iloc[0], pp[(pp["node"] == n) & (pp["key"] == "after")].iloc[0]
    print(f"{n}: x_req per nominal percent, median: before {b['x_req']:.2f}, after {a['x_req']:.2f}, ratio {b['x_req'] / a['x_req']:.2f}; 99.9th percentile of x_req: before {b['p999']:,.0f}, after {a['p999']:,.0f}")
# ---- the onsets
O = pd.read_csv(D + "rv19_onsets_confirm_dedicated.csv")
O = O[(O["measure"] == "C-S") & O["day"].between(2, 6)]
print(f"\nC-S onsets on days 2-6 (review's own list): {len(O)}")
print("  the run's second interval ends (the onset) before 07:36:09:", int((O["t_onset"] < RE).sum()), "; at or after:", int((O["t_onset"] >= RE).sum()))
print("  the run's last interval ends before 07:36:09:", int((O["t_run_end"] < RE).sum()), "; at or after:", int((O["t_run_end"] >= RE).sum()))
print("  the run's last interval ends before 07:34:00 (the end of the last load step at the old rate):", int((O["t_run_end"] <= STOP).sum()))
print("  runs that begin before and end after the re-arm:", int(((O["t_run_start"] < RE) & (O["t_run_end"] >= RE)).sum()))
last = O[O["t_run_end"] < RE]["t_run_end"].max()
print("  the last run that ends before it ends at", time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(last)), "UTC")
late = O[O["t_onset"] >= RE]
for _, r in late.iterrows():
    print(f"  after: {r['node']} day {int(r['day'])} {time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(r['t_onset']))} {int(r['n']) * 10} s peak {r['peak']:.3f} level {r['level_pct']} seg {r['seg']} in_repair {r['in_repair']}")
print("  before, by day and node:", json.dumps({f"day {int(d)}": q.groupby("node").size().to_dict() for d, q in O[O["t_onset"] < RE].groupby("day")}))
```

### rv_rerun.sh

```bash
#!/bin/bash
# REVIEW-19-20: the committed scripts (HEAD aa37053; x19_ledger.py differs from f359fd2 in two lines of the figure, x20_ledger_raw.py
# from e1f69d5 in the added subcommand note2-load) run again by the review on the confirmatory archive, into the review's own folder:
# the full stages and the dry runs of before the commits. Their outputs are compared with the saved ones by rv_rerun_cmp.sh.
cd /home/kt/sigphi-experiment
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
ulimit -v 10485760
P=killtest/.venv/bin/python; D=/home/kt/sigphi-experiment/sigphi/tests/out/review-19-20
A="--archive confirm --arm dedicated"
( $P sigphi/tests/x19_ledger.py fault $A --out $D/rerun19; $P sigphi/tests/x19_ledger.py healthy $A --out $D/rerun19
  $P sigphi/tests/x19_ledger.py fault $A --out $D/rerun19 --dry-shift-days 5; $P sigphi/tests/x19_ledger.py selftest-train $A --out $D/rerun19 ) > $D/rerun19.log 2>&1 &
( $P sigphi/tests/x20_ledger_raw.py fault $A --out $D/rerun20; $P sigphi/tests/x20_ledger_raw.py healthy $A --out $D/rerun20
  $P sigphi/tests/x20_ledger_raw.py fault $A --out $D/rerun20 --dry-shift-days 5; $P sigphi/tests/x20_ledger_raw.py healthy $A --out $D/rerun20 --dry ) > $D/rerun20.log 2>&1 &
wait
```

### rv_rerun_cmp.sh

```bash
#!/bin/bash
# REVIEW-19-20: the outputs of rv_rerun.sh against the saved outputs of sessions 1 and 2 (byte for byte; run.json holds run times and is left out)
cd /home/kt/sigphi-experiment/sigphi/tests/out
for pair in "review-19-20/rerun19 explore-19" "review-19-20/rerun20 explore-20"; do set -- $pair
  for st in fault healthy dry-fault selftest-train dry-healthy; do
    [ -d $1/confirm-dedicated/$st ] || continue
    same=0; diff=0; miss=0
    for f in $1/confirm-dedicated/$st/*; do b=$(basename $f); [ $b = run.json ] && continue
      o=$2/confirm-dedicated/$st/$b
      if [ ! -e $o ]; then miss=$((miss+1)); echo "   no saved $o"; continue; fi
      case $b in *.gz) if cmp -s <(zcat $f) <(zcat $o); then same=$((same+1)); else diff=$((diff+1)); echo "   DIFFERENT $b"; fi;;
                 *) if cmp -s $f $o; then same=$((same+1)); else diff=$((diff+1)); echo "   DIFFERENT $b"; fi;; esac
    done
    echo "$2 confirm-dedicated/$st: identical $same, different $diff, no saved file $miss"
  done
done
```

### rv20_fd.py

```python
#!/usr/bin/env python3
"""REVIEW-19-20: the finer-window onsets on the fault day, one node: every onset of C-S, C-U and D-F with windows of 1 and
2 s, as inside a fault or outside, and for those outside the distance to the nearest fault_start or fault_end on the
node. Uses the review's own rv20.py (reader, windows, runs).   python rv20_fd.py <archive> <arm> <node> <outdir>"""
import json, os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv20 as R
arch, arm, node, out = sys.argv[1:5]
a = R.A[arch]
tab = pd.read_csv(os.path.join(R.ROOT, "results", arch, "work", "intervals", node + ".csv.gz"), usecols=["t0", "t1", "g", "day", "clk_tck"], low_memory=False)
tab = tab.sort_values("t0").drop_duplicates("g", keep="last")
iops = float(json.load(open(os.path.join(R.ROOT, "results", arch, "fio", node + "-fio-baseline.json")))["iops_qd4"]["iops"])
fd = tab[tab["day"] == a["fday"]]
rows, _, _ = R.read_raw(arch, node, [(float(fd["t0"].min()) - 30, float(fd["t1"].max()) + 30)])
Dn = R.Dense(rows)
day_of_g = dict(zip(fd["g"].astype(np.int64), fd["day"].astype(float)))
eps = [json.loads(l) for l in open(os.path.join(R.ROOT, "results", arch, "faults", "faults.jsonl")) if l.strip()]
eps = [e for e in eps if e.get("event") == "episode" and e.get("arm") == arm and e.get("node") == node and e.get("fault_start")]
res = []
for w in (1, 2):
    ks = np.arange(-(-(Dn.s_lo + w) // w), Dn.s_hi // w + 1, dtype=np.int64)
    Fr = R.frame(Dn, ks * w, w, float(tab["clk_tck"].iloc[0]), iops)
    Fr = Fr[[int((s - 1) // 10) in day_of_g for s in Fr["s_end"].to_numpy(np.int64)]].reset_index(drop=True)
    for m in ("C-S", "C-U", "D-F"):
        os_, _, _ = R.onsets(Fr, m, Fr["okw"].to_numpy())
        for o in os_:
            t = o["t_onset"]
            ins = [e["n"] for e in eps if e["fault_start"] < t <= e["fault_end"]]
            near = min(((abs(t - e[k]), e["n"], e["fault"], k, t - e[k]) for e in eps for k in ("fault_start", "fault_end")), default=(None,) * 5)
            res.append(dict(node=node, w=w, measure=m, utc=time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t)), n_windows=o["n"], peak=o["peak"],
                            inside=ins[0] if ins else None, nearest_ep=near[1], nearest_fault=near[2], nearest_edge=near[3], s_from_edge=near[4]))
json.dump(res, open(os.path.join(out, f"rv20_fd_{arch}_{node}.json"), "w"), indent=1)
print(node, {(w, m): (sum(1 for r in res if r["w"] == w and r["measure"] == m), sum(1 for r in res if r["w"] == w and r["measure"] == m and r["inside"] is None)) for w in (1, 2) for m in ("C-S", "C-U", "D-F")})
```

### rv20_fd_all.sh

```bash
#!/bin/bash
# REVIEW-19-20: rv20_fd.py for every node, four at a time
D=/home/kt/sigphi-experiment/sigphi/tests/out/review-19-20
run() { $D/rv_run.sh $D/rv20_fd_$1_$3.log $D/rv20_fd.py $1 $2 $3 $D; }
( run confirm dedicated d01; run confirm dedicated d02; run confirm dedicated d03 ) &
( run confirm dedicated d04; run confirm dedicated d05; run confirm dedicated d06 ) &
( run killtest dedicated d01; run killtest dedicated d02; run killtest dedicated d03 ) &
( run killtest shared n01; run killtest shared n02; run killtest shared n03 ) &
wait
```

### rv20_fd_read.py

```python
#!/usr/bin/env python3
"""REVIEW-19-20: reads rv20_fd_*.json: the 1-s and 2-s onsets on the fault day that lie outside every fault, and how far
each is from the nearest fault_start or fault_end on its node."""
import glob, json
for arch in ("confirm", "killtest"):
    R = sum((json.load(open(f)) for f in sorted(glob.glob(f"/home/kt/sigphi-experiment/sigphi/tests/out/review-19-20/rv20_fd_{arch}_*.json"))), [])
    for m, w in (("C-U", 1), ("C-U", 2), ("C-S", 1), ("C-S", 2), ("D-F", 1)):
        q = [r for r in R if r["measure"] == m and r["w"] == w and r["inside"] is None]
        near = [r for r in q if r["s_from_edge"] is not None and -3 <= r["s_from_edge"] <= 3]
        rec = [r for r in q if r["s_from_edge"] is not None and r["nearest_edge"] == "fault_end" and (595 <= r["s_from_edge"] <= 605 or 895 <= r["s_from_edge"] <= 905 or 295 <= r["s_from_edge"] <= 305)]
        print(arch, m, f"{w} s: all {sum(1 for r in R if r['measure'] == m and r['w'] == w)}, outside any fault {len(q)}; within 3 s of a fault_start or fault_end: {len(near)}; "
              f"300, 600 or 900 s (± 5 s) after a fault_end, where the recovery ends: {len(rec)}")
        if m == "C-S" and arch == "killtest":
            continue
        for r in q:
            edge = "no episode on this node" if r["s_from_edge"] is None else f"ep {r['nearest_ep']} ({r['nearest_fault']}) {r['nearest_edge']} {r['s_from_edge']:+.1f} s"
            print(f"    {r['node']} {r['utc']} {r['n_windows'] * w} s peak {r['peak']:.3f}; nearest: {edge}")
```

