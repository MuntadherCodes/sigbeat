# EXPLORE-14 (Part A): three changes on the frozen curves — results

Generated 2026-12-02 23:27:10 UTC by `sigphi/tests/x14_frozen_curves.py`. Exploratory, decides nothing. Frozen model SHA-256 `3235309d…`; ktlib read only. Plan: `killtest/results/confirm/explore/PLAN-14-16.md` §3.

Rule R0: one alarm per 544,320 intervals per CUSUM (0.1111 per pair-week); k the smallest value (steps of 0.1, upward from 2.0) whose training-day (4–6) excursion count does not exceed floor(training exposure / 544,320). Judged on days 7–10 (one run from the first row of day 7) and on day 11's 22 episodes (each from its baseline start).

## 1. Replication (before any variant is read)

| field | frozen alarms days 7–10 | exposure | per unit | verdict.json |
| --- | --- | --- | --- | --- |
| F11 | 518 | 197,815 | d01 72, d02 57, d03 105, d04 76, d05 101, d06 107 | identical per unit |
| LINKR | 579 | 989,029 | (30 links) | identical per unit |
| F7 | 95 | 197,359 | d01 37, d02 4, d03 0, d04 24, d05 30, d06 0 | identical per unit |

The frozen CUSUMs on days 7–10 reproduce `verdict.json`'s per-unit alarms and exposure for F11, LINKR and F7 (peer-relative); the fault-day `td_unit` records reproduce `faults.json` for the three fields in all 22 episodes; the attribution rule reproduces `attribution.json`; rule R0 gives F11 V1 k = 166.3, F11 V3 k = 41.2, LINKR V1 k = 41.4 with EXPLORE-11's training exposure, day-7–10 alarms and exposure, and the four network faults' F11 T_D under V1 and V3 (`tables/x11_summary.json`); the vectorised helpers and the capped path with an infinite cap agree with `cusum.cusum_path` / `cusum.excursions`: **identical**.

## 2. A0: F7-rel at a counted-alarm threshold

Training exposure (days 4–6, finite increments, six units) 148,023; allowed excursions 0; **pooled k = 183.3** (0 training excursions at k; excursions at k = 3 / 10 / 20 / 50: 127 / 20 / 7 / 2; non-monotone above k: none). The frozen per-unit k (h / ln 10) are 4.13–6.68.

| unit | frozen k | training exposure | training alarms at the frozen k | largest training φ | per-unit k (R0, allowed 0) | training excursions at k = 3 / 10 / 20 / 50 | days 7–10 exposure | days 7–10 alarms: frozen k | pooled k 183.3 | per-unit k |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d01 | 4.13 | 24,717 | 16 | 183.3 | 183.3 | 25 / 7 / 2 / 1 | 32,960 | 37 | 0 | 0 |
| d02 | 6.60 | 24,653 | 8 | 15.4 | 15.4 | 19 / 4 / 0 / 0 | 32,923 | 4 | 0 | 3 |
| d03 | 6.68 | 24,692 | 2 | 73.2 | 73.2 | 7 / 1 / 1 / 1 | 32,792 | 0 | 0 | 0 |
| d04 | 5.38 | 24,680 | 25 | 23.2 | 23.2 | 59 / 8 / 4 / 0 | 32,942 | 24 | 1 | 1 |
| d05 | 6.57 | 24,587 | 1 | 7.8 | 7.8 | 13 / 0 / 0 / 0 | 32,812 | 30 | 0 | 20 |
| d06 | 6.64 | 24,694 | 0 | 4.8 | 4.8 | 4 / 0 / 0 / 0 | 32,930 | 0 | 0 | 0 |
| all |  | 148,023 | 52 | 183.3 |  | 127 / 20 / 7 / 2 | 197,359 | 95 | 1 | 24 |

