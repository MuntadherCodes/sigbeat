# SIG-φ as three standalone parts — design specification

Status: design only, written 30 October 2026 from the decision Fahad took the same day. No detector code exists
under `sigphi/` yet. This file is the contract the three parts are built to; changes go into a dated "Changes"
section at its end, as the protocol documents do.

**The decision (Fahad, 30 October 2026).** SIG-φ becomes three parts:

1. **Core library** — Java 11, no Cassandra dependency. Inputs: heartbeat arrival times, received signatures and
   the monitor's own link observations. It keeps the healthy curves, the CUSUM evidence counters, trust-gated
   learning, the re-baselining rule and attribution. Outputs: typed verdicts (Φ_stop from unchanged φ-accrual
   timing, Φ_slow with the named resource, φ_stale). It also runs as an offline replayer over recorded data.
2. **Node agent** — its own process, not inside the host. Every 10 s it reads Linux counters and builds the 26-byte
   signature with per-resource collection ages. A small local hook lets the host report work done (requests
   completed, and background work as assumption A7 asks). Derived from `killtest/node/kt_collector.py`, so the
   field definitions stay identical to the confirmatory test.
3. **Cassandra adapter** — Cassandra 4.1, Java 11. It carries the signature in gossip, feeds the core and acts on
   verdicts: shadow mode for the campaigns (no effect on Cassandra), convict mode for one validation run, where only
   Φ_stop may convict.

**What is implemented.** The current design: the proposal of 30 September 2026 (sections 3 and 5), AMENDMENT_A10.md
(sections 3, 6 and 8) and the kill-test library `killtest/ktlib` as frozen for the confirmatory test. **Not**
implemented: the September window design of `docs/ALGORITHM.md` section 4 (per-field `NormalAccrual` windows,
σ-floors, max/wsum/fisher fusion). September code is reused where it fits (section 9).

**Sources, by precedence.** (1) `killtest/ktlib/analysis/{fields,ingest,curves,cusum,chains,checks,stages}.py` and
`killtest/node/kt_collector.py` at commit `51da14c` — the field, curve, CUSUM and threshold definitions are copied
from this code, not from prose. (2) `killtest/AMENDMENT_A10.md` §3 (fields, peer rule), §6 (attribution), §8
(analysis). (3) `SIG-phi_Proposal_2026-09-30.pdf` §3 (model, A1–A9) and §5 (signature, curves, accrual, outputs,
learning). (4) Apache Cassandra 4.1.9 sources (`cassandra-all-4.1.9-sources.jar`, SHA-1
`8455b9e4b1889fed8d5069daca87e65ef72f48f8`), line numbers below refer to it. (5) `detector/` (September code) for
the pieces reused.

**Conventions.** An *interval* is the 10-s wall-clock slot `[10g, 10g + 10)` with index `g = floor(t / 10)`
(ktlib: `g = round(s0 / 10)` of the boundary records). A *unit* is a node (`d01`) or a link `m>t` (monitor `m`
observing target `t`). *φ* of a CUSUM is `g_cusum / ln 10`; a threshold `h` in natural-log units is `k = h / ln 10`
in φ units. "Absent" means the value is unknown and the field gives no evidence; the CUSUM holds. Δ₀ is the design
shift `ln(1 / (1 − 0.25)) = 0.28768` (`analysis.design_loss: 0.25`). All timestamps the core uses are the monitor's
own clock in milliseconds; sender clocks appear only inside signatures (A3).

---

## Table of contents

1. The three parts and the interfaces between them
2. Field definitions (copied from ktlib)
3. The 26-byte wire format
4. Learning: frozen model, trust-gated learning, bounded drift, re-baselining, hysteresis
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
 │ Cassandra JVM                │   gossip X1 (36 chars)    │ Cassandra JVM                │
 │  ┌────────────────────────┐  │ ────────────────────────► │  ┌────────────────────────┐  │
 │  │ sigphi-cassandra       │  │   heartbeats (1/s)        │  │ sigphi-cassandra       │  │
 │  │  adapter               │  │                           │  │  adapter ──► core (m)  │  │
 │  └───────┬────────────────┘  │                           │  └───────▲────────────────┘  │
 │   work   │  ▲ sig, links     │                           │   links  │  ▲ sig, links     │
 └──────────┼──┼────────────────┘                           └──────────┼──┼────────────────┘
            ▼  │ loopback TCP, JSON lines                              │  │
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
monitor-clock timestamp at which it was observed, so the replayer can reproduce the online run exactly.

**Inputs.**

| Call | Meaning | Who calls it online |
| --- | --- | --- |
| `onHeartbeat(target, tMs)` | A fresh heartbeat of `target` (new generation or higher heartbeat version) observed at `tMs`. Feeds Φ_stop and the timing baselines. | adapter, from `IFailureDetector.report()` (§6) |
| `onSignature(target, tMs, byte[26])` | A signature of `target` received at `tMs` (gossip `X1`). The same stamp twice is ignored. `target` may be the monitor itself (its own agent's signature, needed for peer means). | adapter, from `onChange(X1)` and from the agent |
| `onLink(target, g, rttMs, dRetrans, dSegs)` | The monitor's own link observation for interval `g`: mean smoothed RTT of its outbound sockets to `target` that sent data in `g` (NaN if none), and the retransmitted and sent segments summed over sockets present at both boundaries (NaN if none). | adapter, from the agent's `links` message |
| `tick(tMs)` | Once per second, on the monitor's clock. | adapter's scheduler |
| `onScrape(target, tMs, ok, metrics)`, `onProbe(target, tMs, timeout)` | Side inputs of the `phi-oob` and `iaso` baselines (September). | adapter's OOB scraper and ECHO prober |

**Outputs** go to a `VerdictSink` the adapter installs:

- `Verdict(target, tMs)` after every evaluation of a target: `phiStop` (φ_time), `stopState` (T or S), `phiStale`,
  `phiSlow`, `slowState`, `slowResource ∈ {cpu, memory, disk, network, ∅}`, `scope ∈ {node, link, unknown}`,
  `components` (field → φ, k, excess φ − k, armed), `capacity` (per-unit fields: `exp(−e)`), and for each link the
  monitor holds to the target its LINK/LINKR φ. The verdict object has **no method that reaches a convict path**;
  only the adapter's `StopVerdict` handler does (§5.4).
- `Transition(target, tMs, which ∈ {stop, slow, stale}, from, to, verdict)` on a state change.
- `Rebase(target, field, tMs, shift, windowStats, attribution)` when re-baselining happens (§4.4).
- Optional `IntervalRecord(target, g, field, y, lnx, e, eRel, ell, gCusum, phi)` per evaluated interval
  (`--record-intervals`), the equivalence test's input.

The adapter writes them as JSONL (`events.jsonl`: `sample`, `transition`, `rebase`; `trace.jsonl`: `hb`, `sig`,
`link` inputs) with the September `Events`/`JsonlWriter` conventions (Python `json.dumps` separators, so lines are
byte-comparable across languages).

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
| `stale.k` | 8 | Threshold of φ_stale (§3.5); calibrated on training days. |
| `learn.enabled` | false | Trust-gated online learning (§4.3). **Campaign-protocol decision.** |
| `learn.drift_rate` | none | Maximum movement of a curve offset, log units per hour. **Campaign-protocol decision.** |
| `learn.tau_s` | none | Time constant of the offset estimate. **Campaign-protocol decision.** |
| `rebase.t_rebase_s` | 600 | Suspicion length that triggers re-baselining (§4.4). **Campaign-protocol decision.** |
| `rebase.min_evidence` | 30 | Intervals with evidence needed inside the window. |
| `peer_wait_intervals` | 1 | How long interval `g` waits for peers' signatures before it is evaluated (§1.5). |

**Model file.** The core reads ktlib's frozen model (`<work>/frozen/model.json`, written by `kt freeze`,
`stages.py:508`) **as is**: `meta.x100` (requests per second at 100 % per node, the load-bin scale), `meta.delta0`,
`meta.target_arl`, and `arms.<arm>.<FIELD>.parts.<part>.units.<unit>.{curve, model}` (schema in §4.1). Unit names
are the short node names and `m>t` links; the adapter maps gossip endpoints to short names with the September
`NodeNames` map (`-Dsigphi.nodemap`). A node absent from the model gets no capacity fields (Φ_stop and φ_stale
only) and is reported as such.

