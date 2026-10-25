# Confirmatory test (A10), day 8 (test 2 of 4): 2026-10-23 21:00 – 2026-10-24 21:00 UTC

## Daily check, Saturday 24 October (17:03–17:10 UTC, from the usual network)

Sealed day (DAY7.md, "Coming days"). Only the runner logs on w1, kt-health's live status and each node's CPU-model read
were used. No collector data from days 7–10, no `/recent`, no Cassandra log, no per-step CPU, no nodetool. Nothing
restarted, re-armed or changed. "Since the last check" means day-7 seq 157 (the 23 Oct check ended at seq 156) to day-8
seq 158 (ended 24 Oct 17:00:04); seq 159 was running. Scripts and copies are in the laptop scratchpad.

| Check | Result | Source |
| --- | --- | --- |
| kt-runner on w1 | active (running) since 19 Oct 07:36:09, main PID 191046, `NRestarts=0`, `Result=success`; no STOP file in `/var/lib/sigphi-kt/runner/dedicated/` | `systemctl show kt-runner`; `ls` |
| Capacity file, guard log | `capacity-dedicated.json` `d72529f1…`, unchanged; `health.jsonl` 12 lines, `7f76c0ac…` = the committed copy; 10 steps under the guard, as before | `sha256sum` on w1; kt-health |
| Steps since the last check | 191 (day 7 seq 157–188, day 8 seq 0–158), contiguous. Day 7 is complete: 189 steps, seq 0–188 | `steps.jsonl` |
| Timing | start lag day 7 0.05–6.81 s (seq 178), day 8 0.05–6.66 s (seq 135); largest overrun past the planned end 6.80 s (day 7 seq 177). Nothing like day 7 seq 35's 14.36 s | `start`, `end`, `planned_*` |
| Achieved against offered | all ≥ 0.98: lowest 0.9964 (day 8 seq 141, spikes 95%), highest 1.0065 (day 7 seq 173). Two idle trough steps (day 7 seq 185, day 8 seq 2) have none. Offered = level × 4,572.30 on all | `achieved_ratio`, `offered_rate` |
| Errors, rc, dry run | 0, 0, false on all 191. 189 of 190 stress outputs say "Total errors: 0"; the other is day 8 seq 159, still running | `steps.jsonl`; `stress/` on w1 |
| Loadgen CPU | at most 0.373 (day 8 seq 139) | `loadgen_cpu` |
| p99, 80–95% (not spikes) | day 7: 80% 46.0–55.0 ms (2), 90% 47.4–63.1 (2), 95% 58.0–64.0 (2). Day 8: 80% 35.5–64.4 (9), 81% 53.6–66.1 (4), 84% 55.3–72.2 (4), 85% 63.1–99.9 (2), 90% 47.3–68.4 (10), 95% 44.4–74.8 (8) | `p99_ms` |
| Spikes 95% | day 8 seq 139/141/143: 76.5, **102.8**, **159.3** ms (day 7's were 64.5–96.3) | `p99_ms`, `seg` |
| Steps with p99 ≥ 100 ms | day 7 seq 173 (block 50%): **760.7 ms**; day 8 seq 102 (diurnal 76%): **189.7 ms**; day 8 seq 141 and 143 (spikes above) | `p99_ms` |
| Day 8 repair | seq 144, 24 Oct 14:08:04–14:10:57: rc 0 and "Repair completed successfully" on all six nodes, 17.7–41.8 s per node | `repairs.jsonl` |
| Runner journal | `journalctl -u kt-runner --since "2026-10-23 16:09"`: no entries (none at warning or above) | `journalctl` on w1 |
| kt-health on c0 (17:05) | all healthy, rc 0, `attention` empty; age 0 s, `jmx` True and disk 61% (root) on all six; free 15.9–18.1 GB; largest SSTable 2.59–2.71 GB; 1,297 steps logged | `kt-health`, `--json` |
| Collectors | PIDs unchanged (d01 5231, d02 5263, d03 5313, d04 5315, d05 5315, d06 5313). Every error counter equals the 23 Oct 16:12 copy except the standing `jmx:hints_ok` (+8,955 on each, one per 10-s poll). d01 `late` 921, `chrony` 8 | `kt-health --json` |
| CPU models | d01 8168; d02, d05 8280; d03, d04, d06 8358. All booted 16 Oct 11:43. Unchanged | `grep -m1 'model name' /proc/cpuinfo`, `uptime -s` |

### Load-generator stalls (runner logs only)

No guard fired, and achieved/offered stayed ≥ 0.996 on each step. The worst 1-s intervals since the last check, from
`p99_max_interval_ms` and the stress outputs' interval rows:

- **Day 7 seq 173 (block 50%, started 23 Oct 18:02:04).** Around t = 321–343 s (about 18:07:25–18:07:47): mean latency
  430–1,724 ms; one interval at 185 op/s, then catch-up bursts of 4,294–8,836 op/s. Worst interval 2,965.4 ms, step p99
  760.7 ms. This is the largest step p99 since day 6 seq 157 (3,265.3 ms).
- **Day 7 seq 176 (block 20%, 18:26:04).** One interval at t = 327 s (about 18:31:31), max 3,586.1 ms; step p99 8.2 ms.
- **Day 8 seq 102 (diurnal 76%, 24 Oct 08:46:04).** At t = 27 s (about 08:46:31): 867 op/s, max 1,841.3 ms; step p99
  189.7 ms.
- Eight other steps had a worst interval of 1,072–1,418 ms (day 7 seq 186; day 8 seq 28, 62, 65, 87, 105, 144, 155).

They look like day 6 seq 157 and day 7 seq 35/37 (DAY6.md, "w1 pauses"): the client stops sending, then catches up.
Their cause is not known from runner data. w1's kernel journal (where the 22 Oct clocksource line was) was not read
today, because today's checks are limited to the runner logs. Under the author's 23 Oct decision (freeze as registered,
no exclusion) nothing is done about them; they are listed here for the verdict report.

### Sync of day 7 (copy only)

- **kt-sync on c0** (17:05): `kt-sync --config /opt/sigphi/killtest/config/confirm.yaml --hosts
  /opt/sigphi/killtest/hosts.json --dest /opt/sigphi/results/confirm --day-end $(date -u -d "2026-10-23 21:00" +%s)
  --captures`: rc 0, 1,188 raw files, 1 step log, raw 1.9 GB. `/opt/sigphi/results/killtest` absent on c0.
- **rsync to the laptop**, with `--exclude work/`. Dry run: 150 hourly files (25 per node, 23 Oct 16:00 – 24 Oct 16:00),
  six `compaction_history-d0x-20261024T170527.csv`, and grown `steps.jsonl`, `repairs.jsonl` and `df-d01…d06.jsonl`.
  The laptop copies of those eight are byte prefixes of c0's (SHA-256 of c0's first n bytes). Then the rsync: rc 0.
