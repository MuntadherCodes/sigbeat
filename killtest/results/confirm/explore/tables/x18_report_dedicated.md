# EXPLORE-18: the revised dynamic design — tables (killtest archive, arm `dedicated`, 3 nodes)

Generated 2026-12-04 00:15:29 UTC by `sigphi/tests/x17_rd.py report` from 4 runs (RD+R7 m=1.25, RD+R7 m=1.5, RD+R7 m=1, RD+R7 m=2). Exploratory, decides nothing.

- `replication_frozen_killtest_dedicated.json`: identical (10 s, peak 0.67 GB).
- `replication_frozen_killtest_dedicated.json`: identical (10 s, peak 0.67 GB).
- `replication_frozen_killtest_shared.json`: identical (10 s, peak 0.67 GB).

## One change at a time against C1 (m = 1.25)

| run | signal | transitions days 4–7 | per unit | suspected time days 4–7 (s) | share | k in force, median per node, days 4–7 | day 8 | T_D of the claimed faults (s) | I1 / I2 / I3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| RD+R7 | F11 | 1 | 0 / 1 / 0 | 160 | 0.016 % | 13.6 / 17.1 / 11.8 | 14.3 / 25.5 / 11.8 | 35.0 / 31.1 / 26.8 / 13.6 | holds / holds / holds |
| RD+R7 | F7-rel | 9 | 6 / 2 / 1 | 2,620 | 0.270 % | 27.1 / 12.7 / 12.2 | 32.0 / 41.9 / 17.4 | 172.8 | holds / holds / holds |

## The bar (PLAN §3 item 5) for RD+R7 at m = 1.25

| signal | D1: claimed faults within the limit | D2: S-transitions days 4–7, at most C1's | D2: suspected-time share at most 1 % |
| --- | --- | --- | --- |
| F11 | 35.0 / 31.1 / 26.8 / 13.6 s against 60 s: met | 1 against 3: met | 0.016 %: met |
| F7-rel | 172.8 s against 600 s: met | 9 against 9: met | 0.270 %: met |

D3: I1 holds, I2 holds, I3 holds.

## RD+R7 (all changes), m = 1.25

154 refits; run 47 s (the hourly fits 45 s); peak resident memory 0.19 GB. Changes: R1, R2, R3, R4, R5, R6; windows {'F11': 25920, 'F7': 8640}; peer minimum 2.

### Measures (PLAN §2)

| signal | days | S-transitions | per day | per unit | exposure (rows) | node-days | λ_M (per node-day) | suspected time (s) | mean (s) | share | P_A | at design size | transitions without them |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 2–3 | 3 | 2 / 1 | 0 / 2 / 1 | 41,627 | 4.82 | 0.623 | 1,160 | 387 | 0.279 % | 0.99721 | 1 | 2 |
| F11 | 4–7 | 1 | 0 / 0 / 1 / 0 | 0 / 1 / 0 | 98,915 | 11.45 | 0.087 | 160 | 160 | 0.016 % | 0.99984 | 0 | 1 |
| F7-rel | 2–3 | 2 | 1 / 1 | 1 / 0 / 1 | 40,060 | 4.64 | 0.431 | 2,250 | 1,125 | 0.562 % | 0.99438 | 1 | 1 |
| F7-rel | 4–7 | 9 | 5 / 0 / 3 / 1 | 6 / 2 / 1 | 97,161 | 11.25 | 0.800 | 2,620 | 291 | 0.270 % | 0.99730 | 0 | 9 |

### The threshold in force (per node; min / median / max over the hourly refits)

