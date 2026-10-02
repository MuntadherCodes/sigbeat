# Detector algorithms — normative specification

This file is the single source of truth for the Java implementation (`detector/sigphi-core`, runs online inside Cassandra and offline as `replay`) and the Python implementation (`analysis/replay.py`, used for parameter sweeps). Both must produce identical transitions and levels within 1e-6 on the synthetic trace. Where a baseline reproduces a production detector, the formula is copied from that code, not idealised.

All detector state is per (monitor, target). `now` is the monitor's wall clock in ms.

## 0. Evaluation schedule (online and replay)

Every detector's `level` and binary state are recomputed (a) at each heartbeat arrival for the target and (b) at every 1 Hz tick. In replay, ticks are at every multiple of 1000 ms of the monitor clock between the first and last trace line; arrivals are processed before a tick with the same timestamp. State = `S` iff `level ≥ threshold` (for `timeout`: elapsed ≥ timeout). A `transition` line is emitted when the state changes, a `sample` line at every tick. Nothing else (no hysteresis, no debounce) — the curves are made by sweeping the threshold.

Learning is gated on trust. Baselines that reproduce production code keep that code's gate: phi-normal learns an interval only if its state was `T` before the arrival (Akka's `isAvailable(oldTimestamp)`), phi-cassandra has no gate but ignores intervals above MAX_INTERVAL. SIG-φ uses post-state gating: at an arrival it first evaluates with the new observation and learns the new samples (interval, signature fields, stale age) only if the state after that evaluation is `T`. The sample that trips the detector is therefore never learned, which prevents the σ-inflation flap that pre-state gating produces on short windows.

## 1. Signature wire format (28 bytes, base64 → 40 characters, in gossip `ApplicationState.X1`)

| Offset | Size | Field | Encoding |
| --- | --- | --- | --- |
| 0 | 1 | version | 0x01 |
| 1 | 8 | ts_ms | int64 big-endian, sender wall clock when the signature was assembled |
| 9 | 1 | cpu_psi | PSI cpu `some avg10` in %, u8, 255 = absent |
| 10 | 1 | cpu_rq | runnable tasks per core × 10, u8 (cap 254), 255 = absent |
| 11 | 1 | cpu_steal | steal % of wall time over the last second, u8, 255 = absent |
| 12 | 1 | mem_psi | PSI memory `some avg10` in %, u8, 255 = absent |
| 13 | 1 | mem_swap | swap-in KiB/s, log-encoded (below), 255 = absent |
| 14 | 2 | disk_lat | weighted I/O time per completed I/O over the last second, ms × 10, u16 big-endian (cap 65534), 65535 = absent |
| 16 | 1 | disk_qd | I/Os in flight × 10, u8 (cap 254), 255 = absent |
| 17 | 1 | net_drop | rx+tx drops per second on the internode interface, log-encoded, 255 = absent |
| 18 | 1 | net_rtx | TCP RetransSegs per second, log-encoded, 255 = absent |
| 19 | 9 | ages | one u8 per field in field order, age of that field's sample at ts_ms in units of 100 ms (cap 254), 255 = unknown |

Log encoding of a non-negative rate v: `enc = min(254, round(16 · log2(1 + v)))`; decoding `v = 2^(enc/16) − 1`. Field order (index 0..8): cpu_psi, cpu_rq, cpu_steal, mem_psi, mem_swap, disk_lat, disk_qd, net_drop, net_rtx. Resource groups: cpu = {0,1,2}, mem = {3,4}, disk = {5,6}, net = {7,8}.

Decoded value and model transform per field:

| Field | value x | transform y | σ_min (in y units) |
| --- | --- | --- | --- |
| cpu_psi, cpu_steal, mem_psi | raw (%) | y = x | 1.0 |
| cpu_rq | raw / 10 | y = x | 0.2 |
| disk_lat | raw / 10 (ms) | y = ln(1 + x) | 0.1 |
| disk_qd | raw / 10 | y = ln(1 + x) | 0.1 |
| mem_swap, net_drop, net_rtx | 2^(raw/16) − 1 | y = ln(1 + x) | 0.1 |

## 2. Numerical primitives

`Q(z)` = upper tail of the standard normal = 0.5 · erfc(z / √2). `erfc` is the Numerical Recipes Chebyshev approximation (`erfcc`, relative error < 1.2e-7), implemented identically in both languages:

```
t = 1 / (1 + 0.5·|z|)
r = t · exp(−z² − 1.26551223 + t·(1.00002368 + t·(0.37409196 + t·(0.09678418 + t·(−0.18628806 + t·(0.27886807 + t·(−1.13520398 + t·(1.48851587 + t·(−0.82215223 + t·0.17087277)))))))))
erfc(z) = r if z ≥ 0 else 2 − r
```

`phiFromTail(p)` = min(50, −log10(max(p, 1e-50))).

Window statistics: mean μ = Σy/n; sample variance s² = Σ(y − μ)²/(n − 1) computed in two passes over the window (not Welford; not the sum-of-squares formula), σ = max(√s², σ_min). A window with n < n_min yields level 0 for that component.

