# Confirmatory test (A10), day 2 (burn-in): 2026-10-17 21:00 – 2026-10-18 21:00 UTC

Written on 2026-10-19, about 06:10–06:40 UTC, during day 3 (burn-in). Day 4 (the first training day) starts at 21:00
UTC today. Day 2 is burn-in (A10:328, "Data are kept, not used for training"), so reading its raw files is allowed.
Nothing on the nodes, w1 or c0 was changed. No nodetool was run. The only node access was `kt-sync --captures`
(cqlsh and df, A10 9.5) and `scp` of the Cassandra `system.log` files.

Note on `DAY1.md:360`: it says "day 2 ends 2026-10-17 21:00". That was written before the start moved. With the start
at 2026-10-17 21:00 (`DAY1.md:422`), day 2 ends at 2026-10-18 21:00, and that is the boundary used below.

## Sync (step 5)

- **kt-sync on c0** (started about 06:08:20 UTC, 43 s). Command:
  `kt-sync --config /opt/sigphi/killtest/config/confirm.yaml --hosts /opt/sigphi/killtest/hosts.json --dest
  /opt/sigphi/results/confirm --day-end $(date -u -d "2026-10-18 21:00" +%s) --captures`.
  - Result: rc 0; "402 raw files, 1 step logs"; raw folder 497M.
  - New captures: `compaction_history-d0x-20261019T060904.csv` for all six nodes, plus one more line in each
    `df-d0x.jsonl`.
- **Kill-test checks:**
  - c0: "kill-test folder absent on c0: OK";
  - laptop: `find results/killtest -newermt '2026-10-16 00:00' | wc -l` = **0**.
- **rsync to the laptop** (`c0:/opt/sigphi/results/confirm/` → `results/confirm/`): rc 0, 265 new files.
  - All of them are under `raw/`, `runner/dedicated/stress/` and `captures/`.
  - Changed files: the six `df-*.jsonl`, `runner/dedicated/health.jsonl` and `steps.jsonl`. Each change only adds
    lines.
  - Nothing landed in `results/killtest/` (the second count above was taken after the rsync).
- **Runner, day 2** (`runner/dedicated/steps.jsonl`, `day` = 2):
  - 189 steps, `errors` 0 on every step, `rc` 0 on every step;
  - `loadgen_cpu` maximum **0.563** (seq 144), under the 0.70 guard;
  - **8 steps under the achieved guard** (`health.jsonl`: seq 59, 94, 95, 96, 97, 146, 147, 148).
- **Day 3 so far** (an operational count, not analysed): 64 steps; 2 under the guard: seq 28 (95%, 0.973) and seq 34
  (90%, 0.917).
- **CPU models, day 2** (collector `plat.model`, every minute): unchanged all day. d01 8168; d02, d05 8280; d03, d04,
  d06 8358.

## How the numbers below were computed

Read-only scripts in the laptop scratchpad (`…/scratchpad/d2/{load,metrics,steps,cost}.py`). They read the
collectors' hourly files `raw/d0x/*.jsonl.gz` from 17 Oct 20:00 to 18 Oct 21:00, plus the calibration hours of
16 Oct 13:00–15:00. Each step's window starts 60 s after the step starts, matching PREREG's transient flag.

