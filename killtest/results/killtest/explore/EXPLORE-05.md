# EXPLORE-05: memory and disk-contention candidates, day-8 ground truth, cross-node correlation (EXPLORATORY)

**Exploratory, step 5 of the redesign plan. Not a pre-registered result and not a change to any verdict.**

## Answer

**None.** No memory or disk candidate both stays stable on days 5–7 under the burn-in and moves clearly in the
episodes where the node measurably slowed.
- **Stable on days 5–7 means** the frozen `judge_field` verdict is go (Model A, tests 5–7).
- **Moves clearly means** the frozen real-fault rule grades the episode go. For a continuous candidate that is
  lb ≥ 1.0 Δ₀; for a count candidate it is rate-ratio lb ≥ 3.0. The rule is applied to the 9 episodes of the added
  view (LOG.md 12:16).
- **A memory candidate is judged on the `mem` episodes and a disk candidate on the `disk` episodes.** Every other
  combination is in the tables too.

**The two halves never meet:**
- **Only the count candidates M5, M6 and M7 are stable** (go on both arms; every other candidate is kill). They
  do not move clearly:
  - their largest rate ratio in any `mem` episode is 1.77 (shared M5, mem 30% n02, which did not measurably slow);
  - in the view's `mem` episodes their rate-ratio lb is 0.77–1.70, below the kill line of 1.82 everywhere;
  - their grade is kill in all 5 view `mem` episodes on both arms.
- **The only candidate that moves clearly is D7** (vda ms per I/O). It reaches go in both view `disk` episodes on
  each arm:
  - lb 4.88 and 3.52 Δ₀ on dedicated; 1.89 and 2.29 on shared;
  - it also reaches go in 4 of 4 `disk` episodes on dedicated and 3 of 4 on shared.
  - **It is not stable:** verdict kill on both arms. Bias is kill on both arms (pooled 1.81 Δ₀ dedicated, 0.25
    shared). FA is kill on both arms (implied factor at the kill threshold 46.6 dedicated, 585 shared).
- **D6 and D8** (device in-flight I/Os) reach go in dedicated `mem` episodes: D6 at 60% and 85% on d02, and D8 at
  those two and at 60% on d03. That is the other kind of fault; in the `disk` episodes they are kill. Both are kill
  at burn-in.

### Expectation (c), recorded by the author before any Q5 run

> "(c) At least one memory candidate reaches the real-fault go line at 60% and 85% on the dedicated arm."

Fixed at 11:42: on dedicated, one and the same memory candidate (M1–M7) reaches the real-fault go line in both the
60% and the 85% `mem` episode.

**Not held.** No memory candidate reaches go in any dedicated `mem` episode, so (c) fails on either reading of
"the 60% episode" (d02 alone, or both d02 and d03).
- The closest are M1 and M2 at 60% on d03, both "between": lb 0.92 and 0.81 Δ₀, against a go line of 1.0.
- At 85% on d02 they are kill (lb −0.19 and −0.41).
- At 60% and 85%, the count candidates reach a rate-ratio lb of 1.53–1.70 (M6, M7) and 0.77–1.61 (M5), against a
  go line of 3.0.

### Expectations (a) and (b), for completeness

- **(a) held**, judged here with the 11:42 criteria on run 22 (`tables/q5_corr_summary.csv`, `mean`):
  - dedicated's mean pairwise correlation of A's F3 residuals rises at each step, 0.449 → 0.567 → 0.785 → 0.872
    (10 s → 1 min → 10 min → 1 h), and is above 0.8 at 1 h;
  - shared at 1 h is 0.749, below dedicated's.
- **(b) not held**, judged on coordinator latency after the switch to Jolokia (LOG.md 12:07, run 23):
  - disk below +10% fails on both arms;
  - mem at 60% and 85% at or above +25% fails in 4 of 6 episodes.

## How this was run

- **Plan and expectation first.** The plan, the candidate definitions and the author's expectation were written
  in `LOG.md` (11:42) and committed as `c25fd6c` (11:43:02), before any Q5 run.
  - The added view was defined at 12:16 and committed as `d8deb98` (12:16:46), before any candidate result
    existed.
