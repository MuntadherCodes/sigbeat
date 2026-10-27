# Confirmatory test (A10), day 11: fault day, Tuesday 27 October 2026

From `killtest/` on the laptop, from the usual network. Steps are DAY10.md's "Tuesday 27 October" list.

## Author's decisions this morning

- (a) The fault run starts as a transient systemd unit with no `Restart=` (DAY10.md step 6): yes. Before step 6, show
  from the code that stopping the unit still lets kt-faults revert every fault and stop the holds, and how the run is
  watched.
- (b) Report name `results/confirm/CONFIRM_REPORT.md`: agreed.
- (c) Cost, rechecked: $0.509 an hour from 16 Oct 11:43 UTC to a Wednesday-morning teardown is about $145.
- The stall-analysis (a) script is written, tested on the reference day (day 6) only and committed before the sealed
  days are opened. The verdict (step 3) waits for a go.

## Step 1: day-10 sync (06:53–06:55 UTC, copy only)

- Laptop kill-test count (`find results/killtest -newermt '2026-10-16 00:00' | wc -l`): 0 before and after.
- **kt-sync on c0** (06:53): `--day-end` 26 Oct 21:00, `--dest /opt/sigphi/results/confirm --captures`: rc 0, 1,554 raw
  files, 1 step log, raw 2.4 GB. `/opt/sigphi/results/killtest` absent on c0.
- **rsync dry run** (`--exclude work/`): 84 hourly files (14 per node, 26 Oct 16:00 – 27 Oct 05:00), six
  `compaction_history-d0x-20261027T065338.csv`, and grown `steps.jsonl` and `df-d01…d06.jsonl`. `repairs.jsonl` had not
  grown. The laptop copies of the 7 grown files are byte prefixes of c0's (SHA-256 of c0's first n bytes). Then the
  rsync: rc 0.
- **Day 10 complete** (names and step labels only): 24 hourly files per node, `d0x-20261025T210000` to
  `d0x-20261026T200000`; 189 day-10 steps, seq 0–188, contiguous; the last step in `steps.jsonl` is day 10 seq 188 (rc 0,
  errors 0, achieved/offered 1.0000).
- **w1** (read only): `kt-runner` `ActiveState=inactive`, `SubState=dead`, `Result=success`, `NRestarts=0`; no
  cassandra-stress.
- **Stress outputs** from w1: 3,390 files on the laptop = w1's count. Git-ignored.

## Step 2: day-10 stall windows

`python3 -I results/confirm/tools/stall_rule.py --steps results/confirm/runner/dedicated/steps.jsonl --stress
results/confirm/runner/dedicated/stress --days 10 --out results/confirm/stalls/stalls-d10.json` (unchanged since
`52c2cbc`; stdout in `stalls-d10.txt`; a second run to the scratchpad gave an identical file): 188 steps (the idle
trough step has no output), 0 missing outputs, **0 windows**, 1 event (d10-s050, after the TSC switch, not flagged).

Commit `b4a6d9d`. Backup: `/out/sigphi-experiment-20261027T065533Z.bundle` (105 commits) and both Terraform states.

## Stall analysis (a): script and reference-day test (load-generator stalls, reported only)

`results/confirm/tools/stall_alarms.py`, written today before any test day is opened. It changes nothing in `ktlib/`,
`bin/` or `results/confirm/work/` and writes only its `--out` file and the `.txt` beside it.

- **Alarm:** the start of a frozen-threshold excursion, `cusum.excursions(phi, h / ln 10)` on the deployed CUSUM, as
  `excursion_counts` has it (`frozen_alarms`). Its interval is the row where phi first reaches h.
- **In window:** the row's 10-s interval has t0 < close and t1 > open for a stall window. This is
  `stall_mask_rerun.py`'s overlap rule. A link m>t uses t's interval.
- **Exposure:** rows with a finite CUSUM increment (as `excursion_counts`); exposure in windows counts those in a window.
- **reference mode** (day 6): the freeze's path, `stages._freeze_field`: the curve of days 4–5, day-6 residuals, the
  frozen models. Every unit's exposure, k2, k3 and frozen_alarms must equal the frozen model's `ref.excursions`, or the
  issues are listed and it exits 2.
- **test mode** (days 7–10): `judge_field`'s path: the frozen curves and models. It refuses until `stages/verdict.json`
  exists, was judged with the same model and has the same test days. Its counts must equal `verdict.json`'s
  `fa.per_unit_test`.

