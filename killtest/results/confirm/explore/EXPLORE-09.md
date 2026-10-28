# EXPLORE-09: a memory signal

**Exploratory, labelled; decides nothing.** No registered word, verdict, frozen model, stage file, config or report
changes; the candidates entered as registry entries inside the Python process only. Plan: `PLAN-07-09.md`
(committed `ede385e` before any computation). Script `x09_memory.py` (helpers `x_common.py`), outputs
`tables/x09_MPSI.json`, `tables/x09_MREF.json`, `tables/x09_summary.json`, log `logs/x09.log`.

## Candidates (fixed in the plan)

| Id | Kind | Definition |
| --- | --- | --- |
| MPSI | continuous, peer-relative | system PSI memory "some" stall seconds per request (`d_psi_mem_some` / 1e6 / `req`), x = `x_req` |
| MREF | count | file page-cache refaults (`d_vm_workingset_refault_file`) per request, x = `x_req` |

No third candidate (inventory: none better matched). Close relatives were tested in the kill test's EXPLORE-05: M1
(system PSI some per request, not peer-relative) and M6 (file refaults per local read).

## Expectation (author's text, verbatim, as first written)

> - Expected: the pressure stall signal is go on the memory episodes where the node slowed but does not pass the
>   healthy checks; refaults are go on the memory episodes and between on the healthy checks; neither moves in the
>   CPU or disk-delay episodes.

**Changed before any result (author, 28 Oct):** "EXPLORE-05 found M6 (file refaults per local read) stable but
unresponsive in the kill test, so change the refault expectation to: go on the healthy checks, not go on the memory
episodes where the node slowed. The PSI expectation stays." The change was made after learning that EXPLORE-05
tested close relatives, and before any confirmatory-data result for these candidates.

## Result

| # | Expectation (as operationalised in the plan) | Result | Held? |
| --- | --- | --- | --- |
| 1 | MPSI: memory episodes go (gated) and healthy checks not go | memory **go** (lb 1.09 Δ₀ at 60%, 1.06 Δ₀ at 85%); healthy **kill** | **held** |
| 2 | MREF (changed): healthy checks go and memory episodes not go | healthy **go**; memory **between** (rate-ratio lb 1.72 at 60%, 1.93 at 85%) | **held** |
| 2′ | MREF as first written: memory go and healthy between | memory between, healthy go | not held |
| 3 | Neither moves in the CPU or disk-delay episodes (status not go for cpu, cpu_large, ddelay) | MPSI kill, kill, kill; MREF kill, kill, kill | **held** |

The expectation **held** as changed; the refault part as first written did not. Neither candidate gives a memory
signal that both stays stable and responds: the one that responds (MPSI) fails the healthy checks, and the one that is
stable (MREF) does not reach the go line, as in EXPLORE-05.

## Details

Reproduction: the per-episode fault path reproduces the registered F7 and F11 shifts and bounds in all 22 episodes
(`issues` empty), so windows and residuals match the registered fault stage. Slowed-node gate: the registered one;
all four memory and all four disk-delay episodes count, so gated and ungated results are identical.

### Healthy checks, days 7–10 (`stages.judge_field`, CI 0.90, 1,000 reps)

| | MPSI (peer-relative, continuous) | MREF (count) |
| --- | --- | --- |
| Verdict | **kill** | **go** |
| Bias / counts | **kill**: node d01 killed at the 60% bin (Holm); max node estimate 2.20 Δ₀, max pooled 0.22 Δ₀ | go: obs/exp 1.017 [0.998, 1.033]; cost 2.42× at the upper bound (go line 11.4×); per node 0.82 (d01) to 1.08 |
| Noise | go, ratio 1.066 (SD 0.696 log units against 0.653) | – |
| False alarms | **kill**: k = 2 52 against 14 on day 6, ratio UB 1.448 ≤ line 2.136; implied 198.9× (98.6× at 1.7 h) | go: k = 2 226 against 40, ratio UB 1.790 ≤ line 3.562; implied 0.155× |
| Detection (25% loss) | go by the rule (median 10 s), but see below | n/a (count field) |
| Coverage | 99.4% | 99.99% |
| Frozen alarms per node | d01 5, d02 13, d03 5, d04 6, d05 6, d06 9 | d01 68, d02 34, d03 12, d04 9, d05 3, d06 9 |

