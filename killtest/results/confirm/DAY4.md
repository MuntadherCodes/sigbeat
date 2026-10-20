# Confirmatory test (A10), day 4 (training 1 of 3): 2026-10-19 21:00 – 2026-10-20 21:00 UTC

## Daily check (20 October, 13:46–14:00 UTC)

Read-only. No nodetool. Nothing restarted, re-armed or changed. Node access: `grep -m1 'model name' /proc/cpuinfo`
and `uptime` on d01–d06; a copy (`cat`) of each node's `system.log` and its 19 Oct zip; each collector's
`/recent?seconds=1800` from c0; `kt-sync --captures` from c0. Scripts in the laptop scratchpad. "Since the last check"
means from day-3 seq 179 (19 Oct 19:28) to day-4 seq 139 (ended 20 Oct 13:45:05).

DAY3.md ends without a list for today, so the check followed the author's five points.

| Check | Result | Source |
| --- | --- | --- |
| kt-runner on w1 | active (running) since 19 Oct 07:36:09, main PID 191046, `NRestarts=0`, no STOP file | `systemctl show kt-runner`; `ls /var/lib/sigphi-kt/runner/dedicated/` |
| Capacity file on w1 | SHA-256 `d72529f1…`, the same as the committed file | `sha256sum` |
| Steps since the last check | 150: 148 load, 1 repair (day 4 seq 12), 1 idle. All on time: start lag 0.04–7.01 s (max seq 75), end overrun at most 7.01 s (seq 74). Errors 0, rc 0 on all | `steps.jsonl` `start − planned_start`, `errors`, `rc` |
| Achieved against offered | All ≥ 0.98. Lowest 0.9973 (day 4 seq 133, 34%). Offered = level × 4,572.30 on all 148. No new guard step: `health.jsonl` still ends at day-3 seq 34 (10 guard steps in all) | `achieved_ratio`, `offered_rate`; `health.jsonl` |
| p99, 80–95% steps (37) | 80%: 31.8–62.9 ms (n 9); 81%: 44.8–56.2 (4); 84%: 49.4–55.3 (4); 85%: 46.2–56.5 (2); 90%: 46.3–87.5 (9); 95%: 42.9–**149.3** (9) | `p99_ms` |
| Loadgen CPU | at most 0.455 (day 4 seq 137) | `loadgen_cpu` |
| Day 4's repair | seq 12, planned 22:44:00, started 22:44:04; rc 0 on all six nodes (22:44:04–22:46:18) | `repairs.jsonl` |
| kt-health on c0 (13:47:59) | all healthy, rc 0; record age 0 s on all six; `jmx` True on all six; disk 61% (root) on all six, free 14.5–18.9 GB, largest SSTable 2.59–2.71 GB; 522 steps logged; 10 under the guard | `kt-health` |
| CPU models | d01 8168; d02, d05 8280; d03, d04, d06 8358. Unchanged | `/proc/cpuinfo` |
| Peak CPU busy per node (step windows from start + 60 s) | d01 0.528 (d4 seq 11, 95%); d02 0.719 (d4 seq 53, sweep 90%); d03 0.791 (d4 seq 43, 90%); d04 0.680 (d4 seq 54, sweep 95%); d05 0.736 (d4 seq 41, 95%); d06 0.792 (d4 seq 53). **No node above 0.90 on any step** | raw `cpu` |
| d01's late samples | none. The collector's `late` counter is still 921, as at the 19 Oct evening check. No gap over 1 s in the 1-s records on any node; largest `dt` 0.858 s (d01) | `kt-health --json` `errors.late`; raw `s`, `dt` |
| Cassandra `system.log` since 19 Oct 19:30 | all INFO (3,395–3,709 lines per node); WARN/ERROR 0; exceptions 0; dropped, hints, timeouts, DOWN/UP 0; no restart; no GCInspector line; "Some operations were slow" 4 on d01 (22:35, 01:04, 02:51, 03:51), 0 elsewhere | the log copies |
| Runner logs | `journalctl -u kt-runner` since 19:30: no warning or error line; 298 cassandra-stress outputs since 19:30, all "Total errors: 0" | journal; `stress/` on w1 |

**CPU coverage.** The 13:00 hourly file was still open, and the `/recent` buffer starts at 13:23:13. So the 12:59–13:23
gap is not covered: day 4 seq 132–136 (diurnal 29–47% and spikes 40%, 12:59–13:24) have no CPU figure. Seq 137–139
are covered. All 37 steps at 80–95% are covered.