- **Kill-test count** (`find results/killtest -newermt '2026-10-16 00:00' | wc -l`): 0 before and after.
- **Day 7 complete** (names and step labels only): 24 hourly files per node, `d0x-20261022T210000` to
  `d0x-20261023T200000`; 189 day-7 steps, seq 0–188.
- Day-7 and day-8 hourly files are copied only, never opened. `work/` on the laptop is untouched.
- **Commit:** the synced `steps.jsonl`, `repairs.jsonl`, `df-*.jsonl`, the six new captures and this note. Then
  `tools/backup.sh`.

## Load-generator stalls: deviation entry and scripts (24 October, after the daily check)

The author asked for these two additions before the verdict. Client data only: w1's runner logs, stress outputs, kernel
journal and sysstat. No collector data from days 7–10.

- **w1 kernel journal since boot.**
  - One clocksource event: TSC marked unstable at 22 Oct 16:12:10, switched to kvm-clock.
  - Six "workqueue … hogged CPU" notices.
  - No hung task, RCU stall, soft lockup or OOM.
- **w1 steal per day** (sysstat 10-minute averages): 16–17 Oct 0.4–0.5%; 18–22 Oct 4.2–6.0% (largest 21.0%); 23 Oct
  1.9%; 24 Oct 1.2%.
