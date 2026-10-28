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

## Step 4: verdict commit

Commit `6032600`. Backup: `/out/sigphi-experiment-20261027T080633Z.bundle` (107 commits) and both Terraform states.

## Step 5: before the fault run (08:06–08:07 UTC, read only)

| Check | Result |
| --- | --- |
| Frozen model on c0 | `3235309dd477…` |
| `kt-faults*` units on c0 | none; no `faults/` folder yet |
| kt-health | all healthy, rc 0; age 0 on all six, jmx True; disk 61–62%, free 16.9–19.6 GB |
| w1 | kt-runner inactive/dead, no kt-runner process, no cassandra-stress; `capacity-dedicated.json` `d72529f1…` |
| `kt-fault.sh status`, d01–d06 | cpu, mem, disk inactive; qdisc fq_codel; dm-delay 0 ms; fio file absent; no revert timers |
| `KT_DISK_IOPS` d04, d05 | 33172, 36960 = the day-1 baselines (`fio/d04-fio-baseline.json` 33,172.91, `d05-…` 36,960.98; DAY1.md:302–303 33,172 and 36,960). `kt-fio-baseline.sh` writes the integer part. DAY10.md's "33,173 and 36,961" are a rounding error in the plan, not a mismatch: the values on the nodes match the day-1 record exactly. Author (27 Oct): going ahead was right; for the rest of the day, stop on anything unexpected that is not clearly a mistake in our own notes |
| nodetool | none used |

## Step 6: fault run started

- **Started:** 08:07:20 UTC, from c0:
  `systemd-run --unit=kt-faults -p KillMode=mixed -p TimeoutStopSec=600 -p StandardOutput=append:…/faults/kt-faults.out
  -p StandardError=append:…/faults/kt-faults.out /usr/local/bin/kt-faults --config /opt/sigphi/killtest/config/confirm.yaml
  run --hosts /opt/sigphi/killtest/hosts.json --work /opt/sigphi/results/confirm/work --day 11`
- **Unit:** active/running, MainPID 59869, `NRestarts=0`, `Restart=no`, `KillMode=mixed`, `TimeoutStopUSec=10min`.
- **`kt-faults.out`:** "code matches results/confirm/CODE_MANIFEST.sha256"; the clean start gave revert-all rc=0 on all
  six (08:07:20–08:07:23); stop-hold matched nothing (its three lines).