**One thing to note, not a guard: day 4 seq 137** (spikes 95%, 13:29). p99 was 149.3 ms, the first step over 100 ms
since the switch (day 3's highest was 85.3 ms, seq 153, also spikes 95%). Achieved/offered 0.9993, errors 0. Node CPU
over the step was 0.50–0.65. There was no merge (`cp_bytes` at most 2 MB/s on any node). Young-GC time was at most
231 ms in any 10-s interval (d02), the same range as the 40% steps on either side (206–223 ms). Seq 139 (spikes 95%, 13:42) had p99 79.4 ms. The rules have no p99 guard; p99 < 100 ms is the
calibration criterion and applies only to the derivation of 100%. Watch it at tomorrow's check.

## Sync of day 3 (20 October, 13:49–13:52 UTC)

- **kt-sync on c0:** `kt-sync --config /opt/sigphi/killtest/config/confirm.yaml --hosts /opt/sigphi/killtest/hosts.json
  --dest /opt/sigphi/results/confirm --day-end $(date -u -d "2026-10-19 21:00" +%s) --captures`: rc 0, 588 raw files,
  1 step log, raw 821 MB.
- **New captures:** `compaction_history-d0x-20261020T135013.csv` for all six nodes, plus one more line in each
  `df-d0x.jsonl`.
- **rsync to the laptop:** a dry run first. It showed only new files (18 hourly files per node, 19 Oct 19:00 to
  20 Oct 12:00; the six new captures) and grown files (`df-*.jsonl`, `steps.jsonl`, `repairs.jsonl`). The laptop copies
  of `steps.jsonl` and `repairs.jsonl` are byte-for-byte prefixes of c0's. Then the rsync: rc 0.
- **Day 3 is complete on the laptop:** 24 hourly files per node, 18 Oct 21:00 to 19 Oct 20:00. All 189 day-3 steps
  (seq 0–188) are in `steps.jsonl`, and day 3's 12 repair records are in `repairs.jsonl`.
- **Kill-test checks:** `/opt/sigphi/results/killtest` absent on c0. On the laptop,
  `find results/killtest -newermt '2026-10-16 00:00' | wc -l` = 0, before and after.
- **Committed:** `steps.jsonl` and `repairs.jsonl` as synced, as on day 2 (b7f02e9 took the file up to day-3 seq 63).
  So they also hold day 4 up to seq 139 and day 4's repair. Days 4–6 are training days, not sealed. Also the new
  captures and this note.

## Reconciliation of the 19 Oct evening check

- **Step counts.** Seq 72–179 of day 3 is 108 records: 107 load steps and 1 repair (seq 165). There is no idle step
  in that range. Day 3's only idle step is seq 71.
  - By segment: diurnal 48, block 36, sweep 17, spikes 6, repair 1.
  - By level, the 107 load steps: 5% 3, 10% 4, 20% 5, 25% 2, 26% 4, 29% 4, 30% 5, 34% 4, 40% 12, 47% 4, 50% 5,
    55% 4, 60% 5, 63% 4, 70% 9, 76% 4, 80% 6, 81% 4, 84% 4, 85% 2, 90% 5, 95% 8.
  - DAY3.md's text ("107 load steps at 5–95%, plus the repair") agrees with this.
  - The table that added up to 120 was in last night's report in the conversation, not in DAY3.md, and this check
    could not see it. A guess, not checked: 120 = 107 + 1 + 12, with day 3's 12 `repairs.jsonl` records (six nodes,
    a start and an end each) counted as well as the repair step.
- **A wrong step number in DAY3.md.** "Lowest ratio 0.9981, seq 80 at 81% and seq 162 at 90%" should read **seq 104**
  (diurnal 81%, 0.99808) and **seq 140** (sweep 90%, 0.99808). Seq 80 had 1.00013, and seq 162 had 1.00000. The value
  and the levels are right. DAY3.md is left as it was; this is the correction.
- **Checked again against the full file, and right as written:**
  - highest p99 85.3 ms, seq 153 (spikes 95%);
  - per-level highest p99: 50% 31.0, 80% 55.0, 90% 62.4;
  - loadgen CPU at most 0.408; errors 0;
  - peak CPU busy per node, recomputed from the complete day-3 raw files: all six values and their steps;
  - no step without full collector coverage.

## Tomorrow's list (Wed 21 October, during day 5, training 2 of 3)

Read-only. No nodetool (CLAUDE_CONFIRM.md 3). Don't restart, re-arm or change anything; if something looks wrong, stop
and report first.

1. **w1:** kt-runner active, `NRestarts=0`, main PID 191046, no STOP file; the capacity file still `d72529f1…`. Every
   step since day-4 seq 139: on time, achieved against offered, errors, rc, loadgen CPU; p99 for the 80–95% steps.
   **Watch the spikes 95% steps' p99** after day 4 seq 137's 149.3 ms.
2. **kt-health on c0:** collectors fresh, Jolokia, disk; each node's CPU model; peak CPU busy per node, with any step
   above 0.90; d01's `late` counter (921 now).
3. **Logs since this check** (20 Oct 13:46): Cassandra `system.log` (WARN/ERROR, drops, hints, timeouts, DOWN/UP,
   GCInspector, slow operations); the runner journal and the stress outputs.
4. **Day 5's repair step:** from `repairs.jsonl`, rc on all six nodes.
5. **Sync day 4 in full** (it closes 20 Oct 21:00): kt-sync `--dest /opt/sigphi/results/confirm --day-end $(date -u -d
   "2026-10-20 21:00" +%s) --captures`; both kill-test checks; rsync dry run, then the rsync; commit the runner logs and
   captures as synced; `tools/backup.sh`.
6. **Day note DAY5.md** with the day after's list. Day 6 ends the training. The model and code are frozen and committed
   before day 7 is opened (A10:330); the freeze steps start after day 6 closes on 22 Oct 21:00.
7. **Open from 17 Oct, for a quiet day:** the kill-test day-8 episode-5 overlap check. Ask the author where the note
   goes before writing it; the kill-test record is never changed.
