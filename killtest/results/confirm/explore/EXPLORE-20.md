# EXPLORE-20: the capacity ledger on the raw 1-s records — results (exploratory, labelled; decides nothing)

## Errata after the independent review, 2026-12-08 (`REVIEW-19-20.md`, commit `f02e6cd`)

**What was wrong.** Two digits in two sentences, one thing the report left out, and one column that was not marked as a mix. The review recomputed every headline number with its own scripts and found each as reported (`REVIEW-19-20.md` §1–§3). Nothing was re-run for these errata. The counts of erratum 3 are read from the committed tables (`tables/x20_report.md`, `tables/x20_*_finer_fault_day_onsets.csv`); the ratios of errata 1 and 2, the places of erratum 3 and the split of erratum 4 are the review's. No number of the go-on rule and no expectation changes. The outcome stands as reported: go on by the rule.

1. **§9, one digit (review §4.1).** "C-I's rises are 75–86% of it" was wrong. C-I's rises in the four `disk` episodes (0.0991, 0.1438, 0.0995, 0.1345) against fio's shares (0.1209, 0.1684, 0.1330, 0.1738) are 82.0%, 85.4%, 74.8% and 77.4%: **75–85%**. The sentence on C-S beside it (79–95%) is right.
2. **§4, one digit (review §4.1).** "M-F's rise is 1.4–1.5 MB above N" was wrong. The rise less N is 1.48, 1.47, 1.47 and 1.28 MB in episodes 19–22 (`tables/x20_confirm_dedicated_mem_H.csv`): **1.3–1.5 MB**. The ratios 1.0010, 1.0010, 1.0010 and 1.0009 are right.
3. **The finer windows' onsets on the fault day outside the faults were in the tables and not in the report (review §4.2).** Plan §12 point 14 has the report list every onset of a primary rule on the fault day as inside or outside a fault. §5 does this on the 10-s grid. For the finer windows, onsets outside any fault, all nodes (of all onsets on the fault day):

   | measure, window | confirmatory | kill test, dedicated | kill test, shared |
   |---|---|---|---|
   | C-S, 1 s | 19 (of 325) | 674 (of 798) | 2,082 (of 2,232) |
   | C-S, 2 s | 4 (of 145) | 332 (of 397) | 949 (of 1,033) |
   | C-S, 5 s | 0 (of 45) | 113 (of 130) | 337 (of 375) |
   | C-U, 1 s | 10 (of 22) | 8 (of 16) | 4 (of 50) |
   | C-U, 2 s | 1 (of 8) | 1 (of 7) | 0 (of 19) |
   | C-U, 5 s | 0 (of 6) | 0 (of 5) | 0 (of 12) |
   | C-I, 1 s | 2,260 (of 2,404) | 3,394 (of 3,511) | 3,689 (of 3,871) |
   | C-I, 2 s | 771 (of 836) | 1,586 (of 1,661) | 1,650 (of 1,743) |
   | C-I, 5 s | 190 (of 210) | 447 (of 477) | 659 (of 703) |
   | D-F, 1 s | 0 (of 68) | 0 (of 33) | 1 (of 20) |
   | D-F, 2 and 5 s | 0 | 0 | 0 |
   | M-A, M-F, 1, 2 and 5 s | 0 | 0 | 0 |

   - With 10-s windows, computed again from the raw records, the same tables give C-S 0, 61 and 165, C-U 0 on all three, and C-I 69, 195 and 326.
   - Where they fall, by the review (§4.2; its figures, not recomputed here). Of C-U's 10 on the confirmatory archive, three lie within 0.4 s of a `fault_start` or `fault_end`, two lie 602 s after a `fault_end`, where the recovery ends, and five lie between 08:25 and 09:19 UTC, before the node's first episode, one on each of d02–d06; the review did not look for the cause of these five. Of C-U's 12 on the kill test, six lie within 0.2 s of a fault's start or end, three at the end of a recovery, two at 20:20 UTC on nodes that have no episode (d01, n01), and one 367 s before episode 6. D-F's one is on n03, 9 October 17:37:43 UTC, 3 s, peak 0.196, 305 s after episode 11's `fault_end`.
   - So most of C-U's sit at the moments the fault tool or the orchestrator calls the node, which is §7.1's reading.
4. **§10.2, the day-3 column mixes both periods (review §4.5).** The runner was re-armed at 07:36:09 UTC on 19 October, inside day 3, so the column "day 3" holds hours at the old rate and hours at the new one. The review's split: at 80%, 3,919 is 4,141 before the re-arm and 2,050 after; at 50%, 1,433 is 2,608 and 1,278. `DAY3.md` gives the offered rate as level × 9,144.59 op/s before the switch and level × 4,572.30 after it: a factor of 2.000. The report's "about twice" and "1.9–2.2" are the nodes' served rate per nominal percent and are right.

