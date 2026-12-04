# EXPLORE-18: the revised dynamic design — tables (killtest archive, arm `shared`, 3 nodes)

Generated 2026-12-04 00:15:30 UTC by `sigphi/tests/x17_rd.py report` from 4 runs (RD+R7 m=1.25, RD+R7 m=1.5, RD+R7 m=1, RD+R7 m=2). Exploratory, decides nothing.

- `replication_frozen_killtest_shared.json`: identical (10 s, peak 0.67 GB).
- `replication_frozen_killtest_dedicated.json`: identical (10 s, peak 0.67 GB).
- `replication_frozen_killtest_shared.json`: identical (10 s, peak 0.67 GB).

## One change at a time against C1 (m = 1.25)

| run | signal | transitions days 4–7 | per unit | suspected time days 4–7 (s) | share | k in force, median per node, days 4–7 | day 8 | T_D of the claimed faults (s) | I1 / I2 / I3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| RD+R7 | F11 | 0 | 0 / 0 / 0 | 0 | 0.000 % | 17.9 / 12.9 / 5.0 | 17.7 / 10.3 / 5.9 | 193.9 / 35.0 / 48.3 / 42.8 | holds / holds / holds |
| RD+R7 | F7-rel | 32 | 28 / 1 / 3 | 58,280 | 5.948 % | 13.2 / 13.1 / 15.5 | 17.0 / 19.8 / 19.8 | 276.2 | holds / holds / holds |

## The bar (PLAN §3 item 5) for RD+R7 at m = 1.25

| signal | D1: claimed faults within the limit | D2: S-transitions days 4–7, at most C1's | D2: suspected-time share at most 1 % |
| --- | --- | --- | --- |
| F11 | 193.9 / 35.0 / 48.3 / 42.8 s against 60 s: NOT met | 0 against 3: met | 0.000 %: met |
| F7-rel | 276.2 s against 600 s: met | 32 against 9: NOT met | 5.948 %: NOT met |

D3: I1 holds, I2 holds, I3 holds.

## RD+R7 (all changes), m = 1.25

154 refits; run 52 s (the hourly fits 51 s); peak resident memory 0.20 GB. Changes: R1, R2, R3, R4, R5, R6; windows {'F11': 25920, 'F7': 8640}; peer minimum 2.

### Measures (PLAN §2)

| signal | days | S-transitions | per day | per unit | exposure (rows) | node-days | λ_M (per node-day) | suspected time (s) | mean (s) | share | P_A | at design size | transitions without them |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 2–3 | 4 | 4 / 0 | 2 / 2 / 0 | 42,048 | 4.87 | 0.822 | 770 | 192 | 0.183 % | 0.99817 | 0 | 4 |
| F11 | 4–7 | 0 | 0 / 0 / 0 / 0 | 0 / 0 / 0 | 98,911 | 11.45 | 0.000 | 0 | — | 0.000 % | 1.00000 | 0 | 0 |
| F7-rel | 2–3 | 17 | 4 / 13 | 7 / 1 / 9 | 41,172 | 4.77 | 3.567 | 19,620 | 1,154 | 4.765 % | 0.95235 | 5 | 12 |
| F7-rel | 4–7 | 32 | 19 / 1 / 9 / 3 | 28 / 1 / 3 | 97,977 | 11.34 | 2.822 | 58,280 | 1,897 | 5.948 % | 0.94052 | 15 | 17 |

### The threshold in force (per node; min / median / max over the hourly refits)

| signal | days | n01 | n02 | n03 | the rule's pooled k (max over units) |
| --- | --- | --- | --- | --- | --- |
| F11 | 2–3 | 5.0 / 11.8 / 17.2 | 5.0 / 7.0 / 9.3 | 5.0 / 5.0 / 5.0 | 5.0 / 11.8 / 17.2 |
| F11 | 4–7 | 14.8 / 17.9 / 22.5 | 10.0 / 12.9 / 16.3 | 5.0 / 5.0 / 5.3 | 14.8 / 17.9 / 22.5 |
| F11 | day 8 | 17.5 / 17.7 / 18.6 | 10.3 / 10.3 / 10.3 | 5.3 / 5.9 / 6.8 | 17.5 / 17.7 / 18.6 |
| F7-rel | 2–3 | 5.0 / 9.4 / 22.8 | 5.0 / 10.0 / 11.6 | 5.0 / 10.3 / 12.1 | 5.0 / 10.9 / 22.8 |
| F7-rel | 4–7 | 10.8 / 13.2 / 18.7 | 10.0 / 13.1 / 17.6 | 10.3 / 15.5 / 61.4 | 10.8 / 17.1 / 61.4 |
| F7-rel | day 8 | 16.4 / 17.0 / 17.6 | 17.6 / 19.8 / 19.8 | 17.1 / 19.8 / 20.7 | 19.2 / 19.8 / 20.7 |

