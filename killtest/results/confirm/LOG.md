# Confirmatory test (amendment A10): implementation and run log

Every analysis or check run of the A10 implementation, in order, including ones that fail. Rules:
`killtest/CLAUDE_CONFIRM.md`. Plan: `IMPLEMENT_A10.md`. Times are UTC.

---

## 2026-10-12: WP0, guardrails and baseline

- `killtest-final` tagged at `8891204`, at the user's go. `CLAUDE_CONFIRM.md` was activated (`486d5df`), and
  A10's "Clarifications, 12 October 2026" were committed (`7b54760`).
- **Reproduction harness:** `tools/reproduce_killtest.py` (R0–R5, IMPLEMENT_A10.md §2). It works on a copy of
  `results/killtest/work/` in the scratchpad and writes `repro/<label>.json` as each check finishes.
- `tools/backup.sh` (repository `killtest/tools/`) also copies `infra/terraform-confirm/terraform.tfstate`, once
  that profile exists.
- **Run R-WP0-baseline:** R0–R4 on unchanged frozen code (`ktlib/`, `bin/`, `node/` and `config/` identical to
  `killtest-final`). It proves the harness: a pass shows that the comparison and exclusions are right. A failure
  here would be a harness defect, not a reproduction failure.

### Run R-WP0-baseline, first attempt (09:07–09:22): harness defects found; numbers reproduce

Results file: `repro/wp0-baseline.json` (kept, overwritten by the rerun under a new label below).
- **Passed:** R0 (config hash equal), R1 (61 tests passed, 341 s) and R2 (freeze rebuild: 0 differences,
  230 s).
- **R3 and R4 flagged differences, with 0 numeric differences:** 15 in the verdict, 59 + 1 in faults and final.
  Every one was a harness defect:
  - `inf` vs `None`: the harness's round-trip skipped `stages._clean`, which writes non-finite numbers as `null`.
  - `ingest_log`, 4 vs 3: the copy's ingest record includes day 8, which was ingested after the verdict.
  - `previous_runs`: `write_stage`'s re-run counter.
- **Fixed:** the round-trip now uses `_clean`, as `write_json` does, and `ingest_log` and `previous_runs` are added
  to the excluded provenance keys. Rerun as `wp0-baseline-2`.

### Run R-WP0-baseline-2: ALL PASS

Results file: `repro/wp0-baseline-2.json`. Frozen code identical to `killtest-final`.

| Check | Result |
| --- | --- |
| R0 | config hash `8210925b…` = frozen |
| R1 | 61 passed (344 s) |
| R2 | freeze rebuild: 0 differences, meta 0 (228 s) |
| R3 | verdict days 4–7: 0 differences, 0 numeric (317 s) |
| R4 | faults day 8 and final: 0 and 0 differences (16 s) |

- **The harness is proven on unchanged code.** About 16 minutes for R0–R4; R1 and R2 take most of it.
- **Excluded keys:** `time`, `git`, `issues`, `deviation`, `ingest_log` and `previous_runs`. For the model, every
  meta key except `config_sha256`, `x100`, `target_arl` and `delta0`.
- **R5 (re-ingest)** is written but not yet exercised. It is first needed in WP7, if ingest changes; it will be
  proven on unchanged ingest code first.

WP0 done.

## 2026-10-12: WP1, the centring fix and its acceptance check

### Harness: exactly two ignored keys, every other key compared or checked by rule (the user's instruction)

- **Correction to the WP0 report.** It said the harness skipped the ingest record and the re-run counter. It
  actually skipped six stage keys (`time`, `git`, `issues`, `deviation`, `ingest_log`, `previous_runs`) and every
  model `meta` key except four. The WP0 entry above lists them correctly; the summary given to the user did not.
- **Now:** `IGNORED = ("ingest_log", "previous_runs")`, written into each result file (`ignored_keys`) and per check
  (`ignored`). Every other key anywhere is compared exactly; a key present on one side only is a difference.
- **Keys that differ by construction are checked, not skipped** (`provenance_rules`; each rule and its pass are
  written per check):

  | Key | Where | Rule |
  | --- | --- | --- |
  | `time`, `frozen_at` | stages, model meta | a number within this harness run |
  | `git` | verdict, model meta | `== stages.git_state()` now |
  | `deviation` | verdict, faults | `==` the harness's declared deviation string |
  | `issues` | verdict, faults | `[]` if the code hash equals the frozen one, else exactly `["analysis code changed since the freeze"]`; so a config, model-hash or load-bin-scale issue fails |
  | `code_sha256`, `files` | model meta | `== stages.code_hash()` now |
  | `forced` | model meta | `True` (the harness re-freezes with force) |
  | `breach` | model meta | `== stages._sealed_breach(copy)` (the copy holds days 4–8) |
  | `days_seen` | model meta | `== stages.ingested_days(copy)`, containing the reference's days |

- **Proven on unchanged frozen code:** run `wp1-harness-strict` at `07ac052`, `ktlib/`, `bin/`, `node/`, `config/`
  clean. ALL PASS: R0 equal; R1 61 passed (406 s); R2 0 differences, every meta rule passes (247 s); R3 0
  differences, rules pass (334 s); R4 0 and 0 (17 s). File: `repro/wp1-harness-strict.json`.

### Code change: `analysis.centring` (default `solve`)

- `ktlib/analysis/curves.py`: `_centre_offsets(..., mode="solve", ridge=None)`.
  - `solve` is the kill-test code path, unchanged.
  - `bin_means` returns the bin means for every unit.
  - `ridge` solves `(AᵀA + λI) o = Aᵀm + λm`, minimising `|Ao − m|² + λ|o − m|²`.
  - `ContFitter` and `fit_cont` take `centring` and `centring_ridge`, with kill-test defaults.
- `ktlib/analysis/checks.py`: `PartSet` passes `config.optional(cfg, ("analysis", "centring"))` and
  `("analysis", "centring_ridge")` to `ContFitter`.
- `ktlib/config.py`: adds `OPTIONAL_SWITCHES`, `OPTIONAL_NUMERIC` and `optional()` for A10 settings.
  - A missing key takes the default and nothing is written into the config, so `config/killtest.yaml` and its hash
    are unchanged.
  - `check_switches` refuses a bad value, `ridge` without a strength above 0, and the misspellings `centering`,
    `centering_ridge` and `centring_mode`.
- `tests/test_centring.py` (new; no existing test edited):
  - the default and the unchanged config hash;
  - refusals;
  - `solve` identical to the kill-test fit;
  - `bin_means` knots equal to the bin means;
  - ridge limits (λ→∞ gives the bin means, λ→0 gives the solve);
  - the setting reaches the fitter.

### Run: acceptance check, `tools/centring_acceptance.py` (42 s): FAIL; neither the bin means nor any ridge passes

Files: `centring/acceptance.json`, `acceptance_units.csv`, `acceptance_ridge_grid.csv`; log `logs/wp1-centring-acceptance.log`.
- **Units:** 72 continuous units: frozen model (curves on days 2–3) and model A (days 3–4), both arms. Fields F2,
  F3, F7 and LINK as stored, plus D7 (F7's `slave` variant, fitted on the same days). All were fitted.
- **Check of the check:** the `solve` refit reproduces all 60 stored curves exactly (centres, values, offsets,
  bounds). D7 has no stored curve.
- **Old fit:** 15 units have a jump above 0.5. These are frozen shared F7 n03, frozen dedicated D7 d03, A dedicated
  F7 d01 and D7 d01, and 11 LINK units.
- **Bin means:**
  - **(a) fails on 5 units, all shared LINK:** frozen n01>n03 0.582 and n02>n03 0.531; A n01>n02 0.549, n01>n03
    0.600 and n02>n03 0.565.
    - On all 5, the kill-test fit already used the bin means (fallback), so these jumps are the bin means
      themselves, not a fitting artefact.
    - All other jumps under the bin means are ≤ 0.36.
  - **(b) fails on 15 of the 57 units that were clean under the old fit** (17 if measured at the knots):
    - every F3 unit: largest change at a bin centre 0.011–0.068, at the knots up to 0.153;
    - F2 frozen dedicated d02: 0.018 at the centres. At the knots, frozen shared n01 (0.023) and dedicated d03
      (0.011) fail too;
    - A dedicated F7 d03 (0.042 at the centres, 0.054 at the knots) and D7 d03 (0.121 / 0.138).
    - The units that pass (b) with 0 change are those where the kill-test code had already fallen back to the bin
      means.
    - Every unit where the kill-test solve was kept moves by more than 0.01.
- **Ridge, 33 strengths 1e-4 to 1e4:** none passes.
  - At large λ it equals the bin means: the same 5 (a) failures and 15 (b) failures.
  - At small λ the defect units oscillate again: 44 (a) failures at λ=1e-4.
  - Between those, (b) fails on 15–42 units.

### Run: in-sample bias diagnostic, `tools/centring_bias_diag.py` (labelled diagnostic, not a criterion)

File: `centring/diag_insample_bias.csv`. The largest |mean winsorised training residual around the centred curve|
over load bins, per unit, in Δ₀ (0.2877):
- **`solve`, where its solution was kept:** 0 by construction.
- **Bin means:** they leave F3 off-centre in-sample by up to 0.235 Δ₀ (frozen shared n01; F3 range 0.030–0.235)
  and F2 by up to 0.037 Δ₀. The bias tolerance is ±0.1 Δ₀ (±0.029 log).
- **The kill test already carried this bias where the fallback was used:** F7 up to 0.22 Δ₀, D7 up to 0.22 Δ₀,
  shared LINK 0.38–1.91 Δ₀.

### Run: per-unit ridge diagnostic, `tools/centring_unit_ridge_diag.py` (labelled diagnostic, not a method chosen)

File: `centring/diag_unit_ridge.csv`. For the 15 units with an old jump above 0.5: the weakest grid ridge with no jump
above 0.5, and the in-sample bias it leaves.
- **11 of the 15 reach it,** at λ 1e-4 to 0.03, with jumps 0.38–0.50 and in-sample bias 0.005–0.089 Δ₀. The
  exception is A shared LINK n01>n02 at 1.05 Δ₀.
- **4 shared LINK units reach it at no strength.** Their bin means alone jump by more than 0.5.

### Run: harness `wp1-centring-setting` on the WP1 code (default `solve`): ALL PASS

The run was made on the WP1 working tree before its commit: HEAD `07ac052` plus the uncommitted WP1 diff, code
hash `f9c1767f…`. The commit below holds exactly that code. File: `repro/wp1-centring-setting.json`.

| Check | Result |
| --- | --- |
| R0 | config hash `8210925b…` = frozen (nothing written into the config) |
| R1 | 68 passed (61 existing + 7 new; 381 s) |
| R2 | freeze rebuild: 0 differences; every meta rule passes (226 s) |
| R3 | verdict days 4–7: 0 differences; issues exactly `["analysis code changed since the freeze"]` (318 s) |
| R4 | faults day 8 and final: 0 and 0 (17 s) |

Ignored keys: `ingest_log`, `previous_runs` only.

WP1 stops here, as instructed: the bin means fail and no ridge passes. The criterion is not changed. The options go
to the author.

## 2026-10-12: WP1 continued: the per-unit rule (user's decision), and WP2

**User's decision (after WP1's report):** option 1, with LINK left out of condition (a). It is recorded first as
A10 "Clarification, 12 October 2026 (WP1)", commit `25bc767`, before any code.

### Code: `analysis.centring: per_unit` (default still `solve`)

- **`ktlib/analysis/curves.py`:**
  - `CENTRING_MODES` gains `per_unit`; `PER_UNIT_JUMP = 0.5`; `PER_UNIT_RIDGE_GRID` is the 33 strengths 10^-4 …
    10^4 (step 10^0.25).
  - `ContFitter._choose_centring` applies the rule: solve unless its largest neighbouring-knot jump exceeds 0.5,
    then the weakest grid ridge with jump ≤ 0.5, else the bin means, flagged.
  - The choice is made on the point fit (`_set_win`) and kept in `fitter.centring_choice` (mode, ridge, flagged,
    solve_jump). Bootstrap refits reuse it.
  - The curve's stored form is unchanged: the flag lives on the fitter.
- **`ktlib/config.py`:** `per_unit` is added to the allowed values.
- **`tests/test_centring.py`:** three more tests.
  - A clean unit equals the kill-test fit, and its choice is fixed across a bootstrap refit.
  - An ill-conditioned case where the kill-test step keeps an oscillating solution gets the weakest passing ridge,
    and the next weaker one fails.
  - Bin means that jump by more than 0.5 are flagged.
  - The grid is A10's.
- **The acceptance script** asserts that its grid and limit equal the code's.

### Run: acceptance check with `--per-unit` (35 s): ACCEPTED

Files: `centring/acceptance_per_unit.json`, `acceptance_per_unit_units.csv`; log `logs/wp1-centring-acceptance-per-unit.log`.
The first run's files (`acceptance.json` and others) are kept unchanged.
- **Check of the check:** the `solve` refit reproduces all 60 stored curves exactly.
- **Choices:** `solve` 57, `ridge` 11, `bin_means` 4 (flagged).
- **(a), LINK left out:** passes. The largest non-LINK jump is ≤ 0.5.
- **(b):** passes. The largest change on the 57 clean units is 0.000, at the bin centres and at the knots.
- **Changed units, as the clarification measured them:**
  - frozen shared F7 n03: ridge 0.0032, jump 0.457;
  - frozen dedicated D7 d03: 1e-4, 0.413;
  - A dedicated F7 d01: 1.8e-4, 0.448;
  - A dedicated D7 d01: 1.8e-4, 0.498;
  - LINK: 7 with a ridge (jumps 0.38–0.50).
- **LINK flags** (bin means, jump > 0.5): frozen shared n01>n03 0.582 and n02>n03 0.531; A shared n01>n03 0.600 and
  n02>n03 0.565.

### Run: harness `wp2-old-centring` on the per-unit code (default `solve`): ALL PASS (WP1's closing run and WP2)

At HEAD `25bc767` plus the uncommitted per-unit diff, code hash `ad21440b…`; the commit below holds exactly that
code. File: `repro/wp2-old-centring.json`.

| Check | Result |
| --- | --- |
| R0 | config hash `8210925b…` = frozen |
| R1 | 71 passed (61 existing + 10 new; 340 s) |
| R2 | freeze rebuild: 0 differences; meta rules pass (219 s) |
| R3 | verdict days 4–7: 0 differences, 0 numeric; issues exactly the code change (306 s) |
| R4 | faults day 8 and final: 0 and 0 (17 s) |

- **WP2 (old-centring dry run):** A10 12.3 requires that the code with the old centring step reproduces the frozen
  verdict exactly. It does: R3 shows 0 differences, at `centring: solve`.
- WP2 has no code of its own, so this one run serves both WP1's closing check and WP2.

WP1 and WP2 done.

## 2026-10-12: WP3, sensitivity re-run: the kill test with the centring fix (SENSITIVITY CHECK)

**Labelled sensitivity check: it does not change the kill test's verdict** (A10 section 8).

### Run: `tools/sensitivity_rerun.py`, at `40386f0`, 12:27:55–12:36:51 (536 s): OK

- **Setup:**
  - A copy of `results/killtest/work/` in `results/confirm/sensitivity/work/`, with the kill test's model and
    verdict stages removed from the copy. Interval and link tables are not committed.
  - Config: `config/killtest.yaml` plus `analysis.centring: per_unit`, in memory only.
  - Freeze on days 2–3 from the frozen `choose.json`; verdict on days 4–7 (committed ci and reps); faults on day 8;
    final.
  - Declared deviation: "SENSITIVITY CHECK …", written into the stage files.
- **Issues recorded:** only "frozen/model.json is not committed". That is expected: the copy's model is new.
  `results/killtest/` is untouched (`git status` clean there).
- **Files:**
  - `sensitivity/comparison.json`, `comparison.csv`;
  - `sensitivity/work/frozen/model.json`, `work/stages/{verdict,faults,final}.json`;
  - log `logs/wp3-sensitivity.log`.

### Result: every field's verdict, every real-fault result and every resource status is unchanged

| Arm | Field | Kill test, healthy / final | With the fix | What moved |
| --- | --- | --- | --- | --- |
| shared | F2, F4, F5, F10, F11, LINK, LINKR | as kill test | identical | nothing |
| shared | F3 | kill / kill | kill / kill | via n01's threshold model: implied FA factor at the kill threshold 3268 → 3271; noise ratio 0.9589 → 0.9590 |
| shared | F7 | kill / kill | kill / kill | n03's curve (ridge): pooled bias 0.52 → 0.33 Δ₀; k=2 FA ratio upper bound 1.04 → 0.94; implied FA factor at kill 2797 → 3272; noise ratio 1.17 → 1.12 |
| dedicated | F2, F3, F4, F5, F7, F10, F11, LINKR | as kill test | identical | nothing |
| dedicated | LINK (report-only) | kill / kill | kill / kill | bias check kill → between (node bias 4.59 → 0.83 Δ₀, pooled 0.85 → 0.56 Δ₀); FA factor at kill 800 → 623 |

- **Resources, both arms, identical:**
  - CPU: "STOP: CPU lost both its cost (F2) and waiting (F3) fields – redesign first";
  - memory and disk: dropped;
  - network: kept (F11, LINKR).
- **The only status change** is dedicated LINK's bias check, from kill to between. LINK's verdict stays kill (the
  FA check), and LINK is report-only.
- **Where the model changed** (frozen model vs the sensitivity model):
  - final curves of shared F7 n03 and dedicated LINK d01>d02 and d02>d03, exactly the units WP1's acceptance
    changed;
  - threshold models (from the day-2 curve fits) of shared F3 n01, F7 n01, and dedicated LINK d01>d03 and d03>d02.
  - Shared LINK's 4 flagged units already used the bin means in the kill test, so nothing changed there.
- **Reading:** the centring defect did not decide any of the kill test's verdicts. With the fix, F7 shared moves
  towards go on bias, FA ratio and noise, but stays killed by the FA implied factor.

