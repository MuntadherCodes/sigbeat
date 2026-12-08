# EXPLORE-22: slowed resources read passively, on the raw 1-s records (exploratory; decides nothing)

**8 December 2026 (UTC), session 2 of the slowdown sessions.** Plan: `PLAN-21-22.md` §8, with the author's note 1 (§13, committed `dcfc8b8`). Script: `sigphi/tests/x22_slowdown_raw.py`, committed before its first full run (`ae75f3b`); one line changed after it (§2). Tables: `tables/x22_*`. Full outputs: `sigphi/tests/out/explore-22/` (git-ignored). The readings taken are in `LOG.md`, 8 December, "x22_slowdown_raw.py committed".

Exploratory. **It changes no outcome of the plan's §5:** on the confirmatory archive disk delay, network delay and network loss stay "not met" (EXPLORE-21). Hindsight on known faults.

**Which interval length each measure would need.**

- **D-S (disk):** none makes it quiet. A shorter window is faster (1 s: 0.9–1.8 s) and louder (2,054 judged-day onsets against 369 at 10 s).
- **N-L (loss):** 10 s is the shortest window near quiet (8 onsets). At 5 s it has 20, at 1 s 617.
- **The round trip:** the archives sample the connections every 10 s only. Read as the smallest `rtt` per pair in place of the mean, the 10-s form has no judged-day onset and detects in 12.7–18.2 s (§5).

## 1. What the session found, in short

| item | result |
|---|---|
| Replication (§8 item 2) | passed on all three arms, on the reference days before the commit and on every day built after it |
| Finer windows, D-S | 1 s: 0.9–1.8 s; 2 s: 3.3–4.1 s; 5 s: 6.1–9.9 s; 10 s: 16.1–21.8 s. Judged-day onsets 2,054, 969, 482, 369 |
| Finer windows, N-L | 1 s: 1.7–2.2 s; 2 s: 2.9–4.7 s; 5 s: 7.7–13.2 s; 10 s: 16.9–26.0 s. Judged-day onsets 617, 188, 20, 8 |
| What the retransmissions are | on the judged days 99.5% of the retransmitted segments are tail-loss probes; in the `net` faults 25–32% |
| N-F (retransmissions without probes and SYN) | **0 onsets on the judged days**; rises by 0.216–0.238 points in the `net` faults; detects after 28.2, 116.0, 22.7, 26.9 s |
| Round trip, smallest `rtt` per pair | **0 onsets on the judged days** for N-P at 2 and N-PA at 0.4 ms; detects after 18.2, 16.0, 12.7, 16.9 s; rise 1.011–1.017 ms; fires in no control and on no other node |
| E14, E15, E16 | all three held |
| a. Were the onsets real? | disk onsets: local reads rise by a median of 1.5; network-delay onsets: no rise |
| b. `minrtt` | rises by 0.9 ms only 268–303 s into the fault; no use within 30 s |
| c. N-P at 5–10% load | one of a pair's two connections carries a few segments and a stale, small `rtt`; the other carries the traffic and its `rtt` swings; the mean follows the swing |
| d. Repair runs | fast retransmissions appear (0.028% of segments against 0.00004%) on top of more probes; outgoing bytes are 1.2 times the usual |
| e. d04 on 23 October | 20 short bursts of slow writes (2.4–10.4 ms per write) on `dm-0`, `loop0` and `vda` alike; reads 0.23–0.53 ms |

## 2. Deviations and disclosures

- **One line of the script was changed after its first full run.** The column `NO_pct` of the per-onset table of addition d was 100 times too large (a percentage multiplied by 100 twice). The stage was run again on all three arms: every other file is byte for byte the same, and that column is the old one ÷ 100. No other number changed.
- **Before the script was committed,** on the reference days only: the builder, the replication, and dry runs of every stage with the reference days standing in for the judged days and the episodes moved five days back. The dry runs showed reference-day numbers of every stage, the additions included.
- **Not built:** days 2–3 of the confirmatory archive. The per-connection forms are given on the judged and the reference days.
- **Scope taken:** additions a, c, d and e on the confirmatory archive; b on both.
- **Tables built from the raw records** stay under `sigphi/tests/out/explore-22/`: the 1-s tables, the connection rows of addition c, and d04's 1-s rows. Summary tables and lists of onsets are committed.
- Run time and peak memory, single-threaded, limit 10 GB: builder 17–90 s and 0.4–0.9 GB per node and part; replication on all days 42 s and 2.9 GB (confirmatory), 13–15 s and 1.3 GB (kill test); stages on the confirmatory archive 30–219 s and 0.8–3.5 GB; on the kill test 15–115 s and 1.3–1.6 GB.

## 3. Replication (§8 item 2)

Passed on all three arms, on every day built (`replication-*.json`).

- Every interval-table row has its pair of boundary records, with the same `t0` and `t1`.
- `d_dm_reads`, `d_dm_writes`, `d_dm_rms`, `d_dm_wms`, `d_tcp_retrans` and `d_tcp_outsegs` equal the differences of the boundary records on every row. The 1-s differences summed over an interval's seconds equal them too.
- The link rows rebuilt from the socket lists equal the link tables: `rtt_ms`, `d_retrans` and `d_segs` on every (target, `g`), with no row on one side only.
- The 10-s windows rebuilt from the raw records give session 1's detection times and judged-day onsets exactly (D-S 369, N-L 8; kill test 256 and 0, 1,606 and 2,162).

## 4. Finer windows (§8 item 3)

The level in 2 consecutive windows; minimums 100 × w I/Os and 500 × w segments. \* a run that holds a baseline window.

**D-S at 2, the four `ddelay` episodes and the judged days 7–10:**

| window | detection (s), episodes 2, 7, 12, 16 | judged-day onsets | per node-day | node-days | blind share | set aside | by node |
|---|---|---|---|---|---|---|---|
| 1 s | 1.3, 1.1, 1.8, 0.9* | 2054 | 95.78 | 21.45 | 10.6% | 1711 | d01 1484, d02 61, d03 8, d04 362, d05 132, d06 7 |
| 2 s | 3.3, 4.1, 3.8, 3.9 | 969 | 45.12 | 21.48 | 10.5% | 787 | d01 747, d02 28, d03 4, d04 149, d05 38, d06 3 |
| 5 s | 6.3, 6.1, 6.8, 9.9 | 482 | 22.29 | 21.62 | 9.9% | 390 | d01 413, d02 5, d03 0, d04 56, d05 8, d06 0 |
| 10 s | 21.3, 16.1, 21.8, 19.9 | 369 | 17.02 | 21.69 | 9.6% | 308 | d01 329, d02 1, d03 0, d04 35, d05 4, d06 0 |

**N-L at 0.2%, the four `net` episodes and the judged days:**

