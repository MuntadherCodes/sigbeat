# Implementing amendment A10, section 12: plan

**Plan only.** Written 12 October 2026, after A10 was committed (`4e64338`). No code has changed. Work packages
(WPs) run in order; each one ends with its tests and the kill-test reproduction check (section 2). Nothing here
provisions anything or costs money. The terraform step is `plan` only.

## 1. Principles

- **The kill test stays reproducible.**
  - Every change to frozen code (`ktlib/`, `bin/`, `node/`) sits behind a setting whose default is the kill test's
    behaviour.
  - Defaults live in the code, not in `config/killtest.yaml`. That file is never edited: `stages.config_hash`
    covers the whole config, so adding even a default key would change the frozen config hash.
  - New settings are registered in `ktlib/config.py` as *optional* switches: validated when present, and given the
    kill-test value when absent. The existing `SWITCHES` must be present, and stay so.
- **The confirmatory settings live in their own files:**
  - `config/confirm.yaml`;
  - a new Terraform profile, `infra/terraform-confirm/`;
  - new Ansible vars, `infra/ansible/vars/confirm.yml`;
  - a separate work dir, `results/confirm/work/`.
- **Archive checks come first.** The three checks on the kill-test archive (A10 12.3) are WP1–WP3. The centring fix
  can fail its acceptance and fall back to a ridge, which would change WP4 onward, so it is settled before anything
  depends on it.
- **Single-threaded, detached and logged.** Every long laptop job runs single-threaded (BLAS variables at 1),
  detached, under a memory cap, and writes each unit when it is done (A10 9.8). Each run is logged in
  `results/confirm/LOG.md`.

## 2. How the kill test is proven to still reproduce

A harness, `results/confirm/tools/reproduce_killtest.py`, sits outside the hashed code paths. It works on a
temporary copy of `results/killtest/work/` and never writes to `results/killtest/`. It runs with the current code
and the untouched `config/killtest.yaml`.

| # | Check | Pass condition | Time |
| --- | --- | --- | --- |
| R0 | `config_hash(load('config/killtest.yaml'))` | equals `frozen/model.json` `meta.config_sha256` (no key was added to the kill-test config) | s |
| R1 | Existing tests (`pytest tests/`) | pass unchanged; existing tests are never edited, only added to | min |
| R2 | Freeze rebuild: `stage_freeze` logic on days 2–3 with the frozen `choose.json` | every curve, model, threshold, reference and coefficient equals `frozen/model.json` (exact; volatile `meta` keys excluded) | ~20 min |
| R3 | Verdict: `stage_verdict(days 4–7, write=False, deviation="A10 reproducibility check")` | equals the committed `stages/verdict.json` exactly: 0 status differences, 0 numeric differences (also reported at 1e-9). Excluded: `time`, `git`, `issues`, `deviation`, `frozen` | ~17 min (EXPLORE-02 V2: 482 + 521 s) |
| R4 | Faults: `stage_faults(day 8)` into the copy | equals the committed `stages/faults.json` and `final.json` the same way | min |
| R5 | Ingest, only in WPs that touch `ingest.py` | re-ingesting days 2–8 into the copy gives byte-identical interval and link tables | ~30 min |

- **The deviation string is expected.** R3 and R4 need `--deviation`, because the code hash changes with any edit
  (`check_frozen`). The harness passes a fixed string; the check itself is the comparison.
- **Baseline first.** WP0 runs R0–R4 on today's unchanged code, which proves the harness itself. After that they
  run at the end of every WP, R5 when ingest changes, and once more before the tag.
- **Failure handling.** A failure stops the WP; the change is fixed, not the expectation.
- **Logging.** Each run's result is logged with the commit hash it ran at.

## 3. Work packages

Sessions are rough working sessions of this kind (a few hours each, including detached runs).

### WP0: Guardrails and baseline (1 session)

- **Changes:**
  - With the user's go, activate the working rules (`CLAUDE_CONFIRM.md`, section 5): move the file to `killtest/`
    and add a line to the repository's `CLAUDE.md` pointing to it. Proposed here, not yet in force.
  - Tag the end of the kill test (`killtest-final` at `4e64338`), with the user's go.
  - Create `results/confirm/{LOG.md,tools/}` and the reproduction harness.
  - Extend `tools/backup.sh` to also copy `infra/terraform-confirm/terraform.tfstate`; `tools/` is not hashed.
