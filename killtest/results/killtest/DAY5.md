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

## d02 and d03 disk (17:18, `ls`/`du`/`df` only)

`kt-health` at 17:15 showed d02 65% / 6.3 GB free and d03 64% / 6.5 GB free (ATTENTION below 2 × 2.65 = 5.3 GB,
stop at 3.98 GB). `keyspace1/standard1` Data.db files at 17:18:

| Node | Near-full SSTables (2.65 GB each) | Small SSTables | Data fs used / free |
| --- | --- | --- | --- |
| d02 | nb-514 (10-03 07:50:33), nb-2190 (10-06 13:11:13), nb-2276 (10-06 17:15:36) | 2, ≈0 GB (10-05 22:45) | 8.44 / 11.43 GB |
| d03 | nb-513 (10-03 07:50:24), nb-2182 (10-06 13:10:54), nb-2268 (10-06 17:15:05) | 2, ≈0 GB (10-05 22:45) | 8.68 / 11.19 GB |

- No `txn` or `tmp` file in the table directory; the newest SSTable is complete (TOC written). No merge running: one
  ended at 17:15:36 (d02) and 17:15:05 (d03), and the 17:15 `kt-health` reading (collector disk record every 60 s)
  was taken during it. Root disk 51% used, 24 GB free on both.
- Lowest free space on the plan's model (four near-full copies plus a fifth while a merge writes,
  `docs/SIG-phi_Kill_Test_Plan.md:57`): about 6.1 GB (d02) and 5.9 GB (d03), about 0.7 GB less with the commitlog at
  its 1 GiB cap, so 1.4–2.1 GB above the stop line. Only about 2 GB beyond the model (for example a second merge at
  the same time) reaches it. Compaction concurrency and Cassandra logs not checked.

## Disk stop: what `bin/kt-runner` does

- `disk_guard()` runs just before each step. On a failure, `cmd_run` appends `"event": "disk_stop"` to
  `runner/<arm>/health.jsonl`, writes `runner/<arm>/STOP`, prints `DISK STOP RULE`, leaves the loop before starting
  cassandra-stress and returns 0. The unit exits; `Restart=on-failure` does not restart it.
- Nothing re-checks free space, and `STOP` stays: every run checks it before each step, so any runner on that arm
  stops at once until the file is removed.
- `kt-runner-d67` shares `runner/<arm>/`. It checked `STOP` before its first step and is sleeping, so it runs day-6
  seq 0 (the buffer) at 21:00 regardless, then exits at its check before seq 1 (≈21:16) if `STOP` exists.
- Lost steps leave no step record; ingest gives intervals outside every step's start–end `seg: "none"`, excluded
  (`ktlib/analysis/ingest.py`, `attach_steps`). A gap costs data on that arm, not labels.

## Standing response to a disk stop

**Decision (the author, 2026-10-06), standing through day 7:** applied at the next check whenever a stop is found
(a `disk_stop` record in `health.jsonl`, or a runner unit inactive with `STOP` present). Nothing is built to act
unattended.

1. **Report** (rule 6): arm, node, file system, free bytes against 1.5 × the largest SSTable, and the time, from
   `health.jsonl` and `kt-health`; confirm the other arm's unit is still active. Cassandra and compaction are not
   touched.
2. **Watch, read-only:** `kt-health` every 10 min, and `ls` of the node's `standard1-*` directory for `txn` files.
3. **Resume condition:** every node of the stopped arm has free space of at least 2 × the largest SSTable (no
   `kt-health` ATTENTION for that arm) on two readings at least 10 min apart, and no `txn` file.
4. **Resume:** rename `STOP` to `STOP.<UTC time>` (kept as a record, not deleted), then start a detached unit
   `kt-runner-r<N>` with exactly the arguments of the unit that stopped. It skips steps whose `planned_end` has
   passed and starts at the next scheduled step, so the arms stay aligned. A stop in day 5's last minutes leaves no
   day-5 step to resume: only the rename, before ≈21:16, so `kt-runner-d67` continues.
5. **Record** in the day note: stop and resume times, and the steps lost on each arm.
6. **Ask instead of acting** if the stop repeats on the same arm within 24 h, free space has not recovered within 2 h,
   the stop is for use above 90%, or the root disk is the fuller file system.