**State** per target `p` in monitor `m`: the φ-accrual arrival window (Φ_stop); the fresh-stamp arrival window
(φ_stale); the last two signatures by stamp with their arrival times; pending intervals awaiting peers; per field
and unit: the CUSUM value `g`, the armed flag, the state, the suspicion start, the residual accumulator of the
current suspicion (for re-baselining), the online offset per load bin (§4.3) and the last residual for AR(1)
prewhitening (with its `g` index, so adjacency is checked as in `cusum.consecutive`); per link `m>p`: the same for
LINK and LINKR. The whole state is serialisable to JSON (`--state-file`) so a restart continues; without it the
CUSUMs start at 0 and the arrival windows empty, as in ktlib's replay.

**Replayer.** `java -jar sigphi-core.jar replay-raw --raw DIR --runner DIR --hosts hosts.json --model model.json
--config confirm.yaml --days 7,8,9,10 --nodes d01..d06 --out DIR [--record-intervals] [--through-codec]` consumes
the collector's raw records (`*.jsonl.gz`, kt_collector v2 format) with the **same interval builder the agent
uses** (§2.6), the same `ss` parser for links, the runner's `steps.jsonl` for load bins and flags, and the model;
it writes per-unit CSVs `(g, day, bin, valid, y, lnx, e, e_rel, ell, g_cusum, phi, armed, alarm)` and
`events.jsonl`. `--through-codec` encodes each interval into the 26-byte signature and decodes it before
evaluation, so the quantisation's effect can be measured (§7.2). `replay-trace --campaign DIR` replays an adapter's
recorded `trace.jsonl` (hb, sig, link lines) with the September schedule (§0 of ALGORITHM.md: arrivals in trace
order, ticks at every multiple of 1,000 ms) — the online run's exact input, for the agreement check.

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
  scan for `CassandraDaemon`), re-checked every 5 s. If the PID or the data device differs between the two
  boundaries, the interval is **invalid** (ktlib `ok = same_pid & same_dev & 5 ≤ dt ≤ 15`): the agent still sends
  the signature, with every field absent (§3.4), so monitors learn the interval exists and carries no evidence.

**The hook** (`sigphi-agent` listens; the host connects): a loopback TCP server on `127.0.0.1:9116` (Java 11 has
no Unix-domain sockets, §8 D2), newline-delimited JSON, UTF-8, one line per message, one connection at a time (a
second connection is refused). The agent never trusts the host for anything but its counters.

| Direction | Message | When | Content |
| --- | --- | --- | --- |
| host → agent | `{"k":"hello","host":"cassandra","pid":1234,"version":"…","keyspace":"keyspace1","table":"standard1"}` | on connect | Names the host and its PID (the agent prefers it to its own PID search). |
| host → agent | `{"k":"work","s":1761861600,"t":1761861600.012,"tbl_read_count":…,"tbl_write_count":…,"cr_read_count":…,"cr_write_count":…,"cp_bytes":…,"cp_completed":…,"tp_read_completed":…,"tp_mutation_completed":…}` | within 500 ms after every 10-s boundary `s` | **Cumulative** counters read at the boundary, the exact MBean attributes `kt_collector.jolokia_requests` reads through Jolokia (same ObjectNames, same attributes), read from the platform MBeanServer inside the JVM. `tbl_*` are for the configured keyspace/table, `cr_*` are node-wide client requests. Background work (A7): `cp_bytes` = `Compaction.BytesCompacted`, `cp_completed`, and the stage completed-task counts. |
| agent → host | `{"k":"sig","s":1761861600,"g":176186160,"b64":"<36 chars>","dt_ms":10003,"fields":{…decoded…},"valid":true}` | every boundary, after the hook's deadline | The signature to publish, plus its decoded content for the adapter's trace. |
| agent → host | `{"k":"links","s":…,"g":…,"links":[{"peer":"10.114.0.5","rtt_ms":0.41,"d_retrans":0,"d_segs":1832}, …]}` | every boundary | The monitor-side link observations of §2.5 (peers by IP; the adapter maps IPs to nodes). |
| agent → host | `{"k":"status",…}` | on request | Collector health (records, errors, PID, devices), the same object `/status` serves. |

**Timing.** The agent waits up to 1,000 ms after the boundary for the host's `work` message for that `s` (ktlib's
Jolokia read happened a few milliseconds after the boundary, inside the collector's loop), then assembles. The
host's counters are paired by `s`, never by arrival order.

