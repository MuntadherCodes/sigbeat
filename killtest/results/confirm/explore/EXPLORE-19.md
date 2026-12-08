# EXPLORE-19: the capacity ledger on the 10-s interval tables — results (exploratory, labelled; decides nothing)

**8 December 2026 (UTC), session 1 of the ledger sessions.** Plan: `PLAN-19-20.md` (`32c7824`) with the author's note 1, its §13 (`2d62fd6`). Script: `sigphi/tests/x19_ledger.py`, committed before its first full run (`f359fd2`). Tables as generated: `tables/x19_report.md` (every episode, every onset), `tables/x19_summary.json`, `tables/x19_*.csv`. Figure: `figs/x19_cpu_ledger.png`. Exploratory: it changes no registered word, verdict, model, config or report. The frozen design stays primary.

Every CPU share below is divided by K = dt × 2 × `clk_tck`, the two vCPUs' time (§13 point 3). The forms as first written (÷ T) are beside as C-S/T and C-U/T and decide nothing. Rise = mean over fault minutes 2–5 less the baseline mean. Detection times are from `fault_start`, primary rule R(0.10, 2); the co-tenant starts about one ssh call before `fault_start` (§13 point 10).

## 1. The go-on rule (plan §5 with §13 point 5), confirmatory archive

**CPU: met with C-S, the first form in the fixed order C-S, C-U, C-I. With C-S, today's signature is enough.** C-U also meets all three conditions. C-I does not: it fails the quiet condition.

| condition | C-S | C-U | C-I |
|---|---|---|---|
| 1. Speed: every one of the six CPU episodes detected within 30 s | **met**: 13.9–19.8 s | **met**: 13.9–19.8 s | **met**: 13.9–19.8 s |
| 2. Size: mean rise within ±15% of the injected share (0.2125–0.2875 for `cpu`, 0.425–0.575 for `cpu_large`) | **met**: `cpu` 0.2450–0.2813, `cpu_large` 0.5182 and 0.5463 | **met**: `cpu` 0.2477–0.2684, `cpu_large` 0.5090 and 0.5144 | **met**: `cpu` 0.2225–0.2327, `cpu_large` 0.4598 and 0.4662 |
| 3. Quiet: at most 3 onsets on the judged days 7–10 (24.00 node-days) | **met**: 2 onsets, 0.083 per node-day | **met**: 0 onsets | **not met**: 311 onsets, 12.96 per node-day |
| all three | **met** | **met** | **not met** |

Beside, deciding nothing: C-S/T meets speed and quiet (2 onsets) and fails size on one episode (18: a rise of 0.2952 of 0.25, above 0.2875). C-U/T meets all three (rises 0.2639–0.2820 and 0.5169, 0.5313; 0 onsets).

**Memory, by M-A, as a first reading: met.** Speed: 12.2–19.7 s in the four `mem` episodes. Size: 297–310 MB over fault minutes 2–5, against the level of 500 MB. Quiet: 0 onsets on the judged days. Memory is judged on M-F in session 2 (§5).

**Disk: needs the raw records (session 2).** The outcome (go on, or not met) is read in session 2 and is not read here.

**Three things stand beside "met with C-S", and the report gives them at once because the rule does not ask for them:**

1. **The quiet condition is met on the judged days only.** On the other healthy days 2–6 of the same archive C-S has 321 onsets in 29.99 node-days (10.7 per node-day): 221 on day 2, 94 on day 3, none on days 4 and 5, 6 on day 6. C-U has 5 there, all on day 6 (§4.3).
2. **On the kill-test archive C-S fails the quiet condition on both arms** (240 and 980 onsets in 12 judged node-days), and the rule read there gives "met with C-U" on both arms (§6).
3. **C-S does not name the resource.** Its primary rule also fires in all four `ddelay` episodes (rises 0.117–0.266) and in all four `disk` episodes (0.096–0.162). C-U fires in the six CPU episodes and in no other (§5).

## 2. Deviation (8 December 2026)

- **The stop.** Session 1 wrote the script and ran its replication (plan §7 item 2) on the training days. The third check failed on every node-day: T ÷ K, as the ratio of the sums, was 0.914–0.932 on the confirmatory archive, 0.924–0.941 on the kill test's dedicated arm and 0.927–0.970 on its shared arm, against 0.98–1.02. The session stopped before the script's commit (`11ec7b3`). No measure had been computed on a judged or fault day.
- **The note.** The author's note 1 (plan §13, `2d62fd6`), written knowing the training-day figures only: the divisor K instead of T for C-S, C-U and every share beside them; a third form C-I; the go-on rule for CPU in the order C-S, C-U, C-I; E11; the reported additions of its point 7.
- **The withdrawn check.** "T ÷ K within 0.98–1.02 on the training days" is no longer a condition. In its place: on the idle steps of the training days the median of T ÷ K lies within 0.98–1.02 on every node.
- **What the new check found.** It passes on every node of both archives: 0.9950–0.9960 on the six confirmatory nodes (177 idle intervals each), 0.9945–0.9950 on the kill test's dedicated arm and 0.9885, 0.9890 and 1.0070 on its shared arm (118 each). The other two checks stand as passed, and (Δproc_ut + Δproc_st) ÷ `clk_tck` equals `d_cg_usage_us` ÷ 10^6 to five digits on every node-day.
- **What the withdrawn check found** (the finding of §13 point 6; training days, medians, lowest to highest node; all rows in `tables/x19_*_train_TK_by_level.csv`). Confirmatory archive, days 4–6:

| load % | T ÷ K, median | Cassandra's own share | user + nice + system share | own − system, per node |
|---|---|---|---|---|
| idle | 0.9950 to 0.9960 | 0.0040 to 0.0060 | 0.0040 to 0.0065 | -0.0005 to +0.0005 |
| 5 | 0.9385 to 0.9645 | 0.0780 to 0.1060 | 0.0410 to 0.0890 | +0.0140 to +0.0400 |
| 10 | 0.9200 to 0.9430 | 0.1090 to 0.1405 | 0.0625 to 0.1075 | +0.0290 to +0.0530 |
| 20 | 0.9130 to 0.9335 | 0.1535 to 0.1925 | 0.0980 to 0.1527 | +0.0335 to +0.0555 |
| 40 | 0.9035 to 0.9269 | 0.2260 to 0.3060 | 0.1745 to 0.2680 | +0.0250 to +0.0515 |
| 60 | 0.9050 to 0.9250 | 0.3010 to 0.4018 | 0.2487 to 0.3705 | +0.0200 to +0.0522 |
| 80 | 0.9085 to 0.9270 | 0.3662 to 0.4905 | 0.3155 to 0.4718 | +0.0108 to +0.0507 |
| 95 | 0.9095 to 0.9330 | 0.4145 to 0.5565 | 0.3685 to 0.5515 | -0.0055 to +0.0460 |

  Kill test, dedicated arm, days 2–3:

