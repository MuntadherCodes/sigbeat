# SIG-φ as three standalone parts — design specification

Status: design only, written 30 October 2026 from the decision Fahad took the same day; revision 2 of the same day
after the author's review; revision 3 of 31 October records the author's decisions on the signature layout (D3),
the analyses (D8), S-A2b for Φ_stop (D15) and the freeze provenance of the codec measurement (the review points,
the decisions and what they changed are listed under "Changes" at the end); revision 4 of 31 October applies the
author's review of revision 3 (eight fixes, §8's remaining recommendations approved) and is the version the core
library is built to. No detector code exists under `sigphi/` at revision 4; step 2 (the core library up to the
equivalence test) follows it. This file is the contract the three parts are built to; once
implementation starts, changes go into dated entries under "Changes", as the protocol documents do.

**The decision (Fahad, 30 October 2026).** SIG-φ becomes three parts:

1. **Core library** — Java 11, no Cassandra dependency. Inputs: heartbeat arrival times, received signatures and
   the monitor's own link observations. It keeps the healthy curves, the CUSUM evidence counters, trust-gated
   learning, the re-baselining rule and attribution. Outputs: typed verdicts (Φ_stop from unchanged φ-accrual
   timing, Φ_slow with the named resource, φ_stale). It also runs as an offline replayer over recorded data.
2. **Node agent** — its own process, not inside the host. Every 10 s it reads Linux counters and builds the
   signature with per-resource collection ages. A small local hook lets the host report work done (requests
   completed, and background work as assumption A7 asks). Derived from `killtest/node/kt_collector.py`, so the
   field definitions stay identical to the confirmatory test.
3. **Cassandra adapter** — Cassandra 4.1, Java 11. It carries the signature in gossip, feeds the core and acts on
   verdicts: shadow mode for the campaigns (no effect on Cassandra), convict mode for one validation run, where only
   Φ_stop may convict.

**What is implemented.** The current design: the proposal of 30 September 2026 (sections 3 and 5), AMENDMENT_A10.md
(sections 3, 6 and 8), the kill-test library `killtest/ktlib` as frozen for the confirmatory test, and the two
September detector amendments **S-A2** and **S-A3** (§4.2), whose authoritative text comes from the 22 September
package kept in the claude.ai project. **Not** implemented: the September window design of `docs/ALGORITHM.md`
section 4 (per-field `NormalAccrual` windows, σ-floors, max/wsum/fisher fusion). September code is reused where it
fits (§9).

**Names.** In this repository "A2" and "A3" are kill-test amendments to the statistical checks (`PREREG.md` §11).
The 22 September *detector* amendments are called **S-A2** and **S-A3** throughout this document.

**Sources, by precedence.** (1) `killtest/ktlib/analysis/{fields,ingest,curves,cusum,chains,checks,stages}.py` and
`killtest/node/kt_collector.py` at commit `51da14c` — field, curve, CUSUM and threshold definitions are copied from
this code, not from prose. (2) `killtest/AMENDMENT_A10.md` §3 (fields, peer rule), §6 (attribution), §8 (analysis).
(3) S-A2 and S-A3 as quoted in §4.2. (4) `SIG-phi_Proposal_2026-09-30.pdf` §3 (model, A1–A9) and §5 (signature,
curves, accrual, outputs, learning). (5) Apache Cassandra 4.1.9 sources (`cassandra-all-4.1.9-sources.jar`, SHA-1
`8455b9e4b1889fed8d5069daca87e65ef72f48f8`); line numbers below refer to it. (6) `detector/` (September code) for
the pieces reused. (7) The codec measurement of 30 October (§3.5), made with ktlib on the confirmatory archive.

**Conventions.** An *interval* is the 10-s wall-clock slot `[10g, 10g + 10)` with index `g = floor(t / 10)`
(ktlib: `g = round(s0 / 10)` of the boundary records). A *unit* is a node (`d01`) or a link `m>t` (monitor `m`
observing target `t`). *φ* of a CUSUM is `G / ln 10`; a threshold `h` in natural-log units is `k = h / ln 10` in φ
units. "Absent" means the value is unknown and the field gives no evidence; the CUSUM holds. Δ₀ is the design shift
`ln(1 / (1 − 0.25)) = 0.28768` (`analysis.design_loss: 0.25`). All timestamps the core uses are the monitor's own
clock in milliseconds; sender clocks appear only inside signatures (A3). "Trusted" and "suspected" are the states T
and S of a component after its evaluation.

---

## Table of contents

1. The three parts and the interfaces between them
2. Field definitions (copied from ktlib)
3. The wire format: the 34-byte format, the rejected 26-byte layout, and what the codec does to the frozen CUSUMs
4. Learning: frozen model, S-A2 and S-A3, trust-gated learning, bounded drift, shadow baselines, re-baselining,
   hysteresis
5. Verdicts and attribution
6. Cassandra integration: shadow and convict modes, baselines on the same streams
7. Tests
8. Open decisions, each with a recommendation
9. Reuse of September code, and the layout of `sigphi/`

---

## 1. The three parts and the interfaces between them

```
 node p                                                     every other node m (a monitor)
 ┌──────────────────────────────┐                           ┌──────────────────────────────┐
 │ Cassandra JVM                │   gossip X1 (base64)      │ Cassandra JVM                │
 │  ┌────────────────────────┐  │ ────────────────────────► │  ┌────────────────────────┐  │
 │  │ sigphi-cassandra       │  │   heartbeats (1/s)        │  │ sigphi-cassandra       │  │
 │  │  adapter               │  │                           │  │  adapter ──► core (m)  │  │
 │  └───────┬────────────────┘  │                           │  └───────▲────────────────┘  │
 │   work   │  ▲ sig, links     │                           │   links  │  ▲ sig, links     │
 └──────────┼──┼────────────────┘                           └──────────┼──┼────────────────┘
            ▼  │ 127.0.0.1 TCP, JSON lines                             │  │
      ┌───────────────┐                                          ┌───────────────┐
      │ sigphi-agent  │ /proc /sys ss  (every 1 s, 10-s boundary) │ sigphi-agent  │
      └───────────────┘                                          └───────────────┘
```

Every node runs one agent and one adapter; the adapter embeds one **core** instance that monitors every other node
(one target state per peer). The agent builds the node's own signature and the node's **link observations** (its
TCP connections to each peer); the adapter publishes the signature in gossip, receives the peers' signatures from
gossip, and hands heartbeat arrivals, signatures and link observations to the core. The core returns typed verdicts;
the adapter logs them (shadow) or acts on Φ_stop (convict).

### 1.1 Core library (`sigphi/core`, Java 11, no dependencies)

One `Core` object per monitor. It is **single-threaded by contract**: the adapter calls it from one thread (its
"core thread"), queueing inputs that arrive on other threads (gossip stage, agent socket). Every input carries the
monitor-clock timestamp at which it was observed. The one exception is Φ_stop's arrival window (§5.1), a small
synchronised object the adapter's gossip-side threads call directly so that `report()` and `interpret()` see the
exact instants Cassandra's own detector sees.

**Inputs.**

| Call | Meaning | Who calls it online |
| --- | --- | --- |
| `onHeartbeat(target, tMs)` | A fresh heartbeat of `target` (new generation or higher heartbeat version) observed at `tMs`. Feeds Φ_stop's window (synchronously, §5.1), the timing baselines, and triggers φ_stale's arrival evaluation (§3.4, S-A2a). | adapter, from `IFailureDetector.report()` (§6) |
| `onInterpret(target, tMs)` | Cassandra asked for a liveness verdict on `target` (once per gossip round). Φ_stop is evaluated at this instant exactly as the stock detector would (§5.1). | adapter, from `IFailureDetector.interpret()` |
| `onSignature(target, tMs, bytes)` | A signature of `target` received at `tMs` (gossip `X1`). The same stamp twice is ignored. `target` may be the monitor itself (its own agent's signature, needed for peer means). | adapter, from `onChange(X1)` and from the agent |
| `onLink(target, g, rttMs, dRetrans, dSegs)` | The monitor's own link observation for interval `g`: mean smoothed RTT of its outbound sockets to `target` that sent data in `g` (NaN if none), and the retransmitted and sent segments summed over sockets present at both boundaries (NaN if none). | adapter, from the agent's `links` message |
| `tick(tMs)` | Once per second, on the monitor's clock. | adapter's scheduler |
| `onScrape(target, tMs, ok, metrics)`, `onProbe(target, tMs, timeout)` | Side inputs of the `phi-oob` and `iaso` baselines (September). | adapter's OOB scraper and ECHO prober |

**Outputs** go to a `VerdictSink` the adapter installs:

- `StopVerdict(target, tMs, phiStop, state)` after each `onInterpret` (and each tick, for logging).
- `SlowVerdict(target, tMs)` after each capacity evaluation: `phiSlow`, `slowState`, `slowResource ∈ {cpu,
  memory, disk, network, ∅}`, `scope ∈ {node, link, unknown}`, `components` (field → φ, k, excess φ − k, armed,
  state), `phiStale`, `staleState`, `capacity` (per-unit fields: `exp(−e)`), for each link the monitor holds to
  the target its LINK/LINKR φ, and `partial` (true for the early verdict of an interval still waiting for its peers,
  §1.5 phase 3). `SlowVerdict` has **no method that reaches a convict path**; only the adapter's `StopVerdict`
  handler does (§5.4).
- `Transition(target, tMs, which ∈ {stop, slow, stale, field:<id>}, from, to, verdict)` on a state change.
- `Rebaseline(target, tMs, fields, attribution, oldLevels, newLevels, windowStats)` when S-A3d fires (§4.6).
- Optional `IntervalRecord(target, g, field, y, lnx, e, eRel, ell, G, phi)` per evaluated interval
  (`--record-intervals`), the equivalence test's input.

**Exact replay: the trace.** The adapter records **every input the core consumes, in the order the core thread
consumed it**, as `trace.jsonl` lines with the observation timestamp: `hb` (heartbeat arrival: `t`, target,
generation, heartbeat version), `interp` (`t`, target), `sig` (`t`, target, the base64 value, the decoded fields,
the reconstructed stamp), `link` (`t` of observation, target, `g`, `rtt_ms`, `d_retrans`, `d_segs`), `tick` (`t`
actually used), `scrape`, `probe`, and `work` (the host's own work reports to the agent, for audit of this node's
signature). `replay-trace` feeds these lines to a fresh core **in recorded order**, not re-sorted, so the replayed
verdicts are the online verdicts (§7.6 tests it). Verdicts are written as `events.jsonl` (`sample`, `transition`,
`rebaseline`) with the September `Events`/`JsonlWriter` conventions (Python `json.dumps` separators, so lines are
byte-comparable across languages). Both files are rotated hourly and gzipped like the collector's raw files
(`<name>-<UTC start>.jsonl.gz.part`, renamed to `.jsonl.gz` when closed), so a day of trace is a set of hourly files
and the replayer reads them in order.

**Configuration** (`CoreConfig`, read from a properties/JSON file, every value has a default):

| Key | Default | Meaning |
| --- | --- | --- |
| `interval_s` | 10 | Signature interval (fixed by the model). |
| `tick_ms` | 1000 | Evaluation period. |
| `fields` | the model's `cusum_fields` | Fields that enter Φ_slow; others are computed and reported only. |
| `peer_min` | 3 | Peers needed for a peer-relative residual (A10 §3). |
| `attr_margin` | 1.0 | Attribution margin in φ units (A10 §6). |
| `hysteresis` | 1.0 | Re-arm at `k − hysteresis` (ktlib `excursions`). |
| `stop.*` | Cassandra's | φ-accrual constants of Φ_stop (§5.1). |
| `stale.k` | from the model (`meta.stale.k`) | Threshold of φ_stale, calibrated on the campaign's own training days to a target false-alarm rate per monitor–target pair (§3.4); the configured value is the fallback when the model carries none. |
| `stale.mu`, `stale.sd` | none | An explicit frozen baseline of `ln(1 + age_ms)` for the frozen setting when the model carries no `meta.stale` (tests, local runs). Without any baseline φ_stale is absent in the frozen setting (§3.4). |
| `stale.age_max_ms` | 20,000 | The learning setting's cap on learnable ages when the model carries no 99.9th-percentile age (§3.4). |
| `stale.in_phi_slow` | **false** | Whether φ_stale is a component of Φ_slow. Off by default: never tested, and a tenth component changes the per-signal budget. φ_stale is computed, logged and served regardless. |
| `stale.target_fa_per_pair_week` | 1/9 | The false-alarm budget `stale.k` is calibrated to (the per-CUSUM share of one alarm per pair per week, `target_fa_per_pair_week / n_cusums_per_pair`). |
| `stale.window`, `stale.sigma_min`, `stale.n_min` | 200, 0.1, 20 | φ_stale's learning window in the learning setting (September `NormalAccrual` conventions, §3.4); `sigma_min` is also the frozen baseline's σ floor. |
| `proc.k` | 3 | Threshold of φ_proc, reported only (§5.5). |
| `learn.enabled` | false | Trust-gated online learning of the live baseline (§4.4). **Campaign-protocol decision.** |
| `learn.drift_rate` | none | Maximum movement of a curve offset, log units per hour. **Campaign-protocol decision.** |
| `learn.tau_s` | none | Time constant of the offset estimate. **Campaign-protocol decision.** |
| `rebase.enabled` | false | S-A3 shadow baselines and re-baselining (§4.5–4.6). **Campaign-protocol decision.** |
| `rebase.t_rebase_s` | 600 | Continuous suspicion that allows re-baselining (S-A3c). **Campaign-protocol decision.** |
| `rebase.n_min` | 30 | Shadow samples a field needs before it can be adopted (S-A3c). **Campaign-protocol decision.** |
| `rebase.n_bin` | 6 | Shadow samples a load bin needs for its own shift (S-A3d; ktlib's `min_intervals_per_curve_bin`). |
| `peer_wait_intervals` | 1 | The deadline: interval `g` is evaluated at the latest `peer_wait_intervals` intervals after its boundary (§1.5). |
| `peer_expect_intervals` | 3 | A node is *expected* for interval `g` when the monitor received a signature from it with a stamp in `[g − peer_expect_intervals, g − 1]` (§1.5). |

**Model file.** The core reads ktlib's frozen model (`<work>/frozen/model.json`, written by `kt freeze`,
`stages.py:508`) **as is**: `meta.x100` (requests per second at 100 % per node, the load-bin scale), `meta.delta0`,
`meta.target_arl`, and `arms.<arm>.<FIELD>.parts.<part>.units.<unit>.{curve, model}` (schema in §4.1). Unit names
are the short node names and `m>t` links; the adapter maps gossip endpoints to short names with the September
`NodeNames` map (`-Dsigphi.nodemap`). A node absent from the model gets no capacity fields (Φ_stop and φ_stale
only) and is reported as such. The model carries, after the training-day calibration, `meta.stale` (φ_stale's frozen
baseline per pair and pooled, its `k` and the 99.9th-percentile age, §3.4; written by `calibrate-stale`) and `meta.clk_tck`.

**State** per target `p` in monitor `m`: Φ_stop's arrival window; φ_stale's state and, in the learning setting, its
window of arrival-time ages; the last
two signatures by stamp with their arrival times; pending intervals awaiting peers; per field and unit: the CUSUM
value `G`, the armed flag, the state, the suspicion start, the online offset per load bin (§4.4), the shadow
baseline (§4.5) and the last residual for AR(1) prewhitening (with its `g`, so adjacency is checked as in
`cusum.consecutive`); per link `m>p`: the same for LINK and LINKR. The whole state is serialisable to JSON
(`--state-file`) so a restart continues; without it the CUSUMs start at 0 and the windows empty, as in ktlib's
replay.

**Replayers.**

- `replay-raw --raw DIR --runner DIR --hosts hosts.json --model model.json --config confirm.yaml --days 7,8,9,10
  --nodes d01..d06 --out DIR [--record-intervals] [--through-codec]` consumes the collector's raw records
  (`*.jsonl.gz`, kt_collector v2 format) with the **same interval builder the agent uses** (§2.6), the same `ss`
  parser for links, the runner's `steps.jsonl` for load bins and flags, and the model; it writes per-unit CSVs
  `(g, day, bin, valid, y, lnx, e, e_rel, ell, G, phi, armed, alarm)` and `events.jsonl`. `--through-codec`
  encodes each interval into the signature and decodes it before evaluation, so the quantisation's effect is
  measured (§3.5, §7.2). This replayer uses the deterministic schedule of §1.5 (there is no live run to match).
- `replay-trace --trace DIR` replays an adapter's `trace.jsonl` in recorded order — the online run's exact input.
- `calibrate-stale --trace MONITOR=DIR[,…] --out stale.json [--budget 1/9]` reads the training days' traces of the
  monitors (`hb` and `sig` lines, or `row` lines of a `replay-raw` trace), reconstructs every pair's arrival-time ages
  exactly as the core does, fits φ_stale's frozen baseline per pair and pooled, chooses `stale.k` by the §3.4 procedure
  and writes the model's `meta.stale` entry (the freeze's φ_stale step, D14).