**If the host stops reporting** (hook disconnected or no `work` for a boundary): field 1 (`req`) is absent in that
interval's signature. Per ktlib, every node field's **load bin** is `x_req / x100`, so without `req` the interval has
no bin, and *every* field of that node gives no evidence for that interval (`bin = −1`), including the monitors'
LINK/LINKR to it (`link_frame` joins the target's bin); only Φ_stop and φ_stale remain. The agent flags it in
`status` and the adapter raises a `hook_silent` transition after two consecutive misses. §8 D6 discusses a
fallback bin; the default is ktlib's behaviour.

**If the agent stops:** the adapter publishes no new `X1` (the last value stays in gossip with its old version);
peers' φ_stale rise (§3.5) and their capacity CUSUMs hold; the adapter logs `agent_down`, reconnects with a 1-s
backoff, and systemd restarts the agent. Nothing touches Φ_stop.

**HTTP.** The agent serves `:9114/metrics` (the September nine signals, un-aged, for `phi-oob`), `/health`
(collector health, `"ok"`, writer `dropped` counts) and `/status` (the adapter's last status, forwarded over the
hook), so the campaign's node checks (`CLAUDE.md`, canonical checks) keep their URLs.

### 1.3 Handoff from agent to adapter

The adapter keeps one persistent connection to the agent. On `sig` it publishes the base64 value in gossip
`ApplicationState.X1` with `VersionedValue.unsafeMakeVersionedValue(b64, VersionGenerator.getNextVersion())` and
`Gossiper.instance.addLocalApplicationState` (as September's `CassandraGossip.publishX1`), and feeds the same
bytes to its own core as `onSignature(self, …)` (its own node's residuals are a peer input for every target). On
`links` it maps each peer IP to a node (`InetAddressAndPort` → short name) and calls `onLink`. The adapter sends
`work` at every boundary from a timer aligned to wall-clock multiples of 10 s (`System.currentTimeMillis()`, the
same clock chrony disciplines on every node).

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

**Calls into the core** (all enqueued to the core thread with the observation timestamp):

| Cassandra event | Where it happens (4.1.9) | Core call |
| --- | --- | --- |
| `report(ep)` — a newer heartbeat version or generation was applied | `Gossiper.notifyFailureDetector`, lines 1365 and 1377; new endpoint, line 1632 | `onHeartbeat(node(ep), nowMs)` |
| `onChange(ep, X1, value)` — a newer `X1` was applied | `Gossiper.applyNewStates` → `doOnChangeNotifications`, lines 1682/1699; local publish, line 2115 | `onSignature(node(ep), nowMs, decode(value))` |
| `interpret(ep)` — once per gossip round per endpoint | `Gossiper.doStatusCheck`, line 1103 | shadow: forwarded to the inner detector only. convict: the wrapper reads the core's current Φ_stop state for `ep` (§6.2) |
| `remove(ep)`, `forceConviction(ep)` | lines 658, 626 | forwarded to the inner detector; the core drops/flags the target |
| agent `links` | — | `onLink(...)` |
| scheduler, every 1,000 ms | — | `tick(nowMs)` |

`onChange` runs on Cassandra's gossip stage; the handler only enqueues. `report()`/`interpret()` run on the gossip
stage and the `GossipTasks` executor; the wrapper does an O(1) enqueue and the delegation call, nothing else.

### 1.5 Evaluation schedule (deterministic, shared by the online core and the replayer)

Every input is processed in order of its observation time; at equal times, `hb` before `sig` before `link`, then
file order (September §0). At each tick `t`:

1. **Liveness phase.** For every target in sorted order: Φ_stop at `t` from the arrival window; φ_stale at `t`
   from the fresh-stamp window. Transitions are emitted here.
2. **Capacity phase.** Intervals become *evaluable* in stamp order. Interval `g` of target `p` is evaluable at the
   first tick at which `p`'s signature for `g` and at least `peer_min` other nodes' signatures for `g` are present,
   or at the first tick after `p`'s signature for `g + peer_wait_intervals` has arrived, whichever comes first
   (gossip delivers a stamp to every node within a few rounds, so the usual latency is 1–3 s after the boundary).
   For each evaluable `(p, g)`: compute the node fields' residuals for every node that has stamp `g` (so peer means
   use one consistent snapshot), the peer-relative residuals, the link residuals of `m>p` for `g`, then the CUSUM
   updates, then the Φ_slow verdict and attribution of `p`. Fields whose definition needs no peers (F4, F5, F10,
   F11, LINK, LINKR) are evaluated as soon as `p`'s stamp `g` is present.
3. **Learning phase.** With the post-state gate of §4.3, the admitted residuals update the online offsets.

Nothing in phase 2 or 3 reads or writes Φ_stop's state. This is the "two-phase tick": liveness first, with the
arrival stream only; capacity second, with complete intervals only.

---

## 2. Field definitions (copied from ktlib)

Every definition below is `ktlib/analysis/fields.py::registry()` with the variant the confirmatory test deployed
(`config/confirm.yaml`: `fixed_variants: {F2: peer, F3: peer, F7: peer, D7: peer}`, primaries elsewhere, no knee).
Validity (`valid`) is `_cont`/`_count`'s rule: finite inputs, `P > 0`, `x > 0`, and the `ok` flag given. All deltas
are between consecutive 10-s boundaries (§2.6).

### 2.1 Interval quantities (per node, from the signature)

| Symbol | Definition (ktlib column) | Source |
| --- | --- | --- |
| `req` | `Δtbl_read_count + Δtbl_write_count + Δcr_read_count + Δcr_write_count` (`derive_basic`) | **host hook** (A7) |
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
| **F4** steal | count | `n = steal_cs/… ticks`, `w = busy ticks` (both in ticks: `steal_cs·CLK_TCK/100`) | `x_req` | `ok ∧ req ≥ 50` | bin and validity only | yes | no |
| **F5** major faults + swap-ins | count | `n = majflt_swapin`, `w = req` | `x_req` | `ok ∧ req ≥ 50` | yes (`w`) | partly | no |
| **F7** mean latency per I/O (data device) | cont | `P = max(dm_ms / dm_ios, 0.01)`, `y = ln P`, covariate `z = ln(dm_sect·512 / dm_ios)` | `x_disk = dm_ios / dt` | `ok ∧ dm_ios ≥ 10` | bin only | yes | **yes** (F7-rel) |
| **F10** drops + errors per packet | count | `n = net_errs_drops`, `w = rx_pkts + tx_pkts` | `x_net` | `ok` | bin only | yes | no |
| **F11** retransmitted per sent segment | count | `n = tcp_retrans`, `w = tcp_outsegs` | `x_net` | `ok` | bin only | yes | no |

Notes. (a) `req` is needed by every field through the load bin (§2.1), so "bin only" fields still lose evidence
when the host is silent. (b) The ratio `(cpu_cs/100)/req` equals ktlib's `(d_proc_ut + d_proc_st)/clk_tck/req`
since `cpu_cs = ticks·100/CLK_TCK`; the agent converts ticks to centiseconds so the monitor needs no `CLK_TCK`.
For F4, ktlib's `n` and `w` are tick counts; the monitor uses `steal_cs` and `busy_cs` directly: the NB/Poisson
LLR of §4.2 is invariant to a common unit change of `n` and `w` only through `μ₀ = rate·w`, where the frozen rate
is per tick — so the monitor converts back with the model's `clk_tck` (recorded in the model as `meta.clk_tck`;
100 on every kernel the tests ran). (c) D7 (loop0 latency, A10's descriptive field) is **not** in the signature:
26 bytes hold one disk device, and D7 was killed on the healthy checks. (d) The minimum counts (50 requests, 10
I/Os) are `analysis.min_req_per_interval` and `min_ios_per_interval`.

### 2.3 The peer-relative rule (`checks.py::PartSet.peer_transform`, A10 §3)

For node `i` and interval `g`, with the raw (unwinsorised) residual `e_i(g)`:

```
e_rel,i(g) = e_i(g) − mean{ e_j(g) : j ≠ i, e_j(g) finite }      if at least peer_min = 3 such j exist
e_rel,i(g) = absent                                                otherwise
```

`j` ranges over the arm's other nodes (`peer_groups`, scope `node`) — in the campaign every other Cassandra node
of the cluster, including the monitor itself. The deployed CUSUM takes **raw** residuals (`stages.py:600` and
`:733`: `residuals(point, winsorise=False)`); winsorisation is the bias check's, not the detector's. For the link
scope the peer variant (LINK-peer: a link minus the mean of the monitor's other links) exists in ktlib but was not
deployed; the core implements `peer_groups` for both scopes and uses the configured variant.

### 2.4 Monitor-side link fields (`fields.py::link_rtt`, `link_retrans`; `ingest.py::link_intervals`)

From the monitor's **outbound** internode connections only (local port ≠ 7000, remote port 7000; Cassandra 4 sends
on one direction per socket, so an inbound socket's RTT is a stale handshake value), per peer and interval, over
sockets `(lport, rport)` present at both boundaries with monotone counters:

| Field | Kind | Definition | Curve abscissa | Validity |
| --- | --- | --- | --- | --- |
| **LINK** RTT | cont | `y = ln(rtt_ms)`, `rtt_ms` = mean of `ss`'s smoothed `rtt` over sockets with `Δsegs_out > 0` | `x_target = tx_pkts_target / dt_target` (the target's **signature**, field 10) | `ok_target` |
| **LINKR** link retransmits | count | `n = Σ Δretrans` (ss `retrans:a/b`, `b`), `w = Σ Δsegs_out` | `x_target` | `ok_target` |

Both take the **target's** load bin. LINKR is in the deployed CUSUM set; LINK is report-only at the same per-CUSUM
budget (A10 Clarification 4, `report_only_fields: [LINK]`).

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

`x100` per node is the frozen model's `meta.x100` (from `kt-calibrate`, pinned at the freeze). The core takes it
from the model; a node without `x100` has no bins and no capacity fields. How a campaign obtains `x100` is §8 D7.

---

## 3. The 26-byte wire format

One signature per node per 10-s interval, 26 bytes, base64 (RFC 4648, with padding) → 36 characters, published
as gossip `ApplicationState.X1`. The layout is bit-packed, big-endian; bit 0 is the most significant bit of byte 0.

### 3.1 Layout

| Bits | Bytes | Width | Content | Encoding |
| --- | --- | --- | --- | --- |
| 0–3 | 0 (high nibble) | 4 | **version** | `1` for this layout; a monitor ignores any other value (field-less signature, counts as "undecodable") |
| 4–15 | 0 (low nibble), 1 | 12 | **stamp** | `(B / 10) mod 4096` where `B` is the interval's **end** boundary in Unix seconds (a multiple of 10); wraps every 40,960 s (11.4 h) |
| 16–23 | 2 | 8 | **dt** | `code = clamp(round((dt_ms − 10000) / 50) + 128, 0, 254)`; `dt_ms = 10000 + (code − 128)·50` (range 3.6–16.3 s); 255 = unknown |
| 24–27 | 3 (high) | 4 | **age cpu** | seconds between the resource's counter read and the signature's assembly, 0–14; 15 = the resource's counters were not read (its fields are absent) |
| 28–31 | 3 (low) | 4 | **age mem** | same |
| 32–35 | 4 (high) | 4 | **age disk** | same |
| 36–39 | 4 (low) | 4 | **age net** | same |
| 40–51 | 5, 6 (high) | 12 | **1 req** | u12h (below) |
| 52–63 | 6 (low), 7 | 12 | **2 cpu_cs** | u12h |
| 64–75 | 8, 9 (high) | 12 | **3 rq_wait_us** | u12h |
| 76–87 | 9 (low), 10 | 12 | **4 steal_cs** | u12h |
| 88–99 | 11, 12 (high) | 12 | **5 busy_cs** | u12h |
| 100–111 | 12 (low), 13 | 12 | **6 majflt_swapin** | u12h |
| 112–123 | 14, 15 (high) | 12 | **7 dm_ios** | u12h |
| 124–135 | 15 (low), 16 | 12 | **8 dm_ms** | u12h |
| 136–147 | 17, 18 (high) | 12 | **9 dm_sect** (512-byte sectors) | u12h |
| 148–159 | 18 (low), 19 | 12 | **10 tx_pkts** | u12h |
| 160–171 | 20, 21 (high) | 12 | **11 rx_pkts** | u12h |
| 172–183 | 21 (low), 22 | 12 | **12 net_errs_drops** | u12h |
| 184–195 | 23, 24 (high) | 12 | **13 tcp_retrans** | u12h |
| 196–207 | 24 (low), 25 | 12 | **14 tcp_outsegs** | u12h |

Byte by byte: `b0 = version << 4 | stamp >> 8`; `b1 = stamp & 0xFF`; `b2 = dt code`; `b3 = age_cpu << 4 |
age_mem`; `b4 = age_disk << 4 | age_net`; then seven groups of three bytes, each holding two fields `f, f'`:
`b = f >> 4`, `b+1 = (f & 0xF) << 4 | f' >> 8`, `b+2 = f' & 0xFF`, for fields (1,2), (3,4), …, (13,14) in bytes
5–25. Resource groups for the ages: **cpu** = fields 2, 3, 4, 5; **mem** = field 6; **disk** = fields 7, 8, 9;
**net** = fields 10–14. Field 1 (`req`) comes from the host hook and carries its own freshness (absent when no
`work` message matched the boundary).

The proposal's table (§5.1) lists 11 two-byte fields plus a two-byte stamp and two-byte ages. This layout keeps the
proposal's 26 bytes, stamp and four per-resource ages, and spends the field bits differently: 14 twelve-bit
fields instead of 11 sixteen-bit ones, because ktlib's exposures (`busy_cs` for F4, `rx_pkts` for F10,
`tcp_outsegs` for F11) and `dt` are separate quantities in the frozen definitions, and the version nibble is
carved from the stamp. §8 D3 records the alternative.

### 3.2 The u12h code (unsigned 12-bit hybrid)

All fourteen quantities are non-negative integers (counter deltas; `cpu_cs`, `steal_cs`, `busy_cs` are rounded to
integer centiseconds; `rq_wait_us` to integer microseconds). Code `c ∈ [0, 4095]`:

```
c = 4095                      → absent
c ≤ 1023                      → v = c                                   (exact)
1024 ≤ c ≤ 4094               → v = 2^(10 + (c − 1024) / 96)            (logarithmic, 96 codes per octave)

encode(v): v < 1024 → c = v;  else c = min(4094, 1024 + round(96 · (log2(v) − 10)))
```

The largest encodable value is `2^(10 + 3070/96) ≈ 4.3 × 10¹²`. Above 1023 the relative step is
`2^(1/96) − 1 = 0.725 %`, so the rounding error is at most ±0.36 % (±0.0036 in natural-log units); a ratio of two
coded quantities (every continuous field) is off by at most ±0.0072, which is 0.025 Δ₀ against the bias
tolerance of ±0.1 Δ₀, and it is zero-mean noise, not bias. Counts below 1,024 per interval — every count field's
`n` on healthy nodes — decode exactly, so the count CUSUMs see the same `n` as ktlib. §7.2 measures the effect on
the archive.

Worked example: `req = 2,345` → `log2 = 11.1954`, `c = 1024 + round(96 × 1.1954) = 1024 + 115 = 1139`;
decode `2^(10 + 115/96) = 2^11.1979 = 2,349.1` (+0.17 %). `tcp_retrans = 3` → `c = 3`, exact.

### 3.3 Base64 and gossip

26 bytes → `Base64.getEncoder().encodeToString` → 36 characters (one `=` pad). Published as the string value of
`ApplicationState.X1` with the next `VersionGenerator` version; `VersionedValue`'s serialiser writes the string
with `writeUTF` (`gms/VersionedValue.java:332`, limit 65,535 bytes) plus a 4-byte version. The addition to every
node's endpoint state is about 45 bytes; under epidemic gossip each node receives every other node's signature
once per interval, about `N × 45 B / 10 s` (54 B/s at N = 12). The monitor decodes on `onChange`; it ignores a
value whose length is not 36, whose base64 is invalid, or whose version nibble is not 1 — the signature counts as
undecodable and the heartbeat as signature-less (§3.5 counts it for φ_stale).

### 3.4 Missing, invalid and stale fields at the monitor

- **Absent field (code 4095).** The quantity is NaN. Every ktlib field that uses it is invalid for that interval
  (`_cont`/`_count` validity); the CUSUM holds; coverage counts the interval as without evidence.
- **Absent resource (age 15).** All its fields are absent.
- **Invalid interval.** The agent sends all fourteen fields absent (and `dt` as measured) when `ok` is false (§1.2).
- **Unknown `dt` (255)** or `dt` outside 5–15 s: the interval is invalid (ktlib `ok`).
- **Stamp reconstruction.** The monitor recovers the absolute boundary as the `B = 10·(4096·n + stamp)` nearest to
  the arrival time; unambiguous while clock offset plus delivery delay is below 5.7 h (A3 gives < 5 ms). A stamp
  already seen for that target is dropped (duplicate delivery). A stamp older than the newest by more than
  `peer_wait_intervals + 1` intervals is dropped as late (logged).
- **Age.** A resource with age `a` seconds was read `a` s before assembly; the monitor records it and raises the
  `late_source` counter when `a ≥ 2`; it does not discount the value (the September staleness discount belongs to
  the window design). The ages feed the A4 diagnostics only.

### 3.5 φ_stale

φ_stale measures collector timeliness (proposal §5.4): the signature stops being refreshed while heartbeats keep
arriving. It is an accrual on the **fresh-stamp arrival stream** of the target: the monitor's arrival times of
signatures with a stamp newer than any seen before. Statistic: the φ-accrual of Φ_stop (§5.1: window of the last
100 fresh-stamp intervals, `φ = (t − t_last) / mean / ln 10`), with the first interval seeded at 10,000 ms and
intervals above 30,000 ms not learned. Evaluated at every tick and arrival. It enters Φ_slow as a component with
threshold `stale.k` (default 8; calibrated on the training days as §4.2's thresholds are, since it is not a
likelihood-ratio statistic), with the same hysteresis. It is **not** fed by the within-interval ages.

Why this and not the September φ_stale: the September detector learned `ln(1 + age)` only at arrivals and evaluated
it at every tick, so a healthy target's stale component sat at the σ-floor and crossed the 50-cap at every tick
(the failure of `CoreTest.replayProducesTransitionsAndSamples` on 30 October, §7.5). An accrual on the stamp
stream has no such floor and asks the one question A4 poses: is the collector still reporting.

---

## 4. Learning

### 4.1 The frozen model from training days

The campaign protocol fixes training days; `kt ingest` and `kt freeze` (`stages.py:508`) run **unchanged** on the
agents' raw records (the agent writes the collector's format) and produce `frozen/model.json`:

