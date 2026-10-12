"""Synthetic kill-test data for the day-0 dry run (no cloud needed).

Writes, in the exact formats the real tools produce:
  raw/<node>/<node>-<UTC>.jsonl.gz     collector boundary records (every 10 s) with a header record
  runner/<arm>/steps.jsonl              schedule runner step log (days 2-5) and fault-day load steps (day 6)
  runner/<arm>/repairs.jsonl            repair start and end per node
  faults/faults.jsonl                   fault runner episode log (day 6)
  capacity-<arm>.json, hosts.json       calibration output and node addresses
  config-synth.json                     the configuration with schedule durations scaled by --scale

Healthy fields follow smooth load curves with AR(1) noise in log units (node-specific and a cluster-wide
component); fault overlays move the target fields; --bias injects a known shift (field:node:day:amount in D0)
so the dry run can show a kill as well as a go.
"""
from __future__ import annotations

import copy
import gzip
import json
import math
import os

import numpy as np

from .config import delta0
from .dayplan import day_plan
from .episodes import episodes

T0_DEFAULT = 1791331200          # 2026-10-07 00:00:00 UTC, a whole multiple of 10 s
CLK = 100
NCPU = 2


def scaled_config(cfg: dict, scale: float) -> dict:
    c = copy.deepcopy(cfg)
    s = c["schedule"]
    if scale == 1.0:
        return c
    s["block_step_min"] *= scale
    s["sweep"]["step_min"] *= scale
    for k in ("minutes", "step_min", "period_min"):
        s["diurnal"][k] *= scale
    for k in ("low_min", "idle_min"):
        s["trough"][k] *= scale
    for k in ("burst_min", "drain_min"):
        s["burst"][k] *= scale
    s["repair"]["minutes"] *= scale
    for k in ("base_min", "spike_min"):
        s["spikes"][k] *= scale
    s["mix_change"]["minutes"] *= scale
    s["hotspot"]["minutes"] *= scale
    s["buffer"]["minutes"] *= scale
    s["transient_s"] = max(10, int(round(s["transient_s"] * scale / 10.0)) * 10)
    c["analysis"]["segment_intervals"] = max(6, int(round(c["analysis"]["segment_intervals"] * scale)))
    c["synthetic_scale"] = scale
    return c


class _AR1:
    def __init__(self, rng, n, sigma, rho):
        self.x = np.empty(n)
        e = rng.normal(0.0, sigma * math.sqrt(1 - rho * rho), n)
        self.x[0] = rng.normal(0.0, sigma)
        for i in range(1, n):
            self.x[i] = rho * self.x[i - 1] + e[i]


def _timeline(cfg_s: dict, t0: int, days, hotspot_pct: float, faults: bool, fault_scale: float, fault_day: int = 6):
    """Per 10-s slot: level, mix, idle, hotspot, repair flags; plus the steps and fault episodes."""
    steps, eps = [], []
    t = t0
    for day in days:
        plan = day_plan(cfg_s, day, hotspot_pct)
        for st in plan:
            steps.append(dict(st.as_dict(), day=day, planned_start=t + st.offset_s,
                              planned_end=t + st.offset_s + st.dur_s))
        t += sum(st.dur_s for st in plan)
    end_healthy = t
    if faults:
        f = cfg_s["faults"]
        tt = end_healthy + 600
        seq = 1000
        for ep in episodes(cfg_s):                     # the configuration's table, else the kill test's matrix
            base = int(f["baseline_s"] * fault_scale)
            dur = int(f["fault_s"] * fault_scale)
            rec = int((f["recovery_long_s"] if ep.long_recovery else f["recovery_s"]) * fault_scale)
            settle = 120
            rows = [("settle", settle), ("baseline", base), ("fault", dur), ("recovery", rec)]
            st0 = tt
            for phase, d in rows:
                steps.append({"seq": seq, "seg": "fault", "level_pct": float(ep.level_pct), "dur_s": d,
                              "offset_s": 0, "mix": "normal", "idle": False, "hotspot": False, "repair": False,
                              "phase": phase, "day": fault_day, "planned_start": tt, "planned_end": tt + d,
                              "episode": ep.n})
                seq += 1
                tt += d
            eps.append({"event": "episode", "n": ep.n, "fault": ep.fault, "level_pct": ep.level_pct,
                        "node_index": ep.node_index, "baseline_start": st0 + settle,
                        "fault_start": st0 + settle + base, "fault_end": st0 + settle + base + dur,
                        "recovery_end": st0 + settle + base + dur + rec, "gate_flagged": False, "gate_wait_s": 0})
        t = tt + 300
    return steps, eps, t


