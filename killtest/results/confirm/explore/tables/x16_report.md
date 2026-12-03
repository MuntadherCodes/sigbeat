# EXPLORE-16 (Part C1): the walk-forward design — tables

Generated 2026-12-03 00:29:44 UTC by `sigphi/tests/x16_walkforward.py report` from 14 runs (W × m: 8640×0.5, 8640×0.75, 8640×1, 8640×1.25, 8640×1.5, 8640×2, 8640×3, 25920×0.5, 25920×0.75, 25920×1, 25920×1.25, 25920×1.5, 25920×2, 25920×3). Exploratory, decides nothing. Replication: identical (`replication.md`).

## Gate (PLAN §6) at m = 1.25, W = 8,640

| signal | 1. onsets days 7–10 (comparator + 2) | 2. claimed faults within 600 s, continuous | 3. median T_D at most 1.5 × the comparator's | 4. curve movement in the faulted bins, Δ0 (limit 0.1) |
| --- | --- | --- | --- | --- |
| F11 (comparator A1, k 24.6) | 3 against 0 + 2: NOT met | 4 of 4 (18.2 / 16.0 / 22.7 / 36.9 s): met | 20.4 s against 26.4 s (ratio 0.77): met | 0.23 / 0.06 / 0.07 / 0.01: NOT met |
| F7-rel (comparator A0, k 183.3) | 9 against 1 + 2: NOT met | 4 of 4 (71.3 / 106.1 / 91.8 / 109.9 s): met | holds with condition 2 (the comparator detected none; no ratio) | 0.10 / 0.02 / 0.05 / 0.01: met |

## The same four conditions at m = 1.25, W = 25,920 (information; the gate is stated at W = 8,640)

| signal | 1. onsets days 7–10 (comparator + 2) | 2. claimed faults within 600 s, continuous | 3. median T_D at most 1.5 × the comparator's | 4. curve movement in the faulted bins, Δ0 (limit 0.1) |
| --- | --- | --- | --- | --- |
| F11 (comparator A1, k 24.6) | 0 against 0 + 2: met | 4 of 4 (18.2 / 16.0 / 22.7 / 26.9 s): met | 20.4 s against 26.4 s (ratio 0.77): met | 0.13 / 0.05 / 0.03 / 0.01: NOT met |
| F7-rel (comparator A0, k 183.3) | 2 against 1 + 2: met | 3 of 4 (441.3 / 526.1 / 641.8 / 589.9 s): NOT met | not met (condition 2 fails; the comparator detected none; no ratio) | 0.18 / 0.03 / 0.09 / 0.02: NOT met |


## W = 8,640, m = 1.25

231 refits; run 121 s (the hourly fits 117 s); peak resident memory 0.26 GB.

### Readiness

| signal | first evidence (h from the cold start), d01–d06 | alarms possible from (h) | load bins visited in the first 24 h (unit × bin) | with evidence within 2 h / 4 h / 8 h / 24 h of the start | within 2 h / 4 h of the bin's first visit | evidence days 7–10: C1 / frozen |
| --- | --- | --- | --- | --- | --- | --- |
| F11 | 1.00 / 1.00 / 1.00 / 1.00 / 1.00 / 1.00 | 6.0 / 6.0 / 6.0 / 6.0 / 6.0 / 6.0 | 61 | 43 / 58 / 61 / 61 | 53 / 61 | 197,419 / 197,815 = 99.8 % |
| F7 | 1.00 / 1.00 / 1.00 / 1.00 / 1.00 / 1.00 | 6.0 / 6.0 / 6.0 / 6.0 / 6.0 / 6.0 | 61 | 48 / 58 / 61 / 61 | 57 / 61 | 196,659 / 197,359 = 99.6 % |

Share of false-alarm-set rows with evidence per day (C1 / frozen design):

| signal | day 2 | day 3 | day 4 | day 5 | day 6 | day 7 | day 8 | day 9 | day 10 | day 11 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 93.9 / 85.6 | 99.1 / 94.9 | 99.6 / 100.0 | 99.7 / 100.0 | 99.8 / 100.0 | 99.8 / 100.0 | 99.8 / 99.9 | 99.7 / 100.0 | 99.8 / 100.0 | 100.0 / 100.0 |
| F7 | 92.3 / 78.7 | 99.3 / 91.1 | 99.1 / 99.8 | 99.2 / 99.9 | 98.9 / 99.6 | 99.5 / 99.8 | 99.4 / 99.8 | 99.4 / 99.9 | 99.3 / 99.5 | 99.5 / 99.6 |

F7's innovation SD in force against the frozen model's at the same rows (median of the per-row ratio):

| days | d01 | d02 | d03 | d04 | d05 | d06 |
| --- | --- | --- | --- | --- | --- | --- |
| 7–10 | 0.92 (0.298 / 0.351) | 1.08 (0.105 / 0.098) | 1.12 (0.084 / 0.074) | 1.08 (0.145 / 0.133) | 1.38 (0.112 / 0.084) | 1.10 (0.083 / 0.082) |
| 4–6 | 0.83 (0.260 / 0.318) | 1.05 (0.099 / 0.095) | 1.16 (0.090 / 0.074) | 0.96 (0.129 / 0.133) | 1.19 (0.095 / 0.084) | 1.10 (0.085 / 0.082) |

### The threshold k over the hourly refits (one per signal: the maximum over units)