| Field | What it is | Source in the raw record |
| --- | --- | --- |
| CPU busy | Share of node CPU in user, nice, system, irq and softirq | `cpu` jiffies |
| steal, iowait | Shares of node CPU | `cpu` jiffies |
| CPU pressure | Share of time with some task waiting for a CPU | `psi.cpu[0]` |
| run-queue wait | Mean number of Cassandra threads waiting for a CPU | `thr.all[3]` (schedstat wait_ns) |
| wait share | wait / (wait + run) | `thr.all` |
| disk latency per I/O | (read ticks + write ticks) / (reads + writes) | `disk.vda`, `disk.dm-0` |
| compaction | Pending and table-pending compactions, live SSTables, bytes compacted per s, compaction-thread CPU | `jmx.cp_pending`, `jmx.tbl_pending_compactions`, `jmx.tbl_live_sstables`, `jmx.cp_bytes`, `thr.compaction` |
| GC | Young-GC ms per s, largest 10-s GC sum, old-GC count | `jmx.gc_g1_*` |
| thread-pool backlog | Peak pending tasks | `jmx.tp_read_pending`, `jmx.tp_mutation_pending` |
| dropped messages, timeouts | Change over the step | `jmx.drop_mutation`, `jmx.drop_read`, `jmx.cr_*_timeouts` |
| cluster cost per op | CPU cores busy and vda bytes read, summed over the six nodes, per coordinator client op/s | `cpu`, `disk.vda`, `jmx.cr_read_count + cr_write_count` |

Top-tier merges (`bytes_in` > 7 GB) are taken from the 19 Oct `compaction_history` captures, which still hold all
of day 2.

## A. The 8 guard steps

Per node, over each guard step:

| Seq (start) | Level | Ratio | CPU busy d01 / d02–d06 | Run-queue wait d01 / d02–d06 | Steal | iowait | vda ms/IO | Pending compactions (cp / table) | Compaction CPU (cores) | GC ms/s | Read / mutation pending, peak | Dropped, timeouts |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 59 (06:04) | 90 | 0.928 | 0.82 / 0.97–0.99 | 6.8 / 30.0–33.2 | ≤ 0.007 | ≤ 0.10 | 0.15–1.19 | 2–3 / 1 | 0.01–0.08 | 12–24 | 113–254 / 9–41 | 0, 0 |
| 94 (10:41) | 80 | 0.979 | 0.95 / 0.96–0.98 | 22.9 / 27.1–31.4 | ≤ 0.007 | ≤ 0.03 | 0.15–1.56 | 2 / 1 | 0.00–0.10 | 21–24 | 116–285 / 4–30 | 0, 0 |
| 95 (10:46) | 90 | 0.852 | 0.97 / 0.96–0.98 | 21.8 / 27.8–32.1 | ≤ 0.008 | ≤ 0.02 | 0.15–1.68 | 2–3 / 1 | 0.01–0.16 | 21–24 | 56–263 / 2–39 | 0, 0 |
| 96 (10:51) | 95 | 0.812 | 0.90 / 0.96–0.99 | 20.0 / 27.1–34.0 | ≤ 0.007 | ≤ 0.06 | 0.16–1.89 | 2–3 / 1 | 0.00–0.15 | 22–23 | 141–200 / 8–26 | 0, 0 |
| 97 (10:56) | 90 | 0.865 | 0.88 / 0.96–0.99 | 13.3 / 28.2–33.7 | ≤ 0.007 | ≤ 0.06 | 0.16–1.70 | 2–3 / 1 | 0.01–0.19 | 22–28 | 113–317 / 11–58 | 0, 0 |
| 146 (15:34) | 85 | 0.960 | 0.94 / 0.96–0.98 | 24.6 / 26.8–32.6 | ≤ 0.007 | ≤ 0.04 | 0.15–1.69 | 2 / 1 | 0.01–0.04 | 15–24 | 146–286 / 5–32 | 0, 0 |
| 147 (15:39) | 84 | 0.964 | 0.96 / 0.96–0.99 | 26.6 / 26.5–34.8 | ≤ 0.006 | ≤ 0.02 | 0.16–1.55 | 2 / 1 | 0.01–0.07 | 14–23 | 88–228 / 5–40 | 0, 0 |
| 148 (15:44) | 81 | 0.977 | 0.95 / 0.96–0.99 | 25.6 / 26.9–32.8 | ≤ 0.007 | ≤ 0.03 | 0.16–1.53 | 1–3 / 0–1 | 0.01–0.09 | 14–23 | 68–221 / 5–44 | 0, 0 |