| load % | T ÷ K, median | Cassandra's own share | user + nice + system share | own − system, per node |
|---|---|---|---|---|
| idle | 0.9945 to 0.9950 | 0.0050 to 0.0070 | 0.0055 to 0.0080 | -0.0010 to -0.0005 |
| 5 | 0.9300 to 0.9340 | 0.1035 to 0.1075 | 0.0605 to 0.0665 | +0.0410 to +0.0435 |
| 10 | 0.9230 to 0.9245 | 0.1380 to 0.1430 | 0.0950 to 0.1005 | +0.0395 to +0.0470 |
| 20 | 0.9235 to 0.9255 | 0.1970 to 0.2127 | 0.1640 to 0.1805 | +0.0272 to +0.0388 |
| 40 | 0.9245 to 0.9296 | 0.3035 to 0.3330 | 0.2675 to 0.3275 | +0.0055 to +0.0375 |
| 60 | 0.9255 to 0.9355 | 0.3835 to 0.4520 | 0.3600 to 0.4640 | -0.0120 to +0.0235 |
| 80 | 0.9269 to 0.9396 | 0.4610 to 0.5495 | 0.4385 to 0.5770 | -0.0275 to +0.0225 |
| 95 | 0.9400 to 0.9485 | 0.5741 to 0.6130 | 0.5695 to 0.6545 | -0.0415 to +0.0046 |

  Kill test, shared arm, days 2–3:

| load % | T ÷ K, median | Cassandra's own share | user + nice + system share | own − system, per node |
|---|---|---|---|---|
| idle | 0.9885 to 1.0070 | 0.0155 to 0.0220 | 0.0125 to 0.0190 | +0.0030 to +0.0035 |
| 5 | 0.9145 to 0.9624 | 0.1560 to 0.1910 | 0.1105 to 0.1350 | +0.0455 to +0.0580 |
| 10 | 0.9130 to 0.9525 | 0.2280 to 0.2530 | 0.1715 to 0.1995 | +0.0485 to +0.0565 |
| 20 | 0.9136 to 0.9475 | 0.2940 to 0.3745 | 0.2210 to 0.3355 | +0.0388 to +0.0730 |
| 40 | 0.9195 to 0.9535 | 0.4550 to 0.5200 | 0.4165 to 0.5025 | +0.0175 to +0.0500 |
| 60 | 0.9365 to 0.9550 | 0.5654 to 0.6385 | 0.5244 to 0.6455 | -0.0098 to +0.0410 |
| 80 | 0.9515 to 0.9655 | 0.6636 to 0.7005 | 0.6505 to 0.7230 | -0.0289 to +0.0204 |
| 95 | 0.9740 to 0.9771 | 0.7269 to 0.7460 | 0.7235 to 0.8040 | -0.0653 to +0.0033 |

  The eight columns add up to the two vCPUs when the node is idle, and to 0.90–0.93 from 20% load upward on the dedicated nodes. Cassandra's own time is larger than the system's user + nice + system time at low and middle load, by up to 0.059 of the two vCPUs on the dedicated nodes and 0.073 on the shared ones. Toward 90–95% the gap closes on most nodes and turns negative on some (confirmatory d01 keeps a gap of 0.046 at 95%).
- **Seen before the script's commit, on training days only:** the replication above, and dry runs of the fault and healthy code with the episodes' times moved onto day 6 (confirmatory) and day 3 (kill test, shared arm), to test that the code runs. They showed the training-day levels and onsets of all forms (C-I had 76 onsets in the 18 training node-days of the confirmatory archive). Nothing was changed after them.
- **After the first full run** one line of the figure's layout was changed (the legend overlapped the title). The summary file is byte-identical before and after.

## 3. The six CPU episodes of the confirmatory archive

| ep | fault, load, node | injected | form | baseline | first full interval | mean, fault min 2–5 | rise | detection s | frozen design (judged field) |
|---|---|---|---|---|---|---|---|---|---|
| 4 | cpu_large, 60%, d05 | 0.50 | C-S | -0.0054 | 0.5185 | 0.5128 | 0.5182 | 15.9 | 645.9 s (F3) |
|  |  |  | C-U | -0.0237 | 0.4900 | 0.4853 | 0.5090 | 15.9 |  |
|  |  |  | C-I | 0.0653 | 0.5280 | 0.5251 | 0.4598 | 15.9 |  |
| 6 | cpu, 60%, d01 | 0.25 | C-S | -0.0565 | 0.2130 | 0.2033 | 0.2598 | 19.8 | 759.8 s (F3) |
|  |  |  | C-U | -0.0312 | 0.2215 | 0.2166 | 0.2477 | 19.8 |  |
|  |  |  | C-I | 0.0366 | 0.2765 | 0.2693 | 0.2327 | 19.8 |  |
| 9 | cpu, 60%, d03 | 0.25 | C-S | -0.0094 | 0.2645 | 0.2355 | 0.2450 | 19.3 | no alarm |
|  |  |  | C-U | -0.0348 | 0.2335 | 0.2207 | 0.2555 | 19.3 |  |
|  |  |  | C-I | 0.0677 | 0.2985 | 0.2916 | 0.2239 | 19.3 |  |
| 10 | cpu_large, 60%, d06 | 0.50 | C-S | -0.0606 | 0.4885 | 0.4857 | 0.5463 | 16.6 | no alarm |
|  |  |  | C-U | -0.0432 | 0.4700 | 0.4712 | 0.5144 | 16.6 |  |
|  |  |  | C-I | 0.0441 | 0.5135 | 0.5103 | 0.4662 | 16.6 |  |
| 15 | cpu, 85%, d01 | 0.25 | C-S | -0.0392 | 0.2275 | 0.2136 | 0.2527 | 13.9 | 793.9 s (F3) |
|  |  |  | C-U | -0.0295 | 0.2250 | 0.2182 | 0.2477 | 13.9 |  |
|  |  |  | C-I | 0.0487 | 0.2855 | 0.2713 | 0.2225 | 13.9 |  |
| 18 | cpu, 85%, d03 | 0.25 | C-S | -0.0359 | 0.2475 | 0.2454 | 0.2813 | 17.8 | no alarm |
|  |  |  | C-U | -0.0391 | 0.2290 | 0.2293 | 0.2684 | 17.8 |  |
|  |  |  | C-I | 0.0547 | 0.2955 | 0.2857 | 0.2311 | 17.8 |  |

- No detecting run holds a baseline interval, and none is an alarm at onset. With m = 1 the detection times are 3.9–9.8 s.
- In the first interval after `fault_end` each form is back at its baseline (C-S −0.054 to −0.008).
- The frozen design's judged field F3 alarmed in three of the six, after 646–794 s (`faults.json`).
- On the fault day C-S, C-U and M-A have no onset outside an episode's fault, on any node. C-I has 69 (`tables/x19_confirm_dedicated_fault_day_onsets.csv`).

![The six CPU episodes](figs/x19_cpu_ledger.png)

**The shortfall 1 − T ÷ K** (§13 point 7) falls in every CPU episode: baseline 0.071–0.105, first full interval 0.010–0.064, fault minutes 2–5 0.012–0.066. All 22 episodes are in the last column of the table in §5.

