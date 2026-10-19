# Confirmatory test (A10), day 3 (burn-in): 2026-10-18 21:00 – 2026-10-19 21:00 UTC

## 100% re-derived and the runner switched (author's decision, 19 October)

The rule, the result and the reasons are in `AMENDMENT_A10.md`, Deviations, 19 October 2026 (commit `dbf6f47`). The
day-2 analysis behind it is in `DAY2.md`. No nodetool was run, and nothing on the nodes changed.

### Before the switch

- **Rule result** (day-2 and day-3 load steps up to 06:02 UTC; 255 steps; repair and idle trough left out; the 255 run
  to day-3 seq 67, ended 06:34:03, see the wording addition of 19 Oct evening in `AMENDMENT_A10.md`):
  - L = 0.50: 22 steps at 50%, worst p99 96.4 ms.
  - First failures at 55% and 60%.
  - New 100% = 4,572.30 op/s.
- **x100 fallback check** (`tools/x100_fallback_check.py`, `day2-checks/x100_fallback_check.json`): ALL PASS, so
  option b was used: there is no `x100` in the capacity file.
- **Files on w1** (07:13 UTC):
  - `/var/lib/sigphi-kt/capacity-dedicated-day1.json`: a `cp -p` of the day-1 file, SHA-256 `96538a5d…`.
  - `/var/lib/sigphi-kt/capacity-dedicated.json`: the new file (root:root 644), SHA-256 `d72529f1…`, equal to the
    committed one.
- **`kt-runner plan` on w1** (`--config …/confirm.yaml plan --arm dedicated --day 3|4`):
  - 189 steps per day.
  - The output is identical with the new and the day-1 file: plan reads only `hotspot_pct` (20 in both) and prints
    neither times nor rates.
  - Times checked as 2026-10-17 21:00 + (day − 2) × 24 h + `offset_s`:
    - all 69 day-3 steps logged by then match their logged `planned_start`, `planned_end` and `level_pct` exactly;
    - their logged `offered_rate` equals level × 9,144.59 (69 of 69);
    - steps are contiguous, and day 3 ends 19 Oct 21:00:00;
    - day 4 starts 19 Oct 21:00:00 with buffer 50% (new 2,286.1 op/s), then block 30% at 21:16 (1,371.7), then
      block 60% at 21:24 (2,743.4).
  - From the switch on, each rate is level × 4,572.30.
- **Day 3's repair** is seq 165 at **16:44 UTC** by the plan, not 19:44 as assumed in the instruction. The switch came
  well before either.
- **kt-health on c0** (07:16): all healthy, 263 steps logged, 10 steps under the achieved guard (day 2: 8; day 3:
  seq 28 and 34).

### The switch

| Time (UTC) | What |
| --- | --- |
| 07:34:00 | Seq 70 (trough 5%, old rate) ends and is logged. Seq 71 (idle, 07:34–07:44) begins |
| 07:34:14 | Check: seq 70 is the last record; no cassandra-stress, no java on w1 |
| 07:34:20 | `systemctl stop kt-runner` |
| 07:35:50 | The stop returns: the runner was in `time.sleep` for the idle step and did not exit on SIGTERM, so systemd sent SIGKILL after `TimeoutStopUSec` 90 s. The unit ended with `Result=timeout`. Afterwards PID 29653 was gone, no kt-runner, cassandra-stress or java process was running, and there was no STOP file. No load ran at any point (idle step) |
| 07:36:09 | `systemctl reset-failed kt-runner`, then re-armed with the identical command line (the same `--capacity` path, now the new file). New main PID 191046 |
| 07:36:10 | The new runner joins seq 71 (idle) |
| 07:44:00 | Seq 71 is logged once, from the new runner: start 07:36:10, end 07:44:00, offered 0. Seq 72 (diurnal 55%) starts on time with cassandra-stress `fixed=2515/s` |
| 07:44:45 | kt-health on c0: all healthy; 10 steps under the guard |
| 07:49:03 | Seq 72 is logged: planned and actual start 07:44:00, offered 2,514.76 op/s (55% × 4,572.30), achieved 2,514.99, ratio 1.0001, p99 25.3 ms, errors 0, loadgen CPU 0.251 |