```
meta:   frozen_at, git, code_sha256, config_sha256, days_seen, x100 {node: req/s at 100 %}, delta0, target_arl,
        design_power, clk_tck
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
stays in ktlib; the core never solves thresholds online.

### 4.2 Residuals, increments and the CUSUM (`cusum.py`, deployed form)

For unit `u` with model `M` and curve `C`, per interval `g` with load bin `b` (−1 = none):

```
continuous:  e_g   = y_g − C.predict(lnx_g, z_g)           (NaN if invalid, out of range, or b < 0)
             (peer fields: e_g ← e_rel of §2.3)
             u_g   = e_g − ρ·e_{g−1}                        only if e_{g−1} is finite and g − 1 is the previous
                                                            interval of this unit (cusum.consecutive); else NaN
             σ_b   = M.sigma_u[b], or the nearest estimated bin's (ContModel.sigma_vec)
             d_b   = (1 − ρ)·Δ₀ / σ_b
             z_g   = clip(u_g / σ_b, −3, +3)
             ℓ_g   = d_b · (z_g − d_b / 2)
count:       μ₀    = max(rate(lnx_g) · w_g, M.mu_min)
             NB:    A = ln(μ₁(size + μ₀) / (μ₀(size + μ₁))),  B = size · ln((size + μ₀) / (size + μ₁)),  μ₁ = r0·μ₀
             Poisson (size = ∞):  A = ln r0,  B = −μ₀ (r0 − 1)
             ℓ_g   = A · n_g + B