## 4. The judged days 7–10 (24 node-days, 207,348 valid intervals)

### 4.1 Level by load (median per node and load level; lowest to highest node)

| load % | C-S: median, lowest to highest node | C-U: median, lowest to highest node | C-I: median, lowest to highest node | TK: median, lowest to highest node |
|---|---|---|---|---|
| idle | -0.0005 to 0.0010 | -0.0005 to 0.0005 | 0.0040 to 0.0055 | 0.9950 to 0.9960 |
| 5 | -0.0380 to -0.0130 | -0.0225 to -0.0080 | 0.0195 to 0.0230 | 0.9405 to 0.9650 |
| 10 | -0.0510 to -0.0290 | -0.0300 to -0.0190 | 0.0245 to 0.0305 | 0.9210 to 0.9420 |
| 20 | -0.0540 to -0.0325 | -0.0320 to -0.0245 | 0.0305 to 0.0415 | 0.9135 to 0.9355 |
| 30 | -0.0545 to -0.0305 | -0.0360 to -0.0255 | 0.0345 to 0.0500 | 0.9085 to 0.9310 |
| 40 | -0.0530 to -0.0260 | -0.0370 to -0.0260 | 0.0360 to 0.0575 | 0.9055 to 0.9285 |
| 50 | -0.0550 to -0.0275 | -0.0380 to -0.0270 | 0.0365 to 0.0610 | 0.9045 to 0.9255 |
| 60 | -0.0530 to -0.0200 | -0.0365 to -0.0265 | 0.0375 to 0.0675 | 0.9065 to 0.9260 |
| 70 | -0.0540 to -0.0130 | -0.0360 to -0.0260 | 0.0370 to 0.0720 | 0.9085 to 0.9260 |
| 80 | -0.0535 to -0.0100 | -0.0355 to -0.0260 | 0.0370 to 0.0725 | 0.9080 to 0.9275 |
| 90 | -0.0490 to 0.0005 | -0.0325 to -0.0245 | 0.0385 to 0.0755 | 0.9110 to 0.9320 |
| 95 | -0.0500 to 0.0060 | -0.0325 to -0.0240 | 0.0380 to 0.0785 | 0.9105 to 0.9330 |
| all intervals | -0.0520 to -0.0250 | -0.0340 to -0.0255 | 0.0350 to 0.0585 | 0.9115 to 0.9305 |

Over all intervals of the judged days, per node (lowest to highest node):

| form | median | 99th percentile | 99.9th percentile | largest interval |
|---|---|---|---|---|
| C-S | -0.0520 to -0.0250 | -0.0065 to 0.0505 | 0.0052 to 0.0715 | 0.2270 to 0.3070 |
| C-U | -0.0340 to -0.0255 | -0.0055 to -0.0030 | 0.0000 to 0.0015 | 0.1400 to 0.2370 |
| C-I | 0.0350 to 0.0585 | 0.0530 to 0.1085 | 0.0640 to 0.1190 | 0.2410 to 0.3337 |

- C-S and C-U sit below zero under load on every node: Cassandra's own time (exact) is larger than what the tick-counted columns hold for the whole system. C-I sits above zero and grows with load, to 0.038–0.079 at 95%.
- T ÷ K on the judged days is as on the training days: 0.995–0.996 idle, 0.904–0.936 from 20% upward.
- M-A: median 1,737–1,755 MB per node, lowest interval 1,553 MB.

### 4.2 The dead zone of C-S and C-U (§13 point 7)

Where a node's median at a load level is below zero, a co-tenant has to take 0.10 − median before the form's median reaches the level 0.10, if its use adds one for one.

| form | node × load cells with a median below zero | lowest median | needed to reach 0.10 (load rows) | in vCPU |
|---|---|---|---|---|
| C-S | 118 of 138 | -0.0560 | 0.1008 to 0.1560 | 0.202 to 0.312 |
| C-U | 134 of 138 | -0.0380 | 0.1080 to 0.1380 | 0.216 to 0.276 |

The two cells per form not on a load row are idle rows (median −0.0005). So under load the level 0.10 answers to 0.20–0.31 vCPU of use by others for C-S and 0.22–0.28 vCPU for C-U. Every row: `tables/x19_report.md`.

### 4.3 Onsets and rate, primary rules

| measure | judged days 7–10 | per node-day | other healthy days 2–6 (29.99 node-days) | per node-day |
|---|---|---|---|---|
| C-S | 2 | 0.083 | 321 | 10.70 |
| C-U | 0 | 0 | 5 | 0.167 |
| C-I | 311 | 12.96 | 696 | 23.21 |
| C-S/T (beside) | 2 | 0.083 | 327 | 10.90 |
| C-U/T (beside) | 0 | 0 | 5 | 0.167 |
| M-A | 0 | 0 | 0 | 0 |

- **C-S, judged days: two onsets, both in a repair step at 50% load.** d05, 23 October 07:31:30 UTC (day 7), 20 s, peak 0.124; d06, 26 October 09:30:50 UTC (day 10), 20 s, peak 0.143. Both are flagged `in_repair`, neither `transient`.
- **C-S, other days.** By day and node (d01–d06): day 2: 38, 0, 42, 41, 50, 50; day 3: 11, 0, 17, 23, 26, 17; days 4 and 5: none; day 6: one on each node. The 315 onsets of days 2 and 3 are at 50–95% load (177 of them at 90% and 95%), with a median length of 50 s (longest 470 s) and peaks of 0.10–0.23; 4 are in a repair step and 125 are flagged `transient`. This report does not explain why days 2 and 3 differ from days 4–10.
- **C-U, other days:** five onsets, one on each of d01, d02, d03, d05 and d06, all on day 6 between 21:02 and 21:15 UTC (21 October) in the `buffer` step at 50%, 20 s each, peaks 0.22–0.34. C-S's six onsets of day 6 (one on each node, peaks 0.26–0.44) are in the same step, between 21:01 and 21:15 UTC.
- **C-I, judged days:** 311 onsets: d03 146, d04 132, d06 28, d02 3, d05 2, d01 0. All are at 50% load or above, 147 of them at 90% and 95%. Median length 30 s, longest 470 s, median peak 0.106, highest 0.334. 9 are in a repair step and 76 are flagged `transient`. 1.11% of valid intervals are at or above 0.10 (C-S 0.014%, C-U 0.010%).
- Every onset, with node, time, length, peak, load, `in_repair`, `transient` and step, is in `tables/x19_confirm_dedicated_onsets.csv` and `tables/x19_report.md`. Nothing is excluded.

### 4.4 Trade-off (judged-day onsets against the detection times of the class's episodes)