| signal | days | k min / median / max | per-unit k, median (d01–d06) | refits at which the unit sets k |
| --- | --- | --- | --- | --- |
| F11 | 2–3 | 5.0 / 5.0 / 7.4 | 5.0 / 5.0 / 5.0 / 5.0 / 5.0 / 5.0 | 46 / 0 / 1 / 0 / 0 / 0 |
| F11 | 4–6 | 5.0 / 10.6 / 14.2 | 5.6 / 7.4 / 5.0 / 6.2 / 8.7 / 5.1 | 31 / 3 / 0 / 0 / 23 / 15 |
| F11 | 7–10 | 7.5 / 10.3 / 12.9 | 5.3 / 6.0 / 7.9 / 8.3 / 9.0 / 8.4 | 0 / 0 / 28 / 4 / 29 / 35 |
| F11 | 11 | 10.1 / 14.5 / 16.9 | 12.0 / 6.5 / 12.3 / 6.1 / 9.7 / 7.9 | 0 / 0 / 6 / 0 / 4 / 6 |
| F7 | 2–3 | 5.0 / 13.4 / 24.1 | 8.8 / 8.2 / 5.0 / 13.1 / 5.0 / 5.0 | 17 / 0 / 0 / 30 / 0 / 0 |
| F7 | 4–6 | 18.5 / 53.7 / 62.4 | 53.7 / 7.1 / 5.0 / 14.3 / 5.0 / 5.0 | 60 / 12 / 0 / 0 / 0 / 0 |
| F7 | 7–10 | 11.6 / 34.3 / 53.4 | 19.4 / 5.7 / 5.0 / 12.1 / 5.9 / 5.0 | 51 / 0 / 0 / 29 / 16 / 0 |
| F7 | 11 | 10.9 / 12.3 / 14.1 | 12.2 / 5.0 / 11.2 / 11.7 / 6.2 / 5.0 | 11 / 0 / 2 / 3 / 0 / 0 |

### Healthy alarms

| signal | days | onsets | per day | per unit d01–d06 | exposure | per pair-week | budget allows |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 2–3 | 1 | 1 / 0 | 0 / 0 / 1 / 0 / 0 / 0 | 85,433 | 0.71 | 0.16 |
| F11 | 4–6 | 2 | 0 / 0 / 2 | 0 / 0 / 1 / 0 / 1 / 0 | 147,985 | 0.82 | 0.27 |
| F11 | 7–10 | 3 | 0 / 1 / 0 / 2 | 0 / 0 / 1 / 1 / 1 / 0 | 197,419 | 0.92 | 0.36 |
| F7 | 2–3 | 4 | 4 / 0 | 2 / 1 / 0 / 1 / 0 / 0 | 85,254 | 2.84 | 0.16 |
| F7 | 4–6 | 5 | 2 / 3 / 0 | 2 / 2 / 1 / 0 / 0 / 0 | 147,020 | 2.06 | 0.27 |
| F7 | 7–10 | 9 | 1 / 1 / 6 / 1 | 7 / 0 / 0 / 1 / 1 / 0 | 196,659 | 2.77 | 0.36 |

Suspected time on days 7–10: F11 150 s, F7 18,200 s. Node suspicions over the run: 36 closed, 12 of them within 300 s (mistakes, rows re-joined); rows never trusted: d01 2,218, d02 236, d03 373, d04 917, d05 103, d06 0.

