# Confirmatory test (A10), day 10 (test 4 of 4): 2026-10-25 21:00 – 2026-10-26 21:00 UTC

## Daily check, Monday 26 October (16:24–16:31 UTC, from the usual network)

Sealed day, the last healthy day (DAY7.md, "Coming days"). Only the runner logs on w1, kt-health's live status and each
node's CPU-model read were used. No collector data from days 7–10, no `/recent`, no Cassandra log, no per-step CPU, no
nodetool. Nothing restarted, re-armed or changed. "Since the last check" means day-9 seq 152 (running at the 25 Oct
check) to day-10 seq 152 (ended 26 Oct 16:24:04); seq 153 was running. Scripts and copies are in the laptop scratchpad.

| Check | Result | Source |
| --- | --- | --- |
| kt-runner on w1 | active (running) since 19 Oct 07:36:09, main PID 191046, `NRestarts=0`, `Result=success`; no STOP file in `/var/lib/sigphi-kt/runner/dedicated/` | `systemctl show kt-runner`; `ls` |
| Capacity file, guard log | `/var/lib/sigphi-kt/capacity-dedicated.json` `d72529f1…`, unchanged (`client_ops_100` 4,572.30); `health.jsonl` 12 lines, `7f76c0ac…`, unchanged; 10 steps under the guard, as before | `sha256sum` on w1; kt-health |
| Steps since the last check | 190 (day 9 seq 152–188, day 10 seq 0–152), contiguous. Day 9 is complete: 189 steps, seq 0–188 | `steps.jsonl` |
| Timing | start lag 0.05–10.79 s (largest day 9 seq 155, 25 Oct 15:36:10, after seq 154 overran by 10.78 s); medians day 9 4.06 s, day 10 4.22 s. Next largest 7.25 s (day 10 seq 97) | `start`, `end`, `planned_*` |
| Achieved against offered | all ≥ 0.98: lowest 0.9979 (day 10 seq 7, block 90%), highest 1.0018 (day 10 seq 88). The two idle trough steps (day 9 seq 153, day 10 seq 43) have none. Offered = level × 4,572.30 on all | `achieved_ratio`, `offered_rate` |
| Errors, rc, dry run | errors 0 (none on the two idle steps), rc 0, `dry_run` false on all 190. 188 of 189 stress outputs (day 9 seq 152–188, day 10 seq 0–153, no output for the idle steps) say "Total errors: 0 [READ: 0, WRITE: 0]"; the other is day 10 seq 153, still running | `steps.jsonl`; `stress/` on w1 |
| Loadgen CPU | at most 0.400 (day 9 seq 171) | `loadgen_cpu` |
| p99, 80–95% (not spikes) | day 9: 80% 39.2–59.4 ms (3), 90% 46.7–66.0 (3), 95% 49.5–66.6 (3). Day 10: 80% 29.3–64.0 (10), 81% 54.1–63.7 (4), 84% 54.4–64.4 (4), 85% 53.0–65.4 (2), 90% 44.6–65.4 (10), 95% 45.7–77.3 (9) | `p99_ms` |
| Spikes 95% | day 10 seq 56/58/60: 53.5, 59.2, 54.4 ms | `p99_ms`, `seg` |
| Steps with p99 ≥ 100 ms, or worst interval ≥ 1,000 ms | none. Largest worst interval 604.0 ms (day 9 seq 166, the repair step), then 414.4 ms (day 9 seq 156, block 90%) | `p99_ms`, `p99_max_interval_ms` |
| Day 9 repair | seq 166, 25 Oct 17:04:05–17:08:01: rc 0 and "Repair completed successfully" on all six, 24.2–67.1 s per node | `repairs.jsonl` |
| Day 10 repair | the plan gives seq 94 (offset 44,880 s, 09:28; `kt-runner plan --arm dedicated --day 10`); ran 26 Oct 09:28:05–09:31:04: rc 0 and "Repair completed successfully" on all six, 21.3–38.7 s per node | `repairs.jsonl` |
| Runner journal | `journalctl -u kt-runner --since "2026-10-25 14:55"`: no entries | `journalctl` on w1 |
| kt-health on c0 (16:25) | all healthy, rc 0, `attention` empty; age 0 s, `jmx` True on all six; disk 61–62% (root); free 14.0–19.1 GB; largest SSTable 2.59–2.71 GB; 1,669 steps logged | `kt-health`, `--json` |
| Collectors | PIDs unchanged (d01 5231, d02 5263, d03 5313, d04 5315, d05 5315, d06 5313). Against the 25 Oct copy: `jmx:hints_ok` +9,170 on each (the standing one per 10-s poll), and d01 `late` 921 → **922** (+1, the first change since the 23 Oct check). Every other counter unchanged; d01 `chrony` 8 | `kt-health --json` |
| CPU models | d01 8168; d02, d05 8280; d03, d04, d06 8358. All booted 16 Oct 11:43. Unchanged | `grep -m1 'model name' /proc/cpuinfo`, `uptime -s` |

