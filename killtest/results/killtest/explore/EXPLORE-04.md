# EXPLORE-04: curve audit, F3 design shift, peer-relative F2/F3 under the burn-in (EXPLORATORY)

**Exploratory, step 4 of the redesign plan. Not a pre-registered result and not a change to any verdict.**

- **Plan and expectation first.** The plan and the author's expectation were written in `LOG.md` (10:45) and
  committed as `b642aab` (10:46:14), before any Q4 run.
- **Runs.** Runs 15–18 are logged, two of them added checks (16: root cause; 18: detection start). Model A's
  burn-in is used throughout: curve on day 3, thresholds from day-4 residuals ×1.27, final curves on days 3–4,
  tests on days 5–7.
- **Code.** `q4_audit.py`, `q4_rootcause.py`, `q4_design.py`, `q4_detcheck.py`. `ktlib/`, `bin/`, `config/`,
  `frozen/` and the stage files were only read.
- **In-process replacements.** For the design shift, `checks.fit_cont_model` and `checks.bias_equivalent_ratio`
  are replaced inside the Python process only, as described in part 2.
- **Every variant is reported, passing or not.**

## 1. Audit

### Offset jumps and clipped bins (run 15, `tables/q4_audit_curves.csv`, `q4_audit_bins.csv`)

Every continuous curve (F2, F3, F7, LINK) and node was checked, in the frozen model (tests 4–7) and in A (tests
5–7).

**Stop rule not triggered: no F2 or F3 curve carries the artefact.**
- F2: largest offset jump ≤ 0.09 log units (frozen and A).
- F3: largest jumps are frozen shared n02 0.37, n01 0.33, dedicated d02 0.38; A ≤ 0.23. All are below the 0.5
  line.
- Worst clipped share in any F2/F3 bin: 0.18.

**The artefact elsewhere** (jump > 0.5 log units = 1.7 Δ₀):

| Model | Curve | Largest jump (log units) | Worst share of a bin clipped at one bound |
| --- | --- | --- | --- |
| frozen | shared F7 n03 | 1.76 | 0.46 |
| frozen | shared LINK n01>n03, n02>n03 | 0.58, 0.53 | ≤ 0.02 |
| frozen | dedicated LINK d01>d02, d02>d03 | 3.31, 2.65 | 0.92, 0.89 |
| A | dedicated F7 d01 | 2.92 | 0.97 |
| A | shared LINK n01>n02, n01>n03, n02>n03 | 0.55–0.60 | ≤ 0.15 |
| A | dedicated LINK d01>d02, d02>d01, d03>d01, d03>d02 | 2.98, 2.02, 2.71, 0.66 | 0.87, 0.93, 0.97, 0.23 |

No bin anywhere reaches the planned "all clipped" line of 99% (the worst is 97%, A d01 F7). The frozen verdict's
shared F7 and its LINK fields on both arms also carry the artefact on some units. Their kill verdicts may partly
come from it. Not examined here.

### Root cause of d01's F7 oscillation (runs 15 and 16)

The centring step (`curves._centre_offsets`) solves for knot offsets so that, in every load bin, the interpolated
offset averages to that bin's winsorised training mean. Rebuilt from the frozen fitter's own data, it reproduces
A's stored d01 offsets exactly (`tables/q4_centring_f7_dedicated.csv`).

1. **The system is badly conditioned.** On d01 the ln x ranges of the load bins overlap heavily: bin 3 spans
   3.94–7.13 (P10–P90) and bin 6 spans 5.38–7.85. Each bin's own knot carries only 10–29% of its weight in
   bins 2–9, and the knots of bins 6 and 5 are out of order (6.934 < 6.968).
2. **The plain solution oscillates on most units:**

   | | Raw solution max \|offset\| | Fallback cap |
   | --- | --- | --- |
   | frozen d01 | 6.0 | 1.15 |
   | frozen d02 | 4.9 | 1.15 |
   | frozen d03 | 1.49 | 1.25 |
   | A d02 | 3.14 | 1.70 |
   | A d01 | 1.57 | 1.72 |

