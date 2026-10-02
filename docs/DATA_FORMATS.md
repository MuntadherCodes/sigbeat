# Data formats

All files are newline-delimited JSON (one object per line, UTF-8, no trailing commas). Times are Unix epoch milliseconds (integers) on the writer's chrony-synchronised clock unless the field name ends in `_ns` (monotonic nanoseconds, only meaningful within one process) or `_s` (seconds, float). Node identifiers are the short hostnames `n01`..`n12`, `c0`, `w0`; IPs are resolved through `manifest.json`.

Directory layout of one campaign, as collected by the orchestrator on the controller:

```
results/campaign-<id>/
  manifest.json          # cluster, versions, git hash, seed, episode order, parameters
  ground_truth.jsonl     # one line per episode (written by orchestrator)
  clock.jsonl            # chrony offsets sampled before every episode
  overhead.jsonl         # signature bytes, sender CPU, monitor compute, port-7000 bytes
  nodes/<node>/trace.jsonl    # raw heartbeat/signature tuples seen by this monitor
  nodes/<node>/events.jsonl   # detector transitions and 1 Hz samples at this monitor
  nodes/<node>/oob.jsonl      # out-of-band metric scrapes made by this monitor (phi-oob)
  nodes/<node>/echo.jsonl     # ECHO probe outcomes sent by this node (iaso)
  nodes/<node>/system.log     # Cassandra log for the campaign window
```

## manifest.json

```json
{
  "campaign_id": "c1-2026-09-22",
  "created": 1758556800000,
  "git_hash": "abc123",
  "cassandra_version": "4.1.9",
  "sigphi_version": "1.0.0",
  "seed": 20260922,
  "nodes": {"n01": "10.0.1.11", "...": "...", "c0": "10.0.1.10", "w0": "10.0.1.30"},
  "cassandra_nodes": ["n01", "n02", "..."],
  "params": {
    "baseline_s": 60, "fault_s": 120, "recovery_s": 90,
    "clock_gate_ms": 5, "workload_rate": 1500,
    "detectors": {"sigphi": {"window": 200, "fusion": "max", "tau_s": 3.0, "gamma": 0.5, "threshold": 8.0},
                  "sigphi-rel": {"window": 200, "fusion": "max", "tau_s": 3.0, "gamma": 0.5, "threshold": 8.0, "min_peers": 3},
                  "phi-cassandra": {"threshold": 8.0}, "phi-normal": {"threshold": 8.0},
                  "timeout": {"timeout_s": 5.0}, "phi-oob": {"threshold": 8.0, "scale": 1.0},
                  "iaso": {"ratio": 0.5, "deadline_ms": 100, "window_s": 10}}
  },
  "episodes": [{"episode_id": 1, "target": "n07", "fault": "cpu", "severity": "med"}, "..."]
}
```

## ground_truth.jsonl (orchestrator)

One line per episode. `fault` is one of `cpu | mem | disk | net | crash | spike | spike-single`; `severity` is `low | med | high` for faults and `null` for controls. `spike` has `target: null`; `spike-single` has the coordinator node as `target` (healthy, no fault injected). `t_start`/`t_end` are the instants the inject/revert commands returned on the target (target clock, forwarded by the script); `t_episode_start`/`t_episode_end` bracket the whole baseline+fault+recovery window. `verified` is true only if the readback check in `inject.sh` passed. `status` is `ok | aborted | failed`.

```json
{"episode_id": 17, "campaign_id": "c1-2026-09-22", "target": "n07", "fault": "cpu", "severity": "med",
 "mechanism": "cgroup-cpu.max", "params": {"quota": "50000 200000"},
 "t_episode_start": 1758560000000, "t_start": 1758560060012, "t_end": 1758560180020, "t_episode_end": 1758560270000,
 "verified": true, "status": "ok", "notes": ""}
```

## trace.jsonl (every Cassandra node, written by sigphi-cassandra)