### F7-rel: the standardised design shift d in force (per node, over the rows with evidence: min / median / max; share of rows with d above 3)

| days | n01 | n02 | n03 | largest clip | rows with d from 6 |
| --- | --- | --- | --- | --- | --- |
| 2–3 | 0.84 / 1.50 / 2.67; 0.0 % | 0.37 / 1.40 / 2.72; 0.0 % | 0.56 / 1.25 / 2.02; 0.0 % | 3.00 | 0 |
| 4–7 | 0.55 / 1.10 / 1.76; 0.0 % | 0.24 / 1.07 / 1.57; 0.0 % | 0.33 / 0.86 / 1.37; 0.0 % | 3.00 | 0 |
| day 8 | 0.50 / 0.89 / 1.37; 0.0 % | 0.37 / 0.76 / 1.02; 0.0 % | 0.44 / 0.89 / 1.28; 0.0 % | 3.00 | 0 |

R3 floors set: 1 (F7-rel n03 2026-10-07 05:16:10 φ 32.8, rule k 22.8 → 33.8).

Node suspicions: 57 closed, 8 of them within 300 s (rows returned), 0 open at the end. Rows never trusted: n01 6,717, n02 841, n03 3,148.

### Every suspicion on the healthy days

| signal | unit | day | onset (UTC) | suspected (s) | k | step | rows with evidence | size | at design size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F7-rel | n02 | 2 | 2026-10-03 05:47:30 | 1,080 | 8.7 | block 40 % | 108 | +0.283 (+0.98 Δ0) |  |
| F11 | n01 | 2 | 2026-10-03 07:06:40 | 100 | 5.0 | block 90 % | 10 | 1.97 (against μ0′: 1.56) |  |
| F11 | n01 | 2 | 2026-10-03 09:04:50 | 150 | 7.5 | block 50 %, transient | 15 | 2.07 (against μ0′: 1.56) |  |
| F11 | n02 | 2 | 2026-10-03 09:13:50 | 150 | 5.6 | block 90 % | 15 | 3.07 (against μ0′: 1.47) |  |
| F7-rel | n03 | 2 | 2026-10-03 09:14:40 | 830 | 5.6 | block 90 % | 83 | +0.229 (+0.80 Δ0) |  |
| F11 | n02 | 2 | 2026-10-03 09:19:40 | 370 | 5.6 | block 90 % | 37 | 2.44 (against μ0′: 1.53) |  |
| F7-rel | n03 | 2 | 2026-10-03 11:33:00 | 440 | 5.6 | diurnal 55 % | 44 | +0.242 (+0.84 Δ0) |  |
| F7-rel | n03 | 2 | 2026-10-03 12:25:10 | 250 | 6.1 | diurnal 47 % | 25 | +0.203 (+0.71 Δ0) |  |
| F7-rel | n03 | 3 | 2026-10-04 00:15:50 | 1,350 | 11.9 | diurnal 26 % | 135 | +0.284 (+0.99 Δ0) |  |
| F7-rel | n03 | 3 | 2026-10-04 00:45:20 | 5,080 | 12.1 | diurnal 47 % | 508 | +0.438 (+1.52 Δ0) | yes |
| F7-rel | n03 | 3 | 2026-10-04 02:57:00 | 2,360 | 11.7 | block 40 % | 227 | +0.346 (+1.20 Δ0) | yes |
| F7-rel | n03 | 3 | 2026-10-04 04:49:40 | 4,230 | 10.9 | block 50 % | 395 | +0.309 (+1.08 Δ0) | yes |
| F7-rel | n01 | 3 | 2026-10-04 10:43:50 | 790 | 6.5 | sweep 90 % | 79 | +0.314 (+1.09 Δ0) | yes |
| F7-rel | n01 | 3 | 2026-10-04 11:00:50 | 570 | 6.5 | sweep 80 % | 57 | +0.465 (+1.62 Δ0) |  |
| F7-rel | n01 | 3 | 2026-10-04 12:42:00 | 80 | 6.4 | block 80 %, transient | 8 | +0.271 (+0.94 Δ0) |  |
| F7-rel | n01 | 3 | 2026-10-04 13:02:00 | 400 | 6.4 | block 60 % | 40 | +0.271 (+0.94 Δ0) |  |
| F7-rel | n03 | 3 | 2026-10-04 14:14:40 | 350 | 10.3 | block 40 % | 35 | +0.218 (+0.76 Δ0) |  |
| F7-rel | n03 | 3 | 2026-10-04 14:44:20 | 330 | 10.3 | block 90 % | 31 | +0.180 (+0.62 Δ0) |  |
| F7-rel | n01 | 3 | 2026-10-04 15:01:10 | 640 | 8.8 | block 95 % | 60 | +0.219 (+0.76 Δ0) |  |
| F7-rel | n01 | 3 | 2026-10-04 15:16:00 | 150 | 8.8 | block 70 % | 15 | +0.147 (+0.51 Δ0) |  |
| F7-rel | n01 | 3 | 2026-10-04 16:32:10 | 690 | 8.8 | block 80 % | 69 | +0.392 (+1.36 Δ0) | yes |
| F7-rel | n01 | 4 | 2026-10-04 21:25:00 | 1,420 | 10.8 | diurnal 63 % | 142 | +0.442 (+1.54 Δ0) | yes |
| F7-rel | n01 | 4 | 2026-10-04 22:02:00 | 1,560 | 10.8 | diurnal 76 %, transient | 156 | +0.431 (+1.50 Δ0) | yes |
| F7-rel | n01 | 4 | 2026-10-04 22:31:10 | 1,250 | 10.8 | diurnal 34 %, transient | 125 | +0.307 (+1.07 Δ0) | yes |
| F7-rel | n03 | 4 | 2026-10-05 05:07:30 | 880 | 10.7 | block 40 % | 88 | +0.194 (+0.68 Δ0) |  |
| F7-rel | n01 | 4 | 2026-10-05 06:36:10 | 1,160 | 10.8 | block 80 % | 116 | +0.360 (+1.25 Δ0) | yes |
| F7-rel | n01 | 4 | 2026-10-05 07:10:50 | 540 | 10.8 | block 70 % | 54 | +0.270 (+0.94 Δ0) |  |
| F7-rel | n01 | 4 | 2026-10-05 08:04:10 | 1,330 | 10.8 | block 80 % | 133 | +0.557 (+1.94 Δ0) | yes |
| F7-rel | n01 | 4 | 2026-10-05 08:36:00 | 1,230 | 10.8 | block 90 % | 123 | +0.444 (+1.54 Δ0) | yes |
| F7-rel | n01 | 4 | 2026-10-05 08:59:00 | 580 | 10.8 | block 95 % | 58 | +0.410 (+1.43 Δ0) |  |
| F7-rel | n01 | 4 | 2026-10-05 09:32:00 | 940 | 10.8 | block 60 % | 94 | +0.207 (+0.72 Δ0) |  |
| F7-rel | n01 | 4 | 2026-10-05 10:32:10 | 400 | 10.8 | spikes 95 % | 40 | +0.230 (+0.80 Δ0) |  |
| F7-rel | n01 | 4 | 2026-10-05 10:41:30 | 1,300 | 10.8 | spikes 40 % | 128 | +0.239 (+0.83 Δ0) |  |
| F7-rel | n01 | 4 | 2026-10-05 12:16:30 | 2,490 | 10.8 | block 50 % | 188 | +0.284 (+0.99 Δ0) |  |
| F7-rel | n01 | 4 | 2026-10-05 13:01:50 | 3,030 | 10.8 | burst 40 % | 123 | +0.276 (+0.96 Δ0) |  |
| F7-rel | n01 | 4 | 2026-10-05 15:03:00 | 540 | 10.8 | block 50 %, transient | 54 | +0.247 (+0.86 Δ0) |  |
| F7-rel | n01 | 4 | 2026-10-05 16:02:10 | 2,560 | 10.8 | block 70 % | 244 | +0.445 (+1.55 Δ0) | yes |
| F7-rel | n01 | 4 | 2026-10-05 16:46:50 | 60 | 10.8 | block 5 %, transient | 6 | +0.119 (+0.41 Δ0) |  |
| F7-rel | n01 | 4 | 2026-10-05 17:02:20 | 2,830 | 10.8 | block 10 %, transient | 264 | +0.326 (+1.13 Δ0) | yes |
| F7-rel | n01 | 4 | 2026-10-05 18:03:20 | 560 | 10.8 | block 95 % | 56 | +0.237 (+0.82 Δ0) |  |
| F7-rel | n02 | 5 | 2026-10-06 11:00:10 | 820 | 10.7 | sweep 80 % | 82 | +0.273 (+0.95 Δ0) |  |
| F7-rel | n01 | 6 | 2026-10-06 23:04:00 | 2,570 | 14.6 | diurnal 34 % | 257 | +0.269 (+0.93 Δ0) |  |
| F7-rel | n01 | 6 | 2026-10-07 02:05:30 | 4,350 | 13.8 | repair 50 % | 413 | +0.371 (+1.29 Δ0) | yes |
| F7-rel | n01 | 6 | 2026-10-07 04:02:00 | 450 | 14.1 | block 95 % | 45 | +0.237 (+0.82 Δ0) |  |
| F7-rel | n03 | 6 | 2026-10-07 05:16:30 | 7,200 | 33.8 | block 50 % | 696 | +0.326 (+1.13 Δ0) | yes |
| F7-rel | n01 | 6 | 2026-10-07 08:05:50 | 6,460 | 15.8 | burst 40 % | 646 | +0.470 (+1.64 Δ0) | yes |
| F7-rel | n01 | 6 | 2026-10-07 09:56:30 | 4,720 | 15.8 | block 70 % | 468 | +0.489 (+1.70 Δ0) | yes |
| F7-rel | n01 | 6 | 2026-10-07 12:06:10 | 2,860 | 15.8 | sweep 80 %, transient | 279 | +0.421 (+1.46 Δ0) | yes |
| F7-rel | n01 | 6 | 2026-10-07 13:07:00 | 220 | 15.8 | block 40 % | 19 | +0.150 (+0.52 Δ0) |  |
| F7-rel | n03 | 6 | 2026-10-07 14:46:10 | 380 | 15.4 | block 5 % | 38 | +0.227 (+0.79 Δ0) |  |
| F7-rel | n01 | 7 | 2026-10-07 22:37:20 | 1,330 | 15.9 | block 90 % | 133 | +0.263 (+0.92 Δ0) |  |
| F7-rel | n01 | 7 | 2026-10-08 02:37:50 | 2,190 | 16.6 | sweep 70 % | 219 | +0.316 (+1.10 Δ0) | yes |
| F7-rel | n01 | 7 | 2026-10-08 07:06:50 | 2,490 | 16.8 | block 90 % | 249 | +0.460 (+1.60 Δ0) | yes |