| measure | level | m | onsets, judged days | per node-day | detection s, the class's episodes in order |
|---|---|---|---|---|---|
| C-S | 0.05 | 1 | 282 | 11.751 | 6, 10, 9, 7, 4, 8 |
| C-S | 0.05 | 2 | 96 | 4.000 | 16, 20, 19, 17, 14, 18 |
| C-S | 0.05 | 3 | 54 | 2.250 | 26, 30, 29, 27, 24, 28 |
| C-S | 0.10 | 1 | 26 | 1.083 | 6, 10, 9, 7, 4, 8 |
| C-S | 0.10 | 2 | 2 | 0.083 | 16, 20, 19, 17, 14, 18 |
| C-S | 0.10 | 3 | 0 | 0.000 | 26, 30, 29, 27, 24, 28 |
| C-S | 0.15 | 1 | 21 | 0.875 | 6, 10, 9, 7, 4, 8 |
| C-S | 0.15 | 2 | 0 | 0.000 | 16, 20, 19, 17, 14, 18 |
| C-S | 0.15 | 3 | 0 | 0.000 | 26, 30, 29, 27, 24, 28 |
| C-S | 0.20 | 1 | 14 | 0.583 | 6, 10, 9, 7, 14, 8 |
| C-S | 0.20 | 2 | 0 | 0.000 | 16, 20, 19, 17, 24, 18 |
| C-S | 0.20 | 3 | 0 | 0.000 | 26, 30, 29, 27, 34, 28 |
| C-U | 0.05 | 1 | 41 | 1.708 | 6, 10, 9, 7, 4, 8 |
| C-U | 0.05 | 2 | 2 | 0.083 | 16, 20, 19, 17, 14, 18 |
| C-U | 0.05 | 3 | 0 | 0.000 | 26, 30, 29, 27, 24, 28 |
| C-U | 0.10 | 1 | 20 | 0.833 | 6, 10, 9, 7, 4, 8 |
| C-U | 0.10 | 2 | 0 | 0.000 | 16, 20, 19, 17, 14, 18 |
| C-U | 0.10 | 3 | 0 | 0.000 | 26, 30, 29, 27, 24, 28 |
| C-U | 0.15 | 1 | 12 | 0.500 | 6, 10, 9, 7, 14, 8 |
| C-U | 0.15 | 2 | 0 | 0.000 | 16, 20, 19, 17, 24, 18 |
| C-U | 0.15 | 3 | 0 | 0.000 | 26, 30, 29, 27, 34, 28 |
| C-U | 0.20 | 1 | 4 | 0.167 | 6, 10, 9, 7, 14, 18 |
| C-U | 0.20 | 2 | 0 | 0.000 | 16, 20, 19, 17, 24, 28 |
| C-U | 0.20 | 3 | 0 | 0.000 | 26, 30, 29, 27, 34, 38 |
| C-I | 0.05 | 1 | 7001 | 291.725 | at onset, at onset, at onset, 7, 4, at onset |
| C-I | 0.05 | 2 | 4195 | 174.802 | at onset, 10, at onset, 17, 14, 8 |
| C-I | 0.05 | 3 | 3302 | 137.591 | at onset, 20, at onset, 27, 24, 18 |
| C-I | 0.10 | 1 | 694 | 28.918 | 6, 10, 9, 7, 4, 8 |
| C-I | 0.10 | 2 | 311 | 12.959 | 16, 20, 19, 17, 14, 18 |
| C-I | 0.10 | 3 | 188 | 7.834 | 26, 30, 29, 27, 24, 28 |
| C-I | 0.15 | 1 | 34 | 1.417 | 6, 10, 9, 7, 4, 8 |
| C-I | 0.15 | 2 | 1 | 0.042 | 16, 20, 19, 17, 14, 18 |
| C-I | 0.15 | 3 | 0 | 0.000 | 26, 30, 29, 27, 24, 28 |
| C-I | 0.20 | 1 | 19 | 0.792 | 6, 10, 9, 7, 4, 8 |
| C-I | 0.20 | 2 | 0 | 0.000 | 16, 20, 19, 17, 14, 18 |
| C-I | 0.20 | 3 | 0 | 0.000 | 26, 30, 29, 27, 24, 28 |
| M-A | 400 | 1 | 0 | 0.000 | 6, 4, 2, 10 |
| M-A | 400 | 2 | 0 | 0.000 | 16, 14, 12, 20 |
| M-A | 400 | 3 | 0 | 0.000 | 26, 24, 22, 30 |
| M-A | 500 | 1 | 0 | 0.000 | 6, 4, 2, 10 |
| M-A | 500 | 2 | 0 | 0.000 | 16, 14, 12, 20 |
| M-A | 500 | 3 | 0 | 0.000 | 26, 24, 22, 30 |
| M-A | 750 | 1 | 0 | 0.000 | 6, 4, 2, 10 |
| M-A | 750 | 2 | 0 | 0.000 | 16, 14, 12, 20 |
| M-A | 750 | 3 | 0 | 0.000 | 26, 24, 22, 30 |
| M-A | 1000 | 1 | 0 | 0.000 | 6, 4, 2, 10 |
| M-A | 1000 | 2 | 0 | 0.000 | 16, 14, 12, 20 |
| M-A | 1000 | 3 | 0 | 0.000 | 26, 24, 22, 30 |

C-I is quiet at 0.15 (1 onset with m = 2) and still detects all six in 14–20 s. This is a reading after the fact and changes no line of §1.

## 5. All 22 episodes: controls, naming, dose and harm

| ep | fault | load % | node | C-S: rise; detection s | C-U: rise; detection s | C-I: rise; detection s | M-A: MB in min 2–5; detection s | primary rules fired |
|---|---|---|---|---|---|---|---|---|
| 1 | net | 60 | d01 | -0.003; none | -0.002; none | -0.001; none | 1731; none | none |
| 2 | ddelay | 60 | d03 | +0.117; 21.3 | -0.027; none | +0.091; 11.3 | 1739; none | C-S, C-I |
| 3 | disk | 60 | d04 | +0.096; 17.5 | +0.049; none | +0.099; 17.5 | 1741; none | C-S, C-I |
| 4 | cpu_large | 60 | d05 | +0.518; 15.9 | +0.509; 15.9 | +0.460; 15.9 | 1730; none | C-S, C-U, C-I |
| 5 | net | 60 | d02 | -0.018; none | -0.005; none | -0.010; none | 1736; none | none |
| 6 | cpu | 60 | d01 | +0.260; 19.8 | +0.248; 19.8 | +0.233; 19.8 | 1716; none | C-S, C-U, C-I |
| 7 | ddelay | 60 | d04 | +0.239; 16.1 | -0.019; none | +0.170; 16.1 | 1759; none | C-S, C-I |
| 8 | disk | 60 | d05 | +0.160; 21.0 | +0.076; none | +0.144; 11.0 | 1729; none | C-S, C-I |
| 9 | cpu | 60 | d03 | +0.245; 19.3 | +0.255; 19.3 | +0.224; 19.3 | 1737; none | C-S, C-U, C-I |
| 10 | cpu_large | 60 | d06 | +0.546; 16.6 | +0.514; 16.6 | +0.466; 16.6 | 1748; none | C-S, C-U, C-I |
| 11 | net | 85 | d01 | -0.015; none | -0.007; none | -0.008; none | 1738; none | none |
| 12 | ddelay | 85 | d03 | +0.130; 11.8 | -0.039; none | +0.113; 11.8 | 1740; none | C-S, C-I |
| 13 | disk | 85 | d04 | +0.106; 19.3 | +0.058; none | +0.100; 19.3 | 1739; none | C-S, C-I |
| 14 | net | 85 | d02 | -0.021; none | -0.006; none | -0.013; none | 1740; none | none |
| 15 | cpu | 85 | d01 | +0.253; 13.9 | +0.248; 13.9 | +0.223; 13.9 | 1726; none | C-S, C-U, C-I |
| 16 | ddelay | 85 | d04 | +0.266; 19.9 | -0.050; none | +0.236; at onset | 1745; none | C-S, C-I (at onset) |
| 17 | disk | 85 | d05 | +0.161; 17.8 | +0.078; none | +0.134; 17.8 | 1732; none | C-S, C-I |
| 18 | cpu | 85 | d03 | +0.281; 17.8 | +0.268; 17.8 | +0.231; 17.8 | 1738; none | C-S, C-U, C-I |
| 19 | mem | 60 | d02 | +0.011; none | +0.002; none | +0.006; none | 297; 16.5 | M-A |
| 20 | mem | 60 | d06 | +0.028; none | +0.005; none | +0.022; none | 310; 13.7 | M-A |
| 21 | mem | 85 | d02 | +0.032; none | +0.006; none | +0.021; none | 299; 12.2 | M-A |
| 22 | mem | 85 | d06 | +0.033; none | +0.007; none | +0.023; 289.7 | 297; 19.7 | C-I, M-A |

