# EXPLORE-11: F11's and LINKR's thresholds set on the training days alone — results

Generated 2026-10-31 05:24:27 UTC by `sigphi/tests/x11_thresholds.py`. Exploratory, decides nothing. Frozen model SHA-256 `3235309d…`; ktlib read only. Plan: `killtest/results/confirm/explore/PLAN-11.md`.

Budget per CUSUM: one alarm per 544,320 intervals (0.1111 per pair-week). Threshold rule: smallest k (steps of 0.1, upward from 2.0) whose training-day (4–6) excursion count over the field's units is at most floor(training exposure / 544,320). Judged on days 7–10 (one run from the first row of day 7) and on the 22 fault episodes of day 11 (`_fault_field` replica).

## 1. What the masks remove (rows of the false-alarm set with a finite frozen increment)

| field | days | exposure (frozen) | V3 repair mask | V4 load mask | V5 either |
| --- | --- | --- | --- | --- | --- |
| F11 | days 4–6 | 148,369 | 342 (0.23 %) | 32,353 (21.81 %) | 32,490 (21.90 %) |
| F11 | days 7–10 | 197,815 | 485 (0.25 %) | 42,957 (21.72 %) | 43,165 (21.82 %) |
| F11 | day 11 | 31,458 | 0 (0.00 %) | 1,779 (5.66 %) | 1,779 (5.66 %) |
| LINKR | days 4–6 | 741,813 | 1,710 (0.23 %) | 186,963 (25.20 %) | 187,417 (25.26 %) |
| LINKR | days 7–10 | 989,029 | 2,425 (0.25 %) | 246,591 (24.93 %) | 247,327 (25.01 %) |
| LINKR | day 11 | 157,290 | 0 (0.00 %) | 13,220 (8.40 %) | 13,220 (8.40 %) |

Repair runs: 54 `start`–`end` pairs on days 2–10 (none on day 11), 32 s median, 33.5 min in all. Load changes (> 10% between consecutive intervals of a node, all days): d01 5,900, d02 4,695, d03 3,891, d04 3,669, d05 3,924, d06 3,788; intervals following an x_req of exactly 0 (not flagged by the rule): d01 10, d02 9, d03 10, d04 10, d05 10, d06 10.

## 2. Replication of the registered files at the frozen threshold

Before any variant is read: the frozen CUSUM on days 7–10 reproduces `verdict.json`'s per-unit alarms and exposure for F11 and LINKR, the fault-day `td_unit` records reproduce `faults.json` for both fields in all 22 episodes, the attribution rule reproduces `attribution.json`, and the vectorised search helpers agree with `cusum.cusum_path` / `cusum.excursions`: **identical**.

## 3. Thresholds from the training days (4–6) by the budget rule

| field | variant | training exposure | allowed excursions | k | excursions at k | frozen k | training alarms at the frozen k under this variant | excursions at k = 3 / 10 / 20 / 50 | non-monotone above k |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | V1 | 148,369 | 0 | 166.3 | 0 | 6.12 | 413 | 908 / 170 / 39 / 17 | none |
| F11 | V2 | 148,369 | 0 | 166.3 | 0 | 6.12 | 29 | 46 / 25 / 20 / 17 | none |
| F11 | V3 | 148,027 | 0 | 41.2 | 0 | 6.12 | 395 | 890 / 152 / 21 /  | none |
| F11 | V4 | 116,016 | 0 | 119.6 | 0 | 6.12 | 57 | 107 / 40 / 25 / 9 | none |
| F11 | V5 | 115,879 | 0 | 20.3 | 0 | 6.12 | 8 | 16 / 5 / 1 /  | none |
| F11 | V2f | 148,369 | 0 | 41.2 | 0 | 6.12 | 29 | 243 / 22 / 19 / 0 | none |
| LINKR | V1 | 741,813 | 1 | 41.4 | 1 | 6.15 | 361 | 955 / 189 / 47 /  | none |
| LINKR | V2 | 741,813 | 1 | 41.4 | 1 | 6.15 | 347 | 754 / 187 / 46 /  | none |
| LINKR | V3 | 740,103 | 1 | 34.5 | 1 | 6.15 | 277 | 868 / 117 / 23 /  | 2 values (38.1–38.2) |
| LINKR | V4 | 554,850 | 1 | 30.4 | 1 | 6.15 | 225 | 698 / 89 / 18 /  | none |
| LINKR | V5 | 554,396 | 1 | 30.4 | 1 | 6.15 | 188 | 491 / 68 / 13 /  | none |
| LINKR | V2f | 741,813 | 1 | 34.5 | 1 | 6.15 | 347 | 913 / 179 / 29 /  | 2 values (37.9–38.0) |