### day 8: the episodes (the faulted node's two signals)

| ep | fault | load | node | claimed | F11 T_D (s) | F11 k | F7-rel T_D (s) | F7 k | time to trust F11 / F7-rel / node (s) | other units' onsets in the fault F11 / F7 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | cpu | 30 | n02 |  | none | 10.3 | none | 17.6 | — / — / — | 0 / 0 |
| 2 | cpu | 60 | n02 |  | none | 10.3 | none | 19.8 | — / — / — | 0 / 0 |
| 3 | cpu_large | 60 | n02 |  | none | 10.3 | none | 19.8 | — / — / — | 0 / 0 |
| 4 | disk | 30 | n02 |  | none | 10.3 | none | 19.8 | — / — / — | 0 / 0 |
| 5 | disk | 60 | n02 |  | none | 10.3 | none | 19.8 | — / — / — | 0 / 0 |
| 6 | disk | 85 | n02 |  | none | 10.3 | none | 19.8 | — / — / — | 0 / 0 |
| 7 | ddelay | 60 | n02 | F7-rel | none | 10.3 | 276.2 | 19.8 | — / 2,375 / 2,375 | 0 / 0 |
| 8 | net | 30 | n02 | F11 | 193.9 | 10.3 | in S at onset | 19.8 | 62 / 442 / 442 | 0 / 0 |
| 9 | net | 60 | n02 | F11 | 35.0 | 10.3 | none | 19.8 | 54 / — / 54 | 0 / 0 |
| 10 | net | 85 | n02 | F11 | 48.3 | 10.3 | none | 19.8 | 86 / — / 86 | 0 / 0 |
| 11 | cpu | 60 | n03 |  | none | 6.8 | none | 19.9 | — / — / — | 0 / 0 |
| 12 | disk | 60 | n03 |  | none | 6.8 | none | 19.9 | — / — / — | 0 / 0 |
| 13 | net | 60 | n03 | F11 | 42.8 | 6.8 | none | 20.6 | 71 / — / 71 | 0 / 0 |
| 14 | cpu | 85 | n02 |  | none | 10.3 | none | 19.8 | — / — / — | 0 / 0 |
| 15 | mem | 30 | n02 |  | none | 10.3 | none | 19.8 | — / — / — | 0 / 0 |
| 16 | mem | 60 | n02 |  | none | 10.3 | none | 19.8 | — / — / — | 0 / 0 |
| 17 | mem | 85 | n02 |  | none | 10.3 | none | 19.8 | — / — / — | 0 / 0 |
| 18 | mem | 60 | n03 |  | none | 6.8 | none | 17.1 | — / — / — | 0 / 0 |