- **Runs.** 19 (`q5_raw.py`), 21 (`q5_truth.py`, client latency stopped by the plan's rule), 22 (`q5_corr.py`),
  23 (`q5_jolokia.py`), 24 (`q5_candidates.py`, both arms, after run 20 was stopped), 25 (`q5_view.py`, this
  report), 26 (the `q5_raw.py` reader correction: M4, D3, D4, D7 and D8 rerun on both arms, then `q5_view.py`). Run 24's stops and fixes are in `LOG.md` (13:35, 14:04, 14:40); no result number was affected.
- **Model A's burn-in throughout:**
  - each candidate is built with `q2_lib.freeze_like`: curve on day 3, thresholds from day-4 residuals × 1.27,
    final curves on days 3–4;
  - it is judged by the frozen `judge_field` on days 5–7 (CI 0.90, 1000 reps);
  - day-8 shifts come from the frozen `stages._fault_field` on the faulted node.
- **The candidates enter as extra registry entries inside the Python process only.** `ktlib/`, `bin/`, `config/`,
  `frozen/` and the stage files were only read.
- **Every candidate and episode is reported, passing or not.**
- **What was seen before this report's definitions.** "Stable" (burn-in verdict go), "moves clearly" (real-fault
  grade go) and judging each kind on its own fault type are fixed in this report, not in the plan.
  - Before this report, while watching run 24, its logs had printed the burn-in summary and day-8 rows of every
    candidate; some of them were read then (M2–M5 in particular).
  - The plan fixed the go and kill lines and the view's episodes; the report only applies them.

## Ground truth and day-8 shifts, by arm

- **Grading.** Each cell is the shift's point estimate / its one-sided 90% lower bound, then the frozen real-fault
  grade:
  - continuous candidates in Δ₀, with go lb ≥ 1.0 and kill lb < 0.75;
  - count candidates (M5–M7) as a rate ratio, with go lb ≥ 3.0 and kill lb < 1.82;
  - "betw" is between the two lines.
- **Starred columns** are the added view's episodes: the faulted node clearly slowed, meaning its local read
  latency's 90% interval lies above zero (run 23, `local_read_pct_lo` > 0). `q5_view.py` checks that the episodes
  it finds equal the list fixed at 12:16.
- **Latency** is the faulted node's Jolokia % change, fault window against its own baseline, with a 90%
  moving-block bootstrap interval (`tables/q5_jolokia.csv`). Coordinator = read + write.
- **Episode 18 of the raw-derived candidates (M4, D3, D4, D7, D8) was filled in after a reader correction**
  (LOG.md 16:00). As first written, `q5_raw.py` dropped every raw record after 2026-10-09 21:10:00. The raw data
  run to 21:59:59, on the laptop and in the archive alike, so the reader, not the data, had left episode 18 (from
  21:21:52 dedicated, 21:29:37 shared) without values.
  - After the correction, only those ten episode-18 cells changed.
  - The five candidates' models and burn-in checks are byte-identical to before.

### dedicated: episodes (faulted node, % change fault vs own baseline, 90% interval)

| Ep | Fault | Node | Slowed (view) | Local read | Local write | Coordinator |
| --- | --- | --- | --- | --- | --- | --- |
| 15 | mem 30% | d02 | **yes** | +45 [+19, +64] | -0 [-16, +14] | +17 [+10, +29] |
| 16 | mem 60% | d02 | **yes** | +30 [+12, +107] | -20 [-28, -7] | +40 [+31, +63] |
| 18 | mem 60% | d03 | **yes** | +55 [+52, +61] | -6 [-19, +4] | +15 [+10, +23] |
| 17 | mem 85% | d02 | **yes** | +69 [+55, +77] | +7 [-7, +12] | +6 [-6, +15] |
| 4 | disk 30% | d02 | no | +8 [-17, +35] | -19 [-37, -9] | -35 [-56, -15] |
| 5 | disk 60% | d02 | no | -0 [-10, +15] | +1 [-12, +15] | +4 [-6, +21] |
| 12 | disk 60% | d03 | **yes** | +8 [+3, +13] | +15 [+5, +27] | -8 [-24, +5] |
| 6 | disk 85% | d02 | **yes** | +15 [+3, +32] | +15 [+1, +30] | +13 [+3, +22] |