WP3 done. Stop and report (the user's instruction).

## 2026-10-12: WP4, day roles, field sets and fixed choices behind optional settings

### Code (every new setting is optional; its default is the kill-test behaviour)

- **`ktlib/config.py`:** an optional `days:` block (`burn_in`, `curve`, `reference`, `final_training`, `first_test`,
  `test`, `fault`).
  - Defaults are the kill test: burn-in none, curve [2], reference 3, final [2, 3], first test 4, test from the
    power rule, fault 6.
  - Also `cusum_fields`, `report_only_fields`, and `analysis.choice: search|fixed` with `fixed_variants`.
  - All are validated in `check_switches`.
- **`ktlib/analysis/stages.py`:** every day literal is replaced by these roles.
  - power, choose, freeze, verdict and faults read the roles; `_sealed_breach` uses `first_test`.
  - Report-only fields are left out of the roll-up.
  - The `choice: fixed` path: an unknown field or variant is refused.
  - New `ingest_refusal()` holds the sealing gate.
- **Other files:** `bin/kt` (ingest uses `ingest_refusal`; `faults --day` defaults to `days.fault`), `ingest.py`
  (the x100 fallback reads `final_training`), `gate.py` (skips report-only fields), `synth.py` (`fault_day`).
- **New `config/confirm.yaml`:** the A10 day roles, fields and fixed choices. Its PENDING items for WP5–WP8 stay
  listed in its header (D7, the power rule, detection, real faults, faults, day seeds, infra).
- **New `tests/test_day_roles.py`:** 10 tests, all pass. They include a shifted-days synthetic pipeline: curve 5,
  reference 6, final 5–6, test [7], fault 9. That test passed in 486 s (`logs/wp4-shifted-test.log`).

### Harness: R5 fixed, then proven on unchanged ingest code

- **R5 as written in WP0 could not run on the real data.** It left out the required `--raw/--runner/--capacity-dir`
  arguments, and it passed `--unsealed-ok`, which `kt ingest` refuses outside synthetic runs.
- **Now:** R5 runs `kt ingest` with the kill test's raw, runner, hosts and capacity inputs on days 2–8, without
  `--unsealed-ok`. The fresh work dir holds the reference's frozen model and its power and verdict stages, so the
  sealing gate opens the days as it did after the verdict.
  - It compares the 12 interval and link tables byte for byte (decompressed), and `ingest.json` exactly.
  - `--code <dir>` runs another checkout's `bin/kt`.
- **Coverage:** every node has an `x100` in the capacity files, so the changed fallback line in `ingest.py` is not
  reached by the real data. Its default (`final_training` = [2, 3]) is covered by `test_defaults_are_the_kill_test`.

| Run | Code | Time (UTC) | Result |
| --- | --- | --- | --- |
| `wp4-r5-head-ingest` (`--only '' --ingest --code <worktree of 5d2bd15>`) | unchanged ingest, clean | 14:29:59–14:38:59 | R5 PASS: 12 tables identical, `ingest.json` equal (540 s) |
| `wp4-day-roles` (`--ingest`) | WP4 working tree (code sha `9e08906b…`) | 14:39:00–15:10:32 | **ALL PASS** |

`wp4-day-roles`:

| Check | Result |
| --- | --- |
| R0 | config hash `8210925b…` = frozen |
| R1 | 81 passed (803 s) |
| R2 | freeze rebuild: 0 differences, 0 meta differences (230 s) |
| R3 | verdict days 4–7: 0 differences, 0 numeric; issues exactly the code change (319 s) |
| R4 | faults day 8 and final: 0 and 0 (17 s) |
| R5 | re-ingest days 2–8: 12 tables identical, `ingest.json` equal (522 s) |

Ignored keys: `ingest_log`, `previous_runs` only.

- **Process note:** my three wait loops used `pgrep -f "<pattern>"`, which matched their own `bash -c` lines. They
  kept running for about 6 hours after the harness finished, and the author asked. They were stopped by PID. From
  now on, wait on the PID or use `pgrep -f "[p]attern"`.

WP4 done. Stop and report; WP5–WP8 wait for the author's go.

## 2026-10-12: WP5, D7, the peer minimum and the power stage on the training days' noise

Go for WP5–WP8 given by the author (12 October): "WP5: implement the power stage per the 12 October clarification.
It takes power from day 6's residuals against the days 4–5 curves, with amendment A5's per-node rule on six nodes.
Also D7 from loop0 (sl), and the peer minimum of 3 (2 only for test runs on the three-node archive)."

### Code (every new setting is optional; its default is the kill-test behaviour)

- **D7** (`fields.py`): `d7_primary` = `_disk(iv, cfg, "sl", "rw")`, loop0's latency per I/O, the same data as F7's
  slave alternative. Variants `primary` and `peer`. It is not in the kill test's CUSUM set (`fields.CUSUM_FIELDS`
  unchanged), so no kill-test stage sees it. D7 is not added to the resource roll-up (`RESOURCES`): it is
  descriptive in A10, and the hypotheses' roll-up is WP6.
