# EXPLORE-21: slowed resources read passively, on the interval tables and the link tables (exploratory; decides nothing)

**8 December 2026 (UTC), session 1 of the slowdown sessions.** Plan: `PLAN-21-22.md` (committed `2b6f191` before any computation; its §11 lists the corrections, its §12 the readings). Script: `sigphi/tests/x21_slowdown.py`, committed before its first full run (`17e610b`) and not changed since. Tables: `tables/x21_*`. Figure: `figs/x21_slowdown.png`. Full outputs: `sigphi/tests/out/explore-21/` (git-ignored).

Exploratory: it changes no registered word, verdict, model, config or report. It is hindsight on known faults, and the levels were set knowing the registered rises. The outcome decides one design choice per class and nothing else.

## 1. The rule (plan §5), on the confirmatory archive

**All three classes are "not met". Each meets speed and size in all four of its episodes and fails only the quiet condition.**

| class | rule | speed: every episode within 30 s | size: mean rise over fault minutes 2–5 in the band | quiet: at most 3 onsets on days 7–10 | outcome |
|---|---|---|---|---|---|
| disk delay | D-S at 2 (primary) | **met**: 21.3, 16.1, 21.8, 19.9 s | **met**: D-T rises by 0.845, 0.826, 0.853, 0.882 ms (band 0.50–1.15) | **not met**: 369 onsets in 21.69 node-days (d01 329, d04 35, d05 4, d02 1) | |
| | D-A at 0.4 ms (second form) | met: the same four times | met: the same four rises | not met: 643 onsets (d01 639, d04 2, d02 1, d05 1) | **not met** |
| network delay | N-P at 2 (primary) | **met**: 8.2, 16.0, 12.7, 16.9 s | **met**: N-PA rises by 1.048, 1.013, 1.045, 0.980 ms (band 0.85–1.15) | **not met**: 614 onsets in 23.54 node-days, on all six nodes (56 to 215) | |
| | N-PA at 0.4 ms (second form) | met: 18.2, 16.0, 12.7, 16.9 s | met: the same four rises | not met: 106 onsets (d01 62) | **not met** |
| network loss | N-L at 0.2% (primary) | **met**: 18.2, 26.0, 22.7, 16.9 s | **met**: N-L rises by 0.278, 0.293, 0.297, 0.291 points (band 0.25–0.575) | **not met**: 8 onsets in 21.73 node-days (5 nodes) | |
| | N-O at 0.2% (second form) | met: 18.2, 16.0, 12.7, 16.9 s | met: N-O rises by 0.467, 0.486, 0.498, 0.486 points (band 0.425–0.575) | not met: 22 onsets in 19.17 node-days | **not met** |

- Every exposure is above 12 node-days, so no class is "not testable".
- **d01 on its own (disk class).** d01 has 329 of D-S's 369 onsets and 639 of D-A's 643. d02–d06 together have 40 onsets of D-S, 35 of them on d04, so the class is not "met except on d01" (that needs at most 3). For D-A, d02–d06 have 4 onsets, one more than the 3 allowed; D-A decides nothing here. The case the plan left open (§12 point 13) does not arise.
- Episode 1's 8.2 s for N-P comes from a run that holds one baseline interval at or above 2; with the count restarted at the onset interval it is 18.2 s. Both are within 30 s.

**What each outcome means for the design, in the plan's words.** For all three classes: "the active probe is the primary measurement of the class, and the passive reading is carried only to explain a verdict."

**What stands beside the outcome** (it decides nothing):

- The passive readings show the injected size closely and at once. The disk delay reads 0.83–0.88 ms, the network delay 0.98–1.05 ms from the peers and 0.96–1.00 ms from the node itself, and the loss 0.47–0.50 points on the internode connections.
- What fails is the healthy days. A fixed level of twice the commissioning value is crossed about 1% of the time by the disk reading and 2–4% of the time by the round-trip reading (§5). This is the "known weakness" of plan §3, now measured.
- The loss reading is the nearest to quiet: 8 onsets, 5 of them inside the daily repair run, and 3 when the flagged intervals are set aside. All 22 onsets of N-O lie in repair runs; set aside, it has none.

## 2. Deviations and disclosures

- **No deviation from the plan.** No definition, level, minimum, rule or expectation was changed, and nothing was tuned after a result.
- **Before the script was committed,** on reference days only (confirmatory 4–6, kill test 2–3): the replication (§3), the reference constants, and dry runs of the fault, healthy and report code with the episodes moved five days back onto a reference day. The dry runs showed the rules' onset counts on the reference days (the "reference" column of §5.1) before the judged days were read. One crash was fixed in them (a column name held twice).
- **Order of reading:** the confirmatory fault day, then its healthy days, then the kill-test archive, each arm on its own.
- **The onset list** `tables/x21_onsets.csv.gz` was compressed by hand after the report step (21 MB as text). It holds every onset of every rule, with the plan's and the registered minimums, on every healthy day of both archives.
- **No raw record** was read beyond Part A's one per archive. Nothing of EXPLORE-22 was run.
- Run time and peak memory: replication 60 s and 1.3 GB (confirmatory), 19–20 s and 0.7 GB (kill test, per arm); fault day 35 s and 0.6 GB; healthy days 47 s and 0.9 GB; kill test 13–38 s and 0.5 GB per stage. Single-threaded, memory limit 10 GB.

## 3. Replication and the reference constants

