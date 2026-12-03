# EXPLORE-16, Part C3: slow ramps on days 7–10 — tables

Generated 2026-12-03 11:34:22 UTC by `sigphi/tests/x16_ramps.py report` from 1440 ramp runs (3 designs × 2 signals × 6 nodes × 8 onsets × 5 rates). Exploratory, decides nothing. Replication: identical (48 null-ramp runs). Δ0 = 0.2877 log units. Seed 1603.

## The onsets

| onset | UTC | day | rows in the 12 hours | step at the onset (d01) |
| --- | --- | --- | --- | --- |
| 1 | 2026-10-23 05:18:20 | 7 | 4139 | block 20 % |
| 2 | 2026-10-23 05:29:20 | 7 | 4139 | block 95 % |
| 3 | 2026-10-23 12:33:40 | 7 | 4045 | block 80 % |
| 4 | 2026-10-23 21:58:20 | 8 | 4320 | sweep 40 % |
| 5 | 2026-10-24 10:25:10 | 8 | 3924 | diurnal 40 % |
| 6 | 2026-10-24 22:18:30 | 9 | 4140 | block 30 % |
| 7 | 2026-10-25 18:15:20 | 9 | 3985 | block 95 % |
| 8 | 2026-10-26 07:43:10 | 10 | 4320 | block 5 % |

## Detection share and time, per design, signal and rate

Each cell is 48 ramps (6 nodes × 8 onsets). A ramp whose unit is already suspected at the onset is not timed. "No alarm unramped" counts the detections of units that have no alarm in the same 12 hours without the ramp. The other units' onsets are those of the same signal on the five other nodes from the ramp's onset to the end of its run, summed over the 48 ramps, beside the unramped run's over the same rows (not counted for W = 25,920). Times in hours; the size at detection is rate × time.

