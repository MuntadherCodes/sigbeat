#!/usr/bin/env python3
"""Generate the synthetic campaign under analysis/tests/synthetic/ (DATA_FORMATS.md layout).

3 Cassandra nodes n01..n03, 7 episodes (cpu/high, disk/med, net/low, mem/high, crash,
spike, spike-single on coordinator n02 — PROTOCOL §11 A1), gossip arrivals ~1 s +- 150 ms with the target's intervals stretching under the
cpu and net faults and stopping during the crash, signatures encoded with sigcodec whose
fields rise during the injected resource's fault window (and only the coordinator's cpu_psi
during the spike-single window, without any fault), oob.jsonl every 5 s, echo.jsonl at
1 Hz, ground_truth.jsonl (with one aborted line before the ok line of episode 3),
manifest.json, clock.jsonl and overhead.jsonl. Seeded and small.

    python3 make_synthetic.py [--out DIR] [--seed 20260915]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcodec  # noqa: E402

T0 = 1758556800000            # 2026-09-22T16:00:00Z
NODES = ["n01", "n02", "n03"]
IPS = {"n01": "10.0.1.11", "n02": "10.0.1.12", "n03": "10.0.1.13", "c0": "10.0.1.10", "w0": "10.0.1.30"}
BASELINE_S, FAULT_S, RECOVERY_S, GAP_S = 60, 120, 90, 10
CRASH_RESTART_MS = 35000
CAMPAIGN_ID = "synthetic-2026-09-22"

EPISODES = [
    {"episode_id": 1, "target": "n01", "fault": "cpu", "severity": "high",
     "mechanism": "cgroup-cpu.max", "params": {"quota": "20000 200000"}},
    {"episode_id": 2, "target": "n02", "fault": "disk", "severity": "med",
     "mechanism": "dm-delay", "params": {"delay_ms": 100}},
    {"episode_id": 3, "target": "n03", "fault": "net", "severity": "low",
     "mechanism": "tc-netem", "params": {"delay": "100ms 20ms"}},
    {"episode_id": 4, "target": "n01", "fault": "mem", "severity": "high",
     "mechanism": "cgroup-memory.high", "params": {"memory_high_pct": 50}},
    {"episode_id": 5, "target": "n02", "fault": "crash", "severity": None,
     "mechanism": "systemctl-kill", "params": {}},
    {"episode_id": 6, "target": None, "fault": "spike", "severity": None,
     "mechanism": "workload-spike", "params": {"threads": 64, "duration_s": 60, "node": "w0"}},
    # appended by amendment A1: the 7th episode comes last so that the first six keep their timing
    {"episode_id": 7, "target": "n02", "fault": "spike-single", "severity": None,
     "mechanism": "workload-spike-single", "params": {"threads": 64, "duration_s": 60, "node": "w0", "coordinator": "n02"}},
]
FAULTS = ("cpu", "mem", "disk", "net", "crash")
SPIKE_KINDS = ("spike", "spike-single")


def jdump(o):
    return json.dumps(o, separators=(", ", ": "))


def write_jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(jdump(r) + "\n")


class World:
    """Timeline plus the physical state of every node at any instant."""

    def __init__(self, rng: np.random.Generator):
        self.rng = rng
        t = T0 + 30000
        self.gt = []
        for ep in EPISODES:
            g = dict(ep)
            g["campaign_id"] = CAMPAIGN_ID
            g["t_episode_start"] = t
            g["t_start"] = t + BASELINE_S * 1000 + int(rng.integers(5, 40))
            if ep["fault"] in SPIKE_KINDS:
                g["t_end"] = g["t_start"] + 60000
                t_rev = g["t_start"] + FAULT_S * 1000
            elif ep["fault"] == "crash":
                g["t_end"] = g["t_start"] + FAULT_S * 1000 + CRASH_RESTART_MS + int(rng.integers(0, 40))
                t_rev = g["t_end"]
            else:
                g["t_end"] = g["t_start"] + FAULT_S * 1000 + int(rng.integers(5, 40))
                t_rev = g["t_end"]
            g["t_episode_end"] = t_rev + RECOVERY_S * 1000
            g["verified"] = True
            g["status"] = "ok"
            g["notes"] = ""
            self.gt.append(g)
            t = g["t_episode_end"] + GAP_S * 1000
        self.t_campaign_end = t + 5000
        self.by_target = {}
        for g in self.gt:
            if g["target"] and g["fault"] in FAULTS:      # a spike-single target is healthy: no fault
                self.by_target.setdefault(g["target"], []).append(g)
        self.spikes = [g for g in self.gt if g["fault"] == "spike"]
        self.single_spikes = [g for g in self.gt if g["fault"] == "spike-single"]

    def fault_at(self, node: str, t: int):
        """(fault, severity, progress 0..1) active on node at t, else None."""
        for g in self.by_target.get(node, []):
            if g["t_start"] <= t < g["t_end"]:
                return g["fault"], g["severity"], min(1.0, (t - g["t_start"]) / 8000.0)
        return None

    def spike_at(self, t: int) -> bool:
        return any(g["t_start"] <= t < g["t_end"] for g in self.spikes)

    def single_spike_at(self, node: str, t: int) -> bool:
        """True while `node` is the coordinator of a running spike-single episode."""
        return any(g["target"] == node and g["t_start"] <= t < g["t_end"] for g in self.single_spikes)

    def crashed(self, node: str, t: int) -> bool:
        f = self.fault_at(node, t)
        return f is not None and f[0] == "crash"

    # physical values of the nine fields on `node` at `t`
    def metrics(self, node: str, t: int) -> dict:
        rng = self.rng
        m = {
            "cpu_psi": max(0.0, rng.normal(2.0, 1.5)),
            "cpu_rq": max(0.0, rng.normal(0.8, 0.3)),
            "cpu_steal": max(0.0, rng.normal(0.5, 0.5)),
            "mem_psi": max(0.0, rng.normal(0.3, 0.3)),
            "mem_swap": float(rng.gamma(4.0, 2.0)),
            "disk_lat": math.exp(rng.normal(0.7, 0.3)),
            "disk_qd": max(0.0, rng.normal(0.5, 0.4)),
            "net_drop": 0.0,
            "net_rtx": float(rng.gamma(4.0, 0.4)),
        }
        if self.spike_at(t):
            m["cpu_psi"] += max(0.0, rng.normal(5.0, 2.0))
            m["cpu_rq"] += max(0.0, rng.normal(1.0, 0.4))
            m["disk_lat"] *= 1.3
            m["net_rtx"] += float(rng.gamma(2.0, 0.3))
        if self.single_spike_at(node, t):
            # only the coordinator's cpu_psi rises (well above the +5 of a cluster-wide spike); no fault
            m["cpu_psi"] += max(0.0, rng.normal(12.0, 3.0))
        f = self.fault_at(node, t)
        if f is not None:
            kind, sev, p = f
            if kind == "cpu":
                m["cpu_psi"] = max(0.0, rng.normal(2.0 + p * 68.0, 6.0))
                m["cpu_rq"] = max(0.0, rng.normal(0.8 + p * 5.5, 0.8))
            elif kind == "disk":
                m["disk_lat"] = max(0.0, rng.normal(110.0, 15.0))
                m["disk_qd"] = max(0.0, rng.normal(8.0, 2.0))
            elif kind == "net":
                m["net_rtx"] = max(0.0, rng.normal(12.0, 3.0))
                m["net_drop"] = float(rng.poisson(0.5))
            elif kind == "mem":
                m["mem_psi"] = max(0.0, rng.normal(0.3 + p * 45.0, 6.0))
                m["mem_swap"] = max(0.0, rng.normal(200.0 + p * 2800.0, 600.0))
        return m


def gen_signatures(world: World, node: str) -> list:
    """Signature publications (ts_ms, string, metrics) of one sender at ~1 Hz."""
    rng = world.rng
    out = []
    t = T0 + int(rng.integers(0, 400))
    while t < world.t_campaign_end:
        if world.crashed(node, t):
            g = [x for x in world.by_target[node] if x["fault"] == "crash"][0]
            t = g["t_end"] + 1500 + int(rng.integers(0, 500))
            continue
        f = world.fault_at(node, t)
        cpu_fault = f is not None and f[0] == "cpu"
        m = world.metrics(node, t)
        if cpu_fault:
            ages = {k: max(0.0, rng.normal(900.0 * f[2] + 150.0, 300.0)) for k in sigcodec.FIELDS}
            step = int(np.clip(rng.normal(1000.0 + 900.0 * f[2], 400.0), 500, 3500))
        else:
            ages = {k: max(0.0, rng.normal(120.0, 80.0)) for k in sigcodec.FIELDS}
            step = int(np.clip(rng.normal(1000.0, 30.0), 900, 1100)) + 0
        # occasionally a source read fails: field absent, age unknown
        vals = dict(m)
        if rng.random() < 0.01:
            k = str(rng.choice(sigcodec.FIELDS))
            vals[k] = None
            ages[k] = None
        s = sigcodec.encode(t, vals, ages)
        out.append((t, s))
        t += step
    return out


def gen_arrivals(world: World, monitor: str, target: str, sigs: list) -> list:
    """hb lines seen by `monitor` for `target`."""
    rng = world.rng
    rows = []
    ts = np.array([s[0] for s in sigs])
    t = T0 + int(rng.integers(50, 900))
    ver = 1000 + int(rng.integers(0, 100))
    while t < world.t_campaign_end:
        if world.crashed(target, t):
            g = [x for x in world.by_target[target] if x["fault"] == "crash"][0]
            t = g["t_end"] + 2000 + int(rng.integers(0, 800))
            ver += 5
            continue
        f = world.fault_at(target, t)
        delay = rng.uniform(100, 500)
        if f is not None and f[0] == "cpu":
            interval = rng.normal(1000.0 + 500.0 * f[2], 350.0)
        elif f is not None and f[0] == "net":
            interval = rng.normal(1100.0, 150.0)
            delay += rng.normal(100.0, 20.0)
        else:
            interval = rng.normal(1000.0, 150.0)
        if world.spike_at(t):
            interval += rng.normal(0.0, 50.0)
        interval = int(np.clip(interval, 300, 2600))
        # latest signature published before the gossip message left the sender
        idx = int(np.searchsorted(ts, t - delay, side="right")) - 1
        sig = sigs[idx][1] if idx >= 0 else None
        sig_ver = ver if sig is not None else None
        rows.append({"kind": "hb", "t": int(t), "monitor": monitor, "target": target,
                     "hb_ver": ver, "sig": sig, "sig_ver": sig_ver})
        ver += 1
        t += interval
    return rows


def gen_oob(world: World, monitor: str, target: str) -> list:
    rng = world.rng
    rows = []
    t = T0 + int(rng.integers(0, 5000))
    while t < world.t_campaign_end:
        if world.crashed(target, t):
            rows.append({"t": int(t), "monitor": monitor, "target": target, "ok": False,
                         "latency_ms": None, "metrics": None})
        else:
            f = world.fault_at(target, t)
            lat = rng.uniform(5, 20) + (rng.normal(100, 20) if f and f[0] == "net" else 0.0)
            m = {k: round(v, 2) for k, v in world.metrics(target, t).items()}
            rows.append({"t": int(t), "monitor": monitor, "target": target, "ok": True,
                         "latency_ms": round(lat, 1), "metrics": m})
        t += 5000
    return rows


def gen_echo(world: World, src: str, dst: str) -> list:
    rng = world.rng
    rows = []
    t = T0 + int(rng.integers(0, 1000))
    while t < world.t_campaign_end:
        if world.crashed(dst, t):
            rtt, to = None, True
        else:
            f = world.fault_at(dst, t)
            rtt = math.exp(rng.normal(0.9, 0.4))
            if f is not None:
                if f[0] == "net":
                    rtt += rng.normal(100.0, 20.0)
                elif f[0] == "cpu":
                    rtt += max(0.0, rng.normal(40.0, 30.0))
                elif f[0] == "mem":
                    rtt += max(0.0, rng.normal(10.0, 10.0))
                elif f[0] == "disk":
                    rtt += max(0.0, rng.normal(2.0, 1.0))
            to = rtt > 100.0
            rtt = None if to else round(rtt, 2)
        rows.append({"t": int(t), "src": src, "dst": dst, "rtt_ms": rtt, "timeout": bool(to), "deadline_ms": 100})
        t += 1000
    return rows


def gen_overhead(world: World) -> list:
    rng = world.rng
    rows = []
    for node in NODES:
        t = T0
        while t < world.t_campaign_end:
            rows.append({"kind": "sig_bytes", "t": int(t), "node": node, "bytes": 40,
                         "gossip_state_bytes": int(rng.normal(420, 25))})
            rows.append({"kind": "sender_cpu", "t": int(t), "node": node,
                         "collector_cpu_us_per_s": round(float(rng.normal(180.0, 30.0)), 1)})
            t += 10000
        t = T0
        while t < world.t_campaign_end:
            for d, base in (("timeout", 300), ("phi-cassandra", 900), ("phi-normal", 1400),
                            ("phi-oob", 1000), ("iaso", 700), ("sigphi", 2100), ("sigphi-rel", 2300)):
                rows.append({"kind": "monitor_compute", "t": int(t), "node": node, "detector": d,
                             "interpret_ns_p50": int(rng.normal(base, base * 0.1)),
                             "interpret_ns_p99": int(rng.normal(base * 4.5, base * 0.5)),
                             "calls": int(rng.integers(100000, 140000))})
            t += 60000
    t = world.t_campaign_end + 60000
    for rep in range(1, 6):
        bases = {node: rng.normal(800000, 20000) for node in NODES}
        for enabled in (False, True):
            for node in NODES:
                base = bases[node] * rng.normal(1.0, 0.002)
                extra = 1.012 if enabled else 1.0
                rows.append({"kind": "port7000", "t": int(t), "node": node, "window_s": 60,
                             "signature_enabled": enabled, "rep": rep,
                             "bytes_in": int(base * extra), "bytes_out": int(base * 0.985 * extra), "sockets": 4})
            t += 90000
    return rows


def generate(out: Path, seed: int) -> None:
    rng = np.random.default_rng(seed)
    world = World(rng)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {
        "campaign_id": CAMPAIGN_ID, "created": T0, "git_hash": "synthetic", "cassandra_version": "4.1.9",
        "sigphi_version": "1.0.0", "seed": seed, "nodes": IPS, "cassandra_nodes": NODES,
        "params": {
            "baseline_s": BASELINE_S, "fault_s": FAULT_S, "recovery_s": RECOVERY_S,
            "clock_gate_ms": 5, "workload_rate": 1500, "spike_duration_s": 60,
            "detectors": {"sigphi": {"window": 200, "fusion": "max", "tau_s": 3.0, "gamma": 0.5, "threshold": 8.0},
                          "sigphi-rel": {"window": 200, "fusion": "max", "tau_s": 3.0, "gamma": 0.5, "threshold": 8.0,
                                         "min_peers": 3},
                          "phi-cassandra": {"threshold": 8.0}, "phi-normal": {"threshold": 8.0},
                          "timeout": {"timeout_s": 5.0}, "phi-oob": {"threshold": 8.0, "scale": 1.0},
                          "iaso": {"ratio": 0.5, "deadline_ms": 100, "window_s": 10}},
        },
        "episodes": [{"episode_id": e["episode_id"], "target": e["target"], "fault": e["fault"],
                      "severity": e["severity"]} for e in EPISODES],
    }
    with open(out / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1)
    # ground truth: an aborted attempt of episode 3 (quiescence gate) precedes its ok line
    gt_lines = []
    for g in world.gt:
        if g["episode_id"] == 3:
            gt_lines.append({"episode_id": 3, "campaign_id": CAMPAIGN_ID, "target": g["target"], "fault": g["fault"],
                             "severity": g["severity"], "mechanism": None, "params": {},
                             "t_episode_start": None, "t_start": None, "t_end": None,
                             "t_episode_end": g["t_episode_start"] - 3000, "verified": False,
                             "status": "aborted", "notes": "quiescence gate: detectors not quiet (synthetic)"})
        gt_lines.append({k: g[k] for k in ("episode_id", "campaign_id", "target", "fault", "severity", "mechanism",
                                             "params", "t_episode_start", "t_start", "t_end", "t_episode_end",
                                             "verified", "status", "notes")})
    write_jsonl(out / "ground_truth.jsonl", gt_lines)
    clock = []
    for g in world.gt:
        for node in NODES + ["w0"]:
            clock.append({"t": g["t_episode_start"] - 8000, "episode_id": g["episode_id"], "node": node,
                          "offset_ms": round(float(rng.normal(0.0, 0.6)), 3), "stratum": 3, "ok": True})
        clock.append({"t": g["t_episode_start"] - 8000, "episode_id": g["episode_id"], "node": "c0",
                      "offset_ms": round(float(rng.normal(0.0, 1.5)), 3), "stratum": 2, "ok": True, "gated": False})
    write_jsonl(out / "clock.jsonl", clock)
    write_jsonl(out / "overhead.jsonl", gen_overhead(world))
    sigs = {n: gen_signatures(world, n) for n in NODES}
    for monitor in NODES:
        trace, oob, echo = [], [], []
        for target in NODES:
            if target == monitor:
                continue
            trace += gen_arrivals(world, monitor, target, sigs[target])
            oob += gen_oob(world, monitor, target)
            echo += gen_echo(world, monitor, target)
        trace.sort(key=lambda r: (r["t"], r["target"]))
        oob.sort(key=lambda r: (r["t"], r["target"]))
        echo.sort(key=lambda r: (r["t"], r["dst"]))
        write_jsonl(out / "nodes" / monitor / "trace.jsonl", trace)
        write_jsonl(out / "nodes" / monitor / "oob.jsonl", oob)
        write_jsonl(out / "nodes" / monitor / "echo.jsonl", echo)
        with open(out / "nodes" / monitor / "system.log", "w", encoding="utf-8") as f:
            f.write(f"INFO synthetic Cassandra log for {monitor}, campaign {CAMPAIGN_ID}\n")
    print(f"synthetic campaign written to {out}: {len(world.gt)} episodes, "
          f"{sum(len(s) for s in sigs.values())} signatures")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "tests" / "synthetic"))
    ap.add_argument("--seed", type=int, default=20260915)
    args = ap.parse_args(argv)
    generate(Path(args.out), args.seed)


if __name__ == "__main__":
    main()
