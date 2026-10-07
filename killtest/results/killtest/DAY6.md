# SIG-φ kill test: day 6 (7 October 2026)

All times UTC. Day 6 runs 2026-10-06 21:00 to 2026-10-07 21:00. Operational log only; no field values.

## kt-health (09:48)

`all healthy`, no ATTENTION line.

- w1 (shared): 858 steps; last day 6 seq 98, block 90%, ended 09:46:04, achieved/offered 0.982, **p99 12.1 s**
  (12113.1 ms), loadgen CPU 0.33. Steps under the achieved guard: 21 (11 at the day-5 check, DAY5.md).
- The 90% step on Saturday had a p99 of 131.5 ms; the author supplied that figure. Source: Saturday's `/kt-status`,
  w1 line, day 2 seq 87, block 90%, ended 09:20:04 UTC.
- Under the standing decision in DAY4.md, every shared-arm step under the guard is kept as recorded. Loadgen CPU is
  below 0.70. **No action.**

## kt-health (16:03)

`all healthy`, no ATTENTION line.

- w1 (shared): 909 steps; last day 6 seq 149, block 90%, ended 15:57:04, achieved/offered 0.916, **p99 38.5 s**
  (38486.9 ms), loadgen CPU 0.27. Steps under the achieved guard: 27 (21 at 09:48).
- n01 data disk at 64% (6.4 GB free); no disk stop.
- Under the standing decision in DAY4.md, every shared-arm step under the guard is kept as recorded. Loadgen CPU is
  below 0.70. **No action.**
