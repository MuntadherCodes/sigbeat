# Confirmatory test (A10), day 5 (training 2 of 3): 2026-10-20 21:00 – 2026-10-21 21:00 UTC

## Daily check (21 October, 06:41–07:00 UTC)

Read-only. No nodetool. Nothing restarted, re-armed or changed. Node access: `grep -m1 'model name' /proc/cpuinfo`
and `uptime -s` on d01–d06; a copy (`cat`) of each node's `system.log` and its 20 Oct zip; each collector's
`/recent?seconds=3600` from c0 (the buffer holds 1,800 s); `kt-sync --captures` from c0. Scripts in the laptop
scratchpad, adapted from yesterday's. "Since the last check" means from day-4 seq 140 (20 Oct 13:47) to day-5 seq 89
(ended 21 Oct 06:35:05). The check followed DAY4.md's list and the author's six points.

| Check | Result | Source |
| --- | --- | --- |
| kt-runner on w1 | active (running) since 19 Oct 07:36:09, main PID 191046, `NRestarts=0`, `Result=success`, no STOP file | `systemctl show kt-runner`; `ls /var/lib/sigphi-kt/runner/dedicated/` |
| Capacity file on w1 | SHA-256 `d72529f1…`, unchanged | `sha256sum` |
| Steps since the last check | 139, all load (no repair or idle step in the range), contiguous. All on time: start lag 3.12–7.06 s (max day 5 seq 0), end overrun at most 7.06 s (day 4 seq 188). Errors 0, rc 0, `dry_run` false on all | `steps.jsonl` |
| Achieved against offered | All ≥ 0.98. Lowest 0.9977 (day 5 seq 12, diurnal 55%). Offered = level × 4,572.30 on all 139. No new guard step: `health.jsonl` still ends at day-3 seq 34 | `achieved_ratio`, `offered_rate`; `health.jsonl` |
| p99, 80–95% steps (36) | 80%: 35.8–56.1 ms (n 8); 81%: 51.7–62.1 (4); 84%: 53.7–63.3 (4); 85%: 53.1–66.8 (2); 90%: 52.5–80.7 (7); 95%: 42.2–78.9 (11). **None at or above 100 ms**; highest 80.7 ms (day 4 seq 174, block 90%) | `p99_ms` |
| Spikes 95% p99 (the watch item) | day 4 seq 141: 78.9 ms; day 5 seq 61: 42.2, seq 63: 50.5, seq 65: 62.8. **Not repeated**: day 4 seq 137 (149.3 ms) is still the only step over 100 ms since the switch | `p99_ms`, `seg` |
| Loadgen CPU | at most 0.438 (day 4 seq 186, 95%) | `loadgen_cpu` |
| Day 5's repair | not yet due: seq 121, planned 21 Oct 10:43:00 (offset 49,380 s). `repairs.jsonl` unchanged since day 4's repair | `kt-runner plan --day 5` (laptop); `repairs.jsonl` |
| kt-health on c0 (06:42:51) | all healthy, rc 0; record age ≤ 1 s on all six; `jmx` True on all six; disk 61% (root) on all six, free 14.7–19.9 GB, largest SSTable 2.59–2.71 GB; 661 steps logged; 10 under the guard | `kt-health` |
| Collectors | PIDs unchanged since 19 Oct 05:20 (d01 5231, d02 5263, d03 5313, d04 5315, d05 5315, d06 5313). Error counters unchanged since then, except d01's `chrony` 7 → 8 (when is not known) and the standing `jmx:hints_ok` count, which grows by one per JMX poll on all six | `kt-health --json`, compared with the 19 Oct 05:20 copy |
| CPU models | d01 8168; d02, d05 8280; d03, d04, d06 8358. Unchanged. All six booted 16 Oct 11:43 | `/proc/cpuinfo`, `uptime -s` |
| Peak CPU busy per node (step windows from start + 60 s) | d01 0.563 (d4 seq 141, spikes 95%); d02 0.692 (d5 seq 11, block 95%); d03 0.703 (d5 seq 15, diurnal 76%); d04 0.673 (d4 seq 145, block 95%); d05 0.698 (d4 seq 151, block 90%); d06 0.744 (d4 seq 145). **No node above 0.90 on any step** | raw `cpu` |
| d01's late samples | none. `late` is still 921. No gap over 1 s in the 1-s records on any node, apart from the uncovered hour below; largest `dt` 0.712 s (d01) | `kt-health --json` `errors.late`; raw `s`, `dt` |
| Cassandra `system.log` since 20 Oct 13:46 | all INFO (2,390–2,520 lines per node); WARN/ERROR 0; exceptions 0; dropped, hints, timeouts, DOWN/UP 0; no restart; no GCInspector line; "Some operations were slow": d01 2 (03:45, 06:03), d03 2 (22:16, 22:23), 0 elsewhere | the log copies |
| Runner logs | `journalctl -u kt-runner` since 13:46: no entries. 282 stress files since 13:46: 280 "Total errors: 0", and the two files of seq 91, which was running | journal; `stress/` on w1 |