### dedicated: day-8 shifts, point / lb, grade (cont in Δ₀; count: rate ratio)

| Cand | mem 30 d02* | mem 60 d02* | mem 60 d03* | mem 85 d02* | disk 30 d02 | disk 60 d02 | disk 60 d03* | disk 85 d02* |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M1 | 0.24 / -2.54 kill | -4.07 / -6.83 kill | 1.18 / 0.92 betw | 0.97 / -0.19 kill | -1.36 / -3.87 kill | -0.34 / -1.10 kill | 0.37 / -0.03 kill | 0.63 / -0.10 kill |
| M2 | 0.45 / -2.51 kill | -3.60 / -6.30 kill | 1.04 / 0.81 betw | 0.47 / -0.41 kill | -1.55 / -4.35 kill | -0.78 / -1.54 kill | -0.16 / -0.47 kill | 0.06 / -0.65 kill |
| M3 | -1.07 / -3.59 kill | -13.88 / -22.38 kill | -1.20 / -1.49 kill | -1.04 / -1.98 kill | -1.32 / -3.54 kill | -0.56 / -1.29 kill | -0.12 / -0.44 kill | 0.36 / -0.43 kill |
| M4 | -0.90 / -3.57 kill | -13.87 / -22.81 kill | -1.85 / -2.10 kill | -2.65 / -3.47 kill | -1.14 / -3.59 kill | -1.21 / -2.05 kill | -0.83 / -1.10 kill | -0.49 / -1.46 kill |
| M5 | 1.04 / 1.04 kill | 0.77 / 0.77 kill | 1.61 / 1.61 kill | 1.56 / 1.56 kill | 0.72 / 0.72 kill | 0.82 / 0.82 kill | 0.94 / 0.93 kill | 0.99 / 0.99 kill |
| M6 | 1.60 / 1.60 kill | 1.54 / 1.53 kill | 1.63 / 1.63 kill | 1.70 / 1.70 kill | 0.90 / 0.90 kill | 1.00 / 1.00 kill | 1.00 / 1.00 kill | 1.01 / 1.01 kill |
| M7 | 1.59 / 1.59 kill | 1.53 / 1.53 kill | 1.62 / 1.62 kill | 1.69 / 1.69 kill | 0.90 / 0.90 kill | 1.00 / 1.00 kill | 1.00 / 1.00 kill | 1.01 / 1.01 kill |
| D1 | 1.79 / -2.64 kill | -4.84 / -10.04 kill | 1.06 / 0.78 betw | 0.62 / -0.25 kill | -1.69 / -5.01 kill | -0.58 / -1.50 kill | -0.12 / -0.64 kill | 0.10 / -0.73 kill |
| D2 | 1.80 / -2.28 kill | -4.63 / -9.52 kill | 0.31 / -0.02 kill | -1.04 / -2.55 kill | -1.80 / -4.90 kill | -1.45 / -2.45 kill | -1.11 / -1.42 kill | -0.99 / -2.27 kill |
| D3 | 1.90 / -2.60 kill | -7.31 / -14.60 kill | 0.80 / 0.53 kill | 0.41 / -0.24 kill | -1.83 / -5.07 kill | -0.64 / -1.47 kill | -0.33 / -0.74 kill | -0.05 / -0.76 kill |
| D4 | 1.93 / -2.42 kill | -7.58 / -14.89 kill | 0.16 / -0.18 kill | -1.15 / -2.62 kill | -1.70 / -4.87 kill | -1.25 / -2.21 kill | -0.99 / -1.30 kill | -0.83 / -2.04 kill |
| D5 | -1.36 / -2.26 kill | -1.75 / -2.03 kill | -2.48 / -2.60 kill | -1.43 / -1.65 kill | 0.30 / -0.83 kill | -0.20 / -0.78 kill | 0.12 / 0.00 kill | 0.20 / -0.02 kill |
| D6 | 0.71 / 0.02 kill | 2.32 / 1.84 **go** | 0.82 / 0.64 kill | 1.27 / 1.05 **go** | 0.19 / -0.78 kill | -0.17 / -0.63 kill | 0.03 / -0.12 kill | 0.25 / 0.07 kill |
| D7 | -1.18 / -2.11 kill | -0.97 / -1.39 kill | -2.41 / -2.55 kill | -1.03 / -1.30 kill | 5.74 / 4.54 **go** | 4.33 / 3.75 **go** | 5.12 / 4.88 **go** | 3.79 / 3.52 **go** |
| D8 | 0.86 / 0.10 kill | 2.94 / 2.38 **go** | 1.49 / 1.29 **go** | 1.83 / 1.57 **go** | -4.36 / -4.82 kill | -3.68 / -4.17 kill | -2.45 / -2.62 kill | -2.59 / -2.82 kill |