| threshold | alarms | exposure | per day 7/8/9/10 | per pair-week | × budget | budget allows over this exposure | share in a step transient |
| --- | --- | --- | --- | --- | --- | --- | --- |
| frozen k | 95 | 197,359 | 20 / 37 / 19 / 19 | 29.112 | 262.0 | 0.36 | 11 % |
| pooled k 183.3 | 1 | 197,359 | 1 / 0 / 0 / 0 | 0.306 | 2.8 | 0.36 | 0 % |
| per-unit k | 24 | 197,359 | 5 / 16 / 3 / 0 | 7.355 | 66.2 | 0.36 | 12 % |

### What sets k: the six largest training-day excursions of F7-rel (listed at k = 3, days 4–6)

| unit | day | onset (UTC) | peak φ | rows ≥ 2 | seg | load % | s since step | transient | in a repair run |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d01 | 5 | 2026-10-21 02:49:30 | 183.3 | 2135 | spikes | 40.0 | 325 | False | False |
| d03 | 5 | 2026-10-20 22:16:10 | 73.2 | 110 | block | 70.0 | 245 | False | False |
| d01 | 6 | 2026-10-22 16:02:10 | 31.7 | 276 | block | 95.0 | 6 | True | False |
| d04 | 4 | 2026-10-20 19:16:00 | 23.2 | 198 | burst | 40.0 | 835 | False | False |
| d04 | 4 | 2026-10-19 22:03:10 | 21.1 | 176 | block | 40.0 | 425 | False | False |
| d04 | 5 | 2026-10-21 16:43:30 | 19.9 | 150 | block | 40.0 | 83 | False | False |

### The four disk-delay episodes (F7-rel on the faulted node, CUSUM from the baseline start)