- **Wait share:** 0.94–0.96 on d02–d06 in every guard step; d01 0.83–0.94.
- **Old-generation GC:** 0 in every guard step.
- **Largest 10-s GC sum:** 191–450 ms.
- **vda latency:** d01's disk is the slow one (1.2–1.9 ms per I/O); every other node is at 0.15–0.36 ms.

**Passing steps at the same levels on day 2** (normal mix). For each step, the median over nodes; then the mean over
steps, with the range in brackets:

| Level | Steps | CPU busy | Run-queue wait | Steal | iowait | vda ms/IO | cp / table pending (peak) | Compaction CPU | GC ms/s | Read pending (peak) | Dropped |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 80 | 11 | 0.87 [0.77–0.97] | 10.5 [4.7–30.5] | 0.000 | 0.03 | 0.21 | 2 / 1 | 0.03 | 19.5 | 73 [6–156] | 0 |
| 81 | 3 | 0.92 [0.89–0.95] | 14.4 [10.0–21.6] | 0.000 | 0.02 | 0.21 | 2 / 1 | 0.02 | 21.0 | 79 | 0 |
| 84 | 3 | 0.92 [0.89–0.97] | 15.9 [9.3–28.6] | 0.000 | 0.02 | 0.21 | 2 / 1 | 0.02 | 21.2 | 96 | 0 |

The 90% and 95% block, sweep and spike steps show the same contrast (the full table is under B). For example, the
passing 90% steps at 01:36 and 12:00 ran at node CPU 0.60–0.90 with run-queue wait 1.9–9.8. Guard step 59 at 90% ran
at 0.97–0.99 with run-queue wait 30–33.

**Reading:**

1. **Not one node, not d01.** In every guard step, d02–d06 are all at CPU busy 0.96–0.99, with 27–35 Cassandra
   threads waiting for a CPU. d01, the oldest CPU, is never the busiest. In step 59 it was the least busy (0.82).
2. **What is not the cause:**
   - steal (≤ 0.008);
   - iowait (≤ 0.10, d01 only);
   - disk latency (unchanged from passing steps);
   - GC (the same 14–28 ms/s as passing steps, no old-generation GC);
   - dropped messages and client timeouts (0 everywhere);
   - a compaction backlog: pending compactions are 1–3 and table-pending 0–1, the same values as in every passing
     step, and compaction-thread CPU is at most 0.19 cores.
3. **What is the cause: the cost of a read changes with the size-tiered compaction cycle.**
   - Each node runs a cycle of about 5 h. It ends in one top-tier merge of the whole table (about 8.5 GB in, 2.6 GB
     out, about 4 min at 30–45 MB/s).
   - Day-2 top merges per node:
     - d01: 23:53, 05:42, 11:02, 16:06;
     - d02: 01:20, 07:04, 12:06, 17:15;
     - d03: 00:52, 06:22, 11:12, 16:00;
     - d04: 01:26, 07:06, 12:08, 17:15;
     - d05: 01:05, 06:36, 11:18, 16:14;
     - d06: 01:02, 06:24, 11:15, 16:05.
   - Between merges, overwritten rows pile up in more SSTables. Disk reads per client op then climb from about
     100–180 KB to about 470–500 KB, and the cluster's CPU per op climbs from about 1.1 ms to about 1.65 ms.
     Most of the extra CPU is system time.
   - Right after the merge, both drop back.
4. **Do the guard steps line up with compactions?** With the cycle, yes; with compactions running, no.
   - All 8 guard steps fall 251–291 min after the last top merge (node median). They end 16–38 min before the next
     one.
   - Every passing 80–95% step with a known phase falls earlier in the cycle, except seq 98, 144 and 145 (see B).
   - The merge itself runs after the guard step, not during it.

## B. All 80–95% steps on day 2

49 steps (spikes and the burst step included). Columns:

- **Ratio:** `achieved_ratio` from `steps.jsonl`.
- **p99:** `p99_ms` from `steps.jsonl`.
- **KB/op and CPU ms/op:** summed over the six nodes, per client op.
- **Phase:** minutes since the node's last top merge and minutes to its next one, each the median over the six nodes.
  The first rows have "–" because no top merge before 17 Oct 21:00 is in the captures' day-2 window.