path:        G_g   = max(0, G_{g−1} + ℓ_g);  a NaN ℓ holds G;   φ_g = G_g / ln 10
alarm:       armed ∧ φ_g ≥ k   with k = M.h / ln 10  →  state S;   re-arm (state T) when φ_g < k − 1
```

The replayer and the online core produce the same `ℓ`, `G`, `φ` as `cont_increments`, `count_increments`,
`cusum_path` and `excursions`; §7.2 enforces it.

### 4.3 Trust-gated online learning with a bounded drift rate

Off by default; the campaign protocol decides whether to enable it and with which values. When enabled, the core
keeps, per unit, field and load bin, an **offset** `o_b` (log units; initially 0, since the frozen curve is already
centred) added to `C.predict`. An interval `(u, g)` is **admitted** to learning only if, after the capacity phase
of that tick: it carries evidence; every field of the unit's node is in state T (post-state gate — the sample that
trips a detector is never learned, nor one that arrives during a suspicion; September's gate, A10's "trusted
intervals"); Φ_stop of the node is below its threshold; the node is not inside a re-baselining window; and, for a
peer-relative field, the node's own non-peer residual is used (the peer mean is recomputed from the adjusted
residuals at the next evaluation). Update:

```
step   = (dt / learn.tau_s) · (e_g − o_b)                   exponential estimate with time constant tau_s
step   = clamp(step, −cap, +cap),  cap = learn.drift_rate · dt / 3600 s
o_b   += step
```

`σ_u`, `ρ`, `h`, the winsorisation bounds and `x100` never change online. `drift_rate` (log units per hour) is the
bound of A8: faults faster than it are detected, slower drifts are the declared boundary; its value and `tau_s`
are **campaign-protocol decisions** (the kill-test archive gives the healthy drift scale: the hourly F3-rel drift of
d01 reached 0.5–1.0 Δ₀, an anomaly; healthy nodes stayed within the bias tolerance over four days). Count fields
learn a log-rate offset the same way. Every change is recorded (`learn` lines, hourly summary).

### 4.4 Re-baselining after `t_rebase`

Condition, checked at every tick for each node `p` and field `f`: `f`'s state has been S continuously for at least
`t_rebase_s` (default **600 s**, proposal §5.6; a campaign-protocol decision), Φ_stop of `p` has stayed below its
threshold for the whole window ("suspicion carried by capacity components alone"), and the window holds at least
`rebase.min_evidence` (30) intervals with evidence for `f`. Then:

1. `shift = mean of e_g over the window's intervals with evidence` (continuous; for a count field the log of
   `Σ n / Σ μ₀` over the window); the curve of `(p, f)` is moved by `shift` for every load bin (`o_b += shift`),
   keeping its shape and learned range;
2. `G ← 0`, the CUSUM re-arms, the state returns to T;
3. a `rebase` event is logged with `t`, `p`, `f`, `shift`, the window's interval count, the mean load, the
   attribution at the time of the alarm, and the capacity estimate `exp(−shift)` for per-unit fields.

Re-baselining resets the alarm, not the record: the transition that opened the suspicion stays in `events.jsonl`,
and the daily report lists every re-baselining. There is no limit on repeats; each is logged. A re-baselined curve
is used until the next freeze replaces the model.

### 4.5 Hysteresis

Per field: suspected at `φ ≥ k`, trusted again below `k − 1` (`cusum.excursions`). Φ_slow's state is S while any
field of the Φ_slow set is S. Φ_stop's state follows Cassandra: S while `φ_time > phi_convict_threshold`, T
otherwise (no hysteresis, as `FailureDetector.interpret`).

### 4.6 Parameters that the campaign protocol must decide

| Parameter | Default here | Decision owner |
| --- | --- | --- |
| `rebase.t_rebase_s` | 600 s | campaign protocol |
| `learn.enabled`, `learn.drift_rate`, `learn.tau_s` | off, none, none | campaign protocol |
| `stale.k` | 8 | set from the training days' φ_stale distribution |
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
pause guard added. **Φ_stop = φ_time, nothing else feeds it** (proposal T5).

### 5.2 Φ_slow

`Φ_slow(p, t) = max` over the components: the φ of every field of the Φ_slow set for node `p` (its own CUSUMs),
the monitor's LINK and LINKR φ for `m>p` (as configured), and φ_stale. Its state is the OR of the components'
states (§4.5). It carries: the named resource (§5.3), the scope — `node` if a node field is S, `link` if only
LINK/LINKR of `m>p` are S, `unknown` if only φ_stale is S — and the capacity estimate `exp(−e)` of the per-unit
fields (F2, F3) at the last evaluation. A monitor sees only its own link, so the A5 node-versus-link rule (K
monitors agreeing) is left to a consumer that collects verdicts; the verdict carries what it needs.

### 5.3 Attribution (A10 §6, `stages.py::stage_attribution`)

At the moment Φ_slow turns S for `p`, and at every later evaluation while it stays S:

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
`StopVerdict` only (§6.2), and the `SlowVerdict` class has no field or method a convict path could consume (no
`isAlive`, no listener hook). Protocol-level: in convict mode a conviction is delivered to Cassandra's listeners
exactly when Φ_stop's state is S and the pause guard allows; Φ_slow, φ_stale and attribution are logged and served
over HTTP and never reach `convict()`. The reason is Cassandra's own behaviour (§6.2): a convicted node that keeps
heartbeating is marked alive again within a gossip round, so a capacity verdict could only flap it.