**CPU coverage.** The 06:00 hourly file was still open, and the `/recent` buffer starts at 06:16:33. So 05:59:59–06:16
is not covered: day 5 seq 85 (block 10%), seq 86 (block 90%, p99 62.9 ms) and seq 87 (block 95%, p99 53.4 ms) have no
CPU figure yet. Tomorrow's sync brings that file. The other 33 steps at 80–95% are covered.

**Day 4 at 95%.** Its spikes-95% steps after seq 137 had p99 79.4 ms (seq 139) and 78.9 ms (seq 141). Day 5's three
spikes-95% steps (02:54–03:20) were lower, 42.2–62.8 ms. Nothing points to a repeat. The rules have no p99 guard.

## Sync of day 4 (21 October, 06:44–06:50 UTC)

- **kt-sync on c0** (06:44:28–06:44:59): `kt-sync --config /opt/sigphi/killtest/config/confirm.yaml --hosts
  /opt/sigphi/killtest/hosts.json --dest /opt/sigphi/results/confirm --day-end $(date -u -d "2026-10-20 21:00" +%s)
  --captures`: rc 0, 690 raw files, 1 step log, raw 999 MB.
- **New captures:** `compaction_history-d0x-20261021T064440.csv` for all six nodes, plus one more line in each
  `df-d0x.jsonl`.
- **rsync to the laptop:** a dry run first. It showed 108 new files: 17 hourly files per node (20 Oct 13:00 to 21 Oct
  05:00) and the six new captures. It also showed grown files (`df-*.jsonl`, `steps.jsonl`). The laptop copies of
  `steps.jsonl` and the six `df-*.jsonl` are byte-for-byte prefixes of c0's. Then the rsync: rc 0. `repairs.jsonl`
  had not changed.
- **Day 4 is complete on the laptop:** 24 hourly files per node, 19 Oct 21:00 to 20 Oct 20:00. All 189 day-4 steps
  (seq 0–188; idle seq 75) are in `steps.jsonl`.
- **Kill-test checks:** `/opt/sigphi/results/killtest` absent on c0. On the laptop,
  `find results/killtest -newermt '2026-10-16 00:00' | wc -l` = 0, before and after.
- **Committed:** `steps.jsonl` as synced, so it also holds day 5 up to seq 89. Also the new captures and this note.
  Days 4–6 are training days, not sealed.

## Kill-test follow-up of 17 October (day-8 episode 5)