V2's clip is `k ln 10 / 3` for the candidate k itself; V2f (for information) clips at the frozen `h / 3` of each unit. "Non-monotone above k" lists candidate thresholds above the chosen one whose count exceeds the allowed number.

## 4. Days 7–10 at each variant's k: alarms, rate per pair-week, against the budget

| field | variant | k | alarms | exposure | per day 7/8/9/10 | per pair-week | × budget | budget allows over this exposure | units with an alarm | worst unit | share in a step transient |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F11 | frozen | 6.12 | 518 | 197,815 | 167 / 166 / 119 / 66 | 158.373 | 1,425.4 | 0.36 | 6 of 6 | d06 (107) | 83 % |
| F11 | V1 | 166.3 | 0 | 197,815 | 0 / 0 / 0 / 0 | 0.000 | 0.0 | 0.36 | 0 of 6 | — | — |
| F11 | V2 | 166.3 | 0 | 197,815 | 0 / 0 / 0 / 0 | 0.000 | 0.0 | 0.36 | 0 of 6 | — | — |
| F11 | V3 | 41.2 | 2 | 197,330 | 1 / 0 / 1 / 0 | 0.613 | 5.5 | 0.36 | 2 of 6 | d05 (1) | 0 % |
| F11 | V4 | 119.6 | 0 | 154,858 | 0 / 0 / 0 / 0 | 0.000 | 0.0 | 0.28 | 0 of 6 | — | — |
| F11 | V5 | 20.3 | 3 | 154,650 | 3 / 0 / 0 / 0 | 1.173 | 10.6 | 0.28 | 3 of 6 | d03 (1) | 0 % |
| F11 | V2f | 41.2 | 1 | 197,815 | 0 / 0 / 1 / 0 | 0.306 | 2.8 | 0.36 | 1 of 6 | d01 (1) | 0 % |
| LINKR | frozen | 6.15 | 579 | 989,029 | 138 / 139 / 122 / 180 | 35.406 | 318.7 | 1.82 | 30 of 30 | d03>d02 (48) | 19 % |
| LINKR | V1 | 41.4 | 0 | 989,029 | 0 / 0 / 0 / 0 | 0.000 | 0.0 | 1.82 | 0 of 30 | — | — |
| LINKR | V2 | 41.4 | 0 | 989,029 | 0 / 0 / 0 / 0 | 0.000 | 0.0 | 1.82 | 0 of 30 | — | — |
| LINKR | V3 | 34.5 | 0 | 986,604 | 0 / 0 / 0 / 0 | 0.000 | 0.0 | 1.81 | 0 of 30 | — | — |
| LINKR | V4 | 30.4 | 1 | 742,438 | 0 / 0 / 1 / 0 | 0.081 | 0.7 | 1.36 | 1 of 30 | d06>d03 (1) | 0 % |
| LINKR | V5 | 30.4 | 0 | 741,702 | 0 / 0 / 0 / 0 | 0.000 | 0.0 | 1.36 | 0 of 30 | — | — |
| LINKR | V2f | 34.5 | 0 | 989,029 | 0 / 0 / 0 / 0 | 0.000 | 0.0 | 1.82 | 0 of 30 | — | — |