The claimed faults:

| ep | signal | load | node | T_D (s) | limit (s) | k at onset | φ at the fault's start | time to trust, signal (s) | node suspicion (s) | k at the first refit after the re-arm | ratio (I3: at most 1.25) | faulted rows in later windows |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 7 | F7-rel | 60 | n02 | 276.2 | 300 | 19.8 | 2.4 | 2,375 | 2,400 | 19.8 | 1.000 | 0 |
| 8 | F11 | 30 | n02 | 193.9 | 60 | 10.3 | 0.0 | 62 | 2,400 | 10.3 | 1.000 | 0 |
| 9 | F11 | 60 | n02 | 35.0 | 60 | 10.3 | 0.0 | 54 | 320 | 10.3 | 1.000 | 0 |
| 10 | F11 | 85 | n02 | 48.3 | 60 | 10.3 | 0.0 | 86 | 340 | 10.3 | 1.000 | 0 |
| 13 | F11 | 60 | n03 | 42.8 | 60 | 6.8 | 0.0 | 71 | 330 | 6.8 | 1.000 | 0 |

### The checks on the rules

- **I1** holds: 49 long node suspicions (or open at the end); no row between an excursion's start and the re-arm is in a later window or record.
- **I2** holds: 0 onsets fall on a first row after a refit; φ rose on each.
- **I3** holds: ep 7 F7-rel k 19.8 → 19.8 (×1.000); ep 8 F11 k 10.3 → 10.3 (×1.000); ep 9 F11 k 10.3 → 10.3 (×1.000); ep 10 F11 k 10.3 → 10.3 (×1.000); ep 13 F11 k 6.8 → 6.8 (×1.000)