The re-arm command line, unchanged from `DAY1.md`:

```
systemd-run --unit=kt-runner -p Restart=on-failure /opt/sigphi/killtest/bin/kt-runner --config /opt/sigphi/killtest/config/confirm.yaml run --arm dedicated --hosts /opt/sigphi/killtest/hosts.json --capacity /var/lib/sigphi-kt/capacity-dedicated.json --start 2026-10-17T21:00:00Z --days 2 3 4 5 6 7 8 9 10
```

**The split step.** Seq 71 (idle) is the step in progress at the switch. The old runner wrote nothing for it, because
SIGKILL came before the end of its sleep. The new runner logged it once, from 07:36:10. So `steps.jsonl` has one
seq-71 record that starts 130 s late. There is no duplicate record and no load step was cut.

**Old and new scale.** Day-3 steps up to seq 70 ran at the day-1 100% (9,144.59 op/s). Steps from seq 72 on run at
4,572.30 op/s, as do days 4–10.

**The fault day** uses the new value. `kt-faults` starts every hold with w1's
`/var/lib/sigphi-kt/capacity-dedicated.json` (`bin/kt-faults:152–159`), which is now the new file. c0's copy under
`/opt/sigphi/results/confirm/` is updated by the next `kt-sync`; no code reads c0's copy on the fault day.

## Evening check (19 October, 19:31–19:40 UTC, before day 4)

Read-only. No nodetool, nothing on the nodes changed; node access was only `kt-sync` (no `--captures`, no `--day-end`)
from c0, rsync to the laptop (kill-test checks: c0 folder absent, laptop count 0). Scripts in the laptop scratchpad,
using `tools/day2_metrics.py`; collector data 07:44–19:00 (the 19:00 hourly file was still open).

- **Load steps since the switch** (seq 72–179, `runner/dedicated/steps.jsonl`): 107 load steps at 5–95%, plus the
  repair. None under 0.98 (lowest ratio 0.9981, seq 80 at 81% and seq 162 at 90%); none with p99 at or above 100 ms
  (highest 85.3 ms, seq 153, spikes 95%; per level: 50% 31.0, 80% 55.0, 90% 62.4). Errors 0, rc 0, loadgen CPU at
  most 0.408. `health.jsonl` has no warning after day-3 seq 34.
- **Peak CPU busy per node** (step windows from start + 60 s): d01 0.530 (seq 159, 95%), d02 0.655 (seq 159), d03
  0.784 (seq 162, 90%), d04 0.689 (seq 174, 95%), d05 0.757 (seq 153, spikes 95%), d06 0.750 (seq 168, 80%). CPU
  models unchanged.
- **d01's late samples:** none. The `late` counter stays at 921 from 06:59 to 18:59; no gaps in the 1-s records on
  any node, no sample over 1 s.
- **Top merges since the switch** (`jmx.cp_bytes` step of about 8.5 GB, live disk 9.4–10.6 GB → 3.0–4.0 GB):
  d05 08:29, d04 10:41, d01 09:47, d02 10:52, d03 17:07, d06 18:14. One per node; at the new load the cycle is about
  10 h. The 145–217 GB `cp_bytes` steps at 16:43–16:48 are the repair's validation, not merges.
- **Cost per op near each merge** (node CPU ms and vda KB read per cluster client op; last steps before, first
  after): before 0.26–0.43 ms and 9–120 KB, after 0.19–0.33 ms and 1–32 KB. Cluster, steps at 40% or more:
  1.49–2.12 ms and 162–428 KB per op (highest at 16:20–16:36, with d03 and d06 both near their merge).
- **Repair (seq 165, 16:44):** `repairs.jsonl` rc 0 on all six nodes.
- **w1 (19:36):** kt-runner active (running) since 07:36:09, main PID 191046, `NRestarts=0`, no STOP file in
  `/var/lib/sigphi-kt/runner/dedicated/`. **kt-health on c0:** all healthy, 373 steps logged, 10 under the guard
  (unchanged since the switch), disk 61% on every node.