Answered in `results/killtest-notes/2026-10-21-day8-ep5-overlap.md`, a new dated file beside the kill-test record (the
author's choice; `results/killtest/**` is unchanged). In short:

- Dedicated episode 5's Java load ran into episode 6 from 14:15:53 to about 14:24:50 at 1.38–1.49 × capacity. That
  covers episode 6's settle and the first 7 minutes of its gate.
- It ended 8 min 15 s before episode 6's baseline (14:33:05), so no baseline or fault window was affected.
- In every other day-8 transition on either arm, the load ran on for about 70–180 s, into the next settle (and on
  two shared transitions just past it). None reached a baseline.
- On the confirmatory fault day, the 17 October process-group hold stop prevents this.

## Read-through of Friday's freeze steps (23 October)

Not run, only read. Day 6 closes on 22 Oct 21:00. The model and code are frozen and committed before day 7 is opened
(A10:330, A10:373). Days 7–10 stay sealed until `results/confirm/work/frozen/model.json` is committed
(`CLAUDE_CONFIRM.md` §3). From `kt-freeze` (the kill test's recipe), with `config/confirm.yaml`'s `days:` block
(curve 4–5, reference 6, final training 4–6, first test 7):

1. **Sync day 6:** kt-sync `--dest /opt/sigphi/results/confirm --day-end $(date -u -d "2026-10-22 21:00" +%s)
   --captures`, both kill-test checks, then the rsync. Day-7 files may be copied but not read.
2. **Ingest** (laptop job rules, `CLAUDE_CONFIRM.md` §5: single-threaded BLAS, `nohup setsid`, a log file, a memory
   cap): `bin/kt ingest --config config/confirm.yaml --work results/confirm/work --raw results/confirm/raw --runner
   results/confirm/runner --hosts results/confirm/hosts.json --capacity-dir results/confirm --days …`. `kt ingest`
   refuses days ≥ 7 and logs every call in `work/ingest_log.jsonl`, which the freeze audits.
3. **`bin/kt power`** (the sample-size rule, re-run for reporting; reference mode on day 6's residuals).
4. **`bin/kt choose`:** with `choice: fixed` it writes `choose.json` from the config (peer variants for F2, F3, F7 and
   D7, no knee), with nothing tried on data.
5. **`bin/kt freeze`:** `frozen/model.json` (and the knee variants' `frozen/knee_model.json`). Report the frozen k
   per CUSUM, the false-alarm go lines and any unit without a model.
6. **Commit** `frozen/`, `stages/`, `ingest.json` and `ingest_log.jsonl`. This needs the author's explicit go
   (`CLAUDE_CONFIRM.md` §2). Then `tools/backup.sh`. The report carries the commit hash.

**To settle on Thursday, before Friday, without running anything on data:**

- **The `--days` list for the ingest.** Days 2–3 are burn-in, "kept, not used for training". Does the freeze expect
  them ingested (`healthy_days` lists 2–10), or only 4–6?
- **Which capacity file the ingest reads from `--capacity-dir`.** `results/confirm` holds both
  `capacity-dedicated.json` (4,572.30) and `capacity-dedicated-day1.json`. Day 3 up to seq 70 ran at the day-1 scale.
  x100 comes from the registered fallback (the training days' 95% blocks), so there is no `x100` in the capacity
  file (19 Oct deviation).
- **Whether the CODE_MANIFEST check (35/35) and the reproduction check run before the freeze**, as at the tag.
- **The `work/` directory.** `results/confirm/work` does not exist yet.
- **The time budget.** The kill test's `kt choose` took 10–20 min. Here the choice is fixed, but ingest and freeze
  cover three training days on six nodes.

## Tomorrow's list (Thu 22 October, during day 6, training 3 of 3)

Read-only. No nodetool (`CLAUDE_CONFIRM.md` §3). Don't restart, re-arm or change anything. If something looks wrong,
stop and report first.

1. **w1:** kt-runner active, `NRestarts=0`, main PID 191046, no STOP file; the capacity file still `d72529f1…`. Every
   step since day-5 seq 89: on time, achieved against offered, errors, rc, loadgen CPU. Give p99 for the 80–95%
   steps, with the spikes-95% steps listed separately.
2. **Day 5's repair** (seq 121, 21 Oct 10:43): `repairs.jsonl`, rc on all six nodes. Day 6's repair is seq 105 at
   22 Oct 10:46. If the check runs after that, report it too.
3. **kt-health on c0:** collectors fresh (PIDs as above), Jolokia, disk; each node's CPU model; peak CPU busy per
   node, with any step above 0.90, **including day 5 seq 85–87 from the synced 06:00 file**; d01's `late` (921) and
   `chrony` (8) counters.
4. **Logs since this check** (21 Oct 06:43): Cassandra `system.log` (WARN/ERROR, drops, hints, timeouts, DOWN/UP,
   GCInspector, slow operations); the runner journal and the stress outputs.
5. **Sync day 5 in full** (it closes 21 Oct 21:00): kt-sync `--dest /opt/sigphi/results/confirm --day-end $(date -u -d
   "2026-10-21 21:00" +%s) --captures`; both kill-test checks; rsync dry run, then the rsync; commit; `tools/backup.sh`.
6. **Prepare Friday's freeze:** settle the five open points above from the code and A10, without reading data. Write
   out the exact command lines for the author to see before 22 Oct 21:00.
7. **Day note DAY6.md** with Friday's list: sync day 6, then the freeze steps, then the commit with the author's go,
   before anything from day 7 is opened.
