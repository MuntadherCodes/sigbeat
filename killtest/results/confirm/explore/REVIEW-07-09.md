# REVIEW-07-09: independent review of EXPLORE-07, EXPLORE-08 and EXPLORE-09

**Review only; decides nothing.** Written 2026-10-28 by a second Claude session that had not seen the three
explorations before, at the author's request. It changes no file other than this one. It read `PLAN-07-09.md`
(`ede385e`), the scripts `x_common.py`, `x07_lowload.py`, `x08_d01disk.py`, `x09_memory.py`, `inv_07_09.py`, the
tables and logs under `explore/`, the reports `EXPLORE-07.md` to `EXPLORE-09.md` (`cd765f8`, `b2452ef`, `f718430`),
the frozen library they import (`ktlib/analysis/{stages,checks,cusum,fields,curves,oc,a10}.py`), the registered stage
files (`work/stages/reports.json`, `verdict.json`, `faults.json`, `work/frozen/model.json`), `AMENDMENT_A10.md` §8,
§10, §11 and the kill test's EXPLORE-05 candidate list. The numbers below were recomputed with the review's own scripts
(appendix), not with the explorations' functions; where the frozen library was needed it was called directly. Laptop
rules kept: `.venv/bin/python`, `OPENBLAS/OMP/MKL_NUM_THREADS=1`, `ulimit -v` 10 GB, detached jobs with log files; the
largest job took 181 s and 2,497 MB. Nothing touched DigitalOcean or GitHub.

## 1. Summary table

| Check | Reported (file) | Recomputed here | Match |
| --- | --- | --- | --- |
| E07 registered low-load result | `reports.json` `exploratory_cpu`: F3 kill, reasons "coverage below 95%", bias between, noise go, false alarms kill, detection kill, max pooled bias 0.11491 Δ₀, power 0.000, max_bin 5 | `a10.exploratory_cpu` called again: every field identical | yes |
| E07 version R detail at bins ≤ 50% | `tables/x07_registered_F3.json` `R.5`: k = 2 per node 28/14/7/8/9/9, exposure 107,720, ratio UB 1.6757, implied 15.469× (2.902× at 1.7 h), noise 0.9329, node points, detection medians | `stages.judge_field(..., max_bin=5)` called as `a10` calls it: no difference in any compared field | yes |
| E07 alarm split, F3-rel days 7–10 | 24 of 70 in steps above 50% (d01 7, d02 3, d03 5, d04 3, d05 1, d06 5); 50 of 70 in the node's own bins ≤ 50% | own CUSUM reconstruction (appendix D): 70 alarms, per node 24/8/10/10/9/9 = `verdict.json` `frozen_alarms`; above 50%: 7/3/5/3/1/5 = 24 (34.3%); by own bin 5:5 10:7 20:7 30:10 40:11 50:10 60:5 70:9 80:3 90:2 95:1, so 50 of 70 | yes |
| E07 "R's bias claim stops one bin short" | explained by the row filter (fewer than 3 low-load peers in the boundary bin) | coverage per bin under the filter: 50% bin 0.7804 (bins 5–40%: 0.949–1.0); at bins ≤ 20% the 20% bin 0.7985; both below the 0.80 no-claim line; overall 0.94186 and 0.92190 = R's coverage values exactly | yes |
| E08 d01 dm-0 await vs peers | "about 1.3 ms against 0.17–0.30 ms" (`EXPLORE-08.md` §2; `x08_d01disk.json` `sysstat.*.F7.dm-0_await.median_other`) | peers 0.17–0.30 ms (yes). d01: 1.29 ms reproduces only with the exploration's day-shifted device stamps (section 2.1); correctly stamped, days 7–10, d01 = **1.46 ms** (by day 1.27, 1.32, 1.49, 1.77) | **partly**: the ratio holds, the value is from the wrong days |
| E08 d01 latency per I/O vs peers (collector data) | "roughly 5–10 times" | median ms per I/O days 7–10: d01 1.204, peers 0.172–0.300, ratios 4.0–7.0; exp(median r) 5.55, 10–90 % 4.43–11.9; by day and bin 4.6–9.9 | yes |
| E08 d01 hourly drift | autocorrelation 0.509, spread 1.01 Δ₀; peers 0.31–0.41 Δ₀ | 0.5085 and 1.0092 Δ₀, peers 0.3137–0.4057 Δ₀, all identical; with the conventional ACF estimator 0.5029 | yes (held only just) |
| E08 2a, bunching | VMR 1.64, 37 alarms in 23 of 96 hours | 1.6416, 37 in 23 of 96 (also with true clock hours) | yes |
| E08 2b, await in alarm samples (d01) | 1.235 vs 1.300 ms, p = 0.79, **not held** | with correctly stamped device rows: **1.99 vs 1.44 ms, p = 1.4e-5, held**; loop0 2.13 vs 1.53 (p 5.9e-5), vda 2.09 vs 1.65 (p 0.0013) | **no** (section 2.1) |
| E08 "only d05's alarms meet the await rule" | d05 0.28 vs 0.26, p 0.022; d02, d04 not | corrected: d02 0.33 vs 0.30 (p 0.011), d04 0.21 vs 0.19 (p < 1e-6), d05 0.30 vs 0.26 (p 2e-6): every node with alarms meets it | **no** (section 2.1) |
| E08 d01 kept in the peer means in "without d01" | plan: kept | code builds the PartSet with all six nodes and masks d01 afterwards; numerically, k = 2 counts of d02–d06 with d01 in the means 47/21/217/150/44 = `verdict.json`; without d01 40/14/208/84/26; the exploration's per-node implied factors equal the verdict's, so its path had d01 in | yes |
| E08 d01 mean residual by day (§1) | −0.083, −0.043, +0.178, +0.188 Δ₀ | identical for **winsorised** residuals; unwinsorised: +0.02, +0.06, +0.42, +0.55 Δ₀ | yes as computed; see 2.2 |
| E09 refaults per request, memory episodes | per episode (ratio) 1.34, 2.51, 3.77, 1.59; pooled lower bounds 1.72 (60 %) and 1.93 (85 %); status between | raw sums of refaults in both windows equal `x09_MREF.json` `obs` in all 22 episodes; raw per-request ratios 1.334, 2.509, 3.769, 1.689; pooled 1.729 and 1.964; status between either way | yes (the 0.003–0.10 gaps are the frozen rate curve's load adjustment) |
| E09 candidate definitions | plan table | `x09_memory.py:29-38` = plan (MPSI `_cont(d_psi_mem_some/1e6/req, x_req, _reqok)`, peer; MREF `_count(d_vm_workingset_refault_file, req, x_req, _reqok)`) | yes |
| E09 ground-truth gate | the registered `slowed` flags | read from `work/stages/faults.json`; gated and ungated computed; windows reproduce F7/F11 | yes |

## 2. Findings

### 2.1 EXPLORE-08, part 3: the sar device block is stamped one day late (a bug; expectation 2b reverses)

`x08_d01disk.py:127-128` shifts a record by 86,400 s when its time is more than an hour before the previous record
("a record after midnight at the end of the daily file"). A daily `sar` text report lists the whole day's CPU records
first (00:10 to 23:50) and only then the device block, which starts again at 00:10. So the rule fires on the first
device record and, because it also raises `prev_t`, on every device record after it: the whole `DEV` block of every
daily file is stamped on the next day. The CPU block is stamped correctly.

Evidence:
- `x08_d01disk.parse_sar` on `d01/sysstat/sar22` (header date 2026-10-22): CPU rows 00:10:01–23:50:01 on 22 Oct;
  all 143 dm-0 rows on 23 Oct. The same on d02.
- In `/home/kt/confirm-explore/x08_sar/x08_sar_<node>.csv`, the device columns (`*_await`, `*_util`, `*_tps`) equal
  the correctly parsed values at t − 86,400 s for every comparable row (d01 567 of 567, d02 411 of 411, d03 464,
  d04 381, d05 393, d06 475), while the CPU columns equal the correctly parsed values at t itself (572/573 of
  572/573). On d02–d06 the record seconds jitter from day to day (`21:00:17`, `21:10:19`, …), so the shifted stamps
  often match no CPU record and the device columns are NaN in 162, 109, 192, 180 and 98 of 573 rows (d01: 5 of 572).
- Independent of any parser: the sar dm-0 `await` correlates 0.9995 (d01) and 0.9857 (d05) with the collector's own
  dm-0 ms per I/O summed over the same 10 minutes when stamped as the file says (median ratio 1.00), and 0.03 and
  0.20 when stamped a day later (appendix I).
- The plan's clock check used only `%usr + %sys`, which comes from the CPU block, so it passed (lag 0, 0.9997) and
  could not see the device block's offset.

What it affects in `EXPLORE-08.md`:
- The 2b row of the result table and the sentences "do not sit in periods of higher device await" and "None is
  higher at p < 0.05". Correctly aligned, d01's 34 alarm samples have median dm-0 await 1.99 ms against 1.44 ms in
  the other 538 samples, one-sided Mann–Whitney p = 1.4e-5; loop0 2.13 vs 1.53 ms (p 5.9e-5); vda 2.09 vs 1.65 ms
  (p 0.0013). Expectation 2b, as the plan operationalises it, **holds**. The CPU rows of that table (%iowait,
  %steal, %usr, %sys) are unchanged (recomputed identical). dm-0 %util and tps are lower in alarm samples (11.2 vs
  13.1 %, 149 vs 184 tps; p 0.81, 0.91): the latency rises while the device is less busy.
- "On the other nodes only d05's F7-rel alarms meet the await rule": corrected, d02 (4 alarms: 0.33 vs 0.30 ms,
  p 0.011), d04 (23 alarm samples: 0.21 vs 0.19 ms, p < 1e-6) and d05 (14: 0.30 vs 0.26 ms, p 2e-6) all meet it;
  d03 and d06 have no alarms.
- "sysstat agrees: d01's median dm-0 await is about 1.3 ms": that median covers 21 Oct 21:10 to 25 Oct 21:00 (days
  6–9). Over days 7–10 it is 1.46 ms (1.27, 1.32, 1.49, 1.77 by day); the peers' 0.17–0.30 ms are unchanged.
- The CSVs under `/home/kt/confirm-explore/x08_sar/` carry the shifted device columns and the NaN gaps.
- D7-rel's 2b row was not recomputed here (the plan judges F7).

Not affected: parts 1, 2 and 4 of EXPLORE-08 (no sar data), the alarm times, the bunching (2a; VMR 1.64 confirmed),
the compaction and gap shares, and expectation 1. The report's overall "did not hold" stands on 2a (1.64 < 2) and 3
(bias between), but its account of 2b and of the other nodes is the opposite of what the data say. This needs an
erratum to `EXPLORE-08.md` and a corrected part 3, with the author's agreement; the review changes neither.

### 2.2 EXPLORE-08, part 1: the per-node mean residuals are winsorised means

`x08_d01disk.py:47-57` averages `Ew`, the winsorised peer-relative residuals (the bias check's input). The plan's
definition reads "residuals on the registered verdict's path (frozen curves, peer transform, not winsorised for the
CUSUM)", and the report's table does not say which. Recomputed, d01's F7-rel means by day are −0.083, −0.043, +0.178,
+0.188 Δ₀ winsorised (identical to the report) and +0.02, +0.06, +0.42, +0.55 Δ₀ unwinsorised. The sentence "d01's
residual moved up by about 0.25 Δ₀" describes the winsorised series; on the CUSUM's own input the move is about
0.5 Δ₀. A label in the table would settle it.

### 2.3 Smaller points

- `EXPLORE-08.md` §3, clock check: "correlates 0.9997 at lag 0 and at most 0.32 at ±1 sample, on every node" is
  d01's figure. From `x08_d01disk.json` `sysstat.*.clock`: lag 0 is 0.9994–0.9998; at ±1 sample d03 0.34, d04 0.38
  and 0.39, d05 0.38 and 0.39, d06 0.38. The conclusion (best lag 0 everywhere) is unaffected.
- `EXPLORE-08.md` §2: d01's hourly lag-1 autocorrelation of 0.509 is within 0.009 of the 0.5 line; with the
  conventional ACF estimator (common mean and variance) it is 0.503. The report already says "only just".
- `x08_d01disk.py:219`: the hours for the variance-to-mean ratio start at the test window's first interval
  (21:00:10 UTC), 10 s off the clock hours the plan names; with true clock hours the result is the same (1.6416).
- `EXPLORE-09.md`, "ep 17, d05 at 85%: lb 1.00": `x09_MPSI.json` has 0.9992, which is below the 1.0 go line; the
  rounding reads as if it reached it.
- `EXPLORE-09.md`: the raw refault ratios and the reported, curve-adjusted ones differ where the load moved
  between the baseline and the fault window (episode 22: request ratio 0.692, expected-count ratio 0.735; raw 1.689
  vs 1.589). The report could say that the ratios are adjusted by the frozen rate curve.
- Hard-coded values: `x_common.py:34` fixes the test days as `[7, 8, 9, 10]` (equal to `config/confirm.yaml`
  `days.test`); `x08_d01disk.py:86-95` writes the day ranges 4–10, 4–6 and 7–10 as literals (equal to the config's
  roles); the 600-s sar sample length, the ±600-s compaction window and the 60-interval hour minimum are the plan's
  constants. The test window itself is derived from the data (first and last interval of days 7–10 on d01:
  2026-10-22 21:00:10 to 2026-10-26 21:00:00 UTC), as A10 9.4 asks. No time window is hard-coded.
- `x08_d01disk.py` was edited after its run (the sysstat output folder), as the report discloses; the version that
  ran is not in git, so the review could only check that the committed script's logic reproduces every number in
  `x08_d01disk.json` that was recomputed (it does, including the shifted ones).
- Order of events: the plan was committed at 20:43:40 UTC; the first computation started at 20:47:30 (`x07.log`),
  then 20:51:17 (`x08.log`) and 20:57:18 (`x09.log`); the three jobs overlapped (each under its own 10 GB cap, peaks
  3,630, 2,939 and 3,719 MB). All 16 EXPLORE-07 variants, both EXPLORE-08 fields and both EXPLORE-09 candidates appear
  in the logs and tables; nothing in `explore/` is untracked apart from `__pycache__` (ignored). No variant was run
  and left unreported, as far as the logs and tables show.

## 3. EXPLORE-07 in detail

- **Version R is the registered routine.** `x07_lowload.py:35-37` calls `stages.judge_field(ad, cfg, fm, fid,
  TEST_DAYS, CI, REPS, _rng(cfg, "explore_cpu/dedicated/<fid>"), max_bin=mb)` on an `ArmData` of the final training
  and test days, and `power_for` (`x07_lowload.py:23-32`) repeats `a10.exploratory_cpu`'s power call
  (`a10.py:80-89`); this is exactly `a10.exploratory_cpu` (`a10.py:56-91`). `judge_field`'s `max_bin` keeps only the
  rows with `bin <= max_bin` before the PartSet is built (`stages.py:719-720`), which is what removes the peers in
  higher bins and empties the boundary bin's claim.
- **Recomputation.** `a10.exploratory_cpu("results/confirm/work", cfg, [7, 8, 9, 10], 1000, 0.9)` returned the same
  verdict, reasons, check words, max pooled bias (0.11491275777257685) and power (0.0) as `reports.json`; a direct
  `judge_field(..., max_bin=5)` with the same rng salt matched `x07_registered_F3.json` `R.5` in every compared field
  (statuses, 0.3988 max node bias, per-node exposure/k2/k3/frozen alarms, implied factors, noise ratio, detection n,
  medians and censored shares, node points to 4 decimals).
- **Alarm split.** The review's own implementation of the field (`d_thr_all_wait / 1e9 / req`), the frozen curve
  prediction, the peer transform (at least 3 peers), the AR(1) innovations, the clipped LLR increments, the CUSUM and
  the excursion rule reproduced `verdict.json`'s per-node exposure, k = 2, k = 3 and frozen alarms for F3-rel and
  F7-rel on all six nodes; the 70 F3-rel alarm starts joined to their rows' `level_pct` and `bin` give the report's
  split exactly.
- **Version A** follows the plan's text: the bootstrap on the full set with the verdict's salt, bins above `mb`
  removed from the claim (`x_common.py:139-151`); noise on the same bins of test and day 6 (`x07_lowload.py:122-124`);
  excursions counted where the first row is kept, exposure over kept rows (`x_common.py:154-176`); the implied rate
  with restricted means, SDs and renormalised weights (`x_common.py:179-214`); detection with contiguous, kept
  windows and the full path's starting value (`x_common.py:217-259`). Its unrestricted pieces are checked against the
  verdict and the frozen references in code (`x07_lowload.py:84-117`), and the run's `issues` are empty. A's own
  numbers were not recomputed here; the report's A rows equal the json.
- **Report against tables.** Every number in `EXPLORE-07.md`'s tables and text that was checked equals its json
  (R and A at both bin limits, both data sets, F2 rows, per-node bias points, implied factors, the 522 candidate
  onsets and 512 drawn at bins ≤ 20 %, R's 370 onsets).

## 4. EXPLORE-08 in detail

- Part 1 reproduces `verdict.json`'s per-unit counts in code (`x08_d01disk.py:40-44`) and here (appendix D).
- Part 2 (`raw_relative`) implements the plan's r(t) with the field's own validity and at least 3 peers; the
  review's independent implementation gives identical medians by day and bin for d01 (e.g. day 4 bin 5 % 2.0459, day
  10 bin 5 % 2.2909) and identical hourly statistics for all nodes.
- Part 3: see 2.1. The alarm times, VMR, compaction and gap shares were reproduced; the sysstat device columns were
  not, for the reason given.
- Part 4 (`without_d01`): the frame and PartSet hold all six units (`x_common.test_path`), so the peer means keep
  d01; `restrict_kb(..., drop_units=("d01",))` removes d01's rows from the bias claim and `judge_bias` recomputes the
  pooled estimate from the remaining nodes; `pooled_sd` masks d01 in test and reference; the day-6 excursions are the
  frozen `ref.excursions` of d02–d06; the implied rate and detection skip d01. This is the plan's definition. The
  k = 2 total 479 = 575 − 96, k = 2 reference 103 = 118 − 15 and the exposure 164,399 are consistent with it.

## 5. EXPLORE-09 in detail

- The candidates enter as registry entries inside the process (`x09_memory.py:37-49`), with the definitions in the
  plan's table; `_freeze_field` runs on days 4–6 with `{variant, knee: None, fixed: True}` (curve days 4–5, day-6
  thresholds raised by 27 %, refit on 4–6), `judge_field` on days 7–10 with salt `explore09/dedicated/<id>` and no
  power argument, and the fault path is `stage_faults`' per-episode path (`PartSet` on the final training days and
  day 11, frozen curves, residuals not winsorised, `_fault_field`), with `fault_targets` patched so that every fault
  type is graded on the candidate and the gate taken from the registered `faults.json`. The window check against the
  registered F7 and F11 shifts passed.