### 5.5 φ_proc (optional, reported only)

The proposal's early process-slowness verdict (`φ_time` rising while every capacity component is nominal and fresh)
is the September contradiction rule in new clothes. It is **not** part of this build's outputs unless §8 D9 says
so; if adopted, it is a reported component with its own threshold `k_proc = 3`, never a convict input.

---

## 6. Cassandra integration

### 6.1 What Cassandra 4.1.9 offers (read from the sources on 30 October 2026)

| Need | Mechanism in 4.1.9 | Where |
| --- | --- | --- |
| Replace the failure detector | `cassandra.yaml` key `failure_detector` (default `"FailureDetector"`); a name without a dot is prefixed with `org.apache.cassandra.gms.`; the class is loaded by `FBUtilities.construct` (public no-arg constructor, on the server classpath — `lib/*.jar`) and becomes `FailureDetector.instance` | `config/Config.java:408`; `config/DatabaseDescriptor.java:1322` (`newFailureDetector = () -> createFailureDetector(conf.failure_detector)`), `:1379–1384`, `:1655`; `gms/FailureDetector.java:75` |
| The detector's contract | `IFailureDetector`: `isAlive`, `interpret`, `report`, `remove`, `forceConviction`, `(un)registerFailureDetectionEventListener`; the Gossiper registers itself as the listener at construction | `gms/IFailureDetector.java`; `gms/Gossiper.java:390` |
| When `report()` is called | on a newer generation or heartbeat version from gossip, and for a newly seen node | `Gossiper.java:1365, 1377, 1632` |
| When `interpret()` is called | once per endpoint per gossip round (1,000 ms) from `doStatusCheck` | `Gossiper.java:1103`; `intervalInMillis = 1000` at `:132` |
| What a conviction does | `Gossiper.convict(ep, phi)` → `markDead` (listeners' `onDead`, `InetAddress … is now DOWN`); hints, repair, streaming and `StorageProxy` consult `FailureDetector.instance.isAlive` (14 files) | `Gossiper.java:586–612`; call sites listed in the repository log of 30 October |
| What undoes it | the next applied state with a newer heartbeat version marks the node alive again: `markAlive` sends `ECHO_REQ` and `realMarkAlive` on the response (`… is now UP`) | `Gossiper.java:1620–1621, 1385–1420` |
| Carry extra state in gossip | `ApplicationState.X1 … X10` are reserved and unused in 4.1.9 (no reference outside the enum); `Gossiper.addLocalApplicationState(X1, VersionedValue)`; peers receive it through `applyNewStates` and every `IEndpointStateChangeSubscriber.onChange(ep, X1, value)` | `gms/ApplicationState.java`; `Gossiper.java:2118, 1638–1700, 1713`; `Gossiper.register` at `:464` |
| Size limits | `VersionedValue` value is a Java `String` written with `writeUTF` (≤ 65,535 bytes); no other gossip-specific cap; `internode_max_message_size` is far above | `gms/VersionedValue.java:328–350`; `config/Config.java:226` |
| Observing arrivals without being the detector | `EndpointState.getUpdateTimestamp()` (nanoTime of the last applied update) and `HeartBeatState.getHeartBeatVersion()`, polled (September `ShadowMonitor`, 25 ms) | `gms/EndpointState.java:174`; `gms/HeartBeatState.java` |
| JMX | `FailureDetectorMBean` (`getPhiValues`, `getAllEndpointStates…`, `setPhiConvictThreshold`), registered by the stock constructor under `org.apache.cassandra.net:type=FailureDetector`; `PendingHintsTable` tests `instanceof FailureDetectorMBean` | `gms/FailureDetector.java:88–92, 190–283`; `db/virtual/PendingHintsTable.java:82` |

**The September patch is unnecessary.** `cassandra-4.1-pluggable-fd.patch` adds a `-Dcassandra.failuredetector.class`
hook to a hard-wired `new FailureDetector()`; 4.1.9 already has the `failure_detector` configuration key, which the
patch's author evidently did not know. The ansible role sets one line in `cassandra.yaml` and copies one jar into
`lib/`. No rebuilt Cassandra tarball.

### 6.2 Shadow mode and convict mode

Both modes run the same class, selected by `-Dsigphi.mode=shadow|convict` (default `shadow`).

**Shadow (the campaigns).** Every `IFailureDetector` and `FailureDetectorMBean` method is forwarded to the inner
stock `FailureDetector`; the listeners the Gossiper registers are registered **on the inner detector**, so the stock
code convicts exactly as an unmodified node does, from its own arrival window and `phi_convict_threshold`. The
wrapper adds one enqueue per `report()` and `interpret()` (the monitor-clock timestamp and the endpoint) and
nothing else; the core computes Φ_stop from the same instants and logs it beside Cassandra's own φ
(`getPhiValues`) for the agreement check. Nothing the core computes reaches Cassandra. The alternative that does not
name our class in `cassandra.yaml` at all — the September `-javaagent` with the 25-ms poll of the endpoint table —
stays available (§8 D1); it observes the same arrivals with up to 25 ms of sampling error.

**Convict (one validation run).** The wrapper keeps the listeners itself. `report()` feeds both the inner detector
(so JMX φ values and logs continue) and the core; `interpret(ep)` does what `FailureDetector.interpret` does with
the core's Φ_stop: apply the local-pause guard, read the core's latest `StopVerdict` for `ep`, and if its state is
S call `listener.convict(ep, φ)` on every registered listener. The inner detector has no listeners and cannot
convict. Φ_slow is logged and served; it is never consulted here. `forceConviction` is forwarded to the listeners
as the stock code does. Because the core's Φ_stop is the stock formula on the stock instants, the validation run's
convictions are expected to coincide with what the stock detector would have done; the run measures that.

In both modes the adapter publishes `X1`, consumes peers' `X1`, drives the core, and writes `trace.jsonl`,
`events.jsonl`, `oob.jsonl`, `echo.jsonl`, `overhead.jsonl` in the September formats (DATA_FORMATS.md), extended
with the new line kinds (`sig`, `link`, `rebase`, interval records).

**Deployment.** `lib/sigphi-cassandra-<ver>-all.jar` (shaded with the core), `cassandra.yaml:
failure_detector: io.sigphi.cassandra.SigPhiFailureDetector`, `jvm-server.options`: `-Dsigphi.mode=…
-Dsigphi.node=… -Dsigphi.nodemap=… -Dsigphi.agent=127.0.0.1:9116 -Dsigphi.model=/opt/sigphi/model.json
-Dsigphi.out=/var/log/sigphi`. The agent is a separate systemd unit started before Cassandra.

### 6.3 The five baselines on the same streams

| Baseline (ALGORITHM.md §3) | Input stream | Online source | Replay source |
| --- | --- | --- | --- |
| `timeout` | heartbeat arrivals | `onHeartbeat` (from `report()`) | `trace.jsonl` `hb` lines |
| `phi-cassandra` | heartbeat arrivals | same; also Cassandra's own `getPhiValues` logged for the check | same |
| `phi-normal` | heartbeat arrivals | same | same |
| `phi-oob` | out-of-band scrape of the target's `/metrics` (the nine September signals, served by the **agent**) every 5 s | `OobScraper` → `onScrape` | `oob.jsonl` |
| `iaso` | 1 Hz `ECHO_REQ` probes with a 100 ms deadline | `EchoProber` → `onProbe` | `echo.jsonl` |

The September Java implementations (`Baselines.java`) are reused as they are (they pass the hand-value self-test and
the Python equivalence test, §7.5). SIG-φ's own capacity path uses the signature stream, which no baseline reads.

---

## 7. Tests

### 7.1 Unit tests (per part)

- **core/codec:** u12h encode/decode round trip on every code, worked examples of §3.2, absent and age-15 rules,
  version rejection, dt coding, stamp reconstruction across the wrap, byte layout against a hand-packed vector.
- **core/fields:** every field of §2 against fixtures exported from `fields.py` on the archive (100 intervals per
  node: `y`, `lnx`, `z`, `n`, `w`, `valid`), to 1e-12.
- **core/curves:** `predict`, `offset`, `in_range`, `winsorise` against `curves.py` on the frozen model's units
  for a grid of `lnx` (1e-12).
- **core/cusum:** `ℓ`, `G`, `φ`, armed/alarm against `cusum.py` fixtures including NaN holds, the adjacency rule,
  the Poisson and NB branches, `mu_min`, nearest-bin σ, the clip.
- **core/peer:** `peer_transform` fixtures (3, 2 and 6 valid peers), both scopes.
- **core/attribution:** A10 §6 cases: margin met, tie, alarm-at-onset exclusion, memory scoring.
- **core/schedule:** the two-phase tick on a scripted input (heartbeats late, signature early; signature missing;
  peers late beyond `peer_wait_intervals`); Φ_stop never changes in phase 2.
- **core/stop:** `PhiCassandra` hand values (September) plus the pause guard.
- **core/rebase and learn:** scripted suspicions: shift computed, `G` reset, record kept; learning blocked during
  suspicion and after a trip; the drift cap binds.
- **agent:** `records_to_intervals` port against `ingest.py` on the archive; `parse_ss` fixtures (from
  `kt_collector` tests); hook protocol (missing `work`, late `work`, second connection refused, reconnect); invalid
  interval when PID changes; signature assembly deadline.
- **cassandra:** compile against `cassandra-all:4.1.9`; a fake `GossipView` run as in September (3 peers, one
  degrading); the wrapper forwards every `IFailureDetector`/MBean method in shadow mode (mock inner detector);
  in convict mode `SlowVerdict` cannot reach `convict()` (compile-time: the method takes `StopVerdict`).

### 7.2 Equivalence test: Java core replays the confirmatory archive with the frozen model

**Inputs** (all on the laptop): `killtest/results/confirm/raw/` (287 files for d01 alone; 2.7 GB in all, git-ignored,
present), `results/confirm/runner/dedicated/steps.jsonl` and `repairs.jsonl`, `results/confirm/hosts.json`,
`capacity-dedicated.json`, `work/config.json` (the frozen configuration), `work/frozen/model.json` (frozen 23
October 2026 16:50 UTC at commit `aa4e585`, SHA-256 in `model.sha256`), and the faults file of day 11.

**Reference:** a Python harness (`sigphi/tests/ktlib_reference.py`) that calls ktlib exactly as `judge_field` and
`stage_faults` do — `PartSet`, `residuals(point, winsorise=False)`, `unit_series`, `cusum_path`, `excursions`,
`_fault_field`, `stage_attribution` — and writes per unit and interval: `g, bin, valid, y, lnx, e, e_rel, ell, G,
phi, alarm`, plus per field the excursion counts at k = 2, 3 and at the frozen `k`, plus per episode `td_unit`
and the attribution rows.

**Subject:** `replay-raw` (§1.1) on the same inputs, days 7–10 and day 11.

**Pass criteria (exact path, no codec):** residuals equal to 1e-9 relative; `ℓ`, `G`, `φ` equal to 1e-6; alarm
sets identical (same `g`); excursion counts identical to `work/stages/verdict.json`'s and the harness's; per-episode
`T_D` (`td_unit`) identical for all 22 episodes; the named resource per episode identical to
`work/stages/attribution.json`. Any difference fails the test.

**Reported (through the codec, `--through-codec`):** the same comparison after encoding each interval into the
26-byte signature and decoding it: the maximum and 99th-percentile `|Δe|` (expected ≤ 0.0072), `|Δφ|`, the count of
alarms that move by one interval and the count that appear or disappear (expected 0 at the frozen thresholds),
and the attribution rows that change (expected none). These numbers are recorded in `sigphi/LOG.md` and bound
the quantisation's cost; they are not a pass/fail line until the campaign protocol sets one.

### 7.3 Agent against kt_collector on the same machine

`kt_collector.py` accepts `proc_root`, `sys_root`, `cgroup_root` and `ss_bin` overrides. The test builds a
synthetic `/proc` tree (`stat`, `vmstat`, `diskstats`, `net/dev`, `net/snmp`, a fake PID with `stat`, `io`,
`task/*/{comm,stat,schedstat}`, `/sys/block/dm-0/slaves/loop0`) advanced by a script at every boundary with known
deltas, and an `ss` stub printing a fixed socket table that changes per boundary. Both the collector and the agent
run against it for 12 boundaries with a stub host that sends `work`. Pass: the agent's decoded signatures (through
`replay-raw`'s interval builder on the collector's records) equal the collector-derived intervals exactly for
every integer counter delta, `dt`, `ok` and link rows, and the u12h codes equal `encode()` of those deltas.
Then, on this machine for 30 minutes against a real Java process as the host, the two processes' records are
compared boundary by boundary: identical PID, devices, `ok`, and counter deltas equal within the activity of one
second (reported, not asserted).

