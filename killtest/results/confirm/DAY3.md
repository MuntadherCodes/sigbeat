# Confirmatory test (A10), day 3 (burn-in): 2026-10-18 21:00 – 2026-10-19 21:00 UTC

## 100% re-derived and the runner switched (author's decision, 19 October)

The rule, the result and the reasons are in `AMENDMENT_A10.md`, Deviations, 19 October 2026 (commit `dbf6f47`). The
day-2 analysis behind it is in `DAY2.md`. No nodetool was run, and nothing on the nodes changed.

### Before the switch

- **Rule result** (day-2 and day-3 load steps up to 06:02 UTC; 255 steps; repair and idle trough left out):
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
