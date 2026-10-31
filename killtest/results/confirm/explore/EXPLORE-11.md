# EXPLORE-11: F11's and LINKR's thresholds set on the training days alone — results (exploratory, labelled; decides nothing)

**Run 2026-10-31 05:30 UTC** (`sigphi/tests/x11_thresholds.py`, 90 s, peak 1.9 GB; plan `PLAN-11.md`, committed `747ce92` before any computation). Full output: `tables/x11_report.md`, `tables/x11_summary.json`; per-alarm rows in `sigphi/tests/out/explore-11/alarms_<variant>_<field>.csv` (git-ignored). ktlib, the frozen model and the archive were read only; nothing registered changed; nothing here decides anything.

**Replication first.** At the frozen threshold the script reproduces `verdict.json`'s per-unit alarms and exposure for F11 (518 / 197,815) and LINKR (579 / 989,029), every `td_unit` record of `faults.json` for both fields in all 22 episodes, and `attribution.json`'s detected/named for all 22; the vectorised search helpers agree with `cusum.cusum_path` and `cusum.excursions`. Identical.

**A first run and its bug (disclosure).** The first run (05:17 UTC, outputs kept at `sigphi/tests/out/explore-11-run1/`, git-ignored) pre-clipped the training increments at k = 1.0 before the per-candidate clip, so V2 and V5 were thresholded with a 0.77-nat clip instead of `k ln 10 / 3` and came out at k = 7.2 and 2.9 for F11 (42 and 31 alarms on days 7–10). The script was fixed (the clip is applied per candidate k; ktlib's own count at the chosen k is now asserted to meet the allowed number) and re-run in full. Every number of V1, V3, V4, V2f, the masks and the replication is identical between the two runs (checked field by field before this report was written); only V2 and V5 changed. The variant definitions of the plan did not change.

## 1. What the masks remove
| field | days | exposure (frozen) | V3 repair mask | V4 load mask | V5 either |
| --- | --- | --- | --- | --- | --- |
| F11 | days 4–6 | 148,369 | 342 (0.23 %) | 32,353 (21.81 %) | 32,490 (21.90 %) |
| F11 | days 7–10 | 197,815 | 485 (0.25 %) | 42,957 (21.72 %) | 43,165 (21.82 %) |
| F11 | day 11 | 31,458 | 0 (0.00 %) | 1,779 (5.66 %) | 1,779 (5.66 %) |
| LINKR | days 4–6 | 741,813 | 1,710 (0.23 %) | 186,963 (25.20 %) | 187,417 (25.26 %) |
| LINKR | days 7–10 | 989,029 | 2,425 (0.25 %) | 246,591 (24.93 %) | 247,327 (25.01 %) |
| LINKR | day 11 | 157,290 | 0 (0.00 %) | 13,220 (8.40 %) | 13,220 (8.40 %) |

Repair runs: 54 `start`–`end` pairs on days 2–10 (none on day 11), 32 s median, 33.5 min in all. Load changes (> 10% between consecutive intervals of a node, all days): d01 5,900, d02 4,695, d03 3,891, d04 3,669, d05 3,924, d06 3,788; intervals following an x_req of exactly 0 (not flagged by the rule): d01 10, d02 9, d03 10, d04 10, d05 10, d06 10.
## 2. Thresholds from days 4–6 by the budget rule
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
## 3. Days 7–10 at each variant's k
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
## 4. Day 11: the 22 episodes

F11's and LINKR's records recomputed as `_fault_field` does with the variant's increments and k; the episode's T_D and named resource by `_episode_td` and the attribution rule with every other field frozen. The four network faults first (full 22-row tables in `tables/x11_report.md`).

### The four network faults (ep 1, 5, 11, 14)

| ep | fault | load | node | injected | frozen: F11 T_D / LINKR T_D | frozen: episode T_D judged / any | frozen: named | V1: F11 / LINKR T_D | V1: episode T_D / named | V2: F11 / LINKR T_D | V2: episode T_D / named | V3: F11 / LINKR T_D | V3: episode T_D / named | V4: F11 / LINKR T_D | V4: episode T_D / named | V5: F11 / LINKR T_D | V5: episode T_D / named |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | net | 60 | d01 | network | 8.2 / 88.2 | 8.2 / 8.2 (F11) | network ✓ | 98.2 / none | 98.2 / 98.2 (F11); network ✓ | 98.2 / none | 98.2 / 98.2 (F11); network ✓ | 28.2 / none | 28.2 / 28.2 (F11); network ✓ | 78.2 / none [masked 9] | 78.2 / 78.2 (F11); network ✓ | 28.2 / none [masked 9] | 28.2 / 28.2 (F11); network ✓ |
| 5 | net | 60 | d02 | network | 6.0 / none | 6.0 / 6.0 (F11) | network ✓ | 116.0 / none | 116.0 / 116.0 (F11); network ✓ | 116.0 / none | 116.0 / 116.0 (F11); network ✓ | 36.0 / none | 36.0 / 36.0 (F11); network ✓ | 86.0 / none | 86.0 / 86.0 (F11); network ✓ | 26.0 / none | 26.0 / 26.0 (F11); network ✓ |
| 11 | net | 85 | d01 | network | 12.7 / none | 12.7 / 12.7 (F11) | network ✓ | 92.7 / none | 92.7 / 92.7 (F11); network ✓ | 92.7 / none | 92.7 / 92.7 (F11); network ✓ | 22.7 / none | 22.7 / 22.7 (F11); network ✓ | 72.7 / none | 72.7 / 72.7 (F11); network ✓ | 32.7 / none | 32.7 / 32.7 (F11); network ✓ |
| 14 | net | 85 | d02 | network | 6.9 / 706.9 | 6.9 / 6.9 (F11) | network ✓ | 116.9 / none | 116.9 / 116.9 (F11); network ✓ | 116.9 / none | 116.9 / 116.9 (F11); network ✓ | 36.9 / none | 36.9 / 36.9 (F11); network ✓ | 86.9 / none | 86.9 / 86.9 (F11); network ✓ | 26.9 / none | 26.9 / 26.9 (F11); network ✓ |

### Summary over the 22 episodes

| variant | F11 k / LINKR k | episodes detected (frozen) | named correctly (frozen) | named resource changed | detected changed | net faults: F11 T_D (frozen judged T_D) | F11 rows masked in fault windows (22 episodes) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V1 | 166.3 / 41.4 | 14 (18) | 11 (11) | 6 | 4 | 98.2 (8.2); 116.0 (6.0); 92.7 (12.7); 116.9 (6.9) | 0 |
| V2 | 166.3 / 41.4 | 14 (18) | 11 (11) | 6 | 4 | 98.2 (8.2); 116.0 (6.0); 92.7 (12.7); 116.9 (6.9) | 0 |
| V3 | 41.2 / 34.5 | 14 (18) | 11 (11) | 5 | 4 | 28.2 (8.2); 36.0 (6.0); 22.7 (12.7); 36.9 (6.9) | 0 |
| V4 | 119.6 / 30.4 | 14 (18) | 11 (11) | 5 | 4 | 78.2 (8.2); 86.0 (6.0); 72.7 (12.7); 86.9 (6.9) | 241 |
| V5 | 20.3 / 30.4 | 14 (18) | 11 (11) | 5 | 4 | 28.2 (8.2); 26.0 (6.0); 32.7 (12.7); 26.9 (6.9) | 241 |
| V2f | 41.2 / 34.5 | 14 (18) | 12 (11) | 6 | 4 | 208.2 (8.2); 206.0 (6.0); 202.7 (12.7); 206.9 (6.9) | 0 |

**What changed among the other 18 episodes.** Every changed naming is an episode where the frozen detector named **network wrongly** on a cpu, disk or memory fault because LINKR's frozen CUSUM alarmed inside the fault window. Episode 4 (cpu_large, 60 %): V1 and V2 → unattributed (the network component falls below the margin), V3–V5 still network ✗ (LINKR at k 30–35 still crosses, at 556 s / 136 s), V2f → **cpu ✓** (the one extra correct naming). Episode 8 (disk, 60 %): → cpu ✗ (named by F3) in every variant. Episodes 10 (cpu_large), 17 (disk), 18 (cpu) and 20 (mem): → undetected in every variant. Correct namings stay 11 of 22 in every variant (12 under V2f); no correctly named episode loses its name.

## 5. What sets each k (F11; the six largest training-day excursions at k = 3)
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
## 6. The expectations of PLAN-11 §4, checked

| # | Expectation (PLAN-11 §4) | Result | Held? |
| --- | --- | --- | --- |
| 1 | V1: F11 k 166.3, 0 alarms, net faults 93–117 s, named unchanged (known) | as known | yes |
| 1 | V1 LINKR: k 15–60; ≤ 10 alarms; detections lengthen or censor | k 41.4; 0 alarms; every LINKR detection in a fault window gone | yes |
| 1 | V1: no named resource changes | the four net faults unchanged; **six of the other 18 change** (all frozen "network ✗" attributions from LINKR alarms on cpu/disk/mem faults) | net faults yes; others **no** |
| 2 | V2: F11 k 12–40; 1–30 alarms; net faults 30–60 s | **k 166.3, identical to V1** in every number: the excursions that set k last 90–143 rows, so three clipped increments cross any k at which the clip bites; the clip removes 862 / 145 / 19 / 0 training excursions at k = 3 / 10 / 20 / 50 and none above | **no** |
| 2 | V2f (frozen h/3) gives a lower k than V2 | 41.2 against 166.3; but T_D 203–208 s (a 4.68-nat clip needs ≥ 20 intervals); 1 alarm on days 7–10 (2.8×) | yes, with that cost |
| 3 | V3: removes < 0.5 % | 0.23–0.25 % | yes |
| 3 | V3: F11 k 40–110; 5–40 alarms on days 7–10 | k 41.2; **2 alarms** (5.5× the budget): d05 day 9 at 5 % load 725 s into a trough step, d06 day 7 at 29 % 155 s into a diurnal step — neither in a transient nor a repair | k yes; alarms **no** (fewer) |
| 3 | V3: day 11 T_D shorter than V1's | 22.7–36.9 s against 92.7–116.9 s | yes |
| 4 | V4: removes 5–15 % | **21.7–25.2 %** (3,700–5,900 change intervals per node; the mask covers 7 intervals each) | **no** |
| 4 | V4: F11 k 60–170; < 20 alarms | k 119.6 (set by the repair excursions re-starting 76–86 s into the repair step, once the 70-s mask after the step's load change ends); 0 alarms | yes |
| 4 | V4 risk: the fault's own x_req change masks its first 60–70 s, T_D may exceed V1's | 241 rows masked inside the 22 fault windows (ep 1: 9); T_D 72.7–86.9 s, below V1's because k is lower | risk present, no delay beyond V1 |
| 5 | V5: F11 k 8–25; 0–5 alarms; net faults 30–90 s; others unchanged; removes < 16 % | k 20.3; 3 alarms (10.6×, all day 7); **26.0–32.7 s**; five others change (as V3); **21.8–25.3 %** removed | k and alarms yes; T_D borderline no; others no; share **no** |
| 6 | LINKR: k 10–60 in every variant; V5 within 10× the budget | 30.4–41.4; V3, V4, V5 and V2f at 0 or 1 alarm on days 7–10 (≤ 0.7×) | yes |
| 7 | Non-monotone counts possible under V2 | occurred for LINKR V3 and V2f instead (two candidate k just above the chosen one exceed the allowed count); none for V2 | reported |

## 7. Reading (decides nothing)

- The frozen count fields' alarms have two sources that the variants separate: the **daily repair's retransmit storm** (the eight largest training excursions; removed by V3 at 0.25 % of the exposure, which brings F11's training-day threshold from 166.3 to 41.2 and the network faults' T_D from 93–117 s to 23–37 s) and the **load-step bursts** (83 % of the frozen alarms; absorbed by a high threshold in V1, or removed by V4 at 22–25 % of the exposure).
- **Clipping at h/3 does nothing** when the clip is tied to the threshold in use (V2 = V1 exactly): the bursts that matter are sustained for minutes, not single intervals, once the threshold is above the single-interval crossings. A clip fixed at the frozen h/3 (V2f) does hold the alarms (1 in four days) at the price of a 200-s detection time.
- On days 7–10 the training-day threshold alone (V1) meets the budget for both fields with zero alarms; V3 has 2 F11 alarms in 4 days against 0.36 allowed (5.5×); V4 and LINKR under V3–V5 are at or under budget. **No variant brings F11 within the budget and keeps a detection time under a minute at the same time**; V3 is the closest (5.5×, 23–37 s).
- Setting the two count fields' thresholds on the training days changes six wrongly named episodes (frozen "network" on cpu, disk and memory faults) and no correctly named one; the correct count stays 11 of 22.
- What the campaign could register honestly, if the author chooses to: F11's and LINKR's thresholds from the training days by the budget rule (V1), with or without the repair mask (V3, which requires the host's repair report in the `work` message, SPEC §1.3) — each with the detection times above as the expected cost, and the training-day exposure stated as the basis of the threshold. The implied-rate check of A10 §8 should not be used for count fields (`CONFIRM_REPORT_ERRATA.md`, 31 Oct).