- **On w1:** the episode-1 hold, `… hold --arm dedicated … --level 60 --seconds 2940 --tag ep1 --day 11 --seq 9001`.
- **Episode 1 (d01, net, 60%):** load start 08:07:24; settle 08:07:24–08:09:25 (seq 5001, 120.4 s); gate 08:09:25–08:24:49
  (seq 5002, 924.2 s): timed out, so the episode is flagged `gate_flagged`. No gate crash (no `faults.jsonl` until the
  episode's record). Expected fault 08:29:49–08:44:49 and episode end about 08:54:49. At 08:25 on w1 the hold was
  running, and `d11-s9001.out` had 1,066 `total,` rows at 2,743 op/s (= 60% × 4,572.30). kt-health: all healthy.

## Step 7: after episode 2 started (09:11–09:13 UTC, read only)

- **kt-faults.out:** "[dedicated] episode 1 net 60% on d01: done (gate timed out, flagged)", then "[dedicated] episode
  1's client output is still there: /var/lib/sigphi-kt/runner/dedicated/stress/d11-s9001.out". The episode's hold stop
  sent SIGTERM to group 1073751; nothing was left running and no SIGKILL was needed.
- **faults.jsonl, episode 1** (complete):
  - `fault` net, `params` ["1", "0.5"], node d01, 60%, client output `…/d11-s9001.out`;
  - `gate_flagged` true, `gate_wait_s` 924.2;
  - `baseline_start` 08:24:49.3, `fault_start` 08:29:51.8, `fault_end` 08:44:54.1 (902.3 s), `recovery_end`
    08:54:54.1 (600.0 s). The 2.5 s between the end of the baseline and `fault_start` is the ssh call.
- **c0 step log** (`runner/dedicated-faults/steps.jsonl`), seq 5001–5005: settle 120.4 s, gate 924.2 s, baseline 300.0 s,
  fault 904.8 s, recovery 600.0 s.
- **w1:**
  - `d11-s9001.out` is 1,812,988 bytes (08:54) and has 2,846 `total,` rows, time 1.0–2,846.0 s. Every row has
    errors 0. The largest max latency is 536.3 ms, in the first row (JVM start). There is no closing summary
    (killed), as on 17 Oct.
  - seq 9001 in `steps.jsonl`: rc −15 (the hold stop, as on 17 Oct), 08:07:25–08:54:57, achieved/offered 0.99986
    (2,743.0 of 2,743.4 op/s), loadgen CPU 0.209, worst interval 141.6 ms, `p99_ms` and `errors` null (no summary).
  - `d11-s9002.out` exists (654,832 bytes at 09:12).
- **Episode 2 (d03, ddelay, 60%):** settle 08:54:58–08:56:59; gate 08:56:59–09:12:27 (927.9 s): timed out, flagged.
  No `gate_crash` in `faults.jsonl`.

## Stall analyses (b) and (a), test days (load-generator stalls, reported only)

Run on the laptop during the fault run, after the registered verdict (`6032600`). The fault run was only read from c0.
Free memory before each job: 14.5 GB available. These results decide nothing; the registered verdict stands.

### (b) Masked verdict

- **Job:** `results/confirm/tools/stall_verdict.sh` (as `stall_freeze.sh`: single-threaded BLAS, 10 GB cap), log
  `logs/stall-verdict-2026-10-27.log`. It ran 09:13:28–10:00:04: rc 0, 2,795 s, peak RSS 7,737 MB. Checked on the ingest
  process: BLAS variables 1, address space 10,240,000,000, 1 thread.
  `stall_mask_rerun.py verdict --windows stalls-d4-8.json stalls-d8.json stalls-d9.json stalls-d10.json` (unchanged),
  then `compare --out results/confirm/stalls/compare.json`.
- **Mask:** 42 windows. Each node: day 4 19 intervals, day 5 0, day 6 17 (as in the masked freeze), day 7 102, day 8
  72, day 9 72, day 10 0. For d01, usable −84/−65/−52 and fa_set −94/−72/−65 on days 7/8/9 (`stall_mask.json`).
- **`work-stall/stages/verdict.json`:** `issues` [], model `ddb2b899…` (the committed masked freeze), test days
  [7–10], git `2fccfea` clean. x100 equal to the registered `ingest.json` on all six. Warnings: the same types and
  counts as the registered verdict (divide by zero in log ×8, ConstantInputWarning ×1).
- **Result:** every field has the same word as the registered verdict, and the resource roll-up is the same.

| Field | Registered | Masked | Key numbers, registered → masked |
| --- | --- | --- | --- |
| F2 | conditional | conditional | node bias 0.273 → 0.268 Δ₀; implied 10.12 → 10.50 |
| F3 | kill | kill | implied at +70% h 16.33 → 16.84; T_D 50% 730 → 750 s |
| F4 | go | go | R ub 0.7226 → 0.7229 |
| F5 | go | go | cost at ub 2.29 → 2.28 |
| F7 | kill | kill | implied 35.78 → 33.03; at +70% h 10.78 → 9.82; noise 1.082 → 1.066 |
| D7 | kill | kill | node bias 0.299 → 0.190 Δ₀; noise 1.105 → 1.033; implied 41.14 → 22.50; at +70% h 8.15 → 1.77 |
| F10 | go | go | no counts |
| F11 | go | go | R ub 1.0434 → 1.0428; k2 ub 1.111 → 1.082 |
| LINKR | go | go | R ub 1.0478 → 1.0477; k2 ub 1.424 → 1.430 |
| LINK (reported only) | kill | kill | implied 614.3 → 615.2 |

### (a) Alarms in stall windows, days 7–10

- **Run:** `stall_alarms.py test --windows stalls-d4-8.json stalls-d8.json stalls-d9.json stalls-d10.json --out
  results/confirm/stalls/alarms-d7-10.json`, detached with the same caps, log `logs/stall-alarms-d7-10.log`. It ran
  10:01–10:02: rc 0, 62 s, peak RSS 2,310 MB.
- **Check:** `issues` [], so every unit's exposure, k2, k3 and frozen_alarms equal `verdict.json`'s `fa.per_unit_test`.
  Model `3235309d…`; `verdict.json` `9edeabba…`; git `2fccfea` clean. Same warning types.

| Field | Alarms in windows | Exposure in windows (intervals) |
| --- | --- | --- |
| F2 | 0 of 87 | 1,380 of 197,714 |
| F3 | 0 of 70 | 1,380 of 197,714 |
| F4 | 0 of 30 | 1,386 of 197,831 |
| F5 | 4 of 133 | 1,386 of 197,831 |
| F7 | 2 of 95 | 1,377 of 197,359 |
| D7 | 0 of 104 | 1,379 of 197,327 |
| F10 | 0 of 0 | 1,386 of 197,815 |
| F11 | 53 of 518 | 1,386 of 197,815 |
| LINKR | 10 of 579 | 6,928 of 989,029 |
| LINK (reported only) | 8 of 887 | 6,896 of 988,433 |

- F11's 53 alarms in windows fall in 11 windows, 1–6 nodes each, on days 7–9. None fall on day 10, which has no
  windows.
- LINKR's 10 fall in 6 windows; 5 of them in one, 25 Oct 03:32.
- Per-link rows are in `alarms-d7-10.txt`, and every alarm with its time is in `alarms-d7-10.json`.

## Step 8: end of the fault run and fault-day sync (28 Oct, 09:37–09:39 UTC)

- **End of the run** (c0, read only):
  - `kt-faults`: inactive/dead, `Result=success`, `ExecMainStatus=0`, `NRestarts=0`.
  - `faults.jsonl`: 22 `"event": "episode"` lines, each with `recovery_end`; the last one 27 Oct 22:43:11 UTC.
  - `kt-faults.out`: no ERRORS line; final revert-all rc=0 on d01–d06 (22:43:17–22:43:20); the final stop-hold matched
    nothing.
  - 0 gate crashes. 9 of 22 gates timed out and were flagged (ep 1, 2, 5, 7, 9, 12, 18, 19, 21; 902–936 s). The other
    13 passed in 4.8–328.5 s.
- `kt-fault.sh status` on d01–d06: cpu, mem and disk inactive; qdisc fq_codel; dm-delay 0 ms; fio file absent.
- **w1:** no cassandra-stress, no kt-runner.
- **kt-sync** `--day-end 2026-10-27 23:00 --dest /opt/sigphi/results/confirm --captures`: rc 0, 1,716 raw files, 2 step
  logs, raw 2.7 GB. `/opt/sigphi/results/killtest` absent on c0. Laptop kill-test count 0 before and after.
- **rsync dry run** (`--exclude work/`):
  - new: 27 raw files per node (27 Oct 06:00 – 28 Oct 08:00; kt-sync copies every closed hour), `faults/`,
    `runner/dedicated-faults/`, six `compaction_history-d0x-20261028T093748.csv`;
  - grown: `df-d01…d06.jsonl`, `runner/dedicated/steps.jsonl` and `runner/dedicated/health.jsonl`. Each laptop copy
    is a byte prefix of c0's.
  - Then the rsync: rc 0. Each node has 24 hourly files for 27 Oct.
- **Stress outputs:** 3,434 on the laptop = w1's, including `d11-s9001…9022` (`.out` and `.log` each).

## Step 9: kt faults and the report (28 Oct, 09:39–10:09 UTC)

- **Job:** `results/confirm/tools/faults.sh` (verdict.sh's caps and peak-RSS wrapper; DAY10.md step 9's stage
  order), `nohup setsid`, log `results/confirm/logs/faults-2026-10-28.log`. Before it: 14.8 GB available. Checked once
  on the ingest: BLAS variables 1, 1 thread, `Max address space` 10,240,000,000.

| Stage | rc | Time | Peak RSS |
| --- | --- | --- | --- |
| ingest days 2–11 | 0 | 1,208 s | 8,454 MB |
| faults | 0 | 78 s | 2,161 MB |
| attribution | 0 | 2 s | 125 MB |
| reports | 0 | 434 s | 2,548 MB |
| report | 0 | 34 s | 1,828 MB |

- **Uncommitted data files at the start.** The job's start line reads `dirty=8`. These were the eight files the
  step-8 sync had grown, all data and no code. Their SHA-256 now equals c0's, and their mtimes are before the
  start (09:39:55), so they did not change after the run began:

  | File | mtime (UTC) | SHA-256 (first 16) |
  | --- | --- | --- |
  | `captures/df-d01.jsonl` | 28 Oct 09:37:50 | `5f2a945671be64cd` |
  | `captures/df-d02.jsonl` | 28 Oct 09:37:52 | `fd12e4eea20c5be8` |
  | `captures/df-d03.jsonl` | 28 Oct 09:37:54 | `4685bb3c9046f577` |
  | `captures/df-d04.jsonl` | 28 Oct 09:37:56 | `eaf1379d0f433fa4` |
  | `captures/df-d05.jsonl` | 28 Oct 09:37:57 | `67448639f9d8d659` |
  | `captures/df-d06.jsonl` | 28 Oct 09:37:59 | `ed30de0358ce3ee5` |
  | `runner/dedicated/health.jsonl` | 27 Oct 22:43:14 | `4691153c18451ff4` |
  | `runner/dedicated/steps.jsonl` | 27 Oct 22:43:14 | `878f2bf918563ae4` |

  The stage files record no git state.
- **Checks:**
  - `faults.json`: `issues` [] and deviation null.
  - Every episode's windows are in the data: 29–30 baseline and 23 fault samples per unit, and no empty unit.
  - `ingest.json`: the diff adds day 11 to the day lists only.
  - `ingest_log.jsonl`: one new line, days 2–11, `unsealed` false.
  - `final.json` was written twice, by attribution and by reports. `stages/history/final-1793181682.json` equals it
    apart from `time` and `previous_runs`.
- **Warnings** (the same types as in step 3):
  - `RuntimeWarning: divide by zero encountered in log` ×14 (pandas `arraylike.py:402`);
  - `ConstantInputWarning` (`curves.py:49`) ×1.
- **Report:** `CONFIRM_REPORT.md`, kept exactly as the frozen code wrote it. It contains four labels left over from
  the kill test, and it does not list the CPU models. Both are corrected in
  [`CONFIRM_REPORT_ERRATA.md`](CONFIRM_REPORT_ERRATA.md).

**Real faults** (`faults.json` `summary.dedicated`). Lines (`analysis.real_faults`):
- continuous fields: go at lower bound ≥ 1.0 Δ₀, kill below 0.75 Δ₀;
- count fields: go at ≥ ×3.0, kill below ×1.82.

The stage gives one word per fault and field, not one per load.

| Fault : field | 60%: shift (lb), T_D | 85%: shift (lb), T_D | Word |
| --- | --- | --- | --- |
| net : F11 | ×9.18 (×8.68), 6 s | ×12.35 (×11.69), 7 s | go |
| net : LINKR | ×1.29 (×1.18), – | ×0.96 (×0.87), – | kill |
| ddelay : F7 (reported only; H-DISK not confirmed) | 6.00 Δ₀ (5.86), 31 s | 6.13 Δ₀ (6.05), 32 s | go |
| cpu : F3 | 1.08 Δ₀ (0.62), 760 s | 2.95 Δ₀ (2.37), 794 s | between |
| cpu_large : F3 (60% only) | 4.42 Δ₀ (3.68), 646 s | – | go |

- **`final.json`:**
  - H-NET confirmed, by F11. LINKR's final word is "kill (real faults: net:LINKR)", so H-NET's healthy part, met by
    F11 and LINKR, is confirmed through F11 only.
  - H-DISK not confirmed.
  - Finals: F2 conditional; F3, F7, D7, LINKR, LINK kill; F4, F5, F10, F11 go.
  - Network kept (F10, F11).
- **LINKR's first real-fault test.** The kill test had no LINKR real-fault check (`AMENDMENT_A10.md:63`), so this run was its first.
  - A likely reason it barely moved: the net fault is netem on the target's VPC interface (`kt-fault.sh:118`,
    `tc qdisc replace dev $KT_IFACE root netem`, `iface: eth1`).
  - A root qdisc on eth1 delays and drops only the target's outgoing packets. Retransmits are counted by the
    sending side, so they rise on the target's own connections, which F11 counts (×9.2 and ×12.3).
  - The peers' links to the target lose ACKs only, so their retransmits change little.
  - This is an explanation, not a tested result.