`frozen` is the registered detector (verdict.json's line), for scale. The budget's 1/9 per pair-week equals one alarm per 544,320 intervals, so over days 7–10 it allows the number in the 'budget allows' column; any variant with more alarms than that is over budget, and '× budget' says by how much.

## 5. The 22 fault episodes of day 11 at each variant's k

F11's and LINKR's records are recomputed as `_fault_field` does with the variant's increments and k; the episode's T_D (judged fields / any field) follows `_episode_td` and the named resource the attribution rule, with every other field's record as frozen (`faults.json`). LINKR's T_D is the earliest of its five monitor links below threshold at onset. 'masked' counts rows without evidence inside the fault window on the faulted node's F11 CUSUM (V4's own effect on the fault).

### The four network faults

| ep | fault | load | node | injected | frozen: F11 T_D / LINKR T_D | frozen: episode T_D judged / any | frozen: named | V1: F11 / LINKR T_D | V1: episode T_D / named | V2: F11 / LINKR T_D | V2: episode T_D / named | V3: F11 / LINKR T_D | V3: episode T_D / named | V4: F11 / LINKR T_D | V4: episode T_D / named | V5: F11 / LINKR T_D | V5: episode T_D / named |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | net | 60 | d01 | network | 8.2 / 88.2 | 8.2 / 8.2 (F11) | network ✓ | 98.2 / none | 98.2 / 98.2 (F11); network ✓ | 98.2 / none | 98.2 / 98.2 (F11); network ✓ | 28.2 / none | 28.2 / 28.2 (F11); network ✓ | 78.2 / none [masked 9] | 78.2 / 78.2 (F11); network ✓ | 28.2 / none [masked 9] | 28.2 / 28.2 (F11); network ✓ |
| 5 | net | 60 | d02 | network | 6.0 / none | 6.0 / 6.0 (F11) | network ✓ | 116.0 / none | 116.0 / 116.0 (F11); network ✓ | 116.0 / none | 116.0 / 116.0 (F11); network ✓ | 36.0 / none | 36.0 / 36.0 (F11); network ✓ | 86.0 / none | 86.0 / 86.0 (F11); network ✓ | 26.0 / none | 26.0 / 26.0 (F11); network ✓ |
| 11 | net | 85 | d01 | network | 12.7 / none | 12.7 / 12.7 (F11) | network ✓ | 92.7 / none | 92.7 / 92.7 (F11); network ✓ | 92.7 / none | 92.7 / 92.7 (F11); network ✓ | 22.7 / none | 22.7 / 22.7 (F11); network ✓ | 72.7 / none | 72.7 / 72.7 (F11); network ✓ | 32.7 / none | 32.7 / 32.7 (F11); network ✓ |
| 14 | net | 85 | d02 | network | 6.9 / 706.9 | 6.9 / 6.9 (F11) | network ✓ | 116.9 / none | 116.9 / 116.9 (F11); network ✓ | 116.9 / none | 116.9 / 116.9 (F11); network ✓ | 36.9 / none | 36.9 / 36.9 (F11); network ✓ | 86.9 / none | 86.9 / 86.9 (F11); network ✓ | 26.9 / none | 26.9 / 26.9 (F11); network ✓ |

### The other 18 episodes