**Replication passed on all three arms** (`sigphi/tests/out/explore-21/replication-*.json`):

- the episodes of each fault day equal those of `work/stages/faults.json` (22; 18 per arm);
- `stages._slowed` gives the eight "slowed" records of the confirmatory `faults.json` to the last digit;
- on the reference days, row for row: D-T equals exp(`y`) of `f7_primary` on 154,520 rows (7 more sit at ktlib's floor of 0.01 ms and are not compared); N-L's counters equal `f11_primary`'s on 155,508 rows; the pair values equal `link_rtt` and `link_retrans` on 777,480 link rows. No row differs. The kill-test arms: 51,510 and 51,507 rows for F7, 103,686 and 103,674 link rows, none differing.
- No table holds two rows for one slot.

**D\*, the commissioning time per I/O** (median of D-T on the reference days; ms):

| | d01 | d02 | d03 | d04 | d05 | d06 |
|---|---|---|---|---|---|---|
| confirmatory D\* | 1.048 | 0.306 | 0.175 | 0.179 | 0.258 | 0.181 |
| 10th–90th percentile | 0.945–1.736 | 0.287–0.344 | 0.167–0.190 | 0.170–0.214 | 0.248–0.284 | 0.172–0.199 |
| valid intervals | 16,756 | 24,399 | 25,587 | 25,469 | 25,423 | 25,475 |
| reads / writes alone | 1.015 / 5.10 | 0.305 / 0.55 | 0.174 / 0.46 | 0.176 / 1.36 | 0.258 / 0.42 | 0.180 / 0.46 |

- Kill test, dedicated arm: d01 0.969, d02 0.658, d03 0.613 ms. Shared arm: n01 0.441, n02 0.292, n03 1.226 ms.
- d01 has a third fewer valid intervals than the others: it is below 1,000 I/Os in 10 s more often.

**R\*, the commissioning round trip per pair** (median of `rtt_ms` on the reference days; ms; monitor in the row, target in the column):

| | d01 | d02 | d03 | d04 | d05 | d06 |
|---|---|---|---|---|---|---|
| d01 | | 0.217 | 0.202 | 0.207 | 0.216 | 0.190 |
| d02 | 0.510 | | 0.210 | 0.225 | 0.200 | 0.211 |
| d03 | 0.258 | 0.276 | | 0.142 | 0.202 | 0.170 |
| d04 | 0.228 | 0.224 | 0.176 | | 0.254 | 0.147 |
| d05 | 0.232 | 0.188 | 0.218 | 0.206 | | 0.256 |
| d06 | 0.229 | 0.216 | 0.150 | 0.152 | 0.202 | |

- 30 of 30 pairs have a reference: 0.142 to 0.510 ms, median 0.211, each from 23,258 to 25,621 usable values.
- Kill test: 6 of 6 pairs per arm; dedicated 0.215–0.240 ms, shared 1.02–1.39 ms.
- All constants with their percentiles: `tables/x21_reference.csv`.

## 4. The fault day (confirmatory archive)

### 4.1 The four `ddelay` episodes

| ep | load | node | D-T baseline (ms) | onset interval | first full interval | mean min 2–5 | rise (ms) | D-S baseline → first full → mean | D-S detects (s) | D-A detects (s) | dm-0 − loop0, rise (ms) | frozen F7 (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 60% | d03 | 0.172 | 0.252 | 1.035 | 1.016 | **0.845** | 0.98 → 5.92 → 5.82 | 21.3 | 21.3 | 0.827 | 31.3 |
| 7 | 60% | d04 | 0.217 | 0.695 | 1.029 | 1.043 | **0.826** | 1.21 → 5.75 → 5.83 | 16.1 | 16.1 | 0.838 | 36.1 |
| 12 | 85% | d03 | 0.186 | 0.334 | 1.058 | 1.038 | **0.853** | 1.06 → 6.06 → 5.94 | 21.8 | 21.8 | 0.807 | 31.8 |
| 16 | 85% | d04 | 0.184 | 1.113 | 1.047 | 1.066 | **0.882** | 1.03 → 5.86 → 5.96 | 19.9 | 19.9 | 0.843 | 39.9 |

- The delay shows in the first full interval at its full size: D-S goes from about 1 to 5.8–6.1.
- "dm-0 − loop0" is the delay layer itself. It rises by 0.81–0.84 ms, so nearly all of D-T's rise is the injector and `loop0` below it hardly moves.
- Reads alone rise by 0.84–0.88 ms. Writes alone are few and noisy (rises 0.04 to 0.76 ms).
- The first interval after `fault_end` is back at 0.99–1.09 of D\*.
- The frozen design's F7 needed 31.3–39.9 s at its registered threshold and detected none at the counted threshold.

### 4.2 The four `net` episodes

| ep | load | node | N-PA baseline → first full → mean (ms) | N-PA rise | N-P first full → mean | N-P detects (s) | N-PA detects | N-SA rise | N-S first full → mean | N-S detects | N-SA detects |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 60% | d01 | 0.042 → 1.216 → 1.091 | **1.048** | 5.44 → 5.48 | 8.2* | 18.2 | 1.002 | 5.44 → 5.91 | 18.2 | 18.2 |
| 5 | 60% | d02 | -0.003 → 0.851 → 1.010 | **1.013** | 4.92 → 5.68 | 16.0 | 16.0 | 0.958 | 4.91 → 5.68 | 16.0 | 16.0 |
| 11 | 85% | d01 | -0.012 → 0.793 → 1.032 | **1.045** | 4.23 → 5.32 | 12.7 | 12.7 | 0.995 | 5.11 → 5.94 | 12.7 | 12.7 |
| 14 | 85% | d02 | 0.010 → 1.009 → 0.990 | **0.980** | 6.02 → 5.60 | 16.9 | 16.9 | 0.969 | 5.45 → 5.90 | 16.9 | 16.9 |

| ep | load | node | N-L baseline → first full → mean (%) | N-L rise (points) | N-L detects (s) | N-O baseline → first full → mean (%) | N-O rise | N-O detects (s) | peers' share towards the node, baseline → mean | frozen F11 (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 60% | d01 | 0.050 → 0.345 → 0.327 | **0.278** | 18.2 | 0.114 → 0.536 → 0.581 | **0.467** | 18.2 | 0.065 → 0.070 | 8.2 |
| 5 | 60% | d02 | 0.026 → 0.315 → 0.319 | **0.293** | 26.0 | 0.060 → 0.480 → 0.546 | **0.486** | 16.0 | 0.054 → 0.064 | 6.0 |
| 11 | 85% | d01 | 0.028 → 0.316 → 0.326 | **0.297** | 22.7 | 0.065 → 0.554 → 0.563 | **0.498** | 12.7 | 0.035 → 0.041 | 12.7 |
| 14 | 85% | d02 | 0.026 → 0.276 → 0.317 | **0.291** | 16.9 | 0.059 → 0.461 → 0.546 | **0.486** | 16.9 | 0.064 → 0.047 | 6.9 |

- The peers and the node itself see the same added millisecond. N-P and N-S go from about 1 to 5.3–5.9.
- N-L reads 0.28–0.30 points for an injected 0.5%: the whole-node counter includes segments that carry no data and are lost without a retransmission, as plan §5 expected. N-O, on the internode connections alone, reads 0.47–0.50.
- The peers' own retransmitted share towards the node does not move (rises of −0.017 to +0.010 points), as plan §2 says: only the node sees the loss.
- The frozen design's F11 was faster here (6.0–12.7 s) with 518 alarms on the judged days.

### 4.3 Controls and naming

Which rules fired during each fault, on the faulted node and on the others: `tables/x21_naming.csv`. In a few lines:

- **`ddelay` (2, 7, 12, 16):** on the faulted node D-S and D-A fire, and nothing of the network except N-S once (episode 16, after 400 s).
- **`net` (1, 5, 11, 14):** on the faulted node all six network rules fire. D-S also fires in episode 1 (after 438 s) and D-A in episodes 1 and 11; both are on d01.
- **CPU and `disk` episodes (ten):** a primary rule fires on the faulted node in seven. N-P fires in episodes 4, 8, 9, 10, 17 and 18 (after 9 to 237 s; its mean over minutes 2–5 reaches 1.3 to 2.7), and D-S in episode 6, which is on d01. In the four `disk` episodes D-S's mean stays at 0.98–1.01; single intervals reach 1.55 (episode 3) and 1.97 (episode 13).
- **`mem` (four):** N-P fires once (episode 22, after 380 s); nothing else on the faulted node.
- **Other nodes:** in 21 of the 22 episodes (all but episode 6) some rule fires on a node that is not faulted. Most are d01's disk rules and N-P on one node or another. In the four `net` episodes N-P or N-S fires on one to four other nodes, 87 to 888 s into the fault.
- So N-P does not name the network: it also rises when the node's CPU is taken. D-S names the disk except on d01.
- On the fault day 286 onsets were counted on the six nodes; 127 lie outside every fault (96 of them on d01): `tables/x21_fault_day_onsets.csv`.

### 4.4 Harm

`tables/x21_harm.csv`; change of the mean latency, fault minutes 2–5 against the baseline, with the 90% interval.

| ep | fault, load, node | size read passively | local reads, faulted node | coordinator reads, faulted node | coordinator writes, faulted node | coordinator reads, other nodes pooled | coordinator writes, others |
|---|---|---|---|---|---|---|---|
| 2 | ddelay, 60%, d03 | +0.845 ms per I/O | +118.9% [109, 126] | +24.2% [15, 29] | −21.9% [−28, −19] | +11.1% [4, 14] | +5.8% [2, 9] |
| 7 | ddelay, 60%, d04 | +0.826 | +180.7% [144, 208] | +20.8% [15, 24] | +19.2% [9, 25] | +5.6% [1, 11] | +1.3% [−2, 5] |
| 12 | ddelay, 85%, d03 | +0.853 | +77.8% [63, 94] | +27.1% [17, 34] | −26.3% [−34, −20] | +16.3% [12, 18] | +12.9% [9, 16] |
| 16 | ddelay, 85%, d04 | +0.882 | +134.4% [119, 155] | +37.0% [29, 45] | +8.9% [−2, 23] | +15.1% [11, 18] | +13.5% [10, 16] |
| 1 | net, 60%, d01 | +1.048 ms, +0.278 points | +48.1% [7, 131] | +47.9% [44, 53] | +162.1% [127, 200] | +6.1% [2, 9] | +0.3% [−3, 2] |
| 5 | net, 60%, d02 | +1.013, +0.293 | −17.6% [−21, −15] | +14.0% [8, 17] | +118.9% [105, 132] | −5.3% [−7, −3] | +0.6% [−2, 3] |
| 11 | net, 85%, d01 | +1.045, +0.297 | +21.4% [17, 28] | +49.6% [43, 57] | +144.9% [132, 155] | +6.1% [3, 11] | +11.5% [9, 17] |
| 14 | net, 85%, d02 | +0.980, +0.291 | −4.7% [−9, −0] | +32.1% [24, 40] | +83.9% [72, 91] | +14.3% [10, 22] | +16.9% [14, 23] |

- A slowed disk more than doubles the faulted node's local reads at 60% load and raises the other nodes' coordinator reads by 6 to 16%.
- A slowed network raises the faulted node's coordinator writes by 84 to 162%. What the other nodes' clients see is small at 60% (−5 to +6%) and 6 to 17% at 85%.
- No read or write timeout and no dropped mutation or read was counted on any node, in any baseline or fault of the 22 episodes.
- The request rate of the faulted node fell by 40%, 3%, 32% and 20% in the `ddelay` episodes, and changed by +12%, −9%, −17% and −14% in the `net` episodes.

## 5. The judged days 7–10 (confirmatory archive)

### 5.1 Onsets and rates

Level of the rule, m = 2. "Set aside": the intervals flagged `transient` or `in_repair` treated as invalid; it does not decide.

| rule | d01 | d02 | d03 | d04 | d05 | d06 | judged: onsets | node-days | per node-day | set aside: onsets / node-days | registered minimums: onsets / node-days | reference: onsets / node-days | days 2-3: onsets / node-days |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D-S at 2 | 329 | 1 | 0 | 35 | 4 | 0 | **369** | 21.69 | 17.02 | 308 / 18.38 | 1002 / 23.85 | 237 / 16.56 | 264 / 11.29 |
| D-A at 0.4 ms | 639 | 1 | 0 | 2 | 1 | 0 | **643** | 21.69 | 29.65 | 553 / 18.38 | 1824 / 23.85 | 458 / 16.56 | 568 / 11.29 |
| N-P at 2 | 215 | 74 | 56 | 118 | 74 | 77 | **614** | 23.54 | 26.08 | 499 / 19.94 | 616 / 24.00 | 410 / 17.65 | 1837 / 11.78 |
| N-PA at 0.4 ms | 62 | 18 | 4 | 6 | 11 | 5 | **106** | 23.54 | 4.50 | 89 / 19.94 | 107 / 24.00 | 69 / 17.65 | 1078 / 11.78 |
| N-S at 2 | 21 | 13 | 280 | 211 | 53 | 109 | **687** | 23.54 | 29.19 | 603 / 19.94 | 692 / 24.00 | 503 / 17.65 | 1710 / 11.78 |
| N-SA at 0.4 ms | 0 | 1 | 91 | 65 | 15 | 21 | **193** | 23.54 | 8.20 | 173 / 19.94 | 197 / 24.00 | 131 / 17.65 | 897 / 11.78 |
| N-L at 0.2% | 3 | 1 | 1 | 2 | 1 | 0 | **8** | 21.73 | 0.37 | 3 / 18.44 | 8 / 24.00 | 2 / 16.32 | 289 / 11.54 |
| N-O at 0.2% | 11 | 2 | 2 | 3 | 3 | 1 | **22** | 19.17 | 1.15 | 0 / 16.47 | 22 / 24.00 | 24 / 14.44 | 645 / 10.23 |

- Days 2–3 ran at twice the offered rate until the re-arm and are in no condition. The network rules are far louder there (N-L 289 onsets against 8).
- The reference days are not independent of the constants; they are given beside.

**Where the onsets lie.**

- **D-S (369):** 329 on d01, on every day (60, 72, 96, 101). 35 on d04, 20 of them on day 7 between 00:47 and 16:34 UTC. By load: 21 at 5–10%, 42 at 20–34%, 128 at 40–55%, 59 at 60–70%, 119 at 76–95%. 42 complete in a transient interval and 14 in a repair run; none is idle. The median run is 20 s long with a peak of 4.3.
- **N-P (614):** on all six nodes. 316 lie at 5–10% load, 84 at 20–34%, 28 at 40–55%, 28 at 60–70% and 158 at 76–95%. 107 complete in a transient interval. The median peak is 3.1.
- **N-PA (106):** 80 at 5–10% load; 62 on d01, whose reference from d02 is 0.51 ms.
- **N-L (8):** five lie in the daily repair run at 50% load (d01 twice, d02, d04 twice). Two are the same moment on d03 and d05 (25 October 14:58:30 UTC, 735 s into a trough step at 5% load, each node sending about 24,000 segments in 10 s). One is on d01 in a block step at 50%. None completes in a transient interval. Peaks 0.24–0.45%.
- **N-O (22):** all in repair runs, on days 7 to 10, 11 of them on d01; 4 complete in an interval also flagged transient.
- Every onset is in `tables/x21_onsets.csv.gz`, with its node, time, length, peak, load level, flags, step and the work of its first interval.

### 5.2 Levels by load

Median / 99th / 99.9th percentile over the valid intervals of the six nodes; D-T and N-PA in ms, N-L and N-O in %.

| load | rows | D-T median / p99 / p99.9 | D-S median / p99 / p99.9 | N-P median / p99 / p99.9 | N-PA median / p99 / p99.9 | N-L median / p99 / p99.9 | N-O median / p99 / p99.9 |
|---|---|---|---|---|---|---|---|
| idle | 1416 | – | – | – | – | – | – |
| 5 | 14622 | 0.206 / 0.451 / 3.758 | 1.089 / 1.756 / 4.519 | 1.035 / 5.119 / 8.738 | 0.007 / 0.854 / 1.644 | 0.029 / 0.331 / 0.436 | 0.036 / 0.077 / 0.077 |
| 10 | 11640 | 0.209 / 1.303 / 4.255 | 1.049 / 1.987 / 5.174 | 0.990 / 3.928 / 6.981 | -0.002 / 0.660 / 1.249 | 0.000 / 0.051 / 0.092 | – |
| 20 | 15810 | 0.196 / 1.374 / 5.418 | 1.003 / 1.773 / 5.593 | 0.947 / 3.133 / 5.647 | -0.011 / 0.506 / 1.116 | 0.010 / 0.058 / 0.155 | 0.024 / 0.100 / 0.128 |
| 30 | 12942 | 0.196 / 1.432 / 3.913 | 0.990 / 1.700 / 3.890 | 0.951 / 2.507 / 4.625 | -0.010 / 0.365 / 0.838 | 0.018 / 0.058 / 0.171 | 0.041 / 0.118 / 0.166 |
| 40 | 24432 | 0.199 / 1.964 / 7.083 | 0.983 / 2.152 / 6.757 | 0.960 / 2.296 / 3.997 | -0.008 / 0.295 / 0.664 | 0.021 / 0.057 / 0.094 | 0.047 / 0.128 / 0.164 |
| 50 | 28182 | 0.200 / 2.493 / 6.909 | 0.990 / 2.539 / 7.529 | 0.968 / 2.313 / 3.780 | -0.006 / 0.291 / 0.591 | 0.023 / 0.093 / 0.212 | 0.053 / 0.151 / 0.320 |
| 60 | 12912 | 0.199 / 1.836 / 5.978 | 0.986 / 2.066 / 5.723 | 0.991 / 2.411 / 3.577 | -0.002 / 0.289 / 0.527 | 0.025 / 0.063 / 0.143 | 0.056 / 0.127 / 0.162 |
| 70 | 15792 | 0.204 / 2.126 / 5.704 | 0.992 / 2.170 / 6.006 | 1.012 / 2.539 / 4.493 | 0.002 / 0.307 / 0.725 | 0.026 / 0.077 / 0.174 | 0.060 / 0.132 / 0.167 |
| 80 | 14388 | 0.231 / 2.409 / 9.556 | 0.998 / 2.488 / 9.116 | 1.017 / 2.643 / 4.788 | 0.004 / 0.345 / 0.695 | 0.028 / 0.098 / 0.228 | 0.063 / 0.132 / 0.164 |
| 90 | 12936 | 0.239 / 2.409 / 5.938 | 1.002 / 2.322 / 5.665 | 1.053 / 2.989 / 4.754 | 0.011 / 0.398 / 0.746 | 0.032 / 0.119 / 0.267 | 0.071 / 0.150 / 0.181 |
| 95 | 13482 | 0.228 / 2.067 / 6.691 | 1.007 / 2.044 / 6.383 | 1.070 / 3.033 / 4.593 | 0.014 / 0.411 / 0.724 | 0.034 / 0.136 / 0.288 | 0.075 / 0.155 / 0.186 |
| all | 207348 | 0.205 / 1.948 / 6.399 | 0.999 / 2.157 / 6.307 | 0.994 / 2.993 / 5.499 | -0.001 / 0.428 / 0.981 | 0.024 / 0.076 / 0.213 | 0.057 / 0.136 / 0.208 |

- The median is flat across load for every measure: D-S 0.98–1.09, N-P 0.95–1.07.
- The tail is not. The 99th percentile of D-S is above 2 from 40% load upward, and that of N-P is 2.3–5.1 at every load, highest at 5–10%.
- The extremes are large (D-S up to 143.5, N-P up to 82.4, both on d02); by node and for every level: `tables/x21_levels.csv`.

### 5.3 Blind share and share at or above the level

Blind: among the rows with `ok` true, the share in which the measure is not valid.

| load | D-S blind | N-P blind | N-L blind | N-O blind | D-S ≥ 2 | N-P ≥ 2 | N-PA ≥ 0.4 | N-L ≥ 0.2 | N-O ≥ 0.2 |
|---|---|---|---|---|---|---|---|---|---|
| idle | 100.0% | 100.0% | 100.0% | 100.0% | – | – | – | – | – |
| 5 | 32.2% | 0.9% | 99.0% | 100.0% | 0.79% | 10.80% | 4.95% | 4.79% | 0.00% |
| 10 | 14.5% | 0.1% | 21.8% | 100.0% | 0.97% | 7.42% | 2.85% | 0.01% | – |
| 20 | 12.4% | 15.2% | 3.3% | 64.3% | 0.75% | 3.96% | 1.60% | 0.03% | 0.00% |
| 30 | 8.1% | 0.0% | 0.6% | 3.6% | 0.65% | 2.45% | 0.81% | 0.07% | 0.01% |
| 40 | 6.8% | 0.0% | 0.4% | 1.7% | 1.15% | 1.80% | 0.49% | 0.00% | 0.01% |
| 50 | 7.8% | 0.0% | 0.2% | 1.1% | 1.59% | 1.81% | 0.36% | 0.13% | 0.58% |
| 60 | 6.5% | 0.0% | 0.2% | 1.7% | 1.04% | 2.09% | 0.43% | 0.00% | 0.00% |
| 70 | 6.2% | 0.0% | 0.3% | 1.9% | 1.21% | 2.70% | 0.51% | 0.04% | 0.01% |
| 80 | 4.1% | 0.0% | 0.3% | 1.6% | 1.56% | 3.08% | 0.67% | 0.20% | 0.00% |
| 90 | 2.3% | 0.0% | 0.3% | 1.5% | 1.39% | 4.22% | 0.97% | 0.29% | 0.02% |
| 95 | 3.3% | 0.0% | 0.4% | 1.7% | 1.05% | 5.05% | 1.06% | 0.41% | 0.06% |
| all | 9.6% | 1.9% | 9.5% | 20.1% | 1.17% | 3.70% | 1.15% | 0.12% | 0.11% |

- **Idle intervals are blind for every measure** (1,416 rows).
- D-S is blind in 9.6% of all rows, and d01 alone in 46.2% (d02 5.5%, d03 0.9%, d04 1.2%, d05 2.4%, d06 1.6%).
- N-P is blind in 1.9%; apart from the idle rows, nearly all of that is at 20% load (15.2%).
- N-L is blind in 99% of the rows at 5% load and 22% at 10%; N-O is blind up to 20% load and in 20.1% of all rows.
- One N-P, N-S and N-O value lies at a slot whose row has `ok` false (d01). 20 link rows of d01 span less than 5 s or more than 15 s; none on the other nodes.

### 5.4 Trade-off

Judged-day onsets per node-day against the detection times of the class's four episodes, for the plan's grid: `tables/x21_tradeoff_confirm_dedicated.csv`. The rows nearest the rule's bar:

| rule | judged-day onsets | per node-day | detection times (s) |
|---|---|---|---|
| D-S at 2, m = 2 (the rule) | 369 | 17.0 | 21.3, 16.1, 21.8, 19.9 |
| D-S at 4, m = 2 | 52 | 2.40 | 21.3, 26.1, 21.8, 19.9 |
| D-S at 4, m = 3 | 3 | 0.14 | 31.3, 36.1, 31.8, 29.9 |
| N-P at 2, m = 2 (the rule) | 614 | 26.1 | 8.2, 16.0, 12.7, 16.9 |
| N-P at 4, m = 2 | 14 | 0.60 | 18.2, 16.0, 22.7, 26.9 |
| N-PA at 0.4 ms, m = 2 | 106 | 4.50 | 18.2, 16.0, 12.7, 16.9 |
| N-PA at 0.8 ms, m = 2 | 3 | 0.13 | 18.2, 26.0, 32.7, 26.9 |
| N-L at 0.2%, m = 2 (the rule) | 8 | 0.37 | 18.2, 26.0, 22.7, 16.9 |
| N-L at 0.2%, m = 3 | 2 | 0.09 | 28.2, 36.0, 32.7, 26.9 |
| N-L at 0.3%, m = 2 | 0 | 0 | 48.2, 96.0, 22.7, 46.9 |
| N-O at 0.3%, m = 2 | 4 | 0.21 | 18.2, 16.0, 22.7, 16.9 |
| N-O at 0.4%, m = 2 | 0 | 0 | 18.2, 26.0, 22.7, 26.9 |

- No cell of the D-S, D-A, N-P or N-PA grid has both at most 3 onsets and all four episodes within 30 s. The nearest are D-S at 4 with m = 3 (3 onsets; 29.9–36.1 s) and N-PA at 0.8 ms with m = 2 (3 onsets; 18.2–32.7 s).
- N-O at 0.4% with m = 2 has no onset and detects all four within 26.9 s. This is a cell of the grid read after the fact, not the plan's rule; it decides nothing.

## 6. What the registered minimums change

The same rules with the frozen design's minimums (10 I/Os; any pair with a finite `rtt_ms`; one segment); judged days, last-but-two column of §5.1.

- **Detection:** unchanged in all eight `net` and `ddelay` episodes, for every rule.
- **Disk:** D-S has 1,002 onsets instead of 369 and D-A 1,824 instead of 643. 959 of D-S's 1,002 are on d01, and 626 begin in an interval with fewer than 1,000 I/Os. The exposure rises from 21.69 to 23.85 node-days.
- **Round trip:** 616 against 614 (N-P) and 107 against 106 (N-PA). The minimum of 100 segments removes almost nothing.
- **Loss:** the same 8 (N-L) and 22 (N-O) onsets; the exposure rises to 24.00 node-days.
- So the plan's minimum matters for the disk reading on d01 and nowhere else.

## 7. The kill-test archive (beside; does not decide)

Quiet: at most 1 onset in an arm's 12 judged node-days. Sizes and times of its five episodes per arm: `tables/x21_matrix.csv`, `x21_detection.csv`.

| arm | class | speed | size | quiet (judged days 4–7) | outcome |
|---|---|---|---|---|---|
| dedicated | disk delay | D-S: not met, 172.8 s (D-S reads 2.03 over minutes 2–5, on a D\* of 0.66 ms). D-A: met, 22.8 s | met: D-T +0.649 ms | D-S 256 onsets, D-A 785 | **not met** |
| dedicated | network delay | N-P: met, 15.0, 11.1, 6.8, 13.6 s | met: N-PA +1.018, +0.987, +0.986, +1.029 ms | N-P 125 onsets, N-PA 25 | **not met** |
| dedicated | network loss | N-L: met, 25.0, 21.1, 16.8, 23.6 s | met: +0.279, +0.278, +0.297, +0.282 points | N-L **0 onsets** in 10.44 node-days; N-O 10 | **met** |
| shared | disk delay | D-S: met, 6.2 s (16.2 s restarted) | met: D-T +0.711 ms | D-S 1,606 onsets, D-A 2,282 | **not met** |
| shared | network delay | N-P: not met, 243.9, 215.0, 178.3 s, none. N-PA: met, 13.9, 25.0, 18.3, 2.8 s | not met: N-PA +1.196, +0.755, +1.318, +0.654 ms | N-P 2,544 onsets, N-PA 5,734 | **not met** |
| shared | network loss | N-L: met, 23.9, 25.0, 8.3, 12.8 s | not met: +0.283, +0.262, +0.295, +0.242 points (episode 13 below 0.25) | N-L 2,162 onsets, N-O 6,122 | **not met** |

| rule | d01 | d02 | d03 | judged: onsets | node-days | per node-day | set aside: onsets / node-days | registered minimums: onsets / node-days | reference: onsets / node-days |
|---|---|---|---|---|---|---|---|---|---|
| D-S at 2 | 154 | 58 | 44 | **256** | 11.42 | 22.41 | 222 / 9.71 | 443 / 11.92 | 190 / 5.47 |
| D-A at 0.4 ms | 530 | 167 | 88 | **785** | 11.42 | 68.73 | 670 / 9.71 | 1074 / 11.92 | 340 / 5.47 |
| N-P at 2 | 50 | 24 | 51 | **125** | 11.79 | 10.60 | 109 / 10.06 | 126 / 11.99 | 33 / 5.90 |
| N-PA at 0.4 ms | 10 | 1 | 14 | **25** | 11.79 | 2.12 | 23 / 10.06 | 25 / 11.99 | 12 / 5.90 |
| N-S at 2 | 13 | 34 | 82 | **129** | 11.80 | 10.93 | 107 / 10.06 | 129 / 12.00 | 74 / 5.90 |
| N-SA at 0.4 ms | 1 | 8 | 31 | **40** | 11.80 | 3.39 | 38 / 10.06 | 40 / 12.00 | 17 / 5.90 |
| N-L at 0.2% | 0 | 0 | 0 | **0** | 10.44 | 0.00 | 0 / 8.92 | 0 / 12.00 | 4 / 5.26 |
| N-O at 0.2% | 5 | 3 | 2 | **10** | 9.16 | 1.09 | 6 / 7.92 | 13 / 12.00 | 4 / 4.59 |

| rule | n01 | n02 | n03 | judged: onsets | node-days | per node-day | set aside: onsets / node-days | registered minimums: onsets / node-days | reference: onsets / node-days |
|---|---|---|---|---|---|---|---|---|---|
| D-S at 2 | 812 | 433 | 361 | **1606** | 11.42 | 140.64 | 1338 / 9.73 | 1928 / 11.92 | 387 / 5.42 |
| D-A at 0.4 ms | 868 | 282 | 1132 | **2282** | 11.42 | 199.83 | 1933 / 9.73 | 2696 / 11.92 | 759 / 5.42 |
| N-P at 2 | 1097 | 699 | 748 | **2544** | 11.80 | 215.59 | 2117 / 10.10 | 2554 / 12.00 | 650 / 5.90 |
| N-PA at 0.4 ms | 2170 | 1771 | 1793 | **5734** | 11.80 | 485.93 | 4926 / 10.10 | 5769 / 12.00 | 1732 / 5.90 |
| N-S at 2 | 1031 | 685 | 672 | **2388** | 11.80 | 202.33 | 1985 / 10.10 | 2398 / 12.00 | 543 / 5.90 |
| N-SA at 0.4 ms | 2069 | 1807 | 1674 | **5550** | 11.80 | 470.23 | 4803 / 10.10 | 5588 / 12.00 | 1630 / 5.90 |
| N-L at 0.2% | 741 | 644 | 777 | **2162** | 10.68 | 202.34 | 1785 / 9.19 | 2598 / 12.00 | 378 / 5.33 |
| N-O at 0.2% | 2190 | 1851 | 2081 | **6122** | 9.36 | 653.77 | 5300 / 8.11 | 8303 / 12.00 | 2137 / 4.75 |

- **Dedicated arm.** The network episodes read as on the confirmatory archive. N-L is met by all three conditions, with no onset on the judged days. The disks are slower here (D\* 0.61–0.97 ms), so a delay of 0.65 ms is a slowdown of about 2, right at the level; the added-time form detects it in 22.8 s.
- **Shared arm.** Nothing is quiet. The round trip's reference is 1.0–1.4 ms, and its healthy 99th percentile is 5.0 times that; a delay of 1 ms is not a slowdown of 2. On episode 8 (30% load) N-O has no valid interval in fault minutes 2–5.
- Blind share on the judged days, all load levels: D-S 4.8% on both arms; N-P 1.7%; N-L 13.0% (dedicated) and 11.0% (shared); N-O 23.7% and 22.0%.

## 8. Expectations E1 to E13

| | expectation | held? | numbers |
|---|---|---|---|
| E1 | D-T rises by 0.80–1.05 ms in all four `ddelay` episodes | **held** | 0.845, 0.826, 0.853, 0.882 |
| E2 | D-S and D-A detect all four within 30 s; D-S at least 3 in the first full interval | **held** | 16.1–21.8 s for both; first full interval 5.92, 5.75, 6.06, 5.86 |
| E3 | D-S: more than 3 onsets on d01 and at most 3 on d02–d06; with 10 I/Os more onsets than with 1,000, most of them idle | **not held** | d01 329 (as expected); d02–d06 40, not at most 3. With 10 I/Os 1,002 against 369 (as expected), but 1 of them idle, not most |
| E4 | N-PA and N-SA rise by 0.90–1.10 ms in all four `net` episodes | **held** | N-PA 1.048, 1.013, 1.045, 0.980; N-SA 1.002, 0.958, 0.995, 0.969 |
| E5 | N-P and N-S detect all four within 30 s | **held** | N-P 8.2, 16.0, 12.7, 16.9; N-S 18.2, 16.0, 12.7, 16.9 |
| E6 | no other node has an onset of N-P or N-S during the four `net` faults | **not held** | episode 1: d06; 5: d03, d04, d05; 11: d03, d04, d05; 14: d01, d03, d04, d06 |
| E7 | no prediction (network delay, quiet) | – | N-P 614 onsets, N-PA 106 |
| E8 | N-L rises by 0.30–0.55 points; N-O by 0.45–0.60 | **not held** (one part) | N-L 0.278, 0.293, 0.297, 0.291: all just below 0.30. N-O 0.467–0.498: held |
| E9 | N-L and N-O detect all four within 30 s | **held** | N-L 16.9–26.0 s; N-O 12.7–18.2 s |
| E10 | N-L has more than 3 onsets, more than half in intervals flagged `transient` | **not held** | 8 onsets (as expected); none completes in a transient interval (1 run holds one); 5 are in repair runs |
| E11 | controls: no primary rule on the faulted node in the CPU and `disk` episodes; D-S below 1.5 in the `disk` episodes; no cross-firing between `ddelay` and `net` | **not held** | N-P fires in episodes 4, 8, 9, 10, 17, 18 and D-S in 6 (d01). D-S in the `disk` episodes: means 0.98–1.01, but single intervals 1.55 and 1.97. N-S fires in `ddelay` episode 16; D-S in `net` episode 1 (d01). N-L fires in no control |
| E12 | at 50% load and above every judged measure is valid in at least 95% of the intervals; idle, D-S and N-L in fewer than half | **not held** (one part) | D-S 91.4–97.7% (below 95% at 50, 55, 60, 63, 70 and 81%; d01 alone 49.7% at 55%). N-P at least 99.97%, N-L 99.6–100%. Idle: 0% for all three, as expected |
| E13 | kill test, dedicated: `net` meets speed and size for N-P and N-L; D-S below 2 in `ddelay` and D-A detects it | **not held** (one part) | N-P and N-L: met. D-A detects (22.8 s). D-S does not stay below 2: mean 2.03, largest interval 5.65 |
| E13 | kill test, shared: N-P below 2 in at least three of four `net` episodes while N-PA detects all four; D-S detects `ddelay` | **not held as read**; held by the mean | every-interval reading (§12 point 20): N-P's largest interval is 2.64, 2.27, 6.19, 3.20, so 0 of 4. By the mean over minutes 2–5 (1.79, 1.66, 2.35, 1.64): 3 of 4. N-PA detects all four (2.8–25.0 s); D-S detects (6.2 s) |

For E11 and E13 the two readings of "stays below" differ, as the table shows; §12 point 20 fixed the every-interval reading before the run.

## 9. Where the plan left a choice

All 27 readings of plan §12 were used as written. Those that touch a number above:

- Point 6: the link measures take no `ok`. One value on d01 is affected.
- Point 13: the order of the outcomes. No class reaches (b), (c) or (d).
- Point 14: "set aside" re-runs the rule with the flagged intervals invalid (the column of §5.1).
- Point 20: "stays below" is read on every interval (E11, E13).
- PLAN-19-20 §12 point 3: a detecting run may hold baseline intervals; marked with * in the tables (episode 1 for N-P).

Choices made in the script that the plan does not name: the naming table also shows the detection time of each rule that fired; a fault-day onset is marked "inside a fault" if it lies in the fault of any episode on any node; the trade-off table pairs each rule with the episodes of its own class.

## 10. What the data did not allow

- **Why the healthy days are loud.** The tables give the level by load and the flags, not the cause. Whether N-P's excursions are the smoothed round trip of a connection that has just resumed, and what d04's disk did on 23 October, need the raw records or cannot be known.
- **The interval length.** The tables are 10-s. Whether a 1-s window detects faster, and with how many more onsets, is EXPLORE-22.
- **What the retransmissions are** (tail-loss probes against real loss) and the round trip per connection: EXPLORE-22.
- **A size near the level.** One size per fault was injected: about 5.8 times the disk's commissioning time and about 5.5 times the round trip. On the kill test's slower disks the same delay is a slowdown of 2 and D-S misses the speed condition there.
- **The probes.** A passive reading that fails says the probe is needed, not that the probe works.
- **Idle and low-load nodes.** Every measure is blind when idle; the loss readings are blind up to 10–20% load.

## 11. For session 2 (at the author's word)

- One raw record per archive holds what plan §8 item 1 names (plan §10 item 9): `tcp`, the nine `tcpx` counters, and every 10 s the `ss` list. `retrans` is absent from a socket that has not retransmitted.
- The reference constants D\* and R\* are in `sigphi/tests/out/explore-21/refs-*.json` and `tables/x21_reference.csv`.
- Nothing blocks session 2.