- **`analysis.peer_min`** (default 1 = the kill test's "at least one valid peer"; confirm 3): in
  `PartSet.peer_transform`, an interval with fewer valid peers gives no evidence (NaN). Validated as a whole number
  ≥ 1.
- **`analysis.power.mode: curve | reference`** (default `curve`, the kill test's stage unchanged; confirm
  `reference`). Reference mode (`stages._power_reference`), A10 Clarification 3:
  - inputs per judged continuous field: the reference day's winsorised non-peer residuals against the curve days'
    curves: per-bin SD, mean lag-1 autocorrelation, cross-node correlation of 7-minute segment means, usable rows
    per node and bin on that day;
  - simulation `oc.bias_pass_prob` through a new helper `stages.design_pass_prob`: the arm's units, A5's per-node
    rule for peer variants (pooled otherwise), t = len(`days.final_training`) training days, k = 1..len(`days.test`);
    the design value is k = len(`days.test`). Confirm: six nodes, t = 3, k = 4.
  - The test days are fixed, so nothing is recommended; it refuses without `days.test`.
- **`analysis.power.undecided_below`** (default unset = off; confirm 0.90; needs `mode: reference`): A10 section 4.
  The freeze copies the power stage's design values into `model.meta.design_power` (only when the setting is on, so
  the kill test's model meta is unchanged); `judge_field` turns "between the lines" into "undecided" where the
  part's design power is below the setting, with the reason.
- **Fixed choice defect from WP4, fixed here.** Under `choice: fixed`, a peer variant was marked
  `alternative_used: True`, which caps a field at conditional (`judge_field`). A10 fixes the definitions in advance
  (section 2, item 6), so F7-rel could never have been go. Now `_fixed_choice` writes `alternative_used: False,
  fixed: True`, and the freeze keeps it for fixed choices. Kill-test choices carry no `fixed` key and are unchanged.
  My WP4 test had asserted the defect (`r["F2"]["alternative_used"]`); it is corrected, not loosened.
- `bin/kt power` and the report print the reference-mode table.
- `config/confirm.yaml`: `power.mode: reference`, `undecided_below: 0.90`, `peer_min: 3`; the WP5 PENDING line is
  removed.

### Tests

- **New `tests/test_power_peer.py`** (8 tests):
  - defaults and the frozen config hash; confirm settings; refused values;
  - D7 equals F7's slave and is loop0's latency, not dm-0's;
  - the peer minimum at 1, 2, 3 with 1, 2 and 3 valid peers; default 1 reproduces the kill test exactly;
  - **run 29 from the same inputs:** `design_pass_prob` with run 27's case-A inputs (`q6_power.json`), six nodes,
    A5's rule, t = 3, k = 4 gives exactly `q6_power_train.csv`'s F7-rel 0.954 and F3-rel 0.0715 (printed 0.072 in
    LOG run 29); t = 2 reproduces run 27's A row;
  - reference mode on the three-node archive (dedicated; 2 peers, as A10 allows for test runs; day 3 against
    day 2): fields F2, F3, F7, D7 and LINK (report-only); A5's rule for the peer variants, pooled for LINK; the
    design value recomputes from the stage's own recorded inputs (10 s).
- **`tests/test_day_roles.py`** shifted pipeline extended: reference-mode power, `design_power` in the frozen meta,
  no `alternative_used` under the fixed choice, and with `undecided_below: 1.0` every between-the-lines field with
  a power value is undecided with the reason, and no other field carries it. Passed (467 s,
  `logs/wp5-shifted-test.log`).

### Harness `wp5-power-peer` (R0–R4; ingest unchanged): ALL PASS

| Check | Result |
| --- | --- |
| R0 | config hash `8210925b…` = frozen |
| R1 | 89 passed (845 s) |
| R2 | freeze rebuild: 0 differences, 0 meta differences (272 s) |
| R3 | verdict days 4–7: 0 differences, 0 numeric; issues exactly the code change (348 s) |
| R4 | faults day 8 and final: 0 and 0 (20 s) |

Ignored keys: `ingest_log`, `previous_runs` only.

WP5 done.

## 2026-10-12: WP6, checks, real faults, attribution and reports

### Code (every new setting is optional; its default is the kill-test behaviour)

New structured settings in `ktlib/config.py` (`OPTIONAL_OTHER`, each with its own check):

| Setting | Default (kill test) | Confirm |
| --- | --- | --- |
| `analysis.detection.window_s` | 600 (`checks.py`'s fixed `W = 60`) | 1200, so 120 contiguous intervals after an onset |
| `analysis.detection.report_lines_s` | unset | [120]: the old 2-minute line, `other_lines` beside the status |
| `analysis.real_faults.shift_end_s` | unset (shift to the fault's end) | 300: fault minutes 2–5 (Clarification 1) |
| `analysis.real_faults.single_level` | [cpu_large, ddelay] | [cpu_large] |
| `analysis.real_faults.both_loads_required` | false | true: a main fault without 60% and 85% results is n/a (not evaluable) |
| `analysis.real_faults.targets` | `episodes.TARGETS` | net: F11, LINKR; ddelay: F7; cpu, cpu_large: F3 (mem, contention: no claim) |
| `analysis.real_faults.all_fields` | false | true: every judged field in every episode, per-episode T_D, attribution inputs |
| `analysis.real_faults.td_rule` | first_crossing | below_at_onset: "alarm at onset" left out of T_D (A10 section 7) |
| `analysis.real_faults.slowed_gate` | [] | [ddelay, mem]: counted only where the node slowed; `summary_ungated` beside |
| `analysis.hypotheses` | unset | H-NET (F11 or LINKR, net), H-DISK (F7, ddelay) |
| `analysis.attribution` | unset | A10 section 6's resource map, contention as disk, margin 1.0 |
| `analysis.reports` | unset | exploratory CPU ≤ 50%, knee variants F3/F7, burn-in, hourly F3 correlation, contention split |

`censor_s` (existing key) is 900 in the confirm config, and the detection medians are 600 s.

- **`checks.py`:** the detection window follows `window_s` (W = window_s / interval_s; 600/10 = 60, the kill test);
  `judge_detection` adds `other_lines` only when `report_lines_s` is set.
- **`stages.py`:**
  - `_episode_windows`: shift window end from `shift_end_s`; a new `end` key (the fault's end) for T_D and
    attribution.
  - `fault_targets(cfg)` replaces `episodes.TARGETS` in the summary and the final stage.
  - `_fault_status` takes single-level faults at 60% only and, with `both_loads_required`, returns n/a when a main
    fault lacks a load. The kill test's single-level faults had only 60% episodes, so its statuses are unchanged
    (R4).
  - `_slowed`: the slowed-node gate, EXPLORE-05's `q5_jolokia.py` moved into the stage: local read latency (Jolokia
    `tbl_read_total_us / tbl_read_count`), shift window against the baseline, 90% moving-block bootstrap (blocks of
    6, 2000 reps); counts when the interval is wholly above zero.
  - `_fault_field` with `td_rule: below_at_onset`: per unit, alarm at onset, T_D (censored at `censor_s`), alarm in
    the fault window, and the largest excess φ − k (= (S − h)/ln 10) over the fault window.
  - `_episode_td`, `_td_summary`: T_D by the judged field and by any field (report-only fields out); Kaplan–Meier
    medians per fault type and load; the count within the detection line.
  - `stage_attribution` (`kt attribution`): A10 section 6; confusion matrix by fault type; undetected episodes
    separately.
  - `stage_final`: `hypotheses` per arm (confirmed only when a field's final is go and its real-fault checks for the
    hypothesis' faults are go).
  - `_freeze_field`: the freeze's per-field body moved into a function, unchanged (R2: 0 differences). It is reused
    by `_freeze_knee_variants`, which, with `reports.knee_fields`, chooses s* on the reference day by the plan's
    rule and freezes those variants into `frozen/knee_model.json` (its hash goes into the model meta).
  - `judge_field(max_bin=…)` for the exploratory CPU analysis; the curve-drift check now treats a knot-count
    mismatch as "differs" instead of raising (the kill test's shapes always match).
  - `gate_crashed` from the fault log is carried into the episode record (WP7 writes it).
- **New `ktlib/analysis/a10.py`** (`kt reports`, `stages/reports.json`): exploratory CPU ≤ 50% with the restricted
  bias check's power from the power stage's inputs (labelled EXPLORATORY), knee variants judged on the test days,
  burn-in residuals against the frozen curves, hourly cross-node correlation of F3 residuals, the contention
  root-disk − loop0 split from raw diskstats, data-disk use with merges (reads WP7's captures).
- **`report.py`:** A10 sections when their stages exist: hypotheses, ungated real faults with the gate's numbers,
  per-episode T_D, attribution, reports. None exist for the kill test.
- **`synth.py`:** `generate(..., jolokia_latency=False)` adds deterministic local read-latency totals (no random
  draws, so every other series is unchanged).
- **Fixed during WP6 testing:** `td_unit` first stored uncensored crossing times (one 27,190 s after onset, in a
  later episode); now censored at `censor_s`, as A10 says.

### Tests

- **New `tests/test_a10_faults.py`** (11, fast): defaults, the frozen config hash and the confirm values; refused
  values; other lines; the window sets the contiguous run (60 vs 120 intervals); shift window minutes 2–5; status
  rules (single-level, both loads, not evaluable); two nodes pooled per load and the gate (gated vs ungated);
  per-episode T_D (alarm at onset, censoring, report-only out, KM, within line); attribution (correct,
  unattributed, wrong resource, undetected, LINK out); hypotheses.
- **New `tests/test_a10_pipeline.py`** (5, synthetic, 264 s): the confirm analysis settings on synthetic data with
  15-minute faults: other lines on every judged detection; ≤ 24 intervals in each shift window; T_D ≤ 900 s; every
  judged field measured; the gate on disk delay and memory only; no mem/contention claims; disk delay n/a (the
  kill-test matrix has no 85% disk-delay episode); network go; hypotheses consistent with the finals; attribution;
  reports; and the report's A10 sections. A synthetic dry run is never a result.

### Harness `wp6-faults-reports` (R0–R4; ingest unchanged): ALL PASS

| Check | Result |
| --- | --- |
| R0 | config hash `8210925b…` = frozen |
| R1 | 105 passed (1096 s) |
| R2 | freeze rebuild: 0 differences, 0 meta differences (243 s), with the `_freeze_field` refactor |
| R3 | verdict days 4–7: 0 differences, 0 numeric; issues exactly the code change (349 s) |
| R4 | faults day 8 and final: 0 and 0 (17 s) |

Ignored keys: `ingest_log`, `previous_runs` only. WP6 done.

## 2026-10-12: WP7, runner, gate, node scripts, probes, sync

### Code (every new setting is optional; without it each tool is the kill test's)

- **Episode table** (`ktlib/episodes.py`): `episodes(cfg, arm)` returns the configuration's `faults.episodes` table
  when present (targets by name), else the kill test's 18-per-arm matrix (unchanged). Memory episodes get the long
  recovery. `synth.py` uses it.
- **`config.py`:** `FAULT_SETTINGS` / `fault_setting()` and `_check_faults`:
  - `gate_scope` (arm | target);
  - `gate_crash_retries`;
  - `per_episode_output`;
  - `code_manifest`;
  - `dead_man_s`;
  - `disk_frac_from_probe`;
  - `episodes` (each entry: a known fault type, a whole-percent load, a node of the arms).
  - **New always-on check:** a fault window that does not fit under the node dead-man timer (`fault_s + 60 >= 900`
    without `dead_man_s`) is refused. `kt-fault.sh` ends every fault after `KT_FAULT_MAX_S` = 900 s by default,
    exactly A10's 15-minute fault, so every confirmatory fault would have been cut off at its end. The kill test's
    5-minute faults pass this check.
- **Gate** (`gate.py`, `bin/kt gate --target`): with a target, only that node's own CUSUMs and the monitors' link
  CUSUMs to it count; every node's frames are still read for the peer fields. `kt gate` exits 0 (pass) or 3 (not
  yet); any other exit is a crash.
- **`bin/kt-faults`:**
  - **Gate crashes** (A10 Clarification 2): with `gate_crash_retries`, each crash (exit other than 0 or 3) is
    logged as a `gate_crash` event with its exit code and stderr tail and retried at the normal poll. After N in a
    row, the episode starts flagged `gate_crashed`, with the reason, distinct from `gate_flagged`. Without the
    setting, a crash counts as "not yet", as in the kill test.
  - **Target gate:** `--target` is passed with `gate_scope: target`.
  - **One client output file per episode** (A10 9.3, LESSONS 1): `--seq 9000+n` gives each episode its own
    `d<day>-s<seq>.out`, which goes into the episode record. After episode 2 starts, the runner checks on the load
    generator that episode 1's file is still there, and stops if not.
  - **Code manifest** (A10 9.1): with `code_manifest`, the runner refuses to start (exit 2) unless every file listed
    matches this host's copy.
  - **Dead-man timer:** `dead_man_s` is passed as `sudo env KT_FAULT_MAX_S=…`.
  - **Contention size:** with `disk_frac_from_probe`, each contention episode uses kt-probe's chosen fraction for its
    node (the probe file is required).
  - `--day` defaults to `days.fault`.
- **`node/kt-fault.sh`:** with `KT_FIO_LOG_DIR` set, fio adds `--write_iops_log`, `--write_lat_log` and
  `--log_avg_msec=10000`; unset, the command line is unchanged.
- **`bin/kt-probe contention`** (A10 section 7): on each contention target from the episode table, at 60% load,
  it tries 25, 50 and 75% of IOPS for 5 minutes each (a 5-minute baseline before each). It measures local read
  latency (Jolokia total/count, the first 60 s skipped) and keeps the lowest fraction whose rise is ≥ 25%;
  otherwise 75%, flagged. Writes `probe-<arm>-contention.json` with `chosen`, `rises` and `settings`.
- **`bin/kt-sync`** (A10 9.5):
  - `--day-end EPOCH` copies nothing (exit 3) unless every node's hourly file for the hour before the boundary has
    closed.
  - `--captures` adds `system.compaction_history` via `cqlsh … COPY … TO STDOUT` (never nodetool) and the data file
    system's `df`, into `captures/`.
  - `--config` added.
- **`ingest.py`** (A10 9.4): with `analysis.ingest_max_end_gap_s`, ingest stops if a node has no raw files or its
  last record ends more than that before the day window taken from the runner's steps. Unset, nothing changes, as
  R5 checks.
- **`a10.disk_use`:** data-disk use from the collector's `dsk` records (one sample per 10 min) plus the merges from
  the compaction-history captures (de-duplicated across daily captures).
- **`results/confirm/tools/code_manifest.py`:** writes `CODE_MANIFEST.sha256` (git-tracked `bin/`, `ktlib/`,
  `node/`, `config/`; it refuses with uncommitted changes) or checks one. It is generated at the tag, in WP9.
- **`config/confirm.yaml`:**
  - the 22-episode table: net d01 d02; ddelay d03 d04; contention d04 d05; cpu d01 d03; cpu_large d05 d06; mem d02
    d06; each node has two types; no node twice in a row; memory last;
  - windows 300 + 900 + 600 (900 after memory), about 12.1 h before gate waits;
  - `gate_scope: target`, `gate_crash_retries: 3`, `per_episode_output`, `code_manifest`, `dead_man_s: 1500`,
    `disk_frac_from_probe`;
  - probe settings;
  - new day seeds for days 2–10 (sha256 of "sigphi A10 confirmatory test, day d"; none equal the kill test's);
  - 5 M partitions with the population scaled to the larger key range;
  - `ingest_max_end_gap_s: 60`.
  - The WP7 PENDING line is removed.
- **For the author to review:** the episode table's node assignment and order are mine (A10 fixes only the counts
  and "each node exactly two fault types"). They are fixed now, before the tag.

### Tests

- **New `tests/test_a10_tools.py`** (12, 17 s):
  - the episode table's rules and windows, seeds, partitions;
  - refused fault settings, including the dead-man check;
  - a 22-episode confirm dry run: day 11, targets, 22 distinct client files and `--seq 9001…9022`, the episode-1
    file check, the dead-man pass-through, the probe-sized contention;
  - the gate crash rule with a stand-in gate: exit 1 gives three logged crashes per episode and `gate_crashed`,
    never `gate_flagged`; exit 3 gives a timeout, flagged, never a crash;
  - manifest refusal: one changed digest exits 2 before anything runs;
  - `kt-runner hold` writes one output per step id;
  - fio logs with and without `KT_FIO_LOG_DIR`;
  - the probe's choice rule and dry run;
  - kt-sync's closed-day rule (exit 3 and nothing copied while d06's last hour is open) and captures, with fake ssh
    and rsync;
  - ingest stops on an early-ending node and on a node without files; the default does not.
- **`tests/test_a10_pipeline.py`:** the gate's target filter on the synthetic fault day: a strict subset, every
  unit is the target or a link to it, φ equal to the arm-wide run, LINKR present, LINK never.
- `tests/test_tools_dryrun.py` (the kill test's runner) passes unchanged.
- **Corrected while testing:** my WP6 pipeline fixture set 15-minute faults without `dead_man_s`, so the new check
  refused it; the fixture now sets it.

### Harness `wp7-runner-tools` (R0–R5; ingest changed, so R5): ALL PASS, 22:17:46–22:54:48

| Check | Result |
| --- | --- |
| R0 | config hash `8210925b…` = frozen |
| R1 | 118 passed (1101 s) |
| R2 | freeze rebuild: 0 differences, 0 meta differences (240 s) |
| R3 | verdict days 4–7: 0 differences, 0 numeric; issues exactly the code change (333 s) |
| R4 | faults day 8 and final: 0 and 0 (18 s) |
| R5 | `kt ingest` days 2–8 with WP7's ingest: 12 tables identical, `ingest.json` equal (530 s) |

R5 on unchanged ingest code was proven in WP4 (`wp4-r5-head-ingest`). Ignored keys: `ingest_log`, `previous_runs`
only. While R2–R5 ran (they read only `config/killtest.yaml`), three WP8 lines went into `config/confirm.yaml`:
`paths.results` → `/opt/sigphi/results/confirm`, the PENDING header cleared, and a comment. They are committed here
with WP7 and listed again under WP8. WP7 done.

## 2026-10-12: WP8, infrastructure profile and the plan (plan only; nothing applied)

### Terraform: `infra/terraform-confirm/` (new; copied from `terraform-killtest/`, which is untouched)

- **Droplets:** six `c2-2vcpu-4gb` Cassandra nodes d01–d06 (validated: exactly six), w1 `s-4vcpu-8gb`, c0
  `s-1vcpu-2gb`.
- **Separate from the kill test:** its own VPC `sigphi-confirm-fra1` (10.131.0.0/20, apart from the kill test's
  10.130.0.0/20), firewall, project and state.
- **Files it writes:** `../ansible/confirm-inventory.ini`, `../../config/hosts-confirm.json` and
  `../ssh_config_confirm` (its own `known_hosts_sigphi_confirm`); never the kill test's `infra/ssh_config`.
- **Outputs:** `droplets` (name, size, list price) and `hourly_cost_usd` from A10 section 7's prices.
- **`ssh_key_fingerprint`** (optional) is used in place of the lookup by name, so a plan needs no API call.
- `confirm.tfvars.example` is committed. `confirm.tfvars` (local, git-ignored) takes the key name, fingerprint and
  the /21 from `killtest.tfvars`. State, plans, the provider cache and the generated files are git-ignored.
- **Plan, offline:** `terraform init -plugin-dir=../terraform-killtest/.terraform/providers` (OpenTofu 1.13.1,
  the kill test's provider cache), `validate`, then `plan -refresh=false -var-file=confirm.tfvars` with a
  placeholder token (the session has no `TF_VAR_do_token`, and none was asked for). No `-out`, so no plan file.
  - **Result:** `Plan: 14 to add, 0 to change, 0 to destroy`: 8 droplets plus the VPC, firewall, project and the
    three local files.
  - **Sizes:** d01–d06 `c2-2vcpu-4gb`; w1 `s-4vcpu-8gb`; c0 `s-1vcpu-2gb`. `hourly_cost_usd = 0.5093`.
  - The plan text holds the SSH allow-range and the key fingerprint, so it stays out of the repository.
  - DigitalOcean's `price_hourly` is "known after apply"; the $/h is A10's list prices. The plan to apply is the
    author's own, with the token.

### Ansible (`infra/ansible/`)

- **`vars/confirm.yml`** (new): the kill test's overrides; `cassandra_backing_size: 25G`; the expected inventory
  (one arm of 6, one load generator); `kt_swap_off`; `kt_wrapper_env` (`export KT_CONFIG=…/config/confirm.yaml; `);
  `kt_results_dir: /opt/sigphi/results/confirm`; `kt_fault_max_s: 1500`; `kt_fio_log_dir`.
- **`confirm.yml`** (new, copied from `killtest.yml`, which is unchanged):
  - check-vars runs with `vars/confirm.yml`;
  - a swap-off play right after the campaign's common role creates swap: `swapoff -a`, the fstab line commented,
    and fails if any swap is active;
  - membership expects the arm's own node count;
  - the Checks play also checks swap off.
- **`check-vars.yml`:** the vars file (`kt_vars_file`), the arms and their node counts (`kt_expected_arms`) and the
  load generators (`kt_expected_loadgens`) come from variables. The defaults are the kill test's (2 × 3, 2).
- **Roles, with defaults that render exactly as for the kill test:**
  - `kt_controller` and `kt_loadgen` wrappers prefix `{{ kt_wrapper_env }}` (default "");
  - c0's results directory is `kt_results_dir` (default the kill test's);
  - `fault.env.j2` adds `KT_FAULT_MAX_S` and `KT_FIO_LOG_DIR` only when they are set.
- `inventory.sample-confirm.ini` (documentation addresses).

### Tools: the configuration reaches every tool on the droplets

Found while writing the profile: `kt-faults` started `kt-runner hold` on the load generator and `kt gate` locally
without `--config`, so on the droplets they would have loaded `config/killtest.yaml`, not the run's configuration.
Now:

- `kt-faults` passes the run's configuration (`--config`, else `KT_CONFIG`) to `kt gate` and as
  `--config <base>/config/<name>` to `kt-runner`;
- `kt-probe` does the same for its load holds;
- `kt-sync` takes `KT_CONFIG` as its default configuration;
- the wrappers export `KT_CONFIG` on every host.

Without either setting, the command lines are the kill test's.

`config/confirm.yaml` (committed with WP7, listed here): `paths.results: /opt/sigphi/results/confirm`; the PENDING
header now says none remain; the code manifest is generated at the tag (WP9).

### Checks

- **`results/confirm/tools/check_infra.py`** (system python3 with ansible-core 2.16's own templating; no
  ansible-playbook run, no host contacted): ALL PASS (`repro/wp8-infra-check.json`).
  - **A1:** `check-vars.yml`'s assertions hold on both sample inventories with their vars. Crossed, they fail on the
    inventory check (4 and 6 failures).
  - **A2:** the 7 wrappers render byte-identical to the committed kill-test roles with the kill test's variables,
    and export `KT_CONFIG` with A10's.
  - **A3:** `fault.env.j2` renders byte-identical for the kill test, and adds the dead-man and fio-log lines for A10.
  - **A4:** `vars/confirm.yml` agrees with `config/confirm.yaml`: dead-man 1500, results directory, the `KT_CONFIG`
    path, 25G, 1 × 6 nodes, 1 load generator, swap off.
  - **T1:** `inventory.tftpl`, rendered by `terraform console` on the sample addresses, equals
    `inventory.sample-confirm.ini` line for line; `ssh_config.tftpl` names every host with the confirm known_hosts.
- **`tests/test_a10_tools.py`** (13): the 22-episode dry run's `kt-runner --config …/confirm.json hold` (22
  times), the probe's, and `config_source` / `runner_cfg_arg` (none for the package default).
  `tests/test_tools_dryrun.py` passes. 23 passed.
- **For the author** (`ansible-playbook` is never run by Claude): `ansible-playbook -i confirm-inventory.ini
  confirm.yml --syntax-check` and `ansible-playbook -i inventory.sample-confirm.ini check-vars.yml -e
  kt_vars_file=vars/confirm.yml`.

### Harness `wp8-infra-profile` (R0–R4; ingest unchanged since WP7): ALL PASS, 22:56:18–23:23:52

| Check | Result |
| --- | --- |
| R0 | config hash `8210925b…` = frozen |
| R1 | 119 passed (1076 s) |
| R2 | freeze rebuild: 0 differences, 0 meta differences (229 s) |
| R3 | verdict days 4–7: 0 differences, 0 numeric; issues exactly the code change (333 s) |
| R4 | faults day 8 and final: 0 and 0 (17 s) |

Ignored keys: `ingest_log`, `previous_runs` only. WP8 done. Stop and report (the author's instruction): WP5–WP8
harness results and the plan. Nothing was applied or provisioned.

## WP9: end-to-end dry run and pre-flight (13 October 2026)

The author's go for WP9 (13 October), after the config-vs-A10 table (no mismatch) and the author's two Ansible
checks.

### The author's Ansible checks (run by the author, offline)

- `ansible-playbook -i inventory.sample-confirm.ini confirm.yml --syntax-check` → `playbook: confirm.yml`.
  (`confirm-inventory.ini` exists only after `terraform apply`; rerun this with it then.)
- `ansible-playbook -i inventory.sample-confirm.ini check-vars.yml -e kt_vars_file=vars/confirm.yml` → all 8 hosts
  `failed=0` (c0 ok=3 skipped=1, d01–d06 ok=2, w1 ok=1 skipped=1).

### Code (`fccca09`)

- **`kt preflight`** (`ktlib/preflight.py`; read-only, no host or API contacted): P1–P11 for A10 section 9. P1
  checks 90 outcome-deciding values of `confirm.yaml` against A10 and its clarifications (`A10_VALUES`, plus the
  episode table: counts per fault and load, two distinct nodes each, two fault types per node, memory last). P8
  (public IP vs `ssh_allow_cidrs`; the ranges are never printed) and P9 (token expiry) are MANUAL unless their
  values are passed. P11 requires the dry run's code hash to equal this tree's.
- **`results/confirm/tools/dryrun_a10.py`**: the synthetic dry run (below).
- **`tests/test_a10_preflight.py`** (5): `confirm.yaml` equals A10; `killtest.yaml` does not; each single change of a
  deciding value is caught alone; the episode-table rules; the checklist offline.

### Synthetic dry run (`repro/wp9-dryrun.json`): ALL PASS, 15 checks, 986 s, code hash `1af3aea2…` (`fccca09`)

`confirm.yaml` with the schedule scaled 0.2 (`kt synth`), healthy days 2–10, fault day 11, seed 11, 200 reps; the
contention report reads the synthetic disks (dm-0, vdb; the real raw files carry vda and loop0, checked on d02 of the
kill-test archive). A synthetic run is never a result.

| Check | Result |
| --- | --- |
| A1 | ingest of day 7 before the freeze: refused |
| A2 | ingest of day 11 before the verdict: refused |
| A3 | power, reference mode: 3 training + 4 test days, design probability for the 5 bias-checked fields |
| A4 | freeze: 9 CUSUM fields + LINK; peer F2 F3 F7 D7; no knee |
| A5 | verdict days 7–10, every field judged, 2-minute line beside (synthetic F3-rel: undecided by the power rule, design probability 0.01) |
| A6 | faults day 11: the 22-episode table, slowed-node gate on disk delay and memory, 60% and 85% (large CPU 60% only) |
| A7 | final: H-NET and H-DISK decided |
| A8 | attribution: all six fault types scored; LINK not a component |
| A9 | reports: exploratory CPU (labelled, bins ≤ 50%), knee variants F3 F7, burn-in days 2–3, hourly F3 correlation, contention split (4 episodes) |
| A10 | REPORT.md has the A10 sections |
| B0 | `kt-probe contention --dry-run`: targets d04 d05, 25/50/75%, 60% load, 5 min; nothing measured, so 75% flagged |
| B1 | manifest of this tree accepted; one changed hash (bin/kt-faults) → `kt-faults run` refuses, exit 2 |
| B2 | `kt-faults run --dry-run` (600×): 22 episodes in the table's order on day 11, A10 sizes, 15-min faults, memory recovery 15 min, `KT_FAULT_MAX_S=1500` on every node call, `--seq 9001…9022` output files, episode 1's file checked after episode 2, `kt-runner --config …/confirm.yaml` |
| B3 | the real `kt gate` against unreachable collectors (20×): 6 crashes logged with exit code 1 and the reason, episodes 21–22 started `gate_crashed`, never `gate_flagged` |
| B4 | a gate that never passes: starts after 904 s (scaled), `gate_flagged`, no crash records |

Shakedown runs before it (scratchpad, not results): run 1 stopped at the verdict because `ktlib/preflight.py` was
added while it ran (the freeze's code-hash check refused, as designed); runs 2–3 found two errors in the driver's own
checks (a field name; synthetic disk names) and one in its timing (B3 at 600× gives the 15-min timeout only 1.5 s
of wall time against a ~1-s gate run, so it timed out after 2 crashes; in real time 3 crashes take about 100 s).
No code under `bin/`, `ktlib/`, `node/` or `config/` changed for them.

**Edge case for the author (no change made):** the crash counter resets on a gate exit 3 ("φ not below 1"). A gate
that alternates crashes and exit 3 for 15 minutes ends as `gate_flagged` (the timeout), not `gate_crashed`; every
crash is still logged. Clarification 2 asks for 3 *consecutive* crashes, so this follows it.

### Pre-flight (`repro/wp9-preflight.json`, code hash `1af3aea2…`)

PASS P1 P3 P4 P5 P6 P7 P10 P11; PENDING P2 (the manifest, generated at the tag); MANUAL P8 (public IP) and P9 (the
new token's expiry): `kt preflight --public-ip … --token-expires YYYY-MM-DD --test-end YYYY-MM-DD`. Also the
author's: `bash tools/do-check.sh 10.131.0.0/20` (account, droplet room, VPC overlap) with the token set.

### Harness `wp9-final` (R0–R5) on `fccca09`: ALL PASS, 01:32:58–02:07:24 UTC

| Check | Result |
| --- | --- |
| R0 | config hash `8210925b…` = frozen |
| R1 | 124 passed (1017 s) |
| R2 | freeze rebuild: 0 differences, 0 meta differences (222 s) |
| R3 | verdict days 4–7: 0 differences; issues exactly the code change (306 s) |
| R4 | faults day 8 and final: 0 and 0 (16 s) |
| R5 | re-ingest days 2–8 through `kt ingest`: 12 of 12 tables identical, `ingest.json` equal (503 s) |

WP9 done up to the tag. Stop: the tag `confirm-prereg` (with `CODE_MANIFEST.sha256` generated and committed first)
needs the author's go; provisioning is a separate go.

## 2026-10-13 — WP9 tag: gate-flag report, dry run and harness on `cbf5b78`, manifest, tag `confirm-prereg`

Author's go: "go tag. Keep the gate edge case as is; the report should list each flagged episode's gate-crash
count." The gate rule is unchanged (the crash counter still resets on "φ not below 1", per Clarification 2).

### Code (`cbf5b78`)

- **`ktlib/analysis/a10.py` `gate_flags`** (in `kt reports`, `stages/reports.json` key `gate_flags`): every fault-day
  episode that started flagged (`gate_flagged` or `gate_crashed`) with its gate-crash count, counted from the faults
  log's `gate_crash` records (day, arm, n); plus all crashes and those in episodes that started unflagged.
  Descriptive; changes no verdict.
- **`ktlib/analysis/report.py`**: one line under "Reports beside the verdict", e.g. `dedicated ep1 cpu 60% d06:
  gate_flagged, 7 gate crashes`. Kill-test reports have no reports stage, so they are unchanged (R3–R5 below).
- **`tests/test_a10_tools.py::test_gate_flag_report_counts_crashes`**: a stand-in gate alternating crash and exit 3
  (the kept edge case) never reaches 3 consecutive crashes; both episodes end `gate_flagged`, and the report lists
  each with its crash count. All 36 A10 tests passed (371 s) before the commit.
- **Dry-run driver**: B3 and B4 also check the report's list (B3: episodes 21–22 `gate_crashed`, 3 crashes each, 6
  in all; B4: episode 22 `gate_flagged`, 0 crashes).

### Synthetic dry run on `cbf5b78`: run 1 FAIL (B2 timing), run 2 ALL PASS

- **Run 1** (`repro/wp9-dryrun-cbf5b78-run1.json`, 1206 s): 14 of 15 PASS, including the new B3/B4 counts. B2
  failed on its timing check only: episode 22's fault started 0.15 s of wall time late at 600× (a 392 s baseline
  scaled, against 300 ± 30 s); the other 21 baselines, all 22 fault durations and the memory recoveries were in
  tolerance. At 600× the ±10% band is 50 ms of wall time, inside scheduling jitter; the runner's baseline is a plain
  `sleep(baseline_s)`. The driver's check now fails a short phase and allows lateness up to the nominal tolerance or
  0.25 s of wall time, whichever is larger. No code under `bin/`, `ktlib/`, `node/` or `config/` changed.
- **Run 2** (`repro/wp9-dryrun.json`): ALL PASS, 15 checks, 1059 s, code hash `1ebcb8d5…` (`cbf5b78`). The first WP9
  run on `fccca09` is kept as `repro/wp9-dryrun-fccca09.json`.

### Harness `wp9-tag` (R0–R5) on `cbf5b78`: ALL PASS, 11:55:52–12:32:33 UTC

| Check | Result |
| --- | --- |
| R0 | config hash `8210925b…` = frozen |
| R1 | 125 passed (1121 s) |
| R2 | freeze rebuild: 0 differences, 0 meta differences (226 s) |
| R3 | verdict days 4–7: 0 differences; issues exactly the code change (315 s) |
| R4 | faults day 8 and final: 0 and 0 (16 s) |
| R5 | re-ingest days 2–8: 12 of 12 tables identical, `ingest.json` equal (523 s) |

### Manifest and pre-flight

- **`results/confirm/CODE_MANIFEST.sha256`**: 35 files (git-tracked `bin/`, `ktlib/`, `node/`, `config/` at
  `cbf5b78`); `code_manifest.py --check`: matches.
- **`kt preflight`** (`repro/tag-preflight.json`): PASS P1–P7, P10, P11 (P2: 35 files, matches the tree; P11: the
  dry run on this exact code). MANUAL P8 (public IP) and P9 (new token expiry), the author's before provisioning:
  `kt preflight --public-ip … --token-expires YYYY-MM-DD --test-end YYYY-MM-DD` and `bash tools/do-check.sh
  10.131.0.0/20` with the token set; after `terraform apply`, the syntax check again with `-i confirm-inventory.ini`.

The tag `confirm-prereg` is on the commit that adds this entry and the manifest. Provisioning is a separate go.

## 2026-10-28 — EXPLORE-07 to -09 (exploratory, labelled; decide nothing): plan

Exploratory analyses on the archived confirmatory data, continuing the kill test's EXPLORE series. The plan, the
candidate definitions, EXPLORE-07's support rule and the author's verbatim expectations (with the dated change to
EXPLORE-09's refault expectation and the disclosures of what was read first) are in
`results/confirm/explore/PLAN-07-09.md`, committed before any computation. Inventory: `explore/inv_07_09.py`,
output `explore/tables/inv_07_09.txt`. EXPLORE-07's decision is A10 §8's registered low-load result (kill): no CPU
hypothesis is pre-registered in the campaign protocol (author, 28 Oct). Reports follow as `explore/EXPLORE-07.md`
to `EXPLORE-09.md`.
- **EXPLORE-07 done** (`explore/EXPLORE-07.md`): rc 0, 1,000 s, peak 3,630 MB, every reproduction check passed. Support
  rule: not met in the registered version (bias between, false alarms kill, detection kill) nor in method A or on
  the stall-masked data. None of the five expectations held (alarm split 24 of 70 in steps above 50%).
- **EXPLORE-08 done** (`explore/EXPLORE-08.md`): rc 0, 310 s, peak 2,939 MB, reproduction checks passed. d01's
  latency per I/O drifts against its peers (held), but its alarms neither bunch (VMR 1.64) nor coincide with higher
  dm-0 await (p = 0.79); without d01, F7-rel's false alarms are go but its bias is between. Expectation not held.
  Not planned: d01's latency per I/O sits 5-10 times its peers' throughout.
- **EXPLORE-09 done** (`explore/EXPLORE-09.md`): rc 0, 1,021 s, peak 3,719 MB, window check passed. MPSI: memory go,
  healthy kill; MREF: healthy go, memory between; neither moves (pooled) in CPU or disk-delay episodes. The
  expectation held as changed on 28 Oct; the refault part as first written did not.

## 2026-10-28 — Independent review of EXPLORE-07 to -09, the EXPLORE-08 erratum, the refault recheck

- **Review** (`explore/REVIEW-07-09.md`, `4f34f3b`): a second session, read-only, recomputed the three explorations'
  numbers with its own scripts (appended to the review). Reproduced: the registered low-load result
  (`a10.exploratory_cpu` called again), EXPLORE-07's alarm split (24 of 70 above 50 %, 50 of 70 in bins up to 50 %)
  and the boundary-bin coverage behind R's missing top bin (0.780, 0.799); d01's latency per I/O 4–12× its peers,
  the hourly drift 0.509 / 1.01 Δ₀ and the VMR 1.64; d01 kept in the peer means in the "without d01" check; the
  refault ratios (raw 1.73 / 1.96 against the curve-adjusted 1.72 / 1.93, between either way). One bug found:
  `x08_d01disk.py`'s sar parser stamped every device record one day late (its midnight rule fired when the DEV block
  restarted at 00:10 after the CPU block's 23:50), so EXPLORE-08's expectation 2b and its sysstat device rows were
  wrong. Smaller points: the §1 means are winsorised; a few text figures.
- **EXPLORE-08 erratum and re-run** (`3605e37`, author's go): parser fixed (records keep their report's date; a
  backwards time inside a block stops the run), checked by the correlation of sar dm-0 await with the collector's
  dm-0 ms per I/O over the same 10 minutes (0.9995 on d01, 0.9857 on d05; 0.03 and 0.20 with the old stamps);
  EXPLORE-08 re-run in full (rc 0, 238 s, peak 2,942 MB, `issues` empty), everything without sar data unchanged to
  the last digit. Erratum at the top of `explore/EXPLORE-08.md` with every value old → new: 2b not held → held (d01's
  F7-rel alarm samples, dm-0 await 1.99 against 1.44 ms, p 1.4e-5; was 1.235 against 1.300, p 0.79); d02, d04 and
  d05 meet the await rule (was "only d05"); d01's dm-0 await 1.46 ms on days 7–10 (was "about 1.3"); the sysstat
  table's device rows; D7-rel's await row added (1.51 against 1.45 ms, p 0.030). The overall verdict stays "did not
  hold" (2a and 3). Also: the §1 table labelled winsorised with the unwinsorised means beside it; the clock-check
  figures for every node; `EXPLORE-09.md`'s episode-17 lower bound printed as 0.9992. The first run's parsed sysstat
  tables are kept at `/home/kt/confirm-explore/x08_sar.day-shifted-b2452ef/`.
- **Refault recheck** (`b476ba1`, `REVIEW-07-09.md` §7, author's request): MREF's healthy checks on days 7–10
  recomputed with the review's own code (field, segment keys, count curve, expected counts, NB count-CUSUM, bootstrap,
  ratio bound, judges), borrowing only the Brook–Evans chain ARL and cross-checking it by Monte Carlo: go, as
  EXPLORE-09 reports; every compared number equals `tables/x09_MREF.json` to 1e-6.
- Nothing registered changed; none of this decides anything. Backups after each commit: `/out/sigphi-experiment-
  20261028T220118Z.bundle`, `…T222017Z.bundle`, `…T222958Z.bundle`.

## 2026-10-30 — SIG-φ implementation work starts outside the confirmatory test

- Decision (author, 30 Oct): SIG-φ is built as three standalone parts (core library, node agent, Cassandra adapter)
  under `sigphi/`. Its design is `sigphi/SPEC.md`; its own log, with the tool installs and test runs of 30 October,
  is `sigphi/LOG.md`. Nothing under `results/confirm/` changes; the archive here (raw data, frozen model, stages)
  is the reference of the equivalence test in `sigphi/SPEC.md` §7.2.

## 2026-10-31 — Erratum on the count fields' implied false-alarm rate; EXPLORE-11 plan

- **Erratum** (author's text, `CONFIRM_REPORT_ERRATA.md`, 31 October): the implied-rate half of the healthy-day
  false-alarm check for F11 and LINKR was the NB/Poisson CUSUM chain's own rate fed only by the count ratio's upper
  bound; recomputed on the same data (`sigphi/tests/f11_fa_gap.py`, `sigphi/LOG.md` 31 Oct) F11 raised 518 alarm
  onsets on days 7–10 (158 per pair-week, 1,425× the budget against an implied 0.15×), LINKR 579 (35 per pair-week,
  319×). The description that F11 stayed within its false-alarm budget is withdrawn; the registered words stand as
  computed; no registered file changed.
- **EXPLORE-11 plan** (`explore/PLAN-11.md`, exploratory, decides nothing): how the campaign could set F11's and
  LINKR's thresholds honestly — five fixed variants (V1 training-day threshold; V2 count increments clipped at h/3;
  V3 no evidence during repair runs; V4 no evidence for 60 s after a >10 % change of x_req; V5 all three), each
  thresholded on days 4–6 alone by the budget rule, judged on days 7–10 and on the 22 fault episodes. Expectations
  written in the plan before the run. The variants live in `sigphi/tests/x11_thresholds.py`; ktlib, the model and
  the archive unchanged.
- **EXPLORE-11 done** (`explore/EXPLORE-11.md`, tables `explore/tables/x11_report.md`, `x11_summary.json`; script
  `sigphi/tests/x11_thresholds.py`; 90 s, peak 1.9 GB). Replication of `verdict.json`, `faults.json` and
  `attribution.json` at the frozen threshold identical before any variant. Thresholds from days 4–6 (F11 / LINKR): V1
  166.3 / 41.4, V2 166.3 / 41.4 (the self-consistent clip changes nothing: the excursions that set k last 90–143 rows),
  V3 41.2 / 34.5, V4 119.6 / 30.4, V5 20.3 / 30.4. Days 7–10 alarms (F11 / LINKR): frozen 518 / 579; V1 0 / 0; V3 2 / 0
  (5.5× the budget); V4 0 / 1; V5 3 / 0 (10.6×); V3 removes 0.25 % of the exposure, V4 22–25 %. Network faults' F11 T_D:
  V1 93–117 s, V3 23–37 s, V4 73–87 s, V5 26–33 s (frozen 6–13 s); every variant keeps the four named network and the
  11 correct namings; six frozen wrong "network" namings change (unattributed, cpu, or undetected). Expectations: held
  for V1-F11, LINKR's range, V3's share and k, V4's k and alarms, V5's k and alarms; not held for V2 (no effect), V3's
  alarm count (fewer), V4's and V5's share removed (21.7–25.3 %), and "the other 18 unchanged". A first run (05:17 UTC)
  had a clip bug in the V2/V5 threshold search (disclosed in the report; outputs kept, every other number identical).
  Decides nothing.

## 2026-12-02 — EXPLORE-14 to -16 plan (exploratory, decides nothing): the dynamic-baseline replay, checked and committed (session 1)

- **Plan** (`explore/PLAN-14-16.md`; the author's draft of 3 December, written outside the repository from the clone at
  `92d9f6a`, checked here against the repository and committed before any computation — 2 December UTC, the author's
  3 December). Three parts on the confirmatory archive. **Part A / EXPLORE-14** — three changes on the frozen curves:
  A0 F7-rel at a counted-alarm threshold by EXPLORE-11's budget rule (one k for the signal; per-unit k for information;
  the 22 episodes with the deployed set reduced to F11 and LINKR at EXPLORE-11's V1 thresholds and F7-rel at the pooled
  k); A1 peer-adjusted expected counts for F11 (a = 5, peers ≥ 3), with and without the repair mask, with a stated
  criterion (k ≤ 60 without the mask and the four network faults detected within 60 s); A2 an evidence cap at
  G ≤ (k + 5) ln 10 with one continuous CUSUM per unit from the first row of day 7 to the end of day 11, time to trust.
  **Part B / EXPLORE-15** — the learning mode as built (`replay-raw --core --learn` at the repository head) on a
  derived model under `sigphi/tests/out/` that carries F7, F11 and LINKR only, with `h = k ln 10` from V1 (F11 166.3,
  LINKR 41.4) and A0's pooled k (F7); a fixed grid of `tau_s` 3,600 / 21,600 and `drift_rate` 0.05 / 0.2;
  re-baselining off, then on with `t_rebase_s` 1,200; the comparator the same replay without `--learn`. **Part C /
  EXPLORE-16** — no training days: a walk-forward replay from a cold start on day 2 with the freeze's own estimators
  (`fit_cont`, `fit_count`, `fit_ar1`, `fit_scale_df`, `CountFitter`'s size) on a sliding window of trusted intervals
  (W 8,640, then 25,920), an hourly refit, host-independent bins over the signal's own abscissa, k = max(5, m × the
  window's largest φ) with m = 1.25 and a trade-off curve over m; C2 the kill-test archive only if the gate is met;
  C3 slow synthetic ramps. The gate (§6) and six expectations (§7) are fixed in the plan. EXPLORE-12 and -13 stay
  reserved for the two analyses of the author's status-and-plan document.
- **Checked in session 1** (reading `work/stages/verdict.json`, `faults.json`, `work/frozen/model.json` and
  `model.sha256`, `work/ingest.json`, `EXPLORE-11.md`, `sigphi/LOG.md` of 31 October, `sigphi/SPEC.md`,
  `AMENDMENT_A10.md`, `config/*.yaml`, ktlib's and the core's sources; nothing computed from the interval tables):
  the three choices the author pinned on 3 December are in the plan (A0's 22-episode table, A2's day-7-to-day-11 CUSUM,
  Part B's derived model); `work/intervals` holds days 2–11 on every node; every number of the plan's §0–§1
  reproduces from its source except five, corrected in the plan and listed in its §11 (F11's low-load rate 0.2–0.7
  not 0.2–0.4 × 10⁻⁴; the 5 % expected increment −0.04 with `mu_min` floored, not −0.01 to −0.04; the smoke run's
  91–115 re-baselinings a day are monitor d01's on days 7–10; F11's fault gain 15–18 not "about 17" φ per interval;
  disk time to trust about 20–40 not 20–45 minutes). Two mechanism findings recorded in the plan: `replay-raw`
  reads `--fields` only in its batch path, so in `--core` mode Part B restricts the Φ_slow set through the derived
  model (the core skips fields absent from the model); and the freeze passes the load bin to the fitters in three places
  (ContFitter's centring offsets, σ per bin in `fit_scale_df`, μ₀ per bin in `fit_count_model`), where C1 passes its
  host-independent bins. The kill-test archive (d01–d03, days 2–8, faults on day 8, the same 187 columns) is
  readable by the current ktlib with `config/killtest.yaml` (the A10 harness R0–R4). The netem fault was egress only
  (`kt-fault.sh`), as the plan's LINKR note assumes. No definition, criterion, gate or expectation changed; no conflict
  with SPEC, A10 or PREREG blocks parts A, B or C (SPEC §4.1/§4.4 and D8 fix the frozen design, which §9 of the plan
  treats as the authors' decision to amend). Nothing decided; no cloud; nothing run.
- **Author's note of 3 December** recorded as `PLAN-14-16.md` §12 (the text above it unchanged): session 1's two points
  confirmed (C1 passes its host-independent bin inside `fit_cont`, for σ per bin and for μ0 per bin; the window keeps
  step transients and does not consult `usable`); two clarifications — the window's "with evidence" is a false-alarm-set
  row valid for the signal, the learned range conditioning CUSUM evidence only; rows outside the window's 1st–99th
  percentile of ln x take the nearest end bin, as `assign_bins` does. Checked against the committed text before
  recording: no contradiction, both can be carried out. Nothing run.

## 2026-12-02 — EXPLORE-14 done (Part A of the dynamic-baseline replay; exploratory, decides nothing; session 2)

- **EXPLORE-14** (`explore/EXPLORE-14.md`, tables `explore/tables/x14_report.md`, `x14_summary.json`; script
  `sigphi/tests/x14_frozen_curves.py`; 62 s, peak 2.44 GB; plan `explore/PLAN-14-16.md` §3). Replication before any
  variant, identical: `verdict.json` per unit on days 7–10 (F11 518, F7 95 = 37/4/0/24/30/0, LINKR 579), `faults.json`
  `td_unit` for the three fields in all 22 episodes, `attribution.json`, and EXPLORE-11's k (F11 V1 166.3, V3 41.2;
  LINKR V1 41.4) with its day-7–10 and network-fault numbers. **A0** (F7-rel, rule R0): pooled k 183.3, set by one
  5.9-hour excursion on d01 on day 5; 1 alarm on days 7–10 (2.8× the budget); none of the four disk-delay faults
  detected (peaks 145–171 φ); per-unit k 4.8–183.3 give 24 alarms and T_D 146–382 s; the reduced set (F11 and LINKR at
  V1, F7-rel at the pooled k) detects 5 of 22 and names 4 correctly, the four network faults. **A1** (peer-adjusted
  F11): k 24.6 without the repair mask (13.6 with it), 0 alarms on days 7–10 (1 with the mask), network faults in
  22.7–28.2 s; mean μ0′/μ0 on the faulted node 1.02–1.40 inside the fault windows; **its criterion is met**. **A2**:
  uncapped time to trust after a network fault 1.7–5.4 h, capped 30–76 s; onsets on days 7–10 unchanged under the cap
  for the four planned variants, suspected time lower; detection times capped = uncapped in 15 of 16 (V3, episode 1:
  alarm at onset uncapped, 8.2 s capped); F7 at the pooled k is never suspected, so its time to trust was read at the
  per-unit k for information (11.8–36.1 min uncapped, 30–89 s capped; rows added after a first run, disclosed).
  Expectations: held for A1's k, alarms and detection times, the clip's gain, the capped time to trust and the fall in
  suspected time; not held for A0's k and its detections, the per-unit d03 threshold, μ0′/μ0 in episode 1, and the
  rise in onsets under the cap. Open for the author before session 4: how to read "unchanged detection times" for the
  cap, and the gate's condition 3 for F7-rel when the comparator A0 detects no disk-delay fault. Decides nothing; no
  cloud; nothing registered changed.
- **Author's note of 3 December after EXPLORE-14** recorded as `PLAN-14-16.md` §13 (the text above it unchanged): the
  evidence cap applies in C1 for both signals (no detection got slower or was lost; the one difference, V3 episode 1,
  is not a variant C1 uses); gate condition 3 is read per signal, and for F7-rel, whose comparator A0 detected no
  disk-delay fault, it holds whenever condition 2 does, said in words in `EXPLORE-16.md` with no ratio reported;
  condition 1's comparator count for F7-rel is A0's at the pooled k. Checked against the committed text before
  recording: no contradiction, both can be carried out; one precision noted on when a capped path can cross later
  than an uncapped one. Nothing run.
- **Author's note before Part C** recorded as `PLAN-14-16.md` §14 (the text above it unchanged). Disclosure: after
  EXPLORE-14 the author looked at EXPLORE-08's hourly tables and the runner's per-step client p99; the d01 day-5
  excursion that sets A0's pooled k and the d04 day-7 alarm are real disk slowdowns (up to 3.4 and 1.4 design shifts
  by the hour), with nothing in the client p99 (median ratio 0.96 against 0.92–1.05 on the other days). No definition,
  criterion, gate condition or expectation changes; the gate counts every onset as written. Addition, information
  only: `EXPLORE-16.md` lists every alarm onset (dynamic design, days 2–10; comparators A0 and A1, days 7–10) with its
  unit, suspected span and a size. The numbers were checked against the committed x08 tables and `steps.jsonl` and
  reproduce (the p99 figures with the excursion's own span as the window, which the check paragraph spells out).
  Nothing computed from the interval tables.

## 2026-12-03 — EXPLORE-16 done (Part C1 of the dynamic-baseline replay; exploratory, decides nothing; session 4)

- **EXPLORE-16** (`explore/EXPLORE-16.md`, tables `explore/tables/x16_report.md`, `x16_summary.json`,
  `x16_replication.md`; scripts `sigphi/tests/x16_walkforward.py` and `x16_selfcheck.py`; full output in
  `sigphi/tests/out/explore-16/`, git-ignored; plan `PLAN-14-16.md` §5 C1 with §12–§14). A walk-forward replay of F11
  (with EXPLORE-14's A1 adjustment) and F7-rel from a cold start on day 2: hourly refits by ktlib's own fitters on a
  window of the last W trusted false-alarm-set rows, host-independent bins, k = max(5, m × the window's largest φ),
  evidence capped at k + 5. 14 runs: W 8,640 and 25,920, m 0.5 to 3. The m = 1.25, W = 8,640 run took 121 s, 0.26 GB.
- **Replication first, identical:** the script's replay loop with the frozen curves and thresholds and no refit gives
  `verdict.json`'s days-7–10 alarms and exposure per unit (F11 518, F7 95), the 44 `td_unit` records of `faults.json`
  for the two fields, and EXPLORE-14's comparators A1 (k 24.6) and A0 (k 183.3) from `x14_summary.json`. A self-check
  on four runs recomputed φ, the state, the trusted rows and six refits each from the saved outputs: all agree.
- **Gate (PLAN §6) at m = 1.25, W = 8,640: not met; frozen stays primary.** Condition 1: F11 3 onsets on days 7–10
  against A1's 0, F7-rel 9 against A0's 1 (limit: the comparator's + 2), not met for either. Condition 2: all eight
  claimed faults within 600 s (network 16.0–36.9 s, disk delay 71.3–109.9 s), met. Condition 3: F11 median 20.4 s
  against 26.4 s, met; F7-rel holds with condition 2, no ratio (the comparator detected none; §13). Condition 4, as
  measured here (largest change of the curve at the fault's rows up to the first refit after the fault): F7-rel
  0.007–0.099 Δ0, met; F11 0.23 Δ0 in episode 1 (0.01–0.07 in the other three), not met. By the same measure the F11
  curve moves more than 0.1 Δ0 between ordinary hourly refits in 76 % of unit-hours on days 7–10.
- **Other results.** First evidence 1 h after the cold start, alarms possible from 6 h; evidence on days 7–10 99.6–99.8 %
  of the frozen design's; F7's σ_u 0.92–1.12 times the frozen model's on five nodes, 1.38 on d05. k on days 7–10: F11
  7.5–12.9, F7-rel 11.6–53.4, set by d01 at 51 of 96 refits. Seven of F7-rel's nine onsets are on d01, six on day 9.
  At W = 25,920 and m = 1.25: F11 0 onsets and the same detection times; F7-rel 2 onsets, k 62–67 on day 11 and one
  disk-delay fault past 600 s. The threshold rule ratchets on detected faults at m ≥ 2 (at m = 3 F11's k goes from
  24.7 to 383 over day 11).
- **Scope, stated in the report:** the window and the alarm count use the false-alarm set, which still takes `excluded`
  from the runner's schedule (4.6 % of scheduled rows); the windows hold step transients (15.4 % of their rows); C1
  drops the training days, the capacity calibration, the host load bin and the transient flag. LINKR was not run.
- **Readings where the plan leaves a choice** are listed in the report (eleven, plus the `scale` stage added after the
  first run for information). No deviation from the plan; no definition, criterion, gate condition or expectation
  changed after a result was seen. C2 and C3 not run. For session 5: C3 runs, C2 does not. Decides nothing; no cloud;
  nothing registered changed; not pushed.
- **Author's note of 3 December after EXPLORE-16** recorded as `PLAN-14-16.md` §15 (the text above it unchanged): the
  gate is not met at m = 1.25 and W = 8,640 and frozen stays primary, no condition reinterpreted; LINKR stays out of
  C1 (no dynamic baseline defined for it, and the archive's network fault was outgoing only); condition 4 gets no
  definition now (the gate fails on condition 1 either way; a later plan must define curve movement before using it);
  C2 does not run and session 5 runs C3 only. Checked against the committed text before recording: no contradiction.
  Nothing run.

## 2026-12-03 — EXPLORE-16 Part C3 done (slow ramps; exploratory, decides nothing; session 5); C2 not run

- **C3** (`explore/EXPLORE-16.md`, the dated section "Part C3"; tables `explore/tables/x16c3_report.md` and
  `x16c3_summary.json`; script `sigphi/tests/x16_ramps.py`, which imports `x16_walkforward.py` unchanged; full output
  in `sigphi/tests/out/explore-16/c3/`, git-ignored; plan `PLAN-14-16.md` §5 C3 with §12–§15). A synthetic drift on
  one node at a time from 8 seeded onsets on days 7–10 (seed 1603), at 0.02, 0.05, 0.1, 0.2 and 0.5 Δ0 an hour, until
  detection or 12 hours: 1,440 ramp runs (the frozen comparators A0 k 183.3 / A1 k 24.6; C1 at m = 1.25 with
  W = 8,640 and W = 25,920; F7-rel and F11; 6 nodes), 60 minutes on 10 processes, at most 0.35 GB each.
- **Replication first, identical:** the base C1 runs equal EXPLORE-16's saved runs on every row of days 2–10; the base
  frozen run gives the comparators' onsets and suspected time (A1 0, A0 1); 48 null ramps through the
  restore-and-continue path equal the base runs. A second run of 960 ramps equalled the first.
- **Result** (detected of 48, and in brackets on units with no alarm in the same 12 hours unramped; frozen / C1 at
  W 8,640 / C1 at W 25,920). F7-rel: 0.02 — 4 (1) / 5 of 47 (0) / 5 (2); 0.05 — 7 (4) / 18 of 47 (13) / 8 (5); 0.1 —
  45 (42) / 47 of 47 (42) / 48 (45), medians 8.2 / 7.1 / 7.9 h; 0.2 — all, 4.6 / 3.7 / 4.3 h; 0.5 — all, 2.3 / 1.6 /
  2.0 h. F11: none at 0.02–0.1 beyond the unramped run's own alarms; 0.2 — 32 (32) / 5 (3) / 16 (16); 0.5 — all, 4.9 /
  5.0 / 5.0 h. For the undetected ramps the C1 curve had followed 21–24 % of the shift at 12 hours (W 8,640) and 7–9 %
  (W 25,920); k at the end was 1.00–1.01 times the unramped run's (median; at most 1.22).
- **Expectation 6:** "ramps slower than about 0.04 absorbed" and "the frozen design detects every ramp eventually" are
  not evaluable within the plan's 12 hours (a ramp of 0.02 ends at 0.24 Δ0, and the frozen design misses it too);
  "ramps of 0.1 or more detected within hours" held for F7-rel and not for F11 at 0.1 and 0.2.
- **Readings where the plan leaves a choice** are listed in the report (C3.6). Two information columns were redefined
  after the first tables were read (the stricter count; the other nodes' onset counts); no detection or time changed.
  No deviation from the plan. **C2 was not run** (PLAN §15 point 4: the gate is not met); the kill-test archive was
  not read. Decides nothing; no cloud; nothing registered changed; not pushed.

## 2026-12-03 — EXPLORE-15 done (Part B of the dynamic-baseline replay; exploratory, decides nothing; session 3, run after sessions 4 and 5)

- **Part B** (`explore/EXPLORE-15.md`; tables `explore/tables/x15_report.md` and `x15_summary.json`; script
  `sigphi/tests/x15_learning.py`, stages `model`, `run`, `report`; full output in `sigphi/tests/out/explore-15/`,
  git-ignored; plan `PLAN-14-16.md` §4). The Java core as it stands at head `f265114` (`mvn -q test`: 70 tests, no
  failure; jar rebuilt, SHA-256 `efae4f42…9313`; no source change), `replay-raw --core` on days 7–10 with fault day
  11, 6 threads, `-Xmx10g`: ten replays, 350–424 s each, 12:13–13:17 UTC, peak resident memory 7.7–8.9 GB.
- **Replication first, identical:** the frozen setting on the registered model gives 2,503 alarms on days 7–10 over
  108 units (F2 87, F3 70, F4 30, F5 133, F7 95, D7 104, F10 0, F11 518, LINKR 579, LINK 887), and all 108 per-unit
  files equal the 31 October run's in content. The comparator (the derived model in the frozen setting) reproduces
  EXPLORE-14's uncapped continuous run for F11 at 166.3 and F7 at 183.3 (onsets, suspected rows, the eight claimed
  faults' detection times).
- **Derived model:** `sigphi/tests/out/explore-15/model-derived.json`, SHA-256
  `674801603cf8888e8085722412e000531afe6c7eae62b189b0f0d82868975ef5`: the F7, F11 and LINKR entries only, `h` = k ln 10
  with k 183.3, 166.3 and 41.4. The registered `model.json` (`3235309d…30f9`) was hashed before and after every stage.
- **Result.** Alarms on days 7–10 over the 42 units: comparator 1 (F7, d04, day 7); learning 3–5 (F11 0 or 1, F7 1,
  LINKR 2–4), each added alarm a path that grazed its threshold in the comparator. Network faults (F11, continuous
  CUSUM): comparator 28.2 / 116.0 / 92.7 / 116.9 s; learning 38.2–58.2 / 106.0–116.0 / 82.7–92.7 / 116.9 s; no
  disk-delay fault detected in any run (F7 peaks at 144.5–171.0 under k 183.3). Learning updates 608,695–631,755 per
  monitor (643,691–647,590 with re-baselining). Offsets at the end of day 10: medians −0.013 to −0.025 (F11), −0.027
  to −0.075 (LINKR), −0.009 to +0.005 (F7) log units. Inside the claimed fault windows the faulted unit's offset moved
  at most 0.006 (F11) and 0.0125 or 0.050 log units (F7, at drift 0.05 or 0.2: the cap over a quarter of an hour,
  since F7 is never suspected at 183.3). No learning step fell on a suspected row in any of the eight runs.
  Re-baselining at 1,200 s: 6 records on days 7–10 (one event, d04's F7 alarm, once per core) and 43–44 on day 11;
  each of the four network faults was adopted 346–426 s after its end, raising F11's offset by up to +2.35 log units
  in the fault's load bins (time to trust 5.8–7.1 minutes against 1.9–4.8 hours), and +0.36 to +2.23 was still
  there at the end of day 11.
- **Expectation 4:** "alarms change little" held in size, every change an increase; "d01's F7 alarms fall" is not
  evaluable at k 183.3 (d01 has none in the comparator); "re-baselinings near zero" held on days 7–10 and not on day
  11; "no offset moves while a node is suspected" held for learning steps, and with re-baselining on the adoption
  moves them by design.
- **Deviation (3 December 2026, for the author to accept):** `--config` was `work/config.json`, the frozen JSON
  rendering that the 31 October runs passed, checked equal in content to `config/confirm.yaml`; the program reads JSON
  only, and the plan's text names the YAML file. **Disclosed in the report:** one stop of the run stage at the
  script's own cross-check (suspected seconds against rows; no learning run had started); the fault-window movement
  measure changed after the first tables were read, the first values kept; the residual-offset table added then.
  `EXPLORE-16.md`'s two notes that EXPLORE-15 is not in the repository predate this entry and are left unchanged.
  Decides nothing; no cloud; nothing registered changed; not pushed.

## 2026-12-03 — PLAN-14-16 §16: the author's note after EXPLORE-15

- Recorded as `explore/PLAN-14-16.md` §16, the text above it unchanged: the deviation of EXPLORE-15 on the config file
  is accepted (`work/config.json`, checked equal in content to `config/confirm.yaml`, in place of the YAML the plan
  names). Checked against §4 and `EXPLORE-15.md`: no contradiction. Nothing run; nothing decided; no cloud.

## 2026-12-03 — Independent review of EXPLORE-14 to -16 (session 6); errata in EXPLORE-14 and EXPLORE-16

- **Review** (`explore/REVIEW-14-16.md`, `0b065cf`): a session that took no part in sessions 1–5, read-only,
  recomputed the three explorations' numbers with its own scripts (appended to the review; ktlib called for the data
  assembly, the frozen residuals and the estimators the plan names only). Every headline number recomputed equals
  the reported one: Part A's thresholds by rule R0 (A0 pooled 183.3 and per unit, A1 24.6, A1m 13.6, F11 V1 166.3,
  V3 41.2, LINKR 41.4), the alarms on days 7–10, the eight claimed faults' detection times, A1's criterion and A2's
  times to trust; Part B's nine runs from the saved per-unit files, the derived model, two replays run again with
  identical files, core tests 70; Part C1 by an own walk-forward written from the plan, equal to the saved run at
  m = 1.25, W = 8,640 on every row (onsets 3 and 9 on days 7–10), with three more grid cells; Part C3's table tallied
  again and seven ramps run again. **The gate verdict stands: not met** (condition 1, both signals). Nothing was
  found that was chosen after a result was seen and not disclosed. Six small points, none changing a result (§3):
  three on the reports' wording (3.1–3.3), condition 4's dependence on the statistic (3.4), the counts of faulted
  rows that entered later windows (3.5), and the scripts having been committed together with their results (3.6).
  The review wrote no LOG entry (its instruction was to change no other file); this is that entry.
- **Erratum in `explore/EXPLORE-14.md`** (dated section at the top; the two statements also corrected in place;
  author's request; nothing re-run, the figures are the review's). §4, expectation 3: the tally "7 longer, 1 shorter"
  → 6 longer (V1 three, V3 three), 2 shorter (episode 11 under V1 and under A1); 4 of 12 inside stays. §1: "LINKR
  alarms in no network episode" → none of the judged links (those that point at the faulted node) alarms; the
  faulted node's own outgoing links all do, five in each of the four network episodes, 46.9–512.7 s after the
  fault's start. No number of the report changes.
- **Erratum in `explore/EXPLORE-16.md`** (dated section at the top; corrected in place; author's request; nothing
  re-run). §3: d01's six F7-rel onsets of day 9 were put down to the cap ("one slow stretch gives several onsets") →
  the cap accounts for one (the review's walk without the cap: 5 on d01's day 9; 3 for F11 and 8 for F7-rel on days
  7–10), one (11:16:10 UTC) was raised by k falling from 52.3 to 31.7 at a refit, and at the other five the path
  crossed from less than 1 φ below a threshold that moves every hour. §5: the sentence on the cap splitting
  excursions now says it accounts for one of the 9. Condition 1 is not affected (8 against a limit of 3). Two
  precisions added, replacing nothing: condition 4 by three statistics (F11 episode 1 above 0.1 Δ0 by all three;
  F7-rel episode 2 passes by 0.001 Δ0 on the largest value, 0.112 in the uncapped walk), and the faulted rows that
  entered later windows (F11 1, 1, 2, 3; F7-rel 7, 10, 9, 10 of 91–92). The two notes that EXPLORE-15 is not in the
  repository now carry a bracket: it is (`196982a`). No number of the report changes; the tables are untouched.
- The review's §3.6 (commit a script before its first run) is left for the next plan. Only the two reports and the
  two LOGs changed. Nothing run; nothing registered changed; decides nothing; no cloud. Pushed to `origin/main`.

## 2026-12-03 — EXPLORE-17 and -18 plan (exploratory, decides nothing): the revised dynamic design, checked and committed (session 1)

- **Plan** (`explore/PLAN-17-18.md`; the author's draft of 3 December, written outside the repository from the clone at
  `5086ed0`, checked here against the repository and committed before any computation). It follows PLAN-14-16, whose
  gate was not met. **RD** is C1 as EXPLORE-16 carried it out with six changes, each answering one finding of
  EXPLORE-16 and REVIEW-14-16: R1 thresholds per node; R2 a long suspicion withheld from its excursion's start; R3 no
  onset from a falling threshold; R4 re-arm below 0.75 k; R5 a week of memory over closed excursions only; R6 a curve
  window per signal (F7-rel 8,640 rows, F11 25,920). **EXPLORE-17** develops it on the confirmatory archive (a new
  script, replication of EXPLORE-16's saved run with every change off, each change alone, then RD; the bar D1–D3 at
  m = 1.25). **EXPLORE-18** checks the frozen RD once on the kill-test archive, both arms (criteria H1–H3; the
  dedicated arm decides "RD carries over"). Nine expectations are fixed in the plan. EXPLORE-12 and -13 stay reserved.
- **Checked in session 1** (reading the draft, `PLAN-14-16.md` with its notes, `EXPLORE-16.md`, `REVIEW-14-16.md`,
  `x16_walkforward.py`, the saved summaries of EXPLORE-16's runs, the kill test's `faults.json`, `verdict.json`,
  `model.json`, `ingest.json`, `ingest_log.jsonl` and `faults/faults.jsonl`, both configs, `stages.py`, A10, SPEC and
  `CLAUDE_CONFIRM.md`). Nothing was computed from the interval tables of either archive. The kill-test tables were
  load-tested for row counts only: both arms load with `config/killtest.yaml` (18 s, 0.97 GB), days 2–8 on every
  node, 8,634–8,641 rows a node on days 2–7 and 3,592–3,648 on day 8.
  - Every number of the draft's sections 0, 1, 3 and 5 reproduces from its source; none was corrected. EXPLORE-16's
    saved run at m = 1.25 and W = 8,640 is on disk for the replication.
  - The kill test's fault list is as the draft says (per arm four network faults, one disk-delay fault, thirteen
    others); its registered times are F11 11.1–16.8 s (dedicated) and 18.3–83.9 s (shared), F7 42.8 s and 6.2 s. The
    registered F7 is `primary`, not peer-relative. The kill test's `faults.json` has `td_s` lists by its own rule and
    no `td_unit` records, and its faults last 300 s against the confirmatory test's 900 s.
  - Corrections to the draft were of wording and paths only (plan §9). No definition, fixed value, bar, criterion or
    expectation changed. No conflict with SPEC, A10, PREREG or PLAN-14-16 blocks the plan (plan §8 item 7).
  - R1–R6 can each be carried out on `x16_walkforward.py`'s loop and none makes another impossible. Sixteen points
    for the author's reading are in the plan's §10. Eight are definitions that need a reading before session 2 (when
    R2 withdraws the rows before an onset; what an excursion is; R5's two records; R3 with a pooled k; the node-day
    behind λ_M, on which H2's 0.25 turns for three transitions; F11's size ratio; a signal in S at a fault's start).
    Three concern the kill-test archive against the criteria (H1's 600 s on a 300 s fault; the 300 s rule on a 300 s
    fault, under which I3 can fail by the rule's own arithmetic; the archive is held out from the replay, not unseen).
    One is for session 3: its replication needs code paths that session 2 may not run on the kill-test tables.
- Nothing decided; no cloud; no analysis run; not pushed.

## 2026-12-03 — PLAN-17-18 §11: the author's readings of the sixteen points, before session 2

- Session 2 found that the plan as committed (`4a3c8fa`) ended at §10 and held no readings, and stopped before any
  script or computation. The author then gave the dated note in the session; it is recorded word for word as
  `explore/PLAN-17-18.md` §11, in a commit of its own. The text of §0–§10 is unchanged. `4a3c8fa` is now pushed to
  `origin/main`.
- The readings: points 1, 2, 3, 4, 5, 7, 8 and 10 as session 1 proposed; 6 a node-day is 8,640 intervals of the
  signal's exposure, for λ_M, the suspected-time share and P_A; 9 R3's floor is set once at φ + 1 and does not follow
  the path, dropped when the unit alarms or at a refit where its φ is below the rule's k; 11 a detection counts only
  while the fault is present (the kill-test censor stays 300 s) and RD's detection rule on both archives is the
  confirmatory one; 12 I3 applies to a claimed fault whose suspicion was long; 13, 15 and 16 accepted; 14 session 2
  runs the frozen replication on the kill-test archive before the script is committed and reads nothing else there.
- Nothing run; nothing registered changed; decides nothing; no cloud. Pushed to `origin/main` at the author's word.

## 2026-12-03 — EXPLORE-17 done (the revised dynamic design, development; session 2; exploratory, decides nothing)

- **Script first.** `sigphi/tests/x17_rd.py` (the loop written again for any archive, arm, node count and peer
  minimum, each of R1–R6 an argument; `x16_walkforward.py` imported unedited) was committed at `28ab0bc` before its
  first full run, and `sigphi/tests/x17_selfcheck.py` at `c9fcf45` before its first run. Runs 22:44–23:12 UTC.
- **Replication, before the script's commit.** With every change off the script equals EXPLORE-16's saved run at
  m = 1.25 and W = 8,640 on every row (increments, φ, state, k, calibrating flag, trusted rows; 231 refits). With the
  kill test's frozen model and no refit it reproduces that test's registered alarms of days 4–7 and `td_s` for F7
  `primary` and F11 on both arms (dedicated F7 85, 65, 101 and F11 34, 46, 47; shared F7 2, 118, 10 and F11 57, 52,
  59; nine `td_s` records per arm), as §11 point 14 allows. Nothing else was computed from the kill-test tables.
- **The bar (PLAN §3 item 5), RD at m = 1.25: not met.** D1 met (network 18.2, 16.0, 22.7, 16.9 s; disk delay 61.3,
  176.1, 61.8, 159.9 s). D2 met for F11 (1 transition on days 7–10 against C1's 3; share 0.003 %) and **not met for
  F7-rel** (10 against 9; share 1.393 % against 1 %). D3 met (I1, I2 and I3 hold). RD was not revised and nothing was
  tagged; the next step is the author's (PLAN §3 item 7).
- **One change at a time** (days 7–10, F11 / F7-rel transitions; C1 3 / 9): R1 16 / 33, R2 4 / 48, R3 3 / 8, R4 3 / 6,
  R5 0 / 2 (two disk-delay faults not detected in 900 s), R6 0 / 9. **Trade-off for RD:** m = 1: 4 / 28; 1.5: 0 / 7;
  2: 0 / 2; all eight claimed faults within their limits at every m.
- **Expectations 1–8:** 1, 4, 5 and 7 held; 2, 3, 6 and 8 in part (`EXPLORE-17.md` §4).
- **Deviations: none.** Recorded: the plan's §11 was missing at the session's start and was added from the author's
  note (`d872c4d`, entry above); one line of the script's `report` stage (a table header) was edited after the runs
  and changes no number.
- Outputs: `explore/EXPLORE-17.md`, `explore/tables/x17_report.md`, `explore/tables/x17_summary.json`; full output in
  `sigphi/tests/out/explore-17/` (git-ignored). Run time 136–338 s a run, peak 0.31 GB (2.58 GB for the grid build).
  ktlib, the frozen models, the stage files and both archives read only; nothing written under `results/killtest/`.
  Nothing decided; no cloud; not pushed.

## 2026-12-03 — PLAN-17-18 §12: the author's revision 1 of RD (R7), after EXPLORE-17

- The bar of §3 was not met (entry above; `007cba3`, since pushed to `origin/main`). Under §3 item 7 the author
  revised RD by a dated note, recorded word for word as `explore/PLAN-17-18.md` §12 in a commit of its own, before any
  script change or computation for it. The text of §0–§11 is unchanged.
- **R7, for F7-rel only:** the CUSUM's design shift is 2 Δ0; the clip stays 3 where the standardised design shift d
  is at most 3 and is d/2 + 4.5/d above it. Everything else is RD as run. The note gives its reason, a disclosure
  (the author knows the registered sizes of the disk-delay faults in both archives), a known consequence (C3's ramp
  results for F7-rel no longer describe RD) and five expectations.
- Checked before recording: the note's arithmetic holds against `ktlib.analysis.cusum.cont_increments`
  (increment d (z − d/2), z clipped at 3: at most 4.5 nats, at d = 3; none positive from d = 6). Nothing in it
  contradicts the committed text; §3 item 7 provides for it. Nothing run; nothing decided; no cloud.

## 2026-12-03 — EXPLORE-17, revision 1: RD with R7 (the continuation of session 2; exploratory, decides nothing)

- **Carried out as PLAN §12 orders.** `x17_rd.py` got R7 as a switch (`--r7`; off calls ktlib's `cont_increments` as
  before) and a stage `replicate-saved`. With R7 off it reproduces RD's saved run at m = 1.25 on every row, and still
  EXPLORE-16's saved run. Committed at `c160f45` before the first run with R7 on. Runs 23:34–23:48 UTC: R7 alone on
  C1, then RD with R7 at m = 1.25, then at m = 1, 1.5 and 2.
- **The bar (PLAN §3 item 5), RD with R7 at m = 1.25: met.** D1: network 18.2, 16.0, 22.7, 16.9 s; disk delay 21.3,
  86.1, 21.8, 89.9 s. D2: F11 1 transition on days 7–10 and a share of 0.003 %; F7-rel 7 against C1's 9 and 0.446 %
  against 1 %. D3: I1, I2 and I3 hold. Nothing tagged; freezing is the author's decision.
- **Beside it.** R7 alone on C1: F7-rel 6 transitions, 0.363 %. RD with R7 at m = 1 / 1.5 / 2: F7-rel 10 / 6 / 3,
  F11 4 / 1 / 0, every claimed fault within its limit. On days 2–10 F7-rel has 20 suspicions, 5 of them below Δ0
  (without R7: 27 and 22).
- **The note's expectations:** held for the share (0.446 %), d01's k, F11, the network times and the bar; not held
  for F7-rel's count (7 against 1–3), k on d04 and d05 (14.8 and 11.3 against 5–10) and d04's two disk-delay faults
  (86 and 90 s against 20–60 s). The named risk occurred on days 2 and 4, not on days 7–10.
- **Deviations: none.** Readings recorded in the report: the clip is two-sided; d and the clip are per row. One slip
  corrected before any push: §12's first commit dated the note 4 December; the clock read 3 December 23:33 UTC.
- Outputs: the section "Revision 1" appended to `explore/EXPLORE-17.md` (with a one-line pointer under its title),
  `explore/tables/x17r7_report.md`, `explore/tables/x17r7_summary.json`; full output in
  `sigphi/tests/out/explore-17/` (git-ignored). 133–217 s a run, peak 0.31 GB. Read only as before; nothing written
  under `results/killtest/`; the kill-test tables were not read. Nothing decided; no cloud. Pushed to `origin/main`
  at the author's word, with the commits of this session.

## 2026-12-04 — PLAN-17-18 §13: the author's freeze of RD (recorded; the two checks and the tag follow)

- The author froze RD under §3 item 6 by a dated note, recorded word for word as `explore/PLAN-17-18.md` §13 in a
  commit of its own, before the two checks it orders and before any tag. §0–§12 are unchanged.
- **Frozen:** R1–R7, m = 1.25, `sigphi/tests/x17_rd.py` as at `c14394c`, run with `--changes RD --r7`. That file is
  byte for byte the one of `c160f45` (`git diff c160f45 c14394c -- sigphi/tests/x17_rd.py` is empty). The second
  revision is not used.
- **H2's development values** (days 7–10): λ_M 0.044 (F11) and 0.308 (F7-rel) per node-day; shares 0.003 % and
  0.446 %. Limits on each arm: λ_M 0.25 and 0.616; shares 0.5 % and 0.892 %.
- The tag `rd-frozen` is set only if both checks pass. Nothing run in this commit; no cloud.

## 2026-12-04 — RD frozen: the two checks of PLAN-17-18 §13 pass; tag `rd-frozen`

- **Check 1 (R7's arithmetic), pass.** `sigphi/tests/x17_r7check.py increments` (`d844a6d`, committed before its
  run; does not import `x17_rd.py`) recomputes F7-rel's increments of the saved run of RD with R7 at m = 1.25 from
  the grid and the saved refits: 469,683 rows, the same rows as saved, largest difference 1.4e-14 nats (tolerance
  1e-9); 263,172 of them with d above 3, 4,992 of those with an innovation beyond ±3.
- **Check 2 (three nodes with R7), pass on the whole archive.** First set up on a copy of the grid cut to days 2–3:
  exit code 1, an `IndexError` in the measures code (line 987) on the day group 4–6 after the walk had finished; I
  stopped and told the author. By the author's word (PLAN §13's dated line, `bac3ae1`) the check ran on days 2–11
  instead (`crash3-full`, `967127e`): exit code 0, `summary.json` written, 63 s. The output was not read.
- **Frozen:** R1–R7, m = 1.25, `x17_rd.py` as at `c14394c` (identical to `c160f45`), `--changes RD --r7`. The commit
  with the note in `explore/EXPLORE-17.md` is tagged `rd-frozen`; main and the tag pushed at the author's word.
- Nothing read from the kill-test tables; `x17_rd.py` not changed. Session 3 runs the tagged script by arguments
  alone. Nothing decided; no cloud.

## 2026-12-04 — EXPLORE-18: the held-out check of RD on the kill-test archive (exploratory; decides nothing)

- **Session 3 of the RD sessions.** The freeze note (PLAN-17-18 §13) and the tag `rd-frozen` (`4b96443`) were both
  there. `sigphi/tests/x17_rd.py` ran as tagged (blob `e32ed2c`), by arguments alone:
  `run --archive killtest --arm <arm> --nodes 3 --peer-min 2 --changes RD --r7 --m <m>`.
- **A reader for the criteria,** `sigphi/tests/x17_heldout.py`, committed at `2e41633` before the replication and
  before any run of RD on this archive. It reads H1–H3 from the frozen script's `summary.json` files and imports
  neither `x17_rd.py` nor ktlib. Its self-test on the development run gives §13's values and limits.
- **Replication first, both arms: pass.** Frozen model, no refit: the registered alarms and exposure of days 4–7 and
  the registered `td_s` for F7 `primary` and F11 (dedicated F7 85 / 65 / 101, F11 34 / 46 / 47; shared F7 2 / 118 /
  10, F11 57 / 52 / 59). 10 s per arm, peak 0.67 GB.
- **Runs 00:12–00:15 UTC:** m = 1.25 on both arms, read, then m = 1, 1.5 and 2. 47–93 s a run, peak 0.20 GB.
- **Verdict (PLAN §4): RD does not carry over.** Dedicated arm at m = 1.25: H1 met (network 35.0, 31.1, 26.8 and
  13.6 s; disk delay 172.8 s against 300 s); **H2 not met for F7-rel's λ_M, 0.800 per node-day (9 transitions over
  11.25 node-days) against 0.616**; its share 0.270 % against 0.892 % is met; F11 0.087 and 0.016 % met; H3 met
  (I1, I2 and I3 hold). Frozen stays primary.
- **Shared arm, beside it:** H1 not met (the network fault at 30 % load takes 193.9 s; the others 35.0, 48.3 and
  42.8 s; disk delay 276.2 s); H2 not met for F7-rel (32 transitions, λ_M 2.822, share 5.948 %); F11 no transition;
  H3 met.
- **Episode 7 on the dedicated arm** is the case of §11 point 12: detected at 173 s of a 301 s fault, the suspicion
  lasted 210 s, its rows returned, and d02's F7-rel k went from 20.0 to 43.9. I3 was not applied to it.
- **Expectation 9: not held** for the dedicated arm (H2) and for H1 on the shared arm; the risk named for H2 on the
  shared arm occurred.
- **Deviations: none.** Recorded in the report: the frozen script's `report` stage prints the development bar's
  layout, which is not a criterion here; the first launch of the replications ran both arms at once.
- Outputs: `explore/EXPLORE-18.md`, `explore/tables/x18_heldout.md` and `.json`, `x18_report_dedicated.md`,
  `x18_report_shared.md`, `x18_summary_dedicated.json`, `x18_summary_shared.json`; full output in
  `sigphi/tests/out/explore-18/` (git-ignored). Read only as before; nothing written under `results/killtest/`
  (no file there is newer than the session's start). Nothing in RD changed; nothing tagged; nothing decided; no
  cloud. Not pushed.

## 2026-12-04 — Independent review of EXPLORE-17 and -18 (session 4 of the RD sessions)

- **Review** (`explore/REVIEW-17-18.md`, `1472d17`): a session that took no part in sessions 1–3, read-only,
  recomputed both explorations' numbers with its own scripts (appended to the review; ktlib called for the data
  assembly and the estimators the plan names only). Its own walk-forward with R1–R7 as arguments, built on the walk
  of REVIEW-14-16, gives the same state on every row as the saved runs of `x17_rd.py` in 21 runs: C1, each of R1–R6
  alone, R7 alone, RD, and RD with R7 at m = 1, 1.25, 1.5 and 2 on the development archive and on both kill-test
  arms (largest difference 7e-11). The walk was written after `x17_rd.py` had been read and takes the reports'
  readings, so it tests the code against the plan, not the readings.
- **Every headline number recomputed equals the reported one:** the bar D1–D3 for RD with R7 (F11 1 transition and
  0.003 %; F7-rel 7 and 0.446 %; the eight detection times; I1–I3) and for RD as first run (F7-rel 10 and 1.393 %);
  H1–H3 on both arms (dedicated: F7-rel 9 transitions over 11.25 node-days, λ_M 0.800, share 0.270 %, disk delay
  172.8 s; shared: 32, 2.822, 5.948 %, the 30 % network fault 193.9 s); R7's arithmetic on all 469,683 rows.
  **Both verdicts stand:** the bar is met for RD with R7 at m = 1.25; RD does not carry over (H2, F7-rel's λ_M on
  the dedicated arm).
- **The script does what the plan and its notes say for each of R1–R7. The held-out run used the tagged script:**
  the tag's file (blob `e32ed2c`), run again on both arms at m = 1.25, gives identical arrays, and the frozen
  replication passes again. Each plan text and script was committed before the output that depends on it.
- **Nothing was found that was chosen after a result was seen and not disclosed.** PLAN §12 and §13 disclose what
  was chosen for R7, when and from what. Two consequences are not spelled out: the design shift of 2 Δ0 was set with
  the kill-test dedicated arm's disk-delay size (1.995 Δ0) known, so the held-out H1 for disk delay is not blind to
  it; and R7 moved H2's limits for F7-rel from 0.878 to 0.616 and from 2.786 % to 0.892 %, against RD.
- **Five points, none changing a number or a verdict (§3):**
  - 3.1: the one onset behind "I2 holds" on the dedicated arm (d03, day 2, 3 October 04:16:10) comes from the end of
    calibration, with φ at 19.0 above a k of 15.8 held by R3's fixed floor; I2 holds by 0.02 φ.
  - 3.2: four onsets on the fault days fall outside the fault windows and are in neither report (kill-test dedicated,
    day 8: F11 on d03, 640 s, 9 minutes after episode 8 ended; development day 11: three F11 ones of 40–80 s).
  - 3.3: H2's limits moved with the revision.
  - 3.4: the held-out verdict under the disputed readings (a calendar node-day: 0.750 against 0.583; the analysis
    settings of `killtest.yaml`: 8 transitions, 0.711; the other reading of R5 (a): unchanged).
  - 3.5: D2's count is met through R7, not R1–R6 (C1 9, R7 alone 6, RD 10, RD with R7 7).
- **Not done:** the kill test's registered record was not recomputed with the review's own code (the tagged
  script's replication was run again); RD without R7 was not run on the kill-test archive. Three of the four variant
  walks of 3.4 ran on the kill-test archive as checks of the reported verdict; nothing is to be chosen from them.
- Outputs: `explore/REVIEW-17-18.md`; scripts, logs and walks in `sigphi/tests/out/review-17-18/` (git-ignored).
  Read only as before; nothing written under `results/killtest/`; nothing in RD changed; nothing tagged; nothing
  decided; no cloud. The review wrote no LOG entry (its instruction was to change no other file); this is that
  entry, added at the author's word. No erratum has been written in `EXPLORE-17.md` or `EXPLORE-18.md`. Not pushed.

## 2026-12-04 — PLAN-17-18 closed after the independent review: errata in EXPLORE-17 and EXPLORE-18, the author's note §14

- **No analysis was run.** The LOG entry for the review itself is the one above (`ed9b31b`). Its last sentence, "No
  erratum has been written", was true when written; this entry records the errata.
- **Erratum in `explore/EXPLORE-18.md`** (dated section at the top; five statements also extended in place, in bold;
  the figures are the review's). Point 1, review §3.1: the one onset behind "I2 holds" on the dedicated arm (d03,
  F7-rel, 3 October 04:16:10, day 2) comes from the end of calibration, with φ at 19.0 above a k of 15.77 held by
  R3's floor; I2 holds as written, by 0.02 φ. Point 2, review §3.2: one onset of day 8 outside the fault windows
  (F11 on d03, 15:57:00, 640 s, k 11.8, 9 min 14 s after episode 8 ended), which is the fifth of the "5 long node
  suspicions on day 8". No number and no outcome changes; the verdict stands.
- **Erratum in `explore/EXPLORE-17.md`** (dated section at the top; two statements extended in place). Review §3.2:
  three short F11 onsets of day 11 outside the fault windows (d03 10:59:10, 80 s; d01 13:40:50, 40 s; d06 16:45:50,
  70 s), in RD with R7 and, read from the review's saved rows of RD without R7, in the first run too. No number
  changes; the bar stands as reported.
- **`explore/PLAN-17-18.md` §14:** the author's note after the review, recorded word for word, the text above it
  unchanged. The verdict stands; two consequences of revision 1 are stated (the held-out H1 for disk delay was not
  blind to R7's size; H2's limits for F7-rel moved from 0.878 to 0.616 per node-day and from 2.786 % to 0.892 %);
  one observation (on days 4–6 the development value was 0.588 per node-day); both archives are now used for this
  design. The note's numbers and section references were checked against the repository before the commit and
  agree.
- The summary tables under `explore/tables/` are as generated and not touched. Read only otherwise; nothing written
  under `results/killtest/`; nothing tagged; nothing decided; no cloud. Pushed with this commit, at the author's
  word.

## 2026-12-08 — PLAN-19-20 committed: the capacity ledger on the two archives (exploratory; decides nothing)

- **What.** `explore/PLAN-19-20.md`: the plan for EXPLORE-19 (the 10-s interval tables) and EXPLORE-20 (the raw 1-s
  records). Question: if each node reported how much of its CPU, memory and disk is taken by something other than
  Cassandra, would the injected interference show at its true size within seconds, with quiet healthy days and no
  training? Measures C-S, C-U, M-A (tables) and M-F, D-F (raw); the go-on rule of its §5; expectations E1–E10 as the
  author's draft has them, word for word. Session 1 of the ledger sessions (`/out/SIG-phi_Ledger_Sessions.md`).
- **Before the commit** the draft (written outside the repository from the clone at `d90362c`) was checked against
  the repository and the data on the author's PC (plan §10): paths, the twelve tables' header rows (187 columns,
  every column the plan names), both fault logs, `kt-fault.sh`, the measured IOPS and the caps, the stage records
  quoted, the raw folders (2.7 GB and 1.7 GB; one file header and the key structure of one record per archive read).
  fio's own logs of day 11 were not found in the archive or the backups. Corrections of a path, a name or a number:
  plan §11 (four; no definition, level, rule or expectation changed). Readings where the text allows more than one:
  plan §12 (fifteen points, each fixed before any computation).
- **Nothing computed.** Read only; nothing written under `results/killtest/`; nothing tagged; no cloud. Not pushed.

## 2026-12-08 — EXPLORE-19 stopped at the replication: the CPU-time basis does not hold (no measure computed on a judged or fault day)

- **What ran.** `sigphi/tests/x19_ledger.py` was written (not committed: the plan commits it after the replication)
  and its `replicate` step run on both archives, training days only (confirmatory 4–6, kill test 2–3), as
  PLAN-19-20 §7 item 2 orders. Run time 37 s and 0.73 GB (confirmatory), 7 s and 0.45 GB per kill-test arm. Outputs:
  `sigphi/tests/out/explore-19/replication-*.json` and `replicate-*.log` (git-ignored).
- **Checks 1 and 2 pass.** The episodes of both fault logs equal those of `work/stages/faults.json` (22; 18 per
  arm). `stages._slowed` reproduces the eight recorded `slowed` records of the confirmatory archive to the last
  digit (the kill test's `faults.json` holds none).
- **Check 3 fails, on every node-day of both archives.** T ÷ (dt × 2 × `clk_tck`), ratio of the sums per node-day:
  confirmatory 0.914–0.932 (18 node-days); kill test dedicated 0.924–0.941, shared 0.927–0.970 (6 node-days each).
  The plan asks for 0.98–1.02. Per interval: 98.7–99.1% of valid intervals lie outside the band on the confirmatory
  nodes (minimum 0.838, maximum 1.005); on the shared arm single intervals reach 1.11–1.20. The eight `/proc/stat`
  columns add up to the two vCPUs only when the node is idle (median 0.995 in the idle steps of d04) and to
  0.90–0.92 from 20% load upward. The other half of the check holds exactly: (Δproc_ut + Δproc_st) ÷ `clk_tck`
  equals `d_cg_usage_us` ÷ 10^6 to five digits on every node-day.
- **Seen with it, training days only.** Cassandra's own time is larger than the system's user + nice + system time
  at low and middle load (d04, medians as a share of the two vCPUs: 0.0925 against 0.0775 at 5%, 0.3675 against
  0.3390 at 60%; they meet near 90%), so C-S's numerator is negative there before any fault. On the kill test's
  shared n02 the gap is 0.058 at 5% load.
- **Stopped** by session rule 4 and plan §12 point 12, before the script's commit. Nothing was computed on days 7–11
  of the confirmatory archive or days 4–8 of the kill test beyond what the replication's first two checks read (the
  fault logs, and `_slowed` on the eight recorded episodes). The author decides how to go on; no definition was
  changed. Read only otherwise; nothing written under `results/killtest/`; no cloud. Not pushed.

## 2026-12-08 — PLAN-19-20 §13: author's note 1 recorded, after the stop at the replication (nothing computed)

- **What.** `explore/PLAN-19-20.md` §13: the author's note 1 of 8 December 2026, word for word from
  `/out/SIG-phi_Ledger_Note_1.md`; the text above it unchanged. Written by the author knowing what the stop reported
  from the training days (confirmatory days 4–6, kill test days 2–3) and nothing from a judged or fault day. The
  numbers of its point 1 agree with the stop's record (the entry above; `replication-*.json`).
- **What it fixes.** The divisor K = dt × 2 × `clk_tck` for C-S, C-U and every share beside them, with the forms as
  first written (÷ T) reported beside as C-S/T and C-U/T, deciding nothing; a third form C-I (the idle-clock form),
  with the same primary rule, grid, tables and figure; the go-on rule for CPU read in the order C-S, C-U, C-I, the
  first form that meets all three conditions; the replication's "T ÷ K within 0.98–1.02" withdrawn as a condition
  and reported as a finding, and in its place the median of T ÷ K on the idle steps of the training days within
  0.98–1.02 on every node (a failure on the confirmatory archive stops; on the kill-test archive it is reported);
  the shortfall 1 − T ÷ K per episode; the dead zone of C-S and C-U; E11 (three parts); `fault_start` kept as the
  reference; three points for session 2.
- **Readings this session takes where the note needs one to be coded** (fixed here, before the script is changed,
  committed or run on a judged or fault day; given again in `EXPLORE-19.md`):
  1. *Shares beside.* Cassandra's own share, steal, irq + softirq, iowait and the collector's share are ÷ K. C-S/T
     and C-U/T get the same rule, grid and tables as the judged forms and enter no condition and no expectation.
  2. *Valid interval* for a ÷ K form: `ok` true, every input finite, and K > 0.
  3. *Point 6, the idle steps:* the valid intervals with `idle` true on the training days, all training days of a
     node together, one median per node. "No idle step" is read per archive and arm; then the lowest `level_pct`
     row is reported and no check applied.
  4. *Shortfall* 1 − T ÷ K is computed per interval; a window's value is the mean over its valid intervals, as for
     every other measure.
  5. *Dead zone.* For each node and load level of the judged days where the median of C-S or C-U is below zero:
     0.10 − median, the use by others (as a share of the two vCPUs) that would bring the form's median to the level,
     if others' use added to the form one for one.
  6. *E11.* The rise is the mean over fault minutes 2–5 less the baseline mean. (a) holds if in each of the six
     episodes 0 < rise of C-S − injected share ≤ 0.09, and each `cpu_large` excess is larger than each `cpu`
     excess (the two means are given beside); (b) if |rise of C-I − injected share| ≤ 0.02 in each; (c) if the mean
     shortfall over fault minutes 2–5 is below the baseline mean in each. Each part is reported on its own.
  7. *E1–E7* are read with the ÷ K forms C-S and C-U as written; C-I enters none of E1–E7. The kill-test archive is
     read by the same three forms in the same order, per arm.
  8. *The finding of point 6:* per node and load level of the training days, the median of T ÷ K, of Cassandra's own
     share and of the user + nice + system share, each ÷ K.
  9. *The figure* draws the three judged forms (C-S, C-U, C-I); the ÷ T forms are in the tables only.
- The kernel on the six confirmatory nodes is 6.8.0-142-generic (`DAY1.md`), as the note's point 2 assumes; the
  kernel's source was not read here. Nothing run, nothing computed; `sigphi/tests/x19_ledger.py` still untracked.
  Read only; no cloud. Not pushed.

## 2026-12-08 — EXPLORE-19: the capacity ledger on the 10-s interval tables, finished under the author's note 1 (exploratory; decides nothing)

- **What ran.** `sigphi/tests/x19_ledger.py`, changed to PLAN-19-20 §13 (the divisor K, the form C-I, the ÷ T forms
  beside, the idle-step check, the shortfall, the dead zone, E11) and committed before its first full run
  (`f359fd2`). Before the commit, on training days only: the self-test, the replication on both archives, and dry
  runs of the fault and healthy code with the episodes moved onto a training day. Then, in the plan's order: the
  confirmatory archive's fault day, its healthy days, the kill-test archive arm by arm, the report. Run times
  8–39 s per stage, peak memory 0.44–0.73 GB; single-threaded, 10 GB cap, detached, logs under
  `sigphi/tests/out/explore-19/` (git-ignored; the stop's outputs kept in `stop-11ec7b3/`).
- **Replication (as §13 point 6 has it): passed.** Checks 1 and 2 as before. Idle steps of the training days, median
  T ÷ K per node: 0.9950–0.9960 (confirmatory), 0.9945–0.9950 (kill test, dedicated), 0.9885–1.0070 (shared). The
  withdrawn check's finding is in the report's §2 and `tables/x19_*_train_TK_by_level.csv`.
- **The go-on rule for CPU, confirmatory archive: met with C-S**, the first form in the order C-S, C-U, C-I.
  C-S: detection 13.9–19.8 s in the six CPU episodes; rises 0.2450–0.2813 (`cpu`) and 0.5182, 0.5463 (`cpu_large`);
  2 onsets on the judged days 7–10 (both in a repair step). C-U meets all three as well (0 onsets). C-I fails quiet
  (311 onsets). Memory by M-A, a first reading: met (12.2–19.7 s; 297–310 MB; 0 onsets). Disk and the outcome are
  session 2's.
- **Beside it, stated first in the report.** C-S has 321 onsets on the other healthy days 2–6 (315 on days 2 and
  3); on the kill-test archive C-S fails quiet on both arms (240 and 980 onsets in 12 judged node-days) and the rule
  there reads "met with C-U" on both; C-S also fires in all four `ddelay` and all four `disk` episodes, C-U in the
  six CPU episodes only.
- **Expectations.** E2 and E5 held. E1 not held (C-S +0.046 and +0.031 in episodes 10 and 18; C-U within ±0.02).
  E3 not held (74 of 132 judged-day medians of C-U below −0.03; 0 onsets). E4 not held (C-S detects the four
  `ddelay` episodes). E6 not held (episode 15 did not slow). E7 not held on the dedicated arm for C-S, held for C-U,
  held on the shared arm. E11: (a) not held, (b) not held (C-I rises 0.017–0.040 below the injected share),
  (c) held (the shortfall falls in all six).
- **Deviation,** dated in the report's §2: the stop, the note, the withdrawn check and what it found. After the
  first full run one line of the figure's layout in the script was changed (legend placement); the summary file is
  byte-identical before and after.
- **Outputs.** `explore/EXPLORE-19.md`, `explore/tables/x19_*` (the report as generated, the summary, the tables per
  archive and arm), `explore/figs/x19_cpu_ledger.png`; copies in `/out/ledger/`. No raw record read. Read only
  otherwise; nothing written under `results/killtest/`; nothing tagged; nothing decided; no cloud. Not pushed.

## 2026-12-08 — PLAN-19-20 §14: author's note 2 recorded, before session 2 (nothing computed)

- **What.** `explore/PLAN-19-20.md` §14: the author's note 2 of 8 December 2026, word for word from
  `/out/SIG-phi_Ledger_Note_2.md`; the text above it unchanged. Written by the author knowing session 1's closing
  message. It changes no definition, level, condition or expectation. Its numbers (240 and 980; 5 and 321; the six
  CPU episodes; the four `ddelay` and four `disk` episodes; 0.017–0.040) agree with `EXPLORE-19.md`.
- **What it adds to session 2.** (1) The CPU line of the outcome: met with C-S by the rule, and beside it the
  author's reading that C-U is the form to carry forward. (2) A section on C-S's rises in the `ddelay` and `disk`
  episodes: the three forms side by side with the system-time part C-S − C-U, and whether C-I rises as C-S does.
  (3) A section on days 2 and 3: C-S's 321 onsets by day, node, step and load level, and what differs from days
  4–10. (4) E10 read per form; the finer windows (1, 2, 5 s) also for M-A, M-F and D-F. (5) For a new run only.
- **What was looked at before this entry** (to fix the readings; nothing computed): `x19_ledger.py`, `ingest.py`,
  `kt-fault.sh`, `EXPLORE-06.md` with `q6_contention.py` and its table; the header and the key names of one
  training-day raw file per archive (confirmatory d04 of 20 October 13:00, day 4; kill test n02 of 3 October 13:00,
  day 2); the six nodes' journals in `confirm-hostdata-…tar`, for the fault tool's lines of 27 October only (§13
  point 11). Found there: no "mem: hog of N MB" line (the tool writes it to the ssh call's stderr, which no archive
  kept), but systemd's lines for the tool's units `kt-fault-*`: "Started … `--vm-bytes Nm`" (N, exactly),
  "Started … `--rate_iops=`" (the cap), the start and stop times, and "Consumed … CPU time" at the stop. The kill-test
  archive holds no node journal.
- **Readings this session takes** (fixed here, before `sigphi/tests/x20_ledger_raw.py` is written or anything is
  computed; given again in `EXPLORE-20.md`):
  1. *Days built.* §8 item 1 names the fault day and the judged days; §8 item 3 asks for §7's tables, which give the
     other healthy days beside. Taken: the builder also reads the other healthy days (confirmatory 2–6, kill test
     2–3); they are reported beside and enter no condition. Dry runs before the script's commit use training days
     only.
  2. *The 10-s grid from the raw records* is built as `ingest.py` builds it: boundary records (those with `thr` or
     `jmx`), consecutive pairs, `g` = round(s0 ÷ 10). A raw interval is joined to its table row by `g`; `ok`, the
     day, the load level and the flags are the table's. M-F is read at the end record; D-F over the interval,
     ÷ the table's `dt`.
  3. *Replication (§8 item 2).* Passes if on every table row of the days used (`ok` or not, where both sides are
     finite) the raw boundary differences equal `d_cpu_user`, `d_cpu_sys`, `d_proc_ut`, `d_proc_st` exactly and the
     end record's MemAvailable equals `mem_avail` exactly, and every table row of those days has its raw pair; and
     if the sum of the 1-s differences inside each interval equals the boundary difference. EXPLORE-06: its own
     method (windows by record time, its `KT_DISK_IOPS`) on the 1-s tables; passes if each of the eight ratios
     equals `q6_contention.csv` to six decimals.
  4. *M-F, valid:* the table row's `ok`, and AnonPages, the cgroup's `anon` and MemTotal finite at the end record.
     *D-F, valid:* `ok`, both devices present at both ends, no counter going back.
  5. *The measured IOPS* in D-F is `iops_qd4.iops` of the node's `fio-baseline.json` (33,172.9 on d04; §12 point 15).
  6. *H.* The size condition for M-F uses N of the unit's "Started" line where the journal has it (confirmatory
     archive), as §13 point 11 says; the plan's H (MemAvailable at the last record with `t` < `fault_start`, less
     300 × 2^20 bytes) is given beside. On the kill-test archive, which has no journal, the plan's H is used.
  7. *D-F, size.* Injected 0.25 (d04) and 0.50 (d05), and 0.25 in every kill-test episode. Met: the rise is within
     ±15%. Not decidable: the rise is below 85% (§5). Not met: above 115%.
  8. *A class whose size is "not decidable".* §5 names met, not met and not testable. Taken: if speed or quiet
     fails, the class is not met; if both hold and the size is not decidable, the class is "not decidable on
     size" and is not counted as "not met" in the outcome. The report gives the outcome under both readings if
     this decides it.
  9. *D-F in bytes* (sectors × 512 ÷ dt, MB/s) and the data device's own I/O rate are reported beside, with no rule.
  10. *E8* holds if in each of the four `mem` episodes the rise of M-F is within ±10% of H ÷ MemTotal (H as in 6),
      the detection time is at most 30 s, and M-F has no judged-day onset. *E9* holds if the rise of D-F is within
      0.2375–0.2625 in episodes 3 and 13, all four `disk` episodes are detected within 30 s, the data device's mean
      I/O rate over fault minutes 2–5 is not above its baseline mean in any of the four, and D-F has at most 3
      judged-day onsets. Each part is reported on its own.
  11. *Finer windows.* Window k of width w ends at the record with `s` = k·w and begins at the record with
      `s` = k·w − w. Its length is the difference of the two records' `t`; the CPU forms are ÷ (that length × 2 ×
      `clk_tck`). Valid: both records present, the same Cassandra pid, the length within 0.5–1.5 × w, every input
      finite, no counter going back. M-A and M-F are read at the end record; D-F over the window. Consecutive:
      successive k; a missing window ends a run. A window belongs to the table row whose interval holds its end
      second (`g` = (s − 1) div 10) and takes its day from it; windows with no row are in no day. Exposure:
      valid windows × w ÷ 86,400 node-days. Detection times as §4 and §12 point 3, from the end record's `t`.
      Computed on the fault day and the judged days. The onset counts per node and day are committed; the lists
      of the finer windows' onsets stay under `sigphi/tests/out/explore-20/`.
  12. *E10, per form* (§14 point 4): for each of C-S, C-U, C-I, held if with 1-s windows all six CPU episodes are
      detected within 5 s and the judged-day onsets per node-day are more than with 10-s windows.
  13. *§14 point 2.* The eight episodes from `tables/x19`'s code (`x19_ledger.add_measures`, the same windows):
      baseline, first full interval, mean over fault minutes 2–5 and rise of C-S, C-U, C-I and of
      C-S − C-U = (Δcpu_sys − Δproc_st) ÷ K, with the iowait, irq + softirq and own shares beside. "C-I rises as
      C-S does" is read on the rise over minutes 2–5; the difference of the two rises is the change of the
      shortfall. The kill-test archive's `ddelay` and `disk` episodes are in the table file, beside.
  14. *§14 point 3.* From the interval tables: the onset list of `x19` regrouped; then, per day and load level
      (medians per node, lowest to highest node), the quantities the note names and every other numeric column of
      the tables (counters as a rate per second). The screen ranks the columns by the difference between days 2–3
      and days 4–10 at the same node and load level, in units of the spread of the daily medians of days 4–10.
      Whether the tables "explain" the difference is a judgement stated in the report, not a rule.
  15. *The journals.* "The fault tool's own lines" are read as the lines of the tool's sudo call and of its units
      `kt-fault-*` on 27 October. Their start times are given beside `fault_start`; the units' "Consumed … CPU
      time" is given in a table of its own. §14 point 5 says session 2 has nothing to do for that point; nothing
      is computed from it and no expectation is re-read.
- Nothing run, nothing computed. Read only; no cloud. Not pushed.

## 2026-12-08 — EXPLORE-20: the capacity ledger on the raw 1-s records (session 2; exploratory, decides nothing)

- **Script.** `sigphi/tests/x20_ledger_raw.py`, committed alone before its first full run (`e1f69d5`). Deviation from
  the session's order: the commit came after the build and the replication on training days only (confirmatory days
  4–6, kill test shared arm days 2–3); the full build and the full replication ran after it. No raw record of a
  judged or fault day was read before the commit.
- **Builder.** Per-node 1-s tables, one node at a time, detached: confirmatory 244 files and about 870,000 records a
  node, 74–77 s, 0.96 GB peak; kill test 171 files and about 600,000 records, 49–51 s, 0.70 GB. They stay under
  `sigphi/tests/out/explore-20/tables1s/` (git-ignored). The raw files were read only.
- **Replication: passed** on both archives (exact equality with the interval tables on every row of the days used;
  EXPLORE-06's eight ratios to six decimals).
- **Outcome by the go-on rule on the confirmatory archive: go on.** CPU met with C-S (EXPLORE-19); memory met with
  M-F (16.5, 13.7, 12.2, 19.7 s; rise ÷ H 1.0010, 1.0010, 1.0010, 1.0009; 0 onsets on days 7–10); disk met with D-F
  (17.5, 21.0, 19.3, 17.8 s; 0.2499, 0.5001, 0.2499, 0.5002; 0 onsets). The CPU line is written as §14 point 1 has
  it, with the author's reading that C-U is the form to carry forward. Kill test, beside: both arms read "go on"
  with C-U.
- **Expectations.** E8 held. E9 not held by one part (the data device's rate rises by 89 I/Os per s in episode 8).
  E10 not held as read for C-S, C-U and C-I (episode 6 is an alarm at onset with 1-s windows); with the count
  restarted at the onset window all six episodes are detected in 1.3–1.9 s.
- **Finer windows**, judged-day onsets at 1, 2, 5, 10 s: C-S 84, 43, 10, 2; C-U 70, 35, 4, 0; C-I 8,047, 3,018, 815,
  311; M-A 0 at each; M-F 0 at each; D-F 1, 0, 0, 0.
- **§14 point 2.** C-I rises as C-S does in all eight `ddelay` and `disk` episodes. `ddelay`: all system time outside
  Cassandra. `disk`: C-S's rise is 79–95% of fio's own CPU time from the journal.
- **§14 point 3.** Each nominal load level carried about twice the request rate before the runner was re-armed with
  the re-derived capacity file (19 October 07:36:09 UTC, `DAY3.md`); 313 of C-S's 321 onsets on days 2–6 complete
  before it. Not explained: d02 has none.
- **Deviations beside the order of the commit:** the builder also read the other healthy days (reading 1); one
  subcommand (`note2-load`) was added to the script after the first full run, for §14 point 3, and its first version
  had a wrong time conversion that was fixed before use; the generated report and summary are byte-identical when
  regenerated; N is taken from the unit's "Started" line (no "mem: hog" line exists); the units' consumed CPU time
  is given as a share of the two vCPUs (beyond reading 15, marked in the report); one ad-hoc reading of 1-s windows
  around `fault_start` in episodes 1, 4 and 6.
- **Files.** `explore/EXPLORE-20.md`, `explore/tables/x20_*`; no figure. Full outputs in
  `sigphi/tests/out/explore-20/` (git-ignored). Read only on both archives, `ktlib/`, the frozen models, the configs
  and the earlier reports; no cloud. Nothing decided. Not pushed.

## 2026-12-08 — Independent review of EXPLORE-19 and -20 (session 3 of the ledger sessions)

- **Review** (`explore/REVIEW-19-20.md`, `f02e6cd`): a session that took no part in sessions 1 and 2, read-only,
  recomputed the numbers with its own scripts (appended to the review; they import nothing from the reviewed
  scripts or `ktlib`). This entry is written by the closing session, from the review's text; the review changed no
  file but its own.
- **What it read:** the interval tables of all twelve nodes on every healthy day and the fault day; the raw 1-s
  files of the fault day and one judged day of each node; the `kt-fault-*` unit lines of the six nodes' journals.
  Its scripts were written after the reviewed ones had been read and take the reports' readings, so they test the
  code against the plan, not the readings.
- **Result:** every headline number equals the reported one: the go-on rule line by line on the confirmatory
  archive, the kill-test archive per arm, the units' and fio's CPU time, the 1-s rows of the finer windows for C-U,
  M-F and D-F, the request rates of days 2–3 against days 4–10, and 313 of C-S's 321 onsets before the re-arm. The
  committed scripts run again give the saved outputs byte for byte, the dry runs included. The outcome stands: go
  on by the rule.
- **Seven points** (review §4), none changing a number of the rule or an expectation: 1. two digits in
  `EXPLORE-20.md`; 2. the finer windows' fault-day onsets outside the faults are in the tables and not in the
  report; 3. the finer windows' onset lists are not committed; 4. the builder read the hours between the last judged
  day and the fault day; 5. `DAY3.md`'s factor is 2.000 and the day-3 column is a mix; 6. which line ends a unit's
  run; 7. the kill test's N can be read from Mlocked.
- **Not done by the review** (its §8): the other judged days from the raw files, the trade-off grids and E6, the
  tool's sudo lines, the kernel's source.
- Outputs in `sigphi/tests/out/review-19-20/` (git-ignored). Nothing decided. Not pushed.

## 2026-12-08 — PLAN-19-20 closed after the independent review: the author's note §15, errata in EXPLORE-20, the onset lists

- **No analysis was run.** Counts were read from committed tables; files were copied.
- **`explore/PLAN-19-20.md` §15:** the author's note 3 (closing), recorded word for word from
  `/out/SIG-phi_Ledger_Note_3.md`, the text above it unchanged. Outcome by the rule of §5 with notes 1 and 2: go on
  (CPU met with C-S by the rule's letter, memory with M-F, disk with D-F; the author's reading stands that C-U is
  the form to carry forward). It decides only that the capacity-heartbeat proposal gets a design and new runs; no
  registered word, verdict, model, config or report changes. E11 (b) stays "not held": the co-tenant used its quota
  and C-I reads 0.017–0.039 below it; why is not known. The note's numbers were checked against `EXPLORE-20.md`,
  `REVIEW-19-20.md` and `DAY3.md` before the commit and agree.
- **Errata in `explore/EXPLORE-20.md`** (dated section at the top; statements corrected in place and marked):
  - review point 1: §9's "75–86%" reads 75–85%, and §4's "1.4–1.5 MB above N" reads 1.3–1.5 MB;
  - review point 2: a new §7.4 with the finer windows' onsets on the fault day outside the faults, from
    `explore/tables/x20_report.md`. Confirmatory, kill test dedicated, kill test shared: C-U at 1 s 10, 8, 4, at
    2 s 1, 1, 0, at 5 s none; C-S at 1 s 19, 674, 2,082, at 2 s 4, 332, 949, at 5 s 0, 113, 337; D-F at 1 s 0, 0, 1;
    M-A and M-F none; C-I's counts beside. Where they fall is given as the review's reading;
  - review point 5: §10.2's day-3 column mixes both periods; `DAY3.md` gives level × 9,144.59 op/s before the
    switch and level × 4,572.30 after it, a factor of 2.000.
- **Deviations added to `EXPLORE-20.md` §2:** point 8 (review point 4), the builder also read the hours between
  the last judged day and the fault day, and no measure uses them; point 9, the onset lists below.
- **Onset lists committed** (review point 3; the author accepts this as a deviation from rule 7 of the session
  instructions, since they hold onsets and no raw record): the judged-day lists of the finer windows for C-S, C-U,
  M-A, M-F and D-F, taken from `sigphi/tests/out/explore-20/*/healthy/finer_onsets.csv.gz` without C-I's rows:
  `explore/tables/x20_confirm_dedicated_finer_onsets.csv` (249 onsets), `x20_killtest_dedicated_finer_onsets.csv.gz`
  (5,321) and `x20_killtest_shared_finer_onsets.csv.gz` (20,884). The rows per measure and window equal the
  reported counts (C-S 84, 43, 10, 2 and C-U 70, 35, 4 and D-F 1 on the confirmatory archive). M-A and M-F have no
  onset, so no row. C-I's lists stay uncommitted.
- **Review points 6 and 7** are noted and need no change.
- **Left open by the note:** why d02 has no C-S onset on days 2 and 3; whether the kill test's C-S onsets are the
  same request-rate effect; why C-I reads low; compaction was not examined.
- The other tables under `explore/tables/` are as generated and not touched. Read only otherwise; nothing written
  under `results/killtest/`; nothing tagged; nothing decided; no cloud. PLAN-19-20 is closed. Not pushed.

## 2026-12-08 — PLAN-21-22 committed: slowed resources read passively, on the two archives (exploratory; decides nothing)

Session 1 of the slowdown sessions (`/out/SIG-phi_Slowdown_Sessions.md`), Part A. The draft plan
(`/out/SIG-phi_Slowdown_Plan.md`, written outside the repository from the clone at `fbf04f2`) was checked against the
repository and the data on the author's PC and committed as `killtest/results/confirm/explore/PLAN-21-22.md` before
any computation. It follows PLAN-19-20 (closed, `fbf04f2`): the design must choose, for a slowed disk and a slowed
network, between reading the kernel's counters and an active probe.

- **Read for the check:** the header rows of the twelve interval tables and the twelve link tables; one record per
  raw archive at a 10-s boundary, key names only (`d04-20261016T130000.jsonl.gz`, the kill test's
  `d02-20261002T130000.jsonl.gz`); both fault logs; both `faults.json`; the twelve commissioning files; `DAY1.md`,
  `DAY3.md`; `EXPLORE-08`, `-11`, `-14`, `-19`, `-20`; the kernel boot lines of the six nodes and d03's journal lines
  of the fault tool (`confirm-hostinfo-…tar`, `confirm-hostdata-…tar`). Nothing computed.
- **Found:** every path, column and fault parameter as the draft has them; the frozen design's records as quoted.
  The tick rate is 1,000 Hz on the six confirmatory nodes, from BogoMIPS × 500,000 ÷ lpj in the boot lines (no
  `CONFIG_HZ` line exists). The dm-delay table has one delay class. Timeouts are `d_j_cr_read_timeouts` and
  `d_j_cr_write_timeouts`; dropped messages `d_j_drop_mutation` and `d_j_drop_read`. One raw record holds what
  session 2 needs (`tcp`, the nine `tcpx` counters, the `ss` list every 10 s).
- **Corrections (§11):** the header; healthy time per I/O 0.17–0.30 ms, not 0.35 (`EXPLORE-08`); the raw path
  `raw/<node>/`; the wording of the `ddelay` row and of `EXPLORE-19`'s finding; a pointer for the tick. No
  definition, level, minimum, rule or expectation changed.
- **Readings (§12):** 27 points, fixed before any computation. Those that could matter to the rule: the link
  measures take no `ok` (point 6); the day of a slot for R\* (4); the order of the outcomes of a class and the open
  d01 case (13); "set aside" (14); what the replication compares (17).
- No conflict with `SPEC.md`, A10, `PREREG.md`, `CLAUDE_CONFIRM.md` or an earlier plan. Both archives' tables are
  present. Next: `sigphi/tests/x21_slowdown.py`, replicated and committed before its first full run.

## 2026-12-08 — EXPLORE-21: slowed resources read passively on the interval and link tables (session 1; exploratory, decides nothing)

- **Script:** `sigphi/tests/x21_slowdown.py`, committed before its first full run (`17e610b`), not changed since.
  Before that commit, on reference days only: the replication, the reference constants, and dry runs of the fault,
  healthy and report code with the episodes moved onto a reference day (they showed the rules' reference-day onset
  counts; one crash fixed, a column name held twice).
- **Replication passed** on all three arms: episodes equal `faults.json`; `stages._slowed` gives the eight slowed
  records to the last digit; D-T against `f7_primary` on 154,520 rows, N-L against `f11_primary` on 155,508, the
  pair values against `link_rtt` and `link_retrans` on 777,480 link rows, none differing; no duplicate slot.
- **Reference constants:** D\* d01 1.048, d02 0.306, d03 0.175, d04 0.179, d05 0.258, d06 0.181 ms; R\* for 30 of
  30 pairs, 0.142–0.510 ms. Kill test: D\* 0.613–0.969 (dedicated), 0.292–1.226 (shared); R\* 0.215–0.240 and
  1.02–1.39 ms.
- **The rule, confirmatory archive: all three classes "not met", each failing only quiet.**
  - Disk delay: D-S detects in 21.3, 16.1, 21.8, 19.9 s; D-T rises by 0.845, 0.826, 0.853, 0.882 ms; 369 onsets
    on days 7–10 in 21.69 node-days (d01 329, d02–d06 40). D-A: same times, 643 onsets (d02–d06 4).
  - Network delay: N-P 8.2, 16.0, 12.7, 16.9 s; N-PA rises by 1.048, 1.013, 1.045, 0.980 ms; N-P 614 onsets in
    23.54 node-days, N-PA 106.
  - Network loss: N-L 18.2, 26.0, 22.7, 16.9 s; rises 0.278, 0.293, 0.297, 0.291 points; 8 onsets in 21.73
    node-days (5 in repair runs; 3 with the flagged intervals set aside). N-O: rises 0.467–0.498, 22 onsets, all
    in repair runs.
  - Meaning, in the plan's words, for each class: the active probe is the primary measurement and the passive
    reading is carried only to explain a verdict.
- **Kill test (beside):** dedicated arm, network loss met (N-L 0 onsets in 10.44 node-days), disk delay and
  network delay not met; shared arm, nothing met.
- **Expectations:** E1, E2, E4, E5, E9 held; E3, E6, E8 (N-L part), E10, E11, E12 (D-S part), E13 not held; E7 no
  prediction.
- **No deviation.** No raw record read beyond the plan check's one per archive; nothing of EXPLORE-22 run. The
  onset list was gzipped by hand (`tables/x21_onsets.csv.gz`, 21 MB as text).
- Run time and peak memory: replication 59.6 s / 1,322 MB (confirmatory), 19.3–19.6 s / 682 MB (kill test); fault
  day 34.7 s / 599 MB; healthy days 47.0 s / 938 MB; kill-test stages 13.0–37.9 s / 443–490 MB.
- Report `explore/EXPLORE-21.md`, tables `explore/tables/x21_*`, figure `explore/figs/x21_slowdown.png`. Not pushed.

## 2026-12-08 — PLAN-21-22 §13: author's note 1 recorded, after EXPLORE-21 and before session 2 (nothing computed)

- **What.** `explore/PLAN-21-22.md` §13: the author's note 1 of 8 December 2026, word for word from
  `/out/SIG-phi_Slowdown_Note_1.md` (heading levels one lower); the text above it unchanged. Written by the author
  knowing session 1's closing message; `EXPLORE-21.md` itself not read by the author. The numbers of its point 1
  agree with `EXPLORE-21.md` §1.
- **What it says.** The outcome stands as the rule gives it (three classes not met). The §5 line "the active probe
  is the primary measurement" cannot be carried out for loss (a 1-per-second probe meets a lost packet about once in
  200 s at 0.5%); what the design does with the loss reading is the author's decision, outside this plan. Five
  additions to session 2, each exploratory and without a rule: (a) were the judged-day onsets real (latency ratios
  against the 60 slots before, with 1,000 random intervals per node beside); (b) the smallest-`rtt` forms in all 22
  episodes and on the judged days by load, with the smallest `minrtt` per pair beside; (c) why N-P is loud at 5–10%
  load (connections, segments, `rtt`, `rttvar`); (d) what the repair runs retransmit; (e) d04 on 23 October.
- Nothing computed; no script touched. Next: `sigphi/tests/x22_slowdown_raw.py`, built on the reference days,
  replicated, committed before its first full run.

## 2026-12-08 — `sigphi/tests/x22_slowdown_raw.py` committed before its first full run (session 2; nothing read on a judged or fault day)

- **Script.** Two parts: the builder of per-node tables (1-s rows of `dm-0`, `loop0`, `vda`, `tcp`, the nine `tcpx`
  counters; and, per pair of successive socket lists, one row per outgoing internode connection) and the analysis
  (`replicate`, `finer`, `retrans`, `conn`, `real`, `loud`, `d04`, `report`). ktlib and `x21_slowdown.py` are called,
  never edited. Self-test on made-up records: the link rows rebuilt equal `ingest.link_intervals`'s.
- **Built before this commit: the reference days only** (confirmatory 4–6, kill test 2–3), one node at a time,
  detached: 17–34 s and 430–642 MB per node.
- **Replication on the reference days passed on all three arms** (`replication-*-ref.json`): every interval-table row
  has its boundary pair; the six columns of §8 item 2 equal row for row (confirmatory 25,918 rows per node); the 1-s
  differences summed over an interval's seconds equal the table; the link rows rebuilt from the socket lists equal the
  link tables (129,590 per confirmatory node; 34,562 and 34,558 per kill-test node), none on one side only.
- **Dry runs before this commit, on the reference days only** (`--dry`: the reference days stand in for the judged
  days, the episodes are moved back five days onto a reference day): every stage ran. They showed reference-day
  numbers of every stage, the additions included. The 10-s windows rebuilt from the raw records give x21's
  reference-day onset counts (D-S 237, N-L 2; kill test 190, 4 and 387, 378), and `real` finds x21's reference-day
  onsets (237, 458, 410, 69).
- **Readings taken, fixed here before any judged or fault day is read.**
  1. *Days built:* the reference days, the judged days and the fault day. Days 2–3 of the confirmatory archive are
     not built; the per-connection forms are given on the judged and the reference days.
  2. *Replication (§8 item 2):* the difference between successive boundary records against the table's column,
     exactly; beside it the 1-s differences summed where all records of the interval are present. The link rows are
     rebuilt as `ingest.link_intervals` builds them and compared on every (target, `g`) of the days built: `rtt_ms`
     within a relative 10⁻⁹, the counts exactly, and no row on one side only. One difference fails it.
  3. *Finer windows (§8 item 3):* a window is valid with both end records present, the same pid and device, a length
     of 0.5 w to 1.5 w and its minimum (100 w I/Os; 500 w segments). D\* is session 1's constant. The day, load level
     and flags of a window are those of the table row that holds its end second. Exposure: valid windows × w ÷ 86,400.
     The 10-s windows are rebuilt from the raw records as a check on session 1. Detection: the end of the second
     window of the first run inside the fault, minus `fault_start`. Every episode of a node is run for both measures.
  4. *What the retransmissions are (§8 item 4):* the differences of the `tcpx` counters over the same boundary pair
     as the table row; shares pooled as sums over the intervals in which N-L is valid. For E16, "more than half of the
     retransmitted segments" is ΣΔTCPLossProbes ÷ ΣΔRetransSegs above 0.5 in every load-level row of the six nodes
     pooled on the judged days (the idle row apart). N-F is valid where N-L is valid and its counters are finite.
  5. *The round trip per connection (§8 item 5):* the smallest `rtt` among the pair's connections that are in both
     lists and sent a segment. A pair value is usable as in §3. R\* is rebuilt the same way on the reference days.
     x21's own fault-day and healthy-day code is run on it unchanged.
  6. *Note 1 b:* the smallest `minrtt` among the same connections, as N-PA (the peers' view; N-SA beside) against its
     own reference. "Risen by 0.5 ms": the first valid interval wholly inside the fault whose value minus the baseline
     mean is at least 0.5 ms; the time is its `t1` minus `fault_start`.
  7. *Note 1 a:* the latency over an onset is Σ total ÷ Σ count over the valid intervals of its whole run; the 60
     slots are those before the run's first interval. Valid: `ok` true and a count above 0. The random intervals:
     1,000 per node, among its judged-day rows with `ok` true outside every run of the four rules, each as a run of
     one interval; one generator seeded with the config's `detection.seed` (4242), nodes in the arm's order.
  8. *Note 1 c:* the onsets whose completing interval is at load level 5 or 10; every interval of the run; all five
     monitors. The random intervals: 1,000 over the six nodes pooled, among non-idle judged-day rows at level 5 or 10
     outside every N-P run; a generator of its own with the same seed.
  9. *Note 1 d:* the split of an onset is over the intervals of its run. The comparison for the outgoing bytes: the
     same node's judged-day intervals at the same load level, not idle, not in repair.
  10. *Note 1 e:* the D-S onsets of d04 on day 7 (session 1: all 20 lie on 23 October UTC).
  11. *Scope:* additions a, c, d and e are run on the confirmatory archive; b, as item 5 extended, on both.
- Next: build the judged days and the fault day, replicate on them, then run in the order of the sessions page.

## 2026-12-08 — EXPLORE-22: slowed resources read passively on the raw 1-s records, with the five additions of note 1 (session 2; exploratory, decides nothing)

- **Changes no outcome of §5.** The three classes stay "not met" on the confirmatory archive.
- **Built** after the script's commit (`ae75f3b`): the judged days and the fault day, one node at a time, detached
  (40–90 s and 0.7–0.9 GB per node). **Replication on every day built passed on all three arms** (42 s and 2.9 GB
  on the confirmatory archive). The 10-s windows rebuilt from the raw records give session 1's detection times and
  judged-day onsets exactly.
- **Finer windows (confirmatory).** D-S at 1, 2, 5, 10 s: detection 0.9–1.8, 3.3–4.1, 6.1–9.9, 16.1–21.8 s;
  judged-day onsets 2,054, 969, 482, 369. N-L: 1.7–2.2, 2.9–4.7, 7.7–13.2, 16.9–26.0 s; onsets 617, 188, 20, 8.
- **What the retransmissions are.** On the judged days 99.5% of the retransmitted segments are tail-loss probes
  (0.661 at 5% load, 0.966–1.000 at every other level); in the `net` faults fast retransmissions are 0.22–0.25% of
  the segments, from zero. N-F: 0 onsets on the judged and reference days, rise 0.216–0.238 points, detection
  28.2, 116.0, 22.7, 26.9 s (the level 0.2% is at the edge of its size).
- **The round trip per connection** (the smallest `rtt` per pair): N-P at 2 and N-PA at 0.4 ms have 0 onsets in
  23.54 judged node-days; detection 18.2, 16.0, 12.7, 16.9 s; N-PA rises by 1.011–1.017 ms; no rule of the form
  fires in a control or on another node. Read after the mean had failed; no rule of the plan; decides nothing. On
  the kill test: dedicated arm the same (0 onsets, 13.6–21.1 s); shared arm not quiet (1,593 onsets).
- **E14, E15, E16 held.**
- **Additions.** (a) disk onsets go with slower local reads (median ratio 1.53; random 0.98), round-trip onsets with
  none (1.01). (b) `minrtt` steps by 0.9 ms only 268–303 s into the fault. (c) at 5–10% load a pair has two sending
  connections; the busy one's `rtt` swings (median 5.0 × R\* in the onsets, 1.17 in random intervals), the other
  reads 0.8 × R\*; the smallest is at or above 2 × R\* in 0.6% and 0.2%. (d) in repair runs fast retransmissions
  are 0.028% of the segments against 0.00004%, outgoing bytes 1.2 times; all 22 N-O onsets and 5 of N-L's 8 lie
  there; the two trough onsets have no internode retransmission and 17–20 times the usual outgoing bytes. (e) d04's
  20 onsets of 23 October are bursts of slow writes (2.4–10.4 ms) on `dm-0`, `loop0` and `vda` alike.
- **One line of the script changed after its first full run** (disclosed in the report's §2): the column `NO_pct`
  of the per-onset table was 100 times too large. The stage was rerun on all three arms; every other output file is
  byte for byte the same.
- Run time and peak memory of the stages: confirmatory 30–219 s and 0.8–3.5 GB; kill test 15–115 s and 1.3–1.6 GB.
- Report `explore/EXPLORE-22.md`, tables `explore/tables/x22_*`. No figure (the plan asks for none). The 1-s tables,
  the connection rows of addition c and d04's 1-s rows stay under `sigphi/tests/out/explore-22/`. Not pushed.