def generate(out: str, cfg: dict, scale: float = 0.25, fault_scale: float = 1.0, seed: int = 7,
             noise: float = 0.06, rho: float = 0.5, bias: list | None = None, faults: bool = True,
             days=(2, 3, 4, 5), t0: int = T0_DEFAULT, fault_day: int = 6, jolokia_latency: bool = False) -> dict:
    """jolokia_latency (A10, WP6): also write Cassandra's local read latency totals (jmx tbl_read_total_us),
    deterministic (no random draws, so every other series is unchanged): slower under disk delay and the memory
    hog, as the slowed-node gate needs."""
    rng = np.random.default_rng(seed)
    cfg_s = scaled_config(cfg, scale)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "config-synth.json"), "w") as f:
        json.dump(cfg_s, f, indent=1)
    D0 = delta0(cfg)
    bias = [b if isinstance(b, (tuple, list)) else tuple(b.split(":")) for b in (bias or [])]
    bias = [(fld, node, int(day), float(amt)) for fld, node, day, amt in bias]
    nodes_all = [n for a in cfg["arms"].values() for n in a["nodes"]]
    hosts = {n: f"10.110.0.{11 + i}" for i, n in enumerate(nodes_all)}
    with open(os.path.join(out, "hosts.json"), "w") as f:
        json.dump(hosts, f, indent=1)
    summary = {"hosts": hosts, "arms": {}}
    fpath = os.path.join(out, "faults", "faults.jsonl")
    if os.path.exists(fpath):
        os.remove(fpath)
    for ai, (arm, spec) in enumerate(cfg["arms"].items()):
        nodes = spec["nodes"]
        c100 = 4200.0 if arm == "shared" else 5600.0          # cluster client ops/s at 100%
        hotspot_pct = 40.0
        steps, eps, t_end = _timeline(cfg_s, t0, days, hotspot_pct, faults, fault_scale, fault_day)
        # per-node req/s at 100% with the normal mix: coordinated 1/3 + local reads 3/4*2/3 + local writes 1/4
        x100 = {n: c100 * (1 / 3 + 0.75 * 2 / 3 + 0.25) for n in nodes}
        cap = {"arm": arm, "client_ops_100": c100, "x100": x100, "hotspot_pct": hotspot_pct,
               "work_per_op": {"5": 1.08, "20": 1.08, "95": 1.08}, "synthetic": True}
        with open(os.path.join(out, f"capacity-{arm}.json"), "w") as f:
            json.dump(cap, f, indent=1)
        rdir = os.path.join(out, "runner", arm)
        os.makedirs(rdir, exist_ok=True)
        repairs = []
        with open(os.path.join(rdir, "steps.jsonl"), "w") as f:
            for st in steps:
                hn = nodes[(st["day"] - 2) % len(nodes)] if st.get("hotspot") else None
                rate = c100 * st["level_pct"] / 100.0
                row = dict(st, arm=arm, start=st["planned_start"], end=st["planned_end"], hotspot_node=hn,
                           offered_rate=rate, achieved_rate=rate * 0.999)
                f.write(json.dumps(row) + "\n")
                if st.get("repair"):
                    d = (st["planned_end"] - st["planned_start"]) / len(nodes)
                    for i, n in enumerate(nodes):
                        repairs.append({"arm": arm, "day": st["day"], "node": n, "start": st["planned_start"] + i * d,
                                        "end": st["planned_start"] + (i + 1) * d})
        with open(os.path.join(rdir, "repairs.jsonl"), "w") as f:
            for r in repairs:
                f.write(json.dumps(r) + "\n")
        if faults:
            fdir = os.path.join(out, "faults")
            os.makedirs(fdir, exist_ok=True)
            with open(os.path.join(fdir, "faults.jsonl"), "a") as f:
                for e in eps:
                    f.write(json.dumps(dict(e, arm=arm, node=nodes[e["node_index"]])) + "\n")
        _write_nodes(out, cfg_s, arm, nodes, hosts, steps, eps if faults else [], repairs, t0 - 600, t_end, rng,
                     noise, rho, bias, D0, x100, c100, jolokia_latency)
        summary["arms"][arm] = {"steps": len(steps), "episodes": len(eps), "t_end": t_end}
    return summary