- **Files:** `results/confirm/tools/reproduce_killtest.py`, `results/confirm/LOG.md` and `tools/backup.sh`.
- **Tests:** R0–R4 pass on unchanged code. That proves the harness.

### WP1: Centring fix and its acceptance check (A10 12.3, first item; 1–2 sessions)

- **Changes:**
  - `curves._centre_offsets` gains `analysis.centring: solve | bin_means | ridge` (default `solve`, today's
    behaviour), plus `analysis.centring_ridge` (default unused).
  - `bin_means` uses the smooth bin means, today's fallback, for every unit.
- **Acceptance script** (`results/confirm/tools/centring_acceptance.py`), on the kill-test archive. It covers every
  continuous unit of the frozen model and of model A (F2, F3, F7, LINK, D7), against A10 section 8:
  - (a) no neighbouring-bin offset jump above 0.5 log units;
  - (b) on units whose old fit had no jump ≥ 0.5, the fitted values move less than 0.01 log units at every bin
    centre.
- **If (b) fails:** the ridge is tried, with its strength as the smallest that passes, chosen on fit quality only
  (A10 section 8).
- **If neither passes:** stop and report before the tag, as A10 requires.
- **Tests:** unit tests for each mode; R0–R4 (default `solve`).

### WP2: Old-centring dry run (A10 12.3, second item; 0.5 session)

- **What it is:** R2–R4 run with the WP1 code and `centring: solve`. A10's "must reproduce the frozen verdict
  exactly, as V2 did" is exactly R3 = 0 differences. Logged as its own entry.

### WP3: Sensitivity re-run (A10 12.3, third item; 1 session, about 1 h detached)

- **Run:** the kill test with `centring: bin_means` (or the ridge chosen in WP1), all else frozen:
  - choices from the frozen `choose.json`;
  - freeze on days 2–3;
  - verdict on days 4–7;
  - faults on day 8.
- **Where it goes:** `results/confirm/sensitivity/` (a work-dir copy), with a labelled report. It changes nothing in
  `results/killtest/`.
- **Tests:** none beyond its own run. It must not touch the committed stage files; checked by `git status`.

### WP4: Days, roles and the field set as settings (2–3 sessions)

- **Day roles:**
  - The literal days in `stages.py` (about 20 sites: `[2]`, `[3]`, `[2, 3]`, `days=[2, 3]`, and the
    `sorted(set([2, 3] + …))` in verdict) become a `days:` block. Defaults: curve days `[2]`, reference day `3`,
    final training days `[2, 3]`, first test day `4`.
  - `confirm.yaml` sets curve days `[4, 5]`, reference day `6`, final `[4, 5, 6]` and test days `7–10`.
  - The sealing rules in `bin/kt ingest`, `stage_freeze._sealed_breach` and the power stage read the same block.
- **No choice step:** a `kt choose --fixed` mode (or a `choice: fixed` setting) writes `choose.json` from the config:
  peer variants for F2, F3, F7 and D7, no knee, nothing tried on data.
- **CUSUM set:** `CUSUM_FIELDS` becomes `analysis.cusum_fields`, defaulting to the kill test's nine. The confirm
  list is F2, F3, F4, F5, F7, D7, F10, F11 and LINKR. LINK is still computed and judged as report-only, at the
  same per-CUSUM budget, outside Φ_slow and the gate.
- **Tests:**
  - a synthetic pipeline test with a three-day-shift config;
  - sealing tests for days 7–10;
  - R0–R4.

### WP5: Fields and the power rule (1–2 sessions)

- **D7:** a new field, latency per I/O on `loop0` (`sl`, `fields._disk(iv, cfg, "sl", "rw")`), with a peer variant.
- **Peer minimum:** `peer_transform` gains `analysis.peer_min` (default 1, today's behaviour; confirm 3). Below the
  minimum, the interval gives no evidence.
- **A5's rule** is used as is (`peer_rule: node_interval`).
- **`kt power`:** simulates A5's per-node rule on the arm's six nodes (`oc.bias_pass_prob(peer=True)`), with
  t = 3 training and k = 4 test days, for reporting. It also feeds A10's undecided rule: between becomes undecided
  where power < 0.9.
- **Tests:**
  - peer-minimum unit tests;
  - a power test against run 29's table (t = 3, k = 4 gives F7 0.954 and F3 0.072 from the same inputs);
  - R0–R4.

### WP6: Checks, real faults, reports (2–3 sessions)

- **Detection:** `checks.detection`'s hard-coded `W = 60` becomes `analysis.detection.window_s` (default 600;
  confirm 1200). The window and the contiguity requirement both follow it. The go and kill medians in
  `confirm.yaml` are 600 s.