**MPSI's detection "go" is an artefact.** For every loss (10, 25, 50%) the median T_D is 10 s, yet 29–41% of the
1,200 onsets are never detected within 1,200 s. More than half the onsets cross the threshold in their first
interval: with an implied false-alarm rate near 200× the budget, MPSI's CUSUMs sit near or above h for long
stretches. Seen after the results; the rule was applied as written and not changed.

MPSI's noise is large: an SD of 0.70 log units is 2.4 Δ₀ per interval.

### Real faults, day 11 (fault minutes 2–5 against the 5-minute baseline; two nodes pooled per load)

| Fault | MPSI 60% (shift / lb, Δ₀) | MPSI 85% | MPSI status | MREF 60% (ratio / lb) | MREF 85% | MREF status |
| --- | --- | --- | --- | --- | --- | --- |
| mem (gated = ungated) | 1.56 / **1.09** | 1.52 / **1.06** | **go** | 1.72 / 1.72 | 1.93 / 1.93 | between |
| net | 0.88 / −0.07 | −1.26 / −1.69 | kill | 0.89 / 0.89 | 0.90 / 0.90 | kill |
| ddelay | −0.10 / −0.73 | 0.62 / 0.21 | kill | 0.50 / 0.50 | 0.61 / 0.61 | kill |
| disk (contention) | 0.37 / −0.35 | 0.82 / 0.35 | kill | 0.96 / 0.96 | 0.99 / 0.99 | kill |
| cpu | −1.19 / −2.86 | 0.42 / −0.16 | kill | 0.70 / 0.70 | 0.92 / 0.92 | kill |
| cpu_large (60% only) | −0.89 / −1.56 | – | kill | 0.91 / 0.91 | – | kill |

Lines: continuous go lb ≥ 1.0 Δ₀, kill < 0.75 at both loads; count go lb ≥ 3, kill < 1.82 at both loads. MREF's
memory result is between because 60% (1.72) is below the kill line and 85% (1.93) above it.

**Per memory episode:**

| Ep | Load, node | MPSI shift / lb (Δ₀) | MREF ratio / lb | T_D (MPSI; MREF) |
| --- | --- | --- | --- | --- |
| 19 | 60%, d02 | 0.34 / −0.26 | 1.34 / 1.34 | 426 s; 16 s |
| 20 | 60%, d06 | 2.79 / 2.07 | 2.51 / 2.51 | –; – |
| 21 | 85%, d02 | 2.54 / 1.78 | 3.77 / 3.77 | –; – |
| 22 | 85%, d06 | 0.50 / −0.04 | 1.59 / 1.59 | –; – |

At each load only one of the two nodes moved clearly; MPSI's pooled go rests on episodes 20 and 21. "–" means no
crossing within the 15-minute censor; no episode started with an alarm already on.

**Other faults, per episode, worth noting** (seen after the results): MPSI moved strongly in one disk-delay episode
(ep 7, d04 at 60%: 2.97 Δ₀, lb 2.16) and one contention episode (ep 17, d05 at 85%: lb 0.9992, just under the 1.0 go line), but the pooled
statuses are kill. MREF's rate falls in every disk-delay episode (ratios 0.38–0.95): refaults drop when the disk is
delayed. A rule built on either candidate could therefore still point at memory in a disk-delay episode (MPSI) or
see the opposite sign (MREF).

## Variants run

The two planned candidates, one run (`logs/x09.log`): rc 0, 1,021 s (MPSI 147 s, MREF 740 s, plus loading and the
window check), peak RSS 3,719 MB, single-threaded BLAS, 10 GB cap, the bounded count-table cache. Nothing else was
run or tuned. The log holds three "divide by zero encountered in log" warnings, the known type from the F7/D7 field
functions on intervals with zero sectors (also in the registered freeze).