The raw observation stream at a monitor. One line per *heartbeat arrival* — the first time this monitor sees a newer heartbeat version for `target`. `sig` is the raw base64 signature string carried in `ApplicationState.X1` (or `null` if absent), `sig_ver` its gossip version. This file is sufficient to replay every detector.

```json
{"kind": "hb", "t": 1758560060512, "monitor": "n03", "target": "n07", "hb_ver": 48812, "sig": "AQAAAZ...", "sig_ver": 48812}
```

Decoded signature fields appear in `events.jsonl` samples, not here, to keep the trace minimal.

## events.jsonl (every Cassandra node)

Two kinds of line. A `transition` is written whenever a detector's binary state for a target changes; a `sample` is written once per second per (detector, target). `level` is the detector's suspicion level (φ, Φ, seconds, or ratio depending on the detector), `suspect` the binary state at the given threshold. SIG-φ lines carry the component vector and the attribution; other detectors omit `components`/`attribution`.

```json
{"kind": "transition", "t": 1758560071303, "monitor": "n03", "target": "n07", "detector": "sigphi", "from": "T", "to": "S",
 "level": 8.41, "threshold": 8.0,
 "components": {"time": 0.9, "cpu": 9.7, "mem": 0.3, "disk": 0.6, "net": 0.1, "stale": 0.2},
 "attribution": "cpu", "sig_age_ms": 640}
{"kind": "sample", "t": 1758560072000, "monitor": "n03", "target": "n07", "detector": "phi-cassandra", "level": 0.7, "suspect": false}
```

`detector` ∈ `timeout | phi-cassandra | phi-normal | phi-oob | iaso | sigphi | sigphi-rel`. `sigphi-rel` lines additionally carry `peer_median` (resource → median of peers' base components used at that evaluation). For `phi-oob`, `level` is φ and an extra boolean `oob_flag` says whether the metric threshold is currently tripped. For `iaso`, `level` is the local timeout ratio and `peer_votes` the number of peers currently voting culprit (only meaningful on the aggregate line written by the controller, see below).

## oob.jsonl (every node, phi-oob scrapes)

```json
{"t": 1758560065000, "monitor": "n03", "target": "n07", "ok": true, "latency_ms": 12,
 "metrics": {"cpu_psi": 61.2, "mem_psi": 0.4, "disk_lat": 3.1, "net_rtx": 0.0}}
```

## echo.jsonl (every node, iaso probes)

```json
{"t": 1758560065000, "src": "n03", "dst": "n07", "rtt_ms": 3.4, "timeout": false, "deadline_ms": 100}
```

## overhead.jsonl (controller and nodes)

```json
{"kind": "sig_bytes", "t": ..., "node": "n07", "bytes": 36, "gossip_state_bytes": 412}
{"kind": "sender_cpu", "t": ..., "node": "n07", "collector_cpu_us_per_s": 180.5}
{"kind": "monitor_compute", "t": ..., "node": "n03", "detector": "sigphi", "interpret_ns_p50": 2100, "interpret_ns_p99": 9800, "calls": 132000}
{"kind": "port7000", "t": ..., "node": "n07", "window_s": 60, "signature_enabled": true, "bytes_in": 812345, "bytes_out": 799001}
```

## clock.jsonl (controller)

```json
{"t": ..., "episode_id": 17, "node": "n07", "offset_ms": 0.42, "stratum": 3, "ok": true}
```

## Synthetic trace for pipeline tests

`analysis/tests/synthetic/` contains a generated campaign with the same layout (3 nodes, 7 episodes: cpu, disk, net, mem faults, a crash, a cluster-wide spike and a single-node spike) produced by `analysis/make_synthetic.py`. Both the Java replayer (`java -jar sigphi-core.jar replay`) and the Python replayer (`analysis/replay.py`) must produce identical `events.jsonl` from its `trace.jsonl`; `analysis/tests/test_replay_equivalence.py` enforces this.