No guard fired. d01's one extra `late` sample is reported only (a collector counter, not a guard).

### Sync of day 9 (copy only)

- **kt-sync on c0** (16:26): `kt-sync --config /opt/sigphi/killtest/config/confirm.yaml --hosts
  /opt/sigphi/killtest/hosts.json --dest /opt/sigphi/results/confirm --day-end $(date -u -d "2026-10-25 21:00" +%s)
  --captures`: rc 0, 1,470 raw files, 1 step log, raw 2.4 GB. `/opt/sigphi/results/killtest` absent on c0.
- **rsync to the laptop**, with `--exclude work/`. Dry run: 156 hourly files (26 per node, 25 Oct 14:00 – 26 Oct 15:00),
  six `compaction_history-d0x-20261026T162623.csv`, and grown `steps.jsonl`, `repairs.jsonl` and `df-d01…d06.jsonl`. The
  laptop copies of those eight are byte prefixes of c0's (SHA-256 of c0's first n bytes). Then the rsync: rc 0.
- **Stress outputs** from w1: 2,944 → 3,320 files, equal to w1's count. Git-ignored.
- **Kill-test count:** 0 before and after.
- **Day 9 complete** (names and step labels only): 24 hourly files per node, `d0x-20261024T210000` to
  `d0x-20261025T200000`; 189 day-9 steps, seq 0–188. Day-9 and day-10 hourly files are copied only, never opened.
- **Day-9 stall windows:** `python3 -I results/confirm/tools/stall_rule.py --steps
  results/confirm/runner/dedicated/steps.jsonl --stress results/confirm/runner/dedicated/stress --days 9 --out
  results/confirm/stalls/stalls-d9.json` (script unchanged since `52c2cbc`; stdout in `stalls-d9.txt`; a second run to
  the scratchpad gave an identical file). 188 steps, 0 missing outputs, 9 windows in 9 steps, 14 events (all after the
  TSC switch): d9-s001, s002, s039, s047, s050, s057, s085, s108, s122. No window after seq 122.
- **Commit** `f1ba47b`. Backup: `/out/sigphi-experiment-20261026T162844Z.bundle` (103 commits) and both Terraform states.

## Fault-day preparation (26 October, read-only; nothing started)

### c0 and w1 (16:30–16:33 UTC)

| Check | Result |
| --- | --- |
| Frozen model on c0 | `/opt/sigphi/results/confirm/work/frozen/model.json` `3235309dd477…` = `model.sha256`'s content; `knee_model.json` `0158c42b…`; `ingest.json` `38e2703b…`. Same as the 23 Oct copy |
| `kt status` on c0 | ingested days [2, 3, 4, 5, 6]; frozen yes (Fri Oct 23 17:05:00 2026); power/choose/verdict "-" (stages not copied; the gate does not read them) |
| c0's code and config | `code_hash()` `0c426ce3214a…`, 32 files = the model's `code_sha256`; `config_hash(KC.load("config/confirm.yaml"))` `c0e220c3…` = the model's `config_sha256`; `config/confirm.yaml` file `b071b021…` = laptop = w1. `stages.check_frozen(model, cfg, work)`: no issue |
| kt-faults' manifest check | `check_manifest("results/confirm/CODE_MANIFEST.sha256")` loaded from c0's `bin/kt-faults`, c0's venv: **0 mismatches**; manifest `41f552f4…` (35 files) = laptop. w1's code against the same manifest (`sha256sum -c`): all OK |
| Inputs the run reads on c0 | `probe-dedicated-contention.json` `bc630bbf…` and `probe-dedicated-faults.json` `5744d012…` = laptop; `hosts.json` parsed equal to `results/confirm/hosts.json` |
| Free disk | c0 40 GB free of 48 (17% used), results 2.4 GB. w1 149 GB free of 154 (4%), stress outputs 937 MB. A 12–18 h run adds about 30 MB of client output on w1 and a few MB of logs on c0 |
| Units | c0: no `kt-faults` unit; the day-1 `kt-probe-faults` unit is still listed as failed (exit 1 of 17 Oct, the two recorded FAILs). w1: only `kt-runner` |

