# EXPLORE-07: F3-rel at low load

**Exploratory, labelled; decides nothing.** No registered word, verdict, frozen model, stage file, config or report
changes. Plan: `PLAN-07-09.md` (committed `ede385e` before any computation). Script `x07_lowload.py` (helpers
`x_common.py`), outputs `tables/x07_registered_F3.json`, `…_F2.json`, `tables/x07_stall_masked_F3.json`,
`…_F2.json`, `tables/x07_summary.json`, log `logs/x07.log`.

**Its role (A10 §10) is already settled.** A10 §8's registered low-load version decides (author, 28 Oct). Its result
is kill, so EXPLORE-07 does not support a CPU hypothesis, and the campaign protocol will not pre-register one; CPU
faults are injected and reported without a claim. Method A below is a sensitivity analysis, proposed after the
registered result was known; it decides nothing.

## Support rule (author's text, verbatim; fixed before any computation)

> EXPLORE-07 supports a CPU hypothesis only if, below 50% load, every registered healthy check for F3-rel is go:
> bias go in every bin, noise go, false alarms go (the rate-ratio half where it applies, and the implied rate at most
> 2x the per-signal budget), and the synthetic 25% loss detected in a median of at most 10 minutes. A check that is
> not go, or cannot be computed, means it does not support it.

**Verdict under the rule: does not support** — registered version (deciding): bias between, false alarms kill,
detection kill. Method A (sensitivity): the same three checks fail. Stall-masked data: the same outcome for both.

## Expectation (author's text, verbatim; written before the registered low-load result was known to the author)

> - Expected: the bias check passes below 50% (as A10 §11 predicted); more than half of F3-rel's day 7-10 alarms
>   start in steps above 50% load; below 50% the false-alarm check is go; detection within 10 minutes is the
>   expectation held least firmly; overall, the support rule is met.

## Result

Judged on the registered version (R), bins up to 50%, registered data; method A (A) beside.

| # | Expectation | R (decides) | A (sensitivity) | Held? |
| --- | --- | --- | --- | --- |
| 1 | Bias passes below 50% | between: node estimates up to 0.399 Δ₀ (d03, 40% bin), go line 0.15 | between: up to 0.382 Δ₀ | **not held** |
| 2 | More than half of the day 7–10 alarms start in steps above 50% | 24 of 70 (34%) | (same alarms) | **not held** |
| 3 | False-alarm check go below 50% | kill: ratio half go (upper bound 1.68 ≤ line 1.86), implied 15.5× (2.90× even at the 1.7× threshold) | kill: ratio half go (1.11), implied 59.6× (27.0× at 1.7×) | **not held** |
| 4 | Detection within 10 minutes (held least firmly) | kill: 25% loss median beyond the 1,200-s window (65% of 1,200 onsets censored); 50% loss 850 s | kill: 25% censored (61%); 50% 740 s | **not held** |
| 5 | Support rule met | not met (bias, false alarms, detection) | not met (bias, false alarms, detection) | **not held** |

Noise is go in every version (R ratio 0.933; A 0.994). None of the expectations held.

**Where the kill comes from.** The question for method A was whether the registered kill comes from the three side
effects of A10 §8's row filter (peer means rebuilt from low-load peers only, the CUSUM run across removed stretches,
the restricted test compared with the unrestricted day 6) or from F3-rel itself. A removes all three and gives the
same words on every check, so the kill comes from F3-rel itself: per-node bias intervals about ±0.3 Δ₀ wide, an
implied false-alarm rate far above the budget, and a 25% loss that is not detected within 20 minutes in most onsets.
The ratio half of the false-alarm check passes in both versions; the implied half fails in both.

**Design power** of the restricted bias check (`stages.design_pass_prob` from `stages/power.json`, as
`a10.exploratory_cpu`): **0.000** at bins up to 50% and at bins up to 20%, on registered and stall-masked data alike.
F2-rel's, for comparison: 0.9955 (up to 50%) and 0.997 (up to 20%).

## Details