- **Memory-episode side check on F3** (field 3 should not move): 0.75 Δ₀ (ep 19, d02, 60%), 2.01 Δ₀ (ep 20, d06,
  60%), 1.54 Δ₀ (ep 21, d02, 85%), 0.97 Δ₀ (ep 22, d06, 85%). The stage gives no word for this check.

**T_D** (`td_summary`; Kaplan–Meier medians; line 600 s):

| Fault | Judged field: median, censored, within line | Any field: median, censored, within line |
| --- | --- | --- |
| net | 7 s, 0/4, 4/4 | 7 s, 0/4, 4/4 |
| ddelay | 32 s, 0/4, 4/4 | 32 s, 0/4, 4/4 |
| cpu | 794 s, 2/4, 0/4 | 128 s, 0/4, 2/4 |
| cpu_large | 646 s, 1/2, 0/2 | 56 s, 0/2, 2/2 |
| disk | –, 4/4, 0/4 | 661 s, 2/4, 1/4 |
| mem | –, 4/4, 0/4 | 734 s, 2/4, 1/4 |

**Attribution** (descriptive, `attribution.json`):
- net 4/4 correct (network 4);
- ddelay 4/4 (disk 4);
- disk contention 0/4 (2 undetected, network 2);
- cpu_large 0/2 (network 2);
- cpu 2/4 (cpu 2, unattributed 1, network 1);
- mem 1/4 (2 undetected, memory 1, network 1).