### 1.2 Node agent (`sigphi/agent`, Python 3.8+, standard library only)

A copy of `killtest/node/kt_collector.py`, kept behaviour-identical for everything it reads, plus the signature
builder, the link table and the hook. Runs as a systemd service (`sigphi-agent.service`, like `kt-collector`).

- **Every second** it samples what kt_collector samples every second (`Collector.sample`: `/proc/stat`,
  loadavg, PSI, vmstat, meminfo, diskstats of the data device and its slaves, `/proc/net/dev`, `snmp`, `netstat`,
  the host process's `stat`/`io`, its cgroup, the agent's own CPU time) and keeps the raw record (gzipped JSONL
  files rotated hourly, as the collector; `--raw off` disables). The nine September per-second signals of
  ALGORITHM.md §5 are kept in memory for `/metrics` (the `phi-oob` baseline).
- **At every 10-s boundary** (`s % 10 == 0`, the same loop as the collector's `thread_every_s`) it reads the
  per-thread `stat`/`schedstat` of the host PID (classes as `THREAD_CLASSES`; the `all` sum is what F3 needs),
  runs `ss -tinH state established ( sport = :7000 or dport = :7000 )`, collects the host's `work` message for
  this boundary (below), forms the **deltas against the previous boundary** exactly as `ingest.records_to_intervals`
  does (negative delta = counter reset = absent; `clk_tck` from `os.sysconf`), encodes the signature (§3) and sends
  `sig` and `links` to the adapter.
- **Host PID.** Found as the collector does (`systemctl show -p MainPID cassandra.service`, else the `cmdline`
  scan for `CassandraDaemon`), re-checked every 5 s; the host's `hello` PID takes precedence. If the PID or the
  data device differs between the two boundaries, the interval is **invalid** (ktlib `ok = same_pid & same_dev & 5
  ≤ dt ≤ 15`): the agent still sends the signature, with every field absent (§3.3), so monitors learn the interval
  exists and carries no evidence.

**The hook** (`sigphi-agent` listens; the host connects): a TCP server **bound to `127.0.0.1` only** (never
`0.0.0.0`; the agent refuses to start otherwise), port 9116, newline-delimited JSON, UTF-8, one line per message,
one connection at a time (a second connection is refused). Java 11 has no Unix-domain sockets (§8 D2). The agent
never trusts the host for anything but its counters.

| Direction | Message | When | Content |
| --- | --- | --- | --- |
| host → agent | `{"k":"hello","host":"cassandra","pid":1234,"version":"…","keyspace":"keyspace1","table":"standard1"}` | on connect | Names the host and its PID. |
| host → agent | `{"k":"work","s":1761861600,"t":1761861600.012,"tbl_read_count":…,"tbl_write_count":…,"cr_read_count":…,"cr_write_count":…,"cp_bytes":…,"cp_completed":…,"tp_read_completed":…,"tp_mutation_completed":…}` | within 500 ms after every 10-s boundary `s` | **Cumulative** counters read at the boundary: exactly the MBean attributes `kt_collector.jolokia_requests` reads through Jolokia (same ObjectNames, same attributes), read from the platform MBeanServer inside the JVM. `tbl_*` are `Table` `ReadLatency.Count` / `WriteLatency.Count` of the configured keyspace and table; `cr_*` are `ClientRequest` Read/Write `Latency.Count`. Background work (A7): `cp_bytes` = `Compaction.BytesCompacted`, `cp_completed`, and the stage completed-task counts; they are carried for the record and the cost-model variant, not used by the deployed fields. |
| agent → host | `{"k":"sig","s":1761861600,"g":176186160,"b64":"<48 characters, padded>","dt_ms":10003,"fields":{…decoded…},"valid":true}` | every boundary, after the hook's deadline | The 34-byte signature (§3.2) to publish, plus its decoded content for the adapter's trace. |
| agent → host | `{"k":"links","s":…,"g":…,"links":[{"peer":"10.114.0.5","rtt_ms":0.41,"d_retrans":0,"d_segs":1832}, …]}` | every boundary | The monitor-side link observations of §2.5 (peers by IP; the adapter maps IPs to nodes). |
| agent → host | `{"k":"status",…}` | on request | Collector health (records, errors, PID, devices), the same object `/status` serves. |

**`req` is kept exactly as kt_collector counted it:** `Δ(tbl_read_count + tbl_write_count + cr_read_count +
cr_write_count)` for the configured keyspace and table (`derive_basic`, `ingest.py`). No other count is
substituted.

**Timing and the hook deadline.** The agent waits for the host's `work` message for boundary `s` up to
`hook.deadline_ms` after the boundary (a parameter, **default 3,000 ms**; ktlib's Jolokia read happened a few
milliseconds after the boundary, inside the collector's loop), then assembles. The host's counters are paired by
`s`, never by arrival order. The host's report can come late exactly when the node is slow (CPU starved, memory
pressure, GC), and a missed deadline removes all of the node's evidence for that interval — F11 included, because
the load bin needs `req` — so the agent **logs each report's lateness** (`work` lines carry `late_ms = t_received −
s`), counts `hook_late` (a report that arrived after the deadline; the interval was already sent with `req` absent)
and `hook_absent` (no report for the boundary at all), and serves both counts in `status`; the adapter forwards
them into `overhead.jsonl`, so they are campaign metrics. §7.4 measures the lateness distribution under a CPU
throttle.

**If the host stops reporting** (hook disconnected, or no `work` whose `s` matches the boundary by the deadline):
field 1 (`req`) is **absent** in that interval's signature — the absent code, **never zero**, and never a stale value
from an earlier boundary. Per ktlib, every node field's **load bin** is `x_req / x100`, so without `req` the interval
has no bin and *every* field of that node gives no evidence for that interval (`bin = −1`), including the monitors'
LINK/LINKR to it (`link_frame` joins the target's bin); only Φ_stop and φ_stale remain. The agent flags it in
`status` and the adapter raises a `hook_silent` transition after two consecutive misses. §8 D6 discusses a fallback
bin; the default is ktlib's behaviour (decided, D6). The same rule applies to every quantity the agent cannot read:
absent, not zero (a genuine zero delta is sent as zero).

**If the agent stops:** the adapter publishes no new `X1` (the last value stays in gossip with its old version);
peers' φ_stale rise at their heartbeat arrivals (§3.4) and their capacity CUSUMs hold; the adapter logs
`agent_down`, reconnects with a 1-s backoff, and systemd restarts the agent. Nothing touches Φ_stop.

**HTTP.** The agent serves `:9114/metrics` (the September nine signals, un-aged, for `phi-oob`), `/health`
(collector health, `"ok"`, writer `dropped` counts, `hook_late`, `hook_absent`) and `/status` (the adapter's last
status, forwarded over the hook), so the campaign's node checks (`CLAUDE.md`, canonical checks) keep their URLs. The
port is **bound to the internode interface's address only** (the VPC address the peers scrape from), never to
`0.0.0.0`; the hook stays on `127.0.0.1`.

### 1.3 Handoff from agent to adapter

The adapter keeps one persistent connection to the agent. On `sig` it publishes the base64 value in gossip
`ApplicationState.X1` with `VersionedValue.unsafeMakeVersionedValue(b64, VersionGenerator.getNextVersion())` and
`Gossiper.instance.addLocalApplicationState` (as September's `CassandraGossip.publishX1`), and feeds the same
bytes to its own core as `onSignature(self, …)` (its own node's residuals are a peer input for every target). On
`links` it maps each peer IP to a node (`InetAddressAndPort` → short name) and calls `onLink`. The adapter sends
`work` at every boundary from a timer aligned to wall-clock multiples of 10 s (`System.currentTimeMillis()`, the
same clock chrony disciplines on every node), and records each `work` line in its trace.

### 1.4 Cassandra adapter (`sigphi/cassandra`, Java 11, `cassandra-all:4.1.9` provided scope)

`io.sigphi.cassandra.SigPhiFailureDetector implements IFailureDetector, FailureDetectorMBean` is named in
`cassandra.yaml` as `failure_detector: io.sigphi.cassandra.SigPhiFailureDetector` (§6.1; no patch). Its public
no-argument constructor:

1. creates the stock `org.apache.cassandra.gms.FailureDetector` as the *inner* detector (its constructor registers
   the `org.apache.cassandra.net:type=FailureDetector` MBean; the wrapper registers none and implements
   `FailureDetectorMBean` by delegation, so `nodetool gossipinfo`, `nodetool failuredetector` and
   `PendingHintsTable` (`db/virtual/PendingHintsTable.java:82`) keep working);
2. reads `-Dsigphi.*` (mode, node name, nodemap, agent address, model path, output dir, detectors, ports);
3. starts the bootstrap thread of September's `SigPhiRuntime` pattern: wait for `Gossiper.instance.isEnabled()`,
   connect to the agent, register an `IEndpointStateChangeSubscriber` for `X1`, start the core thread, the 1-s
   tick, the OOB scraper, the ECHO prober, the overhead recorder and the HTTP status.

**Calls into the core** (enqueued to the core thread with the observation timestamp, except the two synchronous
window calls):

| Cassandra event | Where it happens (4.1.9) | Core call |
| --- | --- | --- |
| `report(ep)` — a newer heartbeat version or generation was applied | `Gossiper.notifyFailureDetector`, lines 1365 and 1377; new endpoint, line 1632 | `stopWindow(ep).add(nowNanos)` synchronously, then `onHeartbeat(node(ep), nowMs)` enqueued |
| `interpret(ep)` — once per gossip round per endpoint | `Gossiper.doStatusCheck`, line 1103 | `stopWindow(ep).phi(nowNanos)` synchronously (convict mode acts on it, §6.2), then `onInterpret(node(ep), nowMs)` enqueued |
| `onChange(ep, X1, value)` — a newer `X1` was applied | `Gossiper.applyNewStates` → `doOnChangeNotifications`, lines 1682/1699; local publish, line 2115 | `onSignature(node(ep), nowMs, decode(value))` |
| `remove(ep)`, `forceConviction(ep)` | lines 658, 626 | forwarded to the inner detector; the core drops/flags the target |
| agent `links` | — | `onLink(...)` |
| scheduler, every 1,000 ms | — | `tick(nowMs)` |

`onChange` runs on Cassandra's gossip stage; the handler only enqueues. `report()`/`interpret()` run on the gossip
stage and the `GossipTasks` executor; the wrapper does the synchronised window call, an O(1) enqueue and the
delegation call, nothing else.

**The wrapper never blocks or throws into Cassandra's threads.** The queue to the core thread is bounded
(`queue.capacity`, default 65,536 events); when it is full the input is **dropped and counted** (`dropped_inputs`,
by kind), never waited for. Every call from a Cassandra thread into wrapper code is wrapped in a catch of
`Throwable` that counts the failure (`wrapper_errors`, by call) and returns what the stock detector would have
returned (shadow: the inner detector's result; convict: no conviction unless the window call succeeded); the
synchronised Φ_stop window does a few arithmetic operations and never allocates on the hot path. Both counters are
served over HTTP and written to `overhead.jsonl`; a non-zero count is a campaign finding. §7.1 tests both
behaviours.

### 1.5 Evaluation schedule (deterministic; the two-phase tick of S-A2c)

Inputs are processed in the order the core consumed them (online) or in the §0 order of ALGORITHM.md for
`replay-raw` (arrivals before ticks at equal times; `hb`, `interp`, `sig`, `link`, then file order). Between ticks:

- `onHeartbeat` records the arrival in the timing baselines and **evaluates φ_stale at that arrival** (S-A2a,
  §3.4); the result is held until the next arrival.
- `onInterpret` evaluates Φ_stop at that instant (§5.1).
- `onSignature`, `onLink` store their observation; nothing is evaluated.

At each tick `t`:

1. **Liveness phase.** For every target in sorted order, the current Φ_stop and φ_stale states are read (not
   recomputed) and the `sample` line is written. Transitions of Φ_stop were already emitted at `onInterpret`.
2. **Publish phase (S-A2c).** Intervals become *evaluable* in stamp order. The nodes **expected** for interval `g`
   are those the monitor received a signature from with a stamp in `[g − peer_expect_intervals, g − 1]` (heard
   from in the last few intervals; a node that went silent drops out of the set after `peer_expect_intervals`
   intervals, a new one joins as soon as it is heard). Interval `g` is evaluable at the first tick at which
   **every expected node has sent stamp `g`**, or at the **deadline** — the first tick at or after
   `B_g + peer_wait_intervals × interval_s` on the monitor clock (`B_g` the end boundary of `g`), whichever comes
   first; never merely because `peer_min` peers are in. ktlib's peer mean uses all valid peers, and a mean over
   fewer peers is noisier than the `σ_u` the model was fitted with, so an early evaluation would alarm more than the
   frozen detector. At the deadline the peer mean uses whatever expected peers have reported, with `peer_min` = 3
   as the minimum below which the peer-relative fields give no evidence. For every evaluable `g`, the **raw
   residuals of every node that has stamp `g` are computed first and published to the peer registry**, for all
   fields.
3. **Evaluate phase (S-A2c).** Only then is every target with an evaluable `g` evaluated: peer-relative residuals
   from the registry (one consistent snapshot, so all peer means come from the same tick), the link residuals of
   `m>p` for `g`, the CUSUM updates, the per-field states with hysteresis, Φ_slow, attribution, `SlowVerdict`.
   Every evaluation **logs how many peers it used** (`peers_used`, with the expected count, in the interval record
   and the `sample` line), and the core counts evaluations made at the deadline with fewer peers than expected.
   Fields whose definition needs no peers (F4, F5, F10, F11, LINK, LINKR) are evaluated as soon as `p`'s stamp `g`
   is present, with a `SlowVerdict` flagged `partial: true` (Φ_slow's state and transition follow it, so F11's live
   detection time does not wait for late peers); the complete verdict follows when the interval becomes evaluable.
   When every stamp arrives together, as in the archive replay, the two stages coincide and one verdict is emitted.
4. **Learning phase (S-A3a, S-A3b).** With the post-state gate of §4.4, the admitted residuals update the live
   baseline; residuals observed under suspicion go to the shadow (§4.5); a trusted evaluation clears the shadow.
5. **Re-baselining check (S-A3c, S-A3d).** For every target whose Φ_slow state is still S after phase 3, the
   three conditions of §4.6 are tested; if they hold, the adoption is executed and recorded.

Nothing in phases 2–5 reads or writes Φ_stop's window. Phase 1 reads only states produced between ticks.

### 1.6 Beyond Cassandra

Every node field, F11 included, takes its **load bin** from the host's request count (`x_req / x100`, §2.1), so a
host without the work hook gives **no capacity evidence at all** — the detector degrades to Φ_stop and φ_stale, as
A6/§3.3 of the proposal require ("a detector must be well defined on the sequence of arrival times alone"). A
host-independent bin (for example from packets sent, which the agent reads itself) would make the Linux-only fields
(F4, F7, F10, F11) usable on any host, but it needs a model **trained that way**: the frozen curves and `σ_u` per bin
were fitted on request-count bins and are not transferable. That is a later step, after the campaigns, not a
switch in this build.

---

## 2. Field definitions (copied from ktlib)

Every definition below is `ktlib/analysis/fields.py::registry()` with the variant the confirmatory test deployed
(`config/confirm.yaml`: `fixed_variants: {F2: peer, F3: peer, F7: peer, D7: peer}`, primaries elsewhere, no knee).
Validity (`valid`) is `_cont`/`_count`'s rule: finite inputs, `P > 0`, `x > 0`, and the `ok` flag given. All deltas
are between consecutive 10-s boundaries (§2.6).

### 2.1 Interval quantities (per node, from the signature)

| Symbol | Definition (ktlib column) | Source |
| --- | --- | --- |
| `req` | `Δtbl_read_count + Δtbl_write_count + Δcr_read_count + Δcr_write_count` (`derive_basic`), exactly kt_collector's count | **host hook** (A7) |
| `x_req` | `req / dt` — the node's load; the **load bin of every field of the node, and of links to it**, is the nearest of 11 levels (5, 10, 20, …, 90, 95 %) of `100·x_req / x100` on a log scale (`assign_bins`) | host hook + agent |
| `cpu_cs` | `(Δproc_ut + Δproc_st)·100 / CLK_TCK` of the host PID, centiseconds | Linux (`/proc/<pid>/stat`) |
| `rq_wait_us` | `Δthr_all_wait / 1000`: sum of `schedstat` run-queue wait over all threads of the host PID, exited threads kept (`Collector.threads`) | Linux (`/proc/<pid>/task/*/schedstat`) |
| `steal_cs`, `busy_cs` | `Δcpu_steal·100/CLK_TCK`; `(Δcpu_user + Δcpu_nice + Δcpu_sys + Δcpu_steal)·100/CLK_TCK`, system-wide | Linux (`/proc/stat`) |
| `majflt_swapin` | `Δvm_pgmajfault + Δvm_pswpin` | Linux (`/proc/vmstat`) |
| `dm_ios`, `dm_ms`, `dm_sect` | data device (`dm-N` under the data directory): `Δreads + Δwrites`, `Δrms + Δwms`, `Δrsect + Δwsect` | Linux (`/proc/diskstats`) |
| `tx_pkts`, `rx_pkts`, `net_errs_drops` | internode interface: `Δtx_pkts`; `Δrx_pkts`; `Δrx_errs + Δtx_errs + Δrx_drop + Δtx_drop` | Linux (`/proc/net/dev`) |
| `tcp_retrans`, `tcp_outsegs` | `ΔRetransSegs`, `ΔOutSegs` | Linux (`/proc/net/snmp`, `Tcp:` row) |
| `dt` | real elapsed time between the two boundaries, ms | agent |
| `ok` | same host PID and same data device at both boundaries, `5 s ≤ dt ≤ 15 s` | agent |

`x_net = tx_pkts / dt` and `x_disk = dm_ios / dt` are the curve abscissae of the network and disk fields.

### 2.2 Node fields

| Field | Kind | `y` or `(n, w)` | Curve abscissa `x` | Validity | Needs host work | Pure Linux | Peer-relative (deployed) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **F2** CPU-seconds per request | cont | `y = ln((cpu_cs/100) / req)` | `x_req` | `ok ∧ req ≥ 50` | yes (`req`) | partly (`cpu_cs`) | **yes** (F2-rel) |
| **F3** run-queue wait per request | cont | `y = ln((rq_wait_us/1e6) / req)` | `x_req` | `ok ∧ req ≥ 50` | yes | partly | **yes** (F3-rel) |
| **F4** steal | count | `n = steal ticks`, `w = busy ticks` (from `steal_cs`, `busy_cs` with the model's `clk_tck`) | `x_req` | `ok ∧ req ≥ 50` | bin and validity only | yes | no |
| **F5** major faults + swap-ins | count | `n = majflt_swapin`, `w = req` | `x_req` | `ok ∧ req ≥ 50` | yes (`w`) | partly | no |
| **F7** mean latency per I/O (data device) | cont | `P = max(dm_ms / dm_ios, 0.01)`, `y = ln P`, covariate `z = ln(dm_sect·512 / dm_ios)` | `x_disk = dm_ios / dt` | `ok ∧ dm_ios ≥ 10` | bin only | yes | **yes** (F7-rel) |
| **F10** drops + errors per packet | count | `n = net_errs_drops`, `w = rx_pkts + tx_pkts` | `x_net` | `ok` | bin only | yes | no |
| **F11** retransmitted per sent segment | count | `n = tcp_retrans`, `w = tcp_outsegs` | `x_net` | `ok` | bin only | yes | no |

Notes. (a) `req` is needed by every field through the load bin (§2.1), so "bin only" fields still lose evidence
when the host is silent. (b) `(cpu_cs/100)/req` equals ktlib's `(d_proc_ut + d_proc_st)/clk_tck/req` since
`cpu_cs = ticks·100/CLK_TCK`; the agent converts ticks to centiseconds so the monitor needs no `CLK_TCK`. For F4
the frozen rate is per tick, so the monitor converts back with the model's `meta.clk_tck` (100 on every kernel the
tests ran; §8 D14). (c) D7 (loop0 latency, A10's descriptive field) is **not** in the signature: it was killed on the
healthy checks and the layouts of §3 carry one disk device. (d) The minimum counts (50 requests, 10 I/Os) are
`analysis.min_req_per_interval` and `min_ios_per_interval`.

### 2.3 The peer-relative rule (`checks.py::PartSet.peer_transform`, A10 §3)

For node `i` and interval `g`, with the raw (unwinsorised) residual `e_i(g)`:

```
e_rel,i(g) = e_i(g) − mean{ e_j(g) : j ≠ i, e_j(g) finite }      if at least peer_min = 3 such j exist
e_rel,i(g) = absent                                                otherwise
```

`j` ranges over the arm's other nodes (`peer_groups`, scope `node`) — in the campaign every other Cassandra node
of the cluster, including the monitor itself. The deployed CUSUM takes **raw** residuals (`stages.py:600` and
`:733`: `residuals(point, winsorise=False)`); winsorisation is the bias check's, not the detector's. For the link
scope the peer variant exists in ktlib but was not deployed; the core implements `peer_groups` for both scopes and
uses the configured variant.

### 2.4 Monitor-side link fields (`fields.py::link_rtt`, `link_retrans`; `ingest.py::link_intervals`)

From the monitor's **outbound** internode connections only (local port ≠ 7000, remote port 7000; Cassandra 4 sends
on one direction per socket, so an inbound socket's RTT is a stale handshake value), per peer and interval, over
sockets `(lport, rport)` present at both boundaries with monotone counters:

| Field | Kind | Definition | Curve abscissa | Validity |
| --- | --- | --- | --- | --- |
| **LINK** RTT | cont | `y = ln(rtt_ms)`, `rtt_ms` = mean of `ss`'s smoothed `rtt` over sockets with `Δsegs_out > 0` | `x_target = tx_pkts_target / dt_target` (the target's **signature**, field 10) | `ok_target` |
| **LINKR** link retransmits | count | `n = Σ Δretrans` (ss `retrans:a/b`, `b`), `w = Σ Δsegs_out` | `x_target` | `ok_target` |

Both take the **target's** load bin. LINKR is in the deployed CUSUM set; LINK is report-only at the same per-CUSUM
budget (A10 Clarification 4, `report_only_fields: [LINK]`). Link quantities travel over the local hook, not the
signature, so the codec touches them only through the target's `x_net` and bin.

### 2.5 What the agent computes for links

Exactly `Collector.ss` + `Collector.parse_ss` + `ingest.link_intervals`: `ss -tinH state established ( sport = :7000
or dport = :7000 )`; per socket `peer`, `lport`, `rport`, `dir`, `rtt`, `retrans` (second number), `segs_out`;
`outbound = dir == "out" or rport == 7000`; per peer: `d_retrans`, `d_segs` summed over common sockets with
`rt1 ≥ rt0 and so1 ≥ so0`, `rtt_ms` = mean `rtt` over those with `so1 > so0`; NaN where no common socket.

### 2.6 Interval builder (shared by agent and replayer)

`records_to_intervals` in Java and Python: boundary records sorted by `t`, duplicates by `s` dropped (keep last),
deltas of every cumulative counter (`diff`, negative → NaN), gauges carried, `g = round(s0 / 10)`,
`dt = t1 − t0`, `ok` as above. The agent's output per boundary is one such row; the replayer builds the same rows
from the archived files (header `devices` per file, as `load_node_records`). The two implementations are checked
against each other on the archive (§7.2) and on a synthetic `/proc` tree (§7.3).

### 2.7 Load bins and `x100`

`x100` per node is the frozen model's `meta.x100`, pinned at the freeze. The core takes it from the model; a node
without `x100` has no bins and no capacity fields. How a campaign obtains it is §8 D7: `kt-calibrate` **after the
burn-in**, with the registered criterion — the confirmatory test's lesson, where day 1's value (9,145 op/s)
saturated the cluster at 80–95 % and was re-derived to 4,572.30 (deviation `dbf6f47`).

---

## 3. The wire format

One signature per node per 10-s interval: **34 bytes raw**, base64 with padding (RFC 4648 §4) → **48 characters**,
published as the string value of gossip **`ApplicationState.X1`**, **version nibble 2**. This format, **L34**
(§3.2), is the only one implemented and deployed (decision of 31 October 2026, D3): the measurement of §3.5 shows
it leaves the frozen CUSUMs' alarms unchanged on the confirmatory archive. **L26** (§3.3) is the proposal's 26-byte
bound (§5.1 of the proposal: eleven two-byte fields, a two-byte stamp, two bytes of ages) spent on ktlib's
fourteen quantities at 12 bits each; it is kept here as the measured and rejected alternative, because the same
measurement shows it changes the alarms of every alarming field (F11: 4 of 518). It is not implemented and never
emitted. Both layouts are described bit-packed, big-endian; bit 0 is the most significant bit of byte 0.

### 3.1 Common parts

| Part | Width | Encoding |
| --- | --- | --- |
| **version** | 4 bits | `2` = L34, the format. A monitor accepts only `2`; any other value — including `1`, which revision 2 had reserved for the rejected L26 — makes the signature undecodable (the heartbeat counts as signature-less). |
| **stamp** | 12 bits | `(B / 10) mod 4096` where `B` is the interval's **end** boundary in Unix seconds (a multiple of 10); wraps every 40,960 s (11.4 h). |
| **ages** | 4 × 4 bits | per resource **cpu, mem, disk, net**: seconds between the resource's counter read and the signature's assembly, 0–14; 15 = the resource's counters were not read (its fields are absent). Groups: cpu = `cpu_cs`, `rq_wait_us`, `steal_cs`, `busy_cs`; mem = `majflt_swapin`; disk = `dm_ios`, `dm_ms`, `dm_sect`; net = `tx_pkts`, `rx_pkts`, `net_errs_drops`, `tcp_retrans`, `tcp_outsegs`. Field 1 (`req`) comes from the hook and carries its own absence. |
| **fourteen quantities**, in this order | per layout | 1 `req`, 2 `cpu_cs`, 3 `rq_wait_us`, 4 `steal_cs`, 5 `busy_cs`, 6 `majflt_swapin`, 7 `dm_ios`, 8 `dm_ms`, 9 `dm_sect` (512-byte sectors), 10 `tx_pkts`, 11 `rx_pkts`, 12 `net_errs_drops`, 13 `tcp_retrans`, 14 `tcp_outsegs`. All are non-negative integers (counter deltas; `cpu_cs`, `steal_cs`, `busy_cs` rounded to integer centiseconds; `rq_wait_us` to integer microseconds). |

**Hybrid codes.** A code `c` with `W` bits, exact below `E = 2^(W−6)` and logarithmic above with `R` codes per
octave; the all-ones code is **absent**:

```
c = 2^W − 1                        → absent
c < E                              → v = c                                        (exact)
E ≤ c ≤ 2^W − 2                    → v = 2^(log2 E + (c − E) / R)                 (logarithmic)
encode(v): v < E → c = v;  else c = min(2^W − 2, E + round(R · (log2(v) − log2 E)))
```

| Code | W | E (exact below) | R (codes/octave) | relative step above E | largest value |
| --- | --- | --- | --- | --- | --- |
| **u16h** (L34) | 16 | 32,768 | 1,200 | 0.058 % (rounding error ≤ ±0.029 %, ≤ 0.00029 in ln) | 2^(15 + 32,766/1,200) ≈ 5.4 × 10¹² |
| **u12h** (L26) | 12 | 1,024 | 96 | 0.725 % (rounding error ≤ ±0.36 %, ≤ 0.0036 in ln) | 2^(10 + 3,070/96) ≈ 4.3 × 10¹² |

On the confirmatory archive every count field's `n` (`steal`, `majflt_swapin` ≈ 8,600 per interval at most,
`net_errs_drops`, `tcp_retrans`) and `req` (5,000–13,000), `cpu_cs`, `busy_cs`, `dm_ios` and `dm_ms` lie below
32,768, so under u16h they decode **exactly**; only `rq_wait_us`, `dm_sect`, `tx_pkts`, `rx_pkts` and `tcp_outsegs`
are rounded. Under u12h everything above 1,023 is rounded, including `req`, which moves the load bin.

### 3.2 L34 — 34 bytes raw, 48 base64 characters (the format)

Gossip key `ApplicationState.X1`; version nibble `2`; base64 with padding: 34 bytes make 12 groups of three, so the
value is always **48 characters** and ends in `==` (the unpadded form would be 46). The monitor requires exactly 48
characters; any other length is undecodable. The X1 value therefore has a fixed length.

| Bits | Bytes | Width | Content | Encoding |
| --- | --- | --- | --- | --- |
| 0–3 | 0 (high nibble) | 4 | version | `2` |
| 4–15 | 0 (low nibble), 1 | 12 | stamp | §3.1 |
| 16–31 | 2–3 | 16 | **dt** | milliseconds, 0–65,534 (`dt = round(1000·(t1 − t0))`); 65,535 = unknown; valid only when 5,000 ≤ dt ≤ 15,000 (ktlib `ok`) |
| 32–47 | 4–5 | 16 | ages | byte 4 = `age_cpu << 4 \| age_mem`, byte 5 = `age_disk << 4 \| age_net` |
| 48–63 | 6–7 | 16 | 1 `req` | u16h |
| 64–79 | 8–9 | 16 | 2 `cpu_cs` | u16h |
| 80–95 | 10–11 | 16 | 3 `rq_wait_us` | u16h |
| 96–111 | 12–13 | 16 | 4 `steal_cs` | u16h |
| 112–127 | 14–15 | 16 | 5 `busy_cs` | u16h |
| 128–143 | 16–17 | 16 | 6 `majflt_swapin` | u16h |
| 144–159 | 18–19 | 16 | 7 `dm_ios` | u16h |
| 160–175 | 20–21 | 16 | 8 `dm_ms` | u16h |
| 176–191 | 22–23 | 16 | 9 `dm_sect` | u16h |
| 192–207 | 24–25 | 16 | 10 `tx_pkts` | u16h |
| 208–223 | 26–27 | 16 | 11 `rx_pkts` | u16h |
| 224–239 | 28–29 | 16 | 12 `net_errs_drops` | u16h |
| 240–255 | 30–31 | 16 | 13 `tcp_retrans` | u16h |
| 256–271 | 32–33 | 16 | 14 `tcp_outsegs` | u16h |

Byte by byte: `b0 = 2 << 4 | stamp >> 8`; `b1 = stamp & 0xFF`; `b2 b3 = dt_ms` (big-endian); `b4 = age_cpu << 4 |
age_mem`; `b5 = age_disk << 4 | age_net`; `b(6+2i) b(7+2i)` = field `i+1`'s u16h code, big-endian, `i = 0..13`.
34 bytes → 48 base64 characters (padded, two `=`). Gossip cost: about 57 bytes added to the node's endpoint state;
under epidemic gossip each node receives every other node's signature once per interval, `N × 57 B / 10 s` (68 B/s
at N = 12).

Worked example: `req = 2,345` → `c = 2345` (exact). `tcp_outsegs = 184,000` → `log2 = 17.4894`, `c = 32768 +
round(1200 × 2.4894) = 32768 + 2987 = 35755`, decode `2^(15 + 2987/1200) = 2^17.4892 = 183,977` (−0.013 %).
`dt = 10.003 s` → `b2 b3 = 0x2713` (erratum of 31 October: revisions 2–4 printed 0x271B).

### 3.3 L26 — 26 bytes, 36 base64 characters: the proposal's bound, measured and rejected (not implemented)

Kept for the record. On the measurement of §3.5 the author rejected this layout on 31 October 2026 (D3): it moves
0.85 % of load bins and changes the alarms of every alarming field (F11 4 of 518, F7 21 of 95, F3 28 of 70, F5 18
of 133, F2 4 of 87, F4 1 of 30), with errors up to 2.07 φ. No agent emits it and no monitor decodes it; its version
value `1` is just another undecodable value (§3.1).

| Bits | Bytes | Width | Content | Encoding |
| --- | --- | --- | --- | --- |
| 0–3 | 0 (high nibble) | 4 | version | `1` |
| 4–15 | 0 (low nibble), 1 | 12 | stamp | §3.1 |
| 16–23 | 2 | 8 | dt | `code = clamp(round((dt_ms − 10000) / 50) + 128, 0, 254)`; `dt_ms = 10000 + (code − 128)·50` (3.6–16.3 s, 50 ms steps); 255 = unknown |
| 24–39 | 3–4 | 16 | ages | as L34 |
| 40–51 | 5, 6 (high) | 12 | 1 `req` | u12h |
| 52–63 | 6 (low), 7 | 12 | 2 `cpu_cs` | u12h |
| 64–75 | 8, 9 (high) | 12 | 3 `rq_wait_us` | u12h |
| 76–87 | 9 (low), 10 | 12 | 4 `steal_cs` | u12h |
| 88–99 | 11, 12 (high) | 12 | 5 `busy_cs` | u12h |
| 100–111 | 12 (low), 13 | 12 | 6 `majflt_swapin` | u12h |
| 112–123 | 14, 15 (high) | 12 | 7 `dm_ios` | u12h |
| 124–135 | 15 (low), 16 | 12 | 8 `dm_ms` | u12h |
| 136–147 | 17, 18 (high) | 12 | 9 `dm_sect` | u12h |
| 148–159 | 18 (low), 19 | 12 | 10 `tx_pkts` | u12h |
| 160–171 | 20, 21 (high) | 12 | 11 `rx_pkts` | u12h |
| 172–183 | 21 (low), 22 | 12 | 12 `net_errs_drops` | u12h |
| 184–195 | 23, 24 (high) | 12 | 13 `tcp_retrans` | u12h |
| 196–207 | 24 (low), 25 | 12 | 14 `tcp_outsegs` | u12h |

Byte by byte: `b0 = 1 << 4 | stamp >> 8`; `b1 = stamp & 0xFF`; `b2 = dt code`; `b3 = age_cpu << 4 | age_mem`; `b4
= age_disk << 4 | age_net`; then seven groups of three bytes, each holding two fields `f, f'`: `b = f >> 4`, `b+1 =
(f & 0xF) << 4 | f' >> 8`, `b+2 = f' & 0xFF`, for fields (1,2), (3,4), …, (13,14) in bytes 5–25. 26 bytes → 36
base64 characters (one `=` pad); about 45 bytes added to the endpoint state. The proposal's table lists eleven
two-byte fields; this layout keeps its 26 bytes, stamp and four per-resource ages and spends the field bits on
ktlib's fourteen quantities (the exposures `busy_cs`, `rx_pkts`, `tcp_outsegs` and `dt` are separate quantities in
the frozen definitions), with the version nibble carved from the stamp.

### 3.4 Missing, invalid and stale fields at the monitor; φ_stale (S-A2a)

- **Absent field (the all-ones code).** The quantity is NaN. Every ktlib field that uses it is invalid for that
  interval (`_cont`/`_count` validity); the CUSUM holds; coverage counts the interval as without evidence. The agent
  sends absent, never zero, for anything it could not read or was not told (§1.2).
- **Absent resource (age 15).** All its fields are absent.
- **Invalid interval.** The agent sends all fourteen fields absent (and `dt` as measured) when `ok` is false (§1.2).
- **Unknown `dt`** or `dt` outside 5–15 s: the interval is invalid (ktlib `ok`).
- **Stamp reconstruction.** The monitor recovers the absolute boundary as the `B = 10·(4096·n + stamp)` nearest to
  the arrival time; unambiguous while clock offset plus delivery delay is below 5.7 h (A3 gives < 5 ms). A stamp
  already seen for that target is dropped (duplicate delivery). A stamp older than the newest by more than
  `peer_wait_intervals + 1` intervals is dropped as late (logged).
- **Age nibbles.** A resource with age `a` was read `a` s before assembly; the monitor records it and raises the
  `late_source` counter when `a ≥ 2`; it does not discount the value (the September staleness discount belongs to
  the window design). The nibbles feed the A4 diagnostics only.

**φ_stale** measures collector timeliness (proposal §5.4; A4): the signature stops being refreshed, or arrives
late, while heartbeats keep arriving. Following **S-A2a**:

- It is **evaluated at each heartbeat arrival** of the target and **held until the next arrival**; ticks never
  re-evaluate it, and it is never compared with a query-time age. Silence of heartbeats is Φ_stop's job.
- Its observation at an arrival at monitor time `t` is the **arrival-time age** of the newest signature the monitor
  holds for the target, `a = t − B_newest` (ms; `B` the end boundary from the stamp), transformed `y = ln(1 + a)`.
  While no signature has been received φ_stale is absent.
- `φ_stale = phiFromTail(Q((y − μ) / σ))` with `σ = max(s, stale.sigma_min = 0.1)`. **Its baseline (μ, s) follows the
  setting of §4.8, like every other baseline** (correction of 31 October 2026, found by simulation; see "Changes"):
  - **Frozen setting:** μ and s are the mean and sample SD of `ln(1 + age)` over the arrival-time ages of the
    campaign's training days, estimated at the freeze and stored in the model (`meta.stale`: per monitor–target pair
    with at least `stale.n_min` training arrivals, else the pooled estimate; with the 99.9th-percentile age and
    `stale.k`), and **never learned online**. A model without `meta.stale` (and no `stale.mu`/`stale.sd` in the
    configuration) leaves φ_stale absent and is counted (`stale_no_baseline`).
  - **Learning setting:** a window of the last `stale.window` = 200 values of `y` (two-pass mean and sample SD as
    ALGORITHM.md §2; the frozen baseline — or level 0 — below `stale.n_min` = 20 samples). A value enters the window
    only if φ_stale's state was T **before** the arrival and is T **after** this evaluation (S-A2b's pre-and-post
    gate, S-A3a) **and the age is within the healthy range: at most the training days' 99.9th-percentile age**
    (`meta.stale…age_p999_ms`, else `stale.age_max_ms`), so a stopped collector's growing ages are never learned
    (the count of refused values is `not_learned_above_cap`). The window is never re-baselined (S-A3e).
- A collector that has stopped shows as arrival-time ages growing by one second per heartbeat (10, 11, 12 … s
  against a healthy sawtooth of about 1–11 s), so φ_stale rises at successive arrivals and, against a frozen or
  capped baseline, keeps rising until it is suspected — within two minutes at `k = 3` on the healthy sawtooth
  (§7.1). A collector that is late shows as a jump: a single signature one interval late is not suspected at
  `k = 3`, a collector suddenly a minute late is suspected at once. Both are arrival evaluations. (Before the
  correction the window learned the growing ages under the pre-and-post gate alone, and a stopped collector's φ
  peaked near 2 and decayed — the finding of the step-3 log.)
- Threshold `stale.k`: **calibrated on each campaign's own training days to a target false-alarm rate per
  monitor–target pair**, like the CUSUM thresholds, never to "zero excursions" (one collector hiccup on one pair
  would push `k` very high). Budget: `stale.target_fa_per_pair_week` (default the per-CUSUM share, 1/9 of one alarm
  per pair per week). Procedure (`calibrate-stale`, §1.1): from the training days' traces, every pair's arrival-time
  ages are reconstructed as the core sees them; the frozen baselines are fitted; φ_stale is computed for every
  arrival under the baseline the core would use for that pair (in-sample on the training days); the excursions at
  `k` are counted with the hysteresis of §4.7; `stale.k` is the smallest `k ≥ 3`, in steps of 0.1, whose excursion
  count over all pairs does not exceed `budget × (pair-weeks observed)`, floored to an integer count; the baselines,
  the count, the pair-weeks and the chosen `k` are written as the model's `meta.stale` at the freeze (D14), with the
  note that a few training days resolve this rate coarsely (three days on 30 pairs are 12.9 pair-weeks, so the
  budget allows one excursion).
- **Membership in Φ_slow is a configuration switch, `stale.in_phi_slow`, off by default**: φ_stale was never tested
  in the kill or confirmatory test, and a tenth component changes the per-signal budget. It is computed, logged and
  served in every setting, as is φ_proc (§5.5): together they are the staleness-aware corroboration the paper must
  evaluate, so the campaigns record both. When the switch is on, φ_stale enters Φ_slow with `stale.k`, the hysteresis
  of §4.7 and scope `unknown`.

Why this and not the September φ_stale: the September detector learned `ln(1 + age)` at arrivals and compared it
with the query-time age at every tick, so a healthy target's stale component sat at its σ-floor and crossed the
50-cap one second after every arrival — the failure of `CoreTest.replayProducesTransitionsAndSamples` on 30 October
(§7.5), which S-A2a corrects.

### 3.5 What the codec does to the frozen CUSUMs — measured on the confirmatory archive (30 October 2026)

**Method.** With ktlib (commit `51da14c`), the frozen model and the interval tables of the six dedicated nodes,
every node field's deployed CUSUM was replayed over days 7–10 twice. The model is
`killtest/results/confirm/work/frozen/model.json`, SHA-256
`3235309dd47752b291ff6f2cd298d3c68efc5ba0d9d68b33fcebfa09c56e30f9` (the value in `work/frozen/model.sha256`).
Its provenance: `kt freeze` ran on 23 October 2026 at 16:50 UTC with the working tree at commit `aa4e585` (the
"git" entry of the model's `meta`, and the commit named in `CONFIRM_REPORT.md`'s header); the **registered freeze**
is commit `ed2f42f` (23 October 17:19 UTC), the direct successor of `aa4e585`, which committed `frozen/model.json`
with that SHA-256 together with the freeze note `DAY7.md`, `freeze-inputs.sha256` and the frozen `work/config.json`.
The file used here is byte-identical to the one committed at `ed2f42f` and unchanged at the repository head. The
replay ran twice:
on the exact interval quantities, and on the same quantities after encode-then-decode through a layout (bins
re-assigned from the decoded `req` and `dt`). The exact path reproduces the verdict stage's own records for all
seven fields — frozen-threshold alarms, k = 2 and k = 3 excursion counts summed over the six units: F2 (87, 303,
167), F3 (70, 102, 85), F7 (95, 575, 262), F4 (30, 333, 166), F5 (133, 228, 186), F10 (0, 0, 0), F11 (518, 1717,
1190) — so the comparison measures the codec and nothing else. Links were not run (their quantities are not coded).
Day 11 (attribution) was not run; §7.2 adds it. Script and output: the session's scratchpad
(`codec/codec_effect2.py`, `codec_effect3.py`); the §7.2 harness re-implements them.

| Field | L26 (u12h, dt 50 ms): max \|Δφ\| | alarms differing / total | L34 (u16h, dt exact): max \|Δφ\| | alarms differing / total | k = 2, 3 excursions (exact → L34) |
| --- | --- | --- | --- | --- | --- |
| F2-rel | 1.227 | 4 / 87 | **0.000** | **0** | 303 → 303, 167 → 167 |
| F3-rel | 0.457 | 28 / 70 | 0.004 | 2 (both grazing¹) | 102 → 102, 85 → 85 |
| F7-rel | 2.072 | 21 / 95 | 0.034 | 1 (grazing¹) | 575 → 575, 262 → 263 |
| F4 | 0.067 | 1 / 30 | **0.000** | **0** | 333 → 333, 166 → 166 |
| F5 | 0.936 | 18 / 133 | 0.019 | **0** | 228 → 228, 186 → 186 |
| F10 | 0.000 | 0 / 0 | 0.000 | 0 | 0, 0 |
| **F11** | 0.314 | 4 / 518 | **0.011** | **0** | 1717 → 1717, 1190 → 1190 |
| load bins moved | 3,090 of 362,856 intervals (0.85 %) | | 0 | | |

¹ "grazing": the exact path's φ passes within 0.1 of `k` at that interval, so any perturbation can move the alarm.

Intermediate layouts (12-bit values with exact `req` and `dt`; 16-bit values with `dt` at 10 or 50 ms steps) were
also run: exact `req` removes the bin moves but leaves F3, F5, F7 and F11 alarms changed by the 12-bit values; 16-bit
values with a 50-ms `dt` still move 13 bins and F2's k = 2 count. Only 16-bit values **and** millisecond `dt`
reproduce the exact alarms. The archive's `dt` is 10.000 s ± 3 ms for 99.9 % of intervals (min 8.766 s, max
11.234 s).

**Acceptance check (used by §7.2, per field, largest error).** Through L34 on the confirmatory archive (days 7–10
for the healthy checks, day 11 for attribution):

| Field | Largest \|Δφ\| allowed | Alarms | Other |
| --- | --- | --- | --- |
| **F11** (primary) | **0.05** | identical | attributions of all 22 episodes identical |
| F2, F3, F4, F5, F10 | 0.1 | identical, except alarms the exact path grazes within 0.1 φ of `k` | k = 2, 3 excursion counts within 1 |
| F7 | 0.5 | same rule | same |
| LINK, LINKR | 0.05 | identical | — |

L34 meets every line on the 30 October measurement (F11: alarms identical, largest error 0.011 φ; F2, F4, F5
exactly identical; F3 and F7 only grazing alarms); L26 fails every alarming field's line, and on this evidence the
author rejected it on 31 October (D3). Day 11 and the links remain to be run by §7.2. The spec therefore states:
**with L34 the codec does not change F11's alarms on the confirmatory data and changes its levels by at most
0.011 φ; with L26 it changes 4 of F11's 518 alarms and its levels by up to 0.31 φ.**

---

## 4. Learning

### 4.1 The frozen model from training days

The campaign protocol fixes training days; `kt ingest` and `kt freeze` (`stages.py:508`) run **unchanged** on the
agents' raw records (the agent writes the collector's format) and produce `frozen/model.json`:

```
meta:   frozen_at, git, code_sha256, config_sha256, days_seen, x100 {node: req/s at 100 %}, delta0, target_arl,
        design_power, clk_tck, stale {pooled {mu, sd, n, age_p999_ms}, pairs {m>t: {mu, sd, n, age_p999_ms}}, k, …}
arms.<arm>.<FIELD>: variant, knee (null), coef, parts.<part>:
   kind: cont | count,  floor_rate,  ref {excursions, noise_sd, ratio_go_line, predicted_excursions}
   units.<unit>.curve:  centers[], values[], counts[], lo, hi, beta, zref, increasing, nb_size, floor_rate,
                        off_x[], off_v[], win_bins[], win_lo[], win_hi[]
   units.<unit>.model:  cont: rho, sigma_u {bin: σ}, weights {bin: w}, df, clip (3.0), delta0, h0, h, knee, n_innov
                        count: r0 (3.0), size, mu0 {bin: median healthy expected count}, weights, h0, h, mu_min (0.1)
```

Curves (`curves.py`): continuous `F(ln x) = interp(centers, values)(ln x) + beta·(z − zref) + offset(ln x)` with
`offset = interp(off_x, off_v)`; defined only for `lo ≤ ln x ≤ hi` (the learned range plus `ln 1.1`); count
`rate(ln x) = max(interp(centers, values), floor_rate)` on the same range. The core implements `Curve.predict`,
`offset`, `in_range` and `winsorise` line by line. The threshold procedure that produced `h0` and `h`
(`fit_cont_model`/`fit_count_model`, Brook–Evans chains, `h = 1.27·h0`, `T = 60,480 × 9 / 1` intervals per CUSUM)
stays in ktlib; the core never solves thresholds online. `stale` and `clk_tck` are the two additions (§8 D14; `stale`
is written by the core's `calibrate-stale`, §3.4).

### 4.2 The September detector amendments S-A2 and S-A3, and their translation to the curve design

Authoritative text (22 September package, kept in the claude.ai project), followed by what each item means here.

**S-A2 — three corrections found by simulation.**

- **S-A2a.** *φ_stale is evaluated at arrival and held until the next arrival. Its window learns arrival-time ages,
  so it must never be compared with the query-time age, which grows between arrivals. Silence between arrivals is
  the timing component's job.*
  Translation: §3.4. The "arrival" is a heartbeat arrival; the "age" is the arrival-time age of the newest held
  signature; ticks hold the last value; Φ_stop covers silence.
- **S-A2b.** *A heartbeat interval is learned only if the state before the arrival and the state after the
  evaluation are both trusted (Akka's rule plus the post-state gate), so the gap of a crash and restart is never
  learned.*
  Translation (decided 31 October 2026, D15): the pre-and-post gate applies **only to the windows SIG-φ learns
  itself** from arrivals, which in the curve design is φ_stale's window in the learning setting (§3.4; in the frozen
  setting φ_stale's baseline is frozen and nothing is learned). **Φ_stop keeps Cassandra's own
  interval rule unchanged, with no extra gate** — an interval above `MAX_INTERVAL` (2,000 ms) is never learned, and
  a generation change after a dead period clears the window (`Gossiper.java:1360–1365`) — so Φ_stop is exactly the
  stock φ-accrual and its QoS is identical by construction; the stock rule already never learns a crash-and-restart
  gap. The baselines keep their production rules (`phi-normal`: Akka's pre-state rule, ALGORITHM.md §3).
- **S-A2c.** *Two-phase tick: every target's base components are published to the peer registry first, and only
  then is every target evaluated, so all peer medians come from the same tick.*
  Translation: §1.5 phases 2 and 3. "Base components" are the raw residuals of every node for the interval; "peer
  medians" are the peer means of §2.3; one registry snapshot per tick.

**S-A3 — bounded suspicion with explicit re-baselining.**

- **S-A3a.** *Trust-gated learning: evaluate with the new observation first, then learn only if the state after the
  evaluation is trusted. The sample that trips the detector is never learned, and nothing observed during a
  suspicion enters the live baseline.*
  Translation: §4.4. "The state" is the node's Φ_slow state together with Φ_stop's (both T); "the live baseline"
  is the frozen curve plus its online offsets.
- **S-A3b.** *What would have been learned while suspected goes into a shadow baseline instead. The shadow is
  cleared on any evaluation whose state is trusted, so a suspicion that ends by itself leaves no trace.*
  Translation: §4.5. The shadow is a per-field, per-load-bin store of the residuals (count fields: `(n, μ₀)`
  pairs) observed while suspected.
- **S-A3c.** *At a 1 Hz tick that leaves the state suspected, re-baseline only if all three hold: the suspicion has
  been continuous for at least t_rebase (600 s); φ_time and φ_stale are both below threshold (heartbeats on time,
  report fresh); and at least one field's shadow holds n_min samples.*
  Translation: §4.6, with `n_min` = `rebase.n_min` (default 30, half of the 60 intervals a 600-s window can hold;
  §8 D16).
- **S-A3d.** *Re-baselining replaces the live baseline of each such field with its shadow, re-evaluates the
  current signature, and writes a rebaseline record with the attribution at that moment and the old and new levels
  of every adopted field. The node then returns to trusted at its new level.*
  Translation: §4.6. "Replace with the shadow" is defined there as a per-load-bin level shift by the shadow
  residuals' median, only in bins with at least `n_bin` samples; "levels" are the per-bin offsets before and after
  and the φ before and after. **Translation choice (31 October, review of revision 3):** only the fields whose
  state is **S at that tick** are adopted; every other field's shadow is cleared without adopting. The September
  text adopted every field whose shadow held `n_min` samples; in the curve design a healthy field's shadow median is
  an estimate with a standard error of about `σ/√n`, and by T4 an offset of 0.05 Δ₀ multiplies false alarms about
  seven times, so adopting it would buy nothing and cost accuracy. Count fields skip any bin whose shadow has
  `Σ n = 0`. The link fields of `m>p` (LINK, LINKR) have shadows of their own and are adopted under the same rules
  (§4.5).
- **S-A3e.** *The timing and stale baselines are never re-baselined.*
  Translation: Φ_stop's arrival window and φ_stale's window are never touched by §4.6; neither are `σ_u`, `ρ`,
  `h`, the winsorisation bounds or `x100`.
- **S-A3f.** *After adoption the detector stays sensitive to further worsening from the new level, and is blind to
  the node's return to health, because the accrual is one-sided.*
  Translation: §4.6 last paragraph. The adopted shift is recorded so the campaign analysis can see the return to
  health that the live detector cannot.

### 4.3 Residuals, increments and the CUSUM (`cusum.py`, deployed form)

For unit `u` with model `M` and curve `C` (plus the live offsets `o_b` of §4.4, zero in the frozen setting), per
interval `g` with load bin `b` (−1 = none):

```
continuous:  e_g   = y_g − (C.predict(lnx_g, z_g) + o_b)       (NaN if invalid, out of range, or b < 0)
             (peer fields: e_g ← e_rel of §2.3)
             u_g   = e_g − ρ·e_{g−1}                           only if e_{g−1} is finite and g − 1 is the previous
                                                               interval of this unit (cusum.consecutive); else NaN
             σ_b   = M.sigma_u[b], or the nearest estimated bin's (ContModel.sigma_vec)
             d_b   = (1 − ρ)·Δ₀ / σ_b
             z_g   = clip(u_g / σ_b, −3, +3)
             ℓ_g   = d_b · (z_g − d_b / 2)
count:       μ₀    = max(rate(lnx_g) · exp(o_b) · w_g, M.mu_min)
             NB:    A = ln(μ₁(size + μ₀) / (μ₀(size + μ₁))),  B = size · ln((size + μ₀) / (size + μ₁)),  μ₁ = r0·μ₀
             Poisson (size = ∞):  A = ln r0,  B = −μ₀ (r0 − 1)
             ℓ_g   = A · n_g + B
path:        G_g   = max(0, G_{g−1} + ℓ_g);  a NaN ℓ holds G;   φ_g = G_g / ln 10
alarm:       armed ∧ φ_g ≥ k   with k = M.h / ln 10  →  state S;   re-arm (state T) when φ_g < k − 1
```

The replayer and the online core produce the same `ℓ`, `G`, `φ` as `cont_increments`, `count_increments`,
`cusum_path` and `excursions`; §7.2 enforces it.

### 4.4 Trust-gated online learning of the live baseline, with a bounded drift rate (S-A3a)

Off by default (`learn.enabled`); the campaign protocol decides whether to enable it and with which values (§8 D8).
When enabled, the core keeps per unit, field and load bin an **offset** `o_b` (log units; initially 0, since the
frozen curve is already centred) added to the curve (§4.3). After the evaluate phase of a tick, the residual of
`(u, g)` is **admitted** to the live baseline only if, *after* that evaluation: the interval carries evidence; the
node's Φ_slow state is T, Φ_stop's state is T and φ_stale's state is T (φ_stale gates learning whether or not it is
a component of Φ_slow — the reading adopted on 31 October); and the node is not
inside a re-baselining execution. So the sample that trips a detector is never learned, and nothing observed during
a suspicion enters the live baseline. For a peer-relative field the node's own residual against its own curve is
what is learned (the peer mean is recomputed from the adjusted residuals at the next evaluation). Update:

```
step   = (dt / learn.tau_s) · (e_g − o_b)                   exponential estimate with time constant tau_s
step   = clamp(step, −cap, +cap),  cap = learn.drift_rate · dt / 3600 s
o_b   += step
```

`σ_u`, `ρ`, `h`, the winsorisation bounds and `x100` never change online. `drift_rate` (log units per hour) is the
bound of A8: faults faster than it are detected, slower drifts are the declared boundary; its value and `tau_s`
are **campaign-protocol decisions** (the kill-test archive gives the healthy drift scale: the hourly F3-rel drift of
d01 reached 0.5–1.0 Δ₀, an anomaly; healthy nodes stayed within the bias tolerance over four days). Count fields
learn a log-rate offset the same way, from the smoothed log ratio `ln((n_g + 1) / (μ₀_g + 1))` (`ln(n / μ₀)` is
undefined at n = 0; decided 31 October). Every change is recorded (`learn` lines, hourly summary).

### 4.5 The shadow baseline (S-A3b)

Per **unit** (the node `p`, and each link `m>p` the monitor holds to it), field and load bin, the **shadow** holds
what the live baseline would have learned while `p` was suspected: for continuous fields the list of deployed
residuals `e_g` (peer-relative for peer fields) observed at evaluations that left `p`'s Φ_slow state S; for count
fields the pairs `(n_g, μ₀_g)`. Only intervals with evidence enter it. LINK and LINKR of `m>p` keep shadows like
the node fields: they are resource components of the same suspicion, and a suspicion carried only by LINKR could
otherwise never be re-baselined, leaving `p` suspected for as long as the link is bad. The shadow is **cleared** —
every bin of every field of every unit of `p` — on any evaluation of `p` that leaves Φ_slow's state T, so a
suspicion that ends by itself (φ falls below `k − 1`) leaves no trace. The shadow is kept whether or not
`learn.enabled`; it exists only when `rebase.enabled` (§8 D8).

### 4.6 Re-baselining (S-A3c, S-A3d, S-A3e, S-A3f)

At each tick, after the evaluate phase, for every node `p` whose Φ_slow state is **still S**, re-baseline only if
**all three** hold:

1. the suspicion has been continuous for at least `t_rebase_s` (default **600 s**; a campaign-protocol decision);
2. **Φ_stop and φ_stale are both below their thresholds** at this tick (heartbeats on time, report fresh);
3. at least one field's shadow (node fields of `p`, or LINK/LINKR of `m>p`) holds at least `n_min` samples
   (default 30) in total.

Then, for **each field whose shadow holds at least `n_min` samples and whose state is S at this tick** ("each such
field"; §4.2's translation choice — a field that is T at this tick is not adopted, its shadow is cleared):

- **Replace the live baseline with the shadow** — defined for a load-conditioned curve as: for every load bin `b`
  with at least `n_bin` (default 6, `min_intervals_per_curve_bin`) shadow samples, `o_b ← o_b + median(shadow_b)`
  for a continuous field, and `o_b ← o_b + ln(Σ n / Σ μ₀)` over the bin's pairs for a count field, **skipping any
  bin with `Σ n = 0`** (its log ratio is undefined and a zero count is no evidence of a new level); bins with fewer
  samples keep their current offset (§8 D12, decided). The curve keeps its shape and learned range. The same
  applies to LINK and LINKR of `m>p`, with the link's own curve and offsets.
- Reset the field's CUSUM: `G ← 0`, armed, state T.
- **Re-evaluate the current signature**: recompute the newest evaluated interval's residual of that field against
  the new offsets. For a continuous field the shifted residual (`e − shift`) becomes the next innovation's
  predecessor `e_{g−1}` and `G` stays 0 (its own innovation has no consistent predecessor, so it is not applied);
  for a count field the expected count becomes `μ₀·e^shift` and its increment is reapplied (`G` is that single
  increment, floored at 0). (Decided 31 October; revision 4 said to drop `e_{g−1}`.)

Write one `rebaseline` record for the node **at every execution of the three conditions**, including one in which
no field qualifies for adoption (the fields whose shadows were cleared are listed; decided 31 October): `t`, the
adopted fields, **the attribution at that moment** (§5.3, as it
stood before adoption), and for every adopted field **the old and new levels**: the per-bin offsets before and after,
the φ before (at the alarm's peak and at this tick) and after, the shadow's sample counts per bin, the mean load,
and the capacity estimate `exp(−shift)` for per-unit fields. Clear the shadows of every unit of `p` — adopted or
not. The node's Φ_slow state is re-evaluated from the fields' new states; with every suspected field adopted it
**returns to trusted at its new level**. A suspected field whose shadow held fewer than `n_min` samples is not
adopted and keeps its state; if it stays S the node stays suspected and the three conditions are tested again at
later ticks (its shadow starts filling again from this tick).

**Never re-baselined (S-A3e):** Φ_stop's arrival window, φ_stale's window, `σ_u`, `ρ`, `h`, the winsorisation
bounds, `x100`.

**Consequence (S-A3f):** after adoption the one-sided CUSUM accrues evidence of further worsening from the new
level and is **blind to the node's return to health** — a residual that falls back to the old level is negative
evidence and only drives `G` to 0. The record carries the shift, so the campaign's offline analysis can see the
return the live detector cannot; the next freeze replaces the adopted offsets. Re-baselining resets the alarm, not
the record: the transition that opened the suspicion stays in `events.jsonl`, and the daily report lists every
re-baselining.

### 4.7 Hysteresis

Per field: suspected at `φ ≥ k`, trusted again below `k − 1` (`cusum.excursions`). Φ_slow's state is S while any
component of the Φ_slow set (fields, link fields of `m>p`, φ_stale) is S. Φ_stop's state follows Cassandra: S
while `φ_time > phi_convict_threshold`, T otherwise (no hysteresis, as `FailureDetector.interpret`).

### 4.8 Settings and the parameters the campaign protocol must decide

| Setting | Live baseline | Shadow and re-baselining | Use (decided 31 October 2026, D8) |
| --- | --- | --- | --- |
| **frozen** | frozen model only (`learn.enabled: false`) | off | **the live setting of the campaign nodes and of the convict-mode validation run; the pre-registered primary analysis** |
| **learning + S-A3** | `learn.enabled: true` with `drift_rate`, `tau_s` | on, with `t_rebase_s`, `n_min`, `n_bin` | **the pre-registered secondary analysis**, by exact replay of the same traces (§1.1, §7.6); never live in campaign 1 |

| Parameter | Default here | Decision owner |
| --- | --- | --- |
| `rebase.t_rebase_s` | 600 s | campaign protocol |
| `rebase.n_min`, `rebase.n_bin` | 30, 6 | campaign protocol (§8 D16) |
| `learn.enabled`, `learn.drift_rate`, `learn.tau_s` | off, none, none | campaign protocol |
| `stale.k`, `stale.target_fa_per_pair_week` | from the campaign's own training days (§3.4); 1/9 | set at the freeze |
| `stale.in_phi_slow` | off | campaign protocol (φ_stale and φ_proc are computed, logged and served either way) |
| Φ_slow field set | A10's nine (`F2 F3 F4 F5 F7 D7 F10 F11 LINKR`) minus D7 (not carried), LINK report-only | campaign protocol (confirmed resources only, A10 §10) |

---

## 5. Verdicts and attribution

### 5.1 Φ_stop — unchanged φ-accrual timing

Cassandra 4.1.9's `FailureDetector`/`ArrivalWindow` exactly (`gms/FailureDetector.java:55–106, 301–366, 459–530`):
window of the last 1,000 inter-arrival intervals; the first arrival seeds the window with `INITIAL_VALUE = 2 ×
Gossiper.intervalInMillis = 2,000 ms`; an interval is learned only if `≤ MAX_INTERVAL` (default `INITIAL_VALUE`,
`-Dcassandra.fd_max_interval_ms`); `φ_time(t) = (t − t_last) / mean(window) / ln 10` (`PHI_FACTOR`); S iff
`φ_time > phi_convict_threshold` (default 8); the local-pause guard skips interpretation when the monitor itself
paused more than 5 s (`-Dcassandra.max_local_pause_in_ms`). This is the September `Baselines.PhiCassandra` with the
pause guard added, and **nothing else**: no trust gate of any kind is added to the window (D15, decided 31 October),
so Φ_stop is the stock φ-accrual and its QoS is identical by construction. The window is the synchronised object of
§1.1: `report()` adds the arrival instant and `interpret()` computes φ at its own instant, on the same threads and
at the same moments as the stock detector. **Φ_stop = φ_time, nothing else feeds it** (proposal T5).

### 5.2 Φ_slow

`Φ_slow(p, t) = max` over the components: the φ of every field of the Φ_slow set for node `p` (its own CUSUMs),
the monitor's LINK and LINKR φ for `m>p` (as configured), and φ_stale **when `stale.in_phi_slow` is on** (off by
default, §3.4). Its state is the OR of the components' states (§4.7). It carries: the named resource (§5.3), the
scope — `node` if a node field is S, `link` if only LINK/LINKR of `m>p` are S, `unknown` if only φ_stale is S —
and the capacity estimate `exp(−e)` of the per-unit fields (F2, F3) at the last evaluation. φ_stale and φ_proc are
carried in every verdict whether or not they are components. A monitor sees only its own link, so the A5
node-versus-link rule (K monitors agreeing) is left to a consumer that collects verdicts; the verdict carries what
it needs.

### 5.3 Attribution (A10 §6, `stages.py::stage_attribution`)

At the moment Φ_slow turns S for `p`, at every later evaluation while it stays S, and at a re-baselining:

1. Candidate fields: those of the Φ_slow set whose CUSUM was **below its threshold at the onset** of the current
   suspicion (a field already alarming at onset is "alarm at onset" and does not attribute; `td_rule:
   below_at_onset`). LINKR means this monitor's link CUSUM to `p` (online; offline, A10 pools every monitor's).
2. Component per resource = the largest excess `φ_f − k_f` among its candidate fields since onset
   (`max_excess_phi`). Resource map (`confirm.yaml analysis.attribution.resources`): **cpu** {F2, F3, F4},
   **memory** {F5}, **disk** {F7 (, D7)}, **network** {F10, F11, LINKR}.
3. Named resource: the largest component if it exceeds the runner-up by at least `attr_margin = 1.0`; otherwise
   `unattributed`. In offline scoring an unattributed detection is wrong; memory episodes are correct only when
   memory is named; contention episodes score as disk.

The verdict reports the components so the campaign analysis can recompute attribution offline exactly as
`kt attribution` does; §7.2 checks the two agree on the archive.

### 5.4 Only Φ_stop may evict

Type-level: the core emits `StopVerdict` and `SlowVerdict` as distinct classes; the adapter's convict path accepts a
`StopVerdict` only (§6.2), and `SlowVerdict` has no field or method a convict path could consume. Protocol-level: in
convict mode a conviction is delivered to Cassandra's listeners exactly when Φ_stop's `interpret`-time value exceeds
the threshold and the pause guard allows; Φ_slow, φ_stale, attribution and re-baselining are logged and served over
HTTP and never reach `convict()`. The reason is Cassandra's own behaviour (§6.2): a convicted node that keeps
heartbeating is marked alive again within a gossip round, so a capacity verdict could only flap it.

### 5.5 φ_proc (computed, logged and served; reported only)

The proposal's early process-slowness verdict (`φ_time` rising while every capacity component is nominal and fresh)
is the September contradiction rule in new clothes. Decided (D9, 31 October): it is computed at every Φ_stop
evaluation as `φ_proc = φ_time` when Φ_stop's state is T, every node field of the target is T with evidence in the
last two intervals, and φ_stale is below `stale.k`; otherwise 0. It is a reported component with threshold `proc.k`
= 3 — it appears in every verdict and `sample` line and raises its own `transition`, it never enters Φ_slow and never
convicts. The campaigns record φ_stale and φ_proc on every pair: they are the staleness-aware corroboration the
paper evaluates.

### 5.6 Live detection time

The live detector sees an interval later than the offline replay does: the agent waits up to `hook.deadline_ms`
(3 s) for the host's work report, gossip delivers the signature in 1–3 rounds, and the capacity phase runs at the
next tick, so a live `T_D` adds about **2–4 s** on top of the offline value (the confirmatory test's F11 `T_D` of
6–7 s was measured offline on the interval grid). The peer-relative fields add up to one more interval at the
deadline of §1.5. The campaign analysis reports both the offline `T_D` (from the recorded intervals) and the live
`T_D` (from the verdict transitions), and the difference is a measured quantity, not a correction.

---

## 6. Cassandra integration

### 6.1 What Cassandra 4.1.9 offers (read from the sources on 30 October 2026)

| Need | Mechanism in 4.1.9 | Where |
| --- | --- | --- |
| Replace the failure detector | `cassandra.yaml` key `failure_detector` (default `"FailureDetector"`); a name without a dot is prefixed with `org.apache.cassandra.gms.`; the class is loaded by `FBUtilities.construct` (public no-arg constructor, on the server classpath — `lib/*.jar`) and becomes `FailureDetector.instance` | `config/Config.java:408`; `config/DatabaseDescriptor.java:1322` (`newFailureDetector = () -> createFailureDetector(conf.failure_detector)`), `:1379–1384`, `:1655`; `gms/FailureDetector.java:75` |
| The detector's contract | `IFailureDetector`: `isAlive`, `interpret`, `report`, `remove`, `forceConviction`, listener registration; the Gossiper registers itself as the listener at construction | `gms/IFailureDetector.java`; `gms/Gossiper.java:390` |
| When `report()` is called | on a newer generation or heartbeat version from gossip, and for a newly seen node | `Gossiper.java:1365, 1377, 1632` |
| When `interpret()` is called | once per endpoint per gossip round (1,000 ms) from `doStatusCheck` | `Gossiper.java:1103`; `intervalInMillis = 1000` at `:132` |
| What a conviction does | `Gossiper.convict(ep, phi)` → `markDead` (listeners' `onDead`, `InetAddress … is now DOWN`); hints, repair, streaming and `StorageProxy` consult `FailureDetector.instance.isAlive` (14 files) | `Gossiper.java:586–612` |
| What undoes it | the next applied state with a newer heartbeat version marks the node alive again: `markAlive` sends `ECHO_REQ` and `realMarkAlive` on the response (`… is now UP`) | `Gossiper.java:1620–1621, 1385–1420` |
| Carry extra state in gossip | `ApplicationState.X1 … X10` are reserved and unused in 4.1.9 (no reference outside the enum); `Gossiper.addLocalApplicationState(X1, VersionedValue)`; peers receive it through `applyNewStates` and every `IEndpointStateChangeSubscriber.onChange(ep, X1, value)` | `gms/ApplicationState.java`; `Gossiper.java:2118, 1638–1700, 1713`; `Gossiper.register` at `:464` |
| Size limits | `VersionedValue` value is a Java `String` written with `writeUTF` (≤ 65,535 bytes); no other gossip-specific cap; `internode_max_message_size` is far above | `gms/VersionedValue.java:328–350`; `config/Config.java:226` |
| Observing arrivals without being the detector | `EndpointState.getUpdateTimestamp()` (nanoTime of the last applied update) and `HeartBeatState.getHeartBeatVersion()`, polled (September `ShadowMonitor`, 25 ms) | `gms/EndpointState.java:174`; `gms/HeartBeatState.java` |
| JMX | `FailureDetectorMBean` (`getPhiValues`, `getAllEndpointStates…`, `setPhiConvictThreshold`), registered by the stock constructor under `org.apache.cassandra.net:type=FailureDetector`; `PendingHintsTable` tests `instanceof FailureDetectorMBean` | `gms/FailureDetector.java:88–92, 190–283`; `db/virtual/PendingHintsTable.java:82` |

**The September patch is unnecessary.** `cassandra-4.1-pluggable-fd.patch` adds a `-Dcassandra.failuredetector.class`
hook to a hard-wired `new FailureDetector()`; 4.1.9 already has the `failure_detector` configuration key. The
ansible role sets one line in `cassandra.yaml` and copies one jar into `lib/`. No rebuilt Cassandra tarball.

### 6.2 Shadow mode and convict mode

Both modes run the same class, selected by `-Dsigphi.mode=shadow|convict` (default `shadow`).

**Shadow (the campaigns).** Every `IFailureDetector` and `FailureDetectorMBean` method is forwarded to the inner
stock `FailureDetector`; the listeners the Gossiper registers are registered **on the inner detector**, so the stock
code convicts exactly as an unmodified node does, from its own arrival window and `phi_convict_threshold`. The
wrapper adds, per `report()` and `interpret()`, the synchronised call on the core's Φ_stop window and one enqueue
(timestamp, endpoint), and nothing else; the core's Φ_stop is thereby computed from the same instants as
Cassandra's and logged beside Cassandra's own φ (`getPhiValues`) for the agreement check. Nothing the core computes
reaches Cassandra. The alternative that does not name our class in `cassandra.yaml` — the September `-javaagent`
with the 25-ms poll of the endpoint table — stays available (§8 D1); it observes the same arrivals with up to 25 ms
of sampling error.

**Convict (one validation run).** The wrapper keeps the listeners itself. `report()` feeds both the inner detector
(so JMX φ values and logs continue) and the core's window; `interpret(ep)` does what `FailureDetector.interpret`
does with the core's window: apply the local-pause guard, compute `φ_time` at this instant, and if it exceeds the
threshold call `listener.convict(ep, φ)` on every registered listener. The inner detector has no listeners and
cannot convict. Φ_slow is logged and served; it is never consulted here. `forceConviction` is forwarded to the
listeners as the stock code does. Because the core's Φ_stop is the stock formula on the stock instants, the
validation run's convictions are expected to coincide with what the stock detector would have done; the run
measures that. Its one live setting is the **frozen** setting (§4.8, decided 31 October, D8).

In both modes the adapter publishes `X1`, consumes peers' `X1`, drives the core, and writes `trace.jsonl`,
`events.jsonl`, `oob.jsonl`, `echo.jsonl`, `overhead.jsonl` in the September formats (DATA_FORMATS.md), extended
with the new line kinds (`interp`, `sig`, `link`, `tick`, `work`, `rebaseline`, interval records), rotated hourly
and gzipped (§1.1). `overhead.jsonl` also carries the wrapper's `dropped_inputs` and `wrapper_errors` counters
(§1.4) and the agent's `hook_late` and `hook_absent` counts (§1.2).

**Deployment.** `lib/sigphi-cassandra-<ver>-all.jar` (shaded with the core), `cassandra.yaml:
failure_detector: io.sigphi.cassandra.SigPhiFailureDetector`, `jvm-server.options`: `-Dsigphi.mode=…
-Dsigphi.node=… -Dsigphi.nodemap=… -Dsigphi.agent=127.0.0.1:9116 -Dsigphi.model=/opt/sigphi/model.json
-Dsigphi.out=/var/log/sigphi`. The agent is a separate systemd unit started before Cassandra.

### 6.3 The five baselines on the same streams

| Baseline (ALGORITHM.md §3) | Input stream | Online source | Replay source |
| --- | --- | --- | --- |
| `timeout` | heartbeat arrivals | `onHeartbeat` (from `report()`) | `trace.jsonl` `hb` lines |
| `phi-cassandra` | heartbeat arrivals | same; also Cassandra's own `getPhiValues` logged for the check | same |
| `phi-normal` | heartbeat arrivals | same (Akka's pre-state rule kept) | same |
| `phi-oob` | out-of-band scrape of the target's `/metrics` (the nine September signals, served by the **agent**) every 5 s | `OobScraper` → `onScrape` | `scrape` lines / `oob.jsonl` |
| `iaso` | 1 Hz `ECHO_REQ` probes with a 100 ms deadline | `EchoProber` → `onProbe` | `probe` lines / `echo.jsonl` |

The September Java implementations (`Baselines.java`) are reused as they are (they pass the hand-value self-test and
the Python equivalence test, §7.5). SIG-φ's own capacity path uses the signature stream, which no baseline reads.

---

## 7. Tests

### 7.1 Unit tests (per part)

- **core/codec:** u16h encode/decode round trip on every code, the worked examples of §3.2, absent and age-15
  rules, version dispatch (2 → L34; any other value, including 1, → undecodable), length check (exactly 48
  characters), `dt` coding, stamp reconstruction across the wrap, the L34 byte layout against hand-packed vectors.
  The u12h code and the L26 layout exist only in the measurement harness of §3.5 and are tested there.
- **core/fields:** every field of §2 against fixtures exported from `fields.py` on the archive (100 intervals per
  node: `y`, `lnx`, `z`, `n`, `w`, `valid`), to 1e-12.
- **core/curves:** `predict`, `offset`, `in_range`, `winsorise` against `curves.py` on the frozen model's units
  for a grid of `lnx` (1e-12).
- **core/cusum:** `ℓ`, `G`, `φ`, armed/alarm against `cusum.py` fixtures including NaN holds, the adjacency rule,
  the Poisson and NB branches, `mu_min`, nearest-bin σ, the clip.
- **core/peer:** `peer_transform` fixtures (3, 2 and 6 valid peers), both scopes; the S-A2c publish-then-evaluate
  order on a scripted tick (a late signature must not change an already-published mean within the tick).
- **core/attribution:** A10 §6 cases: margin met, tie, alarm-at-onset exclusion, memory scoring.
- **core/schedule:** the phases of §1.5 on scripted input (heartbeats late, signature early; signature missing;
  peers late beyond `peer_wait_intervals`); the expected-node set (a node drops out after `peer_expect_intervals`
  silent intervals, a new node joins when heard); interval `g` is not evaluated when three of five expected peers
  are in, is evaluated when the fifth arrives, and is evaluated at the deadline with the peers present;
  `peers_used` is logged on every evaluation; Φ_stop's window never changes in phases 2–5.
- **core/stop:** `PhiCassandra` hand values (September) plus the pause guard; `interpret`-time evaluation equals
  the stock formula on recorded instants.
- **core/stale (S-A2a, S-A2b; the 31 October correction):** evaluation only at arrivals and held between them; a
  tick never changes it. Frozen setting: the baseline fitted on training ages (mean, SD, 99.9th-percentile age),
  no learning (the window stays empty); **a collector that stops is suspected within 2 minutes at k = 3; a single
  signature one interval late is not**; a collector suddenly a minute late is suspected at once; no baseline →
  absent. Learning setting: the pre-and-post gate (a value is not learned when the state before the arrival or
  after the evaluation is S) and the age cap (a value above the training days' 99.9th-percentile age is never
  learned, so the stopped collector is suspected here too; the uncapped window's flattening is pinned as the finding
  the correction fixes); the frozen baseline serves below `n_min` samples. The `k` procedure and the pooling of
  pairs; `calibrate-stale` on a recorded trace feeds `meta.stale`, and the core's frozen setting then catches a
  stopped agent (heartbeats continue, signatures stop) with Φ_stop untouched. The September scenario of §7.5
  produces no stale transition.
- **core/learn and shadow (S-A3a, S-A3b):** the tripping sample is not learned; samples during a suspicion go to
  the shadow and not to the live baseline; a trusted evaluation clears the shadow; the drift cap binds.
- **core/rebaseline (S-A3c–f):** scripted 600-s suspicions: no adoption when Φ_stop or φ_stale is S, or when no
  field has `n_min` samples; adoption shifts only bins with `n_bin` samples by the median; **only fields in state S
  at the tick are adopted and every other field's shadow is cleared without adopting** (a healthy field with a
  full shadow keeps its offsets); **a count bin with `Σ n = 0` is skipped**; **a suspicion carried only by LINKR of
  `m>p` is re-baselined on the link's own shadow**; `G` reset and the current interval re-evaluated; the record
  holds attribution and old/new levels; Φ_stop's and φ_stale's windows unchanged; after adoption a further
  worsening alarms again and a return to health does not.
- **agent:** `records_to_intervals` port against `ingest.py` on the archive; `parse_ss` fixtures; hook protocol
  (missing `work`, late `work`, second connection refused, reconnect, refusal to bind the hook to anything but
  `127.0.0.1` and the HTTP port to anything but the internode address); **absent, never zero**: a missing or
  unmatched `work` yields the absent code for `req` and absent F2/F3/F5 inputs, a counter the agent cannot read
  yields absent, a true zero delta yields zero; invalid interval when the PID changes; the `hook.deadline_ms`
  parameter, `late_ms` logged on every `work` line, `hook_late` and `hook_absent` counted and served; trace
  rotation and gzip.
- **cassandra:** compile against `cassandra-all:4.1.9`; a fake `GossipView` run as in September (3 peers, one
  degrading); the wrapper forwards every `IFailureDetector`/MBean method in shadow mode (mock inner detector); in
  convict mode `SlowVerdict` cannot reach `convict()` (compile-time: the method takes `StopVerdict`); every core
  input is written to the trace in consumption order; **robustness**: with the core thread stopped, 10× the queue
  capacity of inputs are offered from a gossip-like thread and every call returns within the test's time bound,
  the excess is dropped and `dropped_inputs` equals the excess; with a core that throws on every call, every
  wrapper method returns the stock result and `wrapper_errors` counts each call; nothing propagates.

### 7.2 Equivalence test: Java core replays the confirmatory archive with the frozen model

**Inputs** (all on the laptop): `killtest/results/confirm/raw/` (287 files for d01 alone; 2.7 GB in all, git-ignored,
present), `results/confirm/runner/dedicated/steps.jsonl` and `repairs.jsonl`, `results/confirm/hosts.json`,
`capacity-dedicated.json`, `work/config.json` (the frozen configuration), `work/frozen/model.json` (frozen 23
October 2026 16:50 UTC at commit `aa4e585`, SHA-256 in `model.sha256`), and the faults file of day 11.

**Reference:** a Python harness (`sigphi/tests/ktlib_reference.py`) that calls ktlib exactly as `judge_field` and
`stage_faults` do — `PartSet`, `residuals(point, winsorise=False)`, `unit_series`, `cusum_path`, `excursions`,
`_fault_field`, `stage_attribution` — and writes per unit and interval: `g, bin, valid, y, lnx, e, e_rel, ell, G,
phi, alarm`, plus per field the excursion counts at k = 2, 3 and at the frozen `k`, plus per episode `td_unit`
and the attribution rows. The method is the one validated on 30 October (§3.5): on days 7–10 it reproduces the
verdict stage's own alarm and excursion counts for every node field.

**Subject:** `replay-raw` (§1.1) on the same inputs, days 7–10 and day 11.

**Pass criteria (exact path, no codec):** residuals equal to 1e-9 relative; `ℓ`, `G`, `φ` equal to 1e-6; alarm
sets identical (same `g`); excursion counts identical to `work/stages/verdict.json`'s and the harness's; per-episode
`T_D` (`td_unit`) identical for all 22 episodes; the named resource per episode identical to
`work/stages/attribution.json`; the same for the link fields LINK and LINKR. Any difference fails the test.

**Pass criteria through the codec (`--through-codec`, L34):** the same comparison after encoding each interval into
the signature and decoding it, judged against the acceptance table of §3.5: F11's alarms and all 22 attributions
identical and its largest |Δφ| ≤ 0.05; every other field's largest |Δφ| within its line, alarms identical except
grazing ones, k = 2, 3 counts within 1. The test prints the largest error per field, the differing alarms with the
exact path's φ at each, and the moved bins. L34 is expected to pass (§3.5 measured it on days 7–10). The rejected
L26 is not re-run; its numbers are the 30 October measurement in §3.5.

### 7.3 Agent against kt_collector on the same machine

`kt_collector.py` accepts `proc_root`, `sys_root`, `cgroup_root` and `ss_bin` overrides. The test builds a
synthetic `/proc` tree (`stat`, `vmstat`, `diskstats`, `net/dev`, `net/snmp`, a fake PID with `stat`, `io`,
`task/*/{comm,stat,schedstat}`, `/sys/block/dm-0/slaves/loop0`) advanced by a script at every boundary with known
deltas, and an `ss` stub printing a fixed socket table that changes per boundary. Both the collector and the agent
run against it for 12 boundaries with a stub host that sends `work` (and withholds it for two boundaries). Pass:
the agent's decoded signatures (through `replay-raw`'s interval builder on the collector's records) equal the
collector-derived intervals exactly for every integer counter delta, `dt`, `ok` and link rows; the codes equal
`encode()` of those deltas; the two withheld boundaries carry the absent code for `req`, not zero. Then, on this
machine for 30 minutes against a real Java process as the host, the two processes' records are compared boundary
by boundary: identical PID, devices, `ok`, and counter deltas equal within the activity of one second (reported,
not asserted).

### 7.4 Local three-node Cassandra test (no cloud)

Three Cassandra 4.1.9 instances on `127.0.0.1`, `127.0.0.2`, `127.0.0.3` in the `sigphi-kt` container (15 GB RAM,
12 CPUs, Java 11 installed on 30 October; loopback aliases bind), 1 GB heap each, `failure_detector` set, the
adapter jar in `lib/`, one agent per node on distinct hook and HTTP ports and with the node's PID given by the
host's `hello`. Because the three share one kernel, their system-level fields are the same numbers; the test
checks plumbing, not statistics, with a tiny synthetic model (one bin, generous `h`). Checks:

1. `nodetool gossipinfo | grep -c X1` → 3; the values are 48 characters ending in `==` and change every 10 s;
   `events.jsonl` has `sig` arrivals from both peers on every node within 3 s of the boundary.
2. Hook: `work` messages every boundary; the agent's `sig` carries `req` equal to the MBean counts the test reads
   itself; one dropped `work` → `req` absent (not zero), no evidence, no transition.
3. Shadow mode: `system.log` UP/DOWN lines identical to a run with the stock detector under the same scripted
   `kill -STOP`/`-CONT` sequence; the core's Φ_stop transitions coincide with Cassandra's within one gossip round.
4. Convict mode: `kill -STOP` of one node → Φ_stop S and `… is now DOWN` within the stock detection time; `-CONT`
   → UP; a capacity fault (the node's process CPU-throttled with `cpu.max`, or `req` inflated by the stub) → Φ_slow
   S with the expected resource, **no** DOWN in `system.log`, `nodetool status` stays UN. **Under the `cpu.max`
   throttle the hook's lateness is measured**: the distribution of `late_ms` over at least 30 minutes (median, 99th
   percentile, maximum, share above 3,000 ms) is recorded in `sigphi/LOG.md`, together with the resulting
   `hook_late` count; it is the first datum for the deadline's value.
5. Agent stop/start: φ_stale rises on the peers at heartbeat arrivals, no other transition; reconnect within 2 s.
6. With `rebase.enabled` and a 60-s `t_rebase_s` for the test: a sustained synthetic shift is adopted once, the
   `rebaseline` record is written, and the node returns to trusted.

### 7.5 The September tests, as run on 30 October 2026 (JDK 11.0.32.1, Maven 3.8.7)

`detector/sigphi-core`: `mvn package` — JUnit `CoreTest`: 3 tests, **1 failure** (`replayProducesTransitionsAndSamples`,
line 53: the first `sigphi` transition is a stale-component false alarm, `"stale": 46.12`, `"attribution":
"unattributed"`, at the tick 1 s after an arrival, because the stale window learns `ln(1 + 200 ms)` at arrivals and
is queried with 1,160 ms at ticks; the cpu jump is then correctly attributed at `t = 45 s`); `SelfTest`: 69 checks,
all ok. `analysis/tests/test_replay_equivalence.py` with the fresh jar: 2 passed. The failure is exactly what
**S-A2a** corrects; the new core implements S-A2a (§3.4) and the failing scenario becomes a unit test of it
(§7.1, core/stale). It is not fixed in `detector/`.

### 7.6 Live verdicts equal replayed verdicts

On the three-node cluster of §7.4 (and on every campaign node afterwards, as the agreement check): run for one
hour in shadow mode with `--record-intervals`; then `replay-trace --trace <node dir>` with the same model and
configuration into a fresh core; pass when the replayed `events.jsonl` is **identical line for line** to the live
one (`sample`, `transition`, `rebaseline` and interval records), for the frozen setting and for the learning +
S-A3 setting. Then replay the same trace under the *other* setting to show that any setting can be replayed from one
recording. A single differing line fails the test and names the first divergent input.

---

## 8. Open decisions, each with a recommendation

Decided by the author on 30 October and no longer open: the hook binds to `127.0.0.1` only (§1.2); `req` is kept
exactly as kt_collector counted it (§1.2, §2.1); φ_stale's threshold is calibrated on each campaign's own training
days (§3.4); Java 11. **Decided on 31 October:** D3 (the 34-byte format is the only one implemented and deployed;
L26 kept as the measured and rejected alternative), D8 (campaign nodes and the convict-mode validation run live with
the frozen model; primary analysis frozen, secondary analysis a replay with online learning and S-A3 on), D15
(Φ_stop keeps Cassandra's `MAX_INTERVAL` rule unchanged with no extra gate; S-A2b applies only to the windows SIG-φ
learns itself, φ_stale). **Approved as recommended on 31 October (review of revision 3):** D1 (a) the wrapper; D5
`peer_wait_intervals` = 1, with the expected-node rule of §1.5; D6 (a); D9 φ_proc reported only (computed, logged
and served); D12 (a), with the adopt-only-suspected rule of §4.6; D14 add `clk_tck` and `stale` at the freeze,
but only once the campaign protocol is written — until then the core defaults `clk_tck` to 100 when the model lacks
it; D16 30 and 6 as the defaults the protocol starts from. Still open: D7 (recommendation changed below). Their
rows stay below with the reasoning.

| # | Decision | Options | Recommendation |
| --- | --- | --- | --- |
| D1 | How the adapter runs in **shadow** mode | (a) the `failure_detector` wrapper forwarding to the stock detector; (b) September `-javaagent` + 25 ms poll, stock detector untouched | **(a)**: exact `report()`/`interpret()` instants (the agreement check needs them), one deployment for both modes, no patch. If the protocol's reviewers read "no effect on Cassandra" as "stock class named in the yaml", (b) is a drop-in; keep both behind `-Dsigphi.hook=fd\|agent`. |
| D2 | Hook transport | (a) TCP on `127.0.0.1:9116`, JSON lines; (b) Unix socket via `junixsocket` (native library); (c) named pipe | **(a)**: Java 11 has no Unix-domain sockets (they arrived in Java 16); one dependency fewer; the loopback-only bind is decided. |
| D3 | **Signature layout** | (a) **L34**: 14 × 16-bit u16h + millisecond `dt`, 34 bytes raw, 48 base64 characters padded, gossip key `X1`, version 2; (b) **L26**: the proposal's 26 bytes with 12-bit u12h fields and 50-ms `dt` | **Decided 31 October: (a) is the only format implemented and deployed; (b) is kept in §3.3 as the measured and rejected alternative.** Reason (§3.5): L26 moves 0.85 % of load bins and changes the alarms of every alarming field (F11 4 of 518 with errors up to 0.31 φ; F7 21 of 95; F3 28 of 70; F5 18 of 133; F2 4 of 87; F4 1 of 30); L34 leaves every field's alarms unchanged except three threshold-grazing ones and keeps F11 within 0.011 φ. The cost is 12 more bytes per node per 10 s; the proposal's stated bound (B = 26) becomes 34 bytes. |
| D5 | Peer wait | `peer_wait_intervals` = 1 vs 0 | **Decided 31 October: 1**, with the rule of §1.5: evaluate when every expected node has sent the stamp or at the deadline, never merely when `peer_min` peers are in (ktlib's peer mean uses all valid peers; fewer peers means a noisier mean than the fitted `σ_u`); `peer_min` = 3 stays the minimum at the deadline; `peers_used` is logged. |
| D6 | Load bin when the host is silent | (a) no bin, no evidence for the node (ktlib); (b) fall back to a bin from `busy_cs` | **Decided 31 October: (a)**: anything else changes what the frozen model means; report `hook_silent` loudly instead. |
| D7 | `x100` for a campaign | (a) `kt-calibrate` on day 1 as in the tests; (b) the training days' 95 % blocks / 0.95 (ktlib's fallback); (c) `kt-calibrate` **after the burn-in**, with the registered criterion | **(c)**: the confirmatory test's lesson — day 1's value (9,145 op/s) saturated the cluster at 80–95 % and was re-derived to 4,572.30 (deviation `dbf6f47`); calibrating after the burn-in measures the cluster the training days will see. (b) stays the documented fallback and must be logged as such. |
| D8 | **Learning in campaign 1** | which setting of §4.8 runs live and which analyses are pre-registered | **Decided 31 October, as recommended: campaign nodes run live with the frozen model, and so does the convict-mode validation run; the pre-registered primary analysis is frozen; the secondary analysis is a replay of the same traces with online learning and S-A3 on (`drift_rate`, `tau_s`, `t_rebase_s`, `n_min` declared in the protocol).** Shadow mode does not change Cassandra's behaviour, so the live setting only decides what is logged, and every setting can be replayed exactly from the trace (§1.1, §7.6); Φ_stop is unaffected by learning either way. |
| D9 | φ_proc | include as a reported component (threshold 3) or leave out | **Decided 31 October: include, reported only** — computed, logged and served on every pair, never in Φ_slow, never a convict input (§5.5). |
| D12 | "Replace with the shadow" for bins without `n_bin` samples | (a) leave their offsets unchanged (§4.6, the author's example); (b) give them the nearest estimated bin's shift (ktlib's rule for missing σ bins) | **Decided 31 October: (a)**, with the rule that only fields in state S at the tick are adopted (§4.2, §4.6): it adopts only what was observed; the cost is a possible second alarm, 600 s later, when load moves into a bin the suspicion never visited while the fault persists — which the record then shows. (b) assumes a load-independent shift, which T2 denies for latency and waiting fields. |
| D14 | Where the model's `clk_tck` and `stale` (φ_stale's frozen baseline and `k`, §3.4) come from | add `meta.clk_tck` and `meta.stale` at the freeze vs assume 100 and a fixed `k` | **Decided 31 October: add at the freeze, but only once the campaign protocol is written** (two lines in `stage_freeze`, recorded then as a change to ktlib). Until then the core defaults `clk_tck` to 100 when the model lacks it (the archive's value) and takes `stale.k` from its configuration. |
| D15 | S-A2b for Φ_stop | (a) keep Cassandra's window exactly (`MAX_INTERVAL` excludes the crash-and-restart gap; a generation change clears the window); (b) add the pre-and-post trust gate to Φ_stop's window as well | **Decided 31 October: (a).** Φ_stop keeps Cassandra's own interval rule unchanged, with no extra gate, so Φ_stop is exactly the stock φ-accrual and its QoS is identical by construction; the stock rule already never learns a crash gap. S-A2b applies only to the windows SIG-φ learns itself — φ_stale (§3.4, §4.2). |
| D16 | `n_min` and `n_bin` of S-A3c/d | 30 and 6 (defaults) vs other values | **Decided 31 October: 30 and 6 as the defaults the campaign protocol starts from**: half of a 600-s window with evidence, and ktlib's own minimum per curve bin. |

---

## 9. Reuse of September code, and the layout of `sigphi/`

| September piece (`detector/`) | Reuse | How |
| --- | --- | --- |
| `Baselines.java` (timeout, phi-cassandra, phi-normal, phi-oob, iaso), `NormalAccrual`, `Numerics` | yes | copied; `PhiCassandra` plus the pause guard becomes Φ_stop; `NormalAccrual` serves φ_stale's window |
| `Replay.java` schedule and I/O, `Json.java`, `Events.java`, `JsonlWriter` | yes | copied; `replay-raw` keeps the §0 schedule, `replay-trace` replays in recorded order; new line kinds added |
| `Detector.java` state machine, `Detectors` factory | partly | the baselines keep it; the capacity path has its own per-field state (§4) |
| `PeerRegistry.java` | adapted | from per-resource φ medians to per-interval residual means (§2.3), published before evaluation (S-A2c) |
| `SelfTest.java` style (dependency-free hand values) | yes | the core's self-test mirrors ktlib fixtures |
| `Signature.java` (28-byte codec) | no | replaced by the L34 codec; the base64 and absent conventions are kept |
| `SigPhi.java`, `SigPhiRel.java` (window design) | no | ALGORITHM.md §4 is not implemented |
| `SignatureCollector.java` (1-s nine signals) | partly | the nine signals move to the agent's `/metrics` for `phi-oob` |
| `CassandraGossip`, `GossipView`, `NodeNames`, `ProcReader`, `OobScraper`, `EchoProber`, `OverheadRecorder`, `HttpEndpoints`, `SigPhiRuntime` bootstrap | yes | copied into the adapter; `publishX1` takes the base64 string; `ShadowMonitor` kept behind D1 (b) |
| `SigPhiFailureDetector.java` | rewritten | becomes the wrapper of §6.2 (inner stock detector, two modes, MBean delegation, synchronised Φ_stop window) |
| `cassandra-4.1-pluggable-fd.patch`, `api-stubs/` | no / yes | the patch is unnecessary (§6.1); the stubs grow by the few classes the wrapper touches, for the offline compile check |
| `killtest/node/kt_collector.py` | yes | the agent is a copy with the signature builder, link table and hook added |
| `killtest/ktlib/analysis/*` | yes, unchanged | training, freeze, verdicts, the equivalence reference; the only changes proposed are D14's two freeze lines |

Layout:

```
sigphi/
  SPEC.md                 this document
  LOG.md                  what was done, with dates, versions and results
  core/                   Maven module sigphi-core (Java 11, no dependencies): io.sigphi.core
                            codec/   Signature (L34), U16h
                            fields/  Interval, Fields (F2..F11), Links
                            model/   Curve, ContModel, CountModel, ModelFile
                            accrual/ Cusum, StopWindow (Φ_stop), StaleWindow (φ_stale), PeerRegistry
                            verdict/ Core, StopVerdict, SlowVerdict, Attribution, Shadow, Rebaseline, Learn
                            replay/  ReplayRaw, ReplayTrace, Records (kt_collector reader)
                            baselines/ (September)
  agent/                  sigphi_agent.py (+ sigphi-agent.service, config example), tests/
  cassandra/              Maven module sigphi-cassandra (cassandra-all 4.1.9 provided): io.sigphi.cassandra
  tests/                  equivalence harness (Python, imports ktlib; the §3.5 scripts become ktlib_reference.py and
                          keep the u12h/L26 model of the rejected layout for the record), fixtures, synthetic /proc tree
  local3/                 scripts for the three-node loopback cluster (§7.4)
```

Build: `mvn -q package` in `core/`, then in `cassandra/` (shaded `-all.jar`); the agent needs Python 3.8+ only.
The Maven build must not touch `detector/` (its `target/` jar is tracked in git).

---

## Changes

**30 October 2026, revision 2 (before any code), after the author's review of revision 1.** (1) The 22 September
detector amendments are named S-A2 and S-A3 throughout; their authoritative text is quoted in §4.2 with the
translation of every item to the curve design. (2) §3.4 rewritten: φ_stale is evaluated at heartbeat arrivals and
held (S-A2a), its window learns arrival-time ages under the pre-and-post gate (S-A2b), its threshold is calibrated
on each campaign's own training days; §1.5 restated as the two-phase tick (S-A2c, publish then evaluate). (3) §4
restructured: the live baseline's trust gate (S-A3a), the shadow baseline (S-A3b), re-baselining with the three
conditions, the per-bin median replacement rule, the record and its consequences (S-A3c–f), and the two settings
(frozen; learning + S-A3). (4) Exact replay: the adapter records every core input in consumption order, including
`interp`, `tick` and `work` lines; `replay-trace` replays in recorded order; new test §7.6 (live verdicts equal
replayed verdicts). (5) Codec: the equivalence test runs through the codec with a per-field acceptance table (§3.5,
§7.2); the measurement of 30 October added, which showed the 26-byte 12-bit layout changes the frozen alarms
(F11: 4 of 518) while 16-bit fields with millisecond `dt` do not; a 34-byte layout L34 specified and recommended
(D3), the 26-byte layout kept as L26 with version 1. (6) Hook bound to `127.0.0.1` only; absent, never zero, when
the host stops reporting; agent tests added. (7) `req` kept exactly as kt_collector counted it (D4 closed); D10,
D11, D13 closed; D8 restated as primary/secondary analyses; D12, D15, D16 added for the S-A3 translation choices.

**31 October 2026, revision 3 (before any code): the author's decisions recorded.** (1) D3: the 34-byte format
L34 (16-bit u16h fields, millisecond `dt`, gossip key `X1`, version nibble 2, base64 padded to 48 characters) is the
only format implemented and deployed; L26 stays in §3.3 as the measured and rejected alternative with the §3.5
table as the reason; every statement of the size updated (§1.2, §3, §7.1, §7.2, §7.4, §9); version 1 is no longer
reserved. (2) D8: as recommended — campaign nodes and the convict-mode validation run live with the frozen model,
primary analysis frozen, secondary analysis a replay with online learning and S-A3 on (§4.8, §6.2). (3) D15: Φ_stop
keeps Cassandra's own `MAX_INTERVAL` rule unchanged with no extra gate, so it is exactly the stock φ-accrual with
identical QoS by construction; S-A2b applies only to the windows SIG-φ learns itself, φ_stale (§4.2, §5.1). (4) The
codec measurement (§3.5) now names the frozen model file's SHA-256 and relates `aa4e585` (the commit the freeze ran
on) to the registered freeze commit `ed2f42f` that committed the model.

**31 October 2026, revision 4 (before any code): the author's review of revision 3 applied.** Approved as
recommended: D1 (a), D5 = 1, D6 (a), D9, D12 (a), D14 (deferred to the campaign protocol; `clk_tck` defaults to
100), D16; the rest of the spec approved as written; D7's recommendation changed. Fixes: (1) peer means (§1.5, D5):
interval `g` is evaluated when every node expected for `g` has sent the stamp or at the `peer_wait` deadline, not
when `peer_min` peers are in; `peer_expect_intervals` added; `peers_used` logged. (2) Late work reports (§1.2, §5.6,
§7.4): the hook deadline is a parameter (`hook.deadline_ms`, default 3,000); each report's lateness logged;
`hook_late` and `hook_absent` counted, served and written to the campaign metrics; the live `T_D` adds the wait plus
gossip delivery (about 2–4 s on top of the offline 7 s); the local test measures the lateness under the `cpu.max`
throttle. (3) Re-baselining adopts only the fields in state S at the tick and clears every other shadow; count bins
with `Σ n = 0` are skipped; recorded as a translation choice of S-A3d (§4.2, §4.6, tests). (4) LINK and LINKR of
`m>p` get shadows per link and are adopted under the same rules (§4.5, §4.6). (5) D7: `kt-calibrate` after the
burn-in with the registered criterion (the confirmatory test's 9,145 → 4,572.30 lesson, deviation `dbf6f47`),
§2.7. (6) φ_stale: `stale.k` calibrated to a target false-alarm rate per pair (budget `stale.target_fa_per_pair_week`,
default 1/9), not to zero excursions; its membership in Φ_slow is the switch `stale.in_phi_slow`, off by default;
φ_stale and φ_proc are computed, logged and served in every setting (§3.4, §4.8, §5.2, §5.5). (7) Wrapper
robustness (§1.4, §6.2, §7.1): a bounded queue that drops and counts when full, every exception caught and counted,
tests for both. (8) `trace.jsonl` and `events.jsonl` rotated hourly and gzipped (§1.1); the agent's HTTP port bound
to the internode address only (§1.2); §1.6 "Beyond Cassandra" added.

**31 October 2026, after the step-2 checkpoint (the core library up to the equivalence test, commits `1e1f088` …
`6f232c7`): two records, no rule changed.** (a) Through the L34 codec on the confirmatory archive, LINK
(report-only, outside Φ_slow) misses the k = 2 excursion-count line of §3.5 by one — 2,423 exact → 2,425 codec,
the line allowing ±1 — with the two extra excursions at exact φ 2.0000 and 2.0006. The line stays as written; the
miss is on record (LOG.md). Every other carried field met its line; F11's alarms, levels (0.011 φ) and all 22
attributions were unchanged; D7 is not carried. (b) The comparison script's grazing rule was refined after the
first codec run: as first written, a differing alarm was grazing when the exact path's φ was within 0.1 of k at the
same interval; as refined, within 0.1 of k or k − 1 at any interval within three of it (a crossing that moved by a
few intervals), and D7 is reported as not carried rather than failed. Under the first rule LINK failed the alarm
line as well as the k = 2 line (2 differing alarms, 1 grazing); under the refined rule only the k = 2 line. No other
field's verdict changed; F11 and LINKR had no differing alarms and are unaffected either way. The exact path is
unaffected by both.

**31 October 2026, after the step-3 checkpoint (the core library finished, commits `ebde216` … `2998dd2`): φ_stale
corrected, and the implementation choices of step 3 accepted.** (1) **§3.4, a correction found by simulation.** As
written in revision 4, φ_stale's window learned every arrival-time age under the pre-and-post gate alone, so a
collector that stopped produced ages growing by a second per heartbeat that the window followed: φ peaked near 2 and
decayed, and the stopped collector was never suspected at any calibrated `k ≥ 3` (the step-3 log's table). Adopted
by the author: in the frozen setting φ_stale's baseline is frozen like every other baseline — the mean and SD of
`ln(1 + age)` and `stale.k` are estimated on the training days and stored in the model's `meta.stale` at the freeze,
with no online learning; in the learning setting the window may learn only ages within the healthy range (at most the
training days' 99.9th-percentile age), so a stopped collector's growing ages are never learned. Unit tests (§7.1):
with a frozen baseline a collector that stops is suspected within 2 minutes at `k = 3`, and a single late signature is
not. Also changed: §1.1 (configuration rows `stale.mu`, `stale.sd`, `stale.age_max_ms`; the model's `meta.stale`;
the `calibrate-stale` replayer; the state), §4.1 (`meta.stale` replaces `stale_k`), §4.2 (S-A2b's translation names
the learning setting), §8 D14. (2) **Implementation choices accepted** (the step-3 log), with the text made to match
where it differed: count fields learn `ln((n + 1) / (μ₀ + 1))` (§4.4); after an adoption the shifted newest residual
becomes the next innovation's predecessor and `G` stays 0, while a count field's increment is reapplied (§4.6, which
had said to drop `e_{g−1}`); a `rebaseline` record at every execution of the three conditions (§4.6); the learning
gate includes φ_stale's state (§4.4); the `partial` flag of the early verdict (§1.1, §1.5).

**31 October 2026, after the step-4 local test (SPEC §7.4 and §7.6 run on the loopback three-node cluster; LOG "Step
4b"): records and one deviation, no rule changed.** (1) **Deviation from §7.4 check 4:** the CPU throttle was a
SIGSTOP/SIGCONT duty cycle (`sigphi/local3/throttle.py`, duty 0.2, period 100 ms — `cpu.max`'s period and quota applied
by signals), because the test container's cgroup v2 filesystem is read-only; the hook's lateness under it over 1,800 s:
186 boundaries, median 57.1 ms, p99 107.6 ms, max 270.4 ms, none above 3,000 ms, no absent boundary, `hook_late`
unchanged (the first datum for `hook.deadline_ms`). (2) **Check 3's comparison** of the shadow and stock runs collapses
consecutive identical `is now DOWN|UP` states before comparing, a rule adopted after the first full run: the stock
Gossiper logs one UP per ECHO response and a node resumed after a 40-s pause answers 17–26 queued requests at once, a
count that varies. Under the comparison as first written (raw line counts) the check failed (c1 43 against 40 lines,
c2 31 against 43); under the collapsed comparison it passed (DOWN 18.6/18.2 s after the STOPs in shadow against
19.1/18.3 s in stock, UP within a second of CONT on both; the core's Φ_stop within −4 … +929 ms of Cassandra's lines).
(3) **Check 4's "expected resource"** with the `req` stub: halving `req` shifts every per-request field, so cpu (F2)
alarms first and memory (F5) 40–90 s later; the check passed on the resource of the first alarm (cpu, 140 s) when the
fault was applied from a trusted state; the first attempt met a verdict already S from the restart's retransmissions.
(4) **Check 6** was passed after a correction of the §7.4 test tool, not of the core: `FlatModel` had pooled each
signature's own arrival age for φ_stale's baseline instead of the heartbeat-time ages of §3.4, so φ_stale flapped on
every pair and adoption was refused under S-A3c as specified; the tool now forms the ages as `StaleWindow.onArrival`
does. The check's criterion is one adoption per field (the stub shifts several fields), the record written, the node
trusted again. (5) **§7.6 passed** on one hour of shadow mode (73,693 live event lines identical to the replay of the
trace, frozen setting; the learning + S-A3 replay of the same trace runs and differs), after two defects of the core's
`JsonlWriter` found by this test were fixed: no flush before a 64 KB buffer filled (now a sync flush at most once a
second) and a rotation keyed on the record's time that could go backwards and replace a closed hour's file with a
late record alone (now forward-only); both have unit tests. Checks 1, 2 and 5 passed as written. The loopback cluster's
artefacts (one kernel: identical system-level fields, every agent's own-IP set {127.0.0.1}, the shared `ss` table) are
listed in the LOG; they do not exist on the campaign nodes.

**3 November 2026, after the independent review (`REVIEW-sigphi.md`, commit `ae1edaa`): the fix round. Nine changes of
the implementation and three records; no decision rule changed.** (1) **Writers (§1.1; review finding 1, high).** The
adapter's `trace`/`events` files are named by their first record's UTC time to the second (the collector's own rule,
"`<UTC start>`"), never by the hour: a writer lifetime has files of its own, a file is created `CREATE_NEW` (a same-second
collision gets a `-2`, `-3` suffix), closing never renames over an existing file, a dead writer's `.part` is recovered to
`.jsonl.gz` as it stands when the next writer starts, and the plain `oob`/`echo`/`overhead` files are opened for append.
A JVM restart inside an hour, clean or after a `kill -9`, therefore loses nothing but the last second before a kill; the
replayer reads a recovered file to its cut. The first version named files by the hour and a restart truncated and then
replaced the hour's earlier file. (2) **Φ_stop's clock (§1.4, §5.1, §6.2; finding 2).** The synchronous window is fed
from the clock the stock detector reads, `MonotonicClock.Global.preciseTime` (nanoseconds, monotonic), with Cassandra's
constants in ns — the `nowNanos` of the §1.4 table, which the first version had taken from the wall clock in
milliseconds. Every enqueued `hb`/`interp` input and its trace line carry both the wall-clock millisecond label `t` and
the monotonic instant `tn`; the core thread's Φ_stop and `replay-trace` run on `tn`, so the logged Φ_stop is the
synchronous one on the same instants. A `replay-raw` trace has no `tn` and uses the millisecond instant scaled by 1e6;
a state file's stop windows hold instants of their own JVM's clock and are not meaningful across a restart (the stock
detector starts cold too). (3) **The guard's start and the φ handed to listeners (§5.1, §6.2; finding 6).** The
trace's first line is `init` (`t`, `tn`: the wrapper's construction instant) and both the synchronous and the core
thread's `lastInterpret` start there, as `FailureDetector.java:60` (`lastInterpret = preciseTime.now()`); a first
interpret more than `max_local_pause` after construction trips the guard, as in the stock class. In convict mode the
listeners receive the unscaled `t / mean`, as `FailureDetector.interpret` passes it (Cassandra uses it only in
`GossiperDiagnostics` and a debug log). (4) **The shadow's gate (§4.5; finding 3).** The shadow is filled by evaluations
that leave Φ_slow's state S and cleared by any that leaves it T, on Φ_slow's state alone as §4.5 says; the live baseline's
admission (§4.4) and the adoption (§4.6) keep their gates on Φ_stop and φ_stale. The first version had used the
three-state learning gate for the shadow as well, so healthy residuals observed while Φ_stop or φ_stale was S entered
the shadow and were not cleared. (5) **`hook_silent`, `agent_down`, `late_source`, `remove`/`forceConviction` (§1.2,
§1.4, §3.4; finding 4).** Implemented: `hook_silent` is a transition of the monitor itself after two consecutive
boundaries whose signature carried no work report, cleared at the next matched boundary; `agent_down` is a transition
of the monitor when the agent link drops and when it returns; both are recorded as core inputs (trace lines `hook`,
`agent_link`) so the replay reproduces them, and their counts are served in `/status` with `late_source` (signatures
with an age nibble of 2 s or more on a present resource). `remove(ep)` drops the target's Φ_stop window and nothing
else — what the stock `FailureDetector.remove` does (`arrivalSamples.remove(ep)`), and the Gossiper calls it on every
generation change of a peer, before the first report of the new generation, so a restarted peer keeps its capacity state
and φ_stale in the monitor (the first fix of this round dropped the whole target and the local re-check showed every
restart erasing the monitor's CUSUMs for it); a `remove` transition is written. `forceConviction(ep)` (the Gossiper's
`markAsShutdown`) flags Φ_stop S until the target's next heartbeat, as the Gossiper's `isAlive` stays false until the next
applied state (`stop` transition, scope `forced`); both are trace lines. The §1.4 table's "drops/flags" reads as this. (6) **No name resolution on gossip threads
(finding 5).** An endpoint outside the nodemap is named by its address text; the synchronous window and the convict
listeners are keyed by the endpoint itself, never by a name two endpoints may share. (7) **The agent's `/health`
(§1.2; finding 7)** reports the raw writer's real dropped-line count. (8) **Defaults (§1.1; finding 8).** `peer_min`
defaults to 3 when the configuration says nothing (ktlib's 1 was the kill test's). Kept and recorded: when neither the
model (`meta.stale.k`) nor the properties (`-Dsigphi.stale_k`) give `stale.k`, the core uses 8.0 — only the threshold
of a component that is absent anyway in the frozen setting without a baseline, and the local test's flat model carries
its own `k`. (9) **Re-baselining, a translation choice recorded (§4.6; finding 9).** A suspected field whose shadow
holds `n_min` samples in total but no load bin with `n_bin` is **not adopted**: its shadow is cleared, its CUSUM and
state are kept, and it appears under `cleared` in the record. (§4.6 as written would reset the CUSUM with every offset
unchanged, a silent alarm reset; the code's choice was made at step 3 and is recorded here.) Records: the core's test
count at the step-4b checkpoint was 57, not 60 (finding 10; the LOG entry of 3 November corrects it); the step-3
archive check's "live schedule reproduces ktlib's arithmetic on real data" was on the FA-set rows with every node
present (the deadline, the partial path and the evaluate-alone case have unit tests only); the live attribution path
(`Core.attribute`) is unit-tested only, the archive comparison covers the batch path. Tests added for every change:
`JsonlWriterRestartTest` (4), `StopDetectorTest` (+2), `TraceStateTest` (+1 and the new input lines), `AdapterInputsTest`
(3), `LearningRebaseTest` (+1), `ConfigTest`, `WrapperTest` (+2), `AdapterEventsTest`, the agent's dropped-count test;
each failed on the code before its fix. The local re-check of the same day is in the LOG.