| window | detection (s), episodes 1, 5, 11, 14 | judged-day onsets | per node-day | node-days | blind share | set aside | by node |
|---|---|---|---|---|---|---|---|
| 1 s | 2.2, 2.0, 1.7, 1.9 | 617 | 28.74 | 21.47 | 10.5% | 85 | d01 124, d02 100, d03 100, d04 102, d05 96, d06 95 |
| 2 s | 4.2, 4.0, 4.7, 2.9 | 188 | 8.74 | 21.51 | 10.4% | 24 | d01 39, d02 30, d03 31, d04 28, d05 33, d06 27 |
| 5 s | 13.2, 11.0, 7.7, 11.9 | 20 | 0.92 | 21.65 | 9.8% | 6 | d01 3, d02 3, d03 4, d04 6, d05 2, d06 2 |
| 10 s | 18.2, 26.0, 22.7, 16.9 | 8 | 0.37 | 21.73 | 9.5% | 3 | d01 3, d02 1, d03 1, d04 2, d05 1, d06 0 |

- The size reads the same at every window length: D-S 5.8–6.0, N-L 0.31–0.33%.
- **D-S.** Episode 16's 0.9 s uses one baseline window; restarted at the onset it is 1.9 s. The shorter the window, the more onsets on every node: d04 goes from 35 to 362 and d05 from 4 to 132.
- **N-L.** At 1 s, 467 of the 617 onsets complete in an interval flagged `transient` and 394 lie at 76–95% load. Set aside, 85 are left. At 1 s N-L is at or above 0.2% in 84–90% of the fault's windows, against 99–100% at 10 s.
- In other episodes D-S fires only on d01 at 10 s (episodes 1 and 6); at 1 s also on d04 (`disk`, episode 13) and d02 (`net`, episode 14). N-L fires in no other episode at any window.

## 5. What the retransmissions are, and N-F (§8 item 4)

Judged days, the six nodes pooled; each kind as a share of the segments sent, in %.

| load level or flag | intervals | N-L (%) | tail-loss probes (% of segments) | fast retransmissions | in slow start | timeouts | SYN | probes ÷ retransmitted | N-F (%) | outgoing MB/s, median |
|---|---|---|---|---|---|---|---|---|---|---|
| 5 | 146 | 0.0665 | 0.0440 | 0.0235 | 0.0000 | 0.00000 | 0.00000 | 0.661 | 0.0226 | 0.27 |
| 10 | 9100 | 0.0082 | 0.0081 | 0.0001 | 0.0000 | 0.00000 | 0.00000 | 0.987 | 0.0001 | 0.21 |
| 20 | 15295 | 0.0134 | 0.0133 | 0.0000 | 0.0000 | 0.00008 | 0.00000 | 0.991 | 0.0001 | 0.38 |
| 30 | 12862 | 0.0195 | 0.0194 | 0.0001 | 0.0000 | 0.00010 | 0.00000 | 0.992 | 0.0002 | 0.58 |
| 40 | 24343 | 0.0220 | 0.0219 | 0.0000 | 0.0000 | 0.00005 | 0.00000 | 0.997 | 0.0001 | 0.78 |
| 50 | 28127 | 0.0253 | 0.0248 | 0.0005 | 0.0000 | 0.00007 | 0.00000 | 0.982 | 0.0005 | 0.99 |
| 60 | 12881 | 0.0256 | 0.0256 | 0.0000 | 0.0000 | 0.00000 | 0.00000 | 1.000 | 0.0000 | 1.16 |
| 70 | 15744 | 0.0274 | 0.0273 | 0.0000 | 0.0000 | 0.00003 | 0.00000 | 0.998 | 0.0001 | 1.35 |
| 80 | 14347 | 0.0295 | 0.0294 | 0.0000 | 0.0000 | 0.00002 | 0.00000 | 0.999 | 0.0000 | 1.55 |
| 90 | 12901 | 0.0332 | 0.0331 | 0.0000 | 0.0000 | 0.00003 | 0.00000 | 0.999 | 0.0000 | 1.68 |
| 95 | 13428 | 0.0357 | 0.0356 | 0.0000 | 0.0000 | 0.00003 | 0.00000 | 0.999 | 0.0000 | 1.79 |
| all | 187717 | 0.0271 | 0.0270 | 0.0001 | 0.0000 | 0.00004 | 0.00000 | 0.995 | 0.0001 | 1.00 |
| in_repair | 480 | 0.1054 | 0.0846 | 0.0275 | 0.0000 | 0.00000 | 0.00000 | 0.802 | 0.0208 | 1.20 |
| not in_repair, level 50 | 27653 | 0.0239 | 0.0238 | 0.0000 | 0.0000 | 0.00007 | 0.00000 | 0.996 | 0.0001 | 0.99 |
| transient | 28051 | 0.0303 | 0.0301 | 0.0003 | 0.0000 | 0.00002 | 0.00000 | 0.993 | 0.0002 | 0.95 |
| neither flag | 159342 | 0.0264 | 0.0264 | 0.0000 | 0.0000 | 0.00004 | 0.00000 | 0.997 | 0.0001 | 1.00 |

- The load levels not shown (25 to 85%, eleven rows) read alike: probes ÷ retransmitted 0.966–1.000. All rows: `tables/x22_kinds_levels.csv`.
- **On a healthy day nearly every retransmitted segment is a tail-loss probe.** The share N-L therefore measures how often a connection falls silent with data unacknowledged, which grows with load (0.008% at 10% load to 0.036% at 95%). It is not loss.
- Timeouts and SYN retransmissions are next to nothing; retransmissions in slow start are zero.

**In the four `net` episodes** (baseline → fault minutes 2–5):

