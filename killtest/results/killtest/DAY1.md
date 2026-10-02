# SIG-φ kill test: day 1 (2 October 2026)

All times UTC. Package at tag `killtest-prereg` (f7cdc0e) plus the day-1 role fix fc3ef42 (below).

## Provisioning

- **Apply:** `terraform apply kt.plan` (run by the author), 15 resources. Droplets created **2026-10-02 12:25:01**:
  billing starts here, about $0.478 an hour. The saved plan was deleted after the apply; the Terraform state was
  backed up to `/out/terraform.tfstate.20261002T122627Z` (Windows `D:\Sig-XP\kt-backup`).
- **Hardware:** n01–n03 s-2vcpu-4gb (82 GB root disk), d01–d03 c2-2vcpu-4gb (51 GB; amendment A8), w1–w2 s-4vcpu-8gb,
  c0 s-1vcpu-2gb; fra1; ubuntu-24-04-x64, kernel 6.8.0-142-generic on every host; VPC 10.130.0.0/20 (`eth1`).
- **Addresses:** `results/killtest/hosts.json` (copy of `config/hosts.json`, written by Terraform).

## Playbook (`killtest.yml`)

- Full run, ended 12:47:57. Every play passed on the six nodes and both load generators. c0 failed at
  `kt_controller : Kill-test package`: rsync could not create `/opt/sigphi/killtest` because `/opt/sigphi` did not
  exist on c0 (w1 and w2 had it from the campaign's workload role). With c0 the only host of the Controller play, the
  run stopped there, so the Checks play did not run.
- Fix, with the author's yes: commit fc3ef42 creates `/opt/sigphi/killtest` before the sync in `kt_controller` and
  `kt_loadgen` (role files only; no frozen path changed).
- Re-runs: `--tags kt --limit c0` (13:04, c0 failed=0), then `--tags check` on all nine hosts (13:05, failed=0, no
  retries): chrony has a selected source everywhere; each arm is 3 × UN with only its own nodes; cluster names
  kt-shared and kt-dedicated; Jolokia answers; nothing on 9114; `commitlog_total_space: 1024MiB`; collectors answer.
- Cassandra was first started by kt_jolokia's restart handler, node by node; the start play then confirmed each node
  UN in order (n01, n02, n03, d01, d02, d03). The `eth1` assert passed and `fstrim.timer` was masked on all six nodes.

## Populate (`kt-runner populate`, detached units on w1 and w2, started 13:07:58)

| Arm | rc | Time | Partitions | Errors | Write p95 / p99 / max | Ended |
| --- | --- | --- | --- | --- | --- | --- |
| shared | 0 | 403 s | 2,500,000 | 0 | 56.5 / 115.0 / 798 ms | 13:14:42 |
| dedicated | 0 | 315 s | 2,500,000 | 0 | 34.5 / 86.5 / 650 ms | 13:13:21 |

Pending compactions 0 on all six nodes at 13:15 (no active compaction, flush and compaction pools idle).
The healthy run may start at least 2 h after the populate: not before 15:14:42, so 16:00 at the earliest.

## kt-probe static (after the populate, 13:17)

- PASS on all six nodes: Java thread names (140–161 request threads), run_delay from schedstat, Jolokia bulk read,
  data disk budget 65–67% (data 2.63–2.64 GB per node), root disk budget 32% of 82 GB (shared) and 52% of 51 GB
  (dedicated) with the loop file counted at 21.5 GB, collector overhead 0.004–0.008 vCPU.
- The loop files held 9.1–10.1 GB of their 21.5 GB after the populate alone (live data 2.64 GB): the growth that
  amendment A8 provides for.
- **Replication factor 3:** kt-probe's check cannot run because cqlsh of Cassandra 4.1.9 fails on Ubuntu 24.04's
  Python 3.12 (`ModuleNotFoundError: No module named 'six.moves'`, from the bundled driver). Checked with nodetool
  instead: `nodetool getendpoints keyspace1 standard1 <key>` returns 3 replicas, exactly the arm's own nodes, for each
  key tried, and `nodetool describering keyspace1` lists 3 endpoints for every one of the 48 ranges, on both arms.
- **disk_access_mode:** kt-probe looks in `/var/log/cassandra` (empty); Cassandra logs to `/opt/cassandra/logs`.
  All six nodes: `DiskAccessMode 'auto' determined to be mmap, indexAccessMode is mmap` (the campaign setting).

## kt-probe fio (13:18–13:25, quiet disks, before calibration)

| Node | IOPS (4k randread QD4) | QD1 latency 0 → 1 ms | Added delay | Loop direct I/O (A9) | Same disk as dm-0 (A6) | Co-tenant on dm-0 | KT_DISK_IOPS |
| --- | --- | --- | --- | --- | --- | --- | --- |
| n01 | 19,120 | 221 → 1,144 µs | 0.92 ms | loop0 dio=1 | yes (vda) | no | 19119 |
| n02 | 23,426 | 200 → 1,001 µs | 0.80 ms | loop0 dio=1 | yes (vda) | no | 23426 |
| n03 | see below | | | loop0 dio=1 | yes (vda) | no | 6193 (median) |
| d01 | 15,515 | 269 → 1,093 µs | 0.82 ms | loop0 dio=1 | yes (vda) | no | 15514 |
| d02 | 21,970 | 175 → 1,008 µs | 0.83 ms | loop0 dio=1 | yes (vda) | no | 21970 |
| d03 | 22,752 | 176 → 998 µs | 0.82 ms | loop0 dio=1 | yes (vda) | no | 22751 |

**n03, three readings (rule fixed by the author before the second and third: `KT_DISK_IOPS` = the median of
three consecutive `kt-fio-baseline.sh` readings):**

| Reading | Time | IOPS | QD1 latency 0 → 1 ms | Added delay |
| --- | --- | --- | --- | --- |
| 1 (kt-probe fio) | 13:24:58 | 8,219.6 | 456 → 1,139 µs | 0.683 ms |
| 2 | 13:33:26 | 6,051.3 | 602 → 1,453 µs | 0.850 ms |
| 3 | 13:35:32 | 6,193.2 | 458 → 1,310 µs | 0.852 ms |

Median 6,193; reading 3 had already written `KT_DISK_IOPS=6193` to n03's `/etc/sigphi-kt/fault.env`, so no edit was
needed. n03's disk is consistently slower than the other five nodes', so its disk fault runs at 25% × 6,193 ≈ 1,548
IOPS. Every reading: direct I/O on, same physical disk, dm-delay back at 0 afterwards.

## Calibration, first run (`kt-calibrate`, detached units on w1 and w2, 13:36:05–14:11:56): failed

Both units exited 1, "no hold sustained". Every hold reached its offered rate; every hold failed the pre-registered
client p99 < 100 ms (whole-hold p99 from cassandra-stress's summary):

| Arm | S | 70% of S | 60% (fallback) | 50% (fallback) |
| --- | --- | --- | --- | --- |
| shared | 3,595 op/s | 2,517/s, p99 125 ms | 2,157/s, p99 176 ms | 1,798/s, p99 1,446 ms |
| dedicated | 6,546 op/s | 4,582/s, p99 534 ms | 3,928/s, p99 634 ms, compactions not stable | 3,273/s, p99 189 ms |

- Not overload: medians 2.8–7.1 ms; the load generators used about 0.8 (w1) and 1.2 (w2) of 4 vCPUs on average.
- After the first 30 s, 12–34% of seconds had a per-second p99 above 100 ms, with spikes of 0.25–3.3 s throughout.
- GC (gc.log, 13:41–14:12): on each node 329–397 stop-the-world pauses (median 37–47 ms, p90 67–98 ms, 15–26 s
  in total) and G1 Remark pauses of 0.4–1.1 s. Cassandra had 93–124 MB in swap (`VmSwap`; swappiness 60); its
  start-up mlockall ("JNA mlockall successful") does not cover memory allocated later.
- The first run's hold outputs are kept on w1 and w2 in `/var/lib/sigphi-kt/calibration/<arm>-run1/`.

**Deviation, step 1 (PREREG.md, Deviations, 2 October 2026), with the author's yes:** `vm.swappiness = 1` in the
campaign's sysctl template and in the nodes' `/etc/sysctl.d/90-sigphi.conf`, applied live (`sysctl -w`), then
`swapoff -a && swapon -a`: swap used 202–229 MB → 0 MB, Cassandra's `VmSwap` → 0, the 2 GB swapfile active again,
Cassandra not restarted (same PID and start time on every node). Heap (1 GB) and on-heap memtables unchanged.

## Calibration, second run (`--skip-saturation` 3595 / 6546, started 14:29:16): stopped after the first hold

| Arm | 70% of S | Achieved | p99 | Longest GC pauses during the hold (all Remark unless noted) |
| --- | --- | --- | --- | --- |
| shared | 2,516/s | 2,515.9/s | 1,041.2 ms | n01 580 ms, n02 648 ms (and a 472 ms young pause), n03 605 ms |
| dedicated | 4,582/s | 4,582.0/s | 256.2 ms | d01 452 ms, d02 607 ms, d03 485 ms |

- Swappiness 1 did not keep Cassandra out of swap: the kernel runs the multi-generational LRU
  (`/sys/kernel/mm/lru_gen/enabled` = 0x0007), and under load Cassandra's `VmSwap` was back to 111–124 MB within
  10 minutes (swap used 161–248 MB per node).
- The shared arm's p99 came from one stall of about 8 s (14:37:01–14:37:08, up to 4.2 s per request). The collectors
  show CPU steal up to 16–17% on n01 and n03 at 14:37:01; n02 at 94–99% CPU for 6 s while swapping in 100–370
  pages/s; n03 at 85–100% CPU with 300–2,200 major faults/s.
- Stopped at 14:43:26 with the author's yes (both units stopped, no stress JVM left); outputs kept in
  `/var/lib/sigphi-kt/calibration/<arm>-run2/`.

**Deviation, step 2, with the author's yes:** swap off on the six nodes (about 14:45): `swapoff -a` (1.9–4.6 s per
node) and the `/swapfile` line in `/etc/fstab` commented out, with `systemctl daemon-reload`, so swap stays off after a
reboot. Swap total 0 MB, no active swap unit, Cassandra's `VmSwap` 0 kB, `/swapfile` kept on disk, swappiness 1;
Cassandra not restarted (same PID and start time on every node). The campaign's roles are not changed beyond the
swappiness line; swap off is recorded as a recommendation for the campaign, together with a re-check of its
memory-fault severities. The kill test's memory hog still works without swap: it squeezes the page cache, which F5
counts as major faults.

## Calibration, third run (`--skip-saturation` 3595 / 6546, swap off, started 14:46:38)

First hold (70% of S), 14:46:38–14:57:05:

| Arm | 70% of S | Achieved | p99 | Compactions | Result | Longest GC pauses (all young) |
| --- | --- | --- | --- | --- | --- | --- |
| shared | 2,516/s | 2,516.0/s | 81.0 ms | stable | sustained | n01 143 ms, n02 90 ms, n03 136 ms |
| dedicated | 4,582/s | 4,582.0/s | 203.0 ms | rising | not sustained | d01 121 ms, d02 132 ms, d03 111 ms |

With swap off, no node paused longer than 143 ms (the 0.45–1.1 s Remark pauses of runs 1 and 2 are gone). The
dedicated arm's failure at 70% is a capacity limit, not GC: pending compactions rose and the typical per-second median
was about 13 ms.

**Shared arm: calibrated** (exit 0, `/var/lib/sigphi-kt/capacity-shared.json` written 15:37:03).

- S = 3,595 op/s. Holds: 70% (2,516/s) sustained, p99 81.0 ms; 80% (2,876/s) not sustained, p99 2,052 ms.
  **100% = 2,516 client op/s (70% of S).**
- Work per client operation: 3.2625 (5%), 3.2560 (20%), 3.2631 (95%); spread 0.2% (limit 10%). Check holds achieved
  126, 503 and 2,388/s.
- **x100:** n01 2,112.6, n02 3,364.4, n03 2,736.2 requests/s (the dynamic snitch sends more reads to faster replicas).
- **Hotspot level 30%:** coordinator work 3,021 (60%), 2,517 (50%), 2,014 (40%) and 1,510 (30%) against
  0.9 × 2,007 = 1,806.

**Dedicated arm: no hold sustained** (exit 1 at 15:17:15, no capacity file):

| Hold | Rate | p99 | Seconds with p99 > 100 ms | Typical median | Compactions |
| --- | --- | --- | --- | --- | --- |
| 70% of S | 4,582/s | 203.0 ms | 50% | 12.5 ms | rising |
| 60% | 3,928/s | 137.2 ms | 26% | 9.2 ms | stable |
| 50% | 3,273/s | 119.0 ms | 22% | 7.3 ms | stable |

GC pauses during the 60% and 50% holds were at most 91–121 ms, so the limit is load: latency falls steadily with
rate, and the closed-loop S overstates what the arm sustains (its 50% is already 30% above the shared arm's 100%).

**Deviation (PREREG.md, Deviations, 2 October 2026), with the author's yes, procedure only:**
`calibration.fallback_fractions` extended from `[0.6, 0.5]` to `[0.6, 0.5, 0.45, 0.40, 0.35, 0.30]`, same criteria
and same S, to find the highest sustained rate (the plan's definition of 100%). Commit ebaf212; the package was synced
to w1, w2 and c0 (`--tags kt --limit w1,w2,c0`, failed=0) and all three carry the committed config.

## Calibration, fourth run (dedicated arm only, `--skip-saturation 6546`, extended ladder, started 15:59:32)

Exit 0 at 17:35:33, `/var/lib/sigphi-kt/capacity-dedicated.json` written. Run 3's dedicated outputs are kept in
`calibration/dedicated-run3/`.

| Hold | Rate | Achieved | p99 | Compactions | Result |
| --- | --- | --- | --- | --- | --- |
| 70% of S | 4,582/s | 4,577.8/s | 4,150.3 ms | rising | no |
| 60% | 3,928/s | 3,927.6/s | 237.5 ms | stable | no |
| 50% | 3,273/s | 3,273.0/s | 137.5 ms | stable | no |
| 45% | 2,946/s | 2,945.9/s | 130.6 ms | stable | no |
| 40% | 2,618/s | 2,618.0/s | 152.4 ms | stable | no |
| 35% | 2,291/s | 2,290.9/s | 110.9 ms | stable | no |
| 30% | 1,964/s | 1,964.0/s | 82.6 ms | stable | **sustained** |

- **100% = 1,963.8 client op/s (30% of S).**
- Work per client operation: 3.2475 (5%), 3.2516 (20%), 3.2646 (95%); spread 0.5%. Check holds achieved 98.0, 393.1 and
  1,866.2/s.
- **x100:** d01 1,593.5, d02 2,229.2, d03 2,592.7 requests/s.
- **Hotspot level 40%:** 60% no (coordinator work 1,623.7 against 0.9 × 1,513.9 = 1,362.5), 50% no (work 1,233.1 but
  compactions rising), 40% ok (work 1,119.9, p99 45.6 ms).
- During the 40% hold the dedicated arm was bound by disk reads (collectors via c0): local read 6.5 ms on d01 against
  2.8–3.4 ms on d02 and d03, dm-0 at 59–89% utilisation, 1,500–2,950 major faults/s, key-cache hits 0.36–0.39.

`kt-sync` (17:36:45, after the dedicated calibration, so that d01–d03 stayed quiet during their holds): 36 hourly raw
files (6 per node), both capacity files and the fio baselines copied to c0.

## Fault probes (`kt-probe faults`, detached units on c0)

**Shared arm** (16:02:27–16:30, while the dedicated arm calibrated; n02 probed under a 20% hold from w1): 7 of 7 PASS,
`probe-shared-faults.json` on c0. Afterwards n02 had no fault left (no unit, default qdisc, dm-delay 0) and the hold on
w1 was stopped by the probe's cleanup.

| Check | Result | Before → during |
| --- | --- | --- |
| CPU burn moves run-queue wait per request (field 3) | PASS | 539,183 → 1,086,865 ns/req |
| dm-delay 1 ms moves latency per I/O (field 7) | PASS | 0.860 → 1.476 ms/IO |
| netem 1 ms moves link RTT (monitor side) | PASS | 1.291 → 2.141 ms |
| Memory hog moves major faults per request (field 5) | PASS | 0.328 → 0.787 /req |
| Memory hog leaves run-queue wait unchanged (field 3, within 30%) | PASS | 1,036,487 → 877,287 ns/req |
| Page cache within 150–600 MB during the hog | PASS | Cached 522–561 MB |
| Disk reads per client read ≥ 0.2 | PASS | 1.80 |

The memory hog works without swap, as the swap-off deviation expected.

**Dedicated arm, first round** (17:39:40–18:08, d02 probed under a 20% hold from w2): 6 PASS, **1 FAIL**; unit exit 1.

| Check | Result | Before → during |
| --- | --- | --- |
| CPU burn moves run-queue wait per request (field 3) | PASS | 389,195 → 1,012,882 ns/req |
| dm-delay 1 ms moves latency per I/O (field 7) | PASS | 0.675 → 1.135 ms/IO |
| netem 1 ms moves link RTT (monitor side) | PASS | 0.252 → 1.273 ms |
| Memory hog moves major faults per request (field 5) | **FAIL** | 1.064 → 1.491 /req (×1.40; ×2 required) |
| Memory hog leaves run-queue wait unchanged (field 3, within 30%) | PASS | 373,404 → 455,403 ns/req |
| Page cache within 150–600 MB during the hog | PASS | Cached 523–560 MB |
| Disk reads per client read ≥ 0.2 | PASS | 7.67 |

**kt-probe static with the capacity files, first round (after calibration):** shared and dedicated arms pass every
check (thread names, run_delay, Jolokia, root-disk budget 33% of 82 GB and 53% of 51 GB, collector overhead, work per
client operation flat: spread 0.2% and 0.5%) except the **data disk budget: FAIL** on all six nodes, 105–109%
(shared, on-disk data 4.38–4.55 GB) and 181–186% (dedicated, 7.53–7.67 GB). The loop files were 16.5–20.4 GB
allocated of 21.5 GB.

**Cause of both FAILs:** the calibrations' overwrites sat in SSTables that size-tiered compaction had not merged:
n02 5 SSTables, 4.46 GB on disk; d02 10 SSTables, 7.81 GB; about 2.48 M partitions × 1,109 bytes ≈ 2.75 GB of
distinct data on every node. On the dedicated arm a read merged versions from several SSTables (7.7 disk reads per
client read against 1.8 shared; 1.06 major faults per request before any fault), so the memory hog had little left to
take; the budget projection multiplied the duplicated on-disk size by five.

**Deviation (PREREG.md, Deviations, 2 October 2026), with the author's yes:** major compaction with split output
(`nodetool compact -s keyspace1 standard1`) on all six nodes as detached units (started 18:16:56), then both arms'
fault and static probes again, and the 96-hour run at the first whole hour at least 2 hours after the compaction
finished. Both calibrations were measured before the compaction and are kept; the dedicated arm's 100% (1,964/s) is
conservative, so its run covers less of its high-load range. Commit b24b378.

**Compaction, first pass** (18:16:56–18:25:58; all six units succeeded; 0 pending compactions everywhere at
18:25:58): 2.70 GB live on every node, but `-s` sized its files from the duplicated input, leaving one 2,529 MB
SSTable on each dedicated node and 2,088 + 440 MB (n03: 2,170 + 358 MB) on the shared nodes.

**Compaction, second pass, with the author's yes** (same command; 18:29:03 to 18:32:10, 0 pending everywhere at
18:34:36): **the same layout on all six nodes**, Data.db 1,264 + 632 + 316 + 158 + 79 + 79 MB, 2.70 GB live.
Settling time counts from 18:34:36, so **the healthy run starts at 21:00:00**.

**Fault probes, round 2** (both arms in parallel, 18:35:36–19:04; first-round results kept on c0 as
`probe-<arm>-faults.round1.json`, these as `.round2.json`):

| Check | Shared (n02) | Dedicated (d02) |
| --- | --- | --- |
| CPU burn moves run-queue wait per request (field 3) | PASS 310,313 → 745,735 | PASS 184,879 → 484,235 |
| dm-delay 1 ms moves latency per I/O (field 7) | PASS 0.366 → 1.692 ms | PASS 0.765 → 1.128 ms |
| netem 1 ms moves link RTT (monitor side) | PASS 1.070 → 2.200 ms | PASS 0.307 → 1.312 ms |
| Memory hog moves major faults per request (field 5) | PASS 0.136 → 0.467 | PASS 0.096 → 0.373 (×3.9; ×1.4 before the compaction) |
| Memory hog leaves run-queue wait unchanged (field 3, within 30%) | **FAIL** 355,934 → 566,595 (+59%) | PASS 184,301 → 213,530 (+16%) |
| Page cache within 150–600 MB during the hog | PASS 560–582 MB | PASS 559–584 MB |
| Disk reads per client read ≥ 0.2 | PASS 1.51 | PASS 1.07 |

The dedicated arm passes everything: the compaction fixed its memory-hog failure. The shared failure is an arm-wide
CPU-steal event, not the hog. Over the same windows (baseline 18:52:49–18:57:49, hog 18:58:09–19:02:49; the memory
fault ran 18:57:49–19:02:51), from the collectors:

| Node | Fault | Run-queue wait per request | Change | CPU steal | Major faults/s |
| --- | --- | --- | --- | --- | --- |
| n02 | memory hog | 355,934 → 572,508 ns | +61% | 0.4% → 2.6% | 75 → 254 |
| n01 | none | 386,610 → 676,366 ns | +75% | 0.9% → 5.8% | 108 → 113 |
| n03 | none | 593,557 → 749,015 ns | +26% | 3.2% → 5.7% | 39 → 40 |

Steal rose on all three shared droplets, and the run-queue wait of the two nodes without any fault rose as much as
n02's; the hog moved only what it should (major faults on n02). The probe compares n02 with itself, so it charged the
arm's steal to the hog. With the author's yes, the shared fault probes were run again (round 3) under the same rules.

**Fault probes, round 3** (shared arm only, 19:34:09–20:02; unit exit 0; round-2 results kept on c0 as
`probe-<arm>-faults.round2.json`): **7 of 7 PASS.**

| Check | Result | Before → during |
| --- | --- | --- |
| CPU burn moves run-queue wait per request (field 3) | PASS | 394,057 → 982,333 ns/req |
| dm-delay 1 ms moves latency per I/O (field 7) | PASS | 0.451 → 1.084 ms/IO |
| netem 1 ms moves link RTT (monitor side) | PASS | 1.010 → 2.103 ms |
| Memory hog moves major faults per request (field 5) | PASS | 0.153 → 0.388 /req |
| Memory hog leaves run-queue wait unchanged (field 3, within 30%) | PASS | 602,204 → 550,465 ns/req (−9%) |
| Page cache within 150–600 MB during the hog | PASS | Cached 558–588 MB |
| Disk reads per client read ≥ 0.2 | PASS | 1.32 |

Note for day 6: when a probe's hold ends, its `kt-runner hold` and the cassandra-stress shell wrapper get SIGTERM, but
the wrapper's Java child, started with `nohup` outside systemd, kept running until its own duration ran out (seen on
w1 after round 3, gone by 20:03:47). Holds started by `kt-faults` may behave the same way; under the healthy-run units
systemd stops the whole control group.

**kt-probe static with the capacity files, after the compaction** (20:04): **no FAIL on either arm.** PASS on all six
nodes for thread names, run_delay, Jolokia, collector overhead (0.005–0.008 vCPU), **data disk budget 74% (shared,
3.03 GB) and 68% (dedicated, 2.82 GB)**, root-disk budget 33% of 82 GB and 53% of 51 GB (loop files 16.9–20.4 GB
allocated of 21.5 GB), and work per client operation flat (spread 0.2% shared, 0.5% dedicated). The two informational
lines are explained above: replication factor 3 (verified with nodetool) and `disk_access_mode` (mmap, in
`/opt/cassandra/logs`).

## Start of the healthy run

- **Start: 2026-10-02 21:00:00 UTC**, the same on both arms: the first whole hour at least 2 hours after the second
  compaction pass (0 pending compactions everywhere at 18:34:36), the plan's settling rule after the populate, applied
  to the compaction. The populate ended at 13:14:42.
- Every day-1 check passed or is explained above (replication factor via nodetool, `disk_access_mode` from the log),
  so the runners were launched at 20:05:32 without a further question, as agreed with the author:

  ```bash
  # w1 (w2: --arm dedicated, capacity-dedicated.json)
  systemd-run --unit=kt-runner -p Restart=on-failure /opt/sigphi/killtest/bin/kt-runner run --arm shared \
       --hosts /opt/sigphi/killtest/hosts.json --capacity /var/lib/sigphi-kt/capacity-shared.json \
       --start 2026-10-02T21:00:00Z --days 2 3 4 5
  ```

- Schedule (dry run on the laptop with the same arguments): 756 steps per arm, 189 a day, days 2–5 from
  2026-10-02 21:00:00 to **2026-10-06 21:00:00**; the first step is the 50% buffer (1,258/s shared, 982/s dedicated);
  the hotspot coordinator rotates n01 → n02 → n03 → n01 and d01 → d02 → d03 → d01 by day.
- Day 6 (faults) can start from 2026-10-06 21:00.

## Summary

| | Shared arm | Dedicated arm |
| --- | --- | --- |
| Droplets | n01–n03 s-2vcpu-4gb, w1 | d01–d03 c2-2vcpu-4gb (A8), w2 |
| Saturation estimate S | 3,595 op/s | 6,546 op/s |
| 100% (client op/s) | 2,516 (70% of S) | 1,964 (30% of S; conservative, measured before the compaction) |
| x100 (requests/s) | n01 2,112.6, n02 3,364.4, n03 2,736.2 | d01 1,593.5, d02 2,229.2, d03 2,592.7 |
| Hotspot level | 30% | 40% |
| Work per client operation, spread | 0.2% | 0.5% |
| KT_DISK_IOPS | n01 19119, n02 23426, n03 6193 (median of three) | d01 15514, d02 21970, d03 22751 |
| Final fault probes | 7/7 PASS (round 3) | 7/7 PASS (round 2) |
| Final static probes | PASS | PASS |

- **Apply:** 2026-10-02 12:25:01. **Start:** 2026-10-02 21:00:00. Day 1 cost about 8.6 h × $0.478 ≈ $4.10.
- **Deviations recorded in PREREG.md (no test data open):** swap off on the six nodes, with swappiness 1 in the
  campaign's sysctl template; the calibration fallback ladder extended to 30% of S; the split-output major compaction
  (two passes) and the 2-hour settling rule after it.
- **Fixes:** fc3ef42 (package directory on c0 and the load generators).
- **For the campaign:** turn swap off (swappiness 1 alone does not keep Cassandra out of swap on this kernel) and
  re-check its memory-fault severities; cqlsh of Cassandra 4.1.9 does not run on Ubuntu 24.04's Python 3.12.

**Start confirmed** (watcher at 21:02 and 21:18): both `kt-runner` units active with no restart; stress at
`fixed=1258/s` (shared) and `fixed=982/s` (dedicated), mix write 1 : read 3. The first day-2 step (buffer at 50%,
ended 21:16) achieved 0.9998 (shared) and 1.0002 (dedicated) of offered, p99 53.2 and 16.4 ms, load-generator CPU 0.23
and 0.18; no step under the achieved guard. `kt-health` on c0: all healthy, every collector fresh, the fuller file
system on every node is the root disk (27–31% shared, 50% dedicated), 16.1–16.5 GB free, largest SSTable 1.33 GB.