| ep | fault | load | node | injected | frozen: F11 T_D / LINKR T_D | frozen: episode T_D judged / any | frozen: named | V1: F11 / LINKR T_D | V1: episode T_D / named | V2: F11 / LINKR T_D | V2: episode T_D / named | V3: F11 / LINKR T_D | V3: episode T_D / named | V4: F11 / LINKR T_D | V4: episode T_D / named | V5: F11 / LINKR T_D | V5: episode T_D / named |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | ddelay | 60 | d03 | disk | 551.3 / none | 31.3 / 31.3 (F7) | disk ✓ | none / none | 31.3 / 31.3 (F7); disk ✓ | none / none | 31.3 / 31.3 (F7); disk ✓ | none / none | 31.3 / 31.3 (F7); disk ✓ | none / none [masked 24] | 31.3 / 31.3 (F7); disk ✓ | none / none [masked 24] | 31.3 / 31.3 (F7); disk ✓ |
| 3 | disk | 60 | d04 | disk | none / none | none / none (—) | — | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — |
| 4 | cpu_large | 60 | d05 | cpu | none / 55.9 | 645.9 / 55.9 (LINKR) | network ✗ | none / 725.9 | 645.9 / 645.9 (F3); unattributed ✗ | none / 725.9 | 645.9 / 645.9 (F3); unattributed ✗ | none / 555.9 | 645.9 / 555.9 (LINKR); network ✗ | none / 135.9 [masked 20] | 645.9 / 135.9 (LINKR); network ✗ | none / 135.9 [masked 20] | 645.9 / 135.9 (LINKR); network ✗ |
| 6 | cpu | 60 | d01 | cpu | none / none | 759.8 / 759.8 (F3) | cpu ✓ | none / none | 759.8 / 759.8 (F3); cpu ✓ | none / none | 759.8 / 759.8 (F3); cpu ✓ | none / none | 759.8 / 759.8 (F3); cpu ✓ | none / none [masked 4] | 759.8 / 759.8 (F3); cpu ✓ | none / none [masked 4] | 759.8 / 759.8 (F3); cpu ✓ |
| 7 | ddelay | 60 | d04 | disk | none / none | 36.1 / 36.1 (F7) | disk ✓ | none / none | 36.1 / 36.1 (F7); disk ✓ | none / none | 36.1 / 36.1 (F7); disk ✓ | none / none | 36.1 / 36.1 (F7); disk ✓ | none / none | 36.1 / 36.1 (F7); disk ✓ | none / none | 36.1 / 36.1 (F7); disk ✓ |
| 8 | disk | 60 | d05 | disk | none / 661.0 | none / 661.0 (LINKR) | network ✗ | none / none | none / 811.0 (F3); cpu ✗ | none / none | none / 811.0 (F3); cpu ✗ | none / none | none / 811.0 (F3); cpu ✗ | none / none [masked 68] | none / 811.0 (F3); cpu ✗ | none / none [masked 68] | none / 811.0 (F3); cpu ✗ |
| 9 | cpu | 60 | d03 | cpu | none / none | none / 49.3 (F4) | cpu ✓ | none / none | none / 49.3 (F4); cpu ✓ | none / none | none / 49.3 (F4); cpu ✓ | none / none | none / 49.3 (F4); cpu ✓ | none / none | none / 49.3 (F4); cpu ✓ | none / none | none / 49.3 (F4); cpu ✓ |
| 10 | cpu_large | 60 | d06 | cpu | none / 596.6 | none / 596.6 (LINKR) | network ✗ | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — |
| 12 | ddelay | 85 | d03 | disk | none / none | 31.8 / 31.8 (F7) | disk ✓ | none / none | 31.8 / 31.8 (F7); disk ✓ | none / none | 31.8 / 31.8 (F7); disk ✓ | none / none | 31.8 / 31.8 (F7); disk ✓ | none / none [masked 28] | 31.8 / 31.8 (F7); disk ✓ | none / none [masked 28] | 31.8 / 31.8 (F7); disk ✓ |
| 13 | disk | 85 | d04 | disk | none / none | none / none (—) | — | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — | none / none [masked 7] | none / none (—); — | none / none [masked 7] | none / none (—); — |
| 15 | cpu | 85 | d01 | cpu | none / none | 793.9 / 793.9 (F3) | unattributed ✗ | none / none | 793.9 / 793.9 (F3); unattributed ✗ | none / none | 793.9 / 793.9 (F3); unattributed ✗ | none / none | 793.9 / 793.9 (F3); unattributed ✗ | none / none | 793.9 / 793.9 (F3); unattributed ✗ | none / none | 793.9 / 793.9 (F3); unattributed ✗ |
| 16 | ddelay | 85 | d04 | disk | none / none | 39.9 / 39.9 (F7) | disk ✓ | none / none | 39.9 / 39.9 (F7); disk ✓ | none / none | 39.9 / 39.9 (F7); disk ✓ | none / none | 39.9 / 39.9 (F7); disk ✓ | none / none [masked 8] | 39.9 / 39.9 (F7); disk ✓ | none / none [masked 8] | 39.9 / 39.9 (F7); disk ✓ |
| 17 | disk | 85 | d05 | disk | none / 137.8 | none / 137.8 (LINKR) | network ✗ | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — | none / none [masked 59] | none / none (—); — | none / none [masked 59] | none / none (—); — |
| 18 | cpu | 85 | d03 | cpu | none / 127.8 | none / 127.8 (LINKR) | network ✗ | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — |
| 19 | mem | 60 | d02 | memory | none / none | none / 16.5 (F5) | memory ✓ | none / none | none / 16.5 (F5); memory ✓ | none / none | none / 16.5 (F5); memory ✓ | none / none | none / 16.5 (F5); memory ✓ | none / none | none / 16.5 (F5); memory ✓ | none / none | none / 16.5 (F5); memory ✓ |
| 20 | mem | 60 | d06 | memory | none / 733.7 | none / 733.7 (LINKR) | network ✗ | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — |
| 21 | mem | 85 | d02 | memory | none / none | none / none (—) | — | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — | none / none [masked 7] | none / none (—); — | none / none [masked 7] | none / none (—); — |
| 22 | mem | 85 | d06 | memory | none / none | none / none (—) | — | none / none | none / none (—); — | none / none | none / none (—); — | none / none | none / none (—); — | none / none [masked 7] | none / none (—); — | none / none [masked 7] | none / none (—); — |