- **Stall rule (option D, author's choice).**
  - `results/confirm/tools/stall_rule.py`, with its output for days 4–8 in `results/confirm/stalls/stalls-d4-8.json`
    and `.txt` (`52c2cbc`).
  - 24 windows. Events: 4 before the clocksource switch, 33 after.
- **Deviation entry** in `AMENDMENT_A10.md` (`7796c0a`, author's go, with the author's wording fix). Backup:
  `/out/sigphi-experiment-20261024T172809Z.bundle`.
- **(b) masking script** `results/confirm/tools/stall_mask_rerun.py` (`8c2d600`). Not run yet.
  - Mask tested on a scratch copy of the frozen days 2–6 tables: 19 intervals per node on day 4, 0 on day 5, 17 on
    day 6.
  - The frozen loader sees the mask (d01 days 4–6: usable 20,962 → 20,930, fa_set 24,731 → 24,695).
- **Stress outputs archived.**
  - Copied from w1 to `results/confirm/runner/dedicated/stress/` (2,588 files, 724 MB, days 1–8). Git-ignored like the
    raw data (`.gitignore`).
  - All 910 inputs of `stalls-d4-8.json` match their recorded SHA-256.
  - kt-sync does not copy them (`bin/kt-sync`, `--exclude='stress/***'`; frozen code, not changed). So the copy is a
    separate rsync from w1, added to the daily sync below and to the teardown checks.
  - Kill-test count 0.

## Tomorrow (Sunday 25 October, day 9 check, sealed)

Same rules as today: only the runner logs on w1, kt-health's live status and the CPU-model read. No collector data
from days 7–10, no nodetool. Don't restart, re-arm or change anything. If something looks wrong, stop and report first.

1. **w1.** kt-runner active, `NRestarts=0`, main PID 191046, no STOP file; capacity file `d72529f1…`; `health.jsonl`
   still `7f76c0ac…`. Every step since day 8 seq 159: on time, achieved against offered, errors, rc, loadgen CPU; p99
   for the 80–95% steps, spikes separately; any step with p99 ≥ 100 ms or a worst interval ≥ 1,000 ms. Day 8 complete
   (189 steps). Day 9's repair: `repairs.jsonl`, rc on all six.
2. **kt-health on c0.** Collectors fresh, PIDs as above, error counters against today's copy (only `jmx:hints_ok`
   should grow), Jolokia, disk; each node's CPU model and boot time.
3. **Runner journal** since 24 Oct 17:03, and the stress outputs' error totals.
4. **Sync day 8.** kt-sync `--dest /opt/sigphi/results/confirm --day-end $(date -u -d "2026-10-24 21:00" +%s)
   --captures`, then both kill-test checks; rsync dry run with `--exclude work/`, prefix check of the grown files, the
   rsync; day 8 complete (24 files per node, 23 Oct 21:00 – 24 Oct 20:00). Then w1's stress outputs (copy only):
   `rsync -a -e "ssh -F infra/ssh_config_confirm" w1:/var/lib/sigphi-kt/runner/dedicated/stress/
   results/confirm/runner/dedicated/stress/`. Commit, then `tools/backup.sh`.
5. **DAY9.md** with Monday's list.
6. **Stall windows** (the 24 Oct deviation; same script, unchanged, once each day has ended): day 9 ends Sun 25 Oct
   21:00 UTC, so its windows come at Monday's (26 Oct) check; day 10 ends Mon 26 Oct 21:00 UTC, so its windows come on
   Tuesday morning (27 Oct), before the verdict; the fault day after its last episode. (Dates corrected 25 Oct.) For
   example:
   `python3 -I results/confirm/tools/stall_rule.py --steps results/confirm/runner/dedicated/steps.jsonl --stress
   results/confirm/runner/dedicated/stress --days 9 --out results/confirm/stalls/stalls-d9.json`, after the sync and
   the stress rsync; commit the output.

**Before the teardown (day 11):** a last rsync of w1's stress outputs, which includes the fault day's
`d11-s9xxx.out`, into `results/confirm/runner/dedicated/stress/`. Then check the file count against w1's.

