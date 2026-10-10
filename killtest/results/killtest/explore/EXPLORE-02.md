# EXPLORE-02: size of the disk-use effect, and a burn-in refit with and without disk use (EXPLORATORY)

**Exploratory, step 2 of the redesign plan. Not a pre-registered result and not a change to any verdict.** The
frozen verdict on days 4–7 stays as it is in `stages/verdict.json` and the report.

Every run is in `LOG.md` (runs 5–10), including the added checks. The order was:
- **23:39:** the Q2 plan was written in `LOG.md`, before any Q2 computation.
- **00:13:41:** the author's expectations for A and B were recorded, before any A/B output existed.
- **01:39:49:** the log and the Q2 code were committed as `75ab990`, before any A/B output was read.

Code:
- `q2_size.py` (part 1);
- `q2_lib.py` and `q2_burnin.py` (part 2, steps V1, V2, A, B);
- `q2_coverage.py` (added descriptive check);
- `q2_compare.py` (side-by-side table).

`ktlib/`, `bin/`, `config/`, `frozen/` and the stage files were only read. `q2_lib.py` swaps in `checks.PartSet`
and `checks.part_frame` inside its own Python process only; nothing on disk changes.

## 1. Do the copied steps reproduce the frozen model and verdict?

- **V1 (check added to the plan, run 6): PASS.** The copied model-building steps were given the frozen days
  (curve on day 2, references and thresholds from day 3, final curves on days 2–3). They rebuild
  `frozen/model.json` with **0 differences on both arms**. Every numeric value was compared at a relative
  tolerance of 1e-9: curves, covariate slope and reference, CUSUM models, h0, h, references, floors and
  coefficients.
- **V2 (planned check, run 8): PASS.** The frozen `judge_field` was run through the in-process replacements with
  the frozen model, training [2, 3] and tests [4–7], with the training override and disk hook off. It
  reproduces `stages/verdict.json` **exactly**: 0 verdicts or check statuses differ, and 0 numeric differences
  in any field result at 1e-9.

So differences between A, B and the frozen verdict come from the days and inputs, not from the copied code.

## 2. A and B use the frozen definitions and rebuild their thresholds the frozen way

- **Same definitions:** each field uses the variant and knee in `frozen/model.json` (checked field by field).
  The residual definitions, load bins, CI (0.90), bootstrap (1000 reps) and rng salts (`verdict/<arm>/<field>`)
  are also the frozen ones.
- **Same rebuild steps, shifted one day later:**
  1. curve fitted on **day 3**;
  2. CUSUM models, references and h0 from **day-4** residuals;
  3. h = h0 × 1.27 (`threshold_allowance`, applied inside `fit_cont_model`/`fit_count_model`, `checks.py:646, 663`);
  4. count floor from days 3–4;
  5. final curves refitted on **days 3–4**.
- **Thresholds rebuilt, not reused:**
  - All 30 thresholds per arm and version have h/h0 = 1.27 exactly.
  - 56 of 60 differ from the frozen ones (for example, shared F2 n01 14.685 frozen vs 14.780 in A; dedicated F3
    d01 8.201 vs 9.409).
  - The 4 that match to the bit are count chains (shared F11 n02 and n03, shared LINKR n03>n01, dedicated F4
    d01): a sparse discrete chain can land on the same threshold.
- **Training and test days in the checks:** training [3, 4], tests [5, 6, 7].
  - This is k = 3, against k = 4 in the frozen verdict, so the bias intervals are somewhat wider. The frozen
    column below is therefore a reference, not a like-for-like control.

## 3. How disk use enters B, and coverage

Disk use is the data file system's `used_frac` from the raw `dsk` record (every 60 s). Each 10-s interval takes
the most recent sample, at most 120 s old (`tables/state.csv.gz`, joined on node and g). B adds it for F2, F3 and
F5 only. All other fields are as in A, so B equals A on them by construction.

