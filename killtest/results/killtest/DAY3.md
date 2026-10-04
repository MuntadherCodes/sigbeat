# SIG-φ kill test: day 3 (4 October 2026)

All times UTC. Day 3 runs 2026-10-03 21:00 to 2026-10-04 21:00. Operational log only; no field values.

## SSH access lost and restored (firewall)

- 20:08: every droplet timed out on port 22 from the laptop (the first try on c0 answered "Connection refused"). Cause:
  the laptop's public IP had changed from 169.224.5.252 (2026-10-02) to 169.224.2.242, and the firewall allows SSH
  only from `ssh_allow_cidrs`.
- `infra/terraform-killtest/killtest.tfvars`: `ssh_allow_cidrs = ["169.224.2.242/32"]` (the file is not tracked by git).
- The author ran the saved plan and `apply` in the `sigphi-kt` container (the token is not in Claude Code's shell).
  The firewall was the only change; no droplet was touched. State rewritten **20:24:00**; `kt.plan` deleted.
  An earlier apply attempt ran elsewhere and did not reach this checkout's state.
- The runners on w1 and w2 do not depend on the laptop: both `kt-runner` units active, `NRestarts=0`, started
  2026-10-02 20:05:35 (w1) and 20:05:42 (w2).

## kt-health (20:24)

`all healthy`. Collectors fresh, Jolokia true on all six nodes. Fuller file system: data, 46–47% (shared, 10.1–10.2 GB
free) and 60–63% (dedicated, 6.6–7.4 GB free); largest SSTable 2.65 GB everywhere (stop line 1.5 × 2.65 = 3.98 GB).
The dedicated 60–63% was most likely a compaction in progress: `df` at 20:33 showed 44–46% (below).

## Achieved guard, shared arm (w1, `runner/shared/steps.jsonl`)

| Day / seq | Time | Offered | Achieved | Ratio | p99 | Errors | Load-generator CPU |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 3 / 144 | 14:57:04–15:05:03 | 2,390.7/s | 2,308.7/s | 0.966 | 20,518.5 ms | 0 | 0.22 |
| 3 / 173 | 18:40:03–18:48:03 | 2,390.7/s | 2,280.9/s | 0.954 | 21,491.6 ms | 0 | 0.17 |

Both at 95% of 100% (2,516/s). Not the load generator (CPU well under 0.70). w2: 0 steps under the guard.
**Decision (the author):** keep both steps as recorded; no re-run, no change to the top level.

## Read-only checks on the nodes

- **nodetool, once today:** `nodetool compactionstats | head -3` on n01, n02 and n03, between 20:24 and 20:32:
  `pending tasks: 0` on all three.
- **From 21:00 (days 4–5, sealed test days): no nodetool on the nodes**, at the author's request.
- **d01–d03, 20:33, `ls`/`du`/`df` only:** `keyspace1/standard1` Data.db files:

  | Node | Near-full SSTables (≈2.6 GB each) | Small SSTables | Commitlog | Hints | Snapshots |
  | --- | --- | --- | --- | --- | --- |
  | d01 | 3 (10-03 07:50, 10-04 16:23, 10-04 20:25) | 6, 2–60 MB | 710 MB | 4 KB | none |
  | d02 | 3 (10-03 07:50, 10-04 16:23, 10-04 20:25) | 6, 2–60 MB | 307 MB | 4 KB | none |
  | d03 | 3 (10-03 07:50, 10-04 03:33, 10-04 20:24) | 6, 2–60 MB | 724 MB | 4 KB | none |

  No other user keyspace; `backups/` directories 4 KB (system tables only). Data file system `/dev/mapper/cass-delay`
  20 GB: 8.5 / 8.1 / 8.5 GB used (44–46%), 11 GB free; root disk 48 GB, 51% used, 24 GB free.
  Size-tiered compaction holds three near-full copies on each dedicated node (the plan allows for up to four plus a
  fifth during a merge).
- With three large SSTables on each dedicated node, the next merge that builds a fourth should peak about 2.6 GB below
  the 20:24 reading (free space), near the 3.98 GB stop line on d03 (6.6 GB free at 20:24). No change made.

## Disk stop rule: where and how often

- `bin/kt-runner`, `disk_guard()`; called once per schedule step, just before the step starts (≈ every 7.6 min,
  189 steps a day). If it fails, the runner writes `STOP`, logs `disk_stop` to `health.jsonl` and stops the load
  (not Cassandra or compaction).
- It reads the collector's disk record (`node/kt_collector.py`, every 60 s, `disk_every_s`), judged on the fuller of
  the data file system and the root disk (`ktlib/collector_client.py`, `disk_pressure`): stop if use > 0.90 or free
  < 1.5 × the largest SSTable (`config/killtest.yaml`, `guards`).
- An unreachable collector gives a warning, not a stop. `kt-health` warns earlier (use > 85% or free < 2 × the
  largest SSTable) but only when it is run.

## Sample-size rule (`kt power`, after day 2)

- `kt-sync` on c0 (unit `kt-sync-d2`, 20:38, 342 raw files, 2 step logs), rsync to the laptop (370 files, 546 MB).
- `kt ingest --days 2` (20:39:56–20:42:44, exit 0): 8,640–8,641 intervals per node; x100 as on day 1.
- `kt power` (20:42:53–20:43:01, exit 0, `work/stages/power.json`, `previous_runs` 0):
  `worst_pass_prob` 0.0 for k = 1, 2, 3 and 4 (target 0.90); `recommendation`: `test_days` 4, `extra_days` 2,
  `reached` false. Only dedicated/F7 reaches 0.9 (k = 3: 0.9435); shared/F3, shared/LINK and dedicated/F3 are 0.0000
  at every k. The run printed `RuntimeWarning: divide by zero encountered in log` (pandas); its source is being traced.
- **Decision (the author), as PREREG §10 says:** no k reaches 0.9, so **2 extra healthy days: days 6–7, and the faults
  move to day 8** (`kt-faults run --day 8`, `kt faults --day 8`). About $23 more. The runners are extended after the
  freeze and before 2026-10-06 21:00 (the end of day 5):
  `kt-runner run --start 2026-10-06T21:00:00Z --days 6 7` on w1 and w2. Fields still short of 0.9 after day 7 are
  reported as undecided (plan, "Undecided").

## The `divide by zero encountered in log` warning in `kt power` (traced read-only, 20:44–20:54)

- Source: one call, dedicated/F7 (`ktlib/analysis/fields.py:166`, `_disk()`):
  `z = np.log((sect * 512.0 / ios).where(ios > 0))`, the covariate log bytes per I/O, is log(0) when an interval has
  I/Os but no sectors.
- Rows: four day-2 intervals on d01 only, all in the idle step 19 (bin 0): 2026-10-02 23:01:50, 23:04:50, 23:06:20 and
  23:06:50, each 1 write, 0 sectors (probably a cache flush counted as a write; not confirmed). None on the other five
  nodes.
- Effect: none. Which flag does what:
  - `iv["ok"]` (the interval table's flag) is True for these rows; it does **not** apply the I/O minimum.
  - `_disk()` builds a local mask `ok = iv["ok"] & (ios >= min_ios_per_interval)` (10, `config/killtest.yaml`) and
    passes it to `_cont()`, which sets the field's **`valid`** column: invalid rows get `y`, `lnx` and `z` = NaN
    (the `-inf` never survives), and `valid` also requires a finite `z`.
  - `valid` is what drops them: curve training uses `usable & valid` (`checks.py:230`); residuals are NaN where not
    valid (`checks.py:291`), so they carry no evidence, are left out of peer means, and the CUSUM holds its value
    over a NaN step (`cusum.py`, `run_windows`). The same `_disk()` serves every F7 variant (rw, read, write, slave).
- Day 2, every node: 0 usable intervals have fewer than 10 I/Os; the 51–58 per node that do are all idle (not usable).
  So the minimum removed no usable interval from F7 on day 2, and `power.json` is unaffected.