### The fault run, from the frozen code (not run)

Printed by a scratchpad script that loads `bin/kt-faults` and `ktlib/episodes.py` with `config/confirm.yaml`, replaces
`ArmRun.ssh` with a recorder and leaves `remote.run` in dry-run mode, so nothing is sent. Fault day 11 (`days.fault`).

- **Load:** each hold reads `/var/lib/sigphi-kt/capacity-dedicated.json` on w1 (`paths.data`, `bin/kt-faults:150`),
  `client_ops_100` 4,572.30, so 60% = 2,743.4 op/s and 85% = 3,886.5 op/s. Episode 1's hold, as it would be sent:
  `nohup /opt/sigphi/killtest/bin/kt-runner --config /opt/sigphi/killtest/config/confirm.yaml hold --arm dedicated
  --hosts /opt/sigphi/killtest/hosts.json --capacity /var/lib/sigphi-kt/capacity-dedicated.json --level 60 --seconds
  2940 --tag ep1 --day 11 --seq 9001 > /tmp/kt-hold-dedicated.log 2>&1 &`.
- **Gate:** `kt --config …/confirm.yaml gate --work /opt/sigphi/results/confirm/work --arm dedicated --hosts … --seconds
  900 --target <node>`, so the frozen model on c0 (`3235309d…`). 15-min timeout, 3 crash retries.
- **Hold stop:** `remote.stop_hold`, the 17 Oct helper (`[k]t-runner( --config [^ ]+)? hold --arm dedicated`, SIGTERM
  to the process group, SIGKILL after 30 s), after every episode and in every revert-all.
- **Sizes:**
  - dm-delay `1` ms nominal (`faults.ddelay.ms`). The 16 Oct fio probe measured 0.876 ms added on d03 and d04;
    round 2 of the fault probe (d02) 0.312 → 1.282 ms/IO.
  - fio contention from `probe-dedicated-contention.json` (day 1, `disk_frac_from_probe`): d04 0.25, d05 0.50 of
    each node's `KT_DISK_IOPS`. The day-1 baselines were 33,173 (d04) and 36,961 (d05), so about 8,293 and 18,480
    IOPS. 4k, iodepth 4.
  - CPU: `50 200 2` (0.5 vCPU) and large `100 200 2` (1 vCPU).
  - Memory: `300 64` (leave 300 MB, cgroup slack 64 MB).
  - Network: `1 0.5` (1 ms, 0.5% loss).
- **Each episode:** hold start, 120 s settle, gate, 300 s baseline, 900 s fault, then 600 s recovery (900 s for memory).
  Hold length 2,940 s (3,240 s for memory), stopped at the episode's end. Client output
  `/var/lib/sigphi-kt/runner/dedicated/stress/d11-s90NN.out`.

Expected start offsets assume a 30 s gate call when it passes at once ("quick"). "Timeouts" assumes every gate runs to
its timeout, about 915 s as in the kill test, where 35 of 36 gates timed out. Each episode also adds about 8 s of ssh
(kill-test gaps 2–6 s). These are estimates, not results.