| signal | rate (Δ0/h) | design | suspected at onset | detected within 12 h | no alarm unramped | unramped run alarms in the 12 h | T_D median, detected (h) | quartiles (h) | range (h) | T_D median, all (h) | size at detection, median (Δ0) | other units' onsets, ramp / unramped |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 0.02 | frozen (A0 k 183.3 / A1 k 24.6) | 0 | 0 of 48 (0 %) | 0 | 0 | — | — | — | > 12 | — | 0 / 0 |
| F11 | 0.02 | C1, W 8,640 | 0 | 2 of 48 (4 %) | 0 | 2 | 2.84 | 2.32–3.36 | 1.80–3.88 | > 12 | 0.06 | 10 / 10 |
| F11 | 0.02 | C1, W 25,920 | 0 | 0 of 48 (0 %) | 0 | 0 | — | — | — | > 12 | — | — |
| F11 | 0.05 | frozen (A0 k 183.3 / A1 k 24.6) | 0 | 0 of 48 (0 %) | 0 | 0 | — | — | — | > 12 | — | 0 / 0 |
| F11 | 0.05 | C1, W 8,640 | 0 | 2 of 48 (4 %) | 0 | 2 | 2.84 | 2.32–3.36 | 1.80–3.88 | > 12 | 0.14 | 10 / 10 |
| F11 | 0.05 | C1, W 25,920 | 0 | 0 of 48 (0 %) | 0 | 0 | — | — | — | > 12 | — | — |
| F11 | 0.1 | frozen (A0 k 183.3 / A1 k 24.6) | 0 | 0 of 48 (0 %) | 0 | 0 | — | — | — | > 12 | — | 0 / 0 |
| F11 | 0.1 | C1, W 8,640 | 0 | 2 of 48 (4 %) | 0 | 2 | 2.84 | 2.32–3.36 | 1.80–3.88 | > 12 | 0.28 | 10 / 10 |
| F11 | 0.1 | C1, W 25,920 | 0 | 0 of 48 (0 %) | 0 | 0 | — | — | — | > 12 | — | — |
| F11 | 0.2 | frozen (A0 k 183.3 / A1 k 24.6) | 0 | 32 of 48 (67 %) | 32 | 0 | 11.18 | 10.11–11.65 | 8.92–11.97 | 11.65 | 2.24 | 0 / 0 |
| F11 | 0.2 | C1, W 8,640 | 0 | 5 of 48 (10 %) | 3 | 2 | 6.93 | 3.88–10.84 | 1.80–11.42 | > 12 | 1.39 | 10 / 10 |
| F11 | 0.2 | C1, W 25,920 | 0 | 16 of 48 (33 %) | 16 | 0 | 11.36 | 10.58–11.61 | 9.58–11.99 | > 12 | 2.27 | — |
| F11 | 0.5 | frozen (A0 k 183.3 / A1 k 24.6) | 0 | 48 of 48 (100 %) | 48 | 0 | 4.90 | 4.73–5.07 | 4.34–5.64 | 4.90 | 2.45 | 0 / 0 |
| F11 | 0.5 | C1, W 8,640 | 0 | 48 of 48 (100 %) | 46 | 2 | 5.03 | 4.62–5.23 | 1.80–6.25 | 5.03 | 2.52 | 10 / 10 |
| F11 | 0.5 | C1, W 25,920 | 0 | 48 of 48 (100 %) | 48 | 0 | 4.96 | 4.75–5.13 | 4.35–5.84 | 4.96 | 2.48 | — |
| F7-rel | 0.02 | frozen (A0 k 183.3 / A1 k 24.6) | 0 | 4 of 48 (8 %) | 1 | 3 | 7.22 | 5.44–7.29 | 0.21–7.42 | > 12 | 0.14 | 15 / 15 |
| F7-rel | 0.02 | C1, W 8,640 | 1 | 5 of 47 (11 %) | 0 | 5 | 6.97 | 2.57–7.16 | 1.75–7.74 | > 12 | 0.14 | 45 / 40 |
| F7-rel | 0.02 | C1, W 25,920 | 0 | 5 of 48 (10 %) | 2 | 3 | 7.28 | 7.09–9.29 | 0.05–11.29 | > 12 | 0.15 | — |
| F7-rel | 0.05 | frozen (A0 k 183.3 / A1 k 24.6) | 0 | 7 of 48 (15 %) | 4 | 3 | 7.31 | 6.98–10.53 | 0.21–11.74 | > 12 | 0.37 | 15 / 15 |
| F7-rel | 0.05 | C1, W 8,640 | 1 | 18 of 47 (38 %) | 13 | 5 | 9.32 | 7.05–10.44 | 1.65–11.67 | > 12 | 0.47 | 43 / 40 |
| F7-rel | 0.05 | C1, W 25,920 | 0 | 8 of 48 (17 %) | 5 | 3 | 7.40 | 5.97–9.50 | 0.05–10.79 | > 12 | 0.37 | — |
| F7-rel | 0.1 | frozen (A0 k 183.3 / A1 k 24.6) | 0 | 45 of 48 (94 %) | 42 | 3 | 8.22 | 7.07–9.18 | 0.21–11.95 | 8.47 | 0.82 | 21 / 13 |
| F7-rel | 0.1 | C1, W 8,640 | 1 | 47 of 47 (100 %) | 42 | 5 | 7.10 | 6.28–8.26 | 1.38–10.46 | 7.10 | 0.71 | 21 / 21 |
| F7-rel | 0.1 | C1, W 25,920 | 0 | 48 of 48 (100 %) | 45 | 3 | 7.92 | 6.89–9.00 | 0.05–10.97 | 7.92 | 0.79 | — |
| F7-rel | 0.2 | frozen (A0 k 183.3 / A1 k 24.6) | 0 | 48 of 48 (100 %) | 45 | 3 | 4.60 | 4.20–5.15 | 0.20–8.34 | 4.60 | 0.92 | 8 / 7 |
| F7-rel | 0.2 | C1, W 8,640 | 1 | 47 of 47 (100 %) | 42 | 5 | 3.74 | 3.23–3.96 | 0.95–4.66 | 3.74 | 0.75 | 15 / 15 |
| F7-rel | 0.2 | C1, W 25,920 | 0 | 48 of 48 (100 %) | 45 | 3 | 4.29 | 3.90–4.84 | 0.05–5.92 | 4.29 | 0.86 | — |
| F7-rel | 0.5 | frozen (A0 k 183.3 / A1 k 24.6) | 0 | 48 of 48 (100 %) | 45 | 3 | 2.25 | 2.04–2.63 | 0.20–4.64 | 2.25 | 1.12 | 5 / 5 |
| F7-rel | 0.5 | C1, W 8,640 | 1 | 47 of 47 (100 %) | 42 | 5 | 1.59 | 1.41–1.79 | 0.78–2.61 | 1.59 | 0.80 | 0 / 1 |
| F7-rel | 0.5 | C1, W 25,920 | 0 | 48 of 48 (100 %) | 45 | 3 | 2.04 | 1.84–2.37 | 0.05–3.08 | 2.04 | 1.02 | — |