**Day-6 run** (06:59:02–06:59:37 UTC): `stall_alarms.py reference --windows
results/confirm/stalls/stalls-d4-8.json --out results/confirm/stalls/alarms-d6.json`, detached (nohup setsid,
single-threaded BLAS checked in the process environment, `ulimit -v` 10,000,000 checked in `/proc/<pid>/limits`, 1
thread), log `results/confirm/logs/stall-alarms-d6.log`. rc 0, 35 s. `issues` [] (every unit of every field matches the
frozen `ref.excursions`), model `3235309d…`, config `c0e220c3`, git `b4a6d9d` clean (the script itself was not yet
committed). Day 6 has two stall windows (d6-s157, 16:12:05–16:13:22; d6-s165, 17:29:33–17:30:41).

| Field | Alarms in windows | Exposure in windows (intervals) |
| --- | --- | --- |
| F2 | 0 of 19 | 102 of 49,329 |
| F3 | 0 of 20 | 102 of 49,329 |
| F4 | 0 of 13 | 102 of 49,417 |
| F5 | 0 of 23 | 102 of 49,417 |
| F7 | 0 of 13 | 87 of 49,082 |
| D7 | 0 of 18 | 87 of 49,076 |
| F10 | 0 of 0 | 102 of 49,445 |
| F11 | 6 of 145 | 102 of 49,445 |
| LINKR | 4 of 105 | 508 of 247,217 |
| LINK | 0 of 295 | 506 of 247,029 |

The 10 alarms in windows all lie in the 16:12:05–16:13:22 window (d6-s157): F11 on all six nodes at 16:12:10; LINKR
d01>d03, d04>d03, d04>d06 at 16:12:10 and d03>d02 at 16:13:10. None in the 17:29 window. Per-link rows are in
`alarms-d6.txt`.

**Test-mode smoke test** (scratchpad only, not committed, not a result): `run("test", …)` on day 6 with a stub verdict
ran every field through `judge_field`'s path without error. Day 6 is a final-training day, so its counts are in-sample.
Its only issues were the expected unit-set mismatches against the empty stub.

Days 7–10 (`stall_alarms.py test --windows stalls-d4-8.json stalls-d8.json stalls-d9.json stalls-d10.json --out
results/confirm/stalls/alarms-d7-10.json`) run only after the registered verdict, with a go (DAY10.md step 10).

## Before step 6: what stopping the unit does, from the code

- **SIGTERM path** (`bin/kt-faults`):
  1. `on_signal` (:325–328) sets `ABORT`.
  2. `ArmRun.sleep` (:126–131) checks it every second or less and raises `KeyboardInterrupt`.
  3. The episode's `finally` (:260–265) runs `kt-fault.sh revert-all` on the episode's node, then `stop_load`, and
     appends the episode record.
  4. `run()` (:276–280) starts no further episode; `go()` swallows the interrupt (:343–349).
  5. `main` joins the thread and runs `revert_all` (:353, :282–295): `kt-fault.sh revert-all` on all six nodes, then
     `remote.stop_hold` on w1. `stop_hold` sends SIGTERM to the hold's process group and SIGKILL after 30 s; it was
     tested on 17 Oct (DAY1.md:592–598).
- **On the node**, `revert-all` (`node/kt-fault.sh:141–148`):
  - stops the cpu, mem and disk units;
  - disarms the net and ddelay revert timers;
  - deletes the root qdisc;
  - sets dm-delay to 0.

  It leaves the fio file, which only `cleanup-disk` removes.
- **Without kt-faults:** every fault unit has `RuntimeMaxSec`, and net/ddelay have revert timers, both at
  `KT_FAULT_MAX_S` = 1,500 s (`dead_man_s`). So a fault ends by itself even after a SIGKILL. The hold on w1 does not:
  it runs to its `--seconds` (2,940 s) unless `stop_hold` or revert-all runs.
- **Two gaps in the DAY10.md step-6 command** (systemd 255 on c0, `DefaultTimeoutStopUSec=1min 30s`):
  - *KillMode.* The default `control-group` sends SIGTERM to every process in the unit: the in-flight `kt gate` or ssh
    child dies with the main process. A killed gate (rc −15, not 3) is logged as a `gate_crash`. A killed ssh fault
    start raises `RuntimeError` and ends with `ERRORS` and rc 1. The `finally` and the final `revert_all` still run, in
    new processes.
  - *Stop timeout.* Clean-up is the in-flight call, then one or two `stop_hold` (up to 30 s each), then seven
    revert-all ssh calls. This can approach 90 s, after which systemd sends SIGKILL to everything left.
  - **Proposed:** add `-p KillMode=mixed -p TimeoutStopSec=600`. SIGTERM then goes to kt-faults only, its children
    finish, and the clean-up has 10 minutes. This changes the recipe, so it needs the author's go.
- **Exit status.** After an abort, kt-faults returns 0 when no error was raised, so `Result=success` /
  `ExecMainStatus=0` does not by itself mean the run finished. Step 8 also checks 22 episode lines in `faults.jsonl`,
  each with `recovery_end`. The aborted episode's record is appended without `recovery_end`.