| Ep | Node | Fault | Load | Params | Start, quick | Start, timeouts |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | d01 | net | 60% | 1 0.5 | +0:00 | +0:00 |
| 2 | d03 | ddelay | 60% | 1 | +0:32 | +0:47 |
| 3 | d04 | disk | 60% | 0.25 4k 4, prepare-disk first | +1:05 | +1:35 |
| 4 | d05 | cpu_large | 60% | 100 200 2 | +1:38 | +2:22 |
| 5 | d02 | net | 60% | 1 0.5 | +2:10 | +3:09 |
| 6 | d01 | cpu | 60% | 50 200 2 | +2:43 | +3:57 |
| 7 | d04 | ddelay | 60% | 1 | +3:16 | +4:44 |
| 8 | d05 | disk | 60% | 0.5 4k 4, prepare-disk first | +3:48 | +5:32 |
| 9 | d03 | cpu | 60% | 50 200 2 | +4:21 | +6:19 |
| 10 | d06 | cpu_large | 60% | 100 200 2 | +4:54 | +7:06 |
| 11 | d01 | net | 85% | 1 0.5 | +5:26 | +7:54 |
| 12 | d03 | ddelay | 85% | 1 | +5:59 | +8:41 |
| 13 | d04 | disk | 85% | 0.25 4k 4, cleanup-disk after | +6:31 | +9:28 |
| 14 | d02 | net | 85% | 1 0.5 | +7:04 | +10:16 |
| 15 | d01 | cpu | 85% | 50 200 2 | +7:37 | +11:03 |
| 16 | d04 | ddelay | 85% | 1 | +8:09 | +11:51 |
| 17 | d05 | disk | 85% | 0.5 4k 4, cleanup-disk after | +8:42 | +12:38 |
| 18 | d03 | cpu | 85% | 50 200 2 | +9:15 | +13:25 |
| 19 | d02 | mem | 60% | 300 64 | +9:47 | +14:13 |
| 20 | d06 | mem | 60% | 300 64 | +10:25 | +15:05 |
| 21 | d02 | mem | 85% | 300 64 | +11:03 | +15:58 |
| 22 | d06 | mem | 85% | 300 64 | +11:40 | +16:50 |
| End | | | | | **+12:18** | **+17:42** |

Every node has exactly two fault types (d01 net, cpu; d02 net, mem; d03 ddelay, cpu; d04 disk, ddelay; d05 cpu_large,
disk; d06 cpu_large, mem). A10 section 7 gives "about 12 hours … plus gate waits of at most 15 minutes each".

**What the run's length depends on.** Nothing in the code uses the calendar date:
- `--day 11` is fixed at the start, so every hold step is day 11, seq 9001–9022, and every output is `d11-s90NN.out`.
- The ingest takes a day's window from its step records (`ingest.day_window`, `ingest.py:355`), so episodes after
  midnight, or after 27 Oct 21:00 UTC, stay in day 11.

## Tuesday 27 October: steps (fault day)

Run from `killtest/` on the laptop, from the usual network. Every `kt` call is `.venv/bin/python bin/kt --config
config/confirm.yaml …`. **GO** marks a step that waits for the author's explicit go in the conversation. If anything
looks wrong, stop and report first.