| Seq | Start (18 Oct unless marked) | Segment | Level % | achieved/offered | p99 ms | Guard | Disk read KB/op | CPU ms/op | Min since last top merge (node median) | Min to next (node median) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 6 | 22:08 (17 Oct) | block | 95 | 0.9999 | 352.6 |  | 276.9 | 1.294 | - | 168 |
| 9 | 22:32 (17 Oct) | block | 90 | 0.9996 | 509.6 |  | 324.7 | 1.367 | - | 144 |
| 10 | 22:40 (17 Oct) | block | 80 | 0.9979 | 147.1 |  | 347.4 | 1.493 | - | 136 |
| 14 | 23:12 (17 Oct) | block | 95 | 0.9957 | 3,214.9 |  | 359.1 | 1.340 | - | 104 |
| 17 | 23:36 (17 Oct) | block | 90 | 0.9916 | 4,219.5 |  | 417.8 | 1.441 | - | 80 |
| 20 | 00:00 | block | 80 | 1.0011 | 807.4 |  | 369.8 | 1.500 | 7 | 65 |
| 32 | 01:36 | block | 90 | 0.9999 | 93.8 |  | 109.8 | 1.090 | 32 | 286 |
| 33 | 01:44 | block | 95 | 1.0000 | 120.5 |  | 147.0 | 1.133 | 40 | 278 |
| 34 | 01:52 | block | 80 | 0.9999 | 73.0 |  | 175.4 | 1.217 | 48 | 270 |
| 39 | 02:32 | block | 95 | 0.9999 | 608.7 |  | 241.0 | 1.258 | 88 | 230 |
| 41 | 02:48 | block | 80 | 1.0000 | 251.3 |  | 225.6 | 1.335 | 104 | 214 |
| 45 | 03:20 | block | 90 | 0.9998 | 154.7 |  | 270.4 | 1.321 | 136 | 182 |
| 50 | 04:00 | block | 80 | 0.9999 | 226.1 |  | 319.9 | 1.473 | 176 | 142 |
| 52 | 04:16 | block | 95 | 0.9888 | 5,150.6 |  | 370.9 | 1.356 | 192 | 126 |
| 53 | 04:24 | block | 90 | 0.9991 | 246.9 |  | 390.8 | 1.421 | 200 | 118 |
| 59 | 06:04 | block | 90 | 0.9281 | 35,064.4 | **yes** | 425.4 | 1.504 | 291 | 38 |
| 64 | 06:44 | block | 95 | 0.9979 | 373.0 |  | 179.8 | 1.198 | 41 | 256 |
| 67 | 07:08 | block | 80 | 0.9982 | 88.9 |  | 147.4 | 1.211 | 38 | 241 |
| 71 | 07:40 | block | 90 | 1.0000 | 688.9 |  | 203.3 | 1.255 | 70 | 209 |
| 76 | 08:20 | block | 95 | 0.9998 | 240.0 |  | 250.6 | 1.260 | 110 | 169 |
| 78 | 08:36 | block | 80 | 0.9991 | 111.3 |  | 255.2 | 1.366 | 126 | 153 |
| 81 | 09:02 | spikes | 95 | 1.0003 | 809.5 |  | 303.0 | 1.324 | 152 | 132 |
| 83 | 09:15 | spikes | 95 | 1.0052 | 1,116.7 |  | 327.0 | 1.318 | 165 | 119 |
| 85 | 09:28 | spikes | 95 | 1.0006 | 813.7 |  | 347.5 | 1.340 | 178 | 106 |
| 86 | 09:31 | burst (burst mix) | 80 | 0.9999 | 110.9 |  | – | – | – | – |
| 94 | 10:41 | sweep | 80 | 0.9790 | 5,809.1 | **yes** | 493.5 | 1.635 | 251 | 31 |
| 95 | 10:46 | sweep | 90 | 0.8521 | 42,647.7 | **yes** | 504.5 | 1.680 | 256 | 26 |
| 96 | 10:51 | sweep | 95 | 0.8117 | 54,794.4 | **yes** | 499.3 | 1.660 | 261 | 21 |
| 97 | 10:56 | sweep | 90 | 0.8651 | 38,923.1 | **yes** | 471.4 | 1.634 | 266 | 16 |
| 98 | 11:01 | sweep | 80 | 1.0025 | 2,267.0 |  | 428.6 | 1.540 | 271 | 36 |
| 108 | 12:00 | block | 90 | 0.9999 | 189.0 |  | 181.3 | 1.249 | 53 | 242 |
| 109 | 12:08 | block | 95 | 0.9999 | 121.4 |  | 164.6 | 1.181 | 51 | 234 |
| 111 | 12:24 | block | 80 | 1.0000 | 172.6 |  | 204.6 | 1.308 | 67 | 218 |
| 120 | 13:24 | diurnal | 81 | 0.9998 | 215.1 |  | 291.1 | 1.431 | 127 | 161 |
| 121 | 13:29 | diurnal | 84 | 1.0000 | 154.9 |  | 274.6 | 1.392 | 132 | 156 |
| 122 | 13:34 | diurnal | 85 | 0.9999 | 215.9 |  | 285.6 | 1.389 | 137 | 151 |
| 123 | 13:39 | diurnal | 84 | 1.0003 | 187.3 |  | 304.3 | 1.409 | 142 | 146 |
| 124 | 13:44 | diurnal | 81 | 0.9999 | 232.7 |  | 316.9 | 1.427 | 147 | 141 |
| 144 | 15:24 | diurnal | 81 | 1.0045 | 1,438.6 |  | 438.8 | 1.552 | 247 | 41 |
| 145 | 15:29 | diurnal | 84 | 0.9945 | 1,623.2 |  | 454.9 | 1.537 | 252 | 36 |
| 146 | 15:34 | diurnal | 85 | 0.9601 | 12,163.5 | **yes** | 468.5 | 1.564 | 257 | 31 |
| 147 | 15:39 | diurnal | 84 | 0.9639 | 10,821.3 | **yes** | 484.5 | 1.595 | 262 | 26 |
| 148 | 15:44 | diurnal | 81 | 0.9768 | 7,105.2 | **yes** | 495.7 | 1.623 | 267 | 21 |
| 168 | 17:50 | block | 90 | 1.0000 | 171.3 |  | 151.9 | 1.185 | 100 | 226 |
| 170 | 18:06 | block | 95 | 0.9998 | 350.0 |  | 183.6 | 1.220 | 116 | 210 |
| 173 | 18:30 | block | 80 | 0.9999 | 114.4 |  | 218.8 | 1.338 | 140 | 186 |
| 181 | 19:34 | block | 80 | 1.0001 | 516.4 |  | 297.0 | 1.460 | 204 | 122 |
| 182 | 19:42 | block | 90 | 0.9997 | 212.2 |  | 307.0 | 1.354 | 212 | 114 |
| 186 | 20:14 | block | 95 | 0.9987 | 810.0 |  | 352.6 | 1.337 | 244 | 82 |