def _write_nodes(out, cfg_s, arm, nodes, hosts, steps, eps, repairs, t_start, t_end, rng, noise, rho, bias, D0,
                 x100, c100, jolokia_latency=False):
    N = int((t_end - t_start) // 10) + 1
    T = t_start + 10 * np.arange(N)                 # boundary times; slot k covers (T[k-1], T[k]]
    mid = T - 5.0
    level = np.zeros(N)
    readf = np.full(N, 0.75)
    idle = np.zeros(N, bool)
    hot = np.full(N, -1)
    day_of = np.full(N, -1)
    drain = np.zeros(N)
    starts = np.array([s["planned_start"] for s in steps], float)
    order = np.argsort(starts)
    S = [steps[i] for i in order]
    starts = starts[order]
    k = np.searchsorted(starts, mid, side="right") - 1
    for i in range(N):
        j = k[i]
        if j < 0 or mid[i] >= S[j]["planned_end"]:
            level[i] = 0.0 if mid[i] > starts[0] else 0.5
            continue
        st = S[j]
        level[i] = st["level_pct"] / 100.0
        idle[i] = bool(st.get("idle"))
        day_of[i] = st["day"]
        readf[i] = {"normal": 0.75, "burst": 0.25, "change": 0.5}[st.get("mix", "normal")]
        if st.get("hotspot"):
            hot[i] = (st["day"] - 2) % len(nodes)
        if st.get("phase") == "drain":
            drain[i] = math.exp(-(mid[i] - st["planned_start"]) / 300.0)
    level[idle] = 0.0
    client = level * c100 * (1.0 + 0.004 * rng.normal(size=N))
    in_rep = {n: np.zeros(N) for n in nodes}
    for r in repairs:
        in_rep[r["node"]][(mid >= r["start"]) & (mid < r["end"])] = 1.0
    # fault overlays per node index
    fault = {j: np.full(N, "", dtype=object) for j in range(len(nodes))}
    for e in eps:
        j = e["node_index"]
        m = (mid >= e["fault_start"]) & (mid < e["fault_end"])
        fault[j][m] = e["fault"]
    # cluster-wide (common) components per field, then per-node ones
    common = {f: _AR1(rng, N, noise * 0.4, rho).x for f in ("F2", "F3", "F7", "LINK")}
    recs = {}
    load = {}
    for j, n in enumerate(nodes):
        cr = np.where(hot >= 0, np.where(hot == j, client, 0.0), client / 3.0)
        tr = client * readf * 2.0 / 3.0
        tw = client * (1.0 - readf)
        req = (cr + tr + tw) * 10.0
        u = np.clip(req / 10.0 / x100[n], 0.0, 1.2)
        load[n] = u
        recs[n] = {"cr_r": cr * readf * 10.0, "cr_w": cr * (1 - readf) * 10.0, "tr": tr * 10.0, "tw": tw * 10.0,
                   "req": req, "u": u}
    D = len(nodes)
    for j, n in enumerate(nodes):
        R = recs[n]
        u = np.maximum(R["u"], 0.002)
        fj = fault[j]
        def b(field):
            out = np.zeros(N)
            for fld, node, day, amt in bias:
                if fld == field and node == n:
                    out[day_of == day] += amt * D0
            return out
        dayoff = {f: np.zeros(N) for f in ("F2", "F3", "F7", "LINK")}
        for f in dayoff:
            for d in np.unique(day_of[day_of >= 0]):
                dayoff[f][day_of == d] = rng.normal(0.0, noise * 0.08)
        node_off = rng.normal(0.0, 0.05, 4)
        ln2 = math.log(3.2e-4) + np.log1p(0.06 / u) + node_off[0] + common["F2"] + _AR1(rng, N, noise, rho).x \
            + dayoff["F2"] + b("F2") + 0.06 * drain + 0.05 * in_rep[n] \
            + np.where(np.isin(fj, ["cpu", "cpu_large"]), 0.03, 0.0)
        cpu_s = np.exp(ln2) * R["req"]
        qf = u / np.maximum(1.0 - 0.85 * u, 0.05)
        ln3 = math.log(2e-5) + np.log(0.2 + qf) + node_off[1] + common["F3"] + _AR1(rng, N, noise * 1.3, 0.6).x \
            + dayoff["F3"] + b("F3")
        ln3 = ln3 + np.where(fj == "cpu", np.log1p(4 * u), 0.0) + np.where(fj == "cpu_large", np.log1p(8 * u), 0.0)
        wait_s = np.exp(ln3) * R["req"]
        lat_base = 0.5 * (1.0 + 1.5 * u ** 2)
        ln7 = np.log(lat_base) + node_off[2] + common["F7"] + _AR1(rng, N, noise, rho).x + dayoff["F7"] + b("F7") \
            + 0.1 * drain + 0.1 * in_rep[n] + np.where(fj == "mem", 0.25, 0.0) + np.where(fj == "disk", 0.5, 0.0)
        lat = np.exp(ln7) + np.where(fj == "ddelay", 1.0, 0.0)
        reads_io = rng.poisson(np.maximum(R["tr"] * 0.25 * np.where(fj == "mem", 3.0, 1.0), 0))
        writes_io = rng.poisson(np.maximum(R["tw"] * 0.02 + 20, 0))
        ios = reads_io + writes_io
        rms = lat * reads_io
        wms = lat * writes_io * 1.2
        steal_rate = (0.004 if arm == "shared" else 0.0004) * np.exp(b("F4"))
        busy_ticks = np.minimum(cpu_s * CLK + 8, NCPU * 10 * CLK * 0.98)
        steal = rng.poisson(steal_rate * busy_ticks)
        maj_rate = 0.01 * (1 + 0.5 * u) * np.where(fj == "mem", 20.0, 1.0) * np.exp(b("F5"))
        majf = rng.negative_binomial(30, 30 / (30 + np.maximum(maj_rate * R["req"], 1e-9)))
        refault_file = rng.poisson(np.maximum(R["tr"] * 0.005, 0))
        tx = rng.poisson(R["req"] * 2.0 + 50)
        rx = rng.poisson(R["req"] * 2.0 + 50)
        drops = rng.poisson(tx * 1e-7)
        outsegs = (tx * 0.95).astype(np.int64)
        retr_rate = 2e-5 * np.where(fj == "net", 250.0, 1.0)
        retr = rng.poisson(outsegs * retr_rate)
        # cumulative counters
        cum = lambda x: np.cumsum(np.asarray(x, float))
        ut = cum(np.round(cpu_s * CLK * 0.8))
        st_ = cum(np.round(cpu_s * CLK * 0.2))
        cpu_user = cum(np.round(cpu_s * CLK * 0.8) + 5)
        cpu_sys = cum(np.round(cpu_s * CLK * 0.2) + 3)
        cpu_steal = cum(steal)
        busy_inc = np.round(cpu_s * CLK) + 8 + steal
        cpu_idle = cum(np.maximum(NCPU * 10 * CLK - busy_inc, 0))
        thr_wait_all = cum(np.round(wait_s * 1e9))
        thr_wait_req = cum(np.round(wait_s * 0.8e9))
        thr_ut_req = cum(np.round(cpu_s * CLK * 0.7))
        j_tr, j_tw = cum(np.round(R["tr"])), cum(np.round(R["tw"]))
        j_crr, j_crw = cum(np.round(R["cr_r"])), cum(np.round(R["cr_w"]))
        if jolokia_latency:
            lat_us = 300.0 * (1.0 + u) * np.where(fj == "ddelay", 3.0, np.where(fj == "mem", 2.0, 1.0))
            j_tr_us = cum(np.round(np.round(R["tr"]) * lat_us))
        cp_bytes = cum(np.round(R["tw"] * 1024 * 3 * (1 + 3 * drain)))
        d_reads, d_writes = cum(reads_io), cum(writes_io)
        d_rms, d_wms = cum(np.round(rms)), cum(np.round(wms))
        d_rsect, d_wsect = cum(reads_io * 8), cum(writes_io * 128)
        d_ioms = cum(np.minimum(np.round((rms + wms) * 0.6), 10000))
        net_tx, net_rx, net_drop = cum(tx), cum(rx), cum(drops)
        tcp_out, tcp_ret, tcp_in = cum(outsegs), cum(retr), cum(rx)
        vm_maj, vm_ref = cum(majf), cum(refault_file)
        psi_cpu = cum(np.round(np.clip(busy_inc / (NCPU * 10 * CLK), 0, 1) ** 2 * 3e6))
        psi_io = cum(np.round(np.clip((rms + wms) / 1e4, 0, 1) * 2e6))
        psi_mem = cum(np.where(fj == "mem", 4e5, 1e3))
        cg_cpu_psi = cum(np.round(wait_s * 1e6 * 0.9))
        cg_maj = cum(np.round(majf * 0.9))
        # links: this node monitors every peer; RTT depends on the target's load, netem affects both directions
        peers = [p for p in nodes if p != n]
        link_rtt, link_ret, link_segs = {}, {}, {}
        for p in peers:
            jp = nodes.index(p)
            up = load[p]
            ln_r = math.log(0.25) + np.log1p(0.5 * up) + common["LINK"] * 0.5 + _AR1(rng, N, noise, rho).x + b("LINK")
            r = np.exp(ln_r) + np.where((fault[jp] == "net") | (fj == "net"), 1.0, 0.0)
            segs = rng.poisson(R["req"] * 0.4 + 20)
            rr = 2e-5 * np.where((fault[jp] == "net") | (fj == "net"), 250.0, 1.0)
            link_rtt[p] = r
            link_segs[p] = cum(segs)
            link_ret[p] = cum(rng.poisson(segs * rr))
        _dump(out, n, arm, hosts, T, peers, locals())


def _dump(out, n, arm, hosts, T, peers, v):
    ndir = os.path.join(out, "raw", n)
    os.makedirs(ndir, exist_ok=True)
    fh, hour = None, None
    hdr = {"hdr": {"host": n, "arm": arm, "version": "kt-synth", "clk_tck": CLK, "started": float(T[0]),
                   "devices": {"data": "dm-0", "slaves": ["vdb"], "disks": ["vda", "vdb"]}, "cfg": {"synthetic": True}}}
    rport = {p: 40000 + i for i, p in enumerate(peers)}
    for k in range(len(T)):
        t = float(T[k])
        h = int(t // 3600)
        if h != hour:
            if fh:
                fh.close()
            stamp = __import__("time").strftime("%Y%m%dT%H%M%S", __import__("time").gmtime(t))
            fh = gzip.open(os.path.join(ndir, f"{n}-{stamp}.jsonl.gz"), "wt", encoding="utf-8", compresslevel=3)
            fh.write(json.dumps(hdr) + "\n")
            hour = h
        i = lambda name: int(v[name][k])
        rec = {"s": int(t), "t": t + 0.004, "m": t,
               "cpu": [i("cpu_user"), 0, i("cpu_sys"), i("cpu_idle"), 0, 0, 0, i("cpu_steal"), 0, 0],
               "psi": {"cpu": [i("psi_cpu"), 0], "memory": [i("psi_mem"), 0], "io": [i("psi_io"), 0]},
               "vm": {"pgmajfault": i("vm_maj"), "pswpin": 0, "workingset_refault_file": i("vm_ref"),
                      "workingset_refault_anon": 0},
               "mem": {"MemAvailable": 1800 << 20, "Cached": 1500 << 20, "MemFree": 120 << 20},
               "la": [1.0, 1.0, 1.0],
               "disk": {"dm-0": [i("d_reads"), 0, i("d_rsect"), i("d_rms"), i("d_writes"), 0, i("d_wsect"), i("d_wms"),
                                 1, i("d_ioms"), 0],
                        "vdb": [i("d_reads"), 0, i("d_rsect"), int(v["d_rms"][k] * 0.95), i("d_writes"), 0,
                                i("d_wsect"), int(v["d_wms"][k] * 0.95), 1, i("d_ioms"), 0]},
               "net": {"eth1": [0, i("net_rx"), 0, 0, 0, 0, 0, 0, 0, i("net_tx"), 0, i("net_drop"), 0, 0, 0, 0]},
               "tcp": {"OutSegs": i("tcp_out"), "RetransSegs": i("tcp_ret"), "InSegs": i("tcp_in")},
               "pid": 4242,
               "proc": {"ut": i("ut"), "st": i("st_"), "majflt": i("vm_maj"), "nthr": 180},
               "cg": {"usage_usec": int((v["ut"][k] + v["st_"][k]) * 1e4), "cpu_psi": [i("cg_cpu_psi"), 0],
                      "memory_psi": [0, 0], "ms": {"pgmajfault": i("cg_maj")}},
               "self": [k // 50, k // 200],
               "thr": {"request": [i("thr_ut_req"), 0, 0, i("thr_wait_req"), 0, 64],
                       "all": [i("ut"), i("st_"), 0, i("thr_wait_all"), 0, 180]},
               "jmx": {"tbl_read_count": i("j_tr"), "tbl_write_count": i("j_tw"), "cr_read_count": i("j_crr"),
                       "cr_write_count": i("j_crw"), "cp_bytes": i("cp_bytes"), "tbl_live_sstables": 8,
                       "tbl_pending_compactions": 0, "cp_pending": 0,
                       **({"tbl_read_total_us": i("j_tr_us")} if "j_tr_us" in v else {})},
               "ss": [{"peer": hosts[p], "lport": 7000, "rport": rport[p], "dir": "out",
                       "rtt": round(float(v["link_rtt"][p][k]), 3), "rttvar": 0.05,
                       "retrans": int(v["link_ret"][p][k]), "segs_out": int(v["link_segs"][p][k])} for p in peers],
               "dt": 0.01}
        fh.write(json.dumps(rec, separators=(",", ":")) + "\n")
    if fh:
        fh.close()