1. **Day-10 sync (after Mon 26 Oct 21:00 UTC, copy only).**
   ```bash
   find results/killtest -newermt '2026-10-16 00:00' | wc -l          # expect 0
   ssh -F infra/ssh_config_confirm c0 'kt-sync --config /opt/sigphi/killtest/config/confirm.yaml --hosts /opt/sigphi/killtest/hosts.json --dest /opt/sigphi/results/confirm --day-end $(date -u -d "2026-10-26 21:00" +%s) --captures; echo rc=$?; test -e /opt/sigphi/results/killtest && echo "KILL-TEST FOLDER EXISTS ON c0: STOP" || echo "kill-test folder absent on c0: OK"'
   rsync -a -n -i --exclude work/ -e "ssh -F infra/ssh_config_confirm" c0:/opt/sigphi/results/confirm/ results/confirm/
   ```
   - rc 3: a node's 20:00 file has not closed yet. Run it again a few minutes later.
   - Prefix check of every grown file (laptop copy = c0's first n bytes), then the rsync without `-n`, then the
     kill-test count again (0).
   - Day 10 complete, by names and step labels only: 24 files per node, `d0x-20261025T210000` to
     `d0x-20261026T200000`; 189 day-10 steps, seq 0–188.
   - w1 (read only): `systemctl show kt-runner -p ActiveState,SubState,Result,NRestarts` shows the runner ended after
     day 10 seq 188 (inactive, `Result=success`); `pgrep -af "[c]assandra-stress"` finds nothing.
   - Stress outputs: `rsync -a -e "ssh -F infra/ssh_config_confirm" w1:/var/lib/sigphi-kt/runner/dedicated/stress/
     results/confirm/runner/dedicated/stress/`, then the count against w1's.
2. **Day-10 stall windows.**
   ```bash
   python3 -I results/confirm/tools/stall_rule.py --steps results/confirm/runner/dedicated/steps.jsonl \
       --stress results/confirm/runner/dedicated/stress --days 10 --out results/confirm/stalls/stalls-d10.json \
       > results/confirm/stalls/stalls-d10.txt
   ```
   Commit the sync files and `stalls-d10.*` (as `f1ba47b`), then `bash tools/backup.sh`.
3. **Registered verdict, days 7–10 (GO).**
   - Before:
     - `git status` is clean;
     - `kt status --work results/confirm/work` shows ingested [2–6], frozen yes and no verdict;
     - `sha256sum results/confirm/work/frozen/model.json` gives `3235309d…`.
   - Detached job, with the freeze's caps (`results/confirm/tools/verdict.sh`, committed with the verdict):
   ```bash
   #!/bin/bash
   export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
   ulimit -v 10000000
   cd /home/kt/sigphi-experiment/killtest
   K=".venv/bin/python bin/kt --config config/confirm.yaml"; W=results/confirm/work
   echo "start $(date -u) head $(git rev-parse --short HEAD) dirty=$(git status --porcelain --untracked-files=no | wc -l)"
   $K ingest --work $W --raw results/confirm/raw --runner results/confirm/runner --hosts results/confirm/hosts.json \
       --capacity-dir results/confirm --days 2 3 4 5 6 7 8 9 10 || exit 1
   echo "ingest done $(date -u)"
   $K verdict --work $W --days 7 8 9 10 || exit 2
   echo "verdict done $(date -u)"
   ```
   - Start it with `nohup setsid results/confirm/tools/verdict.sh > results/confirm/logs/verdict-2026-10-27.log 2>&1 < /dev/null &`.
     Check the threads, environment and limits once. Wait on the PID.
   - Expected time: ingest about 20–25 min (days 2–6 took 748 s), then the verdict. An estimate, not a promise.
   - **Checks after the job:**
     - `stages/verdict.json`: `issues` [], `model_sha256` `3235309d…`, `test_days` [7, 8, 9, 10], git clean;
     - `ingest.json`'s x100 unchanged (`git diff` of it shows only the day list, if anything);
     - every warning type in the log, with its count.
   - **Report:**
     - for each field: its word (go, conditional, kill, undecided, not evaluable), the check that decided it, and the
       key number against its line, quoted from `verdict.json`;
     - then the resource roll-up.
4. **Verdict commit (GO).**
   ```bash
   git add results/confirm/work/stages/verdict.json results/confirm/work/ingest.json \
       results/confirm/work/ingest_log.jsonl results/confirm/tools/verdict.sh results/confirm/logs/verdict-2026-10-27.log \
       results/confirm/DAY11.md
   ```
   - Commit message `confirm A10: registered verdict, days 7-10 …`.
   - Then `bash tools/backup.sh`. The report carries this hash.
5. **Before the fault run (read only, about 10 min).**
   - c0:
     - `sha256sum /opt/sigphi/results/confirm/work/frozen/model.json` gives `3235309d…`;
     - `systemctl list-units --all 'kt-faults*'` lists nothing.
   - kt-health: all healthy.
   - w1:
     - kt-runner is not running;
     - no cassandra-stress;
     - `capacity-dedicated.json` is `d72529f1…`.
   - On each of d01–d06: `sudo /opt/sigphi/killtest/node/kt-fault.sh status` is clean (cpu, mem and disk inactive,
     qdisc fq_codel, dm-delay 0 ms, no fio file).
   - On d04 and d05: `grep KT_DISK_IOPS /etc/sigphi-kt/fault.env` equals the day-1 baseline (33,173 and 36,961).
   - Still no nodetool (A10 9.6).
6. **Start the fault run on c0 (GO).** A transient systemd unit, as the day-1 probes were run. It survives the laptop's
   session, a sleep and a network drop. This replaces the kill test's `nohup` (README, `/kt-faults`). It needs the
   author's go as a change of recipe. There is no `Restart=`: a restart would start again at episode 1.
   ```bash
   ssh -F infra/ssh_config_confirm c0 'mkdir -p /opt/sigphi/results/confirm/faults && systemd-run --unit=kt-faults -p StandardOutput=append:/opt/sigphi/results/confirm/faults/kt-faults.out -p StandardError=append:/opt/sigphi/results/confirm/faults/kt-faults.out /usr/local/bin/kt-faults --config /opt/sigphi/killtest/config/confirm.yaml run --hosts /opt/sigphi/killtest/hosts.json --work /opt/sigphi/results/confirm/work --day 11'
   ```
   - **First minute.**
     - `systemctl show kt-faults -p ActiveState,SubState,MainPID,NRestarts,ExecMainStartTimestamp`.
     - `kt-faults.out` shows "code matches results/confirm/CODE_MANIFEST.sha256", the clean start (six `revert-all
       rc=0`, one `stop-hold` line), and nothing else.
     - On w1, `pgrep -af "[k]t-runner"` shows `hold … --level 60 … --tag ep1 --day 11 --seq 9001`.
   - **Watching**, every 30–60 min while the author is around, light reads only. No ssh to the nodes, which carry the
     faults.
     ```bash
     ssh -F infra/ssh_config_confirm c0 'systemctl is-active kt-faults; tail -n 4 /opt/sigphi/results/confirm/faults/kt-faults.out; grep -c "\"event\": \"episode\"" /opt/sigphi/results/confirm/faults/faults.jsonl; grep -c gate_crash /opt/sigphi/results/confirm/faults/faults.jsonl'
     ```
     - Report the episodes done, each gate's wait and flag, any gate crash, and kt-health.
     - On w1: `tail -n 1` of `steps.jsonl` (the last hold's rc and achieved/offered).
   - **If it stops early or prints ERRORS:** run `kt-faults revert-all --hosts /opt/sigphi/killtest/hosts.json` on c0,
     check `kt-fault.sh status` on all six, and report. Resume (`--from N`, same command) only after a GO.
   - **To abort:** `systemctl stop kt-faults`. Its SIGTERM handler reverts. Then run revert-all and check the status
     on all six.
7. **Check after episode 2 starts** (about +0:33 with quick gates, up to +0:48).
   - `kt-faults.out` has "[dedicated] episode 1's client output is still there:
     /var/lib/sigphi-kt/runner/dedicated/stress/d11-s9001.out". kt-faults makes this check itself (A10 9.3) and
     stops if the file is gone.
   - On w1, independently:
     - `ls -l …/stress/d11-s9001.out …/stress/d11-s9002.out`;
     - `grep -c '^total,' …/d11-s9001.out`;
     - seq 9001's line in `steps.jsonl`: its rc, achieved/offered and end. The hold stop gives "exit code -15", as in
       the 17 Oct test.
   - In `faults.jsonl`, episode 1: `client_output`, `gate_wait_s`, `gate_flagged`, `fault_start`, `fault_end`.
8. **Fault-day sync** (after kt-faults exits).
   - Check the end:
     - `systemctl show kt-faults -p Result,ExecMainStatus` gives success / 0;
     - `kt-faults.out` has no ERRORS line, and the last revert-all gives rc=0 on all six;
     - `kt-fault.sh status` is clean on all six;
     - on w1, no cassandra-stress (wait for it to end).
   - Then, once the hour file holding the last recovery has closed:
     `kt-sync … --day-end $(date -u -d "<the next full hour after the end>" +%s) --captures`, the two kill-test
     checks, the rsync dry run with `--exclude work/` and its prefix check, the rsync. The rsync brings
     `faults/faults.jsonl`, `faults/kt-faults.out`, `runner/dedicated-faults/` and w1's hold steps.
   - Then the stress rsync, and its count against w1's.
9. **kt faults and the report (GO; detached, the same caps as in 3).**
   ```bash
   $K ingest --work $W --raw results/confirm/raw --runner results/confirm/runner --hosts results/confirm/hosts.json \
       --capacity-dir results/confirm --days 2 3 4 5 6 7 8 9 10 11 || exit 1
   $K faults --work $W --faults-log results/confirm/faults/faults.jsonl || exit 2
   $K attribution --work $W || exit 3
   $K reports --work $W --raw results/confirm/raw --faults-log results/confirm/faults/faults.jsonl \
       --captures results/confirm/captures || exit 4
   $K report --work $W --out results/confirm/CONFIRM_REPORT.md || exit 5
   ```
   - This is the stage order of the WP9 dry run (`dryrun_a10.py:114–121`).
   - Check: every episode's windows are in the data; `faults.json` `issues` [].
   - Present:
     - the real-fault table (pooled at 60% and 85%), with T_D by the judged field and by any field, against the
       10-minute line;
     - the contention split;
     - the attribution table;
     - each node's CPU model beside its results.
   - The report file name `CONFIRM_REPORT.md` is a proposal.
   - **Commit (GO):** the report, figures, `stages/*.json`, `ingest.json`, `ingest_log.jsonl`, `faults/faults.jsonl`
     and DAY11.md. Then `tools/backup.sh`.
10. **Stall analyses, only after the registered verdict (step 4).** All three are reported only, labelled "load-generator
    stalls, reported only".
    - **(c) Fault day** (after step 8):
      ```bash
      python3 -I results/confirm/tools/stall_rule.py --steps results/confirm/runner/dedicated/steps.jsonl \
          --stress results/confirm/runner/dedicated/stress --days 11 --out results/confirm/stalls/stalls-d11.json \
          --faults results/confirm/faults/faults.jsonl > results/confirm/stalls/stalls-d11.txt
      ```
      It lists the episodes whose baseline or fault window overlaps a window.
    - **(b) Masked verdict (GO; detached, a `stall_verdict.sh` like `stall_freeze.sh`):**
      ```bash
      .venv/bin/python results/confirm/tools/stall_mask_rerun.py verdict --windows \
          results/confirm/stalls/stalls-d4-8.json results/confirm/stalls/stalls-d8.json \
          results/confirm/stalls/stalls-d9.json results/confirm/stalls/stalls-d10.json
      .venv/bin/python results/confirm/tools/stall_mask_rerun.py compare --out results/confirm/stalls/compare.json
      ```
      - It refuses until `results/confirm/work/stages/verdict.json` exists.
      - It writes only `work-stall/`.
      - Laptop only, so it can run during the fault run, after the job in 3.
    - **(a) Alarms in stall windows (GO).**
      - There is no script for it yet. It would use the frozen `excursion_counts` (`stages.py:609, 756`) on the
        registered work tables, once for day 6 and once for days 7–10.
      - Its code and plan are shown to the author and committed before it runs.
    - Commit the outputs and a DAY11.md section; `tools/backup.sh`.
11. **Archive (GO), after steps 8–9.**
    - Final stress rsync from w1, count = w1's (it includes `d11-s9001…9022.out`).
    - Copies outside the repository (not git-ignored inside it), to `~/confirm-archive/`:
      - each node's `/opt/cassandra/logs/` (after the run, the data are open);
      - w1's `/var/lib/sigphi-kt/`;
      - c0's `journalctl -u kt-faults`.
    - No nodetool: compaction history comes from `kt-sync --captures`.
    - Then `sha256sum` manifest and tar of `results/confirm/{raw,runner,faults,captures,fio}`, the probe and capacity
      files, and `~/confirm-archive/`, to `/out/confirm-data-<UTC>.tar`.
    - Check it by extracting to the scratchpad and running `sha256sum -c`.
    - Then `tools/backup.sh`.

**If the run passes midnight local time.** Nothing in the run depends on the date (see "What the run's length depends
on" above). It goes on unattended:
- Each fault ends on the node by itself after 1,500 s (`dead_man_s`), and kt-faults reverts on any exit.
- An overnight stop leaves the remaining episodes for the morning (`--from N`, after a GO).
- Steps 8–11 move to Wednesday morning.
- The cost is $0.509 an hour, about $12 a day.

## Wednesday 28 October: teardown (what is left)

1. **Checks.** Everything is off the cluster:
   - raw days 1–11 for all six nodes;
   - w1's runner logs and stress outputs, with the count equal to w1's;
   - `faults.jsonl` and `kt-faults.out`;
   - the capacity and probe files;
   - the archive tar, checked.

   The report is committed. `results/confirm/hosts.json` is committed. Then `tools/backup.sh`.
2. **Ask:** "Destroy the 8 confirm droplets now? $0.509 an hour." Then
   `terraform -chdir=infra/terraform-confirm plan -destroy -var-file=confirm.tfvars -out=confirm-destroy.plan`, and show
   its summary.
3. **The author runs the apply:** `! terraform -chdir=infra/terraform-confirm apply confirm-destroy.plan`. Then
   `rm infra/terraform-confirm/confirm-destroy.plan`, because it holds the token.
4. **Nothing left:**
   - `terraform -chdir=infra/terraform-confirm state list` is empty;
   - the DigitalOcean API count for tag `sigphi-confirm` is 0.
5. **Final cost:** from 16 Oct 11:42:51 UTC (DAY1.md) to the state's empty time, at $0.50893 an hour.
6. **Stall analyses (a)–(c)**, if not done on Tuesday. They need no droplets once steps 8 and 11 are done.