**How close the passing steps came:**

- **Lowest passing ratios:** 0.9888 (seq 52, 95%), 0.9916 (seq 17), 0.9945 (seq 145), 0.9957 (seq 14).
- **p99 above 1 s while passing:** 7 of the 41 passing steps (seq 14, 17, 52, 83, 98, 144, 145). Seq 98 (80%) passed
  at 1.0025 only by catching up the backlog of the sweep before it, at node CPU 0.96–0.99.
- **p99 under the calibration's 100 ms "sustaining" limit:** 3 of the 41 passing steps (seq 32, 34, 67; plan:88).
- **The pattern:** KB/op above about 420 at 80% or more is a guard step or a near miss; KB/op under about 400 always
  passed.

## C. Pending compactions, SSTables, disk use: cycling, not trending

Hourly over day 2. Min–max over the six nodes; the first three columns are the hour's peak on each node.

- Hours 21:00–03:59: live SSTables 10–15, cp pending peak 2–5, table pending 1, data used 0.145–0.449.
- Hours 04:00–05:59 (the 04:56 repair step streams SSTables): live SSTables 17–50, cp pending 5, table pending 1.
- Hours 06:00–20:59: live SSTables 11–18, cp pending 2–4, table pending 1.
- Data-device use: per cycle, a minimum of 0.145–0.195 and a maximum of 0.416–0.507 (just before the top merge,
  which needs room for its output). Data bytes per node range from 3.3 to 12.5 GB.