- **Controls, `net` (1, 5, 11, 14):** no CPU form detects. Rises: C-S −0.021 to −0.003, C-U −0.007 to −0.002, C-I −0.013 to −0.002.
- **Controls, `ddelay` (2, 7, 12, 16):** C-S rises by 0.117–0.266 and detects in all four, after 11.8–21.3 s. C-U falls by 0.019–0.050 and never detects. C-I rises by 0.091–0.236 and detects in all four (episode 16 as an alarm at onset). The system's user + nice + system share moves by −0.071 to +0.224 while Cassandra's own share falls by 0.015–0.201.
- **`disk` (3, 8, 13, 17; the class is session 2's):** C-S rises by 0.096–0.162 and detects in 17.5–21.0 s. C-U rises by 0.049–0.078 and does not detect. C-I rises by 0.099–0.144 and detects.
- **`mem` (19–22):** M-A falls by 1,432–1,455 MB to 297–310 MB; the first interval at or below 500 MB ends 2.2–9.7 s after `fault_start`. The CPU forms rise by at most 0.033 (C-S), 0.008 (C-U) and 0.023 (C-I); C-I fires once, 290 s into episode 22.
- **Naming.** M-A fires in the four `mem` episodes and in no other. C-U fires in the six CPU episodes and in no other. C-S and C-I fire in the six CPU, the four `disk` and the four `ddelay` episodes.

**Dose and harm** (reads and writes by `stages._slowed`, 90% interval):

| ep | fault | load % | node | vCPU taken, C-S | C-U | C-I | MB taken | local reads, change [90%] | local writes, change [90%] | x_req change % | shortfall: baseline → first full → min 2–5 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | net | 60 | d01 | -0.01 | -0.00 | -0.00 | -3 | +48.1% [+7.1, +131.0] slowed | +3.8% [-26.2, +24.3] | 12.0 | 0.085 → 0.097 → 0.087 |
| 2 | ddelay | 60 | d03 | 0.23 | -0.05 | 0.18 | 0 | +118.9% [+109.3, +126.1] slowed | -4.8% [-14.2, +5.7] | -39.5 | 0.085 → 0.042 → 0.058 |
| 3 | disk | 60 | d04 | 0.19 | 0.10 | 0.20 | 6 | +10.3% [+8.4, +13.3] slowed | +17.7% [+9.2, +32.9] slowed | -10.1 | 0.090 → 0.088 → 0.093 |
| 4 | cpu_large | 60 | d05 | 1.04 | 1.02 | 0.92 | 9 | +78.7% [+58.2, +89.5] slowed | +27.3% [+8.0, +48.6] slowed | -9.1 | 0.071 → 0.009 → 0.012 |
| 5 | net | 60 | d02 | -0.04 | -0.01 | -0.02 | -1 | -17.6% [-20.8, -14.6] | -6.3% [-32.8, +15.0] | -8.6 | 0.071 → 0.079 → 0.079 |
| 6 | cpu | 60 | d01 | 0.52 | 0.50 | 0.47 | 3 | -9.7% [-25.7, +3.4] | -4.9% [-12.5, +0.4] | 0.1 | 0.093 → 0.064 → 0.066 |
| 7 | ddelay | 60 | d04 | 0.48 | -0.04 | 0.34 | -0 | +180.7% [+143.9, +208.0] slowed | +3.7% [-8.2, +9.3] | -2.9 | 0.094 → 0.031 → 0.025 |
| 8 | disk | 60 | d05 | 0.32 | 0.15 | 0.29 | 9 | +38.8% [+34.0, +48.1] slowed | +33.7% [+19.3, +57.7] slowed | -2.0 | 0.072 → 0.051 → 0.056 |
| 9 | cpu | 60 | d03 | 0.49 | 0.51 | 0.45 | 5 | -14.5% [-21.8, -11.5] | -9.5% [-23.7, -0.3] | 0.0 | 0.077 → 0.034 → 0.056 |
| 10 | cpu_large | 60 | d06 | 1.09 | 1.03 | 0.93 | 3 | +68.9% [+56.0, +78.5] slowed | +6.4% [-3.1, +14.0] | -8.0 | 0.105 → 0.025 → 0.025 |
| 11 | net | 85 | d01 | -0.03 | -0.01 | -0.02 | 1 | +21.4% [+17.4, +28.3] slowed | +1.7% [-10.1, +6.5] | -17.1 | 0.092 → 0.092 → 0.099 |
| 12 | ddelay | 85 | d03 | 0.26 | -0.08 | 0.23 | 1 | +77.8% [+62.7, +94.1] slowed | -9.1% [-15.4, +0.8] | -31.9 | 0.073 → 0.023 → 0.056 |
| 13 | disk | 85 | d04 | 0.21 | 0.12 | 0.20 | 12 | +30.9% [+23.9, +36.2] slowed | +34.2% [+20.3, +54.5] slowed | -13.4 | 0.087 → 0.057 → 0.080 |
| 14 | net | 85 | d02 | -0.04 | -0.01 | -0.03 | 1 | -4.7% [-9.1, -0.2] | -4.1% [-13.7, +3.4] | -14.3 | 0.068 → 0.078 → 0.076 |
| 15 | cpu | 85 | d01 | 0.51 | 0.50 | 0.45 | 8 | +3.3% [-3.2, +5.9] | -0.3% [-5.2, +6.5] | -10.1 | 0.088 → 0.058 → 0.058 |
| 16 | ddelay | 85 | d04 | 0.53 | -0.10 | 0.47 | 1 | +134.4% [+119.0, +155.2] slowed | +2.3% [-8.7, +16.7] | -20.0 | 0.073 → 0.044 → 0.042 |
| 17 | disk | 85 | d05 | 0.32 | 0.16 | 0.27 | 11 | +79.5% [+65.4, +108.0] slowed | +52.8% [+26.9, +78.6] slowed | -6.3 | 0.061 → 0.044 → 0.034 |
| 18 | cpu | 85 | d03 | 0.56 | 0.54 | 0.46 | 13 | +94.0% [+68.4, +125.6] slowed | +22.3% [+7.6, +41.2] slowed | -2.6 | 0.091 → 0.048 → 0.040 |
| 19 | mem | 60 | d02 | 0.02 | 0.00 | 0.01 | 1432 | +42.4% [+38.9, +46.8] slowed | +16.2% [-1.3, +33.9] | -7.9 | 0.076 → 0.076 → 0.072 |
| 20 | mem | 60 | d06 | 0.06 | 0.01 | 0.04 | 1448 | +90.7% [+83.9, +94.1] slowed | +2.9% [-9.8, +10.5] | -1.8 | 0.101 → 0.095 → 0.095 |
| 21 | mem | 85 | d02 | 0.06 | 0.01 | 0.04 | 1445 | +152.0% [+139.0, +164.0] slowed | +18.2% [+9.3, +35.3] slowed | 4.2 | 0.081 → 0.061 → 0.070 |
| 22 | mem | 85 | d06 | 0.07 | 0.01 | 0.05 | 1455 | +66.3% [+57.6, +81.0] slowed | -0.9% [-8.7, +9.4] | -9.8 | 0.087 → 0.088 → 0.077 |

Local reads slow, with the interval above zero, in both `cpu_large` episodes (+79% and +69%) and in episode 18 (`cpu`, 85%, d03: +94%). They do not in episode 15 (`cpu`, 85%, d01: +3.3% [−3.2, +5.9]) or in the two `cpu` episodes at 60% (−9.7%, −14.5%). The same dose of 0.5 vCPU at 85% slowed d03 and not d01.

## 6. The kill-test archive, each arm on its own (reported beside; decides nothing)

The same three forms in the same order; quiet is at most 1 onset in an arm's 12 judged node-days (days 4–7); five CPU episodes per arm (four `cpu`, one `cpu_large`).

| | dedicated arm (d01–d03) | shared arm (n01–n03) |
|---|---|---|
| **CPU by the rule** | **met with C-U** | **met with C-U** |
| C-S: speed | met: 13.6–21.0 s | met: 13.0–20.4 s |
| C-S: size | not met: episode 1 (`cpu`, 30%) 0.2900, above 0.2875; the others 0.2351–0.2456 and 0.4580 | met: 0.2189–0.2368 and 0.5000 |
| C-S: quiet | not met: 240 onsets, 20.0 per node-day | not met: 980 onsets, 81.7 per node-day |
| C-U: speed | met: 19.0–23.6 s | met: 13.0–20.4 s |
| C-U: size | met: 0.2464–0.2546 and 0.4926 | met: 0.2484–0.2661 and 0.5097 |
| C-U: quiet | met: 0 onsets | met: 0 onsets |
| C-I: speed | not met: episode 3 is an alarm at onset; the others 3.6–19.1 s | not met: episode 14 is an alarm at onset; the others 9.5–14.2 s |
| C-I: size | met: 0.2171–0.2562 and 0.4267 | not met: episode 1 0.2042, below 0.2125 |
| C-I: quiet | not met: 1,207 onsets | not met: 1,829 onsets |
| M-A (first reading) | met: 11.4–18.3 s; 294–323 MB; 0 onsets | met: 15.9–21.3 s; 286–301 MB; 0 onsets |

- **Shared arm, steal.** The steal share during the fault is 0.008–0.048 in the 18 episodes, below 0.05 in each, so the size condition is read for all five CPU episodes.
- **Why C-S is not quiet there.** On the kill-test archive C-S's median rises with load and is above zero at high load: at 95% it is 0.041–0.076 on the dedicated arm and 0.053–0.110 on the shared arm (confirmatory archive: −0.050 to +0.006). C-U's median stays below zero at every load level on both arms (−0.011 and −0.009 at the highest).

Dedicated arm, the five CPU episodes:

| ep | fault, load, node | injected | form | baseline | first full interval | mean, fault min 2–5 | rise | detection s |
|---|---|---|---|---|---|---|---|---|
| 1 | cpu, 30%, d02 | 0.25 | C-S | -0.0421 | 0.2465 | 0.2479 | 0.2900 | 21.0 |
|  |  |  | C-U | -0.0283 | 0.2260 | 0.2262 | 0.2546 | 21.0 |
|  |  |  | C-I | 0.0394 | 0.3000 | 0.2956 | 0.2562 | 11.0 |
| 2 | cpu, 60%, d02 | 0.25 | C-S | 0.0033 | 0.2475 | 0.2384 | 0.2351 | 19.1 |
|  |  |  | C-U | -0.0222 | 0.2290 | 0.2242 | 0.2464 | 19.1 |
|  |  |  | C-I | 0.0685 | 0.2955 | 0.2856 | 0.2171 | 19.1 |
| 3 | cpu_large, 60%, d02 | 0.50 | C-S | 0.0557 | 0.5255 | 0.5137 | 0.4580 | 19.0 |
|  |  |  | C-U | -0.0131 | 0.4765 | 0.4795 | 0.4926 | 19.0 |
|  |  |  | C-I | 0.1026 | 0.5305 | 0.5293 | 0.4267 | at onset |
| 11 | cpu, 60%, d03 | 0.25 | C-S | 0.0186 | 0.2630 | 0.2642 | 0.2456 | 19.9 |
|  |  |  | C-U | -0.0205 | 0.2310 | 0.2288 | 0.2493 | 19.9 |
|  |  |  | C-I | 0.0812 | 0.3060 | 0.3017 | 0.2206 | 9.9* |
| 14 | cpu, 85%, d02 | 0.25 | C-S | 0.0303 | 0.3180 | 0.2719 | 0.2417 | 13.6 |
|  |  |  | C-U | -0.0164 | 0.2475 | 0.2327 | 0.2491 | 23.6 |
|  |  |  | C-I | 0.0876 | 0.3425 | 0.3094 | 0.2218 | 3.6* |

Shared arm:

| ep | fault, load, node | injected | form | baseline | first full interval | mean, fault min 2–5 | rise | detection s |
|---|---|---|---|---|---|---|---|---|
| 1 | cpu, 30%, n02 | 0.25 | C-S | -0.0066 | 0.2914 | 0.2123 | 0.2189 | 20.4 |
|  |  |  | C-U | -0.0414 | 0.2345 | 0.2071 | 0.2484 | 20.4 |
|  |  |  | C-I | 0.0507 | 0.3246 | 0.2549 | 0.2042 | 10.4 |
| 2 | cpu, 60%, n02 | 0.25 | C-S | 0.0345 | 0.2680 | 0.2713 | 0.2368 | 19.5 |
|  |  |  | C-U | -0.0255 | 0.2255 | 0.2328 | 0.2584 | 19.5 |
|  |  |  | C-I | 0.0791 | 0.2889 | 0.3011 | 0.2220 | 9.5* |
| 3 | cpu_large, 60%, n02 | 0.50 | C-S | -0.0028 | 0.4905 | 0.4972 | 0.5000 | 13.0 |
|  |  |  | C-U | -0.0370 | 0.4725 | 0.4727 | 0.5097 | 13.0 |
|  |  |  | C-I | 0.0610 | 0.5085 | 0.5050 | 0.4440 | 13.0 |
| 11 | cpu, 60%, n03 | 0.25 | C-S | 0.0259 | 0.2695 | 0.2540 | 0.2282 | 14.2 |
|  |  |  | C-U | -0.0197 | 0.2360 | 0.2295 | 0.2492 | 14.2 |
|  |  |  | C-I | 0.0614 | 0.2965 | 0.2785 | 0.2171 | 14.2 |
| 14 | cpu, 85%, n02 | 0.25 | C-S | 0.0851 | 0.3125 | 0.3104 | 0.2253 | 16.3 |
|  |  |  | C-U | -0.0187 | 0.2485 | 0.2474 | 0.2661 | 16.3 |
|  |  |  | C-I | 0.0970 | 0.3286 | 0.3267 | 0.2298 | at onset |

Levels on the judged days, dedicated arm:

| load % | C-S: median, lowest to highest node | C-U: median, lowest to highest node | C-I: median, lowest to highest node | TK: median, lowest to highest node |
|---|---|---|---|---|
| idle | 0.0000 to 0.0010 | 0.0005 to 0.0005 | 0.0055 to 0.0067 | 0.9935 to 0.9950 |
| 5 | -0.0405 to -0.0380 | -0.0250 to -0.0235 | 0.0260 to 0.0290 | 0.9315 to 0.9355 |
| 10 | -0.0405 to -0.0360 | -0.0275 to -0.0255 | 0.0330 to 0.0370 | 0.9260 to 0.9275 |
| 20 | -0.0310 to -0.0200 | -0.0270 to -0.0240 | 0.0410 to 0.0505 | 0.9255 to 0.9290 |
| 30 | -0.0260 to -0.0050 | -0.0265 to -0.0225 | 0.0450 to 0.0620 | 0.9275 to 0.9325 |
| 40 | -0.0195 to 0.0075 | -0.0260 to -0.0215 | 0.0495 to 0.0730 | 0.9295 to 0.9345 |
| 50 | -0.0185 to 0.0210 | -0.0260 to -0.0200 | 0.0520 to 0.0821 | 0.9290 to 0.9385 |
| 60 | -0.0105 to 0.0360 | -0.0250 to -0.0180 | 0.0575 to 0.0925 | 0.9310 to 0.9440 |
| 70 | 0.0015 to 0.0485 | -0.0220 to -0.0155 | 0.0650 to 0.0995 | 0.9365 to 0.9495 |
| 80 | 0.0125 to 0.0520 | -0.0190 to -0.0155 | 0.0700 to 0.1006 | 0.9420 to 0.9520 |
| 90 | 0.0385 to 0.0660 | -0.0135 to -0.0125 | 0.0820 to 0.1070 | 0.9540 to 0.9610 |
| 95 | 0.0405 to 0.0755 | -0.0135 to -0.0110 | 0.0820 to 0.1107 | 0.9540 to 0.9650 |
| all intervals | -0.0170 to 0.0160 | -0.0245 to -0.0200 | 0.0515 to 0.0790 | 0.9320 to 0.9384 |

Shared arm:

| load % | C-S: median, lowest to highest node | C-U: median, lowest to highest node | C-I: median, lowest to highest node | TK: median, lowest to highest node |
|---|---|---|---|---|
| idle | -0.0035 to -0.0020 | -0.0020 to -0.0015 | 0.0040 to 0.0095 | 0.9885 to 0.9939 |
| 5 | -0.0558 to -0.0365 | -0.0380 to -0.0250 | 0.0105 to 0.0280 | 0.9210 to 0.9552 |
| 10 | -0.0515 to -0.0420 | -0.0415 to -0.0305 | 0.0160 to 0.0340 | 0.9180 to 0.9450 |
| 20 | -0.0410 to -0.0350 | -0.0420 to -0.0340 | 0.0170 to 0.0465 | 0.9180 to 0.9445 |
| 30 | -0.0345 to -0.0215 | -0.0410 to -0.0345 | 0.0225 to 0.0575 | 0.9205 to 0.9480 |
| 40 | -0.0240 to -0.0040 | -0.0395 to -0.0330 | 0.0330 to 0.0695 | 0.9280 to 0.9500 |
| 50 | -0.0195 to 0.0195 | -0.0355 to -0.0290 | 0.0330 to 0.0800 | 0.9395 to 0.9560 |
| 60 | -0.0035 to 0.0415 | -0.0310 to -0.0230 | 0.0430 to 0.0911 | 0.9550 to 0.9635 |
| 70 | 0.0154 to 0.0685 | -0.0270 to -0.0170 | 0.0490 to 0.1005 | 0.9705 to 0.9754 |
| 80 | 0.0235 to 0.0845 | -0.0260 to -0.0140 | 0.0516 to 0.1080 | 0.9775 to 0.9800 |
| 90 | 0.0440 to 0.1040 | -0.0180 to -0.0095 | 0.0620 to 0.1185 | 0.9861 to 0.9890 |
| 95 | 0.0530 to 0.1100 | -0.0200 to -0.0090 | 0.0691 to 0.1215 | 0.9881 to 0.9905 |
| all intervals | -0.0170 to 0.0105 | -0.0355 to -0.0295 | 0.0320 to 0.0745 | 0.9415 to 0.9610 |

Dead zone, dedicated arm, then shared arm:

| form | node × load cells with a median below zero | lowest median | needed to reach 0.10 (load rows) | in vCPU |
|---|---|---|---|---|
| C-S | 30 of 69 | -0.0405 | 0.1015 to 0.1405 | 0.203 to 0.281 |
| C-U | 66 of 69 | -0.0275 | 0.1110 to 0.1275 | 0.222 to 0.255 |

| form | node × load cells with a median below zero | lowest median | needed to reach 0.10 (load rows) | in vCPU |
|---|---|---|---|---|
| C-S | 35 of 69 | -0.0558 | 0.1035 to 0.1558 | 0.207 to 0.312 |
| C-U | 69 of 69 | -0.0420 | 0.1090 to 0.1420 | 0.218 to 0.284 |

- **Controls.** On both arms C-S detects the one `ddelay` episode (rise 0.318 and 0.236) and one `net` episode (episode 10, as an alarm at onset on the dedicated arm and after 258 s on the shared arm). C-U detects no control on the dedicated arm; on the shared arm it fires once outside its class, in `disk` episode 6 after 76 s.
- **The fault day outside the faults.** C-S has 61 onsets outside any fault on the dedicated arm and 165 on the shared arm; C-I 195 and 326; C-U and M-A none.
- All tables: `tables/x19_killtest_dedicated_*`, `tables/x19_killtest_shared_*`, and the two sections of `tables/x19_report.md`.

## 7. Expectations

| | expectation | outcome | numbers |
|---|---|---|---|
| E1 | rise within ±0.02 of the injected share in all six, for C-S and for C-U | **not held** (C-S not; C-U held) | C-S: +0.046 (episode 10), +0.031 (18), the other four within ±0.02. C-U: −0.002 to +0.018 |
| E2 | both forms detect all six within 30 s; first-interval rise at least 0.20 / 0.40 | **held** | 13.9–19.8 s; first-interval rise `cpu` 0.253–0.283, `cpu_large` 0.513–0.549 |
| E3 | C-U's judged-day median within ±0.03 at every load level on every node; at most 3 onsets | **not held** | 74 of 132 node × load medians are below −0.03 (lowest −0.038, d03 at 50%); 0 onsets. The idle row is within ±0.03 and would not change this |
| E4 | in the eight `net` and `ddelay` episodes neither form detects and the rise is within ±0.03 | **not held** | C-S detects all four `ddelay` (rises 0.117–0.266). C-U detects none; its rise is −0.039 and −0.050 in episodes 12 and 16 |
| E5 | M-A at or below 500 MB within 30 s in all four; no judged-day onset | **held** | 12.2–19.7 s; 0 onsets |
| E6 | local reads slow in both `cpu_large` episodes and both `cpu` episodes at 85% | **not held** | slowed in 4, 10 and 18; episode 15: +3.3% [−3.2, +5.9] |
| E7 | kill test: E1–E3 on the dedicated arm; the size on the shared arm where steal is below 0.05 | **not held** on the dedicated arm for C-S, held for C-U; **held** on the shared arm | Dedicated: E1 C-S +0.040 (episode 1) and −0.042 (3), C-U within ±0.008; E2 held for both; E3 held (0 of 66 medians outside ±0.03, lowest −0.0275; 0 onsets). Shared: size within ±15% in 5 of 5 for C-S and C-U; within ±0.02 in 5 of 5 for C-U and 2 of 5 for C-S |
| E11 (a) | rise of C-S above the injected share by no more than 0.09, and by more in `cpu_large` than in `cpu` | **not held** | excess: +0.018, +0.046 (`cpu_large`); +0.010, −0.005, +0.003, +0.031 (`cpu`). Episode 9 is below the injected share; episode 4's excess is smaller than episode 18's. Means 0.032 against 0.010 |
| E11 (b) | rise of C-I within ±0.02 of the injected share | **not held** | −0.040, −0.034 (`cpu_large`); −0.017, −0.026, −0.028, −0.019 (`cpu`): within ±0.02 in two of six, below the injected share in all |
| E11 (c) | the shortfall is smaller over fault minutes 2–5 than in the baseline | **held** | 0.071→0.012, 0.093→0.066, 0.077→0.056, 0.105→0.025, 0.088→0.058, 0.091→0.040 |

E11 on the kill-test archive (not asked for): (a) not held on either arm; (b) not held (−0.073 to +0.006 dedicated, −0.056 to −0.020 shared); (c) held on the dedicated arm, not on the shared arm (episode 14: 0.012 → 0.016).

**On the reading of §13 point 2.** C-I = C-S + the shortfall, exactly. In the six episodes the shortfall falls by 0.021–0.080, as the reading predicts. C-S does not rise above the injected share by that amount, and C-I comes out 0.017–0.040 below it. In the same episodes Cassandra's own share falls (by 0.005–0.130 in five of six). Part (c) is as predicted; parts (a) and (b) are not.

## 8. What the data did not allow, and what was not done

- **The kernel's source was not read.** §13 point 2 stays a reading. E11 is the only test of it here.
- **Days 2 and 3 of the confirmatory archive.** C-S has 315 of its 321 other-day onsets there. The report gives the counts and does not explain them.
- **The exact H of the `mem` episodes** and the size condition on M-F are session 2's. From the tables, `mem_avail` at the last baseline interval less 300 MB is only approximate.
- **Disk.** No table holds `vda` or `loop0`; D-F is session 2's.
- **A tight false-alarm bound.** With 0 onsets in 24 node-days the 95% upper bound is 0.125 per node-day; with 2 it is about 0.26.
- Both archives were known, and the levels were set knowing the injected sizes.

## 9. Readings taken where the plan or the note left a choice

The fifteen readings of plan §12 are used as written. For the note, nine readings were fixed in `LOG.md` before the script was changed (`2d62fd6`):

1. The shares beside (Cassandra's own, steal, irq + softirq, iowait, the collector's) are ÷ K. C-S/T and C-U/T get the same rule, grid and tables and enter no condition and no expectation.
2. A valid interval for a ÷ K form has `ok` true, every input finite and K > 0.
3. The idle steps are the valid intervals with `idle` true on the training days, one median per node. Every arm has idle steps, so the "lowest load level" clause was not used.
4. The shortfall is computed per interval; a window's value is the mean over its valid intervals.
5. Dead zone = 0.10 − median, for each node and load level with a judged-day median below zero.
6. E11 (a) holds if each excess is above 0 and at most 0.09 and each `cpu_large` excess is larger than each `cpu` excess; (b) and (c) are read in each of the six episodes.
7. E1–E7 are read with the ÷ K forms C-S and C-U. The kill-test archive is read by the same three forms in the same order.
8. The finding of point 6 is given per node and load level as medians.
9. The figure draws the three judged forms.

Where a second reading could change a line of §1: none does. Plan §12 point 5 (count or rate): C-S has 2 onsets and 0.083 per node-day, inside both. Point 3 (a run begun in the baseline): no detecting run of the six holds a baseline interval.

## 10. The raw 1-s records, and what session 2 needs

- **Where and how large** (plan §10 item 7): `killtest/results/confirm/raw/`, 287 hourly files a node, 2.7 GB; `killtest/results/killtest/raw/`, 179 files a node, 1.7 GB. In `/out` only inside the two data archives. This session read no raw record.
- **fio's own logs of day 11 do not exist** in any archive, so §5's "not decidable" clause stands for D-F (§13 point 11).
- **For session 2:** the finer CPU windows are divided by the window's length × 2 × `clk_tck`, with C-I added (§13 point 11). CPU enters the outcome as "met with C-S". With 10-s windows C-I has 311 judged-day onsets, so E10's "higher rate with 1-s windows" should be read per form.
- **Run times and memory:** replication 39 s and 0.73 GB (confirmatory), 9 s and 0.45 GB per kill-test arm; fault day 26 s and 0.60 GB; healthy days 24 s and 0.62 GB; kill test 8–10 s and 0.46 GB per stage. Single-threaded, memory cap 10 GB, detached with log files under `sigphi/tests/out/explore-19/`.
