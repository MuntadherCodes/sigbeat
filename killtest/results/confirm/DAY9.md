# Confirmatory test (A10), day 9 (test 3 of 4): 2026-10-24 21:00 – 2026-10-25 21:00 UTC

## Daily check, Sunday 25 October (14:55–15:00 UTC, from the usual network)

Sealed day (DAY7.md, "Coming days"). Only the runner logs on w1, kt-health's live status and each node's CPU-model read
were used. No collector data from days 7–10, no `/recent`, no Cassandra log, no per-step CPU, no nodetool. Nothing
restarted, re-armed or changed. "Since the last check" means day-8 seq 159 (the 24 Oct check ended at seq 158) to day-9
seq 151 (ended 25 Oct 14:46:04); seq 152 was running. Scripts and copies are in the laptop scratchpad.

| Check | Result | Source |
| --- | --- | --- |
| kt-runner on w1 | active (running) since 19 Oct 07:36:09, main PID 191046, `NRestarts=0`, `Result=success`; no STOP file in `/var/lib/sigphi-kt/runner/dedicated/` | `systemctl show kt-runner`; `ls` |
| Capacity file, guard log | `capacity-dedicated.json` `d72529f1…`, unchanged; `health.jsonl` 12 lines, `7f76c0ac…`, unchanged; 10 steps under the guard, as before | `sha256sum` on w1; kt-health |
| Steps since the last check | 182 (day 8 seq 159–188, day 9 seq 0–151), contiguous. Day 8 is complete: 189 steps, seq 0–188 | `steps.jsonl` |
| Timing | start lag 2.59–8.27 s (largest day 9 seq 110; day-9 median 3.99 s, days 2–8 4.13–4.65 s); largest overrun past the planned end 8.27 s (day 9 seq 109) | `start`, `end`, `planned_*` |
| Achieved against offered | all ≥ 0.98: lowest 0.9981 (day 9 seq 96, block 95%), highest 1.0038 (day 9 seq 122). None missing. Offered = level × 4,572.30 on all | `achieved_ratio`, `offered_rate` |
| Errors, rc, dry run | 0, 0, false on all 182. 182 of 183 stress outputs (day 8 seq 159–188, day 9 seq 0–152) say "Total errors: 0"; the other is day 9 seq 152, still running | `steps.jsonl`; `stress/` on w1 |
| Loadgen CPU | at most 0.403 (day 9 seq 120) | `loadgen_cpu` |
| p99, 80–95% (not spikes) | day 8: 80% 54.4–65.1 ms (3), 90% 67.6–68.2 (2), 95% 64.5–88.4 (3). Day 9: 80% 35.5–66.2 (10), 81% 39.3–**669.0** (4), 84% 40.2–59.3 (4), 85% 45.3–63.3 (2), 90% 40.3–64.4 (9), 95% 42.4–72.7 (8) | `p99_ms` |
| Spikes 95% | day 9 seq 147/149/151: 62.1, 79.3, 66.2 ms (day 8's were 76.5–159.3) | `p99_ms`, `seg` |
| Steps with p99 ≥ 100 ms | day 9 seq 57 (diurnal 81%, 25 Oct 03:32:04): **669.0 ms** | `p99_ms` |
| Day 9 repair | not yet: the plan puts it at day 9 seq 166, 25 Oct 17:04 (`kt-runner plan --arm dedicated --day 9`; the same call gives day 8's seq 144). `repairs.jsonl` unchanged, last entry day 8 | `kt-runner plan`; `repairs.jsonl` |
| Runner journal | `journalctl -u kt-runner --since "2026-10-24 17:03"`: no entries (none at warning or above) | `journalctl` on w1 |
| kt-health on c0 (14:57) | all healthy, rc 0, `attention` empty; age 0 s, `jmx` True and disk 61% (root) on all six; free 15.2–17.9 GB; largest SSTable 2.59–2.71 GB; 1,479 steps logged | `kt-health`, `--json` |
| Collectors | PIDs unchanged (d01 5231, d02 5263, d03 5313, d04 5315, d05 5315, d06 5313). Every error counter equals the 24 Oct 17:04 copy except the standing `jmx:hints_ok` (+7,877 on each, one per 10-s poll). d01 `late` 921, `chrony` 8 | `kt-health --json` |
| CPU models | d01 8168; d02, d05 8280; d03, d04, d06 8358. All booted 16 Oct 11:43. Unchanged | `grep -m1 'model name' /proc/cpuinfo`, `uptime -s` |

### Load-generator stalls (runner logs only)

No guard fired, and achieved/offered stayed ≥ 0.998 on each step. Worst 1-s intervals of 1,000 ms or more since the
last check (`p99_max_interval_ms`; times are stress `time`, which starts 5–16 s after the step's `start`):

- **Day 9 seq 57 (diurnal 81%, started 25 Oct 03:32:04).** t = 42–46 s: max 1,556–3,653 ms, mean up to 1,689 ms, then
  catch-up at 6,983 op/s. Worst interval 2,669.7 ms, step p99 669.0 ms.
- **Day 9 seq 122 (block 20%, 11:46:05).** t = 317 s: max 3,512.7 ms, mean 1,615.8 ms; step p99 35.9 ms.
- Five other steps had a worst interval of 1,015–2,217 ms: day 9 seq 1 (burst 80%), 39 (diurnal 40%), 50 (diurnal 63%),
  85 (block 60%) and 108 (block 40%).

Day 9's windows come from `stall_rule.py` at Monday's check, after day 9 has ended.

### Sync of day 8 (copy only)

- **kt-sync on c0** (14:58): `kt-sync --config /opt/sigphi/killtest/config/confirm.yaml --hosts
  /opt/sigphi/killtest/hosts.json --dest /opt/sigphi/results/confirm --day-end $(date -u -d "2026-10-24 21:00" +%s)
  --captures`: rc 0, 1,314 raw files, 1 step log, raw 2.1 GB. `/opt/sigphi/results/killtest` absent on c0.
- **rsync to the laptop**, with `--exclude work/`. Dry run: 126 hourly files (21 per node, 24 Oct 17:00 – 25 Oct 13:00),
  six `compaction_history-d0x-20261025T145820.csv`, and grown `steps.jsonl` and `df-d01…d06.jsonl` (`repairs.jsonl`
  unchanged). The laptop copies of those seven are byte prefixes of c0's (SHA-256 of c0's first n bytes). Then the
  rsync: rc 0.
- **Stress outputs** from w1: `rsync -a … w1:/var/lib/sigphi-kt/runner/dedicated/stress/
  results/confirm/runner/dedicated/stress/`, rc 0; 2,588 → 2,944 files, equal to w1's count. Git-ignored.
- **Kill-test count** (`find results/killtest -newermt '2026-10-16 00:00' | wc -l`): 0 before and after.
- **Day 8 complete** (names and step labels only): 24 hourly files per node, `d0x-20261023T210000` to
  `d0x-20261024T200000`; 189 day-8 steps, seq 0–188.
- Day-8 and day-9 hourly files are copied only, never opened. `work/` on the laptop is untouched.
- **Day-8 stall windows:** `python3 -I results/confirm/tools/stall_rule.py --steps
  results/confirm/runner/dedicated/steps.jsonl --stress results/confirm/runner/dedicated/stress --days 8 --out
  results/confirm/stalls/stalls-d8.json` (script unchanged; stdout in `stalls-d8.txt`; a second run to the scratchpad
  gave an identical file). 188 steps, 0 missing outputs, 9 windows in 9 steps, 12 events. The first 8 windows are
  `stalls-d4-8.json`'s day-8 windows, unchanged; the new one is d8-s181 (24 Oct 20:02:07–20:03:15).
- **Commit** `9024024`: the synced `steps.jsonl`, `df-*.jsonl`, the six new captures and `stalls-d8.json`/`.txt`.
  Backup: `/out/sigphi-experiment-20261025T150050Z.bundle`.

## Masked freeze (load-generator stalls, reported only)

(b) of the 24 Oct deviation. The registered freeze (`results/confirm/work`, model `3235309d…`) stays the decision and
was not touched.

- **Run** (15:01:09–15:32:52, laptop, detached, `nohup setsid`): `results/confirm/tools/stall_freeze.sh`, which runs
  `stall_mask_rerun.py freeze --windows results/confirm/stalls/stalls-d4-8.json` with the registered freeze's caps:
  single-threaded BLAS, a 10 GB address-space cap, `.venv/bin/python`, and every kt stage with
  `--config config/confirm.yaml`. Checked once after the start: 1 thread, the three BLAS variables at 1, limit
  10,240,000,000 bytes. Log `results/confirm/logs/stall-freeze-2026-10-25.log`.
- **Stages:** frozen `kt ingest` days 2–6 (748 s; 43,185–43,186 intervals per node), mask days 4–6, `kt power`,
  `kt choose`, `kt freeze` (about 900 s). Job rc 0, 1,903 s, peak RSS 4.7 GB.
- **Mask** (`work-stall/stall_mask.json`, 24 windows from `stalls-d4-8.json`, SHA-256 `51842342…`), the same on all six
  nodes: day 4 19 intervals (usable −15, fa_set −19), day 5 0, day 6 17 (−17, −17). As in the 24 Oct scratch test.
- **Model:** `work-stall/frozen/model.json` SHA-256 `ddb2b899…` (= `model.sha256`); days_seen [2–6], breach [], forced
  false; git `9024024` clean; code `0c426ce3`, config `c0e220c3`, both equal to the registered model's.
- **Against the registered freeze** (descriptive only; the comparison proper is `stall_mask_rerun.py compare`, after
  the masked verdict): `ingest.json` and `config.json` identical; `choose` picks the same variant for all ten fields;
  design pass F2 0.9185, F3 0.0, F7 1.0, D7 0.9995, LINK 0.0615 (`stages/power.json`; log). Warnings: the registered
  freeze's three types with the same counts (log of zero 21, constant input 2, All-NaN 1).
- **Commit** `892ae73`: `work-stall/frozen/`, `stages/`, `ingest.json`, `ingest_log.jsonl`, `config.json`,
  `stall_mask.json`, the log and `stall_freeze.sh`; no interval or link tables (git-ignored).

## Stall-window dates corrected

DAY8.md's item 6 now reads: day 9 ends Sun 25 Oct 21:00 UTC, so its windows come at Monday's check; day 10 ends Mon
26 Oct 21:00 UTC, so its windows come on Tuesday morning, before the verdict.

## Tomorrow (Monday 26 October, day 10 check, sealed)

Same rules as today: only the runner logs on w1, kt-health's live status and the CPU-model read. No collector data
from days 7–10, no nodetool. Don't restart, re-arm or change anything. If something looks wrong, stop and report first.

1. **w1.** kt-runner active, `NRestarts=0`, main PID 191046, no STOP file; capacity file `d72529f1…`; `health.jsonl`
   still `7f76c0ac…`. Every step since day 9 seq 152: on time, achieved against offered, errors, rc, loadgen CPU; p99
   for the 80–95% steps, spikes separately; any step with p99 ≥ 100 ms or a worst interval ≥ 1,000 ms. Day 9 complete
   (189 steps). Day 9's repair (planned seq 166, 25 Oct 17:04) and day 10's (`kt-runner plan --arm dedicated --day 10`
   gives its seq): `repairs.jsonl`, rc on all six.
2. **kt-health on c0.** Collectors fresh, PIDs as above, error counters against today's copy (only `jmx:hints_ok`
   should grow), Jolokia, disk; each node's CPU model and boot time.
3. **Runner journal** since 25 Oct 14:55, and the stress outputs' error totals.
4. **Sync day 9.** kt-sync `--dest /opt/sigphi/results/confirm --day-end $(date -u -d "2026-10-25 21:00" +%s)
   --captures`, then both kill-test checks; rsync dry run with `--exclude work/`, prefix check of the grown files, the
   rsync; day 9 complete (24 files per node, 24 Oct 21:00 – 25 Oct 20:00). Then w1's stress outputs (copy only):
   `rsync -a -e "ssh -F infra/ssh_config_confirm" w1:/var/lib/sigphi-kt/runner/dedicated/stress/
   results/confirm/runner/dedicated/stress/`, count against w1's.
5. **Day-9 stall windows** (day 9 ended Sun 25 Oct 21:00 UTC): `python3 -I results/confirm/tools/stall_rule.py --steps
   results/confirm/runner/dedicated/steps.jsonl --stress results/confirm/runner/dedicated/stress --days 9 --out
   results/confirm/stalls/stalls-d9.json`, stdout to `stalls-d9.txt`. Commit the sync files and the output, then
   `tools/backup.sh`.
6. **DAY10.md** with Tuesday's list. Day 10 ends Mon 26 Oct 21:00 UTC; its windows (`--days 10`, `stalls-d10.json`) come
   on Tuesday morning, before the verdict.

**For the masked verdict (after the registered verdict):** the windows passed to `stall_mask_rerun.py verdict` should
include `stalls-d8.json` beside `stalls-d4-8.json` (the docstring's example lists only the latter), or d8-s181's window
is not masked. Overlapping windows are harmless (the mask is a union).

**Author's decision (25 Oct, after this check):** the masked verdict gets every complete-day stall file:
`stalls-d4-8.json`, `stalls-d8.json`, and later `stalls-d9.json` and `stalls-d10.json`:

```
.venv/bin/python results/confirm/tools/stall_mask_rerun.py verdict --windows results/confirm/stalls/stalls-d4-8.json \
      results/confirm/stalls/stalls-d8.json results/confirm/stalls/stalls-d9.json results/confirm/stalls/stalls-d10.json
```

The script is unchanged; only the files passed differ from its docstring's example.

**Before the teardown (day 11):** a last rsync of w1's stress outputs, which includes the fault day's
`d11-s9xxx.out`, into `results/confirm/runner/dedicated/stress/`. Then check the file count against w1's.