3. **The frozen code has a fallback.** If the largest offset exceeds 10 × (largest target + 0.001), it returns the
   plain bin means instead, which are smooth. That saved all three frozen d01–d03 fits and A d02.
4. **On A d01 the cap is just not reached.** d01's bin-10 target (0.171) sets the cap at 1.72, and the
   oscillating solution (1.57) stays under it, so it is kept. The winsorisation bounds then move with these
   offsets (`curves.py:301`) and stop containing the residuals.

Root cause: the ill-conditioned centring system meets a fallback cap that scales with the targets, and the
oscillating solution slipped just under the cap. Nothing changed in the node, as EXPLORE-03 also found (no
platform change, covariate in range).

### F3 per-node bias by load bin under A (Δ₀, from the frozen bias check; `tables/q4_f3_bias_A.csv`)

**Shared** (11 killing cells: n01 bins 5 and 8–10; n02 bins 2–4 and 6–9; n03 none):

| Bin | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pooled | 0.02 | 0.38 | 0.40 | 0.49 | 0.38 | 0.48 | 0.53 | 0.73 | 0.80 | 0.80 | 0.77 |
| n01 | 0.13 | 0.30 | 0.60 | 0.56 | 0.56 | 0.65 | 0.55 | 0.61 | 0.90 | 1.04 | 0.78 |
| n02 | 0.41 | 0.59 | 0.53 | 0.75 | 0.79 | 0.53 | 0.89 | 1.09 | 1.21 | 0.98 | 0.93 |
| n03 | −0.47 | 0.26 | 0.07 | 0.16 | −0.23 | 0.25 | 0.15 | 0.49 | 0.30 | 0.39 | 0.61 |

**Dedicated** (no killing cell):

| Bin | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pooled | 0.02 | 0.19 | −0.01 | 0.14 | 0.06 | 0.16 | 0.13 | 0.06 | −0.04 | −0.01 | −0.08 |
| d01 | 0.07 | 0.22 | 0.04 | 0.11 | 0.00 | 0.01 | 0.24 | 0.08 | 0.03 | 0.31 | −0.12 |
| d02 | −0.06 | 0.09 | −0.06 | 0.09 | 0.04 | 0.12 | −0.03 | −0.11 | −0.04 | −0.35 | −0.17 |
| d03 | 0.07 | 0.25 | −0.01 | 0.23 | 0.14 | 0.35 | 0.18 | 0.21 | −0.11 | 0.01 | 0.05 |

- **Shared F3 is biased upward under A**, rising with load (pooled 0.38 to 0.80 Δ₀ from bin 1 on). It comes
  mostly from n01 and n02; n03 sits near the line.
- **Dedicated F3's bias is small** (|pooled| ≤ 0.19; nodes within ±0.35).

## 2. F3 design shift (run 17; `tables/q4_design.csv`, `q4_design_detection.csv`)

**How the thresholds were rebuilt for each c ∈ {1, 1.5, 2}:**
- The CUSUM's design shift (`ContModel.delta0`) is set to c·Δ₀ inside `fit_cont_model`.
- h0 is solved for the frozen target, h = 1.27·h0, and the references come from day-4 residuals.
- The curves are unchanged.
- The FA check's go line keeps its frozen meaning (a bias of go_pooled × Δ₀) by passing go_pooled/c. Bias lines,
  kill lines and detection losses stay at the frozen Δ₀.
- **Check:** c = 1 reproduces A's F3 result exactly on both arms.

### Results