### Summary over the 22 episodes

| variant | F11 k / LINKR k | episodes detected (frozen) | named correctly (frozen) | named resource changed | detected changed | net faults: F11 T_D (frozen judged T_D) | F11 rows masked in fault windows (22 episodes) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V1 | 166.3 / 41.4 | 14 (18) | 11 (11) | 6 | 4 | 98.2 (8.2); 116.0 (6.0); 92.7 (12.7); 116.9 (6.9) | 0 |
| V2 | 166.3 / 41.4 | 14 (18) | 11 (11) | 6 | 4 | 98.2 (8.2); 116.0 (6.0); 92.7 (12.7); 116.9 (6.9) | 0 |
| V3 | 41.2 / 34.5 | 14 (18) | 11 (11) | 5 | 4 | 28.2 (8.2); 36.0 (6.0); 22.7 (12.7); 36.9 (6.9) | 0 |
| V4 | 119.6 / 30.4 | 14 (18) | 11 (11) | 5 | 4 | 78.2 (8.2); 86.0 (6.0); 72.7 (12.7); 86.9 (6.9) | 241 |
| V5 | 20.3 / 30.4 | 14 (18) | 11 (11) | 5 | 4 | 28.2 (8.2); 26.0 (6.0); 32.7 (12.7); 26.9 (6.9) | 241 |
| V2f | 41.2 / 34.5 | 14 (18) | 12 (11) | 6 | 4 | 208.2 (8.2); 206.0 (6.0); 202.7 (12.7); 206.9 (6.9) | 0 |

## 6. What sets each k: the largest training-day excursions under each variant (F11)

### V1 (k = 166.3): the six largest excursions at k = 3 on days 4–6

| node | day | onset (UTC) | peak φ | rows ≥ 2 | seg | s since step | in a repair run | load-masked |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d05 | 6 | 2026-10-22 10:46:00 | 166.3 | 113 | repair | -4 | True | True |
| d06 | 5 | 2026-10-21 10:43:10 | 156.7 | 113 | repair | 6 | True | True |
| d03 | 6 | 2026-10-22 10:46:00 | 153.8 | 143 | repair | -4 | True | True |
| d06 | 6 | 2026-10-22 10:46:10 | 128.1 | 90 | repair | 6 | True | True |
| d04 | 5 | 2026-10-21 10:43:10 | 125.1 | 91 | repair | 6 | True | True |
| d04 | 4 | 2026-10-19 22:44:10 | 117.6 | 93 | repair | 6 | True | True |

### V2 (k = 166.3): the six largest excursions at k = 3 on days 4–6