## Step 10 (c): fault day, load-generator stalls, reported only (28 Oct)

`stall_rule.py` has not changed since `52c2cbc`. It ran with `--days 11 --faults results/confirm/faults/faults.jsonl`
and gave rc 0:
- 22 steps (the holds, day 11 seq 9001–9022), 0 missing outputs;
- 0 flagged steps, 0 windows and 0 events (0 before and 0 after the TSC switch);
- **episodes overlapping a window: none.**

The output is `results/confirm/stalls/stalls-d11.json` and `.txt`. A second run to the scratchpad gave an identical
file.

## Step 11: data archive (28 Oct, 10:19–10:29 UTC)

- **Before the tar:**
  - Final `kt-sync --captures` at 10:19 UTC (compaction history through cqlsh, no nodetool): rc 0, 1,722 raw files.
    `/opt/sigphi/results/killtest` absent on c0.
  - rsync after a prefix check of the six grown `df-*.jsonl`: rc 0. It added six
    `compaction_history-d0x-20261028T101913.csv` and the 28 Oct 09:00 raw file per node.
  - Stress outputs: 3,434 = w1's. Laptop kill-test count 0.
- **Copies outside the repository, `~/confirm-archive/` (1.7 GB):**
  - `nodes/d0x/cassandra-logs/`: each node's `/opt/cassandra/logs` (27 files each, equal to the node's count);
  - `w1/sigphi-kt/`: w1's `/var/lib/sigphi-kt` (3,467 files = w1's);
  - `w1/sysstat/`: 18 files = w1's. It starts at `sar19`/`sa20`; earlier days had been rotated away on w1;
  - `w1/journal-kernel.txt`: `journalctl -k -b 0`, from boot (16 Oct 11:43:14), 617 lines;
  - `c0/journal-kt-faults.txt`, `c0/faults/` (`faults.jsonl`, `kt-faults.out`), and `c0/work/` (frozen model,
    `config.json`, `ingest.json`).