## The ramps not detected in 12 hours

How far the ramped unit's curve followed the ramp: over the last hour's rows, the curve in force in the ramp run less the curve in force in the unramped run (F11: of the log rate), as a share of the injected log shift at those rows (median over the undetected ramps). The frozen curves do not move. φ/k is the largest over the 12 hours; k is the signal's threshold at the end against the unramped run's at the same row.

| signal | rate (Δ0/h) | design | not detected | injected at 12 h (Δ0) | curve followed, median (range) | largest φ/k, median | k at the end / unramped, median (max) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 0.02 | frozen (A0 k 183.3 / A1 k 24.6) | 48 | 0.24 | — | 0.23 | 1.00 (1.00) |
| F11 | 0.02 | C1, W 8,640 | 46 | 0.24 | 21 % (12–35 %) | 0.39 | 1.00 (1.01) |
| F11 | 0.02 | C1, W 25,920 | 48 | 0.24 | 7 % (2–13 %) | 0.26 | 1.00 (1.00) |
| F11 | 0.05 | frozen (A0 k 183.3 / A1 k 24.6) | 48 | 0.60 | — | 0.23 | 1.00 (1.00) |
| F11 | 0.05 | C1, W 8,640 | 46 | 0.60 | 22 % (14–35 %) | 0.41 | 1.00 (1.05) |
| F11 | 0.05 | C1, W 25,920 | 48 | 0.60 | 7 % (5–13 %) | 0.30 | 1.00 (1.01) |
| F11 | 0.1 | frozen (A0 k 183.3 / A1 k 24.6) | 48 | 1.20 | — | 0.24 | 1.00 (1.00) |
| F11 | 0.1 | C1, W 8,640 | 46 | 1.20 | 22 % (14–33 %) | 0.41 | 1.00 (1.01) |
| F11 | 0.1 | C1, W 25,920 | 48 | 1.20 | 8 % (4–12 %) | 0.29 | 1.00 (1.01) |
| F11 | 0.2 | frozen (A0 k 183.3 / A1 k 24.6) | 16 | 2.40 | — | 0.53 | 1.00 (1.00) |
| F11 | 0.2 | C1, W 8,640 | 43 | 2.40 | 23 % (16–33 %) | 0.52 | 1.00 (1.06) |
| F11 | 0.2 | C1, W 25,920 | 32 | 2.40 | 9 % (5–13 %) | 0.55 | 1.00 (1.02) |
| F7-rel | 0.02 | frozen (A0 k 183.3 / A1 k 24.6) | 44 | 0.24 | — | 0.04 | 1.00 (1.00) |
| F7-rel | 0.02 | C1, W 8,640 | 42 | 0.24 | 22 % (8–30 %) | 0.18 | 1.01 (1.09) |
| F7-rel | 0.02 | C1, W 25,920 | 43 | 0.24 | 7 % (-0–11 %) | 0.05 | 1.01 (1.02) |
| F7-rel | 0.05 | frozen (A0 k 183.3 / A1 k 24.6) | 41 | 0.60 | — | 0.23 | 1.00 (1.00) |
| F7-rel | 0.05 | C1, W 8,640 | 29 | 0.60 | 24 % (4–32 %) | 0.28 | 1.01 (1.22) |
| F7-rel | 0.05 | C1, W 25,920 | 40 | 0.60 | 7 % (-2–10 %) | 0.21 | 1.00 (1.03) |
| F7-rel | 0.1 | frozen (A0 k 183.3 / A1 k 24.6) | 3 | 1.20 | — | 0.63 | 1.00 (1.00) |