- Largest SSTable: 2.59–2.71 GB from 01:00 on.
- Root file system (loop file and raw files): 0.501–0.599 at 21:00, then 0.604–0.607 from 01:00 to the end of the day.

**Trend.** None. Pending compactions are flat at 1–3, with 4–5 only during the repair hour and at merge times. The
Risks-table compaction-backlog trigger (plan:230, "if they trend up over a day") is **not met**. Everything moves
with the roughly 5-hour cycle:

- disk use;
- data bytes;
- SSTable count;
- disk reads per op;
- CPU per op.

The cycle minima and maxima on day 2 have no clear direction:

| Cycle | Max disk use before the merge | Min KB/op after the merge |
| --- | --- | --- |
| 1 | 0.449 | 110 |
| 2 | 0.434 | 147–180 |
| 3 | 0.482 | 165–181 |
| 4 | 0.507 | 126–152 |

**Compared with day 1:**

| | Calibration, 16 Oct (95% step 13:58–14:00) | Pre-start, 17 Oct 12:00–21:00 (idle) | Day 2 at 90–95% |
| --- | --- | --- | --- |
| Client op/s | 8,687 | – | 8,229–8,690 when passing |
| Cluster CPU cores busy (of 12) | 8.29 | – | 8.97–11.75 |
| CPU ms per op | **0.955** | – | **1.09–1.68** |
| Disk read KB per op | **49** | – | **110–505** |
| Live SSTables per node | 6–9 | 2–9 | 10–18 (repair hour up to 50) |
| cp pending (peak) | 0–2 | 0–1 | 2–5 |
| Data bytes per node | – | 4.5–6.1 GB | 3.3–12.5 GB |

Calibration ran about an hour after the populate. The table had not yet built up overwritten rows, so a client op
cost 0.955 ms of CPU and 49 KB of disk reads. The calibration's own pending compactions were stable, as plan:88
requires. The day-2 state differs: no day-2 phase is as cheap as calibration. Even right after a top merge, an op
costs 14–19% more CPU (1.09–1.13 ms) than at calibration, and just before a merge it costs 68–76% more
(1.60–1.68 ms).

- **Throughput at saturation in the guard steps:** 6,990–7,630 op/s, that is 76–83% of the calibrated 100%
  (`client_ops_100` 9,144.59).
- **Steps at 80% or more at that phase of the cycle:** cannot be sustained.

The burn-in did what A10 wanted it to (the disks refilled, row 3), and in doing so it moved the real capacity below the
calibrated 100% for part of every cycle.

## D. d01's late samples

- **Count.** The collector's `late` counter on d01 reached 595 on day 2; there are 595 gaps in d01's 1-s records,
  1,683 missing seconds in all, the longest 8 s.
  - The other nodes have no gaps: d02–d06 hold all 86,400 records.
  - Samples taking more than 1 s: d02 10, d04 1, d05 82, d03 and d06 0.
- **When.** 592 of the 595 gaps start at a second divisible by 10.
  - That is the sample that also reads every Cassandra thread's `/proc/<pid>/task/*/{stat,schedstat}`, Jolokia and
    `ss` (`thread_every_s`, `jolokia_every_s`, `ss_every_s` = 10).
  - In guard step 95 that sample took 2.30 s on average (max 5.45 s) on d01, against 0.33 s (max 0.61 s) on d03; the
    other samples take 0.004–0.014 s.
  - The 10-s sample itself is written; the collector then skips ahead (`kt_collector.py:800–802`), so the gap is in the
    1-s samples after it.