## Trade-off: λ_M on days 4–7 against the median detection time of the claimed faults (RD)

| m | signal | k in force, median per node, days 4–7 | S-transitions days 4–7 | λ_M (per node-day) | share | median T_D (s) | T_D (s) | within the limit | I1 / I2 / I3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | F11 | 14.4 / 10.2 / 5.0 | 0 | 0.000 | 0.000 % | 35.5 | 163.9 / 25.0 / 28.3 / 42.8 | 3 of 4 | holds / holds / holds |
| 1 | F7-rel | 11.1 / 9.9 / 12.2 | 47 | 4.145 | 7.412 % | 76.2 | 76.2 | 1 of 1 | holds / holds / holds |
| 1.25 | F11 | 17.9 / 12.9 / 5.0 | 0 | 0.000 | 0.000 % | 45.5 | 193.9 / 35.0 / 48.3 / 42.8 | 3 of 4 | holds / holds / holds |
| 1.25 | F7-rel | 13.2 / 13.1 / 15.5 | 32 | 2.822 | 5.948 % | 276.2 | 276.2 | 1 of 1 | holds / holds / holds |
| 1.5 | F11 | 22.0 / 15.6 / 5.0 | 0 | 0.000 | 0.000 % | 86.6 | 223.9 / 75.0 / 98.3 / 52.8 | 1 of 4 | holds / holds / holds |
| 1.5 | F7-rel | 21.7 / 15.8 / 32.0 | 21 | 1.851 | 4.063 % | none | none | 0 of 1 | holds / holds / holds |
| 2 | F11 | 29.4 / 21.4 / 5.0 | 0 | 0.000 | 0.000 % | 106.6 | 293.9 / 85.0 / 128.3 / 82.8 | 0 of 4 | holds / holds / holds |
| 2 | F7-rel | 96.1 / 46.4 / 36.2 | 6 | 0.528 | 1.672 % | none | none | 0 of 1 | holds / holds / holds |

Run time and peak resident memory per run: RD+R7 m=1.25: 52 s, 0.20 GB; RD+R7 m=1.5: 93 s, 0.19 GB; RD+R7 m=1: 93 s, 0.20 GB; RD+R7 m=2: 93 s, 0.20 GB.