**Changed statements (old → new; additions in bold and marked "(erratum)"):**
- §9: "C-I's rises are 75–86% of it." → "C-I's rises are **75–85%** of it **(erratum)**."
- §4: "M-F's rise is 1.4–1.5 MB above N." → "M-F's rise is **1.3–1.5 MB** above N **(erratum)**."
- §7: a new §7.4 with the table above.
- §10.2: the line under the table is followed by the sentences on the day-3 column and `DAY3.md`'s factor.
- §2: two deviations added, both dated 8 December 2026. Point 8 (review §4.4): the builder also read the hours between the last judged day and the fault day, and no measure uses them. Point 9 (review §4.3, the author's note 3): the finer windows' onset lists of C-S, C-U, M-A, M-F and D-F are committed.
- §12: the line on the finer windows' onset lists says what is now committed.

**Unchanged:** the go-on rule and its table, every measure, every detection time and onset count, the expectations, and every other statement. `tables/x20_report.md`, `tables/x20_summary.json` and the other tables are as generated and are not touched; three files are added (`tables/x20_confirm_dedicated_finer_onsets.csv`, `tables/x20_killtest_dedicated_finer_onsets.csv.gz`, `tables/x20_killtest_shared_finer_onsets.csv.gz`). The review's points 6 and 7 (§4.6: which line ends a unit's run; §4.7: the kill test's N read from Mlocked) are noted and change nothing here. The author's closing note is `PLAN-19-20.md` §15.

**8 December 2026 (UTC), session 2 of the ledger sessions.** Plan: `PLAN-19-20.md` (`32c7824`) with the author's note 1, its §13 (`2d62fd6`), and note 2, its §14 (`c482046`). Script: `sigphi/tests/x20_ledger_raw.py`, committed before its first full run (`e1f69d5`). Tables as generated: `tables/x20_report.md` (every episode, every onset), `tables/x20_summary.json`, `tables/x20_*.csv`. Exploratory: it changes no registered word, verdict, model, config or report. The frozen design stays primary.

M-F = (AnonPages − the `anon` of Cassandra's cgroup) ÷ MemTotal at an interval's end record. D-F = (I/Os of `vda` − I/Os of `loop0`) per second ÷ the node's measured IOPS. Both are read on the 10-s grid of the interval tables, from the raw boundary records. Primary rules: 0.10 in 2 consecutive intervals. Rise = mean over fault minutes 2–5 less the baseline mean. Detection times are from `fault_start`.

## 1. The go-on rule (plan §5, with §13 point 5 and §14 point 1), confirmatory archive

**Outcome by the rule: go on.** All three classes were tested and each meets its three conditions. The forms: CPU with C-S, memory with M-F, disk with D-F.

| class | 1. speed: every episode detected within 30 s | 2. size: mean rise within ±15% of the injected size | 3. quiet: at most 3 onsets on the judged days 7–10 (24.00 node-days) | class |
|---|---|---|---|---|
| CPU, C-S (from `EXPLORE-19.md`) | met: 13.9–19.8 s in the six episodes | met: `cpu` 0.2450–0.2813 of 0.25, `cpu_large` 0.5182 and 0.5463 of 0.50 | met: 2 onsets | **met** |
| memory, M-F | met: 16.5, 13.7, 12.2, 19.7 s (episodes 19–22) | met: rise ÷ (H ÷ MemTotal) = 1.0010, 1.0010, 1.0010, 1.0009 | met: 0 onsets | **met** |
| disk, D-F | met: 17.5, 21.0, 19.3, 17.8 s (episodes 3, 8, 13, 17) | met: 0.2499 and 0.2499 of 0.25 on d04, 0.5001 and 0.5002 of 0.50 on d05 | met: 0 onsets | **met** |

**The CPU line, as §14 point 1 has it.**

- **By the rule as written: CPU is met with C-S**, the first form in the fixed order C-S, C-U, C-I. With C-S, today's signature is enough.
- **The author's reading, beside it: C-U is the form to carry forward.** The author's reasons, all from `EXPLORE-19.md`:
  - C-U meets all three conditions on the confirmatory archive and on both arms of the kill test. C-S fails quiet on both arms (240 and 980 onsets).
  - On the healthy days outside the judged ones C-U has 5 onsets and C-S has 321.
  - C-U fires in the six CPU episodes only. C-S also fires in the four `ddelay` and the four `disk` episodes.
- With C-U the signature needs two more quantities (the system's user time and the process's user time).
- §9 and §10 below add two findings that bear on this reading. C-S's rises in the `ddelay` and `disk` episodes are CPU time that others really used. C-S's 313 onsets on day 2 and early day 3 fall in hours when the nodes were run at about twice the later request rate.

**The size condition for disk was decidable.** fio's own logs are missing (§5's clause), but D-F rose to 99.9–100.0% of the cap in all four episodes, so the "not decidable" case (a rise below 85%) did not arise. Reading 8 (how to count a class that is not decidable) was not needed.

**The kill-test archive, read by the same conditions, each arm on its own (beside; does not decide):**

| | dedicated arm (d01–d03) | shared arm (n01–n03) |
|---|---|---|
| CPU (from `EXPLORE-19.md`) | met with C-U (C-S fails quiet: 240 onsets) | met with C-U (C-S fails quiet: 980 onsets) |
| memory, M-F: speed | met: 13.4, 18.3, 11.4, 16.9 s | met: 15.9, 10.4, 11.1, 11.3 s |
| memory, M-F: size | met: 1.0002, 1.0008, 0.9968, 1.0018 of H ÷ MemTotal | met: 1.0002, 1.0053, 1.0028, 1.0027 |
| memory, M-F: quiet (at most 1 in 12 node-days) | met: 0 onsets | met: 0 onsets |
| disk, D-F: speed | met: 19.0, 19.8, 23.4, 22.0 s | met: 18.8, 16.4, 15.8, 23.0 s |
| disk, D-F: size (0.25 in each) | met: 0.2494, 0.2498, 0.2501, 0.2500 | met: 0.2500, 0.2499, 0.2500, 0.2471 |
| disk, D-F: quiet | met: 0 onsets | met: 0 onsets |
| read by the rule | go on, with C-U | go on, with C-U |

On the shared arm the steal share during the fault is below 0.05 in every episode, so the size condition is read for all of them. The kill-test archive has no node journal, so H there is the plan's H.

## 2. Deviations and what was seen before the script's commit (8 December 2026)

1. **Order of the commit and the full replication.** The session instructions put the full build and the replication before the script's commit. This session committed the script after the build and the replication on training days only (confirmatory days 4–6, kill test shared arm days 2–3; both passed), and ran the full build and the full replication after the commit. The full replication passed (§3). No raw record of a judged or fault day was read before the commit.
2. **Days built.** Plan §8 item 1 names the fault day and the judged days. The builder also read the other healthy days (confirmatory 2–6, kill test 2–3), so that §7's "other healthy days" column exists for M-F and D-F (reading 1, fixed in `LOG.md` before the script was written). They enter no condition.
3. **One table added to the script after the first full run.** The screen of §10 showed that the request rate per nominal load level was about double on day 2. The subcommand `note2-load` (one function, marked in the script) was added to follow this by hour and by request rate. A first version converted the onset times wrongly and counted all 321 onsets as before the switch. It was fixed before any of its numbers was used. No other code changed, and `tables/x20_report.md` and `tables/x20_summary.json` are byte-identical when regenerated with the final script.
4. **The journals hold no "mem: hog of N MB" line.** The tool writes it to the ssh call's stderr, which no archive kept. N is taken from systemd's line for the tool's unit ("Started kt-fault-mem.service … `--vm-bytes Nm`"), which is the same number.
5. **Arithmetic on the units' "Consumed … CPU time".** Reading 15 said nothing would be computed from these lines. §8 gives the consumed seconds as a share of the two vCPUs, because it bears on §14 points 2 and 5. It is marked there as this session's arithmetic. E11 is not re-read.
6. **One ad-hoc reading**, not a table of the script: the 1-s windows of three episodes (1, 4, 6) around `fault_start`, to see why 1-s runs begin in the baseline (§6).
7. **Seen before the script's commit, on training days only:**
   - the builder and the replication, as in point 1;
   - dry runs of the fault, healthy, note-2 and report code with the episodes moved onto day 6 (confirmatory) and day 3 (kill test, shared arm). They showed the training-day levels: M-F 0.025–0.026, D-F 0.0001–0.0003, no onset of either; and the finer windows' training-day counts (1-s windows: C-S 83, C-U 73, C-I 3,289 onsets in 18 node-days);
   - the fault tool's journal lines of 27 October (allowed by §13 point 11). They hold no ledger measure.
   - Nothing was changed after the dry runs except the dry-run switch of the note-2 code itself.
8. **(Added 8 December 2026, erratum; `REVIEW-19-20.md` §4.4.) The builder also read the hours between the last judged day and the fault day.** It takes one span from the first to the last day used. On the confirmatory archive this is 26 October 21:00 to 27 October 08:07 UTC, on the kill test 8 October 21:00 to 9 October 11:41 (the review's times). No measure uses these records: a window takes its day from a table row, and no row lies there.
9. **(Added 8 December 2026, with the author's note 3, `PLAN-19-20.md` §15 point 5.) The finer windows' onset lists of C-S, C-U, M-A, M-F and D-F are committed.** They are the rows of `sigphi/tests/out/explore-20/*/healthy/finer_onsets.csv.gz` as saved on 8 December, without C-I's rows, copied and not recomputed. Rule 7 of the session instructions keeps tables built from the raw 1-s files under `sigphi/tests/out/`. The lists hold onsets (node, measure, window, day, time, length, peak) and no raw record, and the author accepts this as a deviation from that rule.

## 3. The builder and the replication (plan §8 items 1 and 2)

- **The 1-s tables.** One per node, built one node at a time as a detached job. Confirmatory: 244 hourly files and 867,629–870,221 records a node, 74–77 s and 0.96 GB peak memory each. Kill test: 171 files and 595,683–607,803 records a node, 49–51 s and 0.70 GB each. No duplicate record was dropped. They stay under `sigphi/tests/out/explore-20/tables1s/` (git-ignored).
- **Against the interval tables: passed.** On every table row of the days used (confirmatory days 2–11: 82,987–82,988 rows a node; kill test days 2–8: 55,420–55,483), the raw boundary differences equal `d_cpu_user`, `d_cpu_sys`, `d_proc_ut` and `d_proc_st` exactly, and the end record's MemAvailable equals `mem_avail` exactly. Every row has its raw pair. The 1-s differences summed inside each interval equal the boundary difference. The data device's rate from the raw records equals `x_disk` to 15 digits.
- **EXPLORE-06's ratios: reproduced.** By its own method on the 1-s tables the eight contention episodes of the kill test give 0.997646, 0.999701, 1.000921, 1.000049 (dedicated) and 1.000200, 0.999559, 0.999695, 0.988560 (shared), equal to `q6_contention.csv` to six decimals: 0.989–1.001, as reported.
- **Missing seconds.** Some 10-s intervals hold fewer than ten 1-s records. Confirmatory: 919 intervals on d01, 27 on d05, none on the other four. Kill test: 4,142, 1,620 and 3,009 on d01–d03; 4, 12 and 2,261 on n01–n03. The 10-s measures do not need them. In the finer windows a missing second is an invalid window and ends a run, so the kill test's dedicated arm has 11.63 node-days of valid 1-s windows on its judged days, of 12.

## 4. Memory: M-F in the four `mem` episodes

| ep | load, node | H by the plan (MB) | N in the journal (MB) | H ÷ MemTotal (N) | baseline | first full interval | mean, fault min 2–5 | rise | rise ÷ H (N) | rise ÷ H (plan) | detection s | first interval at 0.10 s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 19 | 60%, d02 | 1,403.5 | 1,426 | 0.3642 | 0.0264 | 0.3909 | 0.3909 | 0.3645 | 1.0010 | 1.0171 | 16.5 | 6.5 |
| 20 | 60%, d06 | 1,421.8 | 1,437 | 0.3670 | 0.0261 | 0.3934 | 0.3934 | 0.3673 | 1.0010 | 1.0118 | 13.7 | 3.7 |
| 21 | 85%, d02 | 1,427.4 | 1,440 | 0.3677 | 0.0264 | 0.3945 | 0.3945 | 0.3681 | 1.0010 | 1.0098 | 12.2 | 2.2 |
| 22 | 85%, d06 | 1,449.0 | 1,445 | 0.3690 | 0.0261 | 0.3955 | 0.3955 | 0.3693 | 1.0009 | 0.9981 | 19.7 | 9.7 |

- **H.** The size condition uses N, the tool's own figure (§13 point 11). The plan's H (MemAvailable at the last record before `fault_start`, less 300 MB) differs from N by −22 to +4 MB. With either H the size condition is met.
- **The rise is the hog.** Mlocked rises by N + 0.02 MB in each episode. M-F's rise is **1.3–1.5 MB** above N **(erratum)**.
- **After the fault** M-F is back at its baseline in the first interval after `fault_end` (0.0261–0.0264).
- **In the other 18 episodes** M-F moves by at most 0.0015 (the four `disk` episodes; 0.0007–0.0008 in the six CPU episodes) and its rule never fires.
- **M-A beside** (from `EXPLORE-19.md`): detection at the same times (16.5, 13.7, 12.2, 19.7 s), 297–310 MB over fault minutes 2–5.

## 5. Disk: D-F in the four `disk` episodes

| ep | load, node | injected | cap (reads/s) | measured IOPS | baseline | first full interval | mean, fault min 2–5 | rise | rise in I/Os per s | rise ÷ injected | bytes form, rise (MB/s) | data device, I/Os per s: baseline → min 2–5 | detection s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3 | 60%, d04 | 0.25 | 8,293 | 33,172.9 | 0.0005 | 0.2515 | 0.2504 | 0.2499 | 8,289 | 0.9994 | +32.20 | 3,732 → 2,853 | 17.5 |
| 8 | 60%, d05 | 0.50 | 18,480 | 36,961.0 | 0.0004 | 0.5013 | 0.5005 | 0.5001 | 18,484 | 1.0002 | +72.26 | 3,222 → 3,311 | 21.0 |
| 13 | 85%, d04 | 0.25 | 8,293 | 33,172.9 | 0.0005 | 0.2525 | 0.2505 | 0.2499 | 8,290 | 0.9996 | +32.34 | 3,723 → 2,844 | 19.3 |
| 17 | 85%, d05 | 0.50 | 18,480 | 36,961.0 | 0.0006 | 0.5014 | 0.5008 | 0.5002 | 18,489 | 1.0005 | +72.22 | 4,236 → 4,233 | 17.8 |

- **fio reached its cap on both nodes**, also at 0.50 on d05. The journal's unit line confirms the caps (`--rate_iops=8293` and `18480`).
- **The data device's own I/O rate** falls by 880 and 878 I/Os per s on d04, is flat in episode 17 (−3) and rises a little in episode 8 (+89, 2.8%).
- **The bytes form** (sectors × 512) rises by 32.2–32.3 MB/s on d04 and 72.2–72.3 MB/s on d05, which is the cap × 4 KB. Its baseline is 0.4–0.5 MB/s. It has no rule.
- **After the fault** D-F is back at 0.0007–0.0015 in the first interval.
- **In the other 18 episodes** D-F moves by at most 0.0011 and its rule never fires.
- **On the fault day** M-F and D-F have 8 onsets on all nodes, the 8 episodes themselves. Neither has an onset outside a fault.

**Naming, all 22 episodes.** M-F and M-A fire in the four `mem` episodes and in no other. D-F fires in the four `disk` episodes and in no other. C-U fires in the six CPU episodes and in no other. C-S and C-I fire in the six CPU, the four `disk` and the four `ddelay` episodes (C-I also once in `mem` episode 22). No rule fires in the four `net` episodes. The table for every episode is in `tables/x20_report.md`.

## 6. The healthy days

### 6.1 Levels and onsets on the 10-s grid

Judged days 7–10, per node (lowest to highest node):

| measure | median | 99th percentile | 99.9th percentile | largest interval |
|---|---|---|---|---|
| M-F | 0.0260 to 0.0268 | 0.0260 to 0.0272 | 0.0265 to 0.0275 | 0.0683 to 0.0691 |
| D-F | 0.0002 to 0.0003 | 0.0017 to 0.0053 | 0.0033 to 0.0147 | 0.0111 to 0.0359 |

- **M-F does not move with load.** Its median is 0.0259–0.0268 at every load level from idle to 95%: about 102–105 MB of anonymous memory outside Cassandra's cgroup.
- **D-F grows a little with load,** from 0.0000–0.0001 idle to 0.0003–0.0006 at 95%.
- **d01's D-F reads about three times higher than the others'** at its tail (99.9th percentile 0.0147 against 0.0033–0.0044). Its measured IOPS is 9,905 against 32,776–36,961 on the other five, and D-F divides by it.

| measure | judged days 7–10: onsets | per node-day | other healthy days 2–6 (29.99 node-days): onsets | share of valid intervals at or above 0.10, all healthy days |
|---|---|---|---|---|
| M-F | 0 | 0 | 0 | 0 |
| D-F | 0 | 0 | 0 | 0 |

No interval of any healthy day of either archive is at or above 0.10, for M-F or for D-F.

### 6.2 Trade-off (judged-day onsets against the detection times of the class's episodes)

| measure | level | m = 1: onsets; detection s | m = 2: onsets; detection s | m = 3: onsets; detection s |
|---|---|---|---|---|
| M-F | 0.05 | 21; 6, 4, 2, 10 | 12; 16, 14, 12, 20 | 7; 26, 24, 22, 30 |
| M-F | 0.10, 0.15, 0.20 | 0; 6, 4, 2, 10 | 0; 16, 14, 12, 20 | 0; 26, 24, 22, 30 |
| D-F | 0.05, 0.10, 0.15 | 0; 7, 11, 9, 8 | 0; 17, 21, 19, 18 | 0; 27, 31, 29, 28 |
| D-F | 0.20 | 0; 17, 11, 9, 8 | 0; 27, 21, 19, 18 | 0; 37, 31, 29, 28 |

M-F's largest healthy interval is 0.068–0.069 on every node, so the level 0.05 has onsets and 0.10 has none. With m = 1 both measures detect in 2–11 s and still have no judged-day onset at 0.10.

## 7. Finer windows (plan §8 item 4, §13 point 11, §14 point 4)

Windows of 1, 2 and 5 s, the same levels, m = 2. The row "10 s" is computed again from the raw records by the same code. It reproduces `EXPLORE-19.md` exactly (detection times, 2, 0 and 311 onsets), which checks the window code.

### 7.1 Per form: the three CPU forms, confirmatory archive

Detection times in the six CPU episodes in order (4, 6, 9, 10, 15, 18), then the judged days.

| form | window | detection s | detection s with the count restarted at the onset window | judged-day onsets | per node-day |
|---|---|---|---|---|---|
| C-S | 1 s | 0.9, at onset, 1.3, 0.6, 0.9, 0.8 | 1.9, 1.8, 1.3, 1.6, 1.9, 1.8 | 84 | 3.50 |
| C-S | 2 s | 1.9, 1.8, 3.3, 2.6, 1.9, 1.8 | 3.9, 3.8, 3.3, 2.6, 3.9, 3.8 | 43 | 1.79 |
| C-S | 5 s | 5.9, 9.8, 9.3, 6.6, 8.9, 7.8 | the same | 10 | 0.42 |
| C-S | 10 s | 15.9, 19.8, 19.3, 16.6, 13.9, 17.8 | the same | 2 | 0.083 |
| C-U | 1 s | 1.9, at onset, 1.3, 0.6, 0.9, 1.8 | 1.9, 1.8, 1.3, 1.6, 1.9, 1.8 | 70 | 2.92 |
| C-U | 2 s | 3.9, 1.8, 3.3, 2.6, 3.9, 3.8 | 3.9, 3.8, 3.3, 2.6, 3.9, 3.8 | 35 | 1.46 |
| C-U | 5 s | 10.9, 9.8, 9.3, 6.6, 8.9, 7.8 | the same | 4 | 0.17 |
| C-U | 10 s | 15.9, 19.8, 19.3, 16.6, 13.9, 17.8 | the same | 0 | 0 |
| C-I | 1 s | 0.9, at onset, 1.3, 0.6, 0.9, 0.8 | 1.9, 1.8, 1.3, 1.6, 1.9, 1.8 | 8,047 | 335.3 |
| C-I | 2 s | 1.9, 1.8, 3.3, 2.6, 1.9, 1.8 | 3.9, 3.8, 3.3, 2.6, 3.9, 3.8 | 3,018 | 125.8 |
| C-I | 5 s | 5.9, 4.8, 9.3, 6.6, 8.9, 7.8 | 5.9, 9.8, 9.3, 6.6, 8.9, 7.8 | 815 | 33.96 |
| C-I | 10 s | 15.9, 19.8, 19.3, 16.6, 13.9, 17.8 | the same | 311 | 12.96 |

- **Every form detects all six episodes within 2 s with 1-s windows** once the count starts at the onset window (1.3–1.9 s), and within 4 s with 2-s windows.
- **The price is on the judged days.** C-U goes from 0 onsets (10 s) to 4 (5 s), 35 (2 s) and 70 (1 s). C-S goes from 2 to 10, 43 and 84. C-I is not quiet at any width.
- **With 1-s and 2-s windows runs begin before `fault_start`.** In 4 of the 6 episodes the detecting 1-s run of C-S holds a baseline window, and episode 6 is an alarm at onset (the two windows before the onset window already meet the rule). The ad-hoc reading of episodes 1, 4 and 6 shows why: C-S reads 0.21–0.30 in the one or two seconds before `fault_start`, in the `net` episode too. This is the ssh and sudo call that starts the fault. The journal puts the sudo call 0.05–0.31 s before `fault_start` (§8).
- **Outside its class** the same call makes 1-s C-U fire in three `net`, two `disk` and two `mem` episodes within a second of `fault_start`. With 2-s windows C-U fires outside its class once (episode 20), with 5-s windows never. The full list is in `tables/x20_report.md`.

### 7.2 Per measure: M-A, M-F and D-F, confirmatory archive

Detection times in the class's four episodes in order, then the judged days.

| measure | window | detection s | judged-day onsets |
|---|---|---|---|
| M-A | 1 s | 2.5, 2.7, 2.2, 2.7 | 0 |
| M-A | 2 s | 4.5, 3.7, 4.2, 3.7 | 0 |
| M-A | 5 s | 6.5, 8.7, 7.2, 9.7 | 0 |
| M-A | 10 s | 16.5, 13.7, 12.2, 19.7 | 0 |
| M-F | 1 s | 1.5, 1.7, 2.2, 1.7 | 0 |
| M-F | 2 s | 2.5, 3.7, 4.2, 3.7 | 0 |
| M-F | 5 s | 6.5, 8.7, 7.2, 9.7 | 0 |
| M-F | 10 s | 16.5, 13.7, 12.2, 19.7 | 0 |
| D-F | 1 s | 2.5, 2.0, 2.3, 1.8 | 1 |
| D-F | 2 s | 3.5, 3.0, 3.3, 3.8 | 0 |
| D-F | 5 s | 7.5, 11.0, 9.3, 7.8 | 0 |
| D-F | 10 s | 17.5, 21.0, 19.3, 17.8 | 0 |

- **Memory and disk detect within 2.5 s with 1-s windows and stay quiet.** M-A and M-F have no judged-day onset at any width. No detecting run begins in the baseline.
- **D-F's one 1-s onset** is on d01, 26 October 15:26:10 UTC (day 10): 2 s long, peak 0.118. d01 is the node with the low measured IOPS (§6.1).
- **Outside their class** M-A, M-F and D-F detect nothing at any width.

### 7.3 The kill-test archive

| measure, window | dedicated arm: detection s; judged-day onsets | shared arm: detection s; judged-day onsets |
|---|---|---|
| C-S, 1 s | at onset, 1.1, 0.1, 0.9, 0.6; 2,990 | 0.4, 0.5, 0.0, 0.2, 0.3; 12,363 |
| C-S, 10 s | 21.0, 19.1, 19.0, 19.9, 13.6; 240 | 20.4, 19.5, 13.0, 14.2, 16.3; 980 |
| C-U, 1 s | at onset, 1.1, 1.0, 0.9, 0.6; 30 | 1.4, 1.5, 1.0, 0.2, 1.3; 27 |
| C-U, 2 s | 3.0, 3.1, 3.0, 3.9, 3.6; 23 | 4.4, 3.5, 3.0, 2.2, 2.3; 24 |
| C-U, 5 s | 6.0, 9.1, 9.0, 9.9, 8.6; 5 | 10.4, 9.5, 8.0, 9.2, 11.3; 6 |
| C-U, 10 s | 21.0, 19.1, 19.0, 19.9, 23.6; 0 | 20.4, 19.5, 13.0, 14.2, 16.3; 0 |
| C-I, 1 s | at onset, 1.1, at onset, at onset, at onset; 21,949 | 0.4, at onset, 0.0, 0.2, at onset; 21,482 |
| M-A, 1 s | 2.4, 3.3, 2.4, 2.6; 0 | 2.9, 2.4, 3.1, 3.3; 0 |
| M-F, 1 s | 1.4, 2.4, 1.6, 1.7; 0 | 1.9, 1.4, 2.1, 2.3; 0 |
| D-F, 1 s | 2.0, 1.8, 2.4, 2.0; 0 | 1.8, 2.4, 1.8, 1.0; 1 |

M-A, M-F and D-F have no judged-day onset at 2, 5 or 10 s on either arm. The shared arm's one 1-s onset of D-F is on n03, 6 October 18:07:36 UTC, 2 s, peak 0.371; n03's measured IOPS is 6,193. All rows: `tables/x20_report.md`.

### 7.4 The fault day outside the faults (added 8 December 2026, erratum)

Onsets of each rule on the fault day that lie outside any fault, all nodes (of all onsets on the fault day). From `tables/x20_report.md` and `tables/x20_*_finer_fault_day_onsets.csv`; nothing was run for this section.

| measure, window | confirmatory | kill test, dedicated | kill test, shared |
|---|---|---|---|
| C-S, 1 s | 19 (of 325) | 674 (of 798) | 2,082 (of 2,232) |
| C-S, 2 s | 4 (of 145) | 332 (of 397) | 949 (of 1,033) |
| C-S, 5 s | 0 (of 45) | 113 (of 130) | 337 (of 375) |
| C-U, 1 s | 10 (of 22) | 8 (of 16) | 4 (of 50) |
| C-U, 2 s | 1 (of 8) | 1 (of 7) | 0 (of 19) |
| C-U, 5 s | 0 (of 6) | 0 (of 5) | 0 (of 12) |
| C-I, 1 s | 2,260 (of 2,404) | 3,394 (of 3,511) | 3,689 (of 3,871) |
| C-I, 2 s | 771 (of 836) | 1,586 (of 1,661) | 1,650 (of 1,743) |
| C-I, 5 s | 190 (of 210) | 447 (of 477) | 659 (of 703) |
| D-F, 1 s | 0 (of 68) | 0 (of 33) | 1 (of 20) |
| D-F, 2 and 5 s | 0 | 0 | 0 |
| M-A, M-F, 1, 2 and 5 s | 0 | 0 | 0 |

- **C-U with 1-s windows has 10, 8 and 4 onsets outside a fault; with 2-s windows 1, 1 and 0; with 5-s windows none.** By the review (`REVIEW-19-20.md` §4.2) most of them lie within a second of a fault's start or end or at the end of a recovery, where the fault tool or the orchestrator calls the node. Five on the confirmatory archive lie between 08:25 and 09:19 UTC, before the node's first episode, and their cause was not looked for.
- **C-S on the kill test is not quiet outside the faults at any width,** as on its judged days (§7.3).
- **D-F's one** is on n03, 9 October 17:37:43 UTC, 3 s, peak 0.196, 305 s after episode 11's `fault_end` (the review's reading). n03's measured IOPS is 6,193.
- With 10-s windows the same tables give C-S 0, 61 and 165, C-U 0 on all three, and C-I 69, 195 and 326.

## 8. The fault tool's own lines in the node journals (27 October; §13 point 11)

Read for the tool's sudo call and its units `kt-fault-*` only. Every line kept is in `sigphi/tests/out/explore-20/journal_fault_lines.txt`; the table is `tables/x20_journal_fault_lines.csv`.

- **Start times.** The sudo call is 0.05–0.31 s before `fault_start` in the 22 episodes. The unit is started 0.010–0.020 s before `fault_start` in the 14 episodes that have a unit (`cpu`, `cpu_large`, `disk`, `mem`). `net` and `ddelay` run no unit.
- **Stop times.** The unit is stopped 0.017–0.026 s before `fault_end`.
- **Sizes.** `--vm-bytes` 1,426, 1,437, 1,440 and 1,445 MB (episodes 19–22); `--rate_iops` 8,293 (d04) and 18,480 (d05).

| ep | fault, node | unit ran (s) | unit consumed CPU (s) | as a share of the two vCPUs (this session's arithmetic) |
|---|---|---|---|---|
| 4 | cpu_large, d05 | 901.022 | 898.311 | 0.4985 |
| 10 | cpu_large, d06 | 901.028 | 900.244 | 0.4996 |
| 6 | cpu, d01 | 902.613 | 451.311 | 0.2500 |
| 9 | cpu, d03 | 900.980 | 450.510 | 0.2500 |
| 15 | cpu, d01 | 902.708 | 451.324 | 0.2500 |
| 18 | cpu, d03 | 900.997 | 450.519 | 0.2500 |
| 3 | disk, d04 | 900.976 | 217.872 | 0.1209 |
| 13 | disk, d04 | 900.991 | 239.679 | 0.1330 |
| 8 | disk, d05 | 901.020 | 303.393 | 0.1684 |
| 17 | disk, d05 | 901.045 | 313.158 | 0.1738 |
| 19–22 | mem | 901.2–902.2 | 1.25–1.66 | 0.0007–0.0009 |

- **The CPU co-tenant used its quota in full:** 0.2500 in the four `cpu` episodes, 0.4985 and 0.4996 in the two `cpu_large` episodes. This bears on §14 point 5: the archive does say what the co-tenant used. Against it, the rises in `EXPLORE-19.md` are C-I 0.2225–0.2327 and 0.4598, 0.4662 (0.017–0.039 below), C-U 0.2477–0.2684 and 0.5090, 0.5144, C-S 0.2450–0.2813 and 0.5182, 0.5463. E11 (b) is not re-read here; that is the author's.
- **fio used 0.12–0.17 of the two vCPUs** in the four `disk` episodes. §9 uses this.

## 9. §14 point 2: C-S's rises in the `ddelay` and `disk` episodes (interval tables only; decides nothing)

The three forms side by side, with the system-time part C-S − C-U = (Δcpu_sys − Δproc_st) ÷ K. Each cell is the rise over fault minutes 2–5.

| ep | fault, load, node | C-S | C-U | C-S − C-U | C-I | C-I rise − C-S rise | system's sys share | Cassandra's sys share | iowait |
|---|---|---|---|---|---|---|---|---|---|
| 2 | ddelay, 60%, d03 | +0.1175 | −0.0273 | +0.1447 | +0.0906 | −0.0269 | +0.0400 | −0.1047 | +0.0132 |
| 7 | ddelay, 60%, d04 | +0.2389 | −0.0192 | +0.2581 | +0.1701 | −0.0688 | +0.2255 | −0.0326 | +0.0488 |
| 12 | ddelay, 85%, d03 | +0.1299 | −0.0387 | +0.1687 | +0.1129 | −0.0170 | +0.0716 | −0.0971 | +0.0257 |
| 16 | ddelay, 85%, d04 | +0.2657 | −0.0500 | +0.3156 | +0.2356 | −0.0300 | +0.2240 | −0.0917 | +0.0342 |
| 3 | disk, 60%, d04 | +0.0957 | +0.0488 | +0.0469 | +0.0991 | +0.0034 | +0.0301 | −0.0168 | −0.0272 |
| 8 | disk, 60%, d05 | +0.1598 | +0.0760 | +0.0838 | +0.1438 | −0.0159 | +0.1069 | +0.0231 | −0.0363 |
| 13 | disk, 85%, d04 | +0.1065 | +0.0581 | +0.0484 | +0.0995 | −0.0069 | +0.0370 | −0.0114 | −0.0297 |
| 17 | disk, 85%, d05 | +0.1615 | +0.0779 | +0.0836 | +0.1345 | −0.0270 | +0.1055 | +0.0219 | −0.0634 |

**Does C-I rise as C-S does? Yes, in all eight.** C-I rises by 0.091–0.236 in the `ddelay` episodes and by 0.099–0.144 in the `disk` episodes. It rises by 0.02–0.07 less than C-S in seven of the eight, which is the fall of the shortfall (C-I = C-S + the shortfall). So the idle clock agrees that the CPUs were less idle by about the amount C-S shows.

**`ddelay`: the whole rise is system time outside Cassandra.** C-U falls in all four (−0.019 to −0.050). The system-time part rises by 0.145–0.316. The system's sys share rises while Cassandra's own sys share falls. This fits the note's reading, a kernel thread that runs while delayed requests are pending. The tables cannot name the thread: they hold no per-thread record for kernel threads.

**`disk`: about half user time and half system time, and it matches fio's own CPU use.** C-U rises by 0.049–0.078 and the system-time part by 0.047–0.084. The journal gives fio's own CPU time as 0.121, 0.168, 0.133 and 0.174 of the two vCPUs (§8, episodes 3, 8, 13, 17). C-S's rises are 0.096, 0.160, 0.107 and 0.162: 79–95% of it. C-I's rises are **75–85%** of it **(erratum)**.

**So C-S's rises in these eight episodes are real CPU use by the fault's own machinery, and C-I rises with it,** as the note's point 2 proposed. For the `disk` episodes the journal shows it directly. For the `ddelay` episodes the tables show system time outside Cassandra and less idle time, and do not show which kernel thread.

The kill-test archive's five `disk` and one `ddelay` episodes per arm are in `tables/x20_note2_point2_forms.csv` and `tables/x20_report.md`: the same pattern (`ddelay`: C-S +0.318 and +0.236, C-I +0.181 and +0.204; `disk`: C-S +0.062 to +0.157, C-I +0.081 to +0.147).

## 10. §14 point 3: days 2 and 3 (interval tables only; no rule, no gate)

### 10.1 C-S's 321 onsets on days 2–6

By day and node:

| day | d01 | d02 | d03 | d04 | d05 | d06 | all |
|---|---|---|---|---|---|---|---|
| 2 | 38 | 0 | 42 | 41 | 50 | 50 | 221 |
| 3 | 11 | 0 | 17 | 23 | 26 | 17 | 94 |
| 4, 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 6 | 1 | 1 | 1 | 1 | 1 | 1 | 6 |

By day and nominal load level:

| day | 50% | 70% | 76% | 80% | 81% | 84% | 85% | 90% | 95% |
|---|---|---|---|---|---|---|---|---|---|
| 2 | 2 | 32 | 13 | 24 | 17 | 16 | 10 | 53 | 54 |
| 3 | 2 | 0 | 0 | 22 | 0 | 0 | 0 | 32 | 38 |
| 6 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

By step: on day 2 the onsets fall in 32 steps (block, spikes, sweep, diurnal, and one repair step), on day 3 in 14 steps (13 block steps between 18 October 22:02 and 19 October 06:26 UTC, and one repair step at 16:44), on day 6 in the buffer step at 21:00. Every step is listed in `tables/x20_note2_point3_onsets_by_step.csv`.

### 10.2 What differs on days 2 and 3: the request rate at each nominal load level

**The tables do explain the difference.** On day 2 and on day 3 up to the morning of 19 October, each nominal load level carried about twice the request rate of days 4–10.

| nominal load % | `x_req` on day 2 | day 3 | days 4–10 |
|---|---|---|---|
| 50 | 2,627 | 1,433 | 1,280–1,354 |
| 70 | 3,588 | 2,001 | 1,754–1,851 |
| 80 | 4,145 | 3,919 | 2,054–2,115 |
| 90 | 4,579 | 3,767 | 2,224–2,365 |
| 95 | 4,892 | 3,373 | 2,350–2,520 |

(Median over the six nodes of the per-node medians, requests per second served by the node.)

**The "day 3" column mixes both periods (erratum).** The runner was re-armed inside day 3, so the column holds hours at the old rate and hours at the new one. By the review's split (`REVIEW-19-20.md` §4.5), 3,919 at 80% is 4,141 before the re-arm and 2,050 after it, and 1,433 at 50% is 2,608 and 1,278. `DAY3.md` gives the offered rate as level × 9,144.59 op/s before the switch and level × 4,572.30 after it: a factor of 2.000.

- **By hour** (`tables/x20_note2_point3_load_by_hour.csv`): the request rate per nominal percent is 31.6–61.1 on the six nodes up to the hour 19 October 07 UTC and 14.1–32.7 from the hour 08 on, a factor of 1.9–2.2 on each node.
- **The cause is on record.** `DAY3.md` ("The switch"): the runner was stopped and re-armed at 07:36:09 UTC on 19 October with the capacity file re-derived from the burn-in. Before it the runner used the day-1 calibration.
- **313 of the 321 onsets complete before the switch, 8 after it.** The 8 are the two in the repair step of 19 October 16:44 and the six in the buffer step that opens day 6.
- **In the screen of every numeric column** (`tables/x20_note2_point3_screen.csv`), the columns that set days 2–3 apart from days 4–10 at the same node and nominal level are the request counts and what follows from them: client reads and writes, network bytes, Cassandra's own CPU time, the system's user time. MemAvailable's median is 21–27 MB higher on days 2 and 3.

### 10.3 C-S by the actual request rate

Median per node (lowest to highest node) in bins of the node's request rate, before and after the switch (`tables/x20_note2_point3_CS_by_request_rate.csv`):

| `x_req` (per s) | before: C-S median | before: C-S − C-U median | before: C-U median | before: largest share of intervals at or above 0.10 on a node | after: C-S median | after: nodes with data |
|---|---|---|---|---|---|---|
| 0–1,500 | −0.058 to −0.027 | −0.025 to +0.003 | −0.038 to −0.020 | 0.0005 | −0.055 to −0.016 | 6 |
| 1,500–2,000 | −0.048 to −0.006 | −0.017 to +0.028 | −0.039 to −0.027 | 0.001 | −0.043 to −0.014 | 6 |
| 2,000–2,500 | −0.040 to +0.010 | −0.011 to +0.040 | −0.033 to −0.024 | 0.033 | −0.041 to −0.005 | 6 |
| 2,500–3,000 | −0.010 to +0.015 | +0.011 to +0.038 | −0.031 to −0.020 | 0.064 | −0.047 to −0.002 | 6 |
| 3,000–3,500 | +0.004 to +0.033 | +0.024 to +0.052 | −0.029 to −0.009 | 0.127 | −0.028 to −0.012 | 2 |
| 3,500–4,000 | +0.022 to +0.072 | +0.037 to +0.083 | −0.022 to −0.007 | 0.340 | no data | 0 |
| 4,000–4,500 | +0.024 to +0.057 | +0.033 to +0.072 | −0.016 to −0.009 | 0.381 | no data | 0 |
| 4,500–5,000 | +0.043 to +0.065 | +0.053 to +0.076 | −0.014 to −0.003 | 0.316 | no data | 0 |
| 5,000 and above | +0.003 to +0.086 | +0.028 to +0.089 | −0.024 to +0.001 | 0.409 | no data | 0 |

- **C-S rises with the request rate through its system-time part.** Above about 3,000 requests per second its median is above zero on every node, and 13–41% of a node's intervals are at or above 0.10 in the worst bins. After the switch no node is run above 3,500 requests per second (99.9th percentile of `x_req` 2,369–3,263).
- **C-U stays below zero** in every bin on every node, up to a median of +0.001 in one bin.
- **At the same request rate the two periods read alike** up to 2,500 requests per second: C-S's median is −0.058 to +0.010 before and −0.055 to −0.005 after.
- **In the top bins Cassandra's own share is 0.78–0.84 of the two vCPUs.** The nodes were near their limit.

### 10.4 What the tables do not explain

- **d02 has no onset on days 2 and 3.** Its median C-S rises with the request rate as on the other nodes (+0.004 to +0.065 from 3,000 requests per second up), but at most 0.7% of its intervals reach 0.10 in any bin. The tables do not say why d02 has no bursts.
- **Compaction.** The medians of `d_j_cp_bytes` and `j_tbl_pending_compactions` are zero on every day at every level, so the screen cannot see compaction bursts. Whether the onsets coincide with compactions was not examined.
- **Why the system-time part outside Cassandra grows with the request rate** (softirq work counted as system time, kernel threads, tick accounting) is not in the tables.
- **The kill test.** `EXPLORE-19.md` found that C-S's median rises with load on both arms of the kill test. Whether that is the same effect was not examined here.

## 11. Expectations

| | expectation | outcome | numbers |
|---|---|---|---|
| E8 | M-F rises by H ÷ MemTotal within ±10%, detects within 30 s in all four `mem` episodes, no onset on the judged days | **held** | rise ÷ H: 1.0010, 1.0010, 1.0010, 1.0009 (with the plan's H: 0.998–1.017); 12.2–19.7 s; 0 onsets |
| E9 | D-F rises to within ±5% of 0.25 in the two d04 episodes; detects within 30 s in all four; the data device's own I/O rate does not rise; at most 3 judged-day onsets | **not held** (one part) | 0.2499 and 0.2499: held. 17.5–21.0 s: held. 0 onsets: held. The data device's rate: −880, +89, −878, −3 I/Os per s; it rises by 2.8% in episode 8, so this part is not held as written. On d05 (no prediction) D-F reads 0.5001 and 0.5002 |
| E10, C-S | 1-s windows: all six CPU episodes within 5 s; onset rate on the judged days higher than with 10-s windows | **not held** as read; **held** with the count restarted | Episode 6 is an alarm at onset, so it has no detection time; the other five 0.6–1.3 s. With the count restarted at the onset window: 1.3–1.9 s in all six. Rate 3.50 per node-day against 0.083: higher |
| E10, C-U | the same | **not held** as read; **held** with the count restarted | Episode 6 at onset; the other five 0.6–1.9 s. Restarted: 1.3–1.9 s. Rate 2.92 against 0: higher |
| E10, C-I | the same | **not held** as read; **held** with the count restarted | As C-S. Rate 335.3 against 12.96: higher |

Beside, on the kill-test archive (the plan asks E8–E10 of the confirmatory archive):

- E8 held on both arms.
- E9 held on the dedicated arm (the data device's rate falls in all four). On the shared arm one part is not held: the data device's rate rises by 230 I/Os per s in episode 12 (n03).
- E10 held for C-S and C-U on the shared arm (0.0–0.5 s and 0.2–1.5 s). Not held as read on the dedicated arm (episode 1 is an alarm at onset), and not held for C-I on either arm.

## 12. What the data did not allow, and what was not done

- **fio's own count.** fio's logs of day 11 do not exist. The size condition for disk rests on the cap, which the journal's unit line confirms, and on D-F reading 99.9–100.0% of it.
- **The kernel's source was not read.** The note's sentence on `dm-delay.c` stays the author's. §9 tests what the tables can test.
- **The kill test's H.** That archive has no node journal; the plan's H was used.
- **A tight false-alarm bound.** With no onset in 24 node-days the 95% upper bound is 0.125 per node-day.
- **One level of each memory and disk fault per node.** Memory was always "all but 300 MB"; disk was 0.25 or 0.50 of measured IOPS. Small or bursty use by others was not injected.
- **The finer windows' onset lists** were not committed with this report. **Since 8 December 2026 the judged-day lists of C-S, C-U, M-A, M-F and D-F are committed (erratum; §2 point 9):** `tables/x20_confirm_dedicated_finer_onsets.csv` (249 onsets), `tables/x20_killtest_dedicated_finer_onsets.csv.gz` (5,321) and `tables/x20_killtest_shared_finer_onsets.csv.gz` (20,884). M-A and M-F have no judged-day onset, so no row. C-I's lists stay uncommitted, in `sigphi/tests/out/explore-20/*/healthy/finer_onsets.csv.gz`. The counts per node are in `tables/x20_*_finer_onset_counts.csv`.
- **§14 point 5** is for a new run. Nothing was done for it beyond the journal table of §8.
- Both archives were known, and the levels were set knowing the injected sizes.

## 13. Readings taken where the plan or the notes left a choice

The fifteen readings of plan §12 and the nine of `EXPLORE-19.md` §9 are used as written. For session 2, fifteen readings were fixed in `LOG.md` before the script was written (`c482046`):

1. The builder also reads the other healthy days; they are beside and enter no condition.
2. The 10-s grid from the raw records is built as `ingest.py` builds it (boundary records, consecutive pairs, `g`); `ok`, the day and the load level are the table's.
3. The replication passes on exact equality on every table row of the days used, and on EXPLORE-06's ratios to six decimals.
4. M-F and D-F are valid where the table's `ok` holds and every input is finite.
5. The measured IOPS is `iops_qd4.iops` of the node's `fio-baseline.json`.
6. H for the size condition is N of the journal where there is one; the plan's H is beside.
7. D-F's size: met within ±15%, not decidable below 85%, not met above 115%.
8. A class whose size is not decidable is not counted as "not met". Not needed.
9. D-F in bytes and the data device's rate are beside, with no rule.
10. E8 and E9 are read part by part.
11. Finer windows: the two end records, the length from their `t`, valid within 0.5–1.5 × w with the same pid; a window takes its day from the table row that holds its end second; exposure is valid windows × w ÷ 86,400.
12. E10 is read per form.
13. §14 point 2: rises over fault minutes 2–5; "rises as C-S does" is read on that rise.
14. §14 point 3: daily medians per node and load level; the screen ranks columns; "explains" is a judgement.
15. The journals: the tool's sudo call and its units' lines of 27 October only.

Where a second reading could change a line of §1: none does. With the plan's H instead of N the memory size is 0.998–1.017, still met. With the tool's integer IOPS (33,172) instead of 33,172.9 D-F changes in the fifth digit.

## 14. Run times, and what a review needs

- **Run times and peak memory.** Builder: §3. Replication: 28 s and 0.93 GB (confirmatory), 12 s and 0.76 GB per kill-test arm. Fault day: 30 s and 2.6 GB (confirmatory), 10 s and 1.0 GB per kill-test arm. Healthy days with the finer windows: 34 s and 0.72 GB (confirmatory), 12 s and 0.55–0.62 GB per arm. Note-2 tables: 80 s and 0.93 GB. Single-threaded, memory cap 10 GB, logs under `sigphi/tests/out/explore-20/`.
- **To rebuild:** the commands are in the script's first lines, in this order: `build` per node, `replicate`, `journal` (on the six nodes' `journal-full.txt` from `confirm-hostdata-20261028T105821Z.tar`), `fault`, `healthy`, `note2`, `note2-load`, `report`.
- **Nothing was changed after the outcome was read**, except the added table of §2 point 3, which enters no condition.