- **Against the steps.** Every gap falls inside a step. Apart from one gap each in seq 57 (50%, repair) and seq 171
  (40%), they occur at 60% and above, mostly at 80% and above, whenever d01's CPU busy is about 0.85 or more:
  - the 8 guard steps: 16–23 gaps each, 26–80 s missing;
  - other high-load steps:
    - seq 17 (90%): 112 s;
    - seq 53 (90%): 120 s;
    - seq 186 (95%): 79 s;
    - the diurnal peak 143–150: 47–65 s each.
  - The night's low-load hours have none.
- **d01's hotspot step.** Seq 1 (21:16–21:36, 20%) has **no gaps**; d01's CPU was low. Day 2 has no other d01
  hotspot step.
- **d01's CPU at those times:** 0.82–0.97 in the guard steps, below the other nodes (0.93–0.99). d01 is the oldest CPU (8168), so the
  thread scan is slowest there. These are collector delays on a busy node, not a node fault.

## E. Cassandra logs since 17 Oct 21:00

The six `system.log` files were copied to the laptop scratchpad (`…/scratchpad/cass-logs/`): the 17 Oct and 18 Oct
zips, and the current file up to about 06:17 UTC on 19 Oct. Day 3 is included up to that time.

| | d01 | d02 | d03 | d04 | d05 | d06 |
| --- | --- | --- | --- | --- | --- | --- |
| Lines (all INFO) | 10,004 | 10,028 | 10,247 | 9,919 | 10,503 | 10,508 |
| WARN / ERROR | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Dropped messages | 0 | 0 | 0 | 0 | 0 | 0 |
| Hints (any line) | 0 | 0 | 0 | 0 | 0 | 0 |
| Timeouts, DOWN/UP | 0 | 0 | 0 | 0 | 0 | 0 |
| GCInspector, young GC ≥ 200 ms | 5 (208–233 ms) | 6 (210–335 ms) | 0 | 0 | 1 (219 ms) | 0 |
| "Some operations were slow" (day 2 / day 3 so far) | 54 / 10 | 5 / 3 | 3 / 1 | 2 / 1 | 1 / 2 | 1 / 0 |

- **GC pauses.** None falls inside a guard step.
  - d02: 00:06, 04:57 (335 ms, during the repair step), 12:06, 20:06, and two at 00:06 on 19 Oct.
  - d01: 22:01, 12:04 (×2), 16:04, 16:05. The last two coincide with d01's 16:06 top merge.
  - d05: 04:10.
  - JMX shows 0 old-generation collections on every node all day.
- **Slow-operation notices.** d01's are spread over the whole day (21:08 to 20:15), not grouped at the guard steps.
  d01 has the slow disk (1.2–1.9 ms per I/O).
- **Other lines.** The rest of the log is the expected:
  - flushes (MEMTABLE_LIMIT);
  - compactions;
  - index-summary redistribution;
  - the 04:56 repair step's sessions and streams;
  - connection set-ups.
- **gc.log** rotates about every 1.5 min (10 files of 10 MB), so it covers only the last ~15 min and none of day 2.
  The GC figures above come from JMX and `GCInspector`.

## F. What the rules say