- **F2, F3:** `used_frac` is the ContFitter's own linear covariate `z`, so the curve is
  y = curve(ln x) + β·(used_frac − zref). β and zref are fitted per node by the frozen backfit on the training
  days of each fit (day 3 for the threshold-building curve; days 3–4 for the final curve and in every bootstrap
  refit). The test days use the training β and zref.
  - Final β per node, in curve units per unit of used_frac:

    | Field | Shared | Dedicated | ÷ Δ₀ | Run 5 slope in Δ₀ |
    | --- | --- | --- | --- | --- |
    | F2 | 0.73 / 0.88 / 0.77 | 1.06 / 1.02 / 1.03 | 2.5–3.7 | 2.3–3.8 |
    | F3 | 4.05 / 4.52 / 3.60 | 3.37 / 3.43 / 4.00 | 11.7–15.7 | 11.5–14.8 |

    The slopes fitted in B therefore match the size estimates in part 4.
- **F5:** this is **not part of the frozen method**, because CountFitter has no covariate. Exposure is
  adjusted as w′ = w·exp(b·(used_frac − zref)).
  - zref is the training median, and b is a Poisson maximum-likelihood fit alternated 3 times with the curve,
    on training rows only.
  - b on days 3–4: n01 1.90, n02 2.57, n03 2.48; d01 2.59, d02 2.20, d03 2.53. That is about ×1.3–1.5 in rate
    across P5–P95, as in part 4.
- **Coverage (run 7, `tables/q2_coverage.csv`):** share of day 5–7 intervals whose disk use lies inside the
  days 3–4 range of the same node:

  | | d01 | d02 | d03 | n01 | n02 | n03 |
  | --- | --- | --- | --- | --- | --- | --- |
  | inside min–max | 1.0000 | 0.9994 | 1.0000 | 1.0000 | 0.9977 | 0.9989 |
  | inside P1–P99 | 0.979–0.987 on every node | | | | | |

  Days 3–4 cover 0.28–0.38 up to 0.67–0.69. B's test days are almost entirely interpolation, not
  extrapolation. Days 3–4 already span the full fill cycle.

## 4. Results

### 4a. Size of the disk-use effect, days 3–7 (run 5, `tables/q2_size.csv`)

Per node: OLS of e/Δ₀ on load-bin fixed effects + b·used_frac. Effect = b × (P95 − P5), with P95 − P5 between
0.15 and 0.18. The 90% intervals come from an hour bootstrap (500 reps). R² is the partial R² beyond the bins.

| Field | Shared n01 / n02 / n03 | Dedicated d01 / d02 / d03 | Effect ÷ 0.20 Δ₀ kill line | R² 10-s | R² hourly |
| --- | --- | --- | --- | --- | --- |
| F3 | 2.08 / 2.46 / 2.13 Δ₀ | 1.73 / 1.80 / 2.21 Δ₀ | 8.6–12.3 | 0.14–0.37 | 0.44–0.85 |
| F2 | 0.37 / 0.45 / 0.42 Δ₀ | 0.58 / 0.57 / 0.61 Δ₀ | 1.8–3.1 | 0.10–0.23 | 0.32–0.77 |
| F5 | rate × 1.31 / 1.42 / 1.45 | rate × 1.46 / 1.40 / 1.45 | (no Δ₀ line) | deviance 0.10–0.41 | – |

- Every interval excludes zero.
- Over the normal fill range, disk use moves F3 by about 9–12 times the bias kill line and F2 by 2–3 times.
- Disk use explains a small share of 10-s variance but most of the hour-to-hour drift: up to 0.85 of it for F3
  and 0.77 for F2.

### 4b. Burn-in refit: A (days 3–4 → 5–7) and B (A + disk use), next to the frozen verdict (days 2–3 → 4–7)

Source: `tables/q2_burnin_compare.csv` (run 10). Columns:
- **Bias:** status, the largest |pooled bin bias| in Δ₀, the largest |node-bin bias| in Δ₀, and the number of
  node-bin cells that kill.
- **Noise:** status and the sd ratio (test/reference).
- **False alarms:** status, the observed k=2 alarm-rate ratio, and the implied false-alarm factor at the kill
  threshold (above 1 = kill).
- For counts (F5, F4, F11, LINKR), the "bias" column is the count check: status and R.

**Shared arm**