## Detected per node (of the armed ramps of the node, 8 onsets)

| signal | rate (Δ0/h) | design | d01 | d02 | d03 | d04 | d05 | d06 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 0.02 | frozen (A0 k 183.3 / A1 k 24.6) | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 |
| F11 | 0.02 | C1, W 8,640 | 0 of 8 | 0 of 8 | 1 of 8 | 1 of 8 | 0 of 8 | 0 of 8 |
| F11 | 0.02 | C1, W 25,920 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 |
| F11 | 0.05 | frozen (A0 k 183.3 / A1 k 24.6) | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 |
| F11 | 0.05 | C1, W 8,640 | 0 of 8 | 0 of 8 | 1 of 8 | 1 of 8 | 0 of 8 | 0 of 8 |
| F11 | 0.05 | C1, W 25,920 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 |
| F11 | 0.1 | frozen (A0 k 183.3 / A1 k 24.6) | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 |
| F11 | 0.1 | C1, W 8,640 | 0 of 8 | 0 of 8 | 1 of 8 | 1 of 8 | 0 of 8 | 0 of 8 |
| F11 | 0.1 | C1, W 25,920 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 |
| F11 | 0.2 | frozen (A0 k 183.3 / A1 k 24.6) | 8 of 8 | 5 of 8 | 3 of 8 | 4 of 8 | 7 of 8 | 5 of 8 |
| F11 | 0.2 | C1, W 8,640 | 0 of 8 | 0 of 8 | 2 of 8 | 1 of 8 | 2 of 8 | 0 of 8 |
| F11 | 0.2 | C1, W 25,920 | 4 of 8 | 3 of 8 | 2 of 8 | 0 of 8 | 5 of 8 | 2 of 8 |
| F11 | 0.5 | frozen (A0 k 183.3 / A1 k 24.6) | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 |
| F11 | 0.5 | C1, W 8,640 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 |
| F11 | 0.5 | C1, W 25,920 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 |
| F7-rel | 0.02 | frozen (A0 k 183.3 / A1 k 24.6) | 0 of 8 | 0 of 8 | 0 of 8 | 3 of 8 | 1 of 8 | 0 of 8 |
| F7-rel | 0.02 | C1, W 8,640 | 2 of 8 | 0 of 8 | 0 of 8 | 2 of 7 | 1 of 8 | 0 of 8 |
| F7-rel | 0.02 | C1, W 25,920 | 1 of 8 | 0 of 8 | 0 of 8 | 3 of 8 | 1 of 8 | 0 of 8 |
| F7-rel | 0.05 | frozen (A0 k 183.3 / A1 k 24.6) | 0 of 8 | 0 of 8 | 0 of 8 | 4 of 8 | 1 of 8 | 2 of 8 |
| F7-rel | 0.05 | C1, W 8,640 | 6 of 8 | 2 of 8 | 0 of 8 | 5 of 7 | 2 of 8 | 3 of 8 |
| F7-rel | 0.05 | C1, W 25,920 | 2 of 8 | 0 of 8 | 0 of 8 | 4 of 8 | 1 of 8 | 1 of 8 |
| F7-rel | 0.1 | frozen (A0 k 183.3 / A1 k 24.6) | 5 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 |
| F7-rel | 0.1 | C1, W 8,640 | 8 of 8 | 8 of 8 | 8 of 8 | 7 of 7 | 8 of 8 | 8 of 8 |
| F7-rel | 0.1 | C1, W 25,920 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 |
| F7-rel | 0.2 | frozen (A0 k 183.3 / A1 k 24.6) | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 |
| F7-rel | 0.2 | C1, W 8,640 | 8 of 8 | 8 of 8 | 8 of 8 | 7 of 7 | 8 of 8 | 8 of 8 |
| F7-rel | 0.2 | C1, W 25,920 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 |
| F7-rel | 0.5 | frozen (A0 k 183.3 / A1 k 24.6) | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 |
| F7-rel | 0.5 | C1, W 8,640 | 8 of 8 | 8 of 8 | 8 of 8 | 7 of 7 | 8 of 8 | 8 of 8 |
| F7-rel | 0.5 | C1, W 25,920 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 |