### shared: episodes (faulted node, % change fault vs own baseline, 90% interval)

| Ep | Fault | Node | Slowed (view) | Local read | Local write | Coordinator |
| --- | --- | --- | --- | --- | --- | --- |
| 15 | mem 30% | n02 | no | -18 [-61, +80] | -75 [-90, +21] | -28 [-57, +29] |
| 16 | mem 60% | n02 | no | +40 [-2, +90] | -83 [-93, +25] | -32 [-62, +33] |
| 18 | mem 60% | n03 | no | +6 [-22, +42] | -16 [-38, +2] | -37 [-62, +27] |
| 17 | mem 85% | n02 | **yes** | +100 [+30, +185] | -57 [-83, +45] | +120 [+2, +341] |
| 4 | disk 30% | n02 | no | -7 [-27, +32] | -85 [-85, +19] | -5 [-26, +86] |
| 5 | disk 60% | n02 | **yes** | +49 [+10, +128] | +79 [+27, +164] | +29 [-32, +162] |
| 12 | disk 60% | n03 | no | -28 [-35, -3] | +21 [+9, +49] | -23 [-39, +14] |
| 6 | disk 85% | n02 | **yes** | +75 [+57, +123] | +227 [+88, +364] | +137 [+119, +276] |

### shared: day-8 shifts, point / lb, grade (cont in Δ₀; count: rate ratio)