| ep | node | load | N-L baseline → fault (%) | probes | fast | timeouts | probes ÷ retransmitted | N-F baseline → fault | N-F rise | N-L detects (s) | N-F detects (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | d01 | 60% | 0.050 → 0.327 | 0.050 → 0.106 | 0.000 → 0.233 | 0.0022 | 1.00 → 0.32 | 0.0000 → 0.221 | 0.221 | 18.2 | 28.2 |
| 5 | d02 | 60% | 0.026 → 0.319 | 0.026 → 0.103 | 0.000 → 0.222 | 0.0007 | 1.00 → 0.32 | 0.0001 → 0.216 | 0.216 | 26.0 | 116.0 |
| 11 | d01 | 85% | 0.028 → 0.326 | 0.028 → 0.097 | 0.000 → 0.241 | 0.0009 | 1.00 → 0.30 | 0.0001 → 0.229 | 0.229 | 22.7 | 22.7 |
| 14 | d02 | 85% | 0.026 → 0.316 | 0.026 → 0.079 | 0.000 → 0.248 | 0.0014 | 0.99 → 0.25 | 0.0002 → 0.238 | 0.237 | 16.9 | 26.9 |

- Under real loss the fast retransmissions carry the signal: 0.22–0.25% of the segments, from zero. The probes rise too (0.08–0.11%).
- **N-F** removes the probes. Its baseline is zero, it rises by 0.216–0.238 points, and it has **no onset on the judged days or the reference days** (N-L: 8 and 2).
- At the level 0.2% N-F sits just above the level, so it is slow: 28.2, 116.0, 22.7 and 26.9 s. Three of four are within 30 s. A level of 0.2% is too near its size of 0.22; no other level was planned, and none was run.
- In the four `ddelay` episodes N-F stays at zero.

## 6. The round trip per connection (§8 item 5, with addition b)

For each pair, the smallest `rtt` among its connections that sent a segment, in place of their mean. References rebuilt the same way: 30 of 30 pairs, 0.097–0.192 ms (the mean form: 0.142–0.510). Session 1's fault-day and healthy-day code was run on it unchanged.

**The four `net` episodes:**

| ep | node | load | N-PA baseline → first full → mean (ms) | N-PA rise | N-P mean | N-P detects (s) | N-PA detects | N-SA rise | N-S detects | N-SA detects |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | d01 | 60% | 0.003 → 0.922 → 1.019 | 1.016 | 6.99 | 18.2 | 18.2 | 1.006 | 18.2 | 18.2 |
| 5 | d02 | 60% | -0.003 → 0.695 → 1.009 | 1.011 | 7.23 | 16.0 | 26.0 | 1.007 | 16.0 | 26.0 |
| 11 | d01 | 85% | -0.004 → 0.760 → 1.012 | 1.016 | 6.95 | 12.7 | 22.7 | 1.009 | 12.7 | 22.7 |
| 14 | d02 | 85% | -0.002 → 0.784 → 1.015 | 1.017 | 7.30 | 16.9 | 16.9 | 1.008 | 16.9 | 16.9 |

**All 22 episodes** (`tables/x22_min_fault_matrix.csv`, `x22_min_fault_naming.csv`):

- In the 18 other episodes N-P's mean over fault minutes 2–5 is 0.97–1.09 and its largest single interval 1.29. N-PA's largest is 0.044 ms.
- **No rule of this form fires in any control, and none fires on a node that is not faulted,** in any of the 22 episodes. With the mean, N-P fired on the faulted node in six CPU and `disk` episodes and on other nodes in all four `net` episodes (EXPLORE-21 §4.3).

**The judged days, by load level** (six nodes pooled):

| load | smallest rtt: N-P median / p99 / p99.9 / max | N-PA p99 / max (ms) | blind | mean rtt (session 1): N-P median / p99 / p99.9 / max | N-PA p99 / max |
|---|---|---|---|---|---|
| 5 | 1.124 / 1.287 / 1.372 / 1.644 | 0.044 / 0.088 | 0.9% | 1.035 / 5.119 / 8.738 / 13.3 | 0.854 / 2.51 |
| 10 | 1.071 / 1.250 / 1.357 / 1.456 | 0.038 / 0.077 | 0.1% | 0.990 / 3.928 / 6.981 / 10.8 | 0.660 / 2.19 |
| 20 | 1.028 / 1.213 / 1.333 / 1.596 | 0.031 / 0.090 | 15.2% | 0.947 / 3.133 / 5.647 / 12.2 | 0.506 / 2.91 |
| 30 | 1.010 / 1.205 / 1.314 / 1.435 | 0.030 / 0.062 | 0.0% | 0.951 / 2.507 / 4.625 / 8.4 | 0.365 / 1.66 |
| 40 | 1.000 / 1.220 / 1.357 / 1.650 | 0.031 / 0.081 | 0.0% | 0.960 / 2.296 / 3.997 / 9.1 | 0.295 / 2.10 |
| 50 | 0.990 / 1.177 / 1.330 / 1.459 | 0.026 / 0.071 | 0.0% | 0.968 / 2.313 / 3.780 / 6.7 | 0.291 / 1.28 |
| 60 | 0.991 / 1.207 / 1.330 / 1.490 | 0.031 / 0.071 | 0.0% | 0.991 / 2.411 / 3.577 / 5.0 | 0.289 / 0.87 |
| 70 | 0.993 / 1.254 / 1.389 / 1.550 | 0.036 / 0.080 | 0.0% | 1.012 / 2.539 / 4.493 / 6.8 | 0.307 / 1.66 |
| 80 | 0.988 / 1.232 / 1.386 / 1.640 | 0.034 / 0.085 | 0.0% | 1.017 / 2.643 / 4.788 / 9.1 | 0.345 / 1.89 |
| 90 | 0.993 / 1.244 / 1.382 / 1.686 | 0.036 / 0.116 | 0.0% | 1.053 / 2.989 / 4.754 / 8.2 | 0.398 / 1.49 |
| 95 | 0.993 / 1.228 / 1.360 / 1.600 | 0.034 / 0.076 | 0.0% | 1.070 / 3.033 / 4.593 / 7.4 | 0.411 / 1.35 |
| all | 1.006 / 1.250 / 1.380 / 2.059 | 0.038 / 0.179 | 1.9% | 0.994 / 2.993 / 5.499 / 82.4 | 0.428 / 15.55 |

- **No onset on the judged days:** N-P at 2, N-PA at 0.4 ms, N-S at 2 and N-SA at 0.4 ms each have 0 in 23.54 node-days, with the plan's minimums and with the registered ones. On the reference days: 0, and with the registered minimums 1 (N-P) and 5 (N-S), all on d03.
- The largest value on the judged days is 2.06 (one interval on d02); the 99.9th percentile is 1.38. Over the whole grid: N-P at 1.5 with m = 2 has 4 onsets; every other cell from 2 upward has none with m = 2.
- The blind share is the same as the mean's (1.9%; idle intervals blind; 15.2% at 20% load).
- **Read against the plan's three conditions, this form would meet all of them:** within 30 s in all four episodes, a rise of 1.011–1.017 ms, no onset. It is not a rule of the plan, it was read after the mean failed, and it changes no outcome. It is a result to test on new data.

**Addition b: the smallest `minrtt` per pair,** as an added time against its own reference (0.058–0.108 ms):

| ep | node | rise over minutes 2–5 (ms), peers' view | largest in the fault | s until risen by 0.5 ms | own view: rise | own view: s until risen |
|---|---|---|---|---|---|---|
| 1 | d01 | 0.160 | 0.899 | 268 | 0.044 | 298 |
| 5 | d02 | 0.044 | 0.912 | 296 | 0.041 | 296 |
| 11 | d01 | 0.003 | 0.899 | 303 | 0.002 | 303 |
| 14 | d02 | 0.043 | 0.913 | 297 | 0.042 | 297 |

- `minrtt` is the kernel's smallest round trip over a window of minutes. It stays at its old value for about five minutes and then steps to 0.9 ms. Over fault minutes 2–5 it has risen by 0.003–0.160 ms.
- In the 18 other episodes it moves by −0.003 to +0.007 ms. It has no onset on the judged days at any level of the grid. It is quiet and of no use within 30 s.

## 7. The five additions of the author's note 1

### a. Were the judged-day onsets real?

*It shows whether the node's own latency rose during an onset; it does not show whether a disk or a network path was slow for a reason outside the node's own work.*

Ratio of the mean latency over the onset's intervals to the same over the 60 slots before it. Each cell: onsets with a ratio, then the median ratio, the share at or above 1.2, the share at or above 2. "random": 1,000 intervals per node outside every onset.

| rule | node | onsets | local reads (n: median, ≥ 1.2, ≥ 2) | coordinator reads | coordinator writes |
|---|---|---|---|---|---|
| D-S | all | 369 | 368: 1.53, 73%, 29% | 369: 1.09, 31%, 3% | 369: 1.14, 34%, 2% |
| D-S | d01 | 329 | 328: 1.54, 73%, 31% | 329: 1.09, 31%, 3% | 329: 1.14, 33%, 2% |
| D-S | d02 | 1 | 1: 4.51, 100%, 100% | 1: 2.11, 100%, 100% | 1: 1.08, 0%, 0% |
| D-S | d04 | 35 | 35: 1.47, 74%, 9% | 35: 1.08, 26%, 3% | 35: 1.20, 49%, 6% |
| D-S | d05 | 4 | 4: 1.60, 100%, 25% | 4: 1.15, 25%, 0% | 4: 1.21, 50%, 0% |
| D-A | all | 643 | 641: 1.33, 63%, 17% | 643: 1.09, 30%, 2% | 643: 1.13, 32%, 1% |
| D-A | d01 | 639 | 637: 1.33, 63%, 17% | 639: 1.09, 30%, 2% | 639: 1.13, 32%, 1% |
| D-A | d02 | 1 | 1: 4.51, 100%, 100% | 1: 2.11, 100%, 100% | 1: 1.08, 0%, 0% |
| D-A | d04 | 2 | 2: 1.88, 100%, 50% | 2: 1.05, 0%, 0% | 2: 1.33, 100%, 0% |
| D-A | d05 | 1 | 1: 2.44, 100%, 100% | 1: 1.28, 100%, 0% | 1: 1.36, 100%, 0% |
| N-P | all | 614 | 605: 1.01, 26%, 3% | 613: 0.93, 14%, 2% | 613: 1.00, 18%, 2% |
| N-P | d01 | 215 | 206: 1.01, 32%, 7% | 215: 0.80, 2%, 1% | 215: 0.99, 6%, 0% |
| N-P | d02 | 74 | 74: 0.97, 15%, 3% | 74: 0.83, 12%, 1% | 74: 0.97, 19%, 3% |
| N-P | d03 | 56 | 56: 1.10, 39%, 7% | 55: 1.11, 33%, 7% | 55: 1.13, 40%, 9% |
| N-P | d04 | 118 | 118: 1.05, 29%, 0% | 118: 1.02, 27%, 2% | 118: 1.03, 33%, 3% |
| N-P | d05 | 74 | 74: 0.90, 7%, 0% | 74: 0.83, 7%, 1% | 74: 0.98, 9%, 0% |
| N-P | d06 | 77 | 77: 1.04, 23%, 0% | 77: 0.99, 22%, 0% | 77: 1.04, 23%, 3% |
| N-PA | all | 106 | 105: 0.98, 28%, 9% | 106: 0.83, 5%, 2% | 106: 0.99, 8%, 2% |
| N-PA | d01 | 62 | 61: 1.08, 39%, 13% | 62: 0.86, 3%, 0% | 62: 1.00, 8%, 0% |
| N-PA | d02 | 18 | 18: 0.92, 6%, 6% | 18: 0.62, 6%, 6% | 18: 0.77, 6%, 6% |
| N-PA | d03 | 4 | 4: 1.09, 25%, 0% | 4: 1.15, 25%, 25% | 4: 1.11, 25%, 25% |
| N-PA | d04 | 6 | 6: 1.01, 33%, 0% | 6: 0.96, 17%, 0% | 6: 0.98, 17%, 0% |
| N-PA | d05 | 11 | 11: 0.89, 9%, 0% | 11: 0.75, 0%, 0% | 11: 1.03, 9%, 0% |
| N-PA | d06 | 5 | 5: 0.90, 0%, 0% | 5: 0.78, 0%, 0% | 5: 0.93, 0%, 0% |
| random | all | 6000 | 5943: 0.98, 11%, 1% | 5889: 0.96, 14%, 0% | 5889: 0.95, 11%, 1% |
| random | d01 | 1000 | 977: 0.96, 19%, 3% | 977: 0.96, 17%, 0% | 977: 0.97, 5%, 0% |
| random | d02 | 1000 | 996: 0.99, 9%, 0% | 983: 0.97, 15%, 0% | 983: 0.95, 14%, 1% |
| random | d03 | 1000 | 992: 0.99, 11%, 0% | 978: 0.97, 13%, 1% | 978: 0.94, 13%, 1% |
| random | d04 | 1000 | 994: 0.98, 10%, 0% | 985: 0.96, 13%, 0% | 985: 0.95, 11%, 0% |
| random | d05 | 1000 | 991: 0.98, 8%, 0% | 984: 0.96, 13%, 0% | 984: 0.95, 10%, 0% |
| random | d06 | 1000 | 993: 0.98, 8%, 0% | 982: 0.95, 14%, 0% | 982: 0.94, 12%, 1% |

- **Disk onsets go with slower local reads.** D-S: median 1.53, 73% at or above 1.2, 29% at or above 2 (random: 0.98, 11%, 0.6%). Coordinator reads and writes rise little (median 1.09 and 1.14).
- **Network-delay onsets go with nothing.** N-P: local reads 1.01, coordinator reads 0.93, coordinator writes 1.00; N-PA 0.99, 0.83 and 0.99. For N-P the shares at or above 1.2 are 26%, 14% and 18%, against 11%, 14% and 11% in random intervals; local reads on d01 and d03 are the part above.
- So d01's disk onsets are real slow moments of that disk, and the round-trip onsets are not slow moments of the service.

### b. The floor of the round trip in the controls

*It shows that the smallest `rtt` per pair is quiet in every control and on the judged days, and that `minrtt` is too slow; it does not show how either behaves at a delay near the level.* The numbers are in §6.

### c. Why N-P is loud at 5 to 10% load

*It shows what the connections of a pair looked like in the onsets' intervals against random intervals at the same load; it does not show why the busy connection's `rtt` swings.*

316 onsets at load levels 5 and 10%, 720 intervals, 3,600 pair values; against 1,000 random intervals at the same levels, 5,000 pair values (`tables/x22_loud_distributions.csv`).

| quantity (10th / 50th / 90th / 99th percentile, or share) | in the onsets' intervals | in 1,000 random intervals |
|---|---|---|
| pair value: connections that sent a segment | 2 / 2 / 2 / 2 | 2 / 2 / 2 / 3 |
| pair value: segments sent | 109 / 246 / 449 / 746 | 173 / 320 / 612 / 796 |
| pair value: mean rtt (ms) | 0.195 / 0.569 / 1.81 / 2.98 | 0.157 / 0.217 / 0.992 / 2.66 |
| pair value: mean rtt ÷ R* | 0.798 / 2.62 / 8.07 / 14.5 | 0.8 / 1.03 / 4.68 / 11.9 |
| pair value: smallest rtt ÷ R* | 0.595 / 0.801 / 0.982 / 1.17 | 0.627 / 0.796 / 0.963 / 1.11 |
| pair value: largest − smallest rtt (ms) | 0.014 / 0.775 / 3.24 / 5.61 | 0.009 / 0.066 / 1.64 / 4.94 |
| connection: segments sent | 5 / 20 / 397 / 665 | 4 / 16 / 472 / 772 |
| connection: rtt (ms) | 0.158 / 0.214 / 2.34 / 5.32 | 0.127 / 0.197 / 0.851 / 4.39 |
| connection: rtt ÷ R* | 0.629 / 0.96 / 10.4 / 24.6 | 0.676 / 0.923 / 3.97 / 20 |
| connection: rttvar (ms) | 0.022 / 0.058 / 4.1 / 10.1 | 0.017 / 0.041 / 1.26 / 8.08 |
| connection, fewer than 10 segments: rtt ÷ R* | 0.617 / 0.803 / 0.99 / 1.26 | 0.633 / 0.8 / 0.976 / 1.24 |
| connection, 10 to 99 segments: rtt ÷ R* | 0.396 / 0.783 / 1.05 / 3.66 | 0.421 / 0.813 / 1.05 / 2.63 |
| connection, 100 segments or more: rtt ÷ R* | 0.98 / 4.96 / 15.9 / 28.2 | 0.864 / 1.17 / 8.78 / 23 |
| pair values | 3600 | 5000 |
| share of pair values that are usable | 0.910 (of 3600) | 0.954 (of 5000) |
| share of pair values at or above 2 R* | 0.677 (of 3277) | 0.242 (of 4768) |
| share of usable pair values whose smallest rtt is at or above 2 R* | 0.006 (of 3277) | 0.002 (of 4768) |
| share of connections with fewer than 10 segments | 0.363 (of 7201) | 0.405 (of 10029) |
| intervals | 720 | 1000 |

- **A pair has two connections that sent a segment,** in the onsets and outside them alike.
- **One carries the traffic** (100 segments or more in 10 s). Its `rtt` is far from steady at low load: in random intervals its median is 1.17 × R\* and its 90th percentile 8.8; in the onsets' intervals 5.0 and 15.9.
- **The other carries a few segments** (fewer than 10 in 36–41% of all connections) and reads 0.8 × R\*, with a 99th percentile of 1.2–1.3.
- The mean of the two is at or above 2 × R\* in 24% of the random pair values at these load levels and in 68% of the onsets'. The smallest of the two is at or above 2 × R\* in 0.2% and 0.6%.
- `rttvar` moves with it: median 0.04 ms in random intervals with a 90th percentile of 1.3 ms; in the onsets 0.06 and 4.1 ms.
- So the loudness is the busy connection's smoothed `rtt` at a low rate of traffic, and the smallest value per pair removes it.

### d. What the repair runs retransmit

*It shows which counters rise in the repair runs and in each onset, with the outgoing bytes beside; it does not show which connections retransmitted.*

Judged days, pooled (rows "in_repair" and "not in_repair, level 50" of the table in §5):

- In repair: N-L 0.105% against 0.024%; probes 0.085% against 0.024%; **fast retransmissions 0.028% against 0.00004%**; N-F 0.021% against 0.0001%. Outgoing bytes: median 1.20 MB/s against 0.99.
- Per node the repair rows read alike: N-L 0.088–0.136%, probes ÷ retransmitted 0.72–0.89.

The 8 onsets of N-L and the 22 of N-O, one by one (segments and counts over the onset's intervals):

| rule | node | onset (UTC) | load | in repair | segments | retransmitted | probes | fast | timeouts | N-L (%) | N-F (%) | N-O (%) | outgoing MB/s | same level outside repair, median / p99 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| N-L | d01 | 2026-10-23 07:31:00 | 50% | yes | 71419 | 163 | 99 | 71 | 0 | 0.228 | 0.090 | 0.268 | 1.27 | 0.66 / 0.96 |
| N-L | d01 | 2026-10-23 18:07:40 | 50% | no | 58009 | 135 | 70 | 0 | 66 | 0.233 | 0.112 | 0.141 | 0.67 | 0.66 / 0.96 |
| N-L | d01 | 2026-10-25 17:07:00 | 50% | yes | 44575 | 106 | 83 | 24 | 0 | 0.238 | 0.052 | 0.457 | 1.00 | 0.66 / 0.96 |
| N-O | d01 | 2026-10-23 07:30:40 | 50% | yes | 47091 | 74 | 52 | 22 | 0 | 0.157 | 0.047 | 0.327 | 1.13 | 0.66 / 0.96 |
| N-O | d01 | 2026-10-23 07:31:10 | 50% | yes | 45794 | 108 | 66 | 44 | 0 | 0.236 | 0.092 | 0.323 | 1.01 | 0.66 / 0.96 |
| N-O | d01 | 2026-10-23 07:31:40 | 50% | yes | 95607 | 140 | 125 | 26 | 0 | 0.146 | 0.016 | 0.290 | 1.21 | 0.66 / 0.96 |
| N-O | d01 | 2026-10-24 14:09:00 | 50% | yes | 47422 | 70 | 52 | 19 | 0 | 0.148 | 0.038 | 0.264 | 1.02 | 0.66 / 0.96 |
| N-O | d01 | 2026-10-24 14:10:10 | 50% | yes | 90401 | 122 | 110 | 15 | 0 | 0.135 | 0.013 | 0.283 | 0.93 | 0.66 / 0.96 |
| N-O | d01 | 2026-10-24 14:11:00 | 50% | yes | 46376 | 58 | 60 | 0 | 0 | 0.125 | 0.000 | 0.309 | 1.10 | 0.66 / 0.96 |
| N-O | d01 | 2026-10-25 17:04:30 | 50% | yes | 41508 | 59 | 59 | 0 | 0 | 0.142 | 0.000 | 0.324 | 0.65 | 0.66 / 0.96 |
| N-O | d01 | 2026-10-25 17:05:10 | 50% | yes | 44746 | 54 | 51 | 4 | 0 | 0.121 | 0.007 | 0.236 | 1.00 | 0.66 / 0.96 |
| N-O | d01 | 2026-10-25 17:05:50 | 50% | yes | 42947 | 56 | 55 | 1 | 0 | 0.130 | 0.002 | 0.331 | 0.91 | 0.66 / 0.96 |
| N-O | d01 | 2026-10-25 17:07:00 | 50% | yes | 134679 | 243 | 205 | 43 | 0 | 0.180 | 0.028 | 0.354 | 0.83 | 0.66 / 0.96 |
| N-O | d01 | 2026-10-26 09:30:10 | 50% | yes | 145879 | 283 | 176 | 118 | 0 | 0.194 | 0.073 | 0.276 | 0.72 | 0.66 / 0.96 |
| N-L | d02 | 2026-10-26 09:29:20 | 50% | yes | 64989 | 148 | 56 | 108 | 0 | 0.228 | 0.142 | 0.074 | 1.52 | 0.92 / 1.01 |
| N-O | d02 | 2026-10-25 17:06:00 | 50% | yes | 51128 | 56 | 29 | 27 | 0 | 0.110 | 0.053 | 0.223 | 1.28 | 0.92 / 1.01 |
| N-O | d02 | 2026-10-25 17:07:00 | 50% | yes | 50419 | 221 | 83 | 142 | 0 | 0.438 | 0.274 | 0.361 | 1.23 | 0.92 / 1.01 |
| N-L | d03 | 2026-10-25 14:58:30 | 5% | no | 34917 | 95 | 57 | 41 | 0 | 0.272 | 0.109 | 0.000 | 2.12 | 0.12 / 0.21 |
| N-O | d03 | 2026-10-25 17:05:50 | 50% | yes | 55879 | 50 | 50 | 0 | 0 | 0.089 | 0.000 | 0.221 | 0.93 | 1.20 / 1.36 |
| N-O | d03 | 2026-10-26 09:31:00 | 50% | yes | 59456 | 84 | 62 | 25 | 0 | 0.141 | 0.037 | 0.240 | 1.53 | 1.20 / 1.36 |
| N-L | d04 | 2026-10-24 14:09:30 | 50% | yes | 64612 | 203 | 57 | 152 | 0 | 0.314 | 0.226 | 0.178 | 1.78 | 0.95 / 1.07 |
| N-L | d04 | 2026-10-26 09:31:00 | 50% | yes | 54100 | 183 | 79 | 112 | 0 | 0.338 | 0.192 | 0.266 | 1.42 | 0.95 / 1.07 |
| N-O | d04 | 2026-10-24 14:09:40 | 50% | yes | 53217 | 90 | 51 | 39 | 0 | 0.169 | 0.073 | 0.236 | 1.22 | 0.95 / 1.07 |
| N-O | d04 | 2026-10-25 17:05:50 | 50% | yes | 56420 | 91 | 71 | 20 | 0 | 0.161 | 0.035 | 0.311 | 1.48 | 0.95 / 1.07 |
| N-O | d04 | 2026-10-25 17:07:30 | 50% | yes | 109048 | 120 | 125 | 1 | 0 | 0.110 | 0.000 | 0.249 | 1.20 | 0.95 / 1.07 |
| N-L | d05 | 2026-10-25 14:58:30 | 5% | no | 33644 | 128 | 62 | 70 | 0 | 0.380 | 0.196 | 0.000 | 2.08 | 0.10 / 0.19 |
| N-O | d05 | 2026-10-23 07:30:40 | 50% | yes | 61025 | 95 | 65 | 31 | 0 | 0.156 | 0.049 | 0.250 | 1.48 | 1.01 / 1.18 |
| N-O | d05 | 2026-10-24 14:09:00 | 50% | yes | 62537 | 176 | 52 | 124 | 0 | 0.281 | 0.198 | 0.217 | 1.65 | 1.01 / 1.18 |
| N-O | d05 | 2026-10-25 17:07:00 | 50% | yes | 63223 | 104 | 76 | 33 | 0 | 0.164 | 0.044 | 0.243 | 1.63 | 1.01 / 1.18 |
| N-O | d06 | 2026-10-25 17:07:00 | 50% | yes | 66167 | 82 | 81 | 6 | 0 | 0.124 | 0.002 | 0.241 | 1.52 | 1.08 / 1.31 |

- **N-O (22, all in repair):** 2,436 retransmitted segments node-wide, 1,756 probes and 740 fast retransmissions. Outgoing bytes are 0.8 to 1.8 times the node's median at 50% load outside repair, and above its 99th percentile in 16 of 22.
- **N-L (8):** in the five repair onsets fast retransmissions are 24 to 152 of 106 to 203. The block-step onset on d01 is 66 timeouts with no fast retransmission.
- **The two trough onsets (25 October 14:58:30, d03 and d05):** the nodes sent 2.1 MB/s at 5% load, 17 and 20 times their median there, and N-O is zero: the retransmissions were not on internode connections.
- One onset of each rule has N-F at or above 0.2% over its intervals; none makes an onset of N-F.

### e. d04 on 23 October

*It shows what the data device was doing in each of d04's 20 onsets of that day; it does not show the cause, which lies below the guest.*

| onset (UTC) | length (s) | peak D-S | load | I/Os per s | kB per I/O | ms per read | ms per write | writes' share | loop0 ms per I/O | psi_io_frac | compaction MB/s | pending | in repair | local read (ms) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10-23 00:47:20 | 20 | 3.8 | 5% | 250 | 104 | 0.24 | 4.4 | 11.7% | 0.68 | 0.019 | 430.5 | 1 | no | 0.48 |
| 10-23 01:22:40 | 20 | 2.3 | 30% | 709 | 81 | 0.23 | 3.8 | 4.6% | 0.49 | 0.042 | 12.1 | 2 | no | 0.38 |
| 10-23 01:42:20 | 20 | 7.1 | 20% | 656 | 92 | 0.31 | 10.2 | 4.9% | 1.31 | 0.041 | 12.1 | 1 | no | 0.54 |
| 10-23 01:54:50 | 20 | 4.2 | 50% | 875 | 67 | 0.48 | 5.3 | 1.5% | 0.65 | 0.055 | 0.0 | 0 | no | 0.59 |
| 10-23 11:43:00 | 20 | 2.9 | 60% | 1099 | 71 | 0.29 | 6.3 | 3.0% | 0.60 | 0.059 | 12.1 | 2 | no | 0.39 |
| 10-23 12:20:00 | 20 | 3.6 | 40% | 1139 | 82 | 0.40 | 8.7 | 2.7% | 0.78 | 0.079 | 12.1 | 2 | no | 0.92 |
| 10-23 12:20:30 | 30 | 3.0 | 40% | 1095 | 86 | 0.33 | 6.8 | 2.5% | 0.56 | 0.078 | 31.2 | 1 | no | 0.87 |
| 10-23 12:25:10 | 40 | 2.6 | 40% | 743 | 66 | 0.39 | 2.4 | 0.4% | 0.39 | 0.078 | 0.0 | 0 | no | 0.93 |
| 10-23 12:30:20 | 20 | 3.3 | 80% | 1172 | 69 | 0.53 | 3.6 | 0.3% | 0.54 | 0.126 | 0.0 | 0 | no | 1.59 |
| 10-23 12:31:50 | 20 | 3.4 | 80% | 1297 | 78 | 0.37 | 7.4 | 2.4% | 0.68 | 0.079 | 12.1 | 2 | no | 1.97 |
| 10-23 12:45:30 | 20 | 2.7 | 70% | 1161 | 70 | 0.39 | 6.6 | 1.1% | 0.53 | 0.098 | 0.0 | 0 | no | 1.20 |
| 10-23 13:01:50 | 60 | 7.5 | 84% | 1469 | 80 | 0.45 | 10.4 | 1.6% | 0.76 | 0.092 | 4.0 | 2 | no | 2.10 |
| 10-23 13:10:00 | 20 | 2.6 | 84% | 1770 | 75 | 0.38 | 5.2 | 1.9% | 0.51 | 0.107 | 12.1 | 2 | no | 1.89 |
| 10-23 13:28:00 | 20 | 2.6 | 70% | 2120 | 74 | 0.38 | 5.9 | 1.6% | 0.51 | 0.118 | 12.2 | 2 | no | 2.74 |
| 10-23 13:30:40 | 20 | 2.5 | 63% | 1332 | 68 | 0.36 | 2.7 | 3.9% | 0.43 | 0.105 | 0.0 | 0 | no | 1.63 |
| 10-23 13:40:00 | 80 | 4.6 | 47% | 1039 | 82 | 0.39 | 7.5 | 2.3% | 0.62 | 0.070 | 14.7 | 2 | no | 1.95 |
| 10-23 13:43:30 | 20 | 2.7 | 47% | 699 | 70 | 0.31 | 7.2 | 1.7% | 0.52 | 0.053 | 0.0 | 0 | no | 1.10 |
| 10-23 14:49:50 | 20 | 2.9 | 76% | 1855 | 78 | 0.34 | 7.3 | 1.9% | 0.54 | 0.108 | 12.1 | 2 | no | 1.77 |
| 10-23 14:50:20 | 20 | 3.0 | 76% | 1329 | 85 | 0.36 | 10.3 | 1.6% | 0.60 | 0.085 | 0.0 | 2 | no | 1.59 |
| 10-23 16:34:20 | 20 | 6.5 | 10% | 663 | 84 | 0.32 | 9.4 | 5.4% | 1.24 | 0.036 | 12.1 | 2 | no | 1.14 |

- The day's medians on d04, valid intervals: 1,936 I/Os per second, 67 kB per I/O, 0.18 ms per read, 1.4 ms per write, `loop0` 0.18 ms per I/O, local reads 1.07 ms.
- **In every onset the writes are slow** (2.4–10.4 ms against 1.4) and the reads are 1.3 to 3 times their usual time (0.23–0.53 ms). `loop0` reads the same as `dm-0`, so the delay layer is not the source.
- The I/O rate is below the day's median in 19 of 20 (250–1,855 per second), the I/Os are of the usual size, and no onset is in a repair run. Compaction writes about 12 MB/s in nine of them, 4 to 31 MB/s in three, 430 MB/s in one and nothing in seven.
- They cluster: four between 00:47 and 01:55, fifteen between 11:43 and 14:50, one at 16:34.
- **The 1-s rows** (`sigphi/tests/out/explore-22/confirm-dedicated/d04/d04_1s_rows.csv.gz`, 56,960 rows from 00:46:00 to 16:35:20, not committed). In the 530 seconds of the onsets' runs `dm-0` takes 0.53 ms per I/O against 0.20 outside, `loop0` 0.63 against 0.20 and `vda` 0.74 against 0.17. A second is at or above twice D\* in 27% of them against 1.8% outside. The writes take 7.2 ms on `dm-0`, 10.3 on `loop0` and 9.1 on `vda` (outside: 2.7, 4.4, 3.4). `vda` carries almost nothing but `loop0`'s I/O (4 more per second at the median).
- So the slow moments are on the virtual disk itself, under ordinary load.

## 8. The kill-test archive (beside)

**Dedicated arm.**

| window | detection (s), episodes 7 | judged-day onsets | per node-day | node-days | blind share | set aside | by node |
|---|---|---|---|---|---|---|---|
| 1 s | 43.8 | 3456 | 317.74 | 10.88 | 6.5% | 2932 | d01 1274, d02 1456, d03 726 |
| 2 s | 44.8 | 1252 | 114.33 | 10.95 | 6.2% | 1066 | d01 552, d02 475, d03 225 |
| 5 s | 162.8 | 477 | 42.17 | 11.31 | 5.4% | 409 | d01 289, d02 117, d03 71 |
| 10 s | 172.8 | 256 | 22.41 | 11.42 | 4.8% | 222 | d01 154, d02 58, d03 44 |

| window | detection (s), episodes 8, 9, 10, 13 | judged-day onsets | per node-day | node-days | blind share | set aside | by node |
|---|---|---|---|---|---|---|---|
| 1 s | 9.0, 4.1, 1.8, 2.6 | 88 | 8.78 | 10.02 | 13.8% | 40 | d01 31, d02 27, d03 30 |
| 2 s | 3.0, 5.1, 4.8, 3.6 | 16 | 1.59 | 10.06 | 13.8% | 4 | d01 5, d02 5, d03 6 |
| 5 s | 10.0, 11.1, 11.8, 8.6 | 1 | 0.10 | 10.38 | 13.2% | 0 | d01 1, d02 0, d03 0 |
| 10 s | 25.0, 21.1, 16.8, 23.6 | 0 | 0.00 | 10.44 | 13.0% | 0 | d01 0, d02 0, d03 0 |

- D-S: the delay of 0.65 ms is a slowdown of 2.0 on these disks at every window length; 1 s detects after 43.8 s.
- N-L at 10 s has no onset; at 5 s 1; at 1 s 88. In episode 8 (30% load) the 1-s window needs 9.0 s.
- Probes ÷ retransmitted on the judged days: 0.998. N-F: 0 onsets; rise 0.20–0.27; detects after 35.0, 21.1, 26.8, 23.6 s.
- **Smallest `rtt`:** 0 onsets on the judged and the reference days (N-P, N-PA, N-S, N-SA); largest judged-day value 1.99. No control fires.

| ep | node | load | N-PA baseline → first full → mean (ms) | N-PA rise | N-P mean | N-P detects (s) | N-PA detects | N-SA rise | N-S detects | N-SA detects |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 | d02 | 30% | -0.006 → 0.981 → 1.013 | 1.019 | 6.48 | 15.0 | 15.0 | 1.021 | 15.0 | 15.0 |
| 9 | d02 | 60% | -0.013 → 0.761 → 0.963 | 0.976 | 6.21 | 21.1 | 21.1 | 0.971 | 21.1 | 21.1 |
| 10 | d02 | 85% | -0.010 → 0.996 → 1.013 | 1.023 | 6.50 | 16.8 | 16.8 | 1.012 | 16.8 | 16.8 |
| 13 | d03 | 60% | -0.004 → 0.977 → 1.005 | 1.009 | 6.26 | 13.6 | 13.6 | 1.013 | 13.6 | 13.6 |

- `minrtt` steps to 0.88 ms after 291–297 s, in one view or the other; the fault lasts 300 s.

**Shared arm.**

| window | detection (s), episodes 7 | judged-day onsets | per node-day | node-days | blind share | set aside | by node |
|---|---|---|---|---|---|---|---|
| 1 s | 1.2 | 19113 | 1725.83 | 11.07 | 6.8% | 16124 | n01 9274, n02 5362, n03 4477 |
| 2 s | 2.2 | 10605 | 951.60 | 11.14 | 6.4% | 8971 | n01 4940, n02 3433, n03 2232 |
| 5 s | 6.2 | 3506 | 310.09 | 11.31 | 5.7% | 2959 | n01 1789, n02 868, n03 849 |
| 10 s | 6.2* | 1606 | 140.64 | 11.42 | 4.8% | 1338 | n01 812, n02 433, n03 361 |

| window | detection (s), episodes 8, 9, 10, 13 | judged-day onsets | per node-day | node-days | blind share | set aside | by node |
|---|---|---|---|---|---|---|---|
| 1 s | 3.9, 2.0, at onset, 1.8 | 34826 | 3307.84 | 10.53 | 11.4% | 29268 | n01 12158, n02 10661, n03 12007 |
| 2 s | 5.9, 3.0, 0.3*, 2.8 | 15639 | 1479.63 | 10.57 | 11.3% | 13168 | n01 5497, n02 4676, n03 5466 |
| 5 s | 8.9, 10.0, 3.3*, 2.8* | 5124 | 478.93 | 10.70 | 10.8% | 4250 | n01 1753, n02 1481, n03 1890 |
| 10 s | 23.9, 25.0, 8.3*, 12.8 | 2162 | 202.34 | 10.68 | 10.9% | 1785 | n01 741, n02 644, n03 777 |

- Nothing is quiet at any window. Probes ÷ retransmitted is above 1 (1.13): more probes are sent than segments retransmitted. N-F is zero outside the faults, has 0 onsets, rises by 0.17–0.27 and detects three of four (none, 25.0, 18.3, 22.8 s).
- **Smallest `rtt`:** 1,593 judged-day onsets of N-P and 3,153 of N-PA (the mean: 2,544 and 5,734). Reference 0.61–0.93 ms; judged-day 99th percentile 4.0. It fires in controls and on other nodes. On shared hosts the smallest value is not quiet.

| ep | node | load | N-PA baseline → first full → mean (ms) | N-PA rise | N-P mean | N-P detects (s) | N-PA detects | N-SA rise | N-S detects | N-SA detects |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 | n02 | 30% | -0.050 → 0.865 → 0.971 | 1.020 | 2.07 | 63.9 | 13.9 | 1.013 | 23.9 | 13.9 |
| 9 | n02 | 60% | -0.061 → 0.881 → 0.916 | 0.976 | 1.98 | 45.0 | 15.0 | 1.014 | 35.0 | 15.0 |
| 10 | n02 | 85% | 0.181 → 0.847 → 1.149 | 0.968 | 2.28 | 48.3 | 8.3* | 0.907 | 8.3* | 8.3* |
| 13 | n03 | 60% | -0.024 → 0.890 → 0.879 | 0.902 | 2.29 | 2.8* | 2.8* | 0.824 | 22.8 | 12.8 |

## 9. Expectations E14 to E16

| | expectation | held? | numbers |
|---|---|---|---|
| E14 | with 1-s windows D-S detects all four `ddelay` episodes within 5 s | **held** | 1.3, 1.1, 1.8, 0.9 s (episode 16 restarted at the onset: 1.9 s) |
| E15 | with 1-s windows N-L detects all four `net` episodes within 5 s, and has at least ten times the judged-day onsets of the 10-s form | **held** | 2.2, 2.0, 1.7, 1.9 s; 617 against 8 (77 times) |
| E16 | on the judged days tail-loss probes are more than half of the retransmitted segments at every load level, and N-F has at most as many onsets as N-L | **held** | 0.661 at 5% load, 0.966–1.000 at every other level; N-F 0 against 8 |

## 10. What the data did not allow

- **A round trip finer than 10 s.** The socket lists come every 10 s.
- **Why the busy connection's `rtt` swings at low load,** and which of a pair's connections is which (the lists give ports, not Cassandra's message classes).
- **Which connections retransmitted in the repair runs and in the two trough onsets.** The node-wide counters do not say; the internode connections' own count is N-O.
- **A level for N-F.** Its size under a loss of 0.5% is 0.22–0.24 points, so 0.2% is at its edge. The grid of the plan is N-L's.
- **The smallest-`rtt` form on unseen days.** It was read after the mean had failed, on the same days. It fails on the shared arm.
- **The cause of d04's slow writes.** It lies in the host's storage.
- **A size near the level,** an idle node, and the probes themselves, as in EXPLORE-21 §10.

## 11. For session 3 (only at the author's word)

- Scripts: `sigphi/tests/x21_slowdown.py`, `sigphi/tests/x22_slowdown_raw.py`. Tables `tables/x21_*`, `tables/x22_*`.
- The 1-s tables and connection rows are under `sigphi/tests/out/explore-22/tables1s/` (per node, parts `ref` and `rest`); they can be rebuilt with `build`.
- Nothing blocks it.