## Detected per onset (of 6 nodes)

| signal | rate (Δ0/h) | design | onset 1 | onset 2 | onset 3 | onset 4 | onset 5 | onset 6 | onset 7 | onset 8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | 0.02 | frozen (A0 k 183.3 / A1 k 24.6) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| F11 | 0.02 | C1, W 8,640 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 1 |
| F11 | 0.02 | C1, W 25,920 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| F11 | 0.05 | frozen (A0 k 183.3 / A1 k 24.6) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| F11 | 0.05 | C1, W 8,640 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 1 |
| F11 | 0.05 | C1, W 25,920 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| F11 | 0.1 | frozen (A0 k 183.3 / A1 k 24.6) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| F11 | 0.1 | C1, W 8,640 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 1 |
| F11 | 0.1 | C1, W 25,920 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| F11 | 0.2 | frozen (A0 k 183.3 / A1 k 24.6) | 4 | 4 | 6 | 4 | 4 | 3 | 3 | 4 |
| F11 | 0.2 | C1, W 8,640 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 2 |
| F11 | 0.2 | C1, W 25,920 | 1 | 1 | 4 | 3 | 1 | 3 | 1 | 2 |
| F11 | 0.5 | frozen (A0 k 183.3 / A1 k 24.6) | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| F11 | 0.5 | C1, W 8,640 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| F11 | 0.5 | C1, W 25,920 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| F7-rel | 0.02 | frozen (A0 k 183.3 / A1 k 24.6) | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| F7-rel | 0.02 | C1, W 8,640 | 1 | 1 | 0 | 1 | 0 | 1 | 0 | 1 |
| F7-rel | 0.02 | C1, W 25,920 | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 |
| F7-rel | 0.05 | frozen (A0 k 183.3 / A1 k 24.6) | 2 | 1 | 1 | 1 | 1 | 0 | 0 | 1 |
| F7-rel | 0.05 | C1, W 8,640 | 3 | 3 | 1 | 1 | 2 | 1 | 2 | 5 |
| F7-rel | 0.05 | C1, W 25,920 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 2 |
| F7-rel | 0.1 | frozen (A0 k 183.3 / A1 k 24.6) | 5 | 5 | 6 | 5 | 6 | 6 | 6 | 6 |
| F7-rel | 0.1 | C1, W 8,640 | 6 | 6 | 5 | 6 | 6 | 6 | 6 | 6 |
| F7-rel | 0.1 | C1, W 25,920 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| F7-rel | 0.2 | frozen (A0 k 183.3 / A1 k 24.6) | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| F7-rel | 0.2 | C1, W 8,640 | 6 | 6 | 5 | 6 | 6 | 6 | 6 | 6 |
| F7-rel | 0.2 | C1, W 25,920 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| F7-rel | 0.5 | frozen (A0 k 183.3 / A1 k 24.6) | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| F7-rel | 0.5 | C1, W 8,640 | 6 | 6 | 5 | 6 | 6 | 6 | 6 | 6 |
| F7-rel | 0.5 | C1, W 25,920 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |

Run: 1440 ramps on 10 processes in 3607 s (replication 547 s of it); peak resident memory 0.34 GB in the parent and 0.35 GB in the largest worker. A second run of the frozen design and C1 at W = 8,640 (960 ramps, 914 s) added the other units' onset counts and reproduced the first run's ramps exactly. Base runs: frozen 0 s; C1_W8640 115 s; C1_W25920 292 s.