| Cand | mem 30 n02 | mem 60 n02 | mem 60 n03 | mem 85 n02* | disk 30 n02 | disk 60 n02* | disk 60 n03 | disk 85 n02* |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M1 | 0.82 / -0.19 kill | 0.66 / 0.04 kill | -1.51 / -4.67 kill | 0.99 / 0.30 kill | -0.14 / -2.40 kill | 0.02 / -0.76 kill | -0.48 / -1.10 kill | -0.46 / -3.31 kill |
| M2 | 1.13 / 0.03 kill | 1.15 / 0.82 betw | -1.20 / -4.70 kill | 1.05 / 0.68 kill | -0.40 / -2.90 kill | -0.42 / -0.79 kill | -0.23 / -0.61 kill | -1.64 / -4.74 kill |
| M3 | -1.79 / -2.96 kill | -1.51 / -2.62 kill | -2.56 / -3.64 kill | -0.07 / -1.24 kill | -1.84 / -4.78 kill | 0.08 / -1.04 kill | -0.61 / -1.46 kill | 1.13 / 0.15 kill |
| M4 | -1.75 / -3.05 kill | -2.52 / -2.94 kill | -2.42 / -3.10 kill | -2.57 / -3.10 kill | -1.97 / -5.33 kill | -1.05 / -1.47 kill | 0.63 / -0.14 kill | -1.25 / -2.08 kill |
| M5 | 1.77 / 1.77 kill | 1.73 / 1.73 kill | 1.30 / 1.30 kill | 1.47 / 1.47 kill | 0.99 / 0.99 kill | 0.93 / 0.93 kill | 0.87 / 0.87 kill | 0.84 / 0.84 kill |
| M6 | 1.61 / 1.61 kill | 1.62 / 1.62 kill | 1.62 / 1.62 kill | 1.61 / 1.61 kill | 1.02 / 1.02 kill | 1.01 / 1.01 kill | 0.78 / 0.78 kill | 0.94 / 0.94 kill |
| M7 | 1.61 / 1.61 kill | 1.61 / 1.61 kill | 1.61 / 1.61 kill | 1.60 / 1.60 kill | 1.02 / 1.02 kill | 1.01 / 1.01 kill | 0.78 / 0.78 kill | 0.94 / 0.94 kill |
| D1 | 1.27 / -0.18 kill | 1.22 / 0.67 kill | -1.37 / -5.59 kill | 1.19 / 0.48 kill | -1.04 / -4.09 kill | -0.54 / -1.22 kill | -0.15 / -0.55 kill | -2.09 / -5.81 kill |
| D2 | 1.16 / -0.42 kill | -0.00 / -1.41 kill | -1.60 / -6.13 kill | -1.52 / -2.97 kill | -1.39 / -4.25 kill | -1.56 / -2.65 kill | 1.28 / -0.41 kill | -5.14 / -8.24 kill |
| D3 | 1.22 / -0.18 kill | 0.67 / 0.19 kill | -2.89 / -9.38 kill | 0.68 / -0.02 kill | -1.22 / -4.74 kill | -0.84 / -1.49 kill | -0.20 / -0.55 kill | -2.61 / -6.93 kill |
| D4 | 1.18 / -0.59 kill | -0.21 / -1.66 kill | -3.11 / -10.39 kill | -1.69 / -3.16 kill | -1.27 / -4.73 kill | -1.59 / -2.71 kill | 1.59 / -0.01 kill | -5.20 / -8.88 kill |
| D5 | -1.95 / -2.32 kill | -2.12 / -2.57 kill | -0.94 / -1.59 kill | -0.69 / -1.38 kill | -0.85 / -1.68 kill | -0.31 / -0.95 kill | -0.96 / -1.49 kill | -0.17 / -0.99 kill |
| D6 | -0.03 / -0.40 kill | -0.14 / -0.60 kill | 0.44 / -0.28 kill | 1.16 / 0.47 kill | -0.69 / -1.77 kill | -0.31 / -0.97 kill | -1.30 / -1.90 kill | 0.04 / -0.83 kill |
| D7 | -1.88 / -2.27 kill | -1.71 / -2.20 kill | -0.15 / -0.76 kill | -0.49 / -1.12 kill | 3.95 / 2.89 **go** | 2.50 / 1.89 **go** | -0.98 / -1.55 kill | 4.38 / 2.29 **go** |
| D8 | 0.22 / -0.14 kill | 0.46 / 0.01 kill | 0.95 / 0.28 kill | 1.53 / 0.97 betw | -2.13 / -2.88 kill | -0.63 / -1.20 kill | -1.75 / -2.39 kill | -0.27 / -1.29 kill |


**Notes on the shifts:**
- **M1–M4 move down, not up, in dedicated mem 60% on d02:** point −4.1, −3.6, −13.9 and −13.9 Δ₀, so
  per-request pressure fell against the curve. The real-fault check is one-sided, so a fall grades kill.
- **M6 and M7 are nearly the same series** (system against cgroup file refaults). Both sit at a rate ratio of
  1.5–1.7 in every `mem` episode on both arms, whether or not the node slowed, and at 0.78–1.02 in `disk`
  episodes.
- **D7 rises in `disk` episodes** where the node did not measurably slow (dedicated 30% and 60% on d02, shared 30%):
  go in each.

## Burn-in, every candidate (days 5–7, Model A)

Verdict and checks of the frozen `judge_field` (`tables/q5_cand_checks_<arm>.csv`):
- **Bias:** status, then the largest pooled and the largest single-node bias in Δ₀, then the number of killed
  cells.
- **Counts:** status, observed/expected ratio with its interval.
- **Noise:** status, ratio of test to reference sd.
- **FA:** status, excursion ratio at k = 2, then the implied false-alarm factor at the kill threshold.
- **Detection:** status, median time to alarm at 25% and 50% loss.