| signal | days | d01 | d02 | d03 | the rule's pooled k (max over units) |
| --- | --- | --- | --- | --- | --- |
| F11 | 2–3 | 5.0 / 12.6 / 12.8 | 5.0 / 10.7 / 15.6 | 5.0 / 11.3 / 12.5 | 5.0 / 12.6 / 15.6 |
| F11 | 4–7 | 12.6 / 13.6 / 14.6 | 15.6 / 17.1 / 29.4 | 11.3 / 11.8 / 14.4 | 15.6 / 17.1 / 29.4 |
| F11 | day 8 | 13.9 / 14.3 / 14.6 | 24.0 / 25.5 / 28.6 | 11.8 / 11.8 / 12.0 | 24.0 / 25.5 / 28.6 |
| F7-rel | 2–3 | 5.0 / 19.5 / 52.5 | 5.0 / 8.7 / 9.1 | 5.0 / 9.8 / 15.8 | 5.0 / 19.5 / 52.5 |
| F7-rel | 4–7 | 21.6 / 27.1 / 39.5 | 8.7 / 12.7 / 15.5 | 9.8 / 12.2 / 26.4 | 21.6 / 27.1 / 39.5 |
| F7-rel | day 8 | 32.0 / 32.0 / 38.6 | 15.3 / 41.9 / 50.4 | 17.4 / 17.4 / 25.6 | 32.0 / 41.9 / 50.4 |

### F7-rel: the standardised design shift d in force (per node, over the rows with evidence: min / median / max; share of rows with d above 3)

| days | d01 | d02 | d03 | largest clip | rows with d from 6 |
| --- | --- | --- | --- | --- | --- |
| 2–3 | 0.23 / 1.62 / 3.46; 0.9 % | 0.34 / 1.76 / 4.76; 6.1 % | 0.12 / 2.90 / 7.52; 40.1 % | 4.36 | 130 |
| 4–7 | 0.17 / 1.77 / 2.57; 0.0 % | 0.60 / 2.12 / 3.10; 2.1 % | 0.64 / 2.11 / 3.51; 3.2 % | 3.04 | 0 |
| day 8 | 0.29 / 1.61 / 1.88; 0.0 % | 0.68 / 2.15 / 2.46; 0.0 % | 0.82 / 2.21 / 2.59; 0.0 % | 3.00 | 0 |

R3 floors set: 1 (F7-rel d03 2026-10-03 02:16:10 φ 14.8, rule k 9.8 → 15.8).

Node suspicions: 21 closed, 6 of them within 300 s (rows returned), 0 open at the end. Rows never trusted: d01 591, d02 211, d03 1,177.

### Every suspicion on the healthy days

| signal | unit | day | onset (UTC) | suspected (s) | k | step | rows with evidence | size | at design size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F7-rel | d03 | 2 | 2026-10-03 04:16:10 | 1,800 | 15.8 | block 95 % | 166 | +0.404 (+1.40 Δ0) | yes |
| F11 | d02 | 2 | 2026-10-03 14:36:10 | 390 | 10.7 | block 95 %, transient | 39 | 7.62 (against μ0′: 1.62) |  |
| F11 | d03 | 2 | 2026-10-03 14:36:10 | 630 | 11.3 | block 95 %, transient | 62 | 6.60 (against μ0′: 1.73) | yes |
| F7-rel | d01 | 3 | 2026-10-03 23:33:00 | 450 | 19.2 | diurnal 76 % | 45 | +0.294 (+1.02 Δ0) |  |
| F11 | d02 | 3 | 2026-10-04 00:21:00 | 140 | 10.7 | diurnal 26 %, transient | 14 | 2.34 (against μ0′: 2.16) |  |
| F7-rel | d01 | 4 | 2026-10-04 23:32:40 | 310 | 21.6 | diurnal 76 % | 31 | +0.321 (+1.12 Δ0) |  |
| F7-rel | d02 | 4 | 2026-10-05 01:44:40 | 30 | 8.7 | block 60 % | 3 | +0.250 (+0.87 Δ0) |  |
| F7-rel | d02 | 4 | 2026-10-05 01:52:20 | 50 | 8.7 | block 70 % | 5 | +0.245 (+0.85 Δ0) |  |
| F7-rel | d01 | 4 | 2026-10-05 08:37:10 | 390 | 21.6 | block 90 % | 39 | +0.398 (+1.38 Δ0) |  |
| F7-rel | d01 | 4 | 2026-10-05 08:45:50 | 350 | 21.6 | block 70 % | 35 | +0.194 (+0.67 Δ0) |  |
| F7-rel | d01 | 6 | 2026-10-06 23:32:50 | 420 | 27.1 | diurnal 76 % | 42 | +0.232 (+0.81 Δ0) |  |
| F7-rel | d01 | 6 | 2026-10-07 07:16:20 | 310 | 27.1 | block 70 % | 31 | +0.187 (+0.65 Δ0) |  |
| F11 | d02 | 6 | 2026-10-07 09:22:30 | 160 | 18.2 | block 10 %, transient | 16 | 0.77 (against μ0′: 0.71) |  |
| F7-rel | d01 | 6 | 2026-10-07 12:43:10 | 670 | 27.1 | sweep 50 % | 67 | +0.234 (+0.81 Δ0) |  |
| F7-rel | d03 | 7 | 2026-10-07 23:10:20 | 90 | 12.2 | block 30 % | 7 | +0.127 (+0.44 Δ0) |  |