All runs reproduced their registered counterparts (`issues` empty in every output):
- R at bins up to 50% on the registered data equals `reports.json`'s `exploratory_cpu`: kill, the four check words,
  max pooled bias 0.11491 Δ₀, power 0.000.
- A's unrestricted pieces equal the registered verdict (per-node exposure, k = 2, k = 3 and frozen alarm counts;
  implied factor; bias status and max pooled bias; detection n and medians), and its day-6 path equals the frozen
  references (per-node excursions; noise SD). The same held against `work-stall`'s own verdict and model.

### F3-rel, registered data

| Version, bins | Bias (max node / pooled, Δ₀; claimed bins) | Noise ratio | k = 2 test / day 6; ratio UB / line | Implied (at h; at 1.7 h) | Median T_D 25% / 50% (onsets) | Rule |
| --- | --- | --- | --- | --- | --- | --- |
| R ≤ 50% | between 0.399 / 0.115; 5–40% | 0.933 go | 75 / 28; 1.676 / 1.862 | 15.47×; 2.90× → **kill** | censored / 850 s (1,200) → kill | not met |
| A ≤ 50% | between 0.382 / 0.117; 5–50% | 0.994 go | 70 / 22; 1.109 / 1.862 | 59.63×; 26.96× → **kill** | censored / 740 s (1,200) → kill | not met |
| R ≤ 20% | between 0.222 / 0.038; 5–10% | 0.810 go | 29 / 28; 1.808 / 1.862 | 2.08×; 0.10× → between | censored / 850 s (370) → kill | not met |
| A ≤ 20% | between 0.326 / 0.077; 5–20% | 0.997 go | 26 / 7 (n/a, < 10); – | 128.88×; 63.40× → **kill** | 910 s / 370 s (512) → between | not met |

- **Coverage:** R's restricted verdict carries "coverage below 95%" (94.2% up to 50%, 92.2% up to 20%), and R's
  bias claim stops one bin short each time: the 50% bin is not claimed up to 50%, nor the 20% bin up to 20%.
  This follows from the row filter: in the boundary bin a node's peers are often in the next bin up, so the
  interval has fewer than 3 low-load peers and carries no evidence. A claims every bin up to the limit.
- **Per node, R up to 50%** (`node_point_D0`, Δ₀): the estimates beyond ±0.15 Δ₀ are spread over all six nodes:
  d01 +0.17 (5%), +0.18 (40%); d02 +0.20 (5%); d03 +0.16 (20%), −0.18 (30%), −0.40 (40%, interval [−0.72, −0.11]); d04 +0.20
  (5%), +0.33 (30%), +0.22 (40%); d05 −0.22 (5%), +0.34 (20%); d06 −0.19 (5%), +0.25 (30%), −0.15 (40%). No cell
  is killed (Holm), which is why bias is between, not kill.
- **Implied rate per node, R up to 50%:** d01 35.2×, d02 2.0×, d03 5.2×, d04 20.9×, d05 14.3×, d06 14.2×. Under A
  the per-node factors are higher (d03 158.8×, d05 79.1×). Part of A's difference comes from restricting the
  model's bin weights to the low bins, as disclosed in the plan: under no misfit the restricted mixture need not
  run at the budget.
- **Bins up to 20%: the detection check is thin,** as the plan expected. A had 47–210 qualifying onset positions per
  node (522 in all, from 9–13 stretches per node) and drew 512 onsets. Its 25% median of 910 s is between the lines.
  R's 370 onsets come from the row filter's own (shorter) stretches.

### Alarm split (registered path, days 7–10)

F3-rel's frozen-threshold alarm starts, rebuilt as `stall_alarms.py` test mode (per-node counts equal `verdict.json`'s
`frozen_alarms`), by their step's scheduled level:

| Node | Alarms | Step above 50% | Step at or below 50% |
| --- | --- | --- | --- |
| d01 | 24 | 7 | 17 |
| d02 | 8 | 3 | 5 |
| d03 | 10 | 5 | 5 |
| d04 | 10 | 3 | 7 |
| d05 | 9 | 1 | 8 |
| d06 | 9 | 5 | 4 |
| **All** | **70** | **24 (34%)** | **46 (66%)** |