- The review's raw check (appendix C): intervals wholly inside [baseline_start, fault_start) and
  [fault_start + 60 s, fault_start + 300 s), valid where `ok` and `req >= 50`; the refault sums equal the json's
  `obs` in every episode; the raw per-request ratios and the pooled 1.729 (60 %) and 1.964 (85 %) sit next to the
  reported 1.717 and 1.926 (lower bounds 1.716 and 1.925). The PSI candidate's raw peer-relative shifts (0.04, 2.74,
  2.42, 0.79 Δ₀ in episodes 19–22) tell the same story as the reported curve-adjusted ones (0.34, 2.79, 2.54, 0.50).
- The healthy-check numbers (frozen thresholds, k = 2 counts, implied rates, the MPSI bias kill at d01's 60 % bin)
  were not recomputed; the report's tables equal `x09_MPSI.json` and `x09_MREF.json`.

## 6. What the review did not do

It did not re-run the sensitivity version A of EXPLORE-07, the healthy checks of the two memory candidates, D7-rel's
part of EXPLORE-08 §3, or the compaction and gap shares. It did not change any file but this one, and it proposes
no change: the correction of EXPLORE-08 §3 is the author's call.

## 7. Addendum, 2026-10-28 (later): the refault candidate's healthy checks, recomputed

Asked for by the author after the review, and written after the corrections of commit `3605e37` (the EXPLORE-08
erratum and the parser fix, made by the review's own session at the author's request). The refault candidate MREF's
healthy checks on days 7–10 were recomputed with the review's own script `rv_m_mref.py` (appendix): the field (file
refaults per request, x = `x_req`), the segment keys, the count curve (binned rates of width 0.1 in ln x, at least 6
intervals a bin, weighted PAVA towards the Spearman direction, 10 % range margin, negative-binomial size by moments),
the expected counts, the count-CUSUM increments (the NB log-likelihood ratio at r₀ = 3 with μ floored at 0.1), the
paths and excursions, the bootstrap of the observed/expected ratio (1,000 replicates over training and test segments
with the exploration's seed), the conditional-binomial ratio bound and the judges' rules are all re-implemented. The
one borrowed frozen routine is the Brook–Evans chain ARL (`ktlib.analysis.cusum.arl_count`), used for the thresholds,
the cost multipliers, the ratio go line and the implied rate; it is cross-checked by Monte Carlo of the fitted
negative-binomial CUSUM.

**Result: go, as `EXPLORE-09.md` reports,** and every compared number equals `tables/x09_MREF.json` to at least 1e-6
relative:

| Quantity | EXPLORE-09 (`x09_MREF.json`) | Recomputed |
| --- | --- | --- |
| Frozen thresholds h₀ / h | d01 11.1313 / 14.1368, d02 10.9811 / 13.9460, d03 10.8873 / 13.8268, d04 11.0562 / 14.0414, d05 10.9061 / 13.8507, d06 10.8497 / 13.7792 | identical |
| Day-6 reference excursions (exposure, k = 2, k = 3, frozen) | d01 8230 / 19 / 14 / 10, d02 8228 / 8 / 6 / 5, d03 8240 / 2 / 2 / 1, d04 8241 / 4 / 4 / 4, d05 8238 / 5 / 3 / 1, d06 8240 / 2 / 2 / 1 | identical |
| Floor rate, ratio go line | 1.15635e-8, 3.5615 | identical |
| Counts check | obs/exp 1.01694, 90 % interval [0.99838, 1.03335]; cost 2.4193× the budget at the upper bound (go line 11.4×), 0.9466× at the lower (kill line 118×); per node 0.8236, 1.0591, 1.0788, 1.0061, 0.9599, 1.0187; by bin 0.934–1.098; **go** | identical |
| False alarms | k = 2: 226 in 197,831 intervals against 40 in 49,417 on day 6, ratio 1.4113, upper bound 1.78995 ≤ 3.5615; k = 3: 195 against 31; implied 0.15464× (kill half 3.1e-6×); per node k = 2 / k = 3 / frozen 115 / 103 / 68, 51 / 42 / 34, 21 / 17 / 12, 13 / 12 / 9, 8 / 6 / 3, 18 / 15 / 9; **go** | identical |
| Coverage | 0.99986 | identical |
| Verdict | go | go |

**Monte Carlo cross-check of the chain** (30 million simulated intervals per node at h₀ and 50 million at h; the
bin drawn with the frozen weights, counts negative-binomial at the frozen μ₀ and size; NB sizes 4.9–9.6): the
false-alarm rate at h₀ times the target is 0.87, 1.02, 0.83, 0.98, 1.11, 0.89 for d01–d06 (chain 0.98–0.99; 46–61
alarms each, so about ±14 %); the cost at h₀ under the interval's upper ratio 2.34, 2.79, 2.23, 2.21, 1.96, 2.43
(chain 2.37–2.45); the implied rate at h 0.21, 0.13, 0.19, 0.11, 0.15, 0.17 (chain 0.146–0.162; 10–19 alarms each).
The chain's thresholds and rates hold within the sampling error, and every quantity is far from its line.

Notes. The by-bin ratios print identically in both outputs; the script's equality flag for that one entry reads
False only because its keys are integers and the json's are strings. A first run of the script stopped at the 10 GB
cap inside the library's default count-table cache (4,096 tables of up to 30 MB) during the go-ratio bisection, the
trap the kill test's EXPLORE-05 log records; the bounded 64-table cache the explorations use fixed it. Run: 439 s,
peak 2,057 MB, single-threaded BLAS, 10 GB cap. What this shows: EXPLORE-09's go for MREF follows from the plan's
definition and the frozen procedure, re-derived independently apart from the chain, which the Monte Carlo confirms.
It does not re-examine the plan's choice of candidate or the procedure itself. The parser-fix check of commit
`3605e37` (`rv_j_fixcheck.py`, appendix) is kept here too: with the fixed `parse_sar`, CPU and device records share
their stamps on all 1,287 samples and dm-0 await correlates 0.9995 (d01) and 0.9857 (d05) with the collector's ms per
I/O at the stamped time, 0.03 and 0.20 one day off.

## Appendix: the review's scripts, as run

Run from `killtest/` as `.venv/bin/python -I <script> <output folder>` with single-threaded BLAS and `ulimit -v
10240000`; `rv_a_sar.py` and `rv_h_alarms_sar.py` carry the same day-wrap rule as `x08_d01disk.py` and reproduce
its sysstat numbers exactly (kept as the evidence for 2.1); `rv_sarlib.py`, `rv_a2_sar_fixed.py`,
`rv_h2_alarms_sar_fixed.py` and `rv_i_devclock.py` are the corrected versions.

### rv_sarlib.py

```python
"""Corrected sar text parser for the review: every record of a daily report belongs to the header's date (no day
wrap), each block (CPU, DEV, ...) is parsed with its own header. Returns CPU 'all' rows and DEV rows."""
import datetime as dt, re
import pandas as pd


def parse(path):
    lines = open(path, errors="replace").read().splitlines()
    m = re.search(r"(\d{4}-\d{2}-\d{2})", lines[0])
    day0 = dt.datetime.strptime(m.group(1), "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()
    hdr, rows = None, []
    for ln in lines[1:]:
        p = ln.split()
        if not p or p[0].startswith("Average") or "RESTART" in ln or not re.match(r"^\d\d:\d\d:\d\d$", p[0]):
            continue
        try:
            float(p[-1]); is_data = True
        except ValueError:
            is_data = False
        if not is_data:
            hdr = p[1:]; continue
        if hdr is None:
            continue
        hh, mm, ss = (int(x) for x in p[0].split(":"))
        t = day0 + 3600 * hh + 60 * mm + ss
        if hdr[0] == "CPU" and p[1] == "all" and "%usr" in hdr:
            rows.append({"t": t, "kind": "cpu", **{hdr[i]: float(p[i + 1]) for i in range(1, len(hdr))}})
        elif hdr[0] == "DEV" and "await" in hdr:
            rows.append({"t": t, "kind": "dev", "dev": p[1], **{hdr[i]: float(p[i + 1]) for i in range(1, len(hdr))}})
    return pd.DataFrame(rows)


def monotone_check(df):
    """Within each (kind, dev) block of one file, timestamps must increase: no wrap needed."""
    bad = 0
    for _, g in df.groupby(["kind", df.get("dev", pd.Series("", index=df.index)).fillna("")]):
        t = g["t"].to_numpy()
        bad += int((t[1:] <= t[:-1]).sum())
    return bad
```

### rv_a_sar.py

```python
"""Review check (EXPLORE-08): d01's dm-0 await against the other nodes' from the raw sar text reports, own parser.
No ktlib, no exploration code. Test window derived from the interval tables (days 7-10)."""
import datetime as dt, glob, json, re, sys
import numpy as np, pandas as pd

SAR = "/home/kt/confirm-explore/hostdata/confirm-archive/final-hostdata"
IV = "/home/kt/sigphi-experiment/killtest/results/confirm/work/intervals"
X08 = "/home/kt/confirm-explore/x08_sar"
OUT = sys.argv[1]
NODES = [f"d0{i}" for i in range(1, 7)]
TEST = [7, 8, 9, 10]


def parse(path):
    lines = open(path, errors="replace").read().splitlines()
    m = re.search(r"(\d{4}-\d{2}-\d{2})", lines[0])
    day0 = dt.datetime.strptime(m.group(1), "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()
    hdr, rows, last = None, [], -1.0
    for ln in lines[1:]:
        p = ln.split()
        if not p or p[0].startswith("Average") or "RESTART" in ln:
            continue
        if not re.match(r"^\d\d:\d\d:\d\d$", p[0]):
            continue
        hh, mm, ss = (int(x) for x in p[0].split(":"))
        t = day0 + 3600 * hh + 60 * mm + ss
        if last > 0 and t < last - 3600:
            t += 86400.0
        try:
            float(p[-1])
            is_data = True
        except ValueError:
            is_data = False
        if not is_data:
            hdr = p[1:]
            continue
        last = max(last, t)
        if hdr is None:
            continue
        if hdr[0] == "CPU" and p[1] == "all" and "%usr" in hdr:
            rows.append({"t": t, "kind": "cpu", **{hdr[i]: float(p[i + 1]) for i in range(1, len(hdr))}})
        elif hdr[0] == "DEV" and "await" in hdr:
            rows.append({"t": t, "kind": "dev", "dev": p[1], **{hdr[i]: float(p[i + 1]) for i in range(1, len(hdr))}})
    return pd.DataFrame(rows)


def window(node):
    d = pd.read_csv(f"{IV}/{node}.csv.gz", usecols=["t0", "t1", "day"])
    d = d[d["day"].isin(TEST)]
    return float(d["t0"].min()), float(d["t1"].max())


res = {"windows": {}, "nodes": {}}
tables = {}
for n in NODES:
    t_lo, t_hi = window(n)
    res["windows"][n] = [t_lo, t_hi, dt.datetime.utcfromtimestamp(t_lo).isoformat(), dt.datetime.utcfromtimestamp(t_hi).isoformat()]
    frames = [parse(f) for f in sorted(glob.glob(f"{SAR}/{n}/sysstat/sar*"))]
    D = pd.concat(frames, ignore_index=True)
    dev = D[D["kind"] == "dev"].drop_duplicates(["t", "dev"])
    cpu = D[D["kind"] == "cpu"].drop_duplicates("t")
    # samples stamped T cover (T-600, T]; keep those overlapping the test window
    sel = lambda f: f[(f["t"] > t_lo) & (f["t"] <= t_hi + 600)]
    dev, cpu = sel(dev), sel(cpu)
    rec = {"samples_cpu": int(len(cpu)), "samples_dev_dm0": int((dev["dev"] == "dm-0").sum()),
           "first_sample_utc": dt.datetime.utcfromtimestamp(cpu["t"].min()).isoformat(),
           "last_sample_utc": dt.datetime.utcfromtimestamp(cpu["t"].max()).isoformat(),
           "sample_gaps_gt_600s": int((np.diff(np.sort(cpu["t"].to_numpy())) > 601).sum())}
    for d in ("dm-0", "loop0", "vda"):
        x = dev[dev["dev"] == d]
        rec[f"{d}_await_median_ms"] = float(x["await"].median())
        rec[f"{d}_await_q10_q90_ms"] = [float(x["await"].quantile(0.1)), float(x["await"].quantile(0.9))]
        rec[f"{d}_util_median_pct"] = float(x["%util"].median())
        rec[f"{d}_tps_median"] = float(x["tps"].median())
    # per day medians of dm-0 await (days by 21:00 UTC boundaries from the window)
    x = dev[dev["dev"] == "dm-0"].copy()
    x["day_idx"] = np.floor((x["t"] - 1 - t_lo) / 86400.0).astype(int) + 7
    rec["dm0_await_median_by_day"] = {int(k): float(v) for k, v in x.groupby("day_idx")["await"].median().items()}
    rec["cpu_medians"] = {c: float(cpu[c].median()) for c in ("%usr", "%sys", "%iowait", "%steal")}
    # the parsed tables the other session left (host data, outside the repo): compare medians
    try:
        P = pd.read_csv(f"{X08}/x08_sar_{n}.csv")
        rec["x08_csv_rows"] = int(len(P))
        rec["x08_csv_dm0_await_median_ms"] = float(P["dm-0_await"].median())
        M = x.set_index("t")["await"].reindex(P["t"].to_numpy())
        rec["x08_csv_dm0_await_max_abs_diff_vs_own_parse"] = float(np.nanmax(np.abs(M.to_numpy() - P["dm-0_await"].to_numpy())))
        rec["x08_csv_t_not_in_own_parse"] = int(M.isna().sum())
    except Exception as e:  # noqa
        rec["x08_csv_error"] = str(e)
    res["nodes"][n] = rec
    W = cpu.set_index("t")[["%usr", "%sys", "%iowait", "%steal"]].copy()
    for d in ("dm-0", "loop0", "vda"):
        y = dev[dev["dev"] == d].set_index("t")
        W[f"{d}_await"] = y["await"]
        W[f"{d}_util"] = y["%util"]
        W[f"{d}_tps"] = y["tps"]
    W.sort_index().to_csv(f"{OUT}/rv_sar_{n}.csv")
    print(n, json.dumps({k: rec[k] for k in ("samples_cpu", "dm-0_await_median_ms", "loop0_await_median_ms", "vda_await_median_ms", "x08_csv_dm0_await_median_ms", "x08_csv_dm0_await_max_abs_diff_vs_own_parse") if k in rec}), flush=True)
peers = [res["nodes"][n]["dm-0_await_median_ms"] for n in NODES[1:]]
res["summary"] = {"d01_dm0_await_median_ms": res["nodes"]["d01"]["dm-0_await_median_ms"],
                  "peers_dm0_await_median_ms_min_max": [min(peers), max(peers)],
                  "ratio_d01_over_peer_median": res["nodes"]["d01"]["dm-0_await_median_ms"] / float(np.median(peers))}
json.dump(res, open(f"{OUT}/rv_a_sar.json", "w"), indent=1)
print("SUMMARY", json.dumps(res["summary"]))
```

### rv_a2_sar_fixed.py

```python
"""Review check (EXPLORE-08), corrected parse: dm-0 await medians per node on days 7-10 (window from the interval
tables), CPU and device blocks on their own (identical) record times."""
import datetime as dt, glob, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_sarlib import parse, monotone_check

SAR = "/home/kt/confirm-explore/hostdata/confirm-archive/final-hostdata"
IV = "/home/kt/sigphi-experiment/killtest/results/confirm/work/intervals"
OUT = sys.argv[1]
NODES = [f"d0{i}" for i in range(1, 7)]
res = {"nodes": {}}
for n in NODES:
    d = pd.read_csv(f"{IV}/{n}.csv.gz", usecols=["t0", "t1", "day"])
    d = d[d["day"].isin([7, 8, 9, 10])]
    t_lo, t_hi = float(d["t0"].min()), float(d["t1"].max())
    frames = [parse(f) for f in sorted(glob.glob(f"{SAR}/{n}/sysstat/sar*"))]
    nonmono = sum(monotone_check(f) for f in frames)
    D = pd.concat(frames, ignore_index=True)
    cpu = D[D["kind"] == "cpu"].drop_duplicates("t").sort_values("t")
    dev = D[D["kind"] == "dev"].drop_duplicates(["t", "dev"]).sort_values("t")
    cpu = cpu[(cpu["t"] > t_lo) & (cpu["t"] <= t_hi + 600)]
    dev = dev[(dev["t"] > t_lo) & (dev["t"] <= t_hi + 600)]
    dm = dev[dev["dev"] == "dm-0"]
    same = np.isin(cpu["t"].to_numpy(), dm["t"].to_numpy())
    rec = {"window_utc": [dt.datetime.fromtimestamp(t_lo, dt.timezone.utc).isoformat(), dt.datetime.fromtimestamp(t_hi, dt.timezone.utc).isoformat()],
           "nonmonotone_records_in_blocks": int(nonmono), "cpu_samples": int(len(cpu)), "dm0_samples": int(len(dm)),
           "cpu_samples_with_dm0_at_same_second": int(same.sum()),
           "first_dm0_utc": dt.datetime.fromtimestamp(dm["t"].min(), dt.timezone.utc).isoformat(),
           "last_dm0_utc": dt.datetime.fromtimestamp(dm["t"].max(), dt.timezone.utc).isoformat()}
    for dv in ("dm-0", "loop0", "vda"):
        x = dev[dev["dev"] == dv]
        rec[f"{dv}_await_median_ms"] = float(x["await"].median())
        rec[f"{dv}_await_q10_q90_ms"] = [float(x["await"].quantile(0.1)), float(x["await"].quantile(0.9))]
        rec[f"{dv}_util_median_pct"] = float(x["%util"].median())
    x = dm.copy()
    x["day"] = (np.floor((x["t"] - 1 - t_lo) / 86400.0).astype(int) + 7)
    rec["dm0_await_median_by_day"] = {int(k): float(v) for k, v in x.groupby("day")["await"].median().items()}
    rec["cpu_medians"] = {c: float(cpu[c].median()) for c in ("%usr", "%sys", "%iowait", "%steal")}
    res["nodes"][n] = rec
    print(n, json.dumps({k: rec[k] for k in ("nonmonotone_records_in_blocks", "cpu_samples", "dm0_samples", "cpu_samples_with_dm0_at_same_second", "first_dm0_utc", "last_dm0_utc", "dm-0_await_median_ms", "loop0_await_median_ms", "vda_await_median_ms", "dm0_await_median_by_day")}), flush=True)
    W = cpu.set_index("t")[["%usr", "%sys", "%iowait", "%steal"]].copy()
    for dv in ("dm-0", "loop0", "vda"):
        y = dev[dev["dev"] == dv].set_index("t")
        W[f"{dv}_await"] = y["await"]; W[f"{dv}_util"] = y["%util"]; W[f"{dv}_tps"] = y["tps"]
    W.sort_index().to_csv(f"{OUT}/rv_sarfixed_{n}.csv")
peers = [res["nodes"][n]["dm-0_await_median_ms"] for n in NODES[1:]]
res["summary"] = {"d01_dm0_await_median_ms": res["nodes"]["d01"]["dm-0_await_median_ms"], "peers_min_max": [min(peers), max(peers)]}
json.dump(res, open(f"{OUT}/rv_a2_sar_fixed.json", "w"), indent=1)
print("SUMMARY", json.dumps(res["summary"]))
```

### rv_b_rawlat.py

```python
"""Review check (EXPLORE-08): d01's raw latency per I/O against its peers from the interval tables (F7's own
definition: ms per I/O on dm-0 = (rms+wms)/(reads+writes), floor 0.01 ms, valid where ok, >= 10 I/Os, sectors > 0),
r = ln P_d01 - mean ln P_peers (>= 3 valid peers), days 4-10 by day and bin; hourly drift on days 7-10 after removing
each bin's days 4-6 median. Own code; no ktlib, no exploration code. D7 (loop0, the 'sl' counters) beside."""
import json, sys
import numpy as np, pandas as pd

IV = "/home/kt/sigphi-experiment/killtest/results/confirm/work/intervals"
OUT = sys.argv[1]
NODES = [f"d0{i}" for i in range(1, 7)]
PCT = [5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95]
D0 = np.log(1 / 0.75)
COLS = ["node", "g", "day", "bin", "ok", "dt", "d_dm_reads", "d_dm_writes", "d_dm_rms", "d_dm_wms", "d_dm_rsect", "d_dm_wsect",
        "d_sl_reads", "d_sl_writes", "d_sl_rms", "d_sl_wms", "d_sl_rsect", "d_sl_wsect"]


def lat(d, pre):
    ios = d[f"d_{pre}_reads"] + d[f"d_{pre}_writes"]
    ms = d[f"d_{pre}_rms"] + d[f"d_{pre}_wms"]
    sect = d[f"d_{pre}_rsect"] + d[f"d_{pre}_wsect"]
    ok = d["ok"] & (ios >= 10) & (sect > 0) & (d["bin"] >= 0)
    P = (ms / ios).where(ios > 0).clip(lower=0.01)
    return np.log(P.where(ok))


tabs = {}
for n in NODES:
    d = pd.read_csv(f"{IV}/{n}.csv.gz", usecols=COLS, low_memory=False)
    d["ok"] = d["ok"].astype(str).str.lower().eq("true")
    d["bin"] = pd.to_numeric(d["bin"], errors="coerce").fillna(-1).astype(int)
    d = d[d["day"].between(4, 10)].drop_duplicates("g").set_index("g").sort_index()
    tabs[n] = pd.DataFrame({"yF7": lat(d, "dm"), "yD7": lat(d, "sl"), "bin": d["bin"], "day": d["day"].astype(int)})
    print(n, "rows", len(d), "valid F7", int(np.isfinite(tabs[n]["yF7"]).sum()), flush=True)

res = {}
for fid in ("F7", "D7"):
    Y = pd.DataFrame({n: tabs[n][f"y{fid}"] for n in NODES})
    out = {"ms_per_io_median_days7_10": {}, "d01_r_median_by_day_bin": {}, "exp_r_d01_by_day_bin": {}, "hourly": {},
           "r_median_day7_all_nodes": {}}
    for n in NODES:
        T = tabs[n]
        k = T["day"].between(7, 10)
        out["ms_per_io_median_days7_10"][n] = float(np.exp(np.nanmedian(T.loc[k, f"y{fid}"])))
    for n in NODES:
        peers = [p for p in NODES if p != n]
        cnt = Y[peers].notna().sum(axis=1)
        r = (Y[n] - Y[peers].mean(axis=1)).where(cnt >= 3)
        F = pd.DataFrame({"r": r, "bin": tabs[n]["bin"].reindex(r.index), "day": tabs[n]["day"].reindex(r.index)}).dropna()
        F["bin"] = F["bin"].astype(int); F["day"] = F["day"].astype(int)
        if n == "d01":
            for dd, g in F.groupby("day"):
                out["d01_r_median_by_day_bin"][int(dd)] = {PCT[int(b)]: round(float(x["r"].median()), 4) for b, x in g.groupby("bin")}
                out["exp_r_d01_by_day_bin"][int(dd)] = {PCT[int(b)]: round(float(np.exp(x["r"].median())), 2) for b, x in g.groupby("bin")}
            allr = F[F["day"].between(7, 10)]["r"]
            out["d01_r_days7_10_median_q10_q90"] = [float(allr.median()), float(allr.quantile(0.1)), float(allr.quantile(0.9))]
            out["d01_exp_r_days7_10_median_q10_q90"] = [float(np.exp(v)) for v in out["d01_r_days7_10_median_q10_q90"]]
        out["r_median_day7_all_nodes"][n] = round(float(F[F["day"] == 7]["r"].median()), 4)
        # hourly drift (plan: hours with >= 60 valid intervals, minus the node's days 4-6 median per bin, days 7-10)
        off = F[F["day"].between(4, 6)].groupby("bin")["r"].median()
        F["adj"] = F["r"] - F["bin"].map(off)
        F["hour"] = np.floor(F.index.to_numpy(float) * 10.0 / 3600.0).astype(np.int64)
        H = F.dropna(subset=["adj"]).groupby("hour").agg(adj=("adj", "median"), n=("adj", "size"), day=("day", "first"), day_last=("day", "last"))
        H = H[H["n"] >= 60]
        Tt = H[H["day"].between(7, 10)]
        v = Tt["adj"]
        prev = v.reindex(v.index - 1)
        pair = np.isfinite(prev.to_numpy()) & np.isfinite(v.to_numpy())
        ac = float(np.corrcoef(prev.to_numpy()[pair], v.to_numpy()[pair])[0, 1])
        # also the conventional ACF estimator (common mean, variance of the whole series)
        x = v.to_numpy() - v.mean()
        acf1 = float(np.sum(x[1:] * x[:-1]) / np.sum(x * x)) if len(x) > 2 else float("nan")
        sp = float(v.quantile(0.9) - v.quantile(0.1))
        out["hourly"][n] = {"hours": int(len(v)), "consecutive_pairs": int(pair.sum()), "lag1_pearson_consecutive": round(ac, 4),
                            "lag1_acf_conventional": round(acf1, 4), "spread_10_90": round(sp, 4), "spread_10_90_D0": round(sp / D0, 4),
                            "hours_straddling_day_boundary": int((Tt["day"] != Tt["day_last"]).sum())}
    res[fid] = out
    print(fid, "ms/io medians d7-10", json.dumps(out["ms_per_io_median_days7_10"]), flush=True)
    print(fid, "d01 hourly", json.dumps(out["hourly"]["d01"]), flush=True)
json.dump(res, open(f"{OUT}/rv_b_rawlat.json", "w"), indent=1)
d01 = res["F7"]["ms_per_io_median_days7_10"]["d01"]
peers = [res["F7"]["ms_per_io_median_days7_10"][n] for n in NODES[1:]]
print("SUMMARY F7 d01 ms/io", d01, "peers", peers, "ratio d01/peer", [round(d01 / p, 2) for p in peers],
      "exp(median r) d7-10", res["F7"]["d01_exp_r_days7_10_median_q10_q90"])
```

### rv_c_mem.py

```python
"""Review check (EXPLORE-09): page-cache refaults per request (and PSI memory-some per request) in the fault-day
episodes, fault minutes 2-5 against the 5-minute baseline, from the raw interval tables. Own code; no ktlib, no
exploration code. Windows from faults.jsonl as the registered rule defines them: base = [baseline_start, fault_start),
fault = [fault_start + 60 s, min(fault_end, fault_start + 300 s)); an interval counts when wholly inside."""
import json, sys
import numpy as np, pandas as pd

IV = "/home/kt/sigphi-experiment/killtest/results/confirm/work/intervals"
FL = "/home/kt/sigphi-experiment/killtest/results/confirm/faults/faults.jsonl"
X09 = "/home/kt/sigphi-experiment/killtest/results/confirm/explore/tables"
OUT = sys.argv[1]
NODES = [f"d0{i}" for i in range(1, 7)]
D0 = np.log(1 / 0.75)
COLS = ["node", "t0", "g", "day", "ok", "req", "x_req", "bin", "d_vm_workingset_refault_file", "d_psi_mem_some"]

eps = [json.loads(l) for l in open(FL) if l.strip()]
eps = [e for e in eps if e.get("event") == "episode"]
tabs = {}
for n in NODES:
    d = pd.read_csv(f"{IV}/{n}.csv.gz", usecols=COLS, low_memory=False)
    d = d[d["day"] == 11].drop_duplicates("g").sort_values("t0").reset_index(drop=True)
    d["ok"] = d["ok"].astype(str).str.lower().eq("true")
    d["reqok"] = d["ok"] & (d["req"] >= 50)
    d["ref_valid"] = d["reqok"] & np.isfinite(d["d_vm_workingset_refault_file"]) & (d["d_vm_workingset_refault_file"] >= 0) & (d["req"] > 0) & (d["x_req"] > 0)
    psi = d["d_psi_mem_some"] / 1e6 / d["req"]
    d["ypsi"] = np.log(psi.where(d["reqok"] & (psi > 0) & (d["x_req"] > 0)))
    tabs[n] = d
    print(n, "day-11 rows", len(d), flush=True)

mref = {e["n"]: e for e in json.load(open(f"{X09}/x09_MREF.json"))["episodes"]}
mpsi = {e["n"]: e for e in json.load(open(f"{X09}/x09_MPSI.json"))["episodes"]}
Ypsi = pd.DataFrame({n: tabs[n].set_index("g")["ypsi"] for n in NODES})


def inwin(t0, w):
    return (t0 >= w[0]) & (t0 + 10.0 <= w[1])


rows = []
for e in eps:
    fs, fe = float(e["fault_start"]), float(e["fault_end"])
    base = (float(e.get("baseline_start", fs - 300.0)), fs)
    fault = (fs + 60.0, min(fe, fs + 300.0))
    n = e["node"]
    d = tabs[n]
    b = inwin(d["t0"].to_numpy(float), base) & d["ref_valid"].to_numpy()
    f = inwin(d["t0"].to_numpy(float), fault) & d["ref_valid"].to_numpy()
    nb, nf = float(d.loc[b, "d_vm_workingset_refault_file"].sum()), float(d.loc[f, "d_vm_workingset_refault_file"].sum())
    rb, rf = float(d.loc[b, "req"].sum()), float(d.loc[f, "req"].sum())
    raw_ratio = (nf / rf) / (nb / rb) if nb > 0 and rf > 0 else float("nan")
    # peer-relative PSI shift without any curve: (mean ln P_u fault - base) - (mean over peers of the same)
    g_b = d.loc[inwin(d["t0"].to_numpy(float), base), "g"].to_numpy()
    g_f = d.loc[inwin(d["t0"].to_numpy(float), fault), "g"].to_numpy()
    yb, yf = Ypsi.reindex(g_b), Ypsi.reindex(g_f)
    own = float(np.nanmean(yf[n]) - np.nanmean(yb[n]))
    peers = [p for p in NODES if p != n]
    pm = float(np.nanmean(yf[peers].mean(axis=1)) - np.nanmean(yb[peers].mean(axis=1)))
    # peer-relative per interval (>=3 peers), then difference of means
    def rel(Y):
        cnt = Y[peers].notna().sum(axis=1)
        return (Y[n] - Y[peers].mean(axis=1)).where(cnt >= 3)
    rel_shift = float(np.nanmean(rel(yf)) - np.nanmean(rel(yb)))
    r9, p9 = mref.get(e["n"], {}), mpsi.get(e["n"], {})
    obs = r9.get("obs") or [None] * 4
    rows.append({"n": e["n"], "fault": e["fault"], "level_pct": e["level_pct"], "node": n,
                 "n_base_intervals": int(b.sum()), "n_fault_intervals": int(f.sum()),
                 "refaults_base": nb, "refaults_fault": nf, "req_base": rb, "req_fault": rf,
                 "mean_xreq_base": float(d.loc[b, "x_req"].mean()), "mean_xreq_fault": float(d.loc[f, "x_req"].mean()),
                 "refaults_per_req_base": nb / rb if rb else None, "refaults_per_req_fault": nf / rf if rf else None,
                 "raw_rate_ratio": raw_ratio,
                 "x09_fault_obs": obs[0], "x09_fault_exp": obs[1], "x09_base_obs": obs[2], "x09_base_exp": obs[3],
                 "x09_rate_ratio": r9.get("rate_ratio"), "x09_rate_ratio_lb": r9.get("rate_ratio_lb"),
                 "x09_exp_ratio_fault_over_base": (obs[1] / obs[3]) if obs[1] and obs[3] else None,
                 "req_ratio_fault_over_base": rf / rb if rb else None,
                 "psi_own_shift_D0": own / D0, "psi_peer_mean_shift_D0": pm / D0, "psi_peer_relative_shift_D0": rel_shift / D0,
                 "x09_mpsi_shift_D0": p9.get("shift_D0"), "x09_mpsi_lb_D0": p9.get("lb_D0")})
R = pd.DataFrame(rows)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
print(R[["n", "fault", "level_pct", "node", "n_base_intervals", "n_fault_intervals", "refaults_base", "x09_base_obs", "refaults_fault", "x09_fault_obs", "raw_rate_ratio", "x09_rate_ratio", "req_ratio_fault_over_base", "x09_exp_ratio_fault_over_base"]].to_string())
print(R[["n", "fault", "level_pct", "node", "psi_own_shift_D0", "psi_peer_mean_shift_D0", "psi_peer_relative_shift_D0", "x09_mpsi_shift_D0", "x09_mpsi_lb_D0"]].to_string())
# pooled per load for the memory episodes, raw and as x09 pools (sums of obs and exp)
pool = {}
for lvl in (60, 85):
    M = R[(R["fault"] == "mem") & (R["level_pct"] == lvl)]
    raw = (M["refaults_fault"].sum() / M["req_fault"].sum()) / (M["refaults_base"].sum() / M["req_base"].sum())
    x = (M["x09_fault_obs"].sum() / M["x09_fault_exp"].sum()) / (M["x09_base_obs"].sum() / M["x09_base_exp"].sum())
    # per-episode raw ratios pooled the way x09 pools (sum obs over the two episodes, curve-free: exp := req)
    pool[lvl] = {"raw_pooled_ratio_req_weighted": float(raw), "x09_pooled_from_obs": float(x),
                 "episodes": [int(v) for v in M["n"]], "raw_per_episode": [float(v) for v in M["raw_rate_ratio"]],
                 "x09_per_episode": [float(v) for v in M["x09_rate_ratio"]]}
print("POOLED mem", json.dumps(pool, indent=1))
R.to_csv(f"{OUT}/rv_c_mem_episodes.csv", index=False)
json.dump({"pooled_mem": pool, "episodes": rows}, open(f"{OUT}/rv_c_mem.json", "w"), indent=1, default=float)
```

### rv_d_cusum.py

```python
"""Review check (EXPLORE-07/-08): own reconstruction of the deployed CUSUM paths of F3-rel and F7-rel on days 7-10
from the interval tables and the frozen model (only ktlib's Curve.predict / Curve.winsorise are borrowed; the field
definitions, peer transform, AR(1) innovations, LLR increments, CUSUM, excursions and alarm split are re-implemented
here), compared with verdict.json's per-node exposure, k2, k3 and frozen alarms. Then: F3-rel's alarm split by the
step's scheduled level and the node's own bin; the boundary-bin coverage under A10 section 8's row filter; F7-rel for
d02-d06 with d01 in and out of the peer means; d01's F7-rel per-day mean residual, raw and winsorised."""
import json, sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/kt/sigphi-experiment/killtest")
from ktlib.analysis.curves import Curve  # noqa: E402

W = "/home/kt/sigphi-experiment/killtest/results/confirm/work"
OUT = sys.argv[1]
NODES = [f"d0{i}" for i in range(1, 7)]
PCT = [5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95]
LN10 = np.log(10.0)
D0 = np.log(1 / 0.75)
TEST = [7, 8, 9, 10]
model = json.load(open(f"{W}/frozen/model.json"))["arms"]["dedicated"]
verdict = json.load(open(f"{W}/stages/verdict.json"))["arms"]["dedicated"]["fields"]
COLS = ["node", "g", "t0", "day", "seq", "level_pct", "bin", "usable", "fa_set", "ok", "hot", "req", "x_req",
        "d_thr_all_wait", "dt", "d_dm_reads", "d_dm_writes", "d_dm_rms", "d_dm_wms", "d_dm_rsect", "d_dm_wsect"]
iv = {}
for n in NODES:
    d = pd.read_csv(f"{W}/intervals/{n}.csv.gz", usecols=COLS, low_memory=False)
    for c in ("usable", "fa_set", "ok", "hot"):
        d[c] = d[c].astype(str).str.lower().isin(["true", "1", "1.0"])
    d["usable"] = d["usable"] & ~d["hot"]            # A7: the hotspot coordinator's own intervals are not usable
    d["bin"] = pd.to_numeric(d["bin"], errors="coerce").fillna(-1).astype(int)
    d = d[d["day"].isin(TEST) & d["fa_set"]].drop_duplicates("g").sort_values("g").reset_index(drop=True)
    iv[n] = d
    print(n, "test rows (fa_set, days 7-10)", len(d), flush=True)


def field(d, fid):
    if fid == "F3":
        P = d["d_thr_all_wait"] / 1e9 / d["req"]
        x = d["x_req"]
        ok = d["ok"] & (d["req"] >= 50)
        z = None
    else:
        ios = d["d_dm_reads"] + d["d_dm_writes"]
        ms = d["d_dm_rms"] + d["d_dm_wms"]
        sect = d["d_dm_rsect"] + d["d_dm_wsect"]
        ok = d["ok"] & (ios >= 10)
        z = np.log((sect * 512.0 / ios).where(ios > 0))
        P = (ms / ios).where(ios > 0).clip(lower=0.01)
        x = ios / d["dt"]
    valid = ok & (P > 0) & np.isfinite(P) & (x > 0) & np.isfinite(x)
    if z is not None:
        z = z.where(valid)
        valid = valid & np.isfinite(z)
    y = np.log(P.where(valid)).to_numpy(float)
    lnx = np.log(x.where(valid)).to_numpy(float)
    return y, lnx, (z.to_numpy(float) if z is not None else None), valid.to_numpy(bool)


def residuals(fid, winsorise=False, peers_of=None):
    """Per unit: e = y - frozen curve (NaN where invalid/out of range), optionally winsorised, then peer-differenced
    (mean of the peers with a finite residual at the same g; at least 3)."""
    pm = model[fid]["parts"][fid]["units"]
    E = {}
    for n in NODES:
        d = iv[n]
        y, lnx, z, valid = field(d, fid)
        c = Curve.from_dict(pm[n]["curve"])
        pred = c.predict(lnx, z)
        e = np.where(valid, y - pred, np.nan)
        if winsorise:
            e = c.winsorise(e, d["bin"].to_numpy())
        E[n] = pd.Series(e, index=d["g"].to_numpy())
    R = {}
    for n in NODES:
        peers = [p for p in NODES if p != n] if peers_of is None else peers_of[n]
        g = E[n].index
        acc = np.zeros(len(g)); cnt = np.zeros(len(g))
        for p in peers:
            ev = E[p].reindex(g).to_numpy(float)
            f = np.isfinite(ev)
            acc[f] += ev[f]; cnt[f] += 1
        with np.errstate(invalid="ignore", divide="ignore"):
            R[n] = np.where(cnt >= 3, E[n].to_numpy(float) - acc / np.maximum(cnt, 1), np.nan)
    return R


def cusum(fid, n, e):
    """Increments, path (natural log) and phi (log10) of the deployed one-sided CUSUM with the frozen model."""
    m = model[fid]["parts"][fid]["units"][n]["model"]
    rho, clip, d0 = float(m["rho"]), float(m["clip"]), float(m["delta0"])
    sig = {int(k): float(v) for k, v in m["sigma_u"].items()}
    d = iv[n]
    b = d["bin"].to_numpy(int); g = d["g"].to_numpy(float)
    ok = np.isfinite(e) & (b >= 0)
    prev = np.zeros(len(g), bool)
    prev[1:] = ok[1:] & ok[:-1] & (np.diff(g) == 1)
    u = np.full(len(e), np.nan)
    u[1:] = np.where(prev[1:], e[1:] - rho * e[:-1], np.nan)
    known = sorted(sig)
    s = np.array([sig[min(known, key=lambda k: (abs(k - bb), k))] if bb >= 0 else np.nan for bb in b])
    with np.errstate(invalid="ignore", divide="ignore"):
        zz = np.clip(u / s, -clip, clip)
        dd = (1.0 - rho) * d0 / s
        ell = dd * (zz - dd / 2.0)
    ell = np.where(ok & np.isfinite(ell), ell, np.nan)
    path = np.empty(len(ell)); gg = 0.0
    for i, x in enumerate(ell):
        if x == x:
            gg = max(0.0, gg + x)
        path[i] = gg
    return ell, path, path / LN10, float(m["h"]) / LN10


def excursions(phi, k):
    hits, armed = [], True
    for i, p in enumerate(phi):
        if armed and p >= k:
            hits.append(i); armed = False
        elif not armed and p < k - 1.0:
            armed = True
    return np.asarray(hits, int)


res = {"reproduction": {}, "alarm_split_F3": {}, "alarms": {}}
alarm_rows = {}
for fid in ("F3", "F7"):
    E = residuals(fid)
    exp = list(verdict[fid]["parts"].values())[0]["fa"]["per_unit_test"]
    rep = {}
    for n in NODES:
        ell, path, phi, hk = cusum(fid, n, E[n])
        al = excursions(phi, hk)
        got = {"exposure": int(np.isfinite(ell).sum()), "k2": int(len(excursions(phi, 2.0))), "k3": int(len(excursions(phi, 3.0))),
               "frozen_alarms": int(len(al))}
        rep[n] = {"own": got, "verdict": exp[n], "equal": all(got[k] == exp[n][k] for k in got)}
        d = iv[n]
        alarm_rows[(fid, n)] = pd.DataFrame({"g": d["g"].to_numpy()[al], "t0": d["t0"].to_numpy(float)[al], "day": d["day"].to_numpy()[al],
                                             "seq": d["seq"].to_numpy()[al], "level_pct": d["level_pct"].to_numpy(float)[al],
                                             "bin": d["bin"].to_numpy()[al], "phi": phi[al]})
        res["alarms"][f"{fid}/{n}"] = alarm_rows[(fid, n)].to_dict(orient="list")
    res["reproduction"][fid] = rep
    print(fid, "reproduction equal per node:", {n: rep[n]["equal"] for n in NODES}, flush=True)
    print(fid, "own:", {n: rep[n]["own"] for n in NODES}, flush=True)

# F3 alarm split (registered path): by the step's scheduled level and the node's own bin
tot = {"alarms": 0, "above_50": 0, "at_or_below_50": 0, "no_step": 0}
per, bins = {}, {}
for n in NODES:
    A = alarm_rows[("F3", n)]
    lp = A["level_pct"].to_numpy(float)
    per[n] = {"alarms": int(len(A)), "above_50": int((lp > 50).sum()), "at_or_below_50": int((lp <= 50).sum()), "no_step": int((~np.isfinite(lp)).sum()),
              "levels": sorted(float(x) for x in lp)}
    for k in tot:
        tot[k] += per[n][k]
    for b in A["bin"]:
        bins[PCT[int(b)] if b >= 0 else "none"] = bins.get(PCT[int(b)] if b >= 0 else "none", 0) + 1
tot["share_above_50"] = tot["above_50"] / tot["alarms"]
tot["in_node_bins_up_to_50"] = int(sum(v for k, v in bins.items() if k != "none" and k <= 50))
res["alarm_split_F3"] = {"total": tot, "per_unit": per, "by_node_bin_pct": {str(k): v for k, v in sorted(bins.items(), key=lambda kv: str(kv[0]))}}
print("F3 alarm split:", json.dumps(tot), json.dumps({n: {k: per[n][k] for k in ("alarms", "above_50", "at_or_below_50")} for n in NODES}), flush=True)
print("F3 by node bin:", json.dumps(res["alarm_split_F3"]["by_node_bin_pct"]), flush=True)

# boundary-bin coverage under the row filter (bins <= mb only enter; a peer in a higher bin is absent)
cov = {}
for mb in (5, 2):
    E3 = {}
    pm = model["F3"]["parts"]["F3"]["units"]
    e_unit = {}
    for n in NODES:
        d = iv[n]
        y, lnx, z, valid = field(d, "F3")
        pred = Curve.from_dict(pm[n]["curve"]).predict(lnx, z)
        e = np.where(valid & (d["bin"].to_numpy() >= 0) & (d["bin"].to_numpy() <= mb), y - pred, np.nan)
        e_unit[n] = pd.Series(e, index=d["g"].to_numpy())
    num = np.zeros(11); den = np.zeros(11)
    for n in NODES:
        d = iv[n]
        g = e_unit[n].index
        cnt = np.zeros(len(g))
        for p in NODES:
            if p != n:
                cnt += np.isfinite(e_unit[p].reindex(g).to_numpy(float))
        fin = np.isfinite(e_unit[n].to_numpy()) & (cnt >= 3)
        b = d["bin"].to_numpy(int); us = d["usable"].to_numpy(bool)
        base = us & (b >= 0) & (b <= mb)
        den += np.bincount(b[base], minlength=11)[:11]
        num += np.bincount(b[base & fin], minlength=11)[:11]
    with np.errstate(invalid="ignore", divide="ignore"):
        per_bin = np.where(den > 0, num / np.maximum(den, 1), np.nan)
    cov[mb] = {"coverage_by_bin_pct": {PCT[b]: round(float(per_bin[b]), 4) for b in range(mb + 1)},
               "overall": float(num[:mb + 1].sum() / den[:mb + 1].sum()), "no_claim_below": 0.80}
    print(f"row filter mb={mb}: coverage by bin", cov[mb], flush=True)
res["row_filter_coverage_F3"] = cov

# F7: d02-d06 with d01 in and out of the peer means
E_in = residuals("F7")
E_out = residuals("F7", peers_of={n: [p for p in NODES if p not in (n, "d01")] for n in NODES})
exp = list(verdict["F7"]["parts"].values())[0]["fa"]["per_unit_test"]
pm_check = {}
for n in NODES[1:]:
    _, _, phi_in, hk = cusum("F7", n, E_in[n])
    _, _, phi_out, _ = cusum("F7", n, E_out[n])
    pm_check[n] = {"k2_d01_in_peer_means": int(len(excursions(phi_in, 2.0))), "k2_d01_out_of_peer_means": int(len(excursions(phi_out, 2.0))),
                   "frozen_alarms_in": int(len(excursions(phi_in, hk))), "frozen_alarms_out": int(len(excursions(phi_out, hk))),
                   "verdict_k2": exp[n]["k2"], "verdict_frozen_alarms": exp[n]["frozen_alarms"]}
res["F7_peer_means_with_without_d01"] = pm_check
print("F7 d02-d06 peer means with/without d01:", json.dumps(pm_check), flush=True)

# d01 F7 per-day mean residual, raw vs winsorised (usable, finite, bin >= 0), in D0
Ew = residuals("F7", winsorise=True)
d = iv["d01"]
m = d["usable"].to_numpy(bool) & (d["bin"].to_numpy() >= 0)
by_day = {}
for day in TEST:
    k = m & (d["day"].to_numpy() == day)
    by_day[day] = {"raw_mean_D0": round(float(np.nanmean(E_in["d01"][k]) / D0), 4), "winsorised_mean_D0": round(float(np.nanmean(Ew["d01"][k]) / D0), 4),
                   "alarms": int((alarm_rows[("F7", "d01")]["day"] == day).sum())}
res["F7_d01_mean_resid_by_day"] = by_day
print("F7 d01 mean residual by day:", json.dumps(by_day), flush=True)
json.dump(res, open(f"{OUT}/rv_d_cusum.json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
print("done")
```

### rv_e_registered.py

```python
"""Review check (EXPLORE-07): the registered low-load result, recomputed by calling the frozen library directly:
(1) a10.exploratory_cpu, the routine that wrote reports.json's exploratory_cpu; (2) stages.judge_field with the same
arguments, to see the per-node detail that reports.json does not store, against x07's R (bins up to 50%) output.
No exploration code is imported."""
import json, os, resource, sys, time
sys.path.insert(0, "/home/kt/sigphi-experiment/killtest")
os.chdir("/home/kt/sigphi-experiment/killtest")
import numpy as np  # noqa: E402
from ktlib.config import load, days as day_roles  # noqa: E402
from ktlib.analysis import a10, stages as ST, checks as C  # noqa: E402

OUT = sys.argv[1]
th = {k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}
print("env", th, "RLIMIT_AS", resource.getrlimit(resource.RLIMIT_AS)[0], sys.executable, flush=True)
cfg = load("config/confirm.yaml")
work = "results/confirm/work"
test_days = list(day_roles(cfg)["test"])
reps, ci = int(cfg["analysis"]["bootstrap_reps"]), float(cfg["analysis"]["bias"]["ci"])
t0 = time.time()
rep = json.load(open(ST.stage_path(work, "reports")))["exploratory_cpu"]
got = a10.exploratory_cpu(work, cfg, test_days, reps, ci)
g, r = got["arms"]["dedicated"]["F3"], rep["arms"]["dedicated"]["F3"]
cmp1 = {"verdict": (g["verdict"], r["verdict"]), "reasons": (g["reasons"], r["reasons"]), "checks": (g["checks"], r["checks"]),
        "bias_max_abs_pooled_D0": (g["bias_max_abs_pooled_D0"], r["bias_max_abs_pooled_D0"]), "power": (g.get("power"), r.get("power")),
        "max_bin": (got["max_bin"], rep["max_bin"]), "max_load_pct": (got["max_load_pct"], rep["max_load_pct"])}
eq1 = (g["verdict"] == r["verdict"] and g["reasons"] == r["reasons"] and g["checks"] == r["checks"] and
       np.isclose(g["bias_max_abs_pooled_D0"]["F3"], r["bias_max_abs_pooled_D0"]["F3"], rtol=1e-9) and
       np.isclose(g["power"]["F3"], r["power"]["F3"], rtol=1e-9) and got["max_bin"] == rep["max_bin"])
print(f"[{time.time()-t0:.0f}s] a10.exploratory_cpu equals reports.json: {eq1}", json.dumps(cmp1), flush=True)

# the per-node detail: judge_field as a10 calls it
model = ST.load_model(work)
fm = model["arms"]["dedicated"]["F3"]
mb = a10.max_bin_for(cfg, 50.0)
ad = C.ArmData(work, cfg, "dedicated", days=sorted(set(day_roles(cfg)["final_training"]) | set(test_days)))
jr = ST.judge_field(ad, cfg, fm, "F3", test_days, ci, reps, ST._rng(cfg, "explore_cpu/dedicated/F3"), max_bin=mb)
p = jr["parts"]["F3"]
x07 = json.load(open("results/confirm/explore/tables/x07_registered_F3.json"))["R"]["5"]
D0 = float(np.log(1 / 0.75))
own = {"verdict": jr["verdict"], "reasons": jr["reasons"], "coverage": p["coverage"],
       "bias": {"status": p["bias"]["status"], "max_abs_pooled_D0": p["bias"]["max_abs_pooled_D0"], "max_abs_node_D0": p["bias"]["max_abs_node_D0"],
                "claim_bins": p["bias"]["claim_bins"], "killed_cells": p["bias"]["killed_cells"]},
       "noise": {k: p["noise"][k] for k in ("status", "ratio", "sd_test", "sd_ref")},
       "fa": {k: p["fa"][k] for k in ("status", "k2_test", "k2_ref", "exposure_test", "exposure_ref", "ratio_k2_ub", "ratio_go_line", "k3_test", "k3_ref",
                                      "implied_factor", "implied_factor_at_kill_threshold")},
       "fa_per_unit_test": p["fa"]["per_unit_test"], "implied_per_unit": p["fa"]["implied_per_unit"],
       "detection": {"status": p["detection"]["status"], "detail": {str(k): v for k, v in p["detection"]["detail"].items()}}}
units = p["units"]
pt = np.asarray(p["bias"]["node_point"], float) / D0
own["bias"]["node_point_D0"] = {u: {str(cfg["analysis"]["load_bins_pct"][j]): round(float(pt[i, j]), 4) for j in range(pt.shape[1]) if p["bias"]["claim_bins"][j]}
                                for i, u in enumerate(units)}
diffs = []
if own["verdict"] != x07["verdict"]: diffs.append("verdict")
for k in ("bias", "noise", "fa", "detection"):
    if own[k]["status"] != x07[k]["status"]: diffs.append(f"{k} status")
if not np.isclose(own["bias"]["max_abs_pooled_D0"], x07["bias"]["max_abs_pooled_D0"], rtol=1e-9): diffs.append("max_abs_pooled")
if not np.isclose(own["bias"]["max_abs_node_D0"], x07["bias"]["max_abs_node_D0"], rtol=1e-9): diffs.append("max_abs_node")
if own["fa_per_unit_test"] != x07["fa"]["per_unit_test"]: diffs.append("fa per_unit_test")
for u in units:
    if not np.isclose(own["implied_per_unit"][u], x07["fa"]["implied_per_unit"][u], rtol=1e-9): diffs.append(f"implied {u}")
for k in ("k2_test", "k2_ref", "exposure_test", "exposure_ref", "k3_test", "k3_ref"):
    if own["fa"][k] != x07["fa"][k]: diffs.append(f"fa {k}")
for k in ("ratio_k2_ub", "implied_factor", "implied_factor_at_kill_threshold"):
    if not np.isclose(own["fa"][k], x07["fa"][k], rtol=1e-9): diffs.append(f"fa {k}")
if not np.isclose(own["noise"]["ratio"], x07["noise"]["ratio"], rtol=1e-9): diffs.append("noise ratio")
for s in ("0.1", "0.25", "0.5"):
    a, b = own["detection"]["detail"][s], x07["detection"]["detail"][s]
    if a["n"] != b["n"] or not ((a["median_s"] == b["median_s"]) or (not np.isfinite(a["median_s"]) and b["median_s"] in (None, float("inf")))) or \
            not np.isclose(a["censored"], b["censored"]): diffs.append(f"detection {s}")
for u in units:
    for j, pc in own["bias"]["node_point_D0"][u].items():
        if not np.isclose(pc, x07["bias"]["node_point_D0"][u][j], atol=1e-4): diffs.append(f"node point {u} {j}")
print(f"[{time.time()-t0:.0f}s] judge_field(max_bin={mb}) vs x07 R5: differences {diffs}", flush=True)
print("own:", json.dumps({k: own[k] for k in ("verdict", "reasons", "coverage", "bias", "noise", "fa", "fa_per_unit_test", "implied_per_unit")}, default=str), flush=True)
print("own detection:", json.dumps(own["detection"], default=str), flush=True)
json.dump({"a10_exploratory_cpu_equals_reports": bool(eq1), "a10_compare": cmp1, "judge_field_vs_x07_R5_differences": diffs, "own": own,
           "seconds": time.time() - t0, "peak_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0},
          open(f"{OUT}/rv_e_registered.json", "w"), indent=1, default=str)
print(f"done in {time.time()-t0:.0f} s, peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.0f} MB")
```

### rv_h_alarms_sar.py

```python
"""Review check (EXPLORE-08, expectations 2a and 2b): F7-rel alarm starts (own reconstruction, rv_d) against the sar
samples (own parse): hourly variance-to-mean ratio and the await comparison (median in alarm samples vs the rest,
one-sided Mann-Whitney), every node. Device rows are aligned to the CPU sample times two ways: exact second (as the
exploration script did, which leaves a gap where the two blocks' stamps differ) and nearest within 90 s."""
import datetime as dt, glob, json, re, sys
import numpy as np, pandas as pd
from scipy import stats

SAR = "/home/kt/confirm-explore/hostdata/confirm-archive/final-hostdata"
OUT = sys.argv[1]
NODES = [f"d0{i}" for i in range(1, 7)]
D = json.load(open(f"{OUT}/rv_d_cusum.json"))
A = json.load(open(f"{OUT}/rv_a_sar.json"))
X08 = json.load(open("/home/kt/sigphi-experiment/killtest/results/confirm/explore/tables/x08_d01disk.json"))["sysstat"]


def parse(path):
    lines = open(path, errors="replace").read().splitlines()
    m = re.search(r"(\d{4}-\d{2}-\d{2})", lines[0])
    day0 = dt.datetime.strptime(m.group(1), "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()
    hdr, rows, last = None, [], -1.0
    for ln in lines[1:]:
        p = ln.split()
        if not p or p[0].startswith("Average") or "RESTART" in ln or not re.match(r"^\d\d:\d\d:\d\d$", p[0]):
            continue
        hh, mm, ss = (int(x) for x in p[0].split(":"))
        t = day0 + 3600 * hh + 60 * mm + ss
        if last > 0 and t < last - 3600:
            t += 86400.0
        try:
            float(p[-1]); is_data = True
        except ValueError:
            is_data = False
        if not is_data:
            hdr = p[1:]; continue
        last = max(last, t)
        if hdr is None:
            continue
        if hdr[0] == "CPU" and p[1] == "all" and "%usr" in hdr:
            rows.append({"t": t, "kind": "cpu", **{hdr[i]: float(p[i + 1]) for i in range(1, len(hdr))}})
        elif hdr[0] == "DEV" and "await" in hdr:
            rows.append({"t": t, "kind": "dev", "dev": p[1], **{hdr[i]: float(p[i + 1]) for i in range(1, len(hdr))}})
    return pd.DataFrame(rows)


def table(n, t_lo, t_hi, how):
    Dd = pd.concat([parse(f) for f in sorted(glob.glob(f"{SAR}/{n}/sysstat/sar*"))], ignore_index=True)
    cpu = Dd[Dd["kind"] == "cpu"].drop_duplicates("t").sort_values("t")
    dev = Dd[Dd["kind"] == "dev"].drop_duplicates(["t", "dev"]).sort_values("t")
    cpu = cpu[(cpu["t"] > t_lo) & (cpu["t"] <= t_hi + 600)]
    W = cpu[["t", "%usr", "%sys", "%iowait", "%steal"]].copy()
    for d in ("dm-0", "loop0", "vda"):
        x = dev[dev["dev"] == d][["t", "await", "%util", "tps"]].rename(columns={"await": f"{d}_await", "%util": f"{d}_util", "tps": f"{d}_tps"})
        if how == "exact":
            W = W.merge(x, on="t", how="left")
        else:
            W = pd.merge_asof(W.sort_values("t"), x.sort_values("t"), on="t", direction="nearest", tolerance=90.0)
    return W.set_index("t")


def compare(W, times):
    T = W.index.to_numpy(float)
    hit = np.zeros(len(T), bool)
    for a in times:
        hit |= (a > T - 600) & (a <= T)
    out = {"alarm_samples": int(hit.sum()), "cols": {}}
    for col in ("dm-0_await", "loop0_await", "vda_await", "dm-0_util", "dm-0_tps", "%iowait", "%steal", "%usr", "%sys"):
        x, y = W[col].to_numpy(float)[hit], W[col].to_numpy(float)[~hit]
        x, y = x[np.isfinite(x)], y[np.isfinite(y)]
        p = float(stats.mannwhitneyu(x, y, alternative="greater").pvalue) if len(x) and len(y) else None
        out["cols"][col] = {"n_alarm": int(len(x)), "n_other": int(len(y)), "median_alarm": float(np.median(x)) if len(x) else None,
                            "median_other": float(np.median(y)) if len(y) else None, "mw_p_greater": p}
    aw = out["cols"]["dm-0_await"]
    out["await_held"] = bool(aw["median_alarm"] is not None and aw["median_alarm"] > aw["median_other"] and aw["mw_p_greater"] is not None and aw["mw_p_greater"] < 0.05)
    return out


res = {}
for n in NODES:
    t_lo, t_hi = A["windows"][n][0], A["windows"][n][1]
    rec = {}
    for fid in ("F7", "D7") if n == "d01" else ("F7",):
        key = f"{fid}/{n}"
        times = np.asarray(D["alarms"].get(key, {}).get("t0", []), float)
        r = {"alarms": int(len(times))}
        for lab, origin in (("from_window_start", t_lo), ("clock_hours", np.floor(t_lo / 3600.0) * 3600.0)):
            nh = int(np.ceil((t_hi - origin) / 3600.0))
            h = np.floor((times - origin) / 3600.0).astype(int)
            c = np.bincount(h[(h >= 0) & (h < nh)], minlength=nh)
            r[f"vmr_{lab}"] = {"hours": nh, "alarms": int(c.sum()), "vmr": round(float(c.var() / c.mean()), 4) if c.mean() > 0 else None,
                               "max_per_hour": int(c.max()), "hours_with_alarm": int((c > 0).sum())}
        for how in ("exact", "nearest90s"):
            W = table(n, t_lo, t_hi, how)
            r[f"samples_{how}"] = int(len(W))
            r[f"dm0_await_missing_{how}"] = int(W["dm-0_await"].isna().sum())
            if len(times):
                r[f"compare_{how}"] = compare(W, times)
        rec[fid] = r
    res[n] = rec
    f7 = rec["F7"]
    x = X08[n]["F7"]
    print(n, "F7 alarms", f7["alarms"], "VMR window-start", f7["vmr_from_window_start"], "clock", f7["vmr_clock_hours"], "| x08 VMR", x["bunching"]["vmr"], flush=True)
    print("   missing dm-0 await: exact", f7["dm0_await_missing_exact"], "nearest", f7["dm0_await_missing_nearest90s"], "of", f7["samples_exact"], flush=True)
    for how in ("exact", "nearest90s"):
        if f"compare_{how}" in f7:
            c = f7[f"compare_{how}"]
            print(f"   {how}: alarm samples {c['alarm_samples']} dm-0 await", c["cols"]["dm-0_await"], "held", c["await_held"], flush=True)
    print("   x08: alarm samples", x["alarm_samples"], "dm-0 await", x["dm-0_await"], "held", x["await_held"], flush=True)
json.dump(res, open(f"{OUT}/rv_h_alarms_sar.json", "w"), indent=1)
print("done")
```

### rv_h2_alarms_sar_fixed.py

```python
"""Review check (EXPLORE-08, expectation 2b and the sysstat table), corrected parse: F7-rel (and d01's D7-rel) alarm
starts from the own CUSUM reconstruction (rv_d) against the sar samples with CPU and device blocks on their own record
times; medians in alarm samples vs the rest and one-sided Mann-Whitney, every node. Also: the other session's CSVs
(/home/kt/confirm-explore/x08_sar) are checked for the one-day shift of their device columns."""
import datetime as dt, glob, json, os, sys
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_sarlib import parse

SAR = "/home/kt/confirm-explore/hostdata/confirm-archive/final-hostdata"
IV = "/home/kt/sigphi-experiment/killtest/results/confirm/work/intervals"
X08CSV = "/home/kt/confirm-explore/x08_sar"
OUT = sys.argv[1]
NODES = [f"d0{i}" for i in range(1, 7)]
D = json.load(open(f"{OUT}/rv_d_cusum.json"))
X08 = json.load(open("/home/kt/sigphi-experiment/killtest/results/confirm/explore/tables/x08_d01disk.json"))["sysstat"]
COLS = ("dm-0_await", "loop0_await", "vda_await", "dm-0_util", "dm-0_tps", "%iowait", "%steal", "%usr", "%sys")


def table(n, t_lo, t_hi):
    Dd = pd.concat([parse(f) for f in sorted(glob.glob(f"{SAR}/{n}/sysstat/sar*"))], ignore_index=True)
    cpu = Dd[Dd["kind"] == "cpu"].drop_duplicates("t").sort_values("t")
    dev = Dd[Dd["kind"] == "dev"].drop_duplicates(["t", "dev"]).sort_values("t")
    cpu = cpu[(cpu["t"] > t_lo) & (cpu["t"] <= t_hi + 600)]
    W = cpu.set_index("t")[["%usr", "%sys", "%iowait", "%steal"]].copy()
    for d in ("dm-0", "loop0", "vda"):
        x = dev[dev["dev"] == d].set_index("t")
        W[f"{d}_await"] = x["await"]; W[f"{d}_util"] = x["%util"]; W[f"{d}_tps"] = x["tps"]
    return W.sort_index(), dev


def compare(W, times):
    T = W.index.to_numpy(float)
    hit = np.zeros(len(T), bool)
    for a in times:
        hit |= (a > T - 600) & (a <= T)
    out = {"alarm_samples": int(hit.sum()), "cols": {}}
    for col in COLS:
        x, y = W[col].to_numpy(float)[hit], W[col].to_numpy(float)[~hit]
        x, y = x[np.isfinite(x)], y[np.isfinite(y)]
        p = float(stats.mannwhitneyu(x, y, alternative="greater").pvalue) if len(x) and len(y) else None
        out["cols"][col] = {"n_alarm": int(len(x)), "n_other": int(len(y)), "median_alarm": round(float(np.median(x)), 4) if len(x) else None,
                            "median_other": round(float(np.median(y)), 4) if len(y) else None, "mw_p_greater": round(p, 6) if p is not None else None}
    aw = out["cols"]["dm-0_await"]
    out["await_held"] = bool(aw["median_alarm"] is not None and aw["median_alarm"] > aw["median_other"] and aw["mw_p_greater"] is not None and aw["mw_p_greater"] < 0.05)
    return out


res = {}
for n in NODES:
    d = pd.read_csv(f"{IV}/{n}.csv.gz", usecols=["t0", "t1", "day"])
    d = d[d["day"].isin([7, 8, 9, 10])]
    t_lo, t_hi = float(d["t0"].min()), float(d["t1"].max())
    W, dev = table(n, t_lo, t_hi)
    rec = {"samples": int(len(W)), "dm0_await_missing": int(W["dm-0_await"].isna().sum())}
    # the other session's CSV: its device columns against this parse at t and at t - 86400
    P = pd.read_csv(f"{X08CSV}/x08_sar_{n}.csv").set_index("t")
    dm = dev[dev["dev"] == "dm-0"].set_index("t")["await"]
    same = dm.reindex(P.index).to_numpy(); prev = dm.reindex(P.index - 86400.0).to_numpy(); theirs = P["dm-0_await"].to_numpy()
    ok_same = np.isfinite(theirs) & np.isfinite(same); ok_prev = np.isfinite(theirs) & np.isfinite(prev)
    rec["x08_csv_check"] = {"rows": int(len(P)), "device_nan_rows": int(np.isnan(theirs).sum()),
                            "rows_equal_to_own_parse_at_same_t": int((np.abs(theirs[ok_same] - same[ok_same]) < 1e-9).sum()), "comparable_same_t": int(ok_same.sum()),
                            "rows_equal_to_own_parse_at_t_minus_1day": int((np.abs(theirs[ok_prev] - prev[ok_prev]) < 1e-9).sum()), "comparable_t_minus_1day": int(ok_prev.sum()),
                            "cpu_usr_equal_at_same_t": int((np.abs(P["%usr"].to_numpy() - W["%usr"].reindex(P.index).to_numpy()) < 1e-9).sum())}
    for fid in ("F7", "D7") if n == "d01" else ("F7",):
        times = np.asarray(D["alarms"].get(f"{fid}/{n}", {}).get("t0", []), float)
        r = {"alarms": int(len(times))}
        if len(times):
            r["compare"] = compare(W, times)
        rec[fid] = r
    res[n] = rec
    print(n, "samples", rec["samples"], "missing dm-0 await", rec["dm0_await_missing"], "| x08 csv:", json.dumps(rec["x08_csv_check"]), flush=True)
    for fid in ("F7", "D7"):
        if fid in rec and "compare" in rec[fid]:
            c = rec[fid]["compare"]
            print(f"  {fid}: alarms {rec[fid]['alarms']} alarm samples {c['alarm_samples']} held {c['await_held']}", flush=True)
            for col in COLS:
                print(f"     {col:12s} own(corrected) {c['cols'][col]}  | x08 {X08[n][fid][col]}", flush=True)
json.dump(res, open(f"{OUT}/rv_h2_alarms_sar_fixed.json", "w"), indent=1)
print("done")
```

### rv_i_devclock.py

```python
"""Review check: which stamping of the sar device block is right? Correlate sar dm-0 await (10-min samples) with the
collector's own dm-0 ms per I/O aggregated over the same 10 minutes, at lags -1 day, 0, +1 day, for d01 and d05."""
import glob, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_sarlib import parse
SAR = "/home/kt/confirm-explore/hostdata/confirm-archive/final-hostdata"
IV = "/home/kt/sigphi-experiment/killtest/results/confirm/work/intervals"
out = {}
for n in ("d01", "d05"):
    d = pd.read_csv(f"{IV}/{n}.csv.gz", usecols=["t0", "t1", "day", "d_dm_reads", "d_dm_writes", "d_dm_rms", "d_dm_wms"])
    d = d[d["day"].between(6, 11)]
    Dd = pd.concat([parse(f) for f in sorted(glob.glob(f"{SAR}/{n}/sysstat/sar*"))], ignore_index=True)
    dm = Dd[(Dd["kind"] == "dev") & (Dd["dev"] == "dm-0")].drop_duplicates("t")
    t = d["t1"].to_numpy(float); ios = (d["d_dm_reads"] + d["d_dm_writes"]).to_numpy(float); ms = (d["d_dm_rms"] + d["d_dm_wms"]).to_numpy(float)
    lo, hi = d["t0"].min(), d["t1"].max()
    dm = dm[(dm["t"] > lo + 86400) & (dm["t"] <= hi - 86400)]
    T = dm["t"].to_numpy(float); aw = dm["await"].to_numpy(float)
    res = {}
    for lab, shift in (("sar stamped as parsed (own fix)", 0.0), ("sar device block one day later (their parser)", 86400.0), ("one day earlier", -86400.0)):
        v = []
        for TT in T:
            k = (t > TT - shift - 600) & (t <= TT - shift)
            v.append(ms[k].sum() / ios[k].sum() if ios[k].sum() > 0 else np.nan)
        v = np.asarray(v); ok = np.isfinite(v) & np.isfinite(aw)
        res[lab] = {"n": int(ok.sum()), "corr_sar_await_vs_collector_ms_per_io": round(float(np.corrcoef(v[ok], aw[ok])[0, 1]), 4),
                    "median_ratio_sar_over_collector": round(float(np.median(aw[ok] / v[ok])), 3)}
    out[n] = res
    print(n, json.dumps(res, indent=1), flush=True)
json.dump(out, open(sys.argv[1] + "/rv_i_devclock.json", "w"), indent=1)
```

### rv_j_fixcheck.py

```python
"""Check of the parser fix: x08_d01disk.parse_sar (fixed) on d01 and d05; dm-0 await against the collector's own
dm-0 ms per I/O over the same 10 minutes, at the stamped time and one day either side; CPU vs DEV block stamps."""
import glob, json, sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/kt/sigphi-experiment/killtest/results/confirm/explore")
import x08_d01disk as X8   # the fixed parser (x_common chdir's to killtest/)
SAR = "/home/kt/confirm-explore/hostdata/confirm-archive/final-hostdata"
IV = "/home/kt/sigphi-experiment/killtest/results/confirm/work/intervals"
out = {}
for n in ("d01", "d05"):
    cp, dv = [], []
    for f in sorted(glob.glob(f"{SAR}/{n}/sysstat/sar*")):
        a, b = X8.parse_sar(f); cp.append(a); dv.append(b)
    cpu = pd.concat(cp, ignore_index=True).drop_duplicates("t"); dev = pd.concat(dv, ignore_index=True).drop_duplicates(["t", "dev"])
    dm = dev[dev["dev"] == "dm-0"]
    d = pd.read_csv(f"{IV}/{n}.csv.gz", usecols=["t0", "t1", "day", "d_dm_reads", "d_dm_writes", "d_dm_rms", "d_dm_wms"])
    d = d[d["day"].between(6, 11)]
    t = d["t1"].to_numpy(float); ios = (d["d_dm_reads"] + d["d_dm_writes"]).to_numpy(float); ms = (d["d_dm_rms"] + d["d_dm_wms"]).to_numpy(float)
    lo, hi = d["t0"].min(), d["t1"].max()
    dm = dm[(dm["t"] > lo + 86400) & (dm["t"] <= hi - 86400)]
    T = dm["t"].to_numpy(float); aw = dm["await"].to_numpy(float)
    res = {"cpu_stamps_with_dm0_at_same_second": int(np.isin(cpu["t"].to_numpy(), dev[dev["dev"] == "dm-0"]["t"].to_numpy()).sum()), "cpu_samples": int(len(cpu))}
    for lab, shift in (("as stamped", 0.0), ("+1 day", 86400.0), ("-1 day", -86400.0)):
        v = np.array([ms[(t > TT - shift - 600) & (t <= TT - shift)].sum() / max(ios[(t > TT - shift - 600) & (t <= TT - shift)].sum(), 1e-9) for TT in T])
        ok = np.isfinite(v) & (v > 0)
        res[lab] = {"n": int(ok.sum()), "corr": round(float(np.corrcoef(v[ok], aw[ok])[0, 1]), 4), "median_ratio": round(float(np.median(aw[ok] / v[ok])), 3)}
    out[n] = res
    print(n, json.dumps(res), flush=True)
json.dump(out, open(sys.argv[1] + "/rv_j_fixcheck.json", "w"), indent=1)
```

### rv_m_mref.py

```python
"""Review addendum (EXPLORE-09): the refault candidate MREF's healthy checks on days 7-10, recomputed from the interval
tables with the review's own code: the field (file refaults per request, x = x_req), the segment keys, the count curve
(binned rates of width 0.1 in ln x, at least 6 intervals a bin, weighted PAVA towards the Spearman direction, 10 %
range margin, NB size by moments), the expected counts, the count-CUSUM increments (NB log-likelihood ratio at r0 = 3,
mu floored at 0.1), paths and excursions, the bootstrap of the observed/expected ratio (1,000 reps over training and
test segments, the same seed as the exploration), the conditional-binomial ratio bound and the judges' rules. The one
borrowed frozen routine is the Brook-Evans chain ARL (ktlib.analysis.cusum.arl_count), used for the threshold, the cost
multipliers, the ratio go line and the implied rate; the threshold is cross-checked by Monte Carlo. Every number is
compared with tables/x09_MREF.json."""
import hashlib, json, math, os, resource, sys, time
import numpy as np, pandas as pd, yaml
from scipy import stats
from scipy.stats import spearmanr
sys.path.insert(0, "/home/kt/sigphi-experiment/killtest")
from ktlib.analysis.cusum import arl_count  # noqa: E402   the borrowed chain
import functools  # noqa: E402
from ktlib.analysis import cusum as _K  # noqa: E402
_K._count_table_cached = functools.lru_cache(maxsize=64)(_K._count_table)   # the bounded count-table cache (EXPLORE-05's rule):
# the library's default keeps 4,096 tables of up to 30 MB each and runs into the 10 GB cap during the go-ratio bisection

KT = "/home/kt/sigphi-experiment/killtest"
OUT = sys.argv[1]
T0 = time.time()
cfg = yaml.safe_load(open(f"{KT}/config/confirm.yaml"))
A = cfg["analysis"]
NODES = list(cfg["arms"]["dedicated"]["nodes"])
CD, RD, FD, TEST = list(cfg["days"]["curve"]), int(cfg["days"]["reference"]), list(cfg["days"]["final_training"]), list(cfg["days"]["test"])
PCT = list(A["load_bins_pct"]); NBIN = len(PCT)
WIDTH, MIN_N, MARGIN = float(A["bin_width_lnx"]), int(A["min_intervals_per_curve_bin"]), math.log(1.0 + float(A["range_margin_frac"]))
SEG, SKIP = int(A["segment_intervals"]), int(round(float(cfg["schedule"]["transient_s"]) / 10.0))
R0, MU_MIN = float(A["count_design_ratio"]), float(A["count_llr_min_mu"])
TARGET = (7 * 24 * 3600 // int(cfg["interval_s"])) * float(A["n_cusums_per_pair"]) / float(A["target_fa_per_pair_week"])
ALLOW, CI, REPS, MIN_REQ = float(A["threshold_allowance"]), float(A["bias"]["ci"]), int(A["bootstrap_reps"]), int(A["min_req_per_interval"])
LN10 = math.log(10.0)
X09 = json.load(open(f"{KT}/results/confirm/explore/tables/x09_MREF.json"))
print(f"target ARL {TARGET:.0f} intervals; days curve {CD} ref {RD} final {FD} test {TEST}", flush=True)

# ------------------------------------------------------------------ the frame
COLS = ["node", "g", "day", "seq", "step_start", "bin", "usable", "fa_set", "ok", "hot", "req", "x_req", "d_vm_workingset_refault_file"]
F = {}
for n in NODES:
    d = pd.read_csv(f"{KT}/results/confirm/work/intervals/{n}.csv.gz", usecols=COLS, low_memory=False)
    d = d[d["day"].between(min(CD + FD), max(TEST))].copy()
    for c in ("usable", "fa_set", "ok", "hot"):
        d[c] = d[c].astype(str).str.lower().isin(["true", "1", "1.0"])
    d["usable"] = d["usable"] & ~d["hot"]                      # A7: hotspot coordinator intervals out
    d["bin"] = pd.to_numeric(d["bin"], errors="coerce").fillna(-1).astype(int)
    n_ = d["d_vm_workingset_refault_file"].astype(float); w = d["req"].astype(float); x = d["x_req"].astype(float)
    ok = d["ok"] & (d["req"] >= MIN_REQ)
    valid = ok & np.isfinite(n_) & (n_ >= 0) & np.isfinite(w) & (w > 0) & (x > 0) & np.isfinite(x)
    d["n"] = n_.where(valid); d["w"] = w.where(valid); d["lnx"] = np.log(x.where(valid)); d["valid"] = valid
    g0 = np.round(pd.to_numeric(d["step_start"], errors="coerce") / 10.0) + SKIP
    chunk = np.floor((d["g"] - g0) / float(SEG))
    day, seq = pd.to_numeric(d["day"], errors="coerce"), pd.to_numeric(d["seq"], errors="coerce")
    okk = (day >= 0) & (seq >= 0) & np.isfinite(chunk) & (chunk >= 0)
    d["segkey"] = (day.fillna(-1) * 1_000_000 + seq.fillna(-1) * 1_000 + chunk.fillna(-1)).where(okk, -1).astype("int64")
    F[n] = d.sort_values("g").reset_index(drop=True)
print("frames loaded", {n: len(F[n]) for n in NODES}, f"{time.time()-T0:.0f}s", flush=True)


# ------------------------------------------------------------------ count curve (own implementation)
def pava(y, w, increasing=True):
    y = np.asarray(y, float); w = np.asarray(w, float)
    if not increasing:
        return -pava(-y, w, True)
    vals, wts, cnt = [], [], []
    for yi, wi in zip(y, w):
        vals.append(yi); wts.append(wi); cnt.append(1)
        while len(vals) > 1 and vals[-2] > vals[-1]:
            v2, w2, c2 = vals.pop(), wts.pop(), cnt.pop(); v1, w1, c1 = vals.pop(), wts.pop(), cnt.pop()
            ww = w1 + w2
            vals.append((v1 * w1 + v2 * w2) / ww if ww > 0 else 0.5 * (v1 + v2)); wts.append(ww); cnt.append(c1 + c2)
    return np.repeat(vals, cnt)


class Curve:
    def __init__(self, centers, values, lo, hi, floor, size):
        self.c, self.v, self.lo, self.hi, self.floor, self.size = np.asarray(centers, float), np.asarray(values, float), lo, hi, floor, size
    ok = property(lambda s: len(s.c) >= 1)

    def predict(self, lnx):
        lnx = np.asarray(lnx, float)
        base = np.interp(lnx, self.c, self.v) if len(self.c) > 1 else np.full(lnx.shape, self.v[0])
        out = np.maximum(base, self.floor)
        return np.where(np.isfinite(lnx) & (lnx >= self.lo) & (lnx <= self.hi), out, np.nan)


class CountFit:
    def __init__(self, lnx, n, w, floor):
        lnx, n, w = (np.asarray(a, float) for a in (lnx, n, w))
        m = np.isfinite(lnx) & np.isfinite(n) & np.isfinite(w) & (w > 0) & (n >= 0)
        self.mask, self.lnx, self.n, self.w, self.floor = m, lnx[m], n[m], w[m], floor
        self.N = len(self.n); self.size = float("inf"); self.increasing = True; self.point = None
        if self.N < MIN_N:
            return
        self.fb = np.floor(self.lnx / WIDTH).astype(np.int64)
        self.ub, self.inv = np.unique(self.fb, return_inverse=True)
        c, r, se, sw = self._rates(np.ones(self.N))
        if len(c) == 0:
            return
        self.increasing = True if len(c) < 2 else (bool(r[-1] >= r[0]) if len(c) < 3 else
                                                   (bool(spearmanr(c, r).statistic >= 0) if np.isfinite(spearmanr(c, r).statistic) else True))
        cur = self.fit(None)
        mu = np.maximum(np.interp(self.lnx, cur.c, cur.v) if len(cur.c) > 1 else np.full(self.N, cur.v[0]), self.floor) * self.w
        den = float(np.sum(mu * mu))
        inv = float(np.sum((self.n - mu) ** 2 - self.n) / den) if den > 0 else 0.0
        self.size = 1.0 / inv if inv > 1e-9 else float("inf")
        cur.size = self.size
        self.point = cur

    def _rates(self, wt):
        nb = len(self.ub)
        sw = np.bincount(self.inv, weights=wt, minlength=nb); sn = np.bincount(self.inv, weights=wt * self.n, minlength=nb)
        se = np.bincount(self.inv, weights=wt * self.w, minlength=nb); sx = np.bincount(self.inv, weights=wt * self.lnx, minlength=nb)
        keep = (sw >= MIN_N) & (se > 0)
        with np.errstate(invalid="ignore", divide="ignore"):
            return (sx / sw)[keep], (sn / se)[keep], se[keep], sw[keep]

    def fit(self, wt):
        if self.N < MIN_N:
            return None
        wt = np.ones(self.N) if wt is None else (np.asarray(wt, float)[self.mask] if len(wt) != self.N else np.asarray(wt, float))
        c, r, se, sw = self._rates(wt)
        if len(c) == 0:
            return None
        r = np.maximum(pava(r, se, self.increasing), self.floor)
        return Curve(c, r, float(c.min() - MARGIN), float(c.max() + MARGIN), self.floor, self.size)


# ------------------------------------------------------------------ PartSet-like bookkeeping (own)
class Part:
    def __init__(self, train_days, test_days, floor):
        allF = pd.concat(F.values(), ignore_index=True)
        tr_all = allF["day"].isin(train_days) & allF["usable"] & allF["valid"]
        te_all = allF["day"].isin(test_days) & allF["fa_set"]
        self.tr_segs = np.unique(allF.loc[tr_all & (allF["segkey"] >= 0), "segkey"].to_numpy())
        self.te_segs = np.unique(allF.loc[te_all & allF["usable"] & (allF["segkey"] >= 0), "segkey"].to_numpy())
        self.units = {}
        for n in NODES:
            d = F[n]
            tr = d[d["day"].isin(train_days) & d["usable"] & d["valid"]]
            te = d[d["day"].isin(test_days) & d["fa_set"]].sort_values("g")
            fit = CountFit(tr["lnx"], tr["n"], tr["w"], floor)
            trs = np.searchsorted(self.tr_segs, tr["segkey"].to_numpy())
            trs = np.where((tr["segkey"].to_numpy() >= 0) & (trs < len(self.tr_segs)), trs, -1)
            tes = np.searchsorted(self.te_segs, te["segkey"].to_numpy())
            okte = (te["segkey"].to_numpy() >= 0) & (tes < len(self.te_segs)) & te["usable"].to_numpy()
            if len(self.te_segs):
                okte &= self.te_segs[np.clip(tes, 0, len(self.te_segs) - 1)] == te["segkey"].to_numpy()
            self.units[n] = dict(fit=fit, tr_seg=trs, g=te["g"].to_numpy(float), day=te["day"].to_numpy(int), bin=te["bin"].to_numpy(int),
                                 usable=te["usable"].to_numpy(bool), valid=te["valid"].to_numpy(bool), lnx=te["lnx"].to_numpy(float),
                                 n=te["n"].to_numpy(float), w=te["w"].to_numpy(float), te_seg=np.where(okte, tes, -1))
        self.point = {n: self.units[n]["fit"].point for n in NODES}

    def curves(self, wseg):
        if wseg is None:
            return self.point
        out = {}
        for n, U in self.units.items():
            w = np.where(U["tr_seg"] >= 0, wseg[np.clip(U["tr_seg"], 0, len(wseg) - 1)], 0.0)
            out[n] = U["fit"].fit(w)
        return out

    def mu(self, curves):
        return {n: (np.where(U["valid"], curves[n].predict(U["lnx"]) * U["w"], np.nan) if curves[n] is not None else np.full(len(U["g"]), np.nan))
                for n, U in self.units.items()}


# ------------------------------------------------------------------ count CUSUM (own)
def llr_coef(mu, size):
    """A, B of the NB (or Poisson) log-likelihood ratio for rate ratio R0: ell = A n + B."""
    mu = np.asarray(mu, float); mu1 = R0 * mu
    if not np.isfinite(size):
        return np.full_like(mu, math.log(R0)), -mu * (R0 - 1.0)
    return np.log(mu1 * (size + mu) / (mu * (size + mu1))), size * np.log((size + mu) / (size + mu1))


def increments(n, mu, ok, size):
    mu0 = np.maximum(np.asarray(mu, float), max(1e-9, MU_MIN))
    ok = np.asarray(ok, bool) & np.isfinite(n) & np.isfinite(mu0)
    Acoef, Bcoef = llr_coef(mu0, size)
    ell = Acoef * np.asarray(n, float) + Bcoef
    return np.where(ok & np.isfinite(ell), ell, np.nan)


def cusum_path(ell):
    out = np.empty(len(ell)); g = 0.0
    for i, x in enumerate(ell.tolist()):
        if x == x:
            g = max(0.0, g + x)
        out[i] = g
    return out


def excursions(phi, k):
    hits, armed = [], True
    for i, p in enumerate(phi.tolist()):
        if armed and p >= k:
            hits.append(i); armed = False
        elif not armed and p < k - 1.0:
            armed = True
    return len(hits)


class Model:
    """mu0 per bin (median expected count), bin weights, NB size; rate(h, ratio) = sum_b w_b / ARL_b (the chain)."""
    def __init__(self, mu, bins, ok, size):
        ok = ok & np.isfinite(mu) & (bins >= 0)
        self.mu0 = {int(b): float(np.median(mu[ok & (bins == b)])) for b in np.unique(bins[ok])}
        bb = bins[ok]; u, c = np.unique(bb, return_counts=True)
        self.weights = {int(x): float(k) / float(len(bb)) for x, k in zip(u, c)}
        self.size = size; self.h0 = float("nan"); self.h = float("nan")

    def rate(self, h, ratio=1.0):
        tot, acc, memo = 0.0, 0.0, {}
        for b, w in self.weights.items():
            if w <= 0 or b not in self.mu0:
                continue
            key = f"{self.mu0[b]:.3g}"
            if key not in memo:
                a = arl_count(h, float(key), R0, self.size, ratio, 400, MU_MIN)
                memo[key] = 0.0 if not np.isfinite(a) else 1.0 / a
            acc += w * memo[key]; tot += w
        return acc / tot if tot > 0 else 0.0


def solve_threshold(rate_fn, target, lo=0.25, h_max=200.0, tol=2e-3):
    goal = -math.log(target)
    f = lambda h: (-math.inf if rate_fn(h) <= 0 else math.log(rate_fn(h)) - goal)
    a = lo
    if f(a) <= 0:
        return lo
    b = a * 1.5
    while f(b) > 0:
        a = b; b *= 1.5
        if b > h_max:
            return float("inf")
    while b - a > tol * max(1.0, a):
        m = 0.5 * (a + b)
        if f(m) > 0:
            a = m
        else:
            b = m
    return float(b)


def count_go_ratio(m):
    """The misfit ratio whose cost at h0 reaches the go line (bisection as the frozen code does)."""
    line = float(A["counts"]["go_mult_max"])
    if not np.isfinite(m.h0):
        return float("nan")
    cost = lambda r: m.rate(m.h0, r) * TARGET
    if not np.isfinite(cost(1.0)):
        return float("nan")
    lo, hi = 1.0, 1.5
    while cost(hi) < line and hi < 64:
        lo, hi = hi, hi * 1.5
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        if cost(mid) < line:
            lo = mid
        else:
            hi = mid
    return lo


def ratio_upper(x_test, t_test, x_ref, t_ref, conf):
    n = x_test + x_ref
    pu = 1.0 if x_test >= n else stats.beta.ppf(conf, x_test + 1, max(n - x_test, 1e-12))
    return float("inf") if pu >= 1.0 else pu / (1.0 - pu) * (t_ref / t_test)


# ================================================================== freeze (curve days -> day-6 thresholds -> refit)
allF = pd.concat(F.values(), ignore_index=True)
k = allF["day"].isin(FD) & allF["valid"] & allF["usable"]
per = allF[k].groupby(["node", "day"])["w"].sum()
floor = (1.0 / float(per.median()) if per.median() > 0 else 0.0) * float(A["count_floor_per_node_day"])
ps23 = Part(CD, [RD], floor)
E3 = ps23.mu(ps23.point)
models, ref_exc = {}, {}
for n, U in ps23.units.items():
    if ps23.point[n] is None:
        continue
    ok = np.isfinite(E3[n]) & (U["bin"] >= 0)
    m = Model(E3[n], U["bin"], ok, ps23.point[n].size)
    m.h0 = solve_threshold(lambda h: m.rate(h), TARGET)
    m.h = m.h0 * (1.0 + ALLOW)
    models[n] = m
    ell = increments(U["n"], E3[n], ok, m.size)
    phi = cusum_path(ell) / LN10
    ref_exc[n] = {"exposure": int(np.isfinite(ell).sum()), "k2": excursions(phi, 2.0), "k3": excursions(phi, 3.0), "frozen_alarms": excursions(phi, m.h / LN10)}
    print(f"freeze {n}: size {m.size:.4g} h0 {m.h0:.6f} h {m.h:.6f} | x09 h0 {X09['frozen']['units'][n]['h0']:.6f} h {X09['frozen']['units'][n]['h']:.6f} "
          f"| ref {ref_exc[n]} | x09 {X09['frozen']['ref']['excursions'][n]}", flush=True)
be = []
for n, m in models.items():
    r1 = m.rate(2.0 * LN10, 1.0); rg = count_go_ratio(m)
    rr = m.rate(2.0 * LN10, rg) if np.isfinite(rg) else float("nan")
    be.append(rr / r1 if r1 > 0 else float("nan"))
r_be = float(np.nanmedian(be)) if be else float("nan")
ratio_go_line = max(float(A["fa_check"]["ratio_ub_max"]), r_be) if np.isfinite(r_be) else float(A["fa_check"]["ratio_ub_max"])
psF = Part(FD, [], floor)
frozen = {n: psF.point[n] for n in NODES}
print(f"floor {floor:.6g} (x09 {X09['frozen']['floor_rate']:.6g}); ratio go line {ratio_go_line:.6f} (x09 {X09['frozen']['ref']['ratio_go_line']:.6f}); {time.time()-T0:.0f}s", flush=True)

# ================================================================== judge on days 7-10
ps = Part(FD, TEST, floor)
ps.point = frozen
E0 = ps.mu(frozen)


def ratio(E, wte):
    num = den = 0.0; per = {}
    for n, U in ps.units.items():
        mu = E[n]
        m = U["usable"] & np.isfinite(mu) & np.isfinite(U["n"]) & (U["te_seg"] >= 0)
        wt = np.ones(len(mu)) if wte is None else wte[np.clip(U["te_seg"], 0, max(len(wte) - 1, 0))]
        a_, b_ = float(np.sum(wt[m] * U["n"][m])), float(np.sum(wt[m] * mu[m]))
        num += a_; den += b_; per[n] = (a_, b_)
    return (num / den if den > 0 else float("nan")), per


r0_, per = ratio(E0, None)
seed = int(A["detection"]["seed"]) + int(hashlib.md5("explore09/dedicated/MREF".encode()).hexdigest()[:6], 16)
rng = np.random.default_rng(seed)
ntr, nte = len(ps.tr_segs), len(ps.te_segs)
reps = np.full(REPS, np.nan)
for r in range(REPS):
    wtr = rng.multinomial(ntr, np.full(ntr, 1.0 / ntr)).astype(float)
    wte = rng.multinomial(nte, np.full(nte, 1.0 / nte)).astype(float)
    reps[r] = ratio(ps.mu(ps.curves(wtr)), wte)[0]
    if r % 250 == 0:
        print(f"  bootstrap rep {r} {time.time()-T0:.0f}s", flush=True)
num = den = 0.0
by_bin = {}
for n, U in ps.units.items():
    base = U["usable"] & (U["bin"] >= 0); ev = base & np.isfinite(E0[n])
    num += ev.sum(); den += base.sum()
    mm = base & np.isfinite(E0[n]) & np.isfinite(U["n"])
    for b in np.unique(U["bin"][mm]):
        kk = mm & (U["bin"] == b); o, e = by_bin.get(int(b), (0.0, 0.0))
        by_bin[int(b)] = (o + float(U["n"][kk].sum()), e + float(E0[n][kk].sum()))
coverage = float(num / den)
fin = reps[np.isfinite(reps)]
hi, lo = float(np.quantile(fin, CI)), float(np.quantile(fin, 1 - CI))
mult_hi = float(np.median([m.rate(m.h0, hi) * TARGET for m in models.values()]))
mult_lo = float(np.median([m.rate(m.h0, lo) * TARGET for m in models.values()]))
counts_status = "kill" if mult_lo >= float(A["counts"]["kill_mult_min"]) else ("go" if mult_hi <= float(A["counts"]["go_mult_max"]) else "between")
# excursions on the test path, implied rates
exc, impl, impl_k, wts, rates, rates_k = {}, {}, {}, [], [], []
for n, U in ps.units.items():
    m = models[n]
    ok = np.isfinite(E0[n]) & (U["bin"] >= 0)
    ell = increments(U["n"], E0[n], ok, m.size)
    phi = cusum_path(ell) / LN10
    exc[n] = {"exposure": int(np.isfinite(ell).sum()), "k2": excursions(phi, 2.0), "k3": excursions(phi, 3.0), "frozen_alarms": excursions(phi, m.h / LN10)}
    r_go = m.rate(m.h, hi); r_kill = m.rate(m.h * float(A["fa_check"]["kill_threshold_factor"]), lo)
    impl[n] = r_go * TARGET; impl_k[n] = r_kill * TARGET
    rates.append(r_go); rates_k.append(r_kill); wts.append(max(int(np.isfinite(E0[n]).sum()), 1))
implied = float(np.average(rates, weights=wts)) * TARGET
implied_kill = float(np.average(rates_k, weights=wts)) * TARGET
x4, t4 = sum(v["k2"] for v in exc.values()), sum(v["exposure"] for v in exc.values())
x3, t3 = sum(v["k2"] for v in ref_exc.values()), sum(v["exposure"] for v in ref_exc.values())
ub = ratio_upper(x4, t4, x3, t3, CI)
pt = (x4 / t4) / (x3 / t3)
sparse = x3 < int(A["fa_check"]["min_ref_excursions"])
go_ratio = True if sparse else ub <= ratio_go_line
go_impl = implied <= float(A["fa_check"]["implied_max_factor"])
fa_status = "kill" if implied_kill > 1.0 else ("go" if (go_ratio and go_impl) else "between")
st = [counts_status, fa_status]
status = "kill" if "kill" in st else ("go" if all(s == "go" for s in st) else "between")
verdict = "kill" if status == "kill" else ("go" if status == "go" and coverage >= float(A["coverage"]["conditional_below"]) else "conditional")

# ================================================================== Monte Carlo cross-check of the chain (thresholds)
mc = {}
rng2 = np.random.default_rng(20261028)
for n, m in models.items():
    bins = np.array(sorted(m.weights)); w = np.array([m.weights[b] for b in bins]); mu = np.array([m.mu0[b] for b in bins])
    Ac, Bc = llr_coef(np.maximum(mu, MU_MIN), m.size)
    res = {}
    for lab, ratio_, h, L, N in (("rate_at_h0_x_target", 1.0, m.h0, 1500, 20000), ("cost_at_h0_ratio_hi_x_target", hi, m.h0, 1500, 20000),
                                 ("implied_at_h_ratio_hi_x_target", hi, m.h, 2500, 20000)):
        bidx = rng2.choice(len(bins), size=N, p=w)
        mean = ratio_ * mu[bidx]
        g = np.zeros(N); alarms = 0
        for _ in range(L):
            if np.isfinite(m.size):
                nn = rng2.negative_binomial(m.size, m.size / (m.size + mean))
            else:
                nn = rng2.poisson(mean)
            g = np.maximum(0.0, g + Ac[bidx] * nn + Bc[bidx])
            hit = g >= h
            alarms += int(hit.sum()); g[hit] = 0.0
        res[lab] = {"alarms": alarms, "steps": N * L, "estimate": alarms / (N * L) * TARGET}
    mc[n] = res
    print(f"MC {n}: {json.dumps({k: round(v['estimate'], 3) for k, v in res.items()})} (chain: rate(h0)xT {m.rate(m.h0)*TARGET:.3f}, cost(hi) {m.rate(m.h0, hi)*TARGET:.3f}, implied {impl[n]:.3f}) {time.time()-T0:.0f}s", flush=True)

# ================================================================== compare with x09_MREF.json
H = X09["healthy"]
cmp = {
    "verdict": (verdict, H["verdict"]), "coverage": (coverage, H["coverage"]), "floor_rate": (floor, X09["frozen"]["floor_rate"]),
    "ratio_go_line": (ratio_go_line, X09["frozen"]["ref"]["ratio_go_line"]),
    "h0": ({n: models[n].h0 for n in NODES}, {n: X09["frozen"]["units"][n]["h0"] for n in NODES}),
    "h": ({n: models[n].h for n in NODES}, {n: X09["frozen"]["units"][n]["h"] for n in NODES}),
    "ref_excursions": (ref_exc, X09["frozen"]["ref"]["excursions"]),
    "counts": ({"status": counts_status, "ratio": r0_, "lo": lo, "hi": hi, "mult_hi": mult_hi, "mult_lo": mult_lo,
                "per_unit": {n: (a_ / b_ if b_ > 0 else None) for n, (a_, b_) in per.items()}},
               {k: H["counts"][k] for k in ("status", "ratio", "lo", "hi", "mult_hi", "mult_lo", "per_unit")}),
    "by_bin_obs_exp": ({PCT[b]: (o / e if e else None) for b, (o, e) in sorted(by_bin.items())}, H["counts"]["by_bin_obs_exp"]),
    "fa": ({"status": fa_status, "k2_test": x4, "k2_ref": x3, "exposure_test": t4, "exposure_ref": t3, "ratio_k2": pt, "ratio_k2_ub": ub,
            "k3_test": sum(v["k3"] for v in exc.values()), "k3_ref": sum(v["k3"] for v in ref_exc.values()), "implied_factor": implied,
            "implied_factor_at_kill_threshold": implied_kill},
           {k: H["fa"][k] for k in ("status", "k2_test", "k2_ref", "exposure_test", "exposure_ref", "ratio_k2", "ratio_k2_ub", "k3_test", "k3_ref",
                                     "implied_factor", "implied_factor_at_kill_threshold")}),
    "per_unit_test": (exc, H["fa"]["per_unit_test"]), "implied_per_unit": (impl, H["fa"]["implied_per_unit"]),
}


def close(a, b, rtol=1e-6):
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(close(a[k], b[k], rtol) for k in a)
    if isinstance(a, (int, float, np.floating, np.integer)) and isinstance(b, (int, float, np.floating, np.integer)):
        return bool(np.isclose(float(a), float(b), rtol=rtol, atol=1e-12))
    return a == b


summary = {k: close(v[0], v[1]) for k, v in cmp.items()}
out = {"compare_own_vs_x09": {k: {"own": v[0], "x09": v[1], "equal_rtol_1e-6": summary[k]} for k, v in cmp.items()}, "monte_carlo": mc,
       "seconds": time.time() - T0, "peak_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0}
json.dump(out, open(f"{OUT}/rv_m_mref.json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
print("EQUAL:", json.dumps(summary), flush=True)
print("own:", json.dumps({k: v[0] for k, v in cmp.items() if k not in ("per_unit_test", "implied_per_unit", "ref_excursions", "by_bin_obs_exp")}, default=str), flush=True)
print(f"done in {time.time()-T0:.0f} s, peak {out['peak_mb']:.0f} MB")
```