### day 8: the episodes (the faulted node's two signals)

| ep | fault | load | node | claimed | F11 T_D (s) | F11 k | F7-rel T_D (s) | F7 k | time to trust F11 / F7-rel / node (s) | other units' onsets in the fault F11 / F7 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | cpu | 30 | d02 |  | none | 28.6 | none | 15.3 | — / — / — | 0 / 0 |
| 2 | cpu | 60 | d02 |  | none | 27.9 | none | 16.6 | — / — / — | 0 / 0 |
| 3 | cpu_large | 60 | d02 |  | none | 27.9 | none | 16.6 | — / — / — | 0 / 0 |
| 4 | disk | 30 | d02 |  | none | 27.0 | none | 20.0 | — / — / — | 0 / 0 |
| 5 | disk | 60 | d02 |  | none | 27.0 | none | 20.0 | — / — / — | 0 / 0 |
| 6 | disk | 85 | d02 |  | none | 26.1 | none | 20.0 | — / — / — | 0 / 0 |
| 7 | ddelay | 60 | d02 | F7-rel | none | 26.1 | 172.8 | 20.0 | — / 81 / 81 | 0 / 0 |
| 8 | net | 30 | d02 | F11 | 35.0 | 25.7 | none | 20.0 | 323 / — / 323 | 0 / 0 |
| 9 | net | 60 | d02 | F11 | 31.1 | 25.7 | none | 20.0 | 140 / — / 140 | 0 / 0 |
| 10 | net | 85 | d02 | F11 | 26.8 | 25.2 | none | 43.9 | 185 / — / 185 | 0 / 0 |
| 11 | cpu | 60 | d03 |  | none | 11.8 | none | 17.4 | — / — / — | 0 / 0 |
| 12 | disk | 60 | d03 |  | none | 11.8 | none | 17.4 | — / — / — | 0 / 0 |
| 13 | net | 60 | d03 | F11 | 13.6 | 11.8 | none | 17.4 | 162 / — / 162 | 0 / 0 |
| 14 | cpu | 85 | d02 |  | none | 24.7 | none | 45.0 | — / — / — | 0 / 0 |
| 15 | mem | 30 | d02 |  | none | 24.4 | none | 43.1 | — / — / — | 0 / 0 |
| 16 | mem | 60 | d02 |  | none | 24.4 | none | 43.1 | — / — / — | 0 / 0 |
| 17 | mem | 85 | d02 |  | none | 24.0 | none | 48.1 | — / — / — | 0 / 0 |
| 18 | mem | 60 | d03 |  | none | 11.8 | none | 17.4 | — / — / — | 0 / 0 |

The claimed faults:

| ep | signal | load | node | T_D (s) | limit (s) | k at onset | φ at the fault's start | time to trust, signal (s) | node suspicion (s) | k at the first refit after the re-arm | ratio (I3: at most 1.25) | faulted rows in later windows |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 7 | F7-rel | 60 | d02 | 172.8 | 300 | 20.0 | 0.0 | 81 | 210 (short) | 43.9 | 2.191 | 31 |
| 8 | F11 | 30 | d02 | 35.0 | 60 | 25.7 | 0.0 | 323 | 590 | 25.2 | 0.982 | 0 |
| 9 | F11 | 60 | d02 | 31.1 | 60 | 25.7 | 0.0 | 140 | 410 | 25.5 | 0.991 | 0 |
| 10 | F11 | 85 | d02 | 26.8 | 60 | 25.2 | 0.0 | 185 | 460 | 25.5 | 1.010 | 0 |
| 13 | F11 | 60 | d03 | 13.6 | 60 | 11.8 | 0.0 | 162 | 450 | 11.8 | 1.000 | 0 |

### The checks on the rules

- **I1** holds: 15 long node suspicions (or open at the end); no row between an excursion's start and the re-arm is in a later window or record.
- **I2** holds: 1 onsets fall on a first row after a refit; φ rose on each.
- **I3** holds: ep 7 F7-rel k 20.0 → 43.9 (×2.191) — short suspicion, I3 not applied (§11 point 12); ep 8 F11 k 25.7 → 25.2 (×0.982); ep 9 F11 k 25.7 → 25.5 (×0.991); ep 10 F11 k 25.2 → 25.5 (×1.010); ep 13 F11 k 11.8 → 11.8 (×1.000)


## Trade-off: λ_M on days 4–7 against the median detection time of the claimed faults (RD)

| m | signal | k in force, median per node, days 4–7 | S-transitions days 4–7 | λ_M (per node-day) | share | median T_D (s) | T_D (s) | within the limit | I1 / I2 / I3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | F11 | 10.4 / 13.7 / 9.4 | 4 | 0.349 | 0.118 % | 18.9 | 25.0 / 21.1 / 16.8 / 13.6 | 4 of 4 | holds / holds / holds |
| 1 | F7-rel | 17.3 / 10.2 / 9.8 | 18 | 1.602 | 0.667 % | 142.8 | 142.8 | 1 of 1 | holds / holds / holds |
| 1.25 | F11 | 13.6 / 17.1 / 11.8 | 1 | 0.087 | 0.016 % | 28.9 | 35.0 / 31.1 / 26.8 / 13.6 | 4 of 4 | holds / holds / holds |
| 1.25 | F7-rel | 27.1 / 12.7 / 12.2 | 9 | 0.800 | 0.270 % | 172.8 | 172.8 | 1 of 1 | holds / holds / holds |
| 1.5 | F11 | 16.1 / 20.8 / 19.1 | 0 | 0.000 | 0.000 % | 38.9 | 45.0 / 41.1 / 36.8 / 23.6 | 4 of 4 | holds / holds / holds |
| 1.5 | F7-rel | 61.6 / 15.4 / 14.7 | 1 | 0.089 | 0.031 % | 202.8 | 202.8 | 1 of 1 | holds / holds / holds |
| 2 | F11 | 21.5 / 27.8 / 25.4 | 0 | 0.000 | 0.000 % | 53.0 | 55.0 / 51.1 / 36.8 / 63.6 | 3 of 4 | holds / holds / holds |
| 2 | F7-rel | 82.1 / 20.5 / 19.5 | 0 | 0.000 | 0.000 % | 272.8 | 272.8 | 1 of 1 | holds / holds / holds |

Run time and peak resident memory per run: RD+R7 m=1.25: 47 s, 0.19 GB; RD+R7 m=1.5: 83 s, 0.19 GB; RD+R7 m=1: 83 s, 0.19 GB; RD+R7 m=2: 82 s, 0.20 GB.