| Field | Version | Verdict | Bias | Noise | False alarms | Detection |
| --- | --- | --- | --- | --- | --- | --- |
| F2 | frozen | kill | kill · 0.36 / 0.43 · 11 cells | go · 0.98 | kill · 0.82 · 10.2 | go |
| F2 | A | conditional | between · 0.10 / 0.19 · 0 | go · 1.00 | go · 0.85 · 0.002 | between |
| F2 | B | conditional | between · 0.07 / 0.20 · 0 | go · 1.00 | go · 1.02 · 0.000 | go |
| F3 | frozen | kill | kill · 2.29 / 2.71 · 30 | go · 0.96 | kill · 0.25 · 3268 | go |
| F3 | A | **kill** | kill · 0.80 / 1.21 · 11 | go · 1.02 | **kill · 1.23 · 1271** | go |
| F3 | B | **kill** | kill · 0.49 / 0.83 · 9 | go · 1.02 | **kill · 0.93 · 916** | go |
| F5 | frozen | kill | counts kill · R 1.33 | – | kill · 0.87 · 1.38 | – |
| F5 | A | go | counts go · R 1.05 | – | go · 1.04 · 0.000 | – |
| F5 | B | go | counts go · R 1.00 | – | go · 0.88 · 0.14 | – |
| F7 | frozen | kill | kill · 0.52 / 0.84 · 2 | between · 1.17 | kill · 0.88 · 2797 | go |
| F7 | A = B | **kill** | kill · 0.23 / 0.72 · 2 | go · 1.09 | **kill · 0.79 · 1356** | go |
| LINK | frozen | kill | kill · 2.39 / 3.16 · 31 | go · 1.02 | kill · 0.42 · 1118 | go |
| LINK | A = B | **kill** | kill · 2.06 / 2.68 · 19 | go · 1.00 | **kill · 1.42 · 489** | go |
| F4 | frozen / A = B | go / go | counts go · R 1.08 / 1.02 | – | go | – |
| F11 | frozen / A = B | conditional / conditional | counts between · R 1.20 / 1.16 | – | between · 0.005 / 0.001 | – |
| LINKR | frozen / A = B | go / go | counts go · R 1.01 / 0.99 | – | go | – |
| F10 | all | undecided (no variant) | | | | |

**Dedicated arm**

| Field | Version | Verdict | Bias | Noise | False alarms | Detection |
| --- | --- | --- | --- | --- | --- | --- |
| F2 | frozen | kill | kill · 0.42 / 0.56 · 12 cells | go · 1.06 | kill · 0.77 · 195 | between |
| F2 | A | conditional | between · 0.07 / 0.13 · 0 | go · 1.01 | between · 0.82 · 0.87 | between |
| F2 | B | conditional | between · 0.06 / 0.13 · 0 | go · 1.00 | between · 1.16 · 0.21 | between |
| F3 | frozen | kill | kill · 1.70 / 2.37 · 30 | go · 1.03 | kill · 0.25 · 1873 | go |
| F3 | A | **kill** | between · 0.19 / 0.35 · 0 | go · 1.02 | **kill · 0.84 · 636** | **kill** |
| F3 | B | **kill** | between · 0.20 / 0.35 · 0 | go · 0.99 | **kill · 0.92 · 331** | between |
| F5 | frozen | kill | counts kill · R 1.41 | – | kill · 4.26 · 13.9 | – |
| F5 | A | go | counts go · R 1.03 | – | go · 0.90 · 0.000 | – |
| F5 | B | go | counts go · R 1.01 | – | go · 0.87 · 0.25 | – |
| F7 | frozen | kill | between · 0.25 / 0.27 · 0 | go · 1.03 | kill · 1.16 · 1.41 | go |
| F7 | A = B | **kill** | **kill · 1.42 / 4.32 · 5** | go · 0.95 | **kill · 0.99 · 63.3** | between |
| LINK | frozen | kill | kill · 0.85 / 4.59 · 3 | go · 1.00 | kill · 0.99 · 800 | between |
| LINK | A = B | **kill** | kill · 1.65 / 3.77 · 1 | go · 1.03 | **kill · 0.94 · 180** | **kill** |
| F4 | frozen / A = B | go / go | counts go · R 0.91 / 0.97 | – | go | – |
| F11 | frozen / A = B | conditional / **go** | counts between → go · R 1.14 / 0.93 | – | between → go | – |
| LINKR | frozen / A = B | conditional / **go** | counts between → go · R 1.17 / 0.98 | – | between → go | – |
| F10 | all | undecided (no variant) | | | | |

**Still failing (verdict kill):**
- **Frozen:** F2, F3, F5, F7, LINK on both arms.
- **A:** F3, F7, LINK on both arms.
- **B:** F3, F7, LINK on both arms.