- **Real faults:**
  - Pooling at 60% and 85% replaces the fixed "60% pools n02 and n03" (`_fault_summary`).
  - The single-level list becomes a setting (default large CPU and disk delay; confirm large CPU only).
  - **The shift window ends 300 s after onset** (`real_faults.shift_end_s`; default: fault end, today's
    behaviour). Without this, a 15-minute fault would give minutes 2–15, not A10's minutes 2–5.
  - T_D is censored at 900 s.
- **Slowed-node ground truth for disk delay and memory:** the 90% moving-block interval of the local read-latency
  change, from Jolokia (EXPLORE-05's `q5_jolokia.py`, moved into `ktlib`). Gated and ungated results are reported
  side by side.
- **T_D per episode:**
  - measured by the judged field and by any field;
  - "alarm at onset" fields are excluded;
  - summarised with Kaplan–Meier, censored at 15 minutes.
- **Attribution (A10 section 6):** a new descriptive stage, `kt attribution`, with a confusion matrix by fault type.
- **Reports:**
  - every field against the old 2-minute line;
  - the knee variants with s* chosen on day 6 by the plan's rule;
  - the exploratory CPU analysis on bins ≤ 50% and its power;
  - per-node disk use with merge times;
  - the hourly cross-node F3 correlation;
  - the burn-in residuals against the final curves;
  - the contention vda − loop0 split.
- **Tests:**
  - unit tests per check;
  - a synthetic fault-day test with 15-minute windows (shift window, pooling, T_D censoring);
  - R0–R4.

### WP7: Runner, gate, node scripts, probes (2–3 sessions)

- **Episode table:** `episodes.py`'s fixed 18-per-arm matrix becomes a config table: 22 episodes, targets fixed in
  `confirm.yaml`, each node with exactly two fault types. Windows are 5 + 15 + 10 minutes (15 after memory
  episodes).
- **Gate:**
  - `gate.phi_from_frames` gains a `target` filter: the target node's own CUSUMs plus the monitors' LINKR CUSUMs to
    it. Peer fields still need every node's frames.
  - A gate crash is logged with its exit code and stderr tail, separately from "φ ≥ 1" (A10 9.2; see section 4,
    item 3).
- **Client output:** each episode gets its own file (a unique step id per episode), with its wall-clock start
  logged. After episode 2, the runner checks that episode 1's file is still there (9.3).
- **Code check on c0** (9.1): at the tag, a manifest of SHA-256 for every tracked file under `bin/`, `ktlib/`,
  `node/` and `config/` (`results/confirm/CODE_MANIFEST.sha256`). `kt-faults` refuses to start if c0's files
  differ. This is the 8–9 October lesson.
- **fio logs:** `node/kt-fault.sh disk` gains per-interval logs (`--write_iops_log`, `--write_lat_log`,
  `--log_avg_msec=10000`) when `KT_FIO_LOG_DIR` is set. Unset, it behaves as today.
- **Contention-sizing probe:** `kt-probe contention`, the day-1 probe of A10 section 7. At 60% load it tries 25%,
  50% and 75% of IOPS, 5 minutes each, and keeps the lowest that raises local read latency ≥ 25%; otherwise 75%,
  flagged.
- **Sync and capture:**
  - `kt-sync` copies a day only after its last hourly raw file has closed (9.5).
  - `system.compaction_history` is captured daily with `/opt/cassandra/bin/cqlsh` (9.5).
  - Readers take their time window from the data (9.4; LESSONS 2026-10-10 run 26).
- **Tests:**
  - `test_tools_dryrun.py` extended: `kt-faults run --dry-run` with `confirm.yaml`, the gate in dry-run mode, a
    crash-logging test, the per-episode file check, `kt-fault.sh` dry runs with and without `KT_FIO_LOG_DIR`, and
    the probe in dry-run mode;
  - R0–R5.

### WP8: Infrastructure, profile and plan only (1–2 sessions)

- **Terraform:**
  - `infra/terraform-confirm/` is copied from `terraform-killtest/`.
  - It defines six c2-2vcpu-4gb nodes (d01–d06), w1 s-4vcpu-8gb and c0 s-1vcpu-2gb.
  - It writes its own `ssh_config`, inventory and `hosts.json` (it must not overwrite the kill test's
    `infra/ssh_config`).
  - `confirm.tfvars.example` is included.
- **Ansible:**
  - `vars/confirm.yml`: the 25 GiB loop file, swap off, the commitlog cap and 5 M partitions.
  - `check-vars.yml` takes the node count per arm from the vars instead of `length == 3`.
- **Free dry runs:**
  - `terraform -chdir=infra/terraform-confirm init` and `plan -var-file=confirm.tfvars` (no `-out`, so no token
    lands in a file). Claude may run the plan; the user runs any apply.
  - `ansible-playbook --check --syntax-check` style runs are the user's, since `ansible-playbook` is denied to
    Claude.
- **Tests:** the plan shows exactly 8 droplets of the right sizes at $0.509/h; inventory and `hosts.json` templates
  are tested on the plan's outputs.

### WP9: End-to-end dry run and the tag (1–2 sessions)

- **Synthetic run:** a full synthetic run with `confirm.yaml` (`kt synth` → ingest → power → fixed choice → freeze
  → verdict days 7–10 → faults day 11 → attribution → report). It covers the gate and fault runner in dry-run
  mode, and the sealing refusals for days 7–10.
- **Pre-flight checks** (A10 section 9) as a `kt preflight` checklist, run dry: manifest, gate logging,
  per-episode files, reader windows, sync rule and cqlsh capture, nodetool exemption, IP vs `ssh_allow_cidrs`
  (`tools/do-check.sh`), the token expiry date, and analysis settings.
- **Final checks:** R0–R5 and the full test suite.
- **Tag:** with the user's go, tag `confirm-prereg`, then `tools/backup.sh`. Provisioning is a separate go.

**Total:** about 13–19 sessions.

## 4. Section 12: risky, unclear or unnecessary

1. **Risky: the day-role refactor (WP4).** About 20 literal day lists in `stages.py`, plus sealing in `bin/kt`. It
   is the change most likely to break reproduction quietly. R2–R4 after WP4 are the guard, and synthetic tests
   cover the new roles.
2. **Risky: the real-fault shift window.** The code's window is "fault start + 60 s to fault end". With 15-minute
   faults, that would silently become minutes 2–15. A10 says minutes 2–5. This plan adds an explicit end.
3. **Unclear: gate crash (9.2).** A10 says a crash "never counts as φ not below 1", but not what it counts as.
   Proposal: retry 3 times at the normal poll; then start the episode, flagged `gate_crashed` (distinct from
   `gate_flagged`), with the reason. To be fixed in `confirm.yaml` before the tag.
4. **Unclear: the undecided rule's power input.** A10: "the sample-size rule, re-run on the training days' noise".
   Proposal: day 6's residuals against the days 4–5 curves (the threshold reference), the per-bin SD, ρ and
   cross-node r of the primary, six nodes, A5's rule, t = 3 and k = 4. Fixed in `confirm.yaml` before the tag.
5. **Unclear: LINK as report-only.** "Reported only" needs thresholds to report alarms at all. Proposal: same
   per-CUSUM budget, judged and reported, never in Φ_slow, the gate or attribution.
6. **Risky: centring acceptance (b).** "< 0.01 log units at every bin centre" may fail on units with jumps under 0.5
   but well above zero (frozen d02 F3: 0.38). That would push to the ridge and its tuning. WP1 runs first for this
   reason.
7. **Risky: the contention-sizing probe.** A single 5-minute window per level is noisy; EXPLORE-05's shared latency
   intervals were wide. It adds about 1 h on day 1. It decides only a control's size, so a wrong pick costs
   little.
8. **Possibly unnecessary: the knee-variant report** (s* on day 6 by the plan's rule). It adds a choose-like stage
   for a report-only result. Dropping it would be a deviation from A10, so it stays unless the user decides
   otherwise.
9. **Risky: one load generator for six nodes.** w1 drives twice the kill test's per-arm load; the resize to c-4 is
   pre-agreed. The calibration on day 1 decides; the guard is unchanged.
10. **Note: the frozen-model code-hash check.** Every kill-test re-run after WP1 needs `--deviation`, because the
    code hash changes. That is expected and only means "code differs". The harness's exact comparison is the proof.

## 5. Working rules for this phase

Proposed as `CLAUDE_CONFIRM.md` (next to `CLAUDE_KILLTEST.md`); text in `results/confirm/CLAUDE_CONFIRM.md`. Not
in force until the user activates it (WP0).
