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