| Arm | c | Verdict | Bias | Noise | FA: implied factor at kill threshold | FA status | k2 test / ref | Detection status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Shared | 1 | kill | kill | go | 1271 | kill | 37 / 10 | go* |
| Shared | 1.5 | kill | kill | go | 1003 | kill | 60 / 21 | go* |
| Shared | 2 | kill | kill | go | 682 | kill | 109 / 35 | between* |
| Dedicated | 1 | kill | between | go | 636 | kill | 104 / 41 | kill |
| Dedicated | 1.5 | kill | between | go | 455 | kill | 170 / 71 | kill |
| Dedicated | 2 | kill | between | go | 300 | kill | 196 / 80 | kill |

Doubling the design shift lowers the implied FA factor by about half (×0.54 shared, ×0.47 dedicated). It stays
300–682 times over, so the FA check kills at every c. The verdict is kill throughout.

### Detection times (median, with the censored share in brackets)

Shifts of 1, 2 and 3 Δ₀ were injected (losses 0.25, 0.4375, 0.578), 600 onsets each, 600-s window.

| Arm | c | 1 Δ₀ | 2 Δ₀ | 3 Δ₀ |
| --- | --- | --- | --- | --- |
| Shared* | 1 | 10 s (23%) | 10 s (12%) | 10 s (5%) |
| Shared* | 1.5 | 10 s (29%) | 10 s (13%) | 10 s (2%) |
| Shared* | 2 | 160 s (36%) | 80 s (15%) | 70 s (3%) |
| Dedicated | 1 | 440 s (42%) | 170 s (6%) | 120 s (0.5%) |
| Dedicated | 1.5 | censored (50%) | 200 s (8%) | 120 s (0.3%) |
| Dedicated | 2 | censored (60%) | 210 s (11%) | 120 s (0.7%) |

\* **The shared figures are not detection.** Run 18 (added check) shows the undisturbed shared F3 CUSUM already sits
at or above h for 76%, 90% and 40% of day 5–7 time on n01, n02 and n03 at c = 1 (67%, 59%, 12% at c = 2). The
frozen check starts each onset from the running CUSUM, so those onsets count as detected at once. On dedicated
(4–37% at or above h), a larger design shift costs detection of 1 Δ₀ entirely and slows 2 Δ₀ slightly. 3 Δ₀
stays at 120 s.

### Day-8 CPU episodes: F3 one-sided lower bound

Lower bound in Δ₀, with A's curves; the frozen `faults.json` value in brackets. `tables/q4_cpu_lower_bounds.csv`.

| Arm | Episode | Level | Node | lb_D0 | ≥ 1 | ≥ 1.5 | ≥ 2 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Shared | 1 cpu | 30 | n02 | −0.03 (−0.45) | no | no | no |
| Shared | 2 cpu | 60 | n02 | 0.81 (0.60) | no | no | no |
| Shared | 3 cpu_large | 60 | n02 | 3.20 (2.64) | yes | yes | yes |
| Shared | 11 cpu | 60 | n03 | 0.89 (0.56) | no | no | no |
| Shared | 14 cpu | 85 | n02 | 0.75 (0.77) | no | no | no |
| Dedicated | 1 cpu | 30 | d02 | 2.19 (2.04) | yes | yes | yes |
| Dedicated | 2 cpu | 60 | d02 | 0.70 (0.28) | no | no | no |
| Dedicated | 3 cpu_large | 60 | d02 | 2.40 (2.07) | yes | yes | yes |
| Dedicated | 11 cpu | 60 | d03 | 2.30 (2.09) | yes | yes | yes |
| Dedicated | 14 cpu | 85 | d02 | 1.83 (1.30) | yes | yes (frozen: no) | no |

- On shared, only the large CPU episode reaches even 1 Δ₀.
- On dedicated, 4 of 5 reach 1 and 1.5 Δ₀ under A (3 of 5 at 1.5 frozen), and 3 reach 2 Δ₀.
- All ten episodes were gate-flagged on 9 October, so their windows carry that caveat.

## 3. Peer-relative F2 and F3 under the burn-in (run 17; `tables/q4_peer.csv`)

