# SIG-φ kill test: day 4 (5 October 2026)

All times UTC. Day 4 runs 2026-10-04 21:00 to 2026-10-05 21:00 and is a sealed test day. No day-4 field value,
raw collector file or step log has been opened. This note covers operations, day-3 checks, the choice and the freeze.

## SSH access lost and restored (firewall, again)

- 10:28: c0, w1 and w2 refused or timed out on port 22, as on day 3. The laptop's public IP had changed again, from
  169.224.2.242 to 169.224.4.210.
- `infra/terraform-killtest/killtest.tfvars` (not tracked): `ssh_allow_cidrs = ["169.224.0.0/21"]`. This covers all three
  addresses seen so far (169.224.5.252, 169.224.2.242 and 169.224.4.210), so port 22 is open to 2,048 addresses
  instead of 1; key authentication is unchanged. The author ran the saved plan and the apply. Only the firewall
  changed; SSH answered again by 10:34.
- The runners did not depend on the laptop: both `kt-runner` units were active with `NRestarts=0`.

## kt-health (10:34)

`all healthy`. Collectors fresh, Jolokia true on all six nodes. Fuller file system: data, 50–52% (shared, 9.1–9.4 GB
free) and root, 51% (dedicated, 9.4–9.7 GB free); largest SSTable 2.65 GB (stop line 3.98 GB). The dedicated nodes
showed `age −2`: `kt-health` reads `now` once (`bin/kt-health:37`) before it queries the collectors in turn, so a
record that arrives during the queries is newer than `now`. It is not clock skew (chrony, below).

## Achieved guard, shared arm: standing decision

- `kt-runner status` on w1: 8 steps under the guard at 10:35 (2 at the end of day 3), 9 at 12:46. w2: 0.
- Which steps these are is not known: the new ones are on day 4, whose step log stays sealed.
- **Decision (the author), standing through day 7:** every shared-arm step under the achieved guard is kept as recorded
  and judged by the verdict. The count is reported at each status check, without a question each time. The exception
  is the load generator itself above 0.70 CPU (`guards.loadgen_cpu_max`): that guard has its own remedy in the plan's
  Risks table (resize w1/w2 to c-4). The last steps ran at load-generator CPU 0.28–0.32.
- Reason: on day 3, the two guard steps (seq 144, 14:57; seq 173, 18:40), both at 95%, came with CPU steal and no
  compaction backlog (below).

## Day 3: sync, ingest and checks before the choice

- `kt-sync` on c0 (unit `kt-sync-d3`, 11:01:59–11:02:06, success): 432 raw files, 2 step logs, 673 MB. Then rsync to
  the laptop: 93 files, 158.7 MB. The copy also holds day-4 raw files; they were not opened.
- `kt ingest --days 2 3` (11:03:42–11:08:26, exit 0): 17,279 intervals per shared node and 17,281 per dedicated node;
  x100 as on day 1.
- **Pending compactions, shared arm, day 3** (`work/intervals`, `j_tbl_pending_compactions`, `j_cp_pending`, about
  8,638 intervals per node): table pending mean 0.04–0.05, maximum 1, above 0 in 4.0–4.7% of intervals; linear slope
  −0.0005 to +0.0003 per hour; compaction pool pending mean 0.13–0.14, maximum 3–4. Every hour peaks at 1 table task
  and 2–4 pool tasks; day 2 was the same. **No upward trend over the day: the Risks-table trigger is not met.**
- **Around the two guard steps** (steal = `d_cpu_steal` over all CPU ticks):

  | Step | Node | Steal during the step, mean / max | Day-3 steal, median / p95 | Pending, table / pool |
  | --- | --- | --- | --- | --- |
  | 3/144, 14:57:04–15:05:03 | n01 | 4.6% / 27.4% | 1.3% / 8.8% | 1 / 2 |
  | | n02 | 1.0% / 14.5% | 0.1% / 3.1% | 1 / 2 |
  | | n03 | 5.0% / 21.9% | 5.1% / 19.4% | 1 / 2 |
  | 3/173, 18:40:03–18:48:03 | n01 | 2.2% / 12.1% | 1.3% / 8.8% | 1 / 2 |
  | | n02 | 0.4% / 4.9% | 0.1% / 3.1% | 1 / 2 |
  | | n03 | 9.0% / 30.9% | 5.1% / 19.4% | 0 / 1 |

  Step 173 lies in an hour of high steal on n03 (5-minute means of 6.2–16.7%, 18:10–19:15). Step 144 shows only n01's
  ordinary steal spikes, which recur when no step fails. Neither step coincides with a compaction backlog.
- **Clocks** (`chronyc tracking`, 11:09): c0 26.8 µs slow of NTP (stratum 3); d01, d02 and d03, synchronised to c0,
  45.6 µs slow, 13.1 µs slow and 24.2 µs fast; RMS offsets 13.9–50.9 µs. Within about 50 µs of c0.

## PREREG.md entries (Deviations)

- **8e7417a** (11:18), clarification: with k = 4 (`power.json`: `test_days` 4), the verdict uses days 4–7 and day 8 is
  the fault day, so section 9 leaves no confirmation day: `kt confirm` is not run, and fields the verdict leaves
  conditional are reported as conditional. No rule or code changed.
