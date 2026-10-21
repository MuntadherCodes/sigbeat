# Kill test, day 8: did dedicated episode 5's load run into episode 6? (note of 21 October 2026)

A dated note beside the kill-test record, which stays unchanged (`CLAUDE_CONFIRM.md` §1). The author asked for this
check on 17 October and chose this location on 21 October. It is a read-only analysis of archived data on the laptop:
`results/killtest/faults/faults.jsonl`, `runner/dedicated-faults/steps.jsonl`, the raw collector files
`raw/{d01,d02,d03,n01,n02,n03}/*-20261009T*.jsonl.gz` (coordinator `cr_read_count + cr_write_count`), the capacity
files, and the code at tag `killtest-final`. All times are UTC on 9 October 2026.

## Question

The hold stop at the end of each episode sent SIGTERM only to `kt-runner hold` and its `sh` wrapper. The
cassandra-stress Java ran on until its own `duration` (`results/killtest/DAY1.md:284`). On day 8, only dedicated
episode 5 passed its gate early (474 s). The other 35 gates timed out. Did episode 5's Java load reach episode 6's
baseline or fault window?

## Answer: no, but it overlapped episode 6's settle and gate

- **Hold length.** `kt-faults` (`killtest-final:bin/kt-faults`, `episode`) started every hold for settle 120 + gate
  timeout 900 + baseline 300 + fault 300 + recovery 300 (600 for long recovery) + 120 = 2,040 s. The stress
  `duration` was 2,040 − 3 = 2,037 s (`stop_before_step_end_s: 3`). An early gate pass therefore left up to
  900 − gate wait of Java load running after the episode ended.
- **Episode 5** (dedicated, disk 60%, d02): load 13:50:54, gate passed after 474 s, baseline 14:00:48, fault
  14:05:50–14:10:51, recovery end 14:15:51. Its Java would end at about 13:50:54 + 2,037 s = 14:24:51.
- **Episode 6** (dedicated, disk 85%, d02): load 14:15:53, settle to 14:17:53, gate 14:17:53–14:33:05 (911 s, timed
  out, flagged), baseline 14:33:05, fault 14:38:06–14:43:07, recovery end 14:48:07.
- **Measured** (d01–d03, per minute, as a share of `client_ops_100` 1,963.8 op/s): 0.60 up to 14:15, then
  **1.38–1.49 from 14:16 to 14:24**, and 0.85 from 14:25 on. So the two holds ran together from 14:15:53 to about
  14:24:50 (about 540 s; 538 s predicted). That is the whole settle and the first 7 minutes of episode 6's gate.
- **Episode 6's baseline started 495 s (8 min 15 s) after the overlap ended.** The baseline, fault and recovery
  windows saw only episode 6's own 85% load.
- **Gate.** The gate read a trailing 900-s window (`gate_window_s: 900`), so every evaluation of episode 6's gate
  included part of the overlap. The gate timed out (flagged), like 31 other day-8 episodes. Whether it would have
  passed without the overlap cannot be told from these data.

## All 36 day-8 episodes

Predicted overlap of each episode's Java into the next episode = its load start + 2,037 s − the next load start.
Measured = the last 20-s window after the next load start in which the arm's rate exceeded the next level by half
the previous level (10-s steps, so a resolution of about 10–20 s).

- **Dedicated (17 transitions):** every predicted overlap is confirmed by the data within about 10 s. Apart from
  ep 5 → 6 (538 s), all are 73–105 s predicted and 70–110 s measured, inside the next episode's 120-s settle.
- **Shared (17 transitions):** predicted 75–108 s.
  - 11 are measured at 80–120 s.
  - Ep 6 → 7 shows about 150 s and ep 13 → 14 about 180 s (predicted 75 s and 97 s). Both may reach 30–60 s past
    the settle into the next gate.
  - Ep 5 → 6 and ep 16 → 17 (60% → 85%) cannot be measured. The shared arm ran at 0.8–1.1 of its capacity through
    both, so the extra load is not visible in the rate.
  - The measure is coarser on this arm, where the combined load ran near the arm's limit under contention.
- **No transition reaches the next baseline on either arm.** Each next baseline began at least 1,020 s after the
  next load start (settle + gate). The longest measured overlap other than ep 5 → 6 is about 180 s.
- **Every timed-out episode's load ran into the next settle.** Each next gate's 900-s window therefore held
  60–180 s of combined load at its first evaluations. Only dedicated ep 5 → 6 reaches deep into the gate.

## The confirmatory test's fault day

The deviation of 17 October 2026 in `AMENDMENT_A10.md` (commit `0052f65`) prevents this on A10's fault day.
`kt-faults` now stops the hold in each episode's `finally` (`bin/kt-faults:260–265`, `stop_load` →
`ktlib/remote.py` `stop_hold`), before the next episode's `start_load`. The stop sends SIGTERM to the hold's whole
process group, which includes the Java, then SIGKILL after 30 s. On w1 on 17 October, test 2 (a hold started as
`start_load` starts one) left no runner, wrapper or Java (`results/confirm/DAY1.md`, "Hold stop: two live tests on
w1"). The confirmatory hold length uses the same formula and is longer (`fault_s` 900, `recovery_s` 600), so an
early gate pass still leaves a long remaining duration. The group stop ends it at the episode's end.

## Effect on the kill test's record

None is claimed here. The kill-test verdict and report are unchanged. Day-8 T_D values were already marked
unreliable because of the gates (`results/killtest/DAY8.md`), and no fault window overlapped another episode's load.