The burn-in moves F2 from kill to conditional on both arms and F5 from kill to go. Adding disk use (B) changes
no verdict and no check status, except the detection status of shared F2 (between → go) and dedicated F3
(kill → between).

Observations:
- **Noise passes or is close everywhere** (ratios 0.95–1.09 in A and B). The failures are bias and false
  alarms, not spread.
- **F3:**
  - The burn-in removes most of the bias: pooled 2.29 → 0.80 Δ₀ shared, 1.70 → 0.19 Δ₀ dedicated, where it
    becomes "between" with no killing cell. Disk use takes shared F3 down to 0.49 Δ₀.
  - The false-alarm check still kills on both arms in both versions. The observed alarm-rate ratio is near 1
    (0.84–1.23), but the implied factor at the kill threshold stays at 331–1271.
  - So the kill comes from the check's implied factor (the frozen rule), not from a raised alarm count on days
    5–7. Why the factor stays this high was not traced here.
- **Dedicated F7 and LINK get worse with the burn-in:**
  - F7: pooled bias 0.25 → 1.42 Δ₀, 5 killing cells.
  - LINK: detection changes to kill.
  - B cannot change these: F7 and LINK have no disk input. Not investigated here; Q1 found no disk link for F7.
    The F7 curve depends on its log-I/O-size covariate, and that range may differ between days 3–4 and 2–3.
- **Shared F7 improves numerically with the burn-in alone** (pooled 0.52 → 0.23 Δ₀; FA factor 2797 → 1356;
  noise between → go). Its verdict stays kill on bias (2 cells) and false alarms.

## 5. Against the expectations recorded at 00:13 (before A/B output)

| Expectation | Outcome |
| --- | --- |
| A may fix some bias, but F3 still fails false alarms on both arms | **Held.** A takes bias from kill to between for F2 (both arms) and dedicated F3, and the counts from kill to go for F5. Shared F3 bias falls from 2.29 to 0.80 Δ₀ but still kills. F3's false-alarm check kills on both arms (implied factor 1271 shared, 636 dedicated). |
| B cuts F2 and F3 false alarms by a large factor, most on the dedicated arm | **Mostly not supported.** Relative to A, B cuts the implied FA factor as follows:<br>• **F3:** ×1.39 shared (1271 → 916), ×1.92 dedicated (636 → 331). Both still kill.<br>• **F2:** 0.87 → 0.21 dedicated; shared was already at 0.002 in A. Neither status changes.<br>The direction (more on dedicated) holds, but the factor is under 2. Relative to the frozen verdict the cuts are large (F3 ×3.6 shared, ×5.7 dedicated; F2 ×940 dedicated), but most of that comes from the burn-in (A), not from disk use. The frozen comparison also has a different test window (k = 4 vs 3). |
| Shared F7 improves in neither | **Held at the verdict level:** kill in frozen, A and B. B is A for F7 by construction, since it gets no disk input. Numerically, A does improve shared F7 (bias, noise and FA factor), but not enough to change any status. |

## Limits

- **One healthy run per arm, three nodes each.** The test window has 3 days, and those days come after the
  training days, so the variation between days is barely sampled.
- **A and B were not pre-registered.** They reuse the frozen checks as a yardstick only. Any change to the method
  would need a new freeze and new data.
- **F5's exposure adjustment is new**, not frozen code. Its b is fitted on training rows only, and the bootstrap
  refits it.
- **Uncertainty not propagated:** disk use is taken as measured (60-s sample, carried at most 120 s), with no
  error in it.
- **Dedicated F7 and LINK:** why they got worse under the burn-in was not investigated.

## Files

Committed:
- `q2_size.py`, `q2_lib.py`, `q2_burnin.py`, `q2_coverage.py` (in `75ab990`) and `q2_compare.py`;
- `tables/q2_size.csv`, `tables/q2_coverage.csv`, `tables/q2_burnin_V2.csv`, `tables/q2_burnin_A_B.csv`,
  `tables/q2_burnin_compare.csv`;
- `tables/q2_model_{A,B}_<arm>.json` (about 110 KB each) and `tables/q2_result_{A,B}_<arm>.json` (about 32 KB
  each).

Not committed: `tables/residuals.csv.gz` and `tables/state.csv.gz` (large; rebuilt by `q1_build.py`).
