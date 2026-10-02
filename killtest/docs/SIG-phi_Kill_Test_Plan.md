# SIG-φ Kill-Test Plan

1 October 2026

> Copy of the plan document from the claude.ai project (`claude/SIG-phi_Kill_Test_Plan.md`), committed with the
> pre-registration. Where the code differs from this text, `PREREG.md` §11 says how and why (amendments A2–A7,
> choices C1–C2), and `docs/REVIEW_FIXES_v2.md` lists the infrastructure changes made after the local review.
> The live charts mentioned below are in the project document.

**The kill test answers one question before any campaign is paid for. Do healthy Cassandra nodes stay on their learned performance curves on days the curves never saw? The tolerance is ±0.1 of the design shift (±0.029 in log units, about ±3% per-unit cost), across 5–95% demand.**

It runs on 9 DigitalOcean droplets for about 126 hours and costs about $57, or up to about $80 if noisier data need two extra days. The droplets form two arms of three Cassandra nodes each, one on shared CPUs and one on dedicated CPUs. No detector build is needed: nodes log raw counters, and curves and CUSUMs are replayed offline. It can therefore start before the Cassandra agent compiles.

End to end it takes seven days. Day 0 is a prep day on the laptop. Days 1–6 run on droplets: a 96-hour healthy run, then the fault checks. Day 6 ends in go, conditional go or kill for each field, and only then are the droplets destroyed.

## Decision rule

Verdicts are per field, judged on day 4 with everything fixed beforehand; conditional fields are judged again on days 4–5 pooled. Alternatives are chosen on day 3 against a day-2 curve, and the chosen curves are refitted on days 2–3. Thresholds are set out of sample, and the analysis code is committed before day 4's data are opened.

Δ₀ = ln(1/0.75) = 0.288 is the log-shift a 25% capacity loss causes in a per-unit-cost field. The operating target is one Φ_slow false alarm per monitor–target pair per week, split across the pair's nine CUSUMs: seven on self-reported fields and two on the link, k ≈ 5 each. Each threshold comes from a model fitted to day-3 residuals against the day-2 curve (AR(1) with t-distributed innovations, Brook–Evans chains). It is cross-checked by block bootstrap at k = 2–3, then raised by a pre-registered 27%. That allowance absorbs a bias of 0.1Δ₀ (chart below).

| Check | Measured on the held-out day | Go | Kill |
| --- | --- | --- | --- |
| Bias (continuous fields) | Residual mean per load bin against the days 2–3 curve. The 90% interval comes from resampling whole 7-minute segments of training and test days, so curve error is included | Interval pooled over the arm's three nodes inside ±0.1Δ₀ (±0.029) in every bin, and every node's estimate inside ±0.15Δ₀ | One node's interval lies entirely outside ±0.2Δ₀ (±0.058) in some bin, Holm-adjusted over bins and nodes |
| Count rates | Rate per unit of work, pooled and time-weighted, against the field's fitted negative-binomial model | Misfit costs at most 11× false alarms at the operating threshold, the same as a 0.1Δ₀ bias | Misfit costs 118× or more, the same as a 0.2Δ₀ bias |
| Noise | Pooled, time-weighted residual SD, against day-3 residuals of the day-2 curve | At most 10% higher | No kill line: the bias and false-alarm checks carry it |
| False alarms | Excursions at k = 2 and 3 on day 4, against day 3 (both out of sample). Also the rate at the frozen threshold implied by the measured bias, noise, autocorrelation and tails | Rate ratio at k = 2 at most 1.3 (90% upper bound), and implied rate at most 2 per pair-week | The target is missed even with a threshold 70% higher |
| Detection | Median T_D of a 25% loss added to held-out residuals, at the frozen threshold | At most 2 min | Over 2 min even for a 50% loss |
| Real faults | Shift of the target field under injected faults at 60% and 85% demand, n02 and n03 pooled | One-sided 90% lower bound at least 1.0Δ₀ at both loads; for count fields, a lower bound of at least 3 on the rate ratio | Lower bound below 0.75Δ₀ at both loads (count fields: below 1.82) |