### 7.4 Local three-node Cassandra test (no cloud)

Three Cassandra 4.1.9 instances on `127.0.0.1`, `127.0.0.2`, `127.0.0.3` in the `sigphi-kt` container (15 GB RAM,
12 CPUs, Java 11 installed on 30 October; loopback aliases bind), 1 GB heap each, `failure_detector` set, the
adapter jar in `lib/`, one agent per node on distinct hook and HTTP ports and with the node's PID given by the
host's `hello`. Because the three share one kernel, their system-level fields are the same numbers; the test
checks plumbing, not statistics, with a tiny synthetic model (one bin, generous `h`). Checks:

1. `nodetool gossipinfo | grep -c X1` → 3; the values are 36 characters and change every 10 s; `events.jsonl` has
   `sig` arrivals from both peers on every node within 3 s of the boundary.
2. Hook: `work` messages every boundary; the agent's `sig` carries `req` equal to the Jolokia-free MBean counts the
   test reads itself; one dropped `work` → `req` absent, no evidence, no transition.
3. Shadow mode: `system.log` UP/DOWN lines identical to a run with the stock detector under the same scripted
   `kill -STOP`/`-CONT` sequence; the core's Φ_stop transitions coincide with Cassandra's within one gossip round.
4. Convict mode: `kill -STOP` of one node → Φ_stop S and `… is now DOWN` within the stock detection time; `-CONT`
   → UP; a capacity fault (the node's process CPU-throttled with `cpu.max`, or `req` inflated by the stub) → Φ_slow
   S with the expected resource, **no** DOWN in `system.log`, `nodetool status` stays UN.
5. Agent stop/start: φ_stale rises on the peers, no other transition; reconnect within 2 s.

### 7.5 The September tests, as run on 30 October 2026 (JDK 11.0.32.1, Maven 3.8.7)

`detector/sigphi-core`: `mvn package` — JUnit `CoreTest`: 3 tests, **1 failure** (`replayProducesTransitionsAndSamples`,
line 53: the first `sigphi` transition is a stale-component false alarm, `"stale": 46.12`, `"attribution":
"unattributed"`, at the tick 1 s after an arrival, because the stale window learns `ln(1 + 200 ms)` at arrivals and
is queried with 1,160 ms at ticks; the cpu jump is then correctly attributed at `t = 45 s`); `SelfTest`: 69 checks,
all ok. `analysis/tests/test_replay_equivalence.py` with the fresh jar: 2 passed. The failure is the September
window design's φ_stale, which this specification replaces (§3.5); it is not fixed in `detector/`.

---

## 8. Open decisions, each with a recommendation

| # | Decision | Options | Recommendation |
| --- | --- | --- | --- |
| D1 | How the adapter runs in **shadow** mode | (a) the `failure_detector` wrapper forwarding to the stock detector; (b) September `-javaagent` + 25 ms poll, stock detector untouched | **(a)**: exact `report()` instants (the agreement check needs them), one deployment for both modes, no patch. If the protocol's reviewers read "no effect on Cassandra" as "stock class named in the yaml", (b) is a drop-in; keep both in the adapter behind `-Dsigphi.hook=fd\|agent`. |
| D2 | Hook transport | (a) loopback TCP 127.0.0.1:9116, JSON lines; (b) Unix socket via `junixsocket` (native library); (c) named pipe | **(a)**: Java 11 has no Unix-domain sockets (they arrived in Java 16); one dependency fewer; bind to loopback only, single connection, counters only. |
| D3 | Signature layout | (a) 14 × 12-bit u12h fields + 12-bit stamp + 4-bit version + 8-bit dt + 4 ages (§3); (b) the proposal's 11 × 16-bit fields, 16-bit stamp, 16-bit ages, no version, no dt, exposures approximated (packets sent for F10/F11, no busy ticks for F4) | **(a)**: ktlib-exact exposures and `dt`; quantisation ≤ 0.36 % per quantity, measured in §7.2. (b) would redefine F4, F10 and F11 away from the frozen model. |
| D4 | `req` scope | (a) `tbl_* + cr_*` of the configured keyspace/table, as ktlib; (b) node-wide table aggregates + client requests | **(a)** for the campaigns (same table as the kill and confirmatory tests, same curves); carry both in `work` so (b) can be fitted later. |
| D5 | Peer wait | `peer_wait_intervals` = 1 (evaluate `g` at the latest when `g+1` arrives) vs 0 (evaluate at the first tick with ≥ 3 peers, else no evidence) | **1**: gossip delivers a stamp to every node within a few rounds; one interval of latency costs nothing against a 10-minute detection line and keeps peer coverage near 100 %. |
| D6 | Load bin when the host is silent | (a) no bin, no evidence for the node (ktlib); (b) fall back to a bin from `busy_cs` | **(a)**: anything else changes what the frozen model means; report `hook_silent` loudly instead. |
| D7 | `x100` for a campaign | (a) `kt-calibrate` on day 1 as in the tests; (b) the training days' 95 % blocks / 0.95 (ktlib's fallback) | **(a)**: it is what the frozen bins meant; (b) is the documented fallback and must be logged as such. |
| D8 | Online learning on or off in the campaigns | off (frozen model only) vs on with `drift_rate`, `tau_s` | **off** for campaign 1 (the confirmatory test judged the frozen model; learning adds a second moving part), with the mechanism built and tested so the protocol can switch it on with declared values. |
| D9 | φ_proc | include as a reported component (threshold 3) or leave out | **include, reported only**: it costs nothing, and the proposal lists it as an output; it never convicts. |
| D10 | φ_stale calibration | accrual on fresh-stamp arrivals (§3.5) with `k = 8` vs an empirical quantile of gaps on the training days | **accrual with `k` set from the training days** so that healthy days show no excursion at `k − 1`; record the chosen `k` in the model's meta. |
| D11 | Equivalence tolerance through the codec | none (report only) vs a line | **report only** now; the campaign protocol sets a line once the archive numbers exist. |
| D12 | The missing amendments A2 and A3 (22 September package) | locate the package or re-derive | **re-derive from this specification**: the features named (pre/post-state gate, φ_stale at arrival, two-phase tick, shadow windows, `tick()`, `t_rebase_s`) are specified here in the CUSUM design; if the package turns up, diff its text against §1.5, §3.5, §4.3–4.5 and record differences under "Changes". |
| D13 | Java level | 11 (decided) vs 17 | **11** as decided; the adapter compiles against Cassandra's 4.1.9 jar, which targets 11; no code uses newer APIs (hence D2). |
| D14 | Where the model's `clk_tck` comes from | add `meta.clk_tck` at the freeze vs assume 100 | **add at the freeze** (one line in `stage_freeze`, recorded as a change to ktlib after the confirmatory test; the archive's value is 100). |

