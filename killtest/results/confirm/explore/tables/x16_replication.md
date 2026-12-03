# EXPLORE-16: replication and the comparators

Generated 2026-12-02 23:59:20 UTC by `sigphi/tests/x16_walkforward.py replicate`. Frozen model SHA-256 `3235309d…`.

## Replication (before any walk-forward result is read)

| field | frozen alarms days 7–10 | exposure | per unit |
| --- | --- | --- | --- |
| F11 | 518 | 197,815 | d01 72, d02 57, d03 105, d04 76, d05 101, d06 107 |
| F7 | 95 | 197,359 | d01 37, d02 4, d03 0, d04 24, d05 30, d06 0 |

With the frozen model's curves and thresholds and no refit, the script's own replay loop (hourly chunks, state carried) reproduces `verdict.json`'s alarms and exposure on days 7–10 for F11 and F7 per unit; the grid's peer transform and expected counts equal `checks.PartSet.residuals`; the 44 `td_unit` records of `faults.json` for the two fields in the 22 episodes are reproduced with the CUSUM restarted at each baseline; EXPLORE-14's comparators A1 (k 24.6) and A0 (k 183.3) run through this loop from day 7 to day 11 give `x14_summary.json`'s onsets, suspected time, detection times (restarted, continuous uncapped and capped) and time to trust: **identical**.

## The comparators' alarm onsets on days 7–10 (PLAN §14, information)

Uncapped (A0: F7-rel at k 183.3; A1: F11 at k 24.6):

| signal | unit | day | onset (UTC) | suspected (s) | k | step | rows with evidence | size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F7 | d04 | 7 | 2026-10-23 12:46:00 | 12,690 | 183.3 | diurnal 70 % | 1267 | +0.116 (+0.40 Δ0) |

Capped at k + 5 (A0: F7-rel at k 183.3; A1: F11 at k 24.6):

| signal | unit | day | onset (UTC) | suspected (s) | k | step | rows with evidence | size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F7 | d04 | 7 | 2026-10-23 12:46:00 | 5,450 | 183.3 | diurnal 70 % | 543 | +0.318 (+1.10 Δ0) |

## The frozen design's trade-off over k (frozen curves; F11 with the A1 adjustment, F7-rel; uncapped; alarms on days 7–10 from the first row of day 7, T_D with the CUSUM restarted at each baseline)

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

Run time 4 s, peak resident memory 0.34 GB.