## Author's approvals for steps 6 and 8 (27 Oct, with the go for step 3)

- Step 6: `systemd-run` gets `-p KillMode=mixed -p TimeoutStopSec=600` in addition to DAY10.md's command.
- Step 8: besides `Result`/`ExecMainStatus`, check 22 `"event": "episode"` lines in `faults.jsonl`, each with
  `recovery_end`.

## Step 3: registered verdict, days 7–10

- **Before:** `git status` clean (`798b031`). `kt status`: ingested [2–6], frozen yes, verdict "-". `model.json`
  `3235309dd477…` = `model.sha256`.
- **Job:** `results/confirm/tools/verdict.sh` (DAY10.md's template plus the env and limit echo and the peak-RSS wrapper
  of `stall_freeze.sh`), run with `nohup setsid` and logged to `results/confirm/logs/verdict-2026-10-27.log`. Checked
  once on the ingest process: the three BLAS variables are 1, `Max address space` is 10,240,000,000 and it has 1
  thread.

| Stage | rc | Time | Peak RSS |
| --- | --- | --- | --- |
| ingest days 2–10 | 0 | 1,321 s (07:15:42–07:37:43) | 7,742 MB |
| verdict days 7–10 | 0 | 1,273 s (to 07:58:56) | 2,324 MB |

- **Checks after the job:**
  - `verdict.json`: `issues` [], `model_sha256` `3235309d…`, `test_days` [7, 8, 9, 10], git `798b031` clean, ci 0.9,
    reps 1,000, deviation null.
  - `ingest.json`: the diff changes only `intervals`, `days` and `links`; x100 is unchanged on all six. Each node has
    77,743–77,744 intervals.
  - `ingest_log.jsonl`: one line, days 2–10, `unsealed` false.
  - `refit_differs` [] on every field.
- **Warnings** (the freeze's types, DAY7.md §7):
  - `RuntimeWarning: divide by zero encountered in log` ×8;
  - `ConstantInputWarning` (`curves.py:49`) ×1.

**Words, from `verdict.json`** (`arms.dedicated.fields.<f>`):

| Field | Word | Check results |
| --- | --- | --- |
| F2 | conditional | bias between (node max 0.273 Δ₀); noise go 0.985; FA between (implied 10.1 > 2.0; k2 ub 1.334 ≤ 1.972); detection go (25%: 380 s) |
| F3 | kill | bias between (node max 0.836 Δ₀); noise go 0.992; FA **kill** (implied at +70% h 16.3 > 1); detection **kill** (50%: 730 s > 600 s) |
| F4 | go | counts go (cost at ub 0.006 ≤ 11.4); FA go |
| F5 | go | counts go (cost at ub 2.29); FA go (k2 ub 2.317 ≤ 3.695; implied 0.147) |
| F7 | kill | bias between (node max 0.360 Δ₀); noise go 1.082; FA **kill** (implied 35.8, at +70% h 10.8 > 1; d01 211); detection go (25%: 90 s) |
| D7 | kill | bias between (node max 0.299 Δ₀); noise between 1.105; FA **kill** (implied at +70% h 8.1; d01 237); detection go (25%: 100 s) |
| F10 | go | counts go (R 0 [0, 0]: no counts on days 6–10); FA go (ratio n/a: 0 excursions on day 6) |
| F11 | go | counts go (R 1.030 [1.016, 1.043], cost at ub 2.39); FA go (k2 ub 1.111 ≤ 3.188; implied 0.151) |
| LINKR | go | counts go (R 1.035 [1.022, 1.048], cost at ub 2.26); FA go (k2 ub 1.424 ≤ 2.751; implied 0.141) |
| LINK (reported only) | kill | bias between (node max 0.517 Δ₀); FA **kill** (implied 614, at +70% h 244) |

The roll-up printed: cpu kept (F2, F4), memory kept (F5), disk dropped, network kept (F10, F11, LINKR). Under A10
section 4, a resource is confirmed only after its real-fault check.

Stall analyses (a) days 7–10 and (b) not run (author's instruction).

## Author's notes for the record (27 Oct, with the go for steps 4–6)

- `CONFIRM_REPORT.md` uses A10's words: nothing is "kept" or confirmed until the fault checks are in. H-DISK is not
  confirmed (F7-rel kill); H-NET's healthy part is met by F11 and LINKR.
- d01's F7-rel and D7-rel alarms are not examined now. They are examined after the fault-day report, as a labelled
  exploratory analysis with expectations written down first; it decides nothing.
- Step 9 keeps the 10 GB cap and checks free memory first. If the ingest hits the cap, it is re-run with a higher cap
  after free memory is checked.