| ep | load | node | frozen k | frozen T_D (s) | frozen peak excess φ | pooled k 183.3: T_D (s) | pooled: peak excess φ | per-unit k | per-unit k: T_D (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | 60 | d03 | 6.68 | 31.3 | 164.1 | none | -12.5 | 73.2 | 381.3 |
| 7 | 60 | d04 | 5.38 | 36.1 | 143.5 | none | -34.4 | 23.2 | 146.1 |
| 12 | 85 | d03 | 6.68 | 31.8 | 164.3 | none | -12.3 | 73.2 | 381.8 |
| 16 | 85 | d04 | 5.38 | 39.9 | 139.4 | none | -38.5 | 23.2 | 149.9 |

Per-interval gain inside the fault window (φ per interval, mean / largest; the Huber clip at 3 bounds it at d (3 − d/2) / ln 10): ep 2 1.81 / 1.91 over 92 rows; ep 7 1.64 / 1.64 over 91 rows; ep 12 1.88 / 1.95 over 91 rows; ep 16 1.57 / 1.64 over 91 rows.

### The 22 episodes with the deployed set reduced to F11 (V1, k 166.3), LINKR (V1, k 41.4) and F7-rel (A0, pooled k 183.3)

| ep | fault | load | node | injected | frozen full set: T_D judged / any (field) | frozen full set: named | F11 T_D | LINKR T_D (links alarmed) | F7-rel T_D | reduced set: T_D judged / any (field) | reduced set: detected | reduced set: named |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | net | 60 | d01 | network | 8.2 / 8.2 (F11) | network ✓ | 98.2 | none (0) | none | 98.2 / 98.2 (F11) | yes | network ✓ |
| 2 | ddelay | 60 | d03 | disk | 31.3 / 31.3 (F7) | disk ✓ | none | none (0) | none | none / none (—) | no | — |
| 3 | disk | 60 | d04 | disk | none / none (—) | — | none | none (0) | none | none / none (—) | no | — |
| 4 | cpu_large | 60 | d05 | cpu | 645.9 / 55.9 (LINKR) | network ✗ | none | 725.9 (1) | none | none / 725.9 (LINKR) | yes | network ✗ |
| 5 | net | 60 | d02 | network | 6.0 / 6.0 (F11) | network ✓ | 116.0 | none (0) | none | 116.0 / 116.0 (F11) | yes | network ✓ |
| 6 | cpu | 60 | d01 | cpu | 759.8 / 759.8 (F3) | cpu ✓ | none | none (0) | none | none / none (—) | no | — |
| 7 | ddelay | 60 | d04 | disk | 36.1 / 36.1 (F7) | disk ✓ | none | none (0) | none | none / none (—) | no | — |
| 8 | disk | 60 | d05 | disk | none / 661.0 (LINKR) | network ✗ | none | none (0) | none | none / none (—) | no | — |
| 9 | cpu | 60 | d03 | cpu | none / 49.3 (F4) | cpu ✓ | none | none (0) | none | none / none (—) | no | — |
| 10 | cpu_large | 60 | d06 | cpu | none / 596.6 (LINKR) | network ✗ | none | none (0) | none | none / none (—) | no | — |
| 11 | net | 85 | d01 | network | 12.7 / 12.7 (F11) | network ✓ | 92.7 | none (0) | none | 92.7 / 92.7 (F11) | yes | network ✓ |
| 12 | ddelay | 85 | d03 | disk | 31.8 / 31.8 (F7) | disk ✓ | none | none (0) | none | none / none (—) | no | — |
| 13 | disk | 85 | d04 | disk | none / none (—) | — | none | none (0) | none | none / none (—) | no | — |
| 14 | net | 85 | d02 | network | 6.9 / 6.9 (F11) | network ✓ | 116.9 | none (0) | none | 116.9 / 116.9 (F11) | yes | network ✓ |
| 15 | cpu | 85 | d01 | cpu | 793.9 / 793.9 (F3) | unattributed ✗ | none | none (0) | none | none / none (—) | no | — |
| 16 | ddelay | 85 | d04 | disk | 39.9 / 39.9 (F7) | disk ✓ | none | none (0) | none | none / none (—) | no | — |
| 17 | disk | 85 | d05 | disk | none / 137.8 (LINKR) | network ✗ | none | none (0) | none | none / none (—) | no | — |
| 18 | cpu | 85 | d03 | cpu | none / 127.8 (LINKR) | network ✗ | none | none (0) | none | none / none (—) | no | — |
| 19 | mem | 60 | d02 | memory | none / 16.5 (F5) | memory ✓ | none | none (0) | none | none / none (—) | no | — |
| 20 | mem | 60 | d06 | memory | none / 733.7 (LINKR) | network ✗ | none | none (0) | none | none / none (—) | no | — |
| 21 | mem | 85 | d02 | memory | none / none (—) | — | none | none (0) | none | none / none (—) | no | — |
| 22 | mem | 85 | d06 | memory | none / none (—) | — | none | none (0) | none | none / none (—) | no | — |

Reduced set: 5 of 22 detected (frozen full set 18), 4 named correctly (frozen full set 11); of the eight claimed faults 4 detected and 4 named correctly; wrong or unattributed namings: ep 4 (cpu_large) → network.

## 3. A1: peer-adjusted counts for F11

μ0′ = μ0 · max(1, r), r = (Σ peers' n + 5) / (Σ peers' μ0 + 5) over the other nodes with a finite frozen increment in the interval (fewer than 3: r = 1); μ0 is the frozen expected count (curve rate × sent segments), floored at `mu_min` by `count_increments` as for every count field. A1m is A1 with V3's repair mask. A1f, for information only, floors each peer's μ0 at `mu_min` inside the sum (the other reading of μ0_j).

| variant | training exposure | allowed | k | training excursions at k = 3 / 10 / 20 / 50 | training alarms at the frozen k | non-monotone above k | days 7–10 alarms | exposure | per day 7/8/9/10 | × budget | net faults F11 T_D (s), ep 1 / 5 / 11 / 14 | peak excess φ, ep 1 / 5 / 11 / 14 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 | 148,369 | 0 | 166.3 | 908 / 170 / 39 / 17 | 413 | none | 0 | 197,815 | 0 / 0 / 0 / 0 | 0.0 | 98.2 / 116.0 / 92.7 / 116.9 | 1,450 / 1,232 / 1,451 / 1,178 |
| V3 | 148,027 | 0 | 41.2 | 890 / 152 / 21 / 0 | 395 | none | 2 | 197,330 | 1 / 0 / 1 / 0 | 5.5 | 28.2 / 36.0 / 22.7 / 36.9 | 1,575 / 1,357 / 1,577 / 1,303 |
| A1 | 148,369 | 0 | 24.6 | 93 / 5 / 1 / 0 | 16 | none | 0 | 197,815 | 0 / 0 / 0 / 0 | 0.0 | 28.2 / 26.0 / 22.7 / 26.9 | 1,254 / 1,288 / 1,568 / 1,235 |
| A1m | 148,027 | 0 | 13.6 | 83 / 2 / 0 / 0 | 11 | none | 1 | 197,330 | 0 / 0 / 1 / 0 | 2.8 | 18.2 / 16.0 / 12.7 / 16.9 | 1,265 / 1,299 / 1,579 / 1,246 |
| A1f (information) | 148,369 | 0 | 24.6 | 93 / 5 / 1 / 0 | 16 | none | 0 | 197,815 | 0 / 0 / 0 / 0 | 0.0 | 28.2 / 26.0 / 22.7 / 26.9 | 1,254 / 1,288 / 1,568 / 1,235 |

### A1 (k = 24.6): the six largest training-day excursions (listed at k = 3, days 4–6)

| unit | day | onset (UTC) | peak φ | rows ≥ 2 | seg | load % | s since step | transient | in a repair run |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d05 | 6 | 2026-10-22 10:46:50 | 24.6 | 10 | repair | 50.0 | 46 | True | True |
| d03 | 6 | 2026-10-22 10:48:30 | 14.8 | 21 | repair | 50.0 | 146 | False | True |
| d05 | 4 | 2026-10-20 13:53:20 | 13.5 | 11 | spikes | 40.0 | 495 | False | False |
| d01 | 5 | 2026-10-21 06:46:10 | 11.0 | 8 | block | 20.0 | 186 | False | False |
| d04 | 4 | 2026-10-19 22:45:20 | 9.2 | 2 | repair | 50.0 | 76 | False | True |
| d02 | 4 | 2026-10-20 13:53:10 | 8.4 | 4 | spikes | 40.0 | 485 | False | False |

### A1m (k = 13.6): the six largest training-day excursions (listed at k = 3, days 4–6)

| unit | day | onset (UTC) | peak φ | rows ≥ 2 | seg | load % | s since step | transient | in a repair run |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d05 | 4 | 2026-10-20 13:53:20 | 13.5 | 11 | spikes | 40.0 | 495 | False | False |
| d01 | 5 | 2026-10-21 06:46:10 | 11.0 | 8 | block | 20.0 | 186 | False | False |
| d02 | 4 | 2026-10-20 13:53:10 | 8.4 | 4 | spikes | 40.0 | 485 | False | False |
| d02 | 5 | 2026-10-21 06:44:40 | 8.0 | 19 | block | 20.0 | 96 | False | False |
| d04 | 6 | 2026-10-22 16:56:30 | 7.8 | 13 | block | 5.0 | 385 | False | False |
| d05 | 6 | 2026-10-22 16:56:30 | 7.4 | 13 | block | 5.0 | 385 | False | False |

A1m's alarms on days 7–10: d05 day 9 2026-10-25 14:58:30 (trough, 5.0 %, 745 s since the step).

### μ0′/μ0 inside the four network fault windows

| ep | load | faulted node | rows | mean μ0′/μ0 (faulted node) | largest | mean r before max(1, ·) | fewest peers | faulted node's own n / μ0 | mean μ0′/μ0 on each peer |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 60 | d01 | 91 | 1.395 | 2.08 | 1.390 | 5 | 10.0 | 2.94 / 2.93 / 2.94 / 2.93 / 2.88 |
| 5 | 60 | d02 | 91 | 1.102 | 1.51 | 1.024 | 5 | 13.2 | 2.73 / 2.73 / 2.74 / 2.76 / 2.73 |
| 11 | 85 | d01 | 91 | 1.022 | 1.35 | 0.852 | 5 | 9.0 | 2.18 / 2.17 / 2.21 / 2.15 / 2.18 |
| 14 | 85 | d02 | 91 | 1.088 | 1.61 | 0.994 | 5 | 10.5 | 2.45 / 2.41 / 2.40 / 2.45 / 2.41 |

For scale, μ0′/μ0 over all six nodes' rows with evidence: days 4–6: mean 1.160, above 1 in 44.8 % of rows, 99th percentile 3.16, largest 20.8, mean inside repair runs 4.38; days 7–10: mean 1.172, above 1 in 48.6 % of rows, 99th percentile 3.22, largest 33.9, mean inside repair runs 3.95.

**Criterion (PLAN §3, A1).** k without the repair mask at most 60: 24.6 → met. The four network faults detected within 60 s: 28.2, 26.0, 22.7, 26.9 s → met. **A1 meets its criterion.** (Under the A1f reading: k 24.6, T_D 28.2, 26.0, 22.7, 26.9 s.)

## 4. A2: evidence cap and time to trust

One continuous CUSUM per unit over the false-alarm-set rows of days 7–11 (from the first row of day 7, G = 0), uncapped and capped at G ≤ (k + 5) ln 10. Suspected = from an onset (φ ≥ k while armed) to the re-arm (φ < k − 1). Time to trust = from the fault's end to the end of the interval in which the faulted unit re-arms.

The rows `F7 A0u` use A0's per-unit k (PLAN §3, A0: one k per unit, for information). They were added after the first run of this script (2 December, 23:24 UTC) showed that F7-rel at the pooled k is never suspected in a disk-delay episode, so its time to trust cannot be measured there; they are information only, and no criterion, branch or "capped = uncapped" statement below counts them.

### Time from each claimed fault's end to re-arm

| signal | variant | k | ep | load | node | peak φ in the fault (uncapped) | φ at the fault's end (unc / cap) | time to trust: uncapped | mean decrement, φ per row (uncapped) | time to trust: capped |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | V1 | 166.3 | 1 | 60 | d01 | 1,744 | 1,744 / 171.3 | 17,276 s (287.9 min) [ep 6 on the node before the re-arm] | 0.92 | 76 s (1.3 min) |
| F11 | V1 | 166.3 | 5 | 60 | d02 | 1,399 | 1,399 / 171.3 | 13,475 s (224.6 min) | 0.92 | 75 s (1.2 min) |
| F11 | V1 | 166.3 | 11 | 85 | d01 | 1,618 | 1,618 / 171.3 | 6,950 s (115.8 min) | 2.10 | 30 s (0.5 min) |
| F11 | V1 | 166.3 | 14 | 85 | d02 | 1,344 | 1,344 / 171.3 | 13,346 s (222.4 min) [ep 19 on the node before the re-arm] | 0.89 | 46 s (0.8 min) |
| F11 | V3 | 41.2 | 1 | 60 | d01 | 1,744 | 1,744 / 46.2 | 19,356 s (322.6 min) [ep 6 on the node before the re-arm] | 0.88 | 76 s (1.3 min) |
| F11 | V3 | 41.2 | 5 | 60 | d02 | 1,399 | 1,399 / 46.2 | 14,375 s (239.6 min) | 0.95 | 75 s (1.2 min) |
| F11 | V3 | 41.2 | 11 | 85 | d01 | 1,618 | 1,618 / 46.2 | 7,580 s (126.3 min) | 2.09 | 30 s (0.5 min) |
| F11 | V3 | 41.2 | 14 | 85 | d02 | 1,344 | 1,344 / 46.2 | 14,666 s (244.4 min) [ep 19 on the node before the re-arm] | 0.89 | 46 s (0.8 min) |
| F11 | A1 | 24.6 | 1 | 60 | d01 | 1,278 | 1,278 / 29.6 | 8,066 s (134.4 min) | 1.56 | 66 s (1.1 min) |
| F11 | A1 | 24.6 | 5 | 60 | d02 | 1,312 | 1,312 / 29.6 | 10,985 s (183.1 min) | 1.18 | 75 s (1.2 min) |
| F11 | A1 | 24.6 | 11 | 85 | d01 | 1,593 | 1,593 / 29.6 | 6,130 s (102.2 min) | 2.57 | 30 s (0.5 min) |
| F11 | A1 | 24.6 | 14 | 85 | d02 | 1,260 | 1,260 / 29.6 | 8,996 s (149.9 min) | 1.38 | 46 s (0.8 min) |
| F7 | A0 | 183.3 | 2 | 60 | d03 | 171 | 167 / 166.6 | not suspected at the fault's end |  | not suspected at the fault's end |
| F7 | A0 | 183.3 | 7 | 60 | d04 | 149 | 149 / 148.9 | not suspected at the fault's end |  | not suspected at the fault's end |
| F7 | A0 | 183.3 | 12 | 85 | d03 | 171 | 171 / 171.0 | not suspected at the fault's end |  | not suspected at the fault's end |
| F7 | A0 | 183.3 | 16 | 85 | d04 | 145 | 143 / 142.9 | not suspected at the fault's end |  | not suspected at the fault's end |
| F7 | A0u (information) | 73.2 | 2 | 60 | d03 | 171 | 167 / 74.0 | 710 s (11.8 min) | 1.38 | 30 s (0.5 min) |
| F7 | A0u (information) | 23.2 | 7 | 60 | d04 | 149 | 149 / 28.2 | 1,615 s (26.9 min) | 0.79 | 65 s (1.1 min) |
| F7 | A0u (information) | 73.2 | 12 | 85 | d03 | 171 | 171 / 78.2 | 1,451 s (24.2 min) | 0.68 | 41 s (0.7 min) |
| F7 | A0u (information) | 23.2 | 16 | 85 | d04 | 145 | 143 / 26.3 | 2,169 s (36.1 min) | 0.56 | 89 s (1.5 min) |

### Days 7–10 under the cap: alarm onsets and suspected time

| signal | variant | k | cap φ | onsets days 7–10: uncapped | capped | suspected time days 7–10 (s): uncapped | capped (s) | still suspected at the end of day 10 (unc / cap) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | V1 | 166.3 | k + 5 | 0 | 0 | 0 | 0 | 0 / 0 |
| F11 | V3 | 41.2 | k + 5 | 2 | 2 | 1,410 | 1,150 | 0 / 0 |
| F11 | A1 | 24.6 | k + 5 | 0 | 0 | 0 | 0 | 0 / 0 |
| F7 | A0 | 183.3 | k + 5 | 1 | 1 | 12,690 | 5,450 | 0 / 0 |
| F7 | A0u | per unit | k + 5 | 24 | 36 | 28,720 | 15,280 | 0 / 0 |

### Detection times

| signal | variant | k | ep | node | T_D restarted at the baseline (s) | continuous, uncapped (s) | continuous, capped (s) | φ at the baseline start (unc / cap) | φ at onset (unc / cap) | capped = uncapped | capped = restarted |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | V1 | 166.3 | 1 | d01 | 98.2 | 28.2 | 28.2 | 142.5 / 142.5 | 128.2 / 128.2 | yes | no |
| F11 | V1 | 166.3 | 5 | d02 | 116.0 | 116.0 | 116.0 | 26.7 / 26.7 | 0.0 / 0.0 | yes | yes |
| F11 | V1 | 166.3 | 11 | d01 | 92.7 | 92.7 | 92.7 | 5.3 / 5.3 | 0.0 / 0.0 | yes | yes |
| F11 | V1 | 166.3 | 14 | d02 | 116.9 | 116.9 | 116.9 | 0.0 / 0.0 | 0.0 / 0.0 | yes | yes |
| F11 | V3 | 41.2 | 1 | d01 | 28.2 | alarm at onset | 8.2 | 142.5 / 43.4 | 128.2 / 29.1 | no | no |
| F11 | V3 | 41.2 | 5 | d02 | 36.0 | 36.0 | 36.0 | 26.7 / 26.7 | 0.0 / 0.0 | yes | yes |
| F11 | V3 | 41.2 | 11 | d01 | 22.7 | 22.7 | 22.7 | 5.3 / 5.3 | 0.0 / 0.0 | yes | yes |
| F11 | V3 | 41.2 | 14 | d02 | 36.9 | 36.9 | 36.9 | 0.0 / 0.0 | 0.0 / 0.0 | yes | yes |
| F11 | A1 | 24.6 | 1 | d01 | 28.2 | 28.2 | 28.2 | 0.0 / 0.0 | 0.0 / 0.0 | yes | yes |
| F11 | A1 | 24.6 | 5 | d02 | 26.0 | 26.0 | 26.0 | 0.0 / 0.0 | 0.0 / 0.0 | yes | yes |
| F11 | A1 | 24.6 | 11 | d01 | 22.7 | 22.7 | 22.7 | 0.1 / 0.1 | 0.0 / 0.0 | yes | yes |
| F11 | A1 | 24.6 | 14 | d02 | 26.9 | 26.9 | 26.9 | 0.0 / 0.0 | 0.0 / 0.0 | yes | yes |
| F7 | A0 | 183.3 | 2 | d03 | none | none | none | 0.0 / 0.0 | 0.0 / 0.0 | yes | yes |
| F7 | A0 | 183.3 | 7 | d04 | none | none | none | 0.0 / 0.0 | 0.0 / 0.0 | yes | yes |
| F7 | A0 | 183.3 | 12 | d03 | none | none | none | 0.0 / 0.0 | 0.0 / 0.0 | yes | yes |
| F7 | A0 | 183.3 | 16 | d04 | none | none | none | 0.0 / 0.0 | 0.4 / 0.4 | yes | yes |
| F7 | A0u (information) | 73.2 | 2 | d03 | 381.3 | 381.3 | 381.3 | 0.0 / 0.0 | 0.0 / 0.0 | yes | yes |
| F7 | A0u (information) | 23.2 | 7 | d04 | 146.1 | 146.1 | 146.1 | 0.0 / 0.0 | 0.0 / 0.0 | yes | yes |
| F7 | A0u (information) | 73.2 | 12 | d03 | 381.8 | 381.8 | 381.8 | 0.0 / 0.0 | 0.0 / 0.0 | yes | yes |
| F7 | A0u (information) | 23.2 | 16 | d04 | 149.9 | 149.9 | 149.9 | 0.0 / 0.0 | 0.4 / 0.4 | yes | yes |

Capped against uncapped in the continuous run: NOT all unchanged (F11/V3 ep 1); per variant: F11/V1 unchanged, F11/V3 changed, F11/A1 unchanged, F7/A0 unchanged, F7/A0u unchanged. Capped continuous against the CUSUM restarted at each baseline: NOT all unchanged (F11/V1 ep 1, F11/V3 ep 1).

Day 11's rows begin 2026-10-27 08:07:20 UTC, before episode 1's baseline (2026-10-27 08:24:49): in the continuous run d01's F11 (V1, uncapped) reaches φ 145.3 at 2026-10-27 08:24:10 in those rows and stands at 128.2 at the onset.

Run time 62 s, peak resident memory 2.44 GB.