- **Archive:** `/out/confirm-data-20261028T102458Z.tar`
  - 6,027,786,240 bytes;
  - SHA-256 `0cb2b9c469b86ba800ea9db37f6cd3a51590e9255170005aed0f679a3122fadb`;
  - 9,015 files plus `MANIFEST.sha256` (SHA-256 of every file), 9,016 entries.
- **Contents:**
  - From `results/confirm/`: `raw/`, `runner/` (stress outputs and `dedicated-faults/` included), `faults/`,
    `captures/`, `fio/`, `work/`, `work-stall/`, `stalls/`, `logs/`, `figs/`;
  - from `results/confirm/` also `CONFIRM_REPORT.md`, `CONFIRM_REPORT_ERRATA.md`, `CODE_MANIFEST.sha256`,
    `freeze-inputs.sha256`, `hosts.json`, both capacity files and the five probe files;
  - all of `~/confirm-archive/`.
- **Check:**
  - Extracted to the scratchpad: `sha256sum -c` OK on all 9,015 files, then the extraction was deleted.
  - The copy in `/out` has the same SHA-256 as the original, `/home/kt/confirm-data-20261028T102458Z.tar`.
- **Committed with this section:** the 12 data files of the final capture (six compaction-history CSVs and six
  `df-*.jsonl`).