- **Go:** every field a claim rests on passes, on at least one arm. The campaigns then run on that arm's droplet type.
- **Conditional go:** a result between the two columns, or a pass that needs a pre-registered alternative or the knee rule (see Analysis). Such a field is judged again, unchanged, on days 4 and 5 pooled, with a 95% interval.
- **Kill:** only by the kill column, or by failing the go column on days 4–5 when that pooled test has power: a stable field would pass it with probability at least 0.9. A killed field leaves the claims, and so does any fault type only it can see. A resource with no passing field is dropped. If CPU loses both its cost and its waiting field, stop and redesign before any campaign.
- **Undecided:** when the pooled test's power stays below 0.9, up to two more healthy days are added, at about $11 each. A field or load range still short is reported as undecided, not killed, and carries no claim.
- **Operating characteristic** (pre-registered simulation `oc_days.py`, one field, noise 0.1 and autocorrelation 0.5 per interval in every bin). A perfectly stable field passes the bias check with probability 0.97 on one test day and 0.999 on two. A 0.12Δ₀ bias in a single bin passes with probability 0.004. The simulation is re-run with each bin's measured noise, because the 5% and 10% bins are likely to be noisier.

**Figure:** A bias of 0.1Δ₀ multiplies false alarms 11× at the operating threshold (live chart in the SIG-φ Kill-Test Plan doc).

*Brook–Evans Markov chains (1,200 states), proposal's worked example: noise 0.1 per 10-s interval, 25% design. Operating threshold = 1/9 of one false alarm per monitor–target pair per week.*

The thresholds carry the go line's 27% allowance from the start, so a bias of up to 0.1Δ₀ still meets the target. At the kill line, even a threshold 70% higher would be needed. Noise 10% above the training days multiplies false alarms 7.8×, about what a 0.085Δ₀ bias does, and that sets the noise check's go line.

## Testbed and cost