By the node's own load bin at the alarm: 5% 5, 10% 7, 20% 7, 30% 10, 40% 11, 50% 10, 60% 5, 70% 9, 80% 3, 90% 2,
95% 1, so 50 of 70 are in bins up to 50%. No alarm fell outside a step. Most of F3-rel's alarms are at low load,
the opposite of the expectation. (The bins up to 50% hold 51–63% of the usable test intervals, inventory.)

### Stall-masked data (`work-stall`, its own frozen model), beside

| F3-rel | Bias | Noise | False alarms | Detection | Rule |
| --- | --- | --- | --- | --- | --- |
| R ≤ 50% | between (0.393 / 0.115) | go 0.934 | kill (UB 1.687; implied 15.76×, 3.00× at 1.7 h) | kill (25% censored; 50% 860 s) | not met |
| A ≤ 50% | between (0.377 / 0.117) | go 0.995 | kill (UB 1.117; implied 61.52×, 27.90×) | kill (25% censored; 50% 760 s) | not met |
| R ≤ 20% | between (0.221 / 0.037) | go 0.811 | between (UB 1.770; implied 2.26×) | kill (censored; 840 s) | not met |
| A ≤ 20% | between (0.338 / 0.078) | go 0.998 | kill (n/a ratio; implied 134.24×) | between (850 s; 320 s) | not met |

Alarm split on the stall-masked path: 27 of 71 (38%) in steps above 50%. Masking the load-generator stalls changes
no word.

### F2-rel, for information only

| Data, version, bins | Bias | Noise | False alarms | Detection 25% / 50% | Rule |
| --- | --- | --- | --- | --- | --- |
| registered R ≤ 50% | between (0.111 / 0.035) | go 0.943 | between (UB 1.702 ≤ 1.972; implied 3.82× > 2) | go 390 / 120 s | not met |
| registered A ≤ 50% | between (0.119 / 0.035) | go 0.976 | between (UB 1.213; implied 9.04×) | go 360 / 120 s | not met |
| registered R ≤ 20% | **go** (0.050 / 0.017) | go 0.728 | between (UB 2.146 > 1.972; implied 0.24×) | go 290 / 90 s | not met (false alarms) |
| registered A ≤ 20% | between (0.099 / 0.027) | go 0.951 | between (UB 1.483; implied 2.22×) | go 290 / 90 s | not met |
| stall-masked R ≤ 50% | between (0.112 / 0.035) | go 0.944 | between (UB 1.706; implied 3.96×) | go 370 / 120 s | not met |
| stall-masked A ≤ 50% | between (0.118 / 0.036) | go 0.978 | between (UB 1.230; implied 9.44×) | go 360 / 120 s | not met |
| stall-masked R ≤ 20% | **go** (0.054 / 0.016) | go 0.729 | between (UB 2.126; implied 0.25×) | go 300 / 100 s | not met (false alarms) |
| stall-masked A ≤ 20% | between (0.104 / 0.027) | go 0.955 | between (UB 1.471; implied 2.33×) | go 300 / 100 s | not met |

R's verdict words for F2-rel are conditional (coverage below 95%, a check between). Its alarm split: 21 of 87
(24%) in steps above 50% (stall-masked 21 of 89). F2-rel is closer than F3-rel: no kill anywhere, and below 20% in R
only the false-alarm ratio half misses. It was not part of the support rule.

## Variants run

All 16 planned variants, nothing else: {R, A} × {bins up to 50%, up to 20%} × {registered, stall-masked} × {F3, F2}.
One job (`logs/x07.log`): rc 0, 1,000 s, peak RSS 3,630 MB, single-threaded BLAS, 10 GB cap. Nothing was tuned; no
definition changed after the results.

**Chosen after results were known:** method A as a whole, proposed after the registered result (kill) was known; it
decides nothing. **Seen after the results and not planned:** R's missing top bin (explained above); that A's
weight restriction raises its implied factors.