## Final checks before the teardown (28 Oct, 10:35–10:45 UTC)

- **Repository:**
  - working tree clean; `git fsck` rc 0 (one dangling blob, no errors);
  - HEAD `cecefc3`; `cd4f39f`, `7897008`, `cecefc3`, `6032600` and `ed2f42f` present;
  - tags `killtest-prereg` `f7cdc0e…`, `killtest-final` `e14ef35…` (→ `8891204`), `confirm-prereg` `d32e399…`
    (→ `9082566`).
- **Bundle** `/out/sigphi-experiment-20261028T103207Z.bundle`:
  - `git bundle verify`: complete history;
  - a clone in the scratchpad has HEAD `cecefc3` and the three tags equal to the repository's;
  - SHA-256 `0e629fe0f1794d8ba95209047cd128701769c978397cd10ed9ef2b9fba8d3f39`.
- **Data archive** `/out/confirm-data-20261028T102458Z.tar`: SHA-256 `0cb2b9c4…3122fadb` (equal to step 11's), 9,016
  file entries.
- **Pre-destroy state** `/out/terraform-confirm.tfstate.20261028T103207Z`: serial 4, the 14 resources (8 droplets, the
  VPC, the firewall, the project and three local files), byte-identical to `infra/terraform-confirm/terraform.tfstate`.
- **Last host capture, for the planned d01 exploration** (read only; `~/confirm-archive/final-hostinfo/<host>/`):
  - From d01–d06, w1 and c0: `lscpu`, `uname -a`, `lsblk`, `free -m`, and `journalctl -k -b 0` (each from the
    16 Oct 11:43 boot). Every command gave rc 0.
  - CPU models, as recorded: d01 8168; d02, d05 8280; d03, d04, d06 8358; w1 and c0 "DO-Regular".
  - Archive `/out/confirm-hostinfo-20261028T104332Z.tar`: 604,160 bytes; SHA-256
    `8f600104f0418f31d0e4193e3f63febc5ee3fa111ed63e6f1a8fcf90256a7088`; 40 files plus `MANIFEST.sha256`.
  - Test extraction: `sha256sum -c` OK. The `/out` copy's hash equals the original's,
    `/home/kt/confirm-hostinfo-20261028T104332Z.tar`.
- **Host data the laptop did not have** (author's go, 28 Oct; read only; `~/confirm-archive/final-hostdata/<host>/`):
  - **`sysstat/`, d01–d06:** each node's `/var/log/sysstat`. 18 files each, but d06 has 17: it lacks `sar19`,
    already rotated away on d06. Binary `sa20`–`sa28` are on all six. Each count equals the node's.
  - **`etc-sigphi-kt/`, d01–d06:** `collector.json` and `fault.env`.
  - **`journal-full.txt`, d01–d06, w1 and c0:** `journalctl -b 0 -o short-iso-precise`, one boot per host, from the
    16 Oct 11:43 boot to 28 Oct 10:57–10:58 UTC. 29,114 lines on w1 to 75,283 on d02.
  - Every copy gave rc 0.
  - Archive `/out/confirm-hostdata-20261028T105821Z.tar`: 157,542,400 bytes; SHA-256
    `ee677fac94f53cd66b99d0ac47f73aeab4a0634ee20562ebc97e4bff03ed0887`; 127 files plus `MANIFEST.sha256`.
  - Test extraction: `sha256sum -c` OK. The `/out` copy's hash equals the original's,
    `/home/kt/confirm-hostdata-20261028T105821Z.tar`.
  - Nothing else that the report or a later analysis could need is left only on the droplets. The open 28 Oct 10:00
    `.part` raw files are after the test.

## Teardown (28 Oct, author's token window)

- **What the author did:**
  - `terraform -chdir=infra/terraform-confirm plan -destroy -var-file=confirm.tfvars -out=confirm-destroy.plan`:
    "0 to add, 0 to change, 14 to destroy".
  - `apply confirm-destroy.plan`: "Apply complete! Resources: 0 added, 0 changed, 14 destroyed."
  - Order: the three local files, then the firewall and the project, then all 8 droplets (about 22 s), then the VPC.
  - The plan file is deleted, no other `.plan` files are left, and the token is unset.
  - On the DigitalOcean website: no sigphi-confirm droplets, VPC, firewall or project, and no volumes or snapshots.
- **Destroyed (14):**
  - droplets c0, d01–d06 and w1 (lon1);
  - VPC `sigphi-confirm-lon1` (10.131.0.0/20);
  - firewall `sigphi-confirm`;
  - project `sigphi-confirm`;
  - `local_file` `config/hosts-confirm.json`, `infra/ansible/confirm-inventory.ini` and `infra/ssh_config_confirm`.
- **Finish:** `infra/terraform-confirm/terraform.tfstate` last written at **2026-10-28 11:11:13 UTC** (14:11 UTC+3).
  Checked here:
  - the state has serial 6 and 0 resources; `state list` prints nothing;
  - no `.plan` file is in `infra/terraform-confirm/`.
- **Generated files:**
  - The three files were untracked (git-ignored, `.gitignore:32–34`), so `git status` stayed clean and nothing was
    restored.
  - Their content survives in `results/confirm/hosts.json` (committed, byte-identical to `config/hosts-confirm.json`)
    and in the pre-destroy state copies `/out/terraform-confirm.tfstate.20261028T103207Z` and `…105840Z`.

**Cost (an estimate until the DigitalOcean invoice).**
- lon1: from 16 Oct 11:42:51 to 28 Oct 11:11:13 UTC, 287.47 h. The finish time is the state's last write. The apply
  log shows the whole destroy took about 26 s and the droplets were gone a second or two before that write, so it
  overstates the cost by at most a few seconds.
- Rates are DigitalOcean's `price_hourly` from the state.

| Size | Count | $/h each | $/h | Cost |
| --- | --- | --- | --- | --- |
| c2-2vcpu-4gb (d01–d06) | 6 | 0.06994 | 0.41964 | $120.64 |
| s-4vcpu-8gb (w1) | 1 | 0.07143 | 0.07143 | $20.53 |
| s-1vcpu-2gb (c0) | 1 | 0.01786 | 0.01786 | $5.13 |
| **lon1 total** | **8** | | **0.50893** | **$146.30** |
| fra1 detour (w1, c0; 16 Oct 11:20:46 to about 11:42:30, 0.36 h; DAY1.md) | 2 | | 0.08929 | $0.03 |
| **Total** | | | | **about $146.34** |

The morning estimate was about $145 (decision (c)). The VPC, firewall and project are free.