The pre-registered alternative `peer`, built the A way and judged with the frozen checks (peer rule A5), at the
frozen design shift. As an alternative it can be conditional at best.

| Arm | Field | Version | Verdict | Bias | Noise: status, sd_test | FA: status, implied at kill | Detection (50% loss median) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Shared | F2 | primary | conditional | between (0.10) | go, 0.102 | go, 0.002 | between (50 s) |
| Shared | F2 | peer | conditional | between (0.05) | go, 0.102 | between, 0.038 | go (50 s) |
| Shared | F3 | primary | kill | kill (0.80; 11 cells) | go, 0.440 | kill, 1271 | go* (10 s) |
| Shared | F3 | peer | kill | kill (0.18; 6 cells) | go, 0.323 | kill, 209 | kill (150 s) |
| Dedicated | F2 | primary | conditional | between (0.07) | go, 0.103 | between, 0.87 | between (50 s) |
| Dedicated | F2 | peer | conditional | between (0.12) | go, 0.106 | between, 0.025 | between (50 s) |
| Dedicated | F3 | primary | kill | between (0.19) | go, 0.286 | kill, 636 | kill (140 s) |
| Dedicated | F3 | peer | kill | between (0.25) | go, 0.259 | **between, 0.45** | kill (150 s) |

Bias figures in brackets are the largest pooled bias in Δ₀.

- **Peer F3 helps the false-alarm check:**
  - dedicated drops from 636 to 0.45, below the kill line (FA "between");
  - shared drops from 1271 to 209.
- **Detection still kills peer F3 on both arms:** the median at 50% loss is 150 s, against a 120-s kill line.
- **Peer F3's noise is ×0.73 (shared) and ×0.91 (dedicated) of the primary's.**
- **Peer F2 changes little.**

## 4. Against the expectation recorded at 10:45

> "With a 2Δ₀ design shift, F3's false-alarm factor falls at least tenfold on both arms; peer-relative F3 under the
> burn-in has less than half the primary's noise."

| Part | Criterion fixed in the plan | Outcome |
| --- | --- | --- |
| FA factor falls ≥ 10× at 2Δ₀ | implied at kill, c = 2 ≤ 1/10 of c = 1, each arm | **Not held:** ×0.54 shared (1271 → 682), ×0.47 dedicated (636 → 300) |
| Peer F3 noise < half the primary's | sd_test peer < 0.5 × primary, each arm | **Not held:** ×0.73 shared (0.323 vs 0.440), ×0.91 dedicated (0.259 vs 0.286) |

## Limits

- Three test days and three nodes per arm. All day-8 CPU windows were gate-flagged on 9 October.
- The design-shift runs change only the CUSUM's tuned shift. The rest of the frozen check set stays tied to Δ₀,
  as planned. Keeping the go line at go_pooled × Δ₀ is a choice: without it, the go line would loosen with c.
- The detection check's start from the running CUSUM makes its times meaningless wherever a standing bias holds
  the CUSUM near h (shared F3 here).
- Root cause: what is shown is that the cap was just missed on A d01. Why the frozen centring system is
  ill-conditioned on most units (heavy overlap of ln x across load bins) is described, not modelled.
- The frozen verdict's F7 and LINK curves with the artefact were found but not re-judged.

## Files

Committed:
- `q4_audit.py`, `q4_rootcause.py`, `q4_design.py`, `q4_detcheck.py`;
- `tables/q4_audit_curves.csv`, `q4_audit_bins.csv` (67 KB), `q4_centring_f7_dedicated.csv`, `q4_rootcause.csv`,
  `q4_f3_bias_A.csv`;
- `tables/q4_design.csv`, `q4_design_detection.csv`, `q4_cpu_lower_bounds.csv`, `q4_detcheck.csv`,
  `q4_peer.csv`;
- `tables/q4_design_<arm>_c<c>.json` (17 KB each) and `q4_peer_<arm>.json` (35 KB each).
