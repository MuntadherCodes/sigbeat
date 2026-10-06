# SIG-φ kill test: day 5 (6 October 2026)

All times UTC. Day 5 runs 2026-10-05 21:00 to 2026-10-06 21:00. Operational log only; no field values.

## kt-health (09:44)

`all healthy`, no ATTENTION line. Collectors fresh (age 1 s shared, −1 s dedicated: the polling-order effect of
DAY4.md, `kt-health` reads `now` once before it queries the collectors in turn, not clock skew, chrony offsets were
tens of µs; the flag is > 30 s), Jolokia true on all six nodes. Data file system 51–52% (shared, 9.0–9.1 GB free) and 51–56%
(dedicated, 8.0–9.1 GB free); largest SSTable 2.65 GB everywhere.

- w1 (shared): 674 steps; last day 5 seq 103, block 60%, ended 09:42:03, achieved/offered 0.9996, **p99 1467.0 ms**,
  loadgen CPU 0.19. Steps under the achieved guard: 11 (kept as recorded, DAY4.md standing decision).
- w2 (dedicated): 673 steps; last day 5 seq 103, block 60%, ended 09:42:04, achieved/offered 0.9998, p99 93.7 ms,
  loadgen CPU 0.18. Steps under the achieved guard: 0.
- The shared arm's p99 of 1.47 s at the 60% step is noted only; no guard fired, **no action**.

## Runner units and the day 5 → 6 handover (09:51)

`systemctl show` on w1 and w2, read-only:

| host | unit | state | NRestarts | started | args | tasks |
| --- | --- | --- | --- | --- | --- | --- |
| w1 | kt-runner | active/running | 0 | 2026-10-02 20:05:35 | `--arm shared --start 2026-10-02T21:00:00Z --days 2 3 4 5` | 547 |
| w1 | kt-runner-d67 | active/running | 0 | 2026-10-05 12:45:54 | `--arm shared --start 2026-10-06T21:00:00Z --days 6 7` | 1 |
| w2 | kt-runner | active/running | 0 | 2026-10-02 20:05:42 | `--arm dedicated --start 2026-10-02T21:00:00Z --days 2 3 4 5` | 547 |
| w2 | kt-runner-d67 | active/running | 0 | 2026-10-05 12:46:03 | `--arm dedicated --start 2026-10-06T21:00:00Z --days 6 7` | 1 |

Both `Restart=on-failure`. The d67 units have one task and no child process: waiting in `time.sleep` before the first
step.

- `kt-runner plan --day 5` on both hosts: the day sums to 86,400 s; the last step is seq 188, block 5%, offset 85,920 s,
  480 s, so planned 20:52:00–21:00:00 on 2026-10-06. `--day 6` opens with seq 0, the 50% buffer (960 s, offset 0),
  planned from 21:00:00, the d67 units' `--start`.
- `cmd_run` (`bin/kt-runner`) returns 0 after the last listed step, so the days 2–5 units end after day 5's seq 188 and
  `Restart=on-failure` does not restart them. A restart would in any case skip every step whose `planned_end` has
  passed.