| node | day | onset (UTC) | peak φ | rows ≥ 2 | seg | s since step | in a repair run | load-masked |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d05 | 6 | 2026-10-22 10:46:00 | 166.3 | 113 | repair | -4 | True | True |
| d06 | 5 | 2026-10-21 10:43:10 | 156.7 | 113 | repair | 6 | True | True |
| d03 | 6 | 2026-10-22 10:46:00 | 153.8 | 143 | repair | -4 | True | True |
| d06 | 6 | 2026-10-22 10:46:10 | 128.1 | 90 | repair | 6 | True | True |
| d04 | 5 | 2026-10-21 10:43:10 | 125.1 | 91 | repair | 6 | True | True |
| d04 | 4 | 2026-10-19 22:44:10 | 117.6 | 93 | repair | 6 | True | True |

### V3 (k = 41.2): the six largest excursions at k = 3 on days 4–6

| node | day | onset (UTC) | peak φ | rows ≥ 2 | seg | s since step | in a repair run | load-masked |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d03 | 5 | 2026-10-21 16:07:30 | 41.2 | 108 | block | 324 | False | True |
| d02 | 5 | 2026-10-21 06:44:30 | 40.9 | 112 | block | 86 | False | False |
| d02 | 4 | 2026-10-20 13:53:10 | 36.8 | 35 | spikes | 485 | False | False |
| d01 | 5 | 2026-10-21 06:44:30 | 34.9 | 43 | block | 86 | False | False |
| d03 | 4 | 2026-10-20 13:53:10 | 29.6 | 27 | spikes | 485 | False | False |
| d06 | 5 | 2026-10-21 12:55:10 | 28.1 | 11 | block | 5 | False | True |

### V4 (k = 119.6): the six largest excursions at k = 3 on days 4–6

| node | day | onset (UTC) | peak φ | rows ≥ 2 | seg | s since step | in a repair run | load-masked |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d03 | 6 | 2026-10-22 10:47:30 | 119.5 | 109 | repair | 86 | True | False |
| d06 | 5 | 2026-10-21 10:44:20 | 99.1 | 81 | repair | 76 | True | False |
| d05 | 6 | 2026-10-22 10:47:20 | 94.8 | 65 | repair | 76 | True | False |
| d06 | 6 | 2026-10-22 10:47:30 | 93.6 | 62 | repair | 86 | True | False |
| d04 | 4 | 2026-10-19 22:45:20 | 75.3 | 60 | repair | 76 | True | False |
| d03 | 5 | 2026-10-21 10:44:20 | 64.7 | 57 | repair | 76 | True | False |

### V5 (k = 20.3): the six largest excursions at k = 3 on days 4–6

| node | day | onset (UTC) | peak φ | rows ≥ 2 | seg | s since step | in a repair run | load-masked |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d02 | 5 | 2026-10-21 06:44:30 | 20.3 | 84 | block | 86 | False | False |
| d01 | 5 | 2026-10-21 06:46:10 | 13.3 | 14 | block | 186 | False | False |
| d03 | 4 | 2026-10-20 03:46:40 | 12.6 | 20 | block | 154 | False | False |
| d03 | 5 | 2026-10-21 16:08:40 | 11.9 | 41 | block | 394 | False | False |
| d01 | 4 | 2026-10-20 03:46:30 | 10.9 | 22 | block | 144 | False | False |
| d06 | 4 | 2026-10-20 03:46:40 | 10.3 | 14 | block | 154 | False | False |

### V2f (k = 41.2): the six largest excursions at k = 3 on days 4–6

| node | day | onset (UTC) | peak φ | rows ≥ 2 | seg | s since step | in a repair run | load-masked |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d06 | 6 | 2026-10-22 10:46:10 | 41.2 | 41 | repair | 6 | True | True |
| d03 | 6 | 2026-10-22 10:46:10 | 40.3 | 62 | repair | 6 | True | True |
| d05 | 6 | 2026-10-22 10:46:10 | 38.3 | 41 | repair | 6 | True | True |
| d04 | 6 | 2026-10-22 10:46:10 | 37.4 | 45 | repair | 6 | True | True |
| d01 | 6 | 2026-10-22 10:46:10 | 37.3 | 48 | repair | 6 | True | True |
| d06 | 5 | 2026-10-21 10:43:10 | 37.2 | 41 | repair | 6 | True | True |