Nine droplets in fra1 cost $0.455 an hour. The 126 hours from provisioning on day 1 to teardown after the verdict on day 6 come to about $57 ([DigitalOcean pricing](https://www.digitalocean.com/pricing/droplets), per-second billing).

| Role | Droplets | Plan | vCPU / RAM / disk | $ per hour each | Cost for 126 h |
| --- | --- | --- | --- | --- | --- |
| Cassandra, shared-CPU arm | n01–n03 | s-2vcpu-4gb (Basic) | 2 / 4 GB / 80 GB | 0.03571 | $13.50 |
| Cassandra, dedicated-CPU arm | d01–d03 | c-2 (CPU-Optimized) | 2 / 4 GB / 25 GB | 0.06250 | $23.63 |
| Load generators, one per arm | w1, w2 | s-4vcpu-8gb (Basic) | 4 / 8 GB / 160 GB | 0.07143 | $18.00 |
| Controller and time server | c0 | s-1vcpu-2gb (Basic) | 1 / 2 GB / 50 GB | 0.01786 | $2.25 |
| **Total** | **9** |  |  | **0.455** | **$57.38** |

- **Why two arms.** The shared arm is the campaign hardware. DigitalOcean says a shared vCPU may receive only [fractions of a hyper-thread](https://docs.digitalocean.com/products/droplets/concepts/choosing-a-plan/) under busy neighbours, which is the largest threat to CPU curves. The dedicated arm has the same vCPUs and RAM, so a failure seen only on the shared arm points at the platform, not at Cassandra. If only the dedicated arm passes, the campaigns move to c-2 nodes, about $0.86 an hour instead of $0.54.
- **Layout.** Each arm is its own 3-node Cassandra cluster with RF = 3, so every node holds all data and carries equal load. Both clusters share one VPC and run the same schedule at the same wall-clock times, so time-of-day effects on the hosts hit both arms alike.
- **Disk.** The c-2's 25 GB disk sets the data size. Size-tiered compaction of a fixed key space can hold up to four near-full copies of the data. A merge also writes a fifth copy before it deletes its inputs. The data set is therefore 2.5 million 1 KB partitions, about 2.75 GB per node, and the commitlog is capped at 1 GiB. OS, swap, commitlog and five copies of the data then fill about 74% of the disk. A stop rule halts the run when free space falls below 1.5 times the largest SSTable, or use passes 90%.
- **Limits and leftovers.** Nine droplets need an account limit of at least 10. The campaigns need 14, so request that increase now. Left running, the set costs about $306 a month, so teardown is on the day-6 checklist.
- **A leaner option.** The shared arm alone (5 droplets) costs about $25. A failure could then not be pinned on Cassandra or on the platform.

**Changes to the existing package** (all built and dry-run on day 0):

1. **Terraform:** a `killtest.tfvars` profile with the two node groups, two load generators and c0. VPC, firewall and SSH setup are unchanged.
2. **Ansible:** two clusters from the same role (`kt-shared`, `kt-dedicated`, seeds per cluster). They keep Cassandra 4.1.9 on the dm-delay data device and the campaign JVM settings, so the healthy curves are measured through the same I/O stack the disk faults use. `commitlog_total_space` is set to 1024MiB. The SIG-φ agent block stays out of `cassandra-env.sh`; the Jolokia JVM agent goes in, reading a fixed list of MBeans.
3. **Collector v2** replaces the :9114 collector and logs raw counters to local files (see Measurements below).
4. **New scripts:** a schedule runner on w1/w2, a fault-check runner on c0, and the pre-registered analysis with its operating-characteristic simulation. Faults reuse `faults/inject.sh` where its levels match the sizes below.

## Load schedule

Both arms run the same pre-registered 24-hour day four times (days 2–5), each day in its own seeded order. Each day spends 14.7 hours in shuffled 5–95% blocks, the data the curves are fitted on. The other 9.3 hours are controls.

**Workload.** cassandra-stress with a fixed mix of 1 write to 3 reads at QUORUM, 1 KB values and 2.5 million partitions with a wide Gaussian key popularity. That is about 2.75 GB per node, 1.4 times the ~2 GB page cache. Writes overwrite existing keys, so the data set keeps its size for all four days. Each step is one run at a fixed rate with its own schedule ([`-rate fixed`](https://docs.datastax.com/en/dse/6.8/tooling/cassandra-stress/cassandra-stress-help.html)). Latency is therefore measured from each request's scheduled start, which corrects for coordinated omission. The offered load holds as long as fewer than 512 requests are outstanding.

```bash
# Day 1, once: keyspace1 with RF 3 and 2.5 million 1 KB partitions (check with DESCRIBE)
cassandra-stress write n=2500000 cl=QUORUM no-warmup -schema 'replication(factor=3)' \
  -pop 'seq=1..2500000' -col 'n=fixed(1)' 'size=fixed(1024)' -rate threads=128 -node ${NODES}

# Every schedule step (stdev = a third of the key range, wider than the default)
cassandra-stress mixed 'ratio(write=1,read=3)' duration=480s cl=QUORUM no-warmup \
  -pop 'dist=gaussian(1..2500000,1.5)' -col 'n=fixed(1)' 'size=fixed(1024)' \
  -rate threads=512 fixed=${RATE}/s -node ${NODES} -log interval=1 file=${STEP_LOG}

# Hotspot steps: the same, with one coordinator only
#   -node whitelist ${ONE_NODE}
```

**Capacity calibration (day 1, about an hour per arm, in parallel).** 100% is the highest client rate the arm sustains for 10 minutes. Sustaining means achieved at least 99% of offered, pending compactions not rising and client p99 under 100 ms. A 5-minute closed-loop saturation run gives a first estimate; 10-minute open-loop holds at 70, 80, 90 and 100% of it settle the value. The hotspot level is calibrated the same way, so the single coordinator stays inside the load range it trains on.

| Segment | Demand | Minutes per day | What it tests |
| --- | --- | --- | --- |
| Shuffled blocks (10) | 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95%, 8 min each, order shuffled per block | 880 | The curve itself, with load decorrelated from time |
| Diurnal cycle | 25–85% sinusoid, 2-hour period, 5-min steps | 240 | Smooth, realistic change |
| Up-and-down sweep | 20% → 95% → 20% in 5-min steps | 85 | Hysteresis: the same load reached rising and falling |
| Repair | `nodetool repair -full -pr` on each node in turn, at 50% | 60 | Validation compactions and streaming, flagged until both finish. Incremental repair would split SSTables and change compaction on later days |
| Write burst and drain | 3 writes to 1 read at 80% for 10 min, then the normal mix at 40% for 30 min | 40 | A compaction storm draining under normal traffic |
| Cluster spikes | Three 3-min jumps from 40% to 95%, 10 min apart | 39 | Healthy spikes |
| Trough | 5% for 20 min, then idle for 10 min | 30 | The low end, where background work dominates per-request cost |
| Mix change | 1 write to 1 read at 50% | 30 | The declared boundary; reported separately |
| Single-node hotspot | The calibrated hotspot level, one coordinator, rotating through the three nodes across days | 20 | A coordinator hotspot on one node |
| Buffer | 50% | 16 | Daily log rotation and copy to c0 |

- The first 60 s after each step change count in the false-alarm replay but not in curve fitting. The 10 write-heavy burst minutes, the mix change and the buffer's log copy are left out of both and reported on their own. Everything else enters the checks.
- Both arms use the same seeds, committed with the code.
- **Why 5% and 10%.** The campaigns spread 1,500 ops/s over 12 nodes, which is likely to sit below 20% of a node's capacity here. The low levels put that operating point inside the learned range.
- **Coverage.** At least 95% of the held-out intervals that enter the checks must fall inside the learned load range.
- **Sample-size rule.** After day 2, the pre-registered simulation runs with each primary field's measured noise and autocorrelation in every load bin; the 5% and 10% bins are likely to be noisier. Suppose a perfectly stable field would pass the bias check with probability below 0.9 on one test day. Then days 4 and 5 both become test days, and if two days still fall short, up to two more healthy days are added before the fault checks. At noise 0.1 and autocorrelation 0.5, one day gives 0.97; at noise 0.12, two days are needed (0.96).

**Figure:** Each test day spends 14.7 h in shuffled 5–95% blocks and 9.3 h in controls (live chart in the SIG-φ Kill-Test Plan doc).

*The schedule runner's day plan for seed 20261005; the runner draws a new segment and level order for every day. The hotspot is drawn at 60%; the runner uses the level calibrated on day 1.*

The runner restarts cassandra-stress at every step, which leaves a gap of a few seconds; those gaps fall inside the 60-second window that curve fitting skips.

## Measurements

Collector v2 stores raw counters unprocessed: system-wide files every second, per-thread files at each 10-second boundary. Every field below is computed offline over non-overlapping 10-second intervals aligned across nodes, so any definition can be recomputed without re-running the cloud part. Each field has one primary definition, the proposal's, and at most three alternatives, all fixed before day 2. Peer-relative residuals (amendment A1) are an alternative for every continuous field. An arm's three nodes hold identical data, so drift shared by the whole cluster cancels.

| # | Field | Primary definition per 10 s | Pre-registered alternatives | Source |
| --- | --- | --- | --- | --- |
| 1 | Requests completed | Local reads and writes (table ReadLatency and WriteLatency counts) plus coordinated client requests (ClientRequest latency counts) | Thread-pool completed tasks; weighted work units from a cost model fitted on days 2–3 | Jolokia |
| 2 | CPU-seconds per request | Cassandra process CPU time ÷ requests | Request threads only (shared-pool workers, recognised by name); total CPU ÷ work units that include bytes compacted; peer-relative | `/proc/<pid>/stat`, per-thread `task/*/stat` grouped by thread name |
| 3 | Run-queue wait per request | Sum of run_delay over Cassandra threads ÷ requests | Request threads only; cgroup CPU pressure time ÷ requests; peer-relative | `task/*/schedstat`, cgroup `cpu.pressure` |
| 4 | Steal | Steal ticks ÷ (user + system + steal ticks) | Steal ticks ÷ requests | `/proc/stat` |
| 5 | Major faults + swap-ins | (pgmajfault + pswpin) ÷ requests | Swap-ins + anonymous refaults ÷ requests; file refaults ÷ reads; cgroup major faults ÷ reads | `/proc/vmstat`, cgroup `memory.stat` |
| 6 | Disk I/Os completed | Reads + writes completed on the data device | Reads and writes separately | `/proc/diskstats` for dm-0 and the device under it |
| 7 | Mean latency per I/O | Read + write time ÷ I/Os, against fields 6 and 8 | Read and write latency separately; the device under dm-0; peer-relative | `/proc/diskstats` |
| 8 | Disk bytes | Sectors read + written × 512 | — | `/proc/diskstats` |
| 9 | Packets sent | eth1 transmitted packets | TCP segments sent | `/proc/net/dev`, `/proc/net/snmp` |
| 10 | Drops + errors | eth1 drops + errors ÷ packets | — | `/proc/net/dev` |
| 11 | Retransmits | Retransmitted ÷ sent segments | — | `/proc/net/snmp` |
| link | RTT, monitor side | Smoothed RTT per internode connection, against its throughput and the target's packets | Peer-relative | `ss -ti` on port 7000 |

Field 1 avoids thread-pool counters as its primary. Cassandra 4.1 runs a coordinator's own local read or write inline when a worker is free, and those operations never reach the pool's completed-task count. Table-level counts include them.

**Also logged**, for diagnosis and for the paper's later figures:

- **Occupancy signals** (H2b preview): PSI some and full for CPU, memory and I/O, system-wide and for the Cassandra cgroup ([PSI](https://docs.kernel.org/accounting/psi.html)); CPU and disk utilization; run-queue length.
- **Cassandra internals**, from one Jolokia bulk read of a fixed MBean list at each 10-second boundary: pending and completed compactions, bytes compacted, SSTable count, memtable size, GC count and time, dropped messages, hints, key-cache hits, and client read and write latency from TotalLatency ÷ Count. Jolokia's own threads are left out of the request-thread alternatives.
- **Platform:** CPU model and MHz every minute (a change flags a live migration), kernel version, chrony offset. Governor, turbo and SMT state are not visible inside a VM; the dedicated arm is the control for them.
- **Load generator:** offered and achieved rate per second, client latency percentiles and its own CPU.
- **Collector overhead:** its own CPU time every second. The target is under 1% of one vCPU.

**Day-1 checks before the healthy run starts:**

- [ ] keyspace1 has replication factor 3 (`DESCRIBE KEYSPACE keyspace1`).
- [ ] Work per client operation (field 1 ÷ client requests) is flat from 5% to 95% demand.
- [ ] Disk reads per client read are at least 0.2, so reads really exercise the disk.
- [ ] Java thread names are visible in `/proc/<pid>/task/*/comm`; shared-pool workers carry the name of the stage they serve. If names are hidden, the request-thread alternatives are dropped.
- [ ] run_delay is read from each thread's `schedstat` (time waiting on a runqueue, in ns; [sched-stats](https://docs.kernel.org/scheduler/sched-stats.html)).
- [ ] disk_access_mode is recorded. Cassandra's default [memory-maps Data.db and Index.db](https://www.instaclustr.com/blog/apache-cassandra-memory-usage/), so page-cache misses count as major faults. Field 5 then mixes disk reads with memory pressure, which the alternatives separate. Keep the campaign setting.
- [ ] The data device's queue-depth-1 latency is measured with and without dm-delay's 1 ms, and the kernel version is recorded; the real added delay depends on the kernel. If the device sits on a loop file, it uses direct I/O (`losetup --direct-io=on`).
- [ ] Every counter moves under a 2-minute probe: CPU burn, dm-delay, netem at 1 ms and a memory hog. The memory hog leaves field 3 unchanged, and page cache stays near 300 MB for the full 5 minutes.
- [ ] Disk budget: OS, swap, commitlog and five copies of the data stay under 80% of the disk.

## Fault checks

Day 6 injects 18 short faults per arm, about 5 hours with both arms in parallel. They confirm that real faults move their field well above the detectability floor, and they let T_D be checked against the delay law. They do not test H1; that is the campaigns' job.

Each episode holds one demand level: 5 minutes of baseline, 5 of fault and at least 5 of recovery. It starts once every φ is below 1, as in the campaign protocol; after 15 minutes it starts anyway and is flagged. Fourteen episodes run on n02 and d02 at the same time, and the four main faults at 60% repeat on n03 and d03. The order is the other n02 episodes, then n03's, then the 85% CPU episode, then every memory episode. The last ones get 10 minutes of recovery, because the page cache must re-warm.

| Fault | How | Size | Demand | Field that should move |
| --- | --- | --- | --- | --- |
| CPU co-tenant | `stress-ng --cpu 2` in its own cgroup, `cpu.max` = `100000 200000` | 0.5 vCPU, 25% of the node | 30, 60, 85% | 3 (run-queue wait); 2 slightly |
| CPU co-tenant, large | The same with `cpu.max` = `200000 200000` | 1 vCPU, 50% | 60% | 3 |
| Memory hog | `stress-ng --vm 1 --vm-bytes ${MB}m --vm-keep --vm-populate --vm-locked --vm-hang 0 --oomable` in its own cgroup with `memory.max` = MB + 64 MB and `memory.swap.max` = 0 | MB = MemAvailable − 300 MB, leaving about 300 MB of page cache | 30, 60, 85% | 5 and its alternatives; 7 as reads fall to disk; 3 must not move |
| Disk contention | fio 4 KB random reads with `--direct=1` on the data file system, capped at 25% of the device's measured IOPS | 25% | 30, 60, 85% | 7 |
| Disk delay | dm-delay, 1 ms nominal on reads and writes | As measured on day 1 | 60% | 7 |
| Network | netem on eth1: 1 ms delay and 0.5% loss | Link fault | 30, 60, 85% | 11 and link RTT |

- **Per episode:** the residual shift (fault minutes 2–5 against the baseline window) as a multiple of Δ₀, with a one-sided 90% lower bound; the 60% episodes of n02 and n03 are pooled. T_D is measured at the frozen threshold, censored at 300 s and summarised with Kaplan–Meier, then set against the delay law h/D × (1+ρ)/(1−ρ). Alarms on non-target nodes are logged, and so are other fields that moved, as an attribution preview.
- **Why 1.0Δ₀.** A shift of 0.5Δ₀ is the detectability floor δ₀/2, where the CUSUM's drift is zero. At noise 0.1 and autocorrelation 0.5, a shift of 1.0Δ₀ is detected in a median 90 s at the frozen threshold.
- **Load dependence is expected.** Waiting and latency fields amplify a loss with load, so a CPU co-tenant may barely show at 30%. The go line therefore uses 60% and 85% only.
- **Side effects.** Without `--vm-hang 0`, stress-ng's memory worker keeps rewriting its pages and becomes a CPU fault too. Once it idles, its pages would be the coldest in memory, so they are locked and its cgroup gets no swap; otherwise the kernel would swap the hog out and hand the page cache back mid-episode. Run as root, its workers resist the OOM killer, so the cgroup limit and `--oomable` keep Cassandra from being killed instead. netem on eth1 also delays client traffic from the load generator, which the client latency log shows.
- **Clean-up.** The fio file is deleted after the day-1 measurement and again after the checks.

## Analysis

The analysis replays what a deployed SIG-φ would have done, and every choice is made before the data that judge it. Day 4's and day 5's data are copied off the cluster but not opened until the analysis code is committed. That happens early on day 4, once day 3 is complete, and the report carries the commit hash.

1. **Intervals.** Non-overlapping 10-second intervals aligned to wall-clock multiples of 10 s. Transients (the first 60 s after a step), burst minutes, mix-change minutes and the buffer's log copy are flagged.
2. **Curves.** Per node and field: binned medians of ln P over ln x, bins 0.1 wide, with monotone smoothing, as in the proposal's section 5.2. They are fitted on day 2, alternatives and the knee threshold are chosen on day 3 against that fit, and the chosen curves are refitted on days 2–3. The learned load range gets a 10% margin. Count fields get a healthy rate per unit of work per bin, with negative-binomial overdispersion.
3. **Knee rule.** For fields 3, 7 and link RTT, intervals where the curve's slope d ln P / d ln x exceeds s* add no evidence and count against coverage. s* is the largest of 5, 3 and 2 whose day-3 bias check passes. Coverage below 95% makes a field conditional; below 80% in a load range, no claim is made there. In an M/M/1 queue, a 1% capacity change moves waiting by (2 − u)/(1 − u) percent, 11% at 90% utilization. A half-percent capacity drift would otherwise move run-queue wait by about 0.2Δ₀.
4. **Residuals (days 4 and 5).** e = ln P − F(ln x). Intervals outside the learned range add no evidence and are reported as coverage.
5. **Bias, noise and autocorrelation.** Per load bin: the mean with a 90% interval from resampling whole 7-minute segments of the training and test days, so the curve's own error is inside the interval. Also the SD and a robust SD, lag-1 autocorrelation and the correlation time. The go check pools the arm's three nodes, and the kill check is Holm-adjusted over bins and nodes. Noise and count rates are judged on pooled, time-weighted statistics, with per-bin values kept as diagnostics.
6. **CUSUMs as deployed.** AR(1) prewhitening uses the days 2–3 coefficient. The design shift is rescaled to the innovations, δ₀ = (1−ρ̂)Δ₀/σ̂_u(x), with σ̂_u estimated per load bin, and increments are Huber-clipped at 3σ̂_u(x). There is one one-sided CUSUM per fault direction, and counts use the negative-binomial LLR. Thresholds come from a model fitted to day-3 residuals against the day-2 curve (AR(1) with t-distributed innovations, Brook–Evans chains), for 1/9 of one false alarm per monitor–target pair per week. A block bootstrap cross-checks them at k = 2–3, and they are then raised 27%. An alarm re-arms below k − 1.
7. **False alarms.** Excursions at k = 2 and 3 on day 4, against day 3's residuals of the day-2 curve. A perfect model gives about 15 and 1.5 per CUSUM per node-day, enough to compare. The rate at the frozen threshold is computed with Brook–Evans chains from the measured bias, noise, autocorrelation and tails.
8. **Detection.** Shifts of ln(1/(1−s)) for s = 10, 25 and 50% are added to held-out residuals at 200 random onsets per node. The CUSUMs run at the frozen threshold, and the T_D distribution is compared with the delay law.
9. **Real faults.** Shift, lower bound and censored T_D per episode, as in the fault section.
10. **Occupancy preview (H2b).** PSI and utilization against demand. Also the false-alarm rate per load bin that a static threshold at day 2's 99.9th percentile would have had.
11. **Operating characteristic.** The pre-registered simulation (`oc_days.py`) is re-run with each field's measured noise and autocorrelation and reported beside its verdict.

**Output:** `KILLTEST_REPORT.md` with the decision table filled in per arm and field, plus these figures:

- Residual bias per load bin with the ±0.1Δ₀ and ±0.2Δ₀ lines, per field and arm: the first version of the paper's figure 1
- Noise and autocorrelation per load bin
- Alarm rate against k, training days against test day, with the 10⁻ᵏ reference
- Occupancy signals against demand
- T_D distributions, semi-synthetic and real (Kaplan–Meier), against the delay law
- Count rates per unit of work, per load bin and day
- Shared against dedicated arm, side by side

## Schedule

The test takes seven days: a build day on the laptop, then six days with droplets running. The verdict comes on day 6, and teardown follows it.

**Figure:** Verdict on day 6, from test days kept sealed until the analysis freezes (live chart in the SIG-φ Kill-Test Plan doc).

*Kill-test schedule · 7 days, laptop and cloud lanes, 6 checks and gates*

| Day | Laptop | Checks and gates | Cloud, both arms in parallel |
| --- | --- | --- | --- |
| 0 | Build and dry-run: collector, runner, faults, analysis, OC simulation | Pre-registered: rules, seeds, code | — |
| 1 | — | Day-1 checks: every counter moves | Provision and calibrate: terraform, ansible, fio, populate, capacity; start the 96-h run |
| 2 | — | — | Healthy run · train: first curves |
| 3 | — | Enough data? Else two test days | Healthy run · validation: choices |
| 4 | Choose and refit on days 2–3 only; thresholds +27% | Freeze analysis, then open day 4 | Healthy run · test (sealed) |
| 5 | Frozen analysis of day 4: verdict per field; conditional fields are judged again on days 4–5 | Confirm? Conditional fields only | Healthy run · confirmation (sealed) |
| 6 | Faults and day 5, frozen code, same rules: KILLTEST_REPORT.md | Verdict: go, conditional or kill, per field | Fault checks (18 episodes per arm, 5 h); verdict first, then teardown |

If noise or autocorrelation is higher than planned, the sample-size rule and the conditional re-judgement can add up to two healthy days before the fault checks, at about $11 each.

## Risks

Most of these would look like curve instability without being it, so each has a signal that tells it apart and a remedy agreed in advance.

| Risk | What it would do | Mitigation |
| --- | --- | --- |
| Load generator saturates | Offered load falls short of the schedule and points land at the wrong load | Achieved ÷ offered ≥ 0.98 checked per step; w1 and w2 kept under 70% CPU, resized to c-4 if not |
| Compaction backlog grows near 95% | A slow drift that mimics an unstable curve | 100% is defined with pending compactions stable; if they trend up over a day, the top level drops to 90% and that day is re-run |
| Waiting fields near saturation | A half-percent capacity drift moves run-queue wait by about 0.2Δ₀ at 90% demand: a false kill | The knee rule and peer-relative residuals |
| Uncounted local work | Cassandra runs a coordinator's own local reads and writes inline, so thread-pool counts miss them, more so at low load | Field 1 uses table-level counts; a day-1 check confirms work per client operation is flat |
| Incremental repair | Anticompaction splits SSTables and changes compaction on later days | Full repair only (`-full -pr`); intervals flagged until validation and streaming end |
| Collector overhead | The measurement shifts what it measures | Per-thread files read every 10 s; collector CPU logged every second, under 1% of a vCPU |
| Java thread names hidden | No split of CPU by thread pool | Shared-pool workers classified by name at each sample; if names are hidden, the request-thread alternatives are dropped |
| Live migration or host change | A step in the curve that is not Cassandra's | CPU model and MHz logged each minute; steps at a change are reported separately, not dropped |
| JIT and cache warm-up | Per-request cost falls during the first hours | No Cassandra restart during days 2–5; the first 2 hours after the populate are discarded |
| c-2 disk fills (25 GB) | Compaction fails and the arm stalls | 2.75 GB data set, overwrite-only workload, commitlog capped at 1 GiB, fio file and copied logs deleted; stop rule on free space |
| Noise or autocorrelation larger than assumed | Intervals too wide to decide | The sample-size rule adds test days, at most two extra healthy days; a field still short is reported as undecided |
| Forking paths | A pass found by trying definitions until one works | Alternatives fixed before day 2 and chosen on day 3 only; a pass that needs one is a conditional go, confirmed on day 5 |
| Forgotten droplets | About $306 a month | Teardown on the day-6 checklist and a DigitalOcean billing alert at $80 |

## Sources

- [DigitalOcean Droplet pricing](https://www.digitalocean.com/pricing/droplets): plan slugs, hourly prices, per-second billing, monthly caps
- [DigitalOcean, choosing a Droplet plan](https://docs.digitalocean.com/products/droplets/concepts/choosing-a-plan/): shared and dedicated vCPUs, noisy neighbours
- [cassandra-stress help (DataStax)](https://docs.datastax.com/en/dse/6.8/tooling/cassandra-stress/cassandra-stress-help.html): `-rate fixed`, `-pop`, `-col`, `-log`, consistency levels
- [Apache Cassandra 4.1 source](https://github.com/apache/cassandra/tree/cassandra-4.1): inline local reads and writes, repair options, cassandra-stress node and schema settings
- [stress-ng manual](https://raw.githubusercontent.com/ColinIanKing/stress-ng/master/stress-ng.1): `--vm-keep`, `--vm-hang`, `--oomable`
- [dm-delay kthread patch (LKML)](https://lkml.iu.edu/hypermail/linux/kernel/2310.2/07315.html): the real delay per I/O at queue depth 1
- [Linux scheduler statistics](https://docs.kernel.org/scheduler/sched-stats.html): the three `schedstat` fields, including time waiting on a runqueue
- [Linux pressure stall information](https://docs.kernel.org/accounting/psi.html): `/proc/pressure` and cgroup pressure files
- [Instaclustr, Apache Cassandra memory usage](https://www.instaclustr.com/blog/apache-cassandra-memory-usage/): memory-mapped Data.db and Index.db reads
- Project documents: the SIG-φ proposal (sections 4, 5 and 8), the DigitalOcean guide, the experiment protocol and the package status. False-alarm multipliers and delays come from Brook–Evans Markov chains using the proposal's worked example, and operating characteristics from the pre-registered simulation. An independent review re-derived both.