---

## 9. Reuse of September code, and the layout of `sigphi/`

| September piece (`detector/`) | Reuse | How |
| --- | --- | --- |
| `Baselines.java` (timeout, phi-cassandra, phi-normal, phi-oob, iaso), `NormalAccrual`, `Numerics` | yes | copied; `PhiCassandra` plus the pause guard becomes Φ_stop |
| `Replay.java` schedule and I/O, `Json.java`, `Events.java`, `JsonlWriter` | yes | copied; `replay-trace` keeps the §0 schedule; new line kinds added |
| `Detector.java` state machine, `Detectors` factory | partly | the baselines keep it; the capacity path has its own per-field state (§4) |
| `PeerRegistry.java` | adapted | from per-resource φ medians to per-interval residual means (§2.3) |
| `SelfTest.java` style (dependency-free hand values) | yes | the core's self-test mirrors ktlib fixtures |
| `Signature.java` (28-byte codec) | no | replaced by the 26-byte codec; the `round-half-up`, base64 and absent conventions are kept |
| `SigPhi.java`, `SigPhiRel.java` (window design) | no | ALGORITHM.md §4 is not implemented |
| `SignatureCollector.java` (1-s nine signals) | partly | the nine signals move to the agent's `/metrics` for `phi-oob` |
| `CassandraGossip`, `GossipView`, `NodeNames`, `ProcReader`, `OobScraper`, `EchoProber`, `OverheadRecorder`, `HttpEndpoints`, `SigPhiRuntime` bootstrap | yes | copied into the adapter; `publishX1` now takes 36 characters; `ShadowMonitor` kept behind D1 (b) |
| `SigPhiFailureDetector.java` | rewritten | becomes the wrapper of §6.2 (inner stock detector, two modes, MBean delegation) |
| `cassandra-4.1-pluggable-fd.patch`, `api-stubs/` | no / yes | the patch is unnecessary (§6.1); the stubs grow by the few classes the wrapper touches, for the offline compile check |
| `killtest/node/kt_collector.py` | yes | the agent is a copy with the signature builder, link table and hook added |
| `killtest/ktlib/analysis/*` | yes, unchanged | training, freeze, verdicts, the equivalence reference; the only change proposed is D14 |

Layout:

```
sigphi/
  SPEC.md                 this document
  LOG.md                  what was done, with dates, versions and results
  core/                   Maven module sigphi-core (Java 11, no dependencies): io.sigphi.core
                            codec/   Signature26, U12h
                            fields/  Interval, Fields (F2..F11), Links
                            model/   Curve, ContModel, CountModel, ModelFile
                            accrual/ Cusum, PhiAccrual (Φ_stop, φ_stale), Peer
                            verdict/ Core, Verdict, Attribution, Rebase, Learn
                            replay/  ReplayRaw, ReplayTrace, Records (kt_collector reader)
                            baselines/ (September)
  agent/                  sigphi_agent.py (+ sigphi-agent.service, config example), tests/
  cassandra/              Maven module sigphi-cassandra (cassandra-all 4.1.9 provided): io.sigphi.cassandra
  tests/                  equivalence harness (Python, imports ktlib), fixtures, synthetic /proc tree
  local3/                 scripts for the three-node loopback cluster (§7.4)
```

Build: `mvn -q package` in `core/`, then in `cassandra/` (shaded `-all.jar`); the agent needs Python 3.8+ only.
The Maven build must not touch `detector/` (its `target/` jar is tracked in git).

---

## Changes

*(dated entries; nothing above is edited once implementation starts)*