Every alarm onset on days 2–10 (PLAN §14; the span is the capped one, from the onset to the re-arm; the size is against the model in force at the onset, over the span's rows with evidence — F7: median peer-relative residual, log units and design shifts; F11: observed over expected retransmits):

| signal | unit | day | onset (UTC) | suspected (s) | k | step | rows with evidence | size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F7 | d02 | 2 | 2026-10-18 03:33:30 | 20 | 7.0 | block 50 % | 2 | +0.383 (+1.33 Δ0) |
| F7 | d01 | 2 | 2026-10-18 04:22:40 | 670 | 6.6 | block 95 % | 67 | +0.112 (+0.39 Δ0) |
| F7 | d01 | 2 | 2026-10-18 05:03:30 | 80 | 6.6 | repair 50 %, in repair | 8 | -0.049 (-0.17 Δ0) |
| F11 | d03 | 2 | 2026-10-18 10:55:30 | 760 | 5.0 | sweep 95 % | 76 | 4.05 (against μ0′: 1.49) |
| F7 | d04 | 2 | 2026-10-18 17:45:30 | 600 | 19.9 | block 10 % | 48 | +0.157 (+0.55 Δ0) |
| F7 | d02 | 4 | 2026-10-19 22:30:20 | 410 | 25.5 | block 10 % | 41 | +0.166 (+0.58 Δ0) |
| F7 | d02 | 4 | 2026-10-20 20:01:30 | 100 | 18.5 | block 40 % | 10 | +0.136 (+0.47 Δ0) |
| F7 | d03 | 5 | 2026-10-20 22:21:30 | 330 | 19.2 | block 20 % | 31 | +0.570 (+1.98 Δ0) |
| F7 | d01 | 5 | 2026-10-21 03:15:50 | 8,220 | 57.2 | spikes 40 % | 820 | +0.563 (+1.96 Δ0) |
| F7 | d01 | 5 | 2026-10-21 05:39:20 | 760 | 57.6 | block 60 %, transient | 76 | -0.059 (-0.20 Δ0) |
| F11 | d05 | 6 | 2026-10-22 10:47:20 | 30 | 7.5 | repair 50 %, in repair | 3 | 7.20 (against μ0′: 1.75) |
| F11 | d03 | 6 | 2026-10-22 10:48:30 | 120 | 7.5 | repair 50 %, in repair | 12 | 6.65 (against μ0′: 2.31) |
| F7 | d04 | 7 | 2026-10-23 12:28:00 | 6,560 | 38.9 | block 80 % | 654 | +0.332 (+1.15 Δ0) |
| F11 | d03 | 8 | 2026-10-24 01:51:00 | 70 | 8.4 | block 10 %, transient | 7 | 6.83 (against μ0′: 6.73) |
| F7 | d05 | 8 | 2026-10-24 09:08:00 | 1,030 | 35.1 | diurnal 84 % | 103 | +0.157 (+0.54 Δ0) |
| F7 | d01 | 9 | 2026-10-25 00:54:00 | 430 | 39.3 | diurnal 55 % | 43 | +0.140 (+0.49 Δ0) |
| F7 | d01 | 9 | 2026-10-25 01:16:40 | 2,210 | 36.0 | diurnal 81 % | 221 | +0.209 (+0.73 Δ0) |
| F7 | d01 | 9 | 2026-10-25 07:38:10 | 2,080 | 43.1 | block 40 %, transient | 208 | +0.124 (+0.43 Δ0) |
| F7 | d01 | 9 | 2026-10-25 10:06:30 | 1,090 | 53.4 | block 10 % | 109 | +0.070 (+0.24 Δ0) |
| F7 | d01 | 9 | 2026-10-25 10:25:20 | 2,850 | 52.3 | block 95 % | 283 | +0.062 (+0.22 Δ0) |
| F7 | d01 | 9 | 2026-10-25 11:16:10 | 1,120 | 31.7 | block 30 % | 112 | +0.008 (+0.03 Δ0) |
| F11 | d05 | 10 | 2026-10-26 06:56:00 | 50 | 7.5 | block 30 %, transient | 5 | 2.91 (against μ0′: 2.90) |
| F7 | d01 | 10 | 2026-10-26 09:28:30 | 840 | 11.6 | repair 50 %, transient, in repair | 84 | -0.054 (-0.19 Δ0) |
| F11 | d04 | 10 | 2026-10-26 09:30:50 | 30 | 10.2 | repair 50 %, in repair | 3 | 6.77 (against μ0′: 2.27) |

### Day 11: the 22 episodes (the faulted node's two signals)

| ep | fault | load | node | F11 T_D continuous / restarted (s) | F11 k | F7-rel T_D continuous / restarted (s) | F7 k | time to trust, node (s) | curve movement F11 / F7 (Δ0) | other units' onsets in the fault F11 / F7 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | net | 60 | d01 | 18.2 / 18.2 | 10.3 | none / none | 12.5 | 56 | 0.23 / 0.10 | 0 / 0 |
| 2 | ddelay | 60 | d03 | none / none | 10.1 | 71.3 / 71.3 | 11.3 | 190 | 0.08 / 0.10 | 0 / 0 |
| 3 | disk | 60 | d04 | none / none | 10.1 | none / none | 11.3 | — | 0.14 / 0.01 | 0 / 0 |
| 4 | cpu_large | 60 | d05 | none / none | 10.1 | none / none | 11.5 | — | 0.09 / 0.01 | 0 / 0 |
| 5 | net | 60 | d02 | 16.0 / 16.0 | 10.1 | none / none | 11.5 | 95 | 0.06 / 0.01 | 0 / 0 |
| 6 | cpu | 60 | d01 | none / none | 15.6 | none / none | 10.9 | — | 0.03 / 0.07 | 0 / 0 |
| 7 | ddelay | 60 | d04 | none / none | 14.8 | 106.1 / 106.1 | 11.3 | 335 | 0.02 / 0.02 | 0 / 0 |
| 8 | disk | 60 | d05 | none / none | 14.8 | none / none | 11.3 | — | 0.01 / 0.01 | 0 / 0 |
| 9 | cpu | 60 | d03 | none / none | 14.2 | none / none | 12.2 | — | 0.07 / 0.01 | 0 / 0 |
| 10 | cpu_large | 60 | d06 | none / none | 13.5 | none / none | 12.7 | — | 0.10 / 0.04 | 0 / 0 |
| 11 | net | 85 | d01 | 22.7 / 22.7 | 13.5 | none / none | 12.7 | 90 | 0.07 / 0.05 | 0 / 0 |
| 12 | ddelay | 85 | d03 | none / none | 13.5 | 91.8 / 91.8 | 12.5 | 811 | 0.07 / 0.05 | 0 / 0 |
| 13 | disk | 85 | d04 | none / none | 12.7 | none / none | 12.5 | — | 0.08 / 0.01 | 0 / 0 |
| 14 | net | 85 | d02 | 36.9 / 36.9 | 12.7 | none / none | 12.5 | 106 | 0.01 / 0.01 | 0 / 0 |
| 15 | cpu | 85 | d01 | none / none | 16.3 | none / none | 12.1 | — | 0.02 / 0.06 | 0 / 0 |
| 16 | ddelay | 85 | d04 | none / none | 16.3 | 109.9 / 109.9 | 12.1 | 99 | 0.04 / 0.01 | 0 / 0 |
| 17 | disk | 85 | d05 | none / none | 16.9 | none / none | 12.9 | — | 0.17 / 0.00 | 0 / 0 |
| 18 | cpu | 85 | d03 | none / none | 16.0 | none / none | 12.3 | — | 0.07 / 0.06 | 0 / 0 |
| 19 | mem | 60 | d02 | none / none | 16.0 | none / none | 12.3 | — | 0.08 / 0.02 | 0 / 0 |
| 20 | mem | 60 | d06 | none / none | 15.9 | none / none | 14.1 | — | 0.11 / 0.14 | 0 / 0 |
| 21 | mem | 85 | d02 | none / none | 16.3 | none / none | 12.3 | — | 0.00 / 0.01 | 0 / 0 |
| 22 | mem | 85 | d06 | none / none | 16.3 | none / none | 12.3 | — | 0.01 / 0.04 | 0 / 0 |

The eight claimed faults:

| ep | signal | load | node | k | T_D continuous (s) | restarted (s) | comparator, continuous capped / restarted (s) | φ at onset | mean gain (φ per interval) | rows with evidence | mean μ0′/μ0 in the fault | time to trust: signal (s) | comparator, capped (s) | curve movement, largest (Δ0) | for scale: the hour before the onset (Δ0) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | F11 | 60 | d01 | 10.3 | 18.2 | 18.2 | 28.2 / 28.2 | 0.0 | 10.71 | 91 of 91 | 1.28 | 56 | 66 | 0.233 | 0.242 |
| 2 | F7 | 60 | d03 | 11.3 | 71.3 | 71.3 | none / none | 0.0 | 1.22 | 92 of 92 |  | 190 | — | 0.099 | 0.022 |
| 5 | F11 | 60 | d02 | 10.1 | 16.0 | 16.0 | 26.0 / 26.0 | 0.0 | 7.75 | 91 of 91 | 1.03 | 95 | 75 | 0.061 | 0.085 |
| 7 | F7 | 60 | d04 | 11.3 | 106.1 | 106.1 | none / none | 0.0 | 1.08 | 91 of 91 |  | 335 | — | 0.024 | 0.067 |
| 11 | F11 | 85 | d01 | 13.5 | 22.7 | 22.7 | 22.7 / 22.7 | 0.0 | 5.85 | 91 of 91 | 1.02 | 90 | 30 | 0.065 | 0.033 |
| 12 | F7 | 85 | d03 | 12.5 | 91.8 | 91.8 | none / none | 0.0 | 1.05 | 91 of 91 |  | 811 | — | 0.051 | 0.029 |
| 14 | F11 | 85 | d02 | 12.7 | 36.9 | 36.9 | 26.9 / 26.9 | 0.0 | 4.59 | 91 of 91 | 1.08 | 106 | 46 | 0.011 | 0.013 |
| 16 | F7 | 85 | d04 | 12.1 | 109.9 | 109.9 | none / none | 0.4 | 1.06 | 91 of 91 |  | 99 | — | 0.007 | 0.007 |

For scale (stage `scale`): the same measure between consecutive hourly refits, at the rows of the hour the newer one governs, every unit (largest change over the hour's rows, in Δ0):

| signal | days | unit-hours | median | 90th percentile | largest | above 0.1 Δ0 |
| --- | --- | --- | --- | --- | --- | --- |
| F11 | 4–6 | 432 | 0.219 | 1.028 | 29.38 | 84 % |
| F11 | 7–10 | 576 | 0.185 | 0.876 | 31.47 | 76 % |
| F11 | 11 | 96 | 0.067 | 0.180 | 0.34 | 26 % |
| F7 | 4–6 | 432 | 0.036 | 0.176 | 0.73 | 19 % |
| F7 | 7–10 | 576 | 0.038 | 0.151 | 0.68 | 17 % |
| F7 | 11 | 96 | 0.021 | 0.084 | 0.25 | 6 % |

### Scope: what the window held

| days | scheduled rows | excluded | false-alarm-set rows | of them flagged transient |
| --- | --- | --- | --- | --- |
| 2–10 | 466,463 | 21,270 (4.6 %) | 445,192 | 68,370 (15.4 %) |
| 7–10 | 207,348 | 9,480 (4.6 %) | 197,868 | 30,414 (15.4 %) |

The windows in force on days 7–10: F11 8,640–8,640 rows, transient share mean 15.4 % (13.9–17.1 %); F7 8,640–8,640 rows, transient share mean 15.4 % (13.9–17.1 %).


## W = 25,920, m = 1.25

231 refits; run 1040 s (the hourly fits 1030 s); peak resident memory 0.27 GB.

### Readiness

| signal | first evidence (h from the cold start), d01–d06 | alarms possible from (h) | load bins visited in the first 24 h (unit × bin) | with evidence within 2 h / 4 h / 8 h / 24 h of the start | within 2 h / 4 h of the bin's first visit | evidence days 7–10: C1 / frozen |
| --- | --- | --- | --- | --- | --- | --- |
| F11 | 1.00 / 1.00 / 1.00 / 1.00 / 1.00 / 1.00 | 6.0 / 6.0 / 6.0 / 6.0 / 6.0 / 6.0 | 61 | 43 / 58 / 61 / 61 | 53 / 61 | 197,827 / 197,815 = 100.0 % |
| F7 | 1.00 / 1.00 / 1.00 / 1.00 / 1.00 / 1.00 | 6.0 / 6.0 / 6.0 / 6.0 / 6.0 / 6.0 | 61 | 48 / 58 / 61 / 61 | 57 / 61 | 197,555 / 197,359 = 100.1 % |

Share of false-alarm-set rows with evidence per day (C1 / frozen design):

| signal | day 2 | day 3 | day 4 | day 5 | day 6 | day 7 | day 8 | day 9 | day 10 | day 11 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 93.9 / 85.6 | 99.4 / 94.9 | 99.9 / 100.0 | 99.9 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 99.9 | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 |
| F7 | 92.3 / 78.7 | 99.6 / 91.1 | 99.5 / 99.8 | 99.8 / 99.9 | 99.6 / 99.6 | 99.9 / 99.8 | 99.9 / 99.8 | 99.9 / 99.9 | 99.7 / 99.5 | 99.6 / 99.6 |

F7's innovation SD in force against the frozen model's at the same rows (median of the per-row ratio):

| days | d01 | d02 | d03 | d04 | d05 | d06 |
| --- | --- | --- | --- | --- | --- | --- |
| 7–10 | 0.88 (0.299 / 0.351) | 1.05 (0.100 / 0.098) | 1.15 (0.084 / 0.074) | 1.05 (0.140 / 0.133) | 1.40 (0.110 / 0.084) | 1.10 (0.081 / 0.082) |
| 4–6 | 0.95 (0.295 / 0.318) | 1.09 (0.100 / 0.095) | 1.26 (0.092 / 0.074) | 0.97 (0.129 / 0.133) | 1.33 (0.103 / 0.084) | 1.21 (0.092 / 0.082) |

### The threshold k over the hourly refits (one per signal: the maximum over units)

| signal | days | k min / median / max | per-unit k, median (d01–d06) | refits at which the unit sets k |
| --- | --- | --- | --- | --- |
| F11 | 2–3 | 5.0 / 5.0 / 7.4 | 5.0 / 5.0 / 5.0 / 5.0 / 5.0 / 5.0 | 46 / 0 / 1 / 0 / 0 / 0 |
| F11 | 4–6 | 6.7 / 7.1 / 27.7 | 7.1 / 5.5 / 5.0 / 5.0 / 5.0 / 5.2 | 53 / 3 / 1 / 0 / 1 / 14 |
| F11 | 7–10 | 12.0 / 13.2 / 15.6 | 8.7 / 8.2 / 11.9 / 12.7 / 12.3 / 9.0 | 0 / 0 / 0 / 53 / 43 / 0 |
| F11 | 11 | 12.8 / 20.2 / 27.3 | 18.1 / 10.4 / 18.2 / 12.9 / 10.0 / 9.1 | 0 / 0 / 6 / 4 / 0 / 6 |
| F7 | 2–3 | 5.0 / 14.9 / 23.7 | 8.7 / 8.2 / 5.0 / 14.9 / 5.0 / 5.0 | 11 / 0 / 0 / 36 / 0 / 0 |
| F7 | 4–6 | 21.6 / 49.9 / 82.7 | 49.9 / 17.8 / 35.8 / 26.9 / 7.3 / 5.0 | 41 / 1 / 5 / 25 / 0 / 0 |
| F7 | 7–10 | 65.9 / 85.9 / 100.9 | 56.8 / 14.5 / 5.6 / 81.7 / 56.4 / 5.0 | 16 / 0 / 0 / 77 / 3 / 0 |
| F7 | 11 | 61.9 / 63.0 / 67.1 | 31.1 / 8.8 / 51.1 / 62.2 / 59.6 / 5.0 | 0 / 0 / 0 / 9 / 7 / 0 |

### Healthy alarms

| signal | days | onsets | per day | per unit d01–d06 | exposure | per pair-week | budget allows |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 2–3 | 1 | 1 / 0 | 0 / 0 / 1 / 0 / 0 / 0 | 85,604 | 0.71 | 0.16 |
| F11 | 4–6 | 0 | 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 / 0 | 148,294 | 0.00 | 0.27 |
| F11 | 7–10 | 0 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 / 0 | 197,827 | 0.00 | 0.36 |
| F7 | 2–3 | 4 | 4 / 0 | 2 / 1 / 0 / 1 / 0 / 0 | 85,378 | 2.83 | 0.16 |
| F7 | 4–6 | 4 | 1 / 3 / 0 | 2 / 1 / 1 / 0 / 0 / 0 | 147,817 | 1.64 | 0.27 |
| F7 | 7–10 | 2 | 2 / 0 / 0 / 0 | 0 / 0 / 0 / 2 / 0 / 0 | 197,555 | 0.61 | 0.36 |

Suspected time on days 7–10: F11 0 s, F7 5,910 s. Node suspicions over the run: 21 closed, 5 of them within 300 s (mistakes, rows re-joined); rows never trusted: d01 1,032, d02 227, d03 228, d04 753, d05 0, d06 0.

Every alarm onset on days 2–10 (PLAN §14; the span is the capped one, from the onset to the re-arm; the size is against the model in force at the onset, over the span's rows with evidence — F7: median peer-relative residual, log units and design shifts; F11: observed over expected retransmits):

| signal | unit | day | onset (UTC) | suspected (s) | k | step | rows with evidence | size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F7 | d02 | 2 | 2026-10-18 03:33:30 | 20 | 7.0 | block 50 % | 2 | +0.383 (+1.33 Δ0) |
| F7 | d01 | 2 | 2026-10-18 04:22:40 | 670 | 6.6 | block 95 % | 67 | +0.112 (+0.39 Δ0) |
| F7 | d01 | 2 | 2026-10-18 05:03:30 | 80 | 6.6 | repair 50 %, in repair | 8 | -0.049 (-0.17 Δ0) |
| F11 | d03 | 2 | 2026-10-18 10:55:30 | 760 | 5.0 | sweep 95 % | 76 | 4.05 (against μ0′: 1.49) |
| F7 | d04 | 2 | 2026-10-18 17:45:30 | 600 | 19.9 | block 10 % | 48 | +0.157 (+0.55 Δ0) |
| F7 | d02 | 4 | 2026-10-19 22:30:50 | 370 | 22.5 | block 10 % | 37 | +0.152 (+0.53 Δ0) |
| F7 | d03 | 5 | 2026-10-20 22:23:10 | 300 | 29.0 | block 20 % | 28 | +0.108 (+0.38 Δ0) |
| F7 | d01 | 5 | 2026-10-21 03:22:50 | 3,200 | 38.4 | spikes 95 % | 318 | +0.759 (+2.64 Δ0) |
| F7 | d01 | 5 | 2026-10-21 04:18:50 | 4,540 | 45.9 | block 30 % | 454 | +0.190 (+0.66 Δ0) |
| F7 | d04 | 7 | 2026-10-23 12:36:30 | 2,380 | 87.9 | diurnal 55 % | 238 | +0.373 (+1.30 Δ0) |
| F7 | d04 | 7 | 2026-10-23 13:17:10 | 3,540 | 96.7 | diurnal 81 % | 352 | +0.286 (+0.99 Δ0) |

### Day 11: the 22 episodes (the faulted node's two signals)

| ep | fault | load | node | F11 T_D continuous / restarted (s) | F11 k | F7-rel T_D continuous / restarted (s) | F7 k | time to trust, node (s) | curve movement F11 / F7 (Δ0) | other units' onsets in the fault F11 / F7 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | net | 60 | d01 | 18.2 / 18.2 | 13.0 | none / none | 66.8 | 76 | 0.13 / 0.03 | 0 / 0 |
| 2 | ddelay | 60 | d03 | none / none | 12.9 | 441.3 / 441.3 | 66.8 | 130 | 0.02 / 0.18 | 0 / 0 |
| 3 | disk | 60 | d04 | none / none | 12.9 | none / none | 66.8 | — | 0.05 / 0.00 | 0 / 0 |
| 4 | cpu_large | 60 | d05 | none / none | 12.8 | none / none | 62.1 | — | 0.06 / 0.00 | 0 / 0 |
| 5 | net | 60 | d02 | 16.0 / 16.0 | 12.8 | none / none | 62.1 | 75 | 0.05 / 0.01 | 0 / 0 |
| 6 | cpu | 60 | d01 | none / none | 20.6 | none / none | 61.9 | — | 0.04 / 0.06 | 0 / 0 |
| 7 | ddelay | 60 | d04 | none / none | 20.5 | 526.1 / 526.1 | 62.1 | 195 | 0.02 / 0.03 | 0 / 0 |
| 8 | disk | 60 | d05 | none / none | 20.5 | none / none | 62.1 | — | 0.03 / 0.00 | 0 / 0 |
| 9 | cpu | 60 | d03 | none / none | 19.9 | none / none | 65.1 | — | 0.03 / 0.01 | 0 / 0 |
| 10 | cpu_large | 60 | d06 | none / none | 19.6 | none / none | 64.0 | — | 0.03 / 0.01 | 0 / 0 |
| 11 | net | 85 | d01 | 22.7 / 22.7 | 19.6 | none / none | 64.0 | 70 | 0.03 / 0.04 | 0 / 0 |
| 12 | ddelay | 85 | d03 | none / none | 19.5 | 641.8 / 641.8 | 63.8 | 671 | 0.03 / 0.09 | 0 / 0 |
| 13 | disk | 85 | d04 | none / none | 18.8 | none / none | 63.0 | — | 0.04 / 0.01 | 0 / 0 |
| 14 | net | 85 | d02 | 26.9 / 26.9 | 18.8 | none / none | 63.0 | 66 | 0.01 / 0.01 | 0 / 0 |
| 15 | cpu | 85 | d01 | none / none | 27.2 | none / none | 63.0 | — | 0.01 / 0.04 | 0 / 0 |
| 16 | ddelay | 85 | d04 | none / none | 27.2 | 589.9 / 589.9 | 63.0 | 139 | 0.02 / 0.02 | 0 / 0 |
| 17 | disk | 85 | d05 | none / none | 27.3 | none / none | 62.8 | — | 0.07 / 0.01 | 0 / 0 |
| 18 | cpu | 85 | d03 | none / none | 25.9 | none / none | 62.0 | — | 0.02 / 0.02 | 0 / 0 |
| 19 | mem | 60 | d02 | none / none | 25.9 | none / none | 62.0 | — | 0.03 / 0.02 | 0 / 0 |
| 20 | mem | 60 | d06 | none / none | 25.4 | none / none | 62.0 | — | 0.04 / 0.02 | 0 / 0 |
| 21 | mem | 85 | d02 | none / none | 25.2 | none / none | 62.3 | — | 0.01 / 0.01 | 0 / 0 |
| 22 | mem | 85 | d06 | none / none | 25.2 | none / none | 62.3 | — | 0.01 / 0.01 | 0 / 0 |

The eight claimed faults:

| ep | signal | load | node | k | T_D continuous (s) | restarted (s) | comparator, continuous capped / restarted (s) | φ at onset | mean gain (φ per interval) | rows with evidence | mean μ0′/μ0 in the fault | time to trust: signal (s) | comparator, capped (s) | curve movement, largest (Δ0) | for scale: the hour before the onset (Δ0) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | F11 | 60 | d01 | 13.0 | 18.2 | 18.2 | 28.2 / 28.2 | 0.0 | 9.13 | 91 of 91 | 1.30 | 76 | 66 | 0.134 | 0.160 |
| 2 | F7 | 60 | d03 | 66.8 | 441.3 | 441.3 | none / none | 0.0 | 1.33 | 92 of 92 |  | 130 | — | 0.182 | 0.005 |
| 5 | F11 | 60 | d02 | 12.8 | 16.0 | 16.0 | 26.0 / 26.0 | 0.0 | 10.54 | 91 of 91 | 1.05 | 75 | 75 | 0.047 | 0.041 |
| 7 | F7 | 60 | d04 | 62.1 | 526.1 | 526.1 | none / none | 0.0 | 1.19 | 91 of 91 |  | 195 | — | 0.028 | 0.011 |
| 11 | F11 | 85 | d01 | 19.6 | 22.7 | 22.7 | 22.7 / 22.7 | 0.0 | 8.48 | 91 of 91 | 1.02 | 70 | 30 | 0.026 | 0.008 |
| 12 | F7 | 85 | d03 | 63.8 | 641.8 | 641.8 | none / none | 0.0 | 0.97 | 91 of 91 |  | 671 | — | 0.090 | 0.021 |
| 14 | F11 | 85 | d02 | 18.8 | 26.9 | 26.9 | 26.9 / 26.9 | 0.0 | 7.57 | 91 of 91 | 1.08 | 66 | 46 | 0.013 | 0.033 |
| 16 | F7 | 85 | d04 | 63.0 | 589.9 | 589.9 | none / none | 0.2 | 1.04 | 91 of 91 |  | 139 | — | 0.021 | 0.007 |

For scale (stage `scale`): the same measure between consecutive hourly refits, at the rows of the hour the newer one governs, every unit (largest change over the hour's rows, in Δ0):

| signal | days | unit-hours | median | 90th percentile | largest | above 0.1 Δ0 |
| --- | --- | --- | --- | --- | --- | --- |
| F11 | 4–6 | 432 | 0.083 | 0.400 | 7.93 | 44 % |
| F11 | 7–10 | 576 | 0.059 | 0.228 | 30.01 | 28 % |
| F11 | 11 | 96 | 0.024 | 0.105 | 0.17 | 11 % |
| F7 | 4–6 | 432 | 0.013 | 0.069 | 9.24 | 5 % |
| F7 | 7–10 | 576 | 0.013 | 0.064 | 0.25 | 4 % |
| F7 | 11 | 96 | 0.008 | 0.032 | 0.09 | 0 % |

### Scope: what the window held

| days | scheduled rows | excluded | false-alarm-set rows | of them flagged transient |
| --- | --- | --- | --- | --- |
| 2–10 | 466,463 | 21,270 (4.6 %) | 445,192 | 68,370 (15.4 %) |
| 7–10 | 207,348 | 9,480 (4.6 %) | 197,868 | 30,414 (15.4 %) |

The windows in force on days 7–10: F11 25,920–25,920 rows, transient share mean 15.3 % (14.9–15.9 %); F7 25,920–25,920 rows, transient share mean 15.3 % (14.9–15.9 %).


## Trade-off: alarms per pair-week on days 7–10 against the median detection time of the claimed faults

| W | m | signal | k on days 7–10 (min–max) | onsets days 7–10 | per pair-week | claimed faults within 600 s | median T_D continuous (s) | T_D continuous (s) | restarted (s) | onsets days 2–3 / 4–6 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 8,640 | 0.5 | F11 | 5.0–5.0 | 31 | 9.50 | 4 of 4 | 14.3 | 8.2 / 16.0 / 12.7 / 16.9 | 8.2 / 16.0 / 12.7 / 16.9 | 1 / 14 |
| 8,640 | 0.5 | F7 | 5.0–5.1 | 75 | 23.06 | 4 of 4 | 40.8 | 31.3 / 56.1 / 31.8 / 49.9 | 31.3 / 56.1 / 31.8 / 49.9 | 14 / 29 |
| 8,640 | 0.75 | F11 | 5.0–7.5 | 19 | 5.82 | 4 of 4 | 19.3 | 8.2 / 16.0 / 22.7 / 26.9 | 8.2 / 16.0 / 22.7 / 26.9 | 1 / 4 |
| 8,640 | 0.75 | F7 | 5.0–8.7 | 44 | 13.53 | 4 of 4 | 40.8 | 31.3 / 56.1 / 31.8 / 49.9 | 31.3 / 56.1 / 31.8 / 49.9 | 8 / 17 |
| 8,640 | 1 | F11 | 6.0–10.3 | 7 | 2.14 | 4 of 4 | 20.4 | 18.2 / 16.0 / 22.7 / 26.9 | 18.2 / 16.0 / 22.7 / 26.9 | 1 / 4 |
| 8,640 | 1 | F7 | 8.9–36.2 | 14 | 4.31 | 4 of 4 | 75.8 | 61.3 / 86.1 / 71.8 / 79.9 | 61.3 / 86.1 / 71.8 / 79.9 | 6 / 13 |
| 8,640 | 1.25 | F11 | 7.5–12.9 | 3 | 0.92 | 4 of 4 | 20.4 | 18.2 / 16.0 / 22.7 / 36.9 | 18.2 / 16.0 / 22.7 / 36.9 | 1 / 2 |
| 8,640 | 1.25 | F7 | 11.6–53.4 | 9 | 2.77 | 4 of 4 | 98.9 | 71.3 / 106.1 / 91.8 / 109.9 | 71.3 / 106.1 / 91.8 / 109.9 | 4 / 5 |
| 8,640 | 1.5 | F11 | 9.0–15.5 | 1 | 0.31 | 4 of 4 | 29.3 | 18.2 / 26.0 / 32.7 / 46.9 | 18.2 / 26.0 / 32.7 / 46.9 | 1 / 3 |
| 8,640 | 1.5 | F7 | 13.7–62.2 | 6 | 1.85 | 4 of 4 | 223.9 | 131.3 / 206.1 / 241.8 / 269.9 | 131.3 / 206.1 / 241.8 / 269.9 | 3 / 3 |
| 8,640 | 2 | F11 | 12.0–20.6 | 0 | 0.00 | 4 of 4 | 59.3 | 28.2 / 46.0 / 72.7 / 126.9 | 28.2 / 46.0 / 72.7 / 126.9 | 1 / 1 |
| 8,640 | 2 | F7 | 18.3–138.8 | 4 | 1.23 | 4 of 4 | 468.9 | 181.3 / 346.1 / 591.8 / 599.9 | 181.3 / 346.1 / 591.8 / 599.9 | 1 / 3 |
| 8,640 | 3 | F11 | 17.9–31.0 | 0 | 0.00 | 3 of 4 | 219.3 | 38.2 / 76.0 / 362.7 / 796.9 | 38.2 / 76.0 / 362.7 / 796.9 | 1 / 0 |
| 8,640 | 3 | F7 | 27.2–250.8 | 1 | 0.31 | 1 of 4 | none | 271.3 / 666.1 / none / none | 271.3 / 666.1 / none / none | 0 / 2 |
| 25,920 | 0.5 | F11 | 5.0–6.2 | 28 | 8.56 | 4 of 4 | 10.4 | 8.2 / 6.0 / 12.7 / 16.9 | 8.2 / 6.0 / 12.7 / 16.9 | 1 / 5 |
| 25,920 | 0.5 | F7 | 7.4–25.3 | 27 | 8.27 | 4 of 4 | 45.6 | 41.3 / 66.1 / 31.8 / 49.9 | 41.3 / 66.1 / 31.8 / 49.9 | 10 / 9 |
| 25,920 | 0.75 | F11 | 7.2–9.3 | 4 | 1.22 | 4 of 4 | 17.5 | 18.2 / 16.0 / 22.7 / 16.9 | 18.2 / 16.0 / 22.7 / 16.9 | 1 / 3 |
| 25,920 | 0.75 | F7 | 21.1–40.8 | 18 | 5.51 | 4 of 4 | 165.8 | 151.3 / 206.1 / 151.8 / 179.9 | 151.3 / 206.1 / 151.8 / 179.9 | 6 / 5 |
| 25,920 | 1 | F11 | 9.6–12.5 | 0 | 0.00 | 4 of 4 | 20.4 | 18.2 / 16.0 / 22.7 / 26.9 | 18.2 / 16.0 / 22.7 / 26.9 | 1 / 0 |
| 25,920 | 1 | F7 | 37.7–56.6 | 12 | 3.67 | 4 of 4 | 310.8 | 281.3 / 366.1 / 301.8 / 319.9 | 281.3 / 366.1 / 301.8 / 319.9 | 5 / 4 |
| 25,920 | 1.25 | F11 | 12.0–15.6 | 0 | 0.00 | 4 of 4 | 20.4 | 18.2 / 16.0 / 22.7 / 26.9 | 18.2 / 16.0 / 22.7 / 26.9 | 1 / 0 |
| 25,920 | 1.25 | F7 | 65.9–100.9 | 2 | 0.61 | 3 of 4 | 558.0 | 441.3 / 526.1 / 641.8 / 589.9 | 441.3 / 526.1 / 641.8 / 589.9 | 4 / 4 |
| 25,920 | 1.5 | F11 | 14.4–18.7 | 0 | 0.00 | 4 of 4 | 30.4 | 28.2 / 26.0 / 32.7 / 46.9 | 28.2 / 26.0 / 32.7 / 46.9 | 1 / 0 |
| 25,920 | 1.5 | F7 | 79.6–204.6 | 2 | 0.61 | 1 of 4 | 783.0 | 551.3 / 666.1 / none / 899.9 | 551.3 / 666.1 / none / 899.9 | 3 / 4 |
| 25,920 | 2 | F11 | 19.0–25.0 | 0 | 0.00 | 4 of 4 | 54.3 | 28.2 / 36.0 / 72.7 / 126.9 | 28.2 / 36.0 / 72.7 / 126.9 | 1 / 0 |
| 25,920 | 2 | F7 | 105.1–454.8 | 0 | 0.00 | 0 of 4 | none | 771.3 / none / none / none | 771.3 / none / none / none | 1 / 1 |
| 25,920 | 3 | F11 | 28.6–37.4 | 0 | 0.00 | 3 of 4 | 204.3 | 38.2 / 66.0 / 342.7 / 816.9 | 38.2 / 66.0 / 342.7 / 816.9 | 1 / 0 |
| 25,920 | 3 | F7 | 157.7–682.1 | 0 | 0.00 | 0 of 4 | none | none / none / none / none | none / none / none / none | 0 / 1 |

The frozen design's curve over k (frozen curves; F11 with the A1 adjustment; uncapped; T_D restarted at each baseline):

| signal | k | alarms days 7–10 | per pair-week | claimed faults detected | median T_D (s) | T_D (s) |
| --- | --- | --- | --- | --- | --- | --- |
| F11 | 2 | 276 | 84.38 | 4 of 4 | 6.4 | 8.2 / 6.0 / 2.7 / 6.9 |
| F11 | 3 | 155 | 47.39 | 4 of 4 | 6.4 | 8.2 / 6.0 / 2.7 / 6.9 |
| F11 | 5 | 48 | 14.68 | 4 of 4 | 7.5 | 8.2 / 6.0 / 12.7 / 6.9 |
| F11 | 7 | 26 | 7.95 | 4 of 4 | 7.5 | 8.2 / 6.0 / 12.7 / 6.9 |
| F11 | 10 | 11 | 3.36 | 4 of 4 | 14.3 | 18.2 / 16.0 / 12.7 / 6.9 |
| F11 | 15 | 1 | 0.31 | 4 of 4 | 16.4 | 18.2 / 16.0 / 12.7 / 16.9 |
| F11 | 20 | 0 | 0.00 | 4 of 4 | 16.4 | 18.2 / 16.0 / 12.7 / 16.9 |
| F11 | 24.6 | 0 | 0.00 | 4 of 4 | 26.4 | 28.2 / 26.0 / 22.7 / 26.9 |
| F11 | 30 | 0 | 0.00 | 4 of 4 | 26.4 | 28.2 / 26.0 / 22.7 / 26.9 |
| F11 | 40 | 0 | 0.00 | 4 of 4 | 36.4 | 38.2 / 36.0 / 22.7 / 36.9 |
| F11 | 50 | 0 | 0.00 | 4 of 4 | 37.5 | 38.2 / 46.0 / 32.7 / 36.9 |
| F11 | 75 | 0 | 0.00 | 4 of 4 | 57.5 | 58.2 / 66.0 / 42.7 / 56.9 |
| F11 | 100 | 0 | 0.00 | 4 of 4 | 76.4 | 78.2 / 76.0 / 62.7 / 76.9 |
| F11 | 150 | 0 | 0.00 | 4 of 4 | 106.4 | 108.2 / 106.0 / 92.7 / 106.9 |
| F11 | 183.3 | 0 | 0.00 | 4 of 4 | 131.4 | 138.2 / 136.0 / 102.7 / 126.9 |
| F11 | 200 | 0 | 0.00 | 4 of 4 | 141.4 | 148.2 / 146.0 / 112.7 / 136.9 |
| F7 | 2 | 575 | 176.21 | 4 of 4 | 13.9 | 11.3 / 16.1 / 11.8 / 19.9 |
| F7 | 3 | 262 | 80.29 | 4 of 4 | 13.9 | 11.3 / 16.1 / 11.8 / 19.9 |
| F7 | 5 | 102 | 31.26 | 4 of 4 | 25.8 | 21.3 / 36.1 / 21.8 / 29.9 |
| F7 | 7 | 68 | 20.84 | 4 of 4 | 38.9 | 31.3 / 46.1 / 31.8 / 49.9 |
| F7 | 10 | 38 | 11.64 | 4 of 4 | 58.9 | 51.3 / 66.1 / 51.8 / 69.9 |
| F7 | 15 | 22 | 6.74 | 4 of 4 | 83.9 | 71.3 / 96.1 / 71.8 / 99.9 |
| F7 | 20 | 12 | 3.68 | 4 of 4 | 113.9 | 101.3 / 126.1 / 101.8 / 129.9 |
| F7 | 24.6 | 13 | 3.98 | 4 of 4 | 138.9 | 121.3 / 156.1 / 121.8 / 159.9 |
| F7 | 30 | 13 | 3.98 | 4 of 4 | 168.9 | 151.3 / 186.1 / 151.8 / 189.9 |
| F7 | 40 | 9 | 2.76 | 4 of 4 | 228.9 | 211.3 / 246.1 / 211.8 / 249.9 |
| F7 | 50 | 5 | 1.53 | 4 of 4 | 283.9 | 261.3 / 306.1 / 261.8 / 319.9 |
| F7 | 75 | 4 | 1.23 | 4 of 4 | 423.9 | 391.3 / 456.1 / 391.8 / 479.9 |
| F7 | 100 | 5 | 1.53 | 4 of 4 | 573.9 | 521.3 / 616.1 / 531.8 / 629.9 |
| F7 | 150 | 1 | 0.31 | 2 of 4 | none | 791.3 / none / 791.8 / none |
| F7 | 183.3 | 1 | 0.31 | 0 of 4 | none | none / none / none / none |
| F7 | 200 | 1 | 0.31 | 0 of 4 | none | none / none / none / none |

## The comparators' alarm onsets on days 7–10 (PLAN §14)

Uncapped:

| signal | unit | day | onset (UTC) | suspected (s) | k | step | rows with evidence | size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F7 | d04 | 7 | 2026-10-23 12:46:00 | 12,690 | 183.3 | diurnal 70 % | 1267 | +0.116 (+0.40 Δ0) |

Capped at k + 5:

| signal | unit | day | onset (UTC) | suspected (s) | k | step | rows with evidence | size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F7 | d04 | 7 | 2026-10-23 12:46:00 | 5,450 | 183.3 | diurnal 70 % | 543 | +0.318 (+1.10 Δ0) |


Run time and peak resident memory per run (the 13 runs other than W = 8,640, m = 1.25 ran side by side on 12 cores): 8,640 × 0.5: 591 s, 0.28 GB; 8,640 × 0.75: 597 s, 0.28 GB; 8,640 × 1: 575 s, 0.26 GB; 8,640 × 1.25: 121 s, 0.26 GB; 8,640 × 1.5: 575 s, 0.26 GB; 8,640 × 2: 576 s, 0.26 GB; 8,640 × 3: 577 s, 0.26 GB; 25,920 × 0.5: 1047 s, 0.30 GB; 25,920 × 0.75: 1041 s, 0.27 GB; 25,920 × 1: 1040 s, 0.27 GB; 25,920 × 1.25: 1040 s, 0.27 GB; 25,920 × 1.5: 1038 s, 0.27 GB; 25,920 × 2: 1040 s, 0.28 GB; 25,920 × 3: 1038 s, 0.28 GB.