| Arm | Cand | Verdict | Coverage | Bias (pooled / node max Δ₀, killed cells) | Counts R [lo, hi] | Noise (ratio) | FA (ratio k2; implied at kill) | Detection (median 25% / 50%, s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dedicated | M1 | **kill** | 0.997 | between (0.38 / 0.94, 0) | – | go (0.96) | kill (1.00; 31.5) | kill (inf / 390) |
| dedicated | M2 | **kill** | 0.997 | between (0.39 / 0.96, 0) | – | go (0.95) | kill (0.90; 26.4) | kill (inf / 320) |
| dedicated | M3 | **kill** | 0.996 | between (0.33 / 0.97, 0) | – | go (0.97) | kill (0.87; 19.2) | kill (inf / inf) |
| dedicated | M4 | **kill** | 0.996 | between (0.32 / 0.95, 0) | – | go (0.97) | kill (1.55; 8) | kill (inf / inf) |
| dedicated | M5 | **go** | 0.999 | – | go 1.040 [1.022, 1.056] | – | go (0.85; 2.49e-05) | n/a |
| dedicated | M6 | **go** | 0.997 | – | go 1.037 [1.022, 1.052] | – | go (0.48; 0.000921) | n/a |
| dedicated | M7 | **go** | 0.997 | – | go 1.037 [1.022, 1.053] | – | go (0.49; 0.000897) | n/a |
| dedicated | D1 | **kill** | 0.999 | between (0.44 / 0.91, 0) | – | go (0.95) | kill (0.92; 64.2) | kill (inf / 400) |
| dedicated | D2 | **kill** | 0.999 | between (0.44 / 0.92, 0) | – | go (0.98) | kill (0.77; 24.4) | kill (inf / 470) |
| dedicated | D3 | **kill** | 0.999 | between (0.44 / 0.91, 0) | – | go (0.95) | kill (0.83; 61.3) | kill (inf / 290) |
| dedicated | D4 | **kill** | 0.999 | between (0.44 / 0.93, 0) | – | go (0.98) | kill (0.86; 27.6) | kill (inf / 420) |
| dedicated | D5 | **kill** | 0.996 | kill (1.42 / 4.32, 4) | – | go (0.96) | kill (1.08; 55.1) | between (220 / 60) |
| dedicated | D6 | **kill** | 0.996 | between (0.08 / 0.20, 0) | – | go (1.00) | kill (1.00; 130) | go (80 / 40) |
| dedicated | D7 | **kill** | 0.996 | kill (1.81 / 5.51, 4) | – | go (0.93) | kill (1.21; 46.6) | between (170 / 70) |
| dedicated | D8 | **kill** | 0.996 | between (0.09 / 0.23, 0) | – | go (0.99) | kill (1.10; 248) | go (80 / 40) |
| shared | M1 | **kill** | 0.988 | kill (1.07 / 2.87, 7) | – | go (0.85) | kill (1.18; 171) | go (10 / 10) |
| shared | M2 | **kill** | 0.988 | kill (0.94 / 2.68, 1) | – | go (0.80) | kill (0.86; 72.5) | kill (590 / 150) |
| shared | M3 | **kill** | 0.983 | kill (1.15 / 2.98, 10) | – | go (0.88) | kill (1.05; 320) | go (10 / 10) |
| shared | M4 | **kill** | 0.983 | kill (0.94 / 2.74, 1) | – | go (0.81) | kill (0.59; 33.3) | kill (inf / 280) |
| shared | M5 | **go** | 1.000 | – | go 1.059 [1.042, 1.074] | – | go (1.21; 0.000166) | n/a |
| shared | M6 | **go** | 0.984 | – | go 1.049 [1.035, 1.063] | – | go (1.06; 0.00357) | n/a |
| shared | M7 | **go** | 0.984 | – | go 1.049 [1.035, 1.064] | – | go (1.04; 0.00345) | n/a |
| shared | D1 | **kill** | 1.000 | kill (1.15 / 3.16, 2) | – | go (0.82) | kill (0.64; 75.9) | kill (inf / 410) |
| shared | D2 | **kill** | 1.000 | kill (1.14 / 2.82, 5) | – | go (0.94) | kill (0.61; 57.1) | kill (inf / 430) |
| shared | D3 | **kill** | 1.000 | kill (1.38 / 3.84, 2) | – | go (0.75) | kill (0.66; 86.7) | kill (inf / 310) |
| shared | D4 | **kill** | 1.000 | kill (1.16 / 3.42, 4) | – | go (0.87) | kill (0.59; 55) | kill (inf / 330) |
| shared | D5 | **kill** | 1.000 | kill (0.23 / 0.71, 2) | – | between (1.10) | kill (0.70; 1.29e+03) | go (90 / 40) |
| shared | D6 | **kill** | 1.000 | kill (0.23 / 0.67, 2) | – | go (1.09) | kill (0.66; 1.32e+03) | go (50 / 50) |
| shared | D7 | **kill** | 1.000 | kill (0.25 / 0.73, 1) | – | go (1.09) | kill (0.56; 585) | between (130 / 30) |
| shared | D8 | **kill** | 1.000 | kill (0.24 / 0.69, 1) | – | go (1.09) | kill (0.85; 1.16e+03) | go (30 / 30) |


- **Every continuous candidate fails the false-alarm check on both arms.** The implied factor at the kill threshold
  is 8.0–248 on dedicated and 33–1323 on shared.
- **On shared, every continuous candidate also fails bias.** On dedicated, bias is "between" for all except D5
  and D7 (kill).
- **The count candidates pass every check that applies to them:** counts, FA, coverage ≥ 0.984. Detection is
  "n/a" for counts.

## Summary by candidate (`tables/q5_view_summary.csv`)

Go grades, counted in the candidate's own kind of episode: all four, and the view's.

| Cand | Dedicated: burn-in | go, all | go, view | Shared: burn-in | go, all | go, view |
| --- | --- | --- | --- | --- | --- | --- |
| M1 | kill | 0/4 | 0/4 | kill | 0/4 | 0/1 |
| M2 | kill | 0/4 | 0/4 | kill | 0/4 | 0/1 |
| M3 | kill | 0/4 | 0/4 | kill | 0/4 | 0/1 |
| M4 | kill | 0/4 | 0/4 | kill | 0/4 | 0/1 |
| M5 | **go** | 0/4 | 0/4 | **go** | 0/4 | 0/1 |
| M6 | **go** | 0/4 | 0/4 | **go** | 0/4 | 0/1 |
| M7 | **go** | 0/4 | 0/4 | **go** | 0/4 | 0/1 |
| D1 | kill | 0/4 | 0/2 | kill | 0/4 | 0/2 |
| D2 | kill | 0/4 | 0/2 | kill | 0/4 | 0/2 |
| D3 | kill | 0/4 | 0/2 | kill | 0/4 | 0/2 |
| D4 | kill | 0/4 | 0/2 | kill | 0/4 | 0/2 |
| D5 | kill | 0/4 | 0/2 | kill | 0/4 | 0/2 |
| D6 | kill | 0/4 | 0/2 | kill | 0/4 | 0/2 |
| D7 | kill | **4/4** | **2/2** | kill | **3/4** | **2/2** |
| D8 | kill | 0/4 | 0/2 | kill | 0/4 | 0/2 |

## Limits

- **Few episodes.** One day of faults, three nodes per arm, one episode per fault and level (two at 60%). The view
  leaves 6 episodes on dedicated and 3 on shared, and only one shared `mem` episode.
- **Ground truth is Jolokia on the faulted node, not the client.** Client latency was lost for 17 of 18 episodes
  per arm (run 21, LESSONS.md 1). The switch was made after that loss was found (LOG.md 12:07).
- **The shared latency intervals are wide.**
- **The candidates are built only the A way:** no knee, peer or alternative variants, and no tuning after seeing
  results.
- **"Stable", "moves clearly" and the own-kind pairing were fixed in this report**, after run 24's log printouts
  had been seen (see "How this was run"). The full candidate × episode grid is given so that other pairings can be
  read off.

## Files

Committed with this report:
- `q5_view.py`;
- `tables/q5_view.csv`: every candidate × `mem`/`disk` episode, with grade and latency;
- `tables/q5_view_summary.csv`.

Committed before (`e8602e9`):
- `q5_raw.py`, `q5_truth.py`, `q5_corr.py`, `q5_jolokia.py`, `q5_candidates.py`, `q5_memprobe.py`;
- `tables/q5_cand_<arm>_<cid>.json`, `q5_cand_checks_<arm>.csv`, `q5_cand_day8_<arm>.csv`;
- `logs/`.

Not committed: `tables/q5_raw.csv.gz` (rebuilt by `q5_raw.py`), and `q5_truth*.csv`, `q5_corr*.csv` and
`q5_jolokia.csv` (rebuilt by their scripts).