| Source | Text | Applies to day 2? |
| --- | --- | --- |
| A10 | No guard rule, no step exclusion, no minimum share of valid steps, no invalid-day definition. A10:10: "Anything not listed there follows `PREREG.md`". A10:328: days 2–3 are burn-in, "Data are kept, not used for training" | — |
| PREREG | No achieved-guard rule. Exclusions (PREREG:30–39) are transient, burst, mix change, buffer, idle and hot; guard steps are not among them. The bin is the node's measured x_req (PREREG:41–45) | — |
| Code | `kt-runner` only flags (`bin/kt-runner:229–234`). `ktlib/analysis` never reads `achieved_ratio`. `ingest.py:420–421` puts guard-step intervals into the fits, residuals and false-alarm set like any others, binned by measured x_req (`ingest.py:305, 342`) | — |
| CLAUDE_CONFIRM.md 3 | When a guard fires: "report what fired, where, since when and the numbers; propose the Risks-table response; wait" | Yes: this note |
| Plan Risks, row "Load generator saturates" (plan:229) | "w1 and w2 kept under 70% CPU, resized to c-4 if not"; A10:303: resize "if its CPU passes 0.70 at the calibrated 95% step" | **Not met**: w1 max 0.563 on day 2, 0.445 at calibration |
| Plan Risks, row "Compaction backlog grows near 95%" (plan:230) | "100% is defined with pending compactions stable; if they trend up over a day, the top level drops to 90% and that day is re-run" | **Not met**: pending compactions flat (C). Guard steps also occur at 80–90%, which dropping the top level would not reach |
| Plan Risks, row "Waiting fields near saturation" (plan:231) | "A half-percent capacity drift moves run-queue wait by about 0.2Δ₀ at 90% demand: a false kill \| The knee rule and peer-relative residuals" | The risk is present here at a far larger size (capacity moves by about 30% within each cycle). A10 does not use the knee rule for decisions (A10 row 12) |
| Kill test DAY4.md:27–30 | The author's standing decision for the kill test's shared arm: "every shared-arm step under the achieved guard is kept as recorded and judged by the verdict"; the reason was steal and no compaction backlog | A precedent, not a rule for A10 |
| CLAUDE_CONFIRM.md:65, 17; PREREG:10 | "Never tune a threshold, a line, a load bin or a day count after seeing test data"; `config/confirm.yaml` frozen at the tag; stages refuse a different load-bin scale unless `--deviation` | Any change to levels, `client_ops_100`, guards, exclusions or days is a dated deviation, and it has to be agreed before day 4 |
| CLAUDE_CONFIRM.md 3 | Days 2–10: no restart of Cassandra, the collectors or the runners; no `nodetool compact`, `repair` or `cassandra-stress` by hand | Rules out a recalibration or a major compaction without a deviation |

**No pre-registered remedy is triggered by day 2.** The two remedies with a trigger (c-4 resize, top level to 90%) do
not meet it, and neither addresses the cause.

## Decision (the author, 19 October, during day 3)

1. **Option 2 dropped.** It was a reported-only sensitivity analysis. The author first asked for a check of the claim
   fields in the guard steps, with a stop rule: more than a fifth of guard-step intervals above the passing steps'
   95th percentile at the same offered level. Results on day-2 intervals
   (`results/confirm/tools/day2_claimfields.py`, `results/confirm/day2-checks/day2_claimfields.json`):

   | Field | Guard median | Passing median | Share above the passing p95 |
   | --- | --- | --- | --- |
   | F11 | 0.00160 | 0.00068 | 0.52 |
   | LINKR | 0.00345 | 0.00147 | 0.41 |
   | F7 | 0.259 | 0.256 | 0.26 |
   | F7-rel | −0.393 | −0.320 | 0.06 |

   The stop rule fired, nothing was committed, and the author decided as below.
2. **100% re-derived from the burn-in** with the registered calibration criterion. Rule, result, x100 choice and
   reasons: `AMENDMENT_A10.md`, Deviations, 19 October 2026.
   - L = 0.50, so 100% = 4,572.30 op/s.
   - x100 comes from the training days' 95% blocks.
   - The runner was switched at 07:34–07:36 UTC during day 3; see `results/confirm/DAY3.md`.
3. **Reproducibility.** The scripts behind this note are `results/confirm/tools/day2_{load,metrics,steps,cost,tables}.py`.
   They were re-run from the repository copies on 19 October and reproduced the tables of A–D, apart from the dash
   used for an empty cell.