- **77a836d** (12:12, code and test) and **504a7b2** (12:13, the entry): a definition constant over every usable
  interval of days 2–3 (a count: no events at all) is skipped by `kt choose`; a field left without an informative
  definition is undecided. The first `kt choose` (11:18–11:30) had chosen F5 = `swapanon` on both arms and passed F10
  on counts of zero: swap-ins plus anonymous refaults, and interface drops plus errors, were 0 in all 41,806 (shared)
  and 42,021 (dedicated) usable intervals of days 2–3. The four `ConstantInputWarning` lines of that run came from those
  fits (12 unit fits: F5/`swapanon` and F10/primary on all six nodes). Test suite: 61 passed (52 + 9 new) at 504a7b2.

## Choice (`kt choose`, second run, 12:13:09–12:26:41, exit 0)

- Compared with the first run (`stages/choose.run1.json`, also in `stages/history/`): only F5 and F10 changed on both
  arms; every other field's entry, including its log and day-3 check values, is identical.
- F10: undecided on both arms ("no events in 41806 / 42021 usable intervals of days 2-3").
- F5: `swapanon` skipped; primary, `filerefault` and `cgmajor` all at kill on day 3 (rate ratio 1.48–1.52 shared,
  1.85–1.90 dedicated), so the primary is kept and judged as is.
- Every other field is at its primary. The only definition to pass day 3 is the dedicated arm's F4. On the shared arm, F2,
  F3, F7 and LINK are at kill with every definition.

## Freeze

- `kt freeze` (12:39:32–12:45:21, exit 0): code 504a7b2, `dirty: False`, `days_seen [2, 3]`, `breach []`,
  `forced: False`; F10 frozen without a model on both arms.
- `frozen/model.json` sha256 **e2f58868cf711f5f7e5ea59475d25222a2f1b663896ed9a7033b17bf7eafe66f** (`model.sha256`).
- **Commit 65c5f51** (12:45): `frozen/model.json` and `model.sha256`, `stages/choose.json`, `choose.run1.json`,
  `stages/history/`, `power.json`, `work/ingest.json`, `work/config.json`, `work/ingest_log.jsonl`. Nothing under
  `runner/`, which holds day-4 step logs. `kt ingest` now accepts test days.
- The day-1 result files (capacity, fio baselines, probes) were committed separately in f5cb12e.

## Backup

`bash tools/backup.sh` (12:45:42): `/out/sigphi-experiment-20261005T124542Z.bundle` (18 commits; `main` at 65c5f51 and
the tag `killtest-prereg`) and `/out/terraform.tfstate.20261005T124542Z`.

## Extension: days 6–7

- Started on w1 (12:45:54) and w2 (12:46:03), as detached units beside the running days 2–5 units:

  ```bash
  # w1 (w2: --arm dedicated, capacity-dedicated.json)
  systemd-run --unit=kt-runner-d67 -p Restart=on-failure /opt/sigphi/killtest/bin/kt-runner run --arm shared \
       --hosts /opt/sigphi/killtest/hosts.json --capacity /var/lib/sigphi-kt/capacity-shared.json \
       --start 2026-10-06T21:00:00Z --days 6 7
  ```

- `--start` is the start of the first listed day (`schedule()` in `bin/kt-runner`). Built on the laptop: 189 steps a
  day, day 6 from 2026-10-06 21:00 and day 7 from 2026-10-07 21:00, ending 2026-10-08 21:00; the hotspot coordinator
  continues the rotation (n02, then n03; d02, then d03). Both units active, `NRestarts=0`, one task each (waiting).
- **Handover at 2026-10-06 21:00**, checked in the code:
  - Day 5 ends with a 5% block step (seq 188, 8 min). Day 6 opens with the 16-minute buffer at 50%
    (`schedule.buffer`, seq 0, 960 s), then a diurnal step at 55%.
  - Ingest marks buffer steps excluded (`ktlib/analysis/ingest.py`, `attach_steps`: `seg` in buffer/none). They are
    neither usable nor in the false-alarm set.
  - Each 10-s interval goes to the step with the latest actual start before its midpoint. Load after the day-6
    unit's start therefore counts as day-6 buffer, which is excluded, including any tail of the day-5 stress process.
  - At most the one interval that straddles 21:00 can stay with day 5's last step while holding the first seconds of
    the day-6 process. The new unit starts its step only after its disk guard queries the six collectors, and
    cassandra-stress needs JVM start-up before it sends load.
  - Collector files rotate on whole UTC hours (`kt_collector.py`, `rotate_minutes: 60`), independently of the runners,
    so the 20:00 file closes at 21:00.
  - `kt-sync` copies only completed `*.jsonl.gz` files, never the open `.part`, and rsync rewrites the same path.
  - Both runner units append to the same `runner/<arm>/steps.jsonl` (`log_dir`): day-5 steps are written once, by the
    old unit, and day-6 steps once, by the new one. `kt ingest` reads each `steps.jsonl` once.
  - On the laptop: one `steps.jsonl` per arm, no `.part` file under `raw/`, unique file names; days 2–3 gave
    8,640 intervals a day per node.

## Schedule from here

- Days 4–7 are the test days (k = 4). The verdict comes after day 7 ends (2026-10-08 21:00):
  `kt ingest --days 2 3 4 5 6 7`, then `kt verdict --days 4 5 6 7`. There is no `kt confirm`.
- Faults on day 8: `kt-faults run --day 8`, `kt faults --day 8`.
- Cost to 12:46: 72.4 h × $0.478 ≈ $34.60.