`NormalAccrual(N, σ_min, n_min = 20)`: keeps the last N values of y; `phi(y_query)` = phiFromTail(Q((y_query − μ)/σ)).

## 3. Baselines

### timeout
`level` = (now − t_last_arrival) / 1000 in seconds; S iff level ≥ timeout_s (default 5). Before the first arrival, level = 0.

### phi-cassandra (org.apache.cassandra.gms.FailureDetector, 4.1)
Window of the last 1000 inter-arrival intervals in ms. On arrival at time a: if no previous arrival, interval = 2000 (Cassandra's `INITIAL_VALUE`, 2 × gossip interval); else interval = a − t_last. The interval is appended only if interval ≤ 2000 ms (`MAX_INTERVAL`); larger intervals are ignored (this is Cassandra's behaviour, not a simplification). t_last = a always. `level` = ((now − t_last) / mean(window)) / ln(10) (Cassandra's `PHI_FACTOR`). S iff level > threshold (default 8; strict inequality as in Cassandra). The trust gate of §0 is not applied to this detector because Cassandra does not apply it; the MAX_INTERVAL rule plays that role.

### phi-normal (akka.remote.PhiAccrualFailureDetector, Akka cluster defaults)
Window of the last 1000 intervals; first interval estimate: mean 1000 ms, σ = 1000/4 (Akka's `firstHeartbeatEstimate` = 1 s, one synthetic sample pair mean ± σ, i.e. the window is seeded with {750, 1250}). σ_min = 100 ms. acceptable_pause = 3000 ms. On arrival: interval = a − t_last is appended if state is T. `level` = φ(now − t_last) with

```
y = (t − (μ + acceptable_pause)) / σ
e = exp(−y · (1.5976 + 0.070566 · y²))
φ = −log10(e / (1 + e))       if t > μ + acceptable_pause
φ = −log10(1 − 1 / (1 + e))   otherwise
```
(Akka's logistic approximation to the normal CDF, reproduced verbatim). S iff level ≥ 8.

### phi-oob
`level` = phi-cassandra level. `oob_flag` = the most recent scrape for the target is < 15 s old, succeeded, and any of cpu_psi ≥ 50·scale, mem_psi ≥ 30·scale, disk_lat ≥ 100·scale ms, net_rtx ≥ 5·scale /s. S iff level > threshold OR oob_flag. Scrapes come from `oob.jsonl` (every 5 s, HTTP GET of the target's `/metrics` endpoint served by the signature collector; the served values are the same nine fields, un-aged).

### iaso (IASO-style peer-timeout score, Panda et al. 2019)
From `echo.jsonl` at this monitor: over the sliding window of the last `window_s` = 10 s of probes to the target, `level` = timeouts / probes if probes ≥ 5, else 0. S iff level ≥ ratio (default 0.5). The online ECHO probe uses Cassandra's `Verb.ECHO_REQ` with a `deadline_ms` = 100 callback expiry, 1 Hz per peer. The analysis additionally computes `iaso-majority`: a target is S at time t if more than half of the other nodes' local states are S (cluster-level culprit rule, computed on the controller from all `echo.jsonl` files).

## 4. SIG-φ

Parameters: `window` N (default 200) for signature fields and for `stale`; time window 1000 (fixed, same as phi-normal for a like-for-like timing component); `tau_s` τ (default 3.0); `age_max_ms` (10 000, fixed); `gamma` γ (default 0.5); `fusion` ∈ {max, wsum, fisher} (default max); `threshold` (default 8); `attr_margin` (1.0, fixed); weights for wsum: time 0.4, cpu 0.125, mem 0.125, disk 0.125, net 0.125, stale 0.1.

State per (monitor, target): a `NormalAccrual(1000, 100 ms)` for intervals (seeded like phi-normal, acceptable_pause = 0); nine `NormalAccrual(N, σ_min_f)` for fields; one `NormalAccrual(N, 0.1)` for stale age (y = ln(1 + age_ms)); the last decoded signature `sig` with its `ts_ms` and per-field collection times `t_collect_f = ts_ms − 100·age_f` (undefined if the field or its age is absent); per-field φ at arrival `φ_f^arr`.

On arrival at time a with heartbeat and signature string s (possibly null or undecodable — then only the timing part runs):
1. Timing: interval = a − t_last (none if first arrival); t_last = a.
2. If s decodes: for each field f present with age ≠ 255: y_f = transform(x_f); φ_f^arr = accrual_f.phi(y_f) (computed from the window *before* any learning); t_collect_f as above. age_arr = a − min_f t_collect_f over present fields (or a − ts_ms if none), clamped at 0. Store the signature as current (φ_f^arr, t_collect_f, t_collect_min).
3. Evaluate at `now = a` (step "query" below) and emit a transition if the state changed.
4. Post-state learning: if the state after step 3 is T, append the interval (if any) to the time window, append y_f to accrual_f for every present field with (a − t_collect_f) ≤ age_max_ms, and append ln(1 + age_arr) to the stale window (only when s decoded). If the state is S nothing is learned.

Query at time t (arrival or tick):
- φ_time = accrual_time.phi(t − t_last) (0 before the first arrival).
- For each field f with a current signature and defined t_collect_f: age = t − t_collect_f; if age > age_max_ms the field is absent for this query; else w = exp(−age / (1000·τ)) and φ_f = w · φ_f^arr.
- φ_r for r ∈ {cpu, mem, disk, net} = max over the resource's present fields (absent if none present).
- φ_stale = accrual_stale.phi(ln(1 + (t − min_f t_collect_f))) if a signature is current, else absent.
- Components vector C = {time: φ_time} ∪ present {cpu, mem, disk, net, stale}.
- Fusion:
  - max: Φ = max(C).
  - wsum: Φ = Σ_{i∈C} w_i φ_i / Σ_{i∈C} w_i.
  - fisher: k = |C|; X = −2 Σ_{i∈C} ln(max(10^(−φ_i), 1e-50)); Q = e^(−X/2) · Σ_{j=0}^{k−1} (X/2)^j / j!; Φ = phiFromTail(Q).
- Contradiction: if φ_time ≥ 3 and at least one resource component is present and all present resource components are < 1, Φ = Φ + γ · φ_time.
- Φ = min(Φ, 50). level = Φ. S iff Φ ≥ threshold.
- Attribution: among present resource components, let r1 be the argmax and r2 the runner-up (−∞ if none); attribution = r1 if state is S and φ_r1 − φ_r2 ≥ attr_margin, else "unattributed". Ties broken by the order cpu, mem, disk, net.

`transition` and `sample` lines for sigphi carry `components` (all present components, 3 decimals), `attribution`, and `sig_age_ms` = t − ts_ms of the current signature (null if none).

## 5. Signature collector (sender side, `sigphi-cassandra`)

Runs once per second on a dedicated daemon thread. Sources: `/proc/pressure/cpu` and `/proc/pressure/memory` (`some avg10`), `/proc/loadavg` (running/total field → runnable tasks; divided by `nproc`), `/proc/stat` cpu line (steal delta / total delta), `/proc/vmstat` (`pswpin` delta × 4 KiB/s), `/proc/diskstats` for the device under the data directory (weighted-time delta / completed-I/O delta; `in_flight` column), `/proc/net/dev` (rx+tx drops delta) and `/proc/net/snmp` (`Tcp: RetransSegs` delta) for the internode interface. Each source is read with its own timestamp; a read that throws or times out (> 200 ms) leaves the field absent and its age 255. The assembled signature is published to gossip with `Gossiper.instance.addLocalApplicationState(ApplicationState.X1, VersionedValue.unsafeMakeVersionedValue(base64, version))` where the version is the gossip heartbeat version, so the signature rides on the next gossip round. The same nine values are served un-aged at `http://<node>:9114/metrics` (plain JSON) for the phi-oob baseline. Thread CPU time is sampled via `ThreadMXBean` and written to `overhead.jsonl` every 10 s.

## 4.5 SIG-φ, peer-relative variant (`sigphi-rel`)

Pre-registered amendment of 15 September 2026 (PROTOCOL.md §11). Same parameters as §4 plus `min_peers` (default 3) and `peer_max_age_ms` (5 000, fixed). Detector key `sigphi-rel`.

The monitor keeps one *peer registry* shared by all its `sigphi-rel` instances: for each target q it stores the last **base** resource components (φ_cpu, φ_mem, φ_disk, φ_net of §4, absent = missing) together with the evaluation time t_q at which they were computed.

Evaluation for target p at time t:
1. Compute the base components C_base(p, t) exactly as in §4 (time, cpu, mem, disk, net, stale), before fusion.
2. For each resource r present in C_base(p, t): let V_r = { registry value φ_r(q) : q ≠ p, present, t − t_q ≤ peer_max_age_ms }. If |V_r| ≥ min_peers, φ_r^rel = max(0, φ_r(p) − median(V_r)); otherwise φ_r^rel = φ_r(p). The median of n sorted values is the middle value for odd n and the mean of the two middle values for even n.
3. Store C_base(p, t)'s four resource components and t in the registry under p (after step 2, so an evaluation never sees its own current values).
4. Fusion, the contradiction rule, the cap, the state and the attribution are applied to the vector (time, cpu^rel, mem^rel, disk^rel, net^rel, stale) exactly as in §4.

Learning (§4 step 4) is unchanged and uses the per-node windows; the peer registry affects only the query. Output lines carry the relative resource components in `components` and the medians used in `peer_median` (resources for which no median was applied are omitted from `peer_median`).

Rationale: a cluster-wide load change raises every node's resource components together; subtracting the peer median removes the common mode (differential observability as a rule, cf. IASO's majority vote) while a single degraded node keeps its full deviation. The variant is expected to trade some sensitivity to correlated real faults (a minority of nodes degraded at once still stands out; a majority does not, which Assumption A5 of the system model excludes) and to be wrong for healthy load that lands on a minority of nodes — the `spike-single` control of PROTOCOL.md §11 measures exactly that.

In replay the registry is deterministic because evaluations follow the §0 schedule (arrivals in trace order, then all targets in sorted order at each tick); online it is the same schedule executed by the monitor thread.
