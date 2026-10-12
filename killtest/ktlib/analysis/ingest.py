"""Raw collector records -> 10-second interval tables (one per node) and link tables (one per monitor).

Only boundary records (those carrying per-thread and Jolokia data, written at s % 10 == 0) are used: every field
is a ratio or rate of cumulative counters between two consecutive boundaries, over the real elapsed time.
Each file's header (devices) applies to that file's records.
"""
from __future__ import annotations

import glob
import gzip
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import days as days_of, optional

NAN = float("nan")
THREAD_CLASSES = ["request", "netio", "messaging", "compaction", "flush", "repair", "gc", "jit", "jolokia",
                  "other", "all"]
CPU_NAMES = ["user", "nice", "sys", "idle", "iowait", "irq", "softirq", "steal"]
VM_KEYS = ["pgfault", "pgmajfault", "pswpin", "pswpout", "workingset_refault_anon", "workingset_refault_file",
           "pgscan_kswapd", "pgscan_direct"]
DISK_COLS = ["reads", "rmerged", "rsect", "rms", "writes", "wmerged", "wsect", "wms", "inflight", "ioms", "wtime"]
GAUGES = {"s", "t", "pid", "dev", "mem_avail", "mem_cached", "mem_free", "la1", "dm_inflight", "sl_inflight",
          "j_tbl_live_sstables", "j_tbl_pending_compactions", "j_tbl_memtable_live_bytes", "j_tbl_live_disk_bytes",
          "j_cp_pending", "j_tp_read_pending", "j_tp_mutation_pending", "j_heap_used", "j_storage_load",
          "thr_n_request", "thr_n_all"}


# ------------------------------------------------------------------ reading
def iter_records(path: str):
    """Yield JSON records from a .jsonl.gz file; tolerate a truncated tail (collector crash, file in progress)."""
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    return
    except (EOFError, OSError, gzip.BadGzipFile):
        return


def file_start(path: str) -> float | None:
    """UTC start time encoded in a collector file name (<host>-YYYYmmddTHHMMSS.jsonl.gz[.part])."""
    import calendar
    import re
    import time as _time
    m = re.search(r"-(\d{8}T\d{6})\.jsonl\.gz", os.path.basename(path))
    if not m:
        return None
    return float(calendar.timegm(_time.strptime(m.group(1), "%Y%m%dT%H%M%S")))


def load_node_records(paths: list[str], t_max: float | None = None) -> tuple[dict, list[dict]]:
    """Boundary records of one node. With t_max, files that start after it are never opened and later
    records are dropped as they are read (sealed test days stay unread)."""
    hdr, recs = {}, []
    for p in sorted(paths):
        fs = file_start(p)
        if t_max is not None and fs is not None and fs > t_max:
            continue
        hdr_file = None
        for r in iter_records(p):
            if "hdr" in r:
                if not hdr:
                    hdr = r["hdr"]
                hdr_file = r["hdr"].get("devices")
                continue
            if t_max is not None and r.get("t", 0) > t_max + 10:
                break
            if "thr" in r or "jmx" in r:
                if hdr_file is not None:
                    r["_devices"] = hdr_file
                recs.append(r)
    recs.sort(key=lambda r: r["t"])
    return hdr, recs


def node_files(raw_dir: str, node: str) -> list[str]:
    pats = [os.path.join(raw_dir, node, "*.jsonl.gz"), os.path.join(raw_dir, f"{node}-*.jsonl.gz"),
            os.path.join(raw_dir, node, "*.jsonl.gz.part")]
    out = []
    for p in pats:
        out += glob.glob(p)
    return sorted(set(out))


# ------------------------------------------------------------------ flattening
def flatten(rec: dict, devices: dict | None, iface: str) -> dict:
    devices = rec.get("_devices") or devices
    o: dict = {"s": rec.get("s"), "t": rec.get("t"), "pid": rec.get("pid"),
               "dev": (devices or {}).get("data")}
    cpu = rec.get("cpu") or []
    for i, n in enumerate(CPU_NAMES):
        o[f"cpu_{n}"] = cpu[i] if i < len(cpu) else NAN
    psi = rec.get("psi") or {}
    for r, k in (("cpu", "cpu"), ("memory", "mem"), ("io", "io")):
        v = psi.get(r) or [NAN, NAN]
        o[f"psi_{k}_some"], o[f"psi_{k}_full"] = (v + [NAN, NAN])[:2]
    vm = rec.get("vm") or {}
    for k in VM_KEYS:
        o[f"vm_{k}"] = vm.get(k, NAN)
    mem = rec.get("mem") or {}
    o["mem_avail"], o["mem_cached"], o["mem_free"] = mem.get("MemAvailable", NAN), mem.get("Cached", NAN), mem.get("MemFree", NAN)
    la = rec.get("la") or [NAN]
    o["la1"] = la[0]
    disk = rec.get("disk") or {}
    dev = (devices or {}).get("data")
    slaves = (devices or {}).get("slaves") or []
    for prefix, name in (("dm", dev), ("sl", slaves[0] if slaves else None)):
        v = disk.get(name) if name else None
        for i, c in enumerate(DISK_COLS):
            o[f"{prefix}_{c}"] = v[i] if v and i < len(v) else NAN
    net = (rec.get("net") or {}).get(iface)
    names = {1: "rx_pkts", 2: "rx_errs", 3: "rx_drop", 9: "tx_pkts", 10: "tx_errs", 11: "tx_drop", 0: "rx_bytes", 8: "tx_bytes"}
    for i, c in names.items():
        o[f"net_{c}"] = net[i] if net and i < len(net) else NAN
    tcp = rec.get("tcp") or {}
    o["tcp_outsegs"], o["tcp_retrans"], o["tcp_insegs"] = tcp.get("OutSegs", NAN), tcp.get("RetransSegs", NAN), tcp.get("InSegs", NAN)
    pr = rec.get("proc") or {}
    o["proc_ut"], o["proc_st"], o["proc_majflt"] = pr.get("ut", NAN), pr.get("st", NAN), pr.get("majflt", NAN)
    cg = rec.get("cg") or {}
    o["cg_usage_us"] = cg.get("usage_usec", NAN)
    o["cg_throttled_us"] = cg.get("throttled_usec", NAN)
    o["cg_cpu_some_us"] = (cg.get("cpu_psi") or [NAN])[0]
    o["cg_mem_some_us"] = (cg.get("memory_psi") or [NAN])[0]
    ms = cg.get("ms") or {}
    o["cg_pgmajfault"] = ms.get("pgmajfault", NAN)
    o["cg_ws_ref_file"] = ms.get("workingset_refault_file", NAN)
    o["cg_ws_ref_anon"] = ms.get("workingset_refault_anon", NAN)
    thr = rec.get("thr") or {}
    for cls in THREAD_CLASSES:
        v = thr.get(cls)
        o[f"thr_{cls}_ut"] = v[0] if v else (0 if thr else NAN)
        o[f"thr_{cls}_st"] = v[1] if v else (0 if thr else NAN)
        o[f"thr_{cls}_run"] = v[2] if v else (0 if thr else NAN)
        o[f"thr_{cls}_wait"] = v[3] if v else (0 if thr else NAN)
    o["thr_n_request"] = (thr.get("request") or [0] * 6)[5] if thr else NAN
    o["thr_n_all"] = (thr.get("all") or [0] * 6)[5] if thr else NAN
    for k, v in (rec.get("jmx") or {}).items():
        o[f"j_{k}"] = v
    me = rec.get("self") or [NAN, NAN]
    o["self_ut"], o["self_st"] = me[0], me[1]
    return o


def records_to_intervals(records: list[dict], hdr: dict, node: str, iface: str = "eth1") -> pd.DataFrame:
    """Boundary records -> one row per interval with deltas of every cumulative counter."""
    if len(records) < 2:
        return pd.DataFrame()
    devices = hdr.get("devices") or {}
    rows = [flatten(r, devices, iface) for r in records]
    B = pd.DataFrame(rows).sort_values("t").reset_index(drop=True)
    B = B.drop_duplicates(subset="s", keep="last").reset_index(drop=True)
    counters = [c for c in B.columns if c not in GAUGES and B[c].dtype != object]
    num = B[counters].apply(pd.to_numeric, errors="coerce")
    D = num.diff()
    D = D.where(D >= 0)                          # counter reset -> NaN
    cols = {"node": node, "t0": B["t"].shift(1), "t1": B["t"], "s0": B["s"].shift(1)}
    cols["dt"] = cols["t1"] - cols["t0"]
    cols["g"] = np.round(cols["s0"] / 10.0)
    same_pid = (B["pid"] == B["pid"].shift(1)) & B["pid"].notna()
    same_dev = (B["dev"] == B["dev"].shift(1)) | B["dev"].isna()
    cols["ok"] = same_pid & same_dev & cols["dt"].between(5, 15)
    for c in counters:
        if c in ("s", "t"):
            continue
        cols[f"d_{c}"] = D[c]
    for c in sorted(GAUGES - {"s", "t", "pid", "dev"}):
        if c in B.columns:
            cols[c] = pd.to_numeric(B[c], errors="coerce")
    out = pd.DataFrame(cols)
    out = out.iloc[1:].reset_index(drop=True)
    out["clk_tck"] = float(hdr.get("clk_tck", 100) or 100)
    return out


# ------------------------------------------------------------------ links (monitor side, from ss)
def link_intervals(records: list[dict], monitor: str, ip_to_node: dict[str, str], port: int = 7000) -> pd.DataFrame:
    """Per interval and peer, from the monitor's outbound internode connections only (remote port 7000).

    Cassandra 4 connections carry messages one way, so an inbound socket's RTT is the stale handshake value.
    RTT: mean smoothed RTT, at the interval end, of the outbound sockets that sent data during the interval.
    Retransmissions and segments: summed over the outbound sockets present at both ends."""
    snaps = []
    for r in records:
        ss = r.get("ss")
        if ss is None:
            continue
        per: dict[str, dict] = {}
        for sock in ss:
            peer = ip_to_node.get(sock.get("peer"))
            if peer is None or peer == monitor:
                continue
            outbound = sock.get("dir") == "out" or sock.get("rport") == port
            if not outbound:
                continue
            d = per.setdefault(peer, {})
            key = (sock.get("lport"), sock.get("rport"))
            d[key] = (sock.get("retrans", 0) or 0, sock.get("segs_out", 0) or 0, sock.get("rtt"))
        snaps.append((r["s"], r["t"], per))
    rows = []
    for (s0, t0, a), (s1, t1, b) in zip(snaps, snaps[1:]):
        for peer, d1 in b.items():
            d0 = a.get(peer) or {}
            dr = ds = 0
            common = 0
            rtts = []
            for key, (rt1, so1, rtt) in d1.items():
                if key in d0:
                    rt0, so0, _ = d0[key]
                    if rt1 >= rt0 and so1 >= so0:
                        dr += rt1 - rt0
                        ds += so1 - so0
                        common += 1
                        if so1 > so0 and rtt is not None:
                            rtts.append(rtt)
            rows.append({"monitor": monitor, "target": peer, "g": round(s0 / 10.0), "t0": t0, "t1": t1,
                         "rtt_ms": float(np.mean(rtts)) if rtts else NAN,
                         "d_retrans": dr if common else NAN, "d_segs": ds if common else NAN})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ steps and flags
def load_steps(runner_dir: str) -> pd.DataFrame:
    rows = []
    for p in glob.glob(os.path.join(runner_dir, "**", "steps.jsonl"), recursive=True):
        with open(p, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    if not rows:
        return pd.DataFrame()
    S = pd.DataFrame(rows)
    S["start"] = S["start"].fillna(S["planned_start"]) if "start" in S else S["planned_start"]
    S["end"] = S["end"].fillna(S["planned_end"]) if "end" in S else S["planned_end"]
    return S.sort_values(["arm", "start"]).reset_index(drop=True)


def load_repairs(runner_dir: str) -> pd.DataFrame:
    """Repair windows; a start record without its end (runner restarted mid-repair) flags two hours."""
    rows = []
    for p in glob.glob(os.path.join(runner_dir, "**", "repairs.jsonl"), recursive=True):
        with open(p, encoding="utf-8") as f:
            rows += [json.loads(l) for l in f if l.strip()]
    if not rows:
        return pd.DataFrame()
    R = pd.DataFrame(rows)
    if "end" in R:
        R = R.sort_values("end", na_position="first").drop_duplicates(subset=["arm", "day", "node", "start"],
                                                                     keep="last")
    return R.reset_index(drop=True)


def attach_steps(iv: pd.DataFrame, steps: pd.DataFrame, repairs: pd.DataFrame, arm: str, node: str,
                 transient_s: float) -> pd.DataFrame:
    iv = iv.copy()
    S = steps[steps["arm"] == arm].sort_values("start").reset_index(drop=True) if len(steps) else steps
    cols = {"day": -1, "seq": -1, "seg": "none", "level_pct": NAN, "mix": "none", "idle": False,
            "hot": False, "phase": "", "step_start": NAN}
    for c, v in cols.items():
        iv[c] = v
    if len(S):
        tm = ((iv["t0"] + iv["t1"]) / 2).to_numpy()
        starts = S["start"].to_numpy(dtype=float)
        ends = S["end"].to_numpy(dtype=float)
        k = np.searchsorted(starts, tm, side="right") - 1
        inside = (k >= 0) & (tm < ends[np.clip(k, 0, len(S) - 1)])
        kk = np.clip(k, 0, len(S) - 1)
        for c in ("day", "seq", "seg", "level_pct", "mix", "idle", "phase"):
            if c in S:
                vals = S[c].to_numpy()[kk]
                iv[c] = np.where(inside, vals, iv[c].to_numpy())
        hot = (S["hotspot"].to_numpy()[kk].astype(bool) if "hotspot" in S else np.zeros(len(kk), bool))
        hnode = (S["hotspot_node"].to_numpy()[kk] if "hotspot_node" in S else np.array([None] * len(kk)))
        iv["hot"] = inside & hot & (hnode == node)
        iv["hot_any"] = inside & hot
        iv["step_start"] = np.where(inside, starts[kk], np.nan)
    iv["transient"] = (iv["t0"] - iv["step_start"]) < transient_s
    iv["excluded"] = (iv["mix"] != "normal") | (iv["seg"].isin(["buffer", "none"])) | iv["idle"].astype(bool)
    iv["in_repair"] = False
    if len(repairs):
        R = repairs[repairs["arm"] == arm] if "arm" in repairs else repairs
        for _, r in R.iterrows():
            st, en = r.get("start"), r.get("end")
            if st is None or (isinstance(st, float) and math.isnan(st)):
                continue
            en = en if (en is not None and not (isinstance(en, float) and math.isnan(en))) else st + 7200
            iv.loc[(iv["t1"] > st) & (iv["t0"] < en), "in_repair"] = True
    return iv


def assign_bins(iv: pd.DataFrame, x100: float, levels: list[float]) -> pd.DataFrame:
    iv = iv.copy()
    lv = np.log(np.asarray(levels, float))
    pct = 100.0 * iv["x_req"] / x100 if x100 and x100 > 0 else pd.Series(np.nan, index=iv.index)
    lp = np.log(pct.clip(lower=1e-9))
    b = np.abs(lp.to_numpy()[:, None] - lv[None, :]).argmin(axis=1)
    iv["load_pct"] = pct
    iv["bin"] = np.where(np.isfinite(lp), b, -1)
    return iv


def assign_segments(iv: pd.DataFrame, seg_len: int, usable_col: str = "usable") -> pd.DataFrame:
    """Contiguous usable intervals of the same step and load bin, chopped into chunks of seg_len."""
    iv = iv.copy()
    u = iv[usable_col].to_numpy(bool)
    key = list(zip(iv["day"], iv["seq"], iv["bin"]))
    g = iv["g"].to_numpy()
    seg = np.full(len(iv), -1, dtype=int)
    cur, cnt, last_key, last_g = -1, 0, None, None
    for i in range(len(iv)):
        if not u[i]:
            last_key = None
            continue
        if key[i] != last_key or last_g is None or g[i] != last_g + 1 or cnt >= seg_len:
            cur += 1
            cnt = 0
        seg[i] = cur
        cnt += 1
        last_key, last_g = key[i], g[i]
    iv["segment"] = seg
    return iv


def derive_basic(iv: pd.DataFrame) -> pd.DataFrame:
    iv = iv.copy()
    def d(c):
        return iv[c] if c in iv else pd.Series(np.nan, index=iv.index)
    iv["req"] = d("d_j_tbl_read_count") + d("d_j_tbl_write_count") + d("d_j_cr_read_count") + d("d_j_cr_write_count")
    iv["client"] = d("d_j_cr_read_count") + d("d_j_cr_write_count")
    iv["local_reads"] = d("d_j_tbl_read_count")
    iv["x_req"] = iv["req"] / iv["dt"]
    iv["x_disk"] = (d("d_dm_reads") + d("d_dm_writes")) / iv["dt"]
    iv["x_net"] = d("d_net_tx_pkts") / iv["dt"]
    iv["cpu_busy_frac"] = (d("d_cpu_user") + d("d_cpu_nice") + d("d_cpu_sys") + d("d_cpu_irq") + d("d_cpu_softirq")
                           + d("d_cpu_steal")) / (d("d_cpu_user") + d("d_cpu_nice") + d("d_cpu_sys") + d("d_cpu_idle")
                                                  + d("d_cpu_iowait") + d("d_cpu_irq") + d("d_cpu_softirq") + d("d_cpu_steal"))
    iv["psi_cpu_frac"] = d("d_psi_cpu_some") / (iv["dt"] * 1e6)
    iv["psi_mem_frac"] = d("d_psi_mem_some") / (iv["dt"] * 1e6)
    iv["psi_io_frac"] = d("d_psi_io_some") / (iv["dt"] * 1e6)
    iv["disk_util"] = d("d_dm_ioms") / (iv["dt"] * 1e3)
    return iv


def day_window(steps: pd.DataFrame, days: list[int]) -> tuple[float | None, float | None]:
    """Earliest start and latest end of the runner's steps on the given days (all arms)."""
    if steps is None or steps.empty or days is None:
        return None, None
    S = steps[steps["day"].isin(days)]
    if S.empty:
        return None, None
    end = S["planned_end"] if "planned_end" in S else S["end"]
    return float(S["start"].min()), float(end.max())


def ingest(raw_dir: str, runner_dir: str, hosts: dict[str, str], capacity: dict[str, dict], cfg: dict,
           out_dir: str, days: list[int] | None = None, allow_unsealed: bool = False) -> dict:
    """Build interval and link tables for every node. capacity[arm]['x100'][node] sets the load bins.
    With days given, raw data after the last of those days is never read (sealing)."""
    from ..config import arm_of
    os.makedirs(os.path.join(out_dir, "intervals"), exist_ok=True)
    os.makedirs(os.path.join(out_dir, "links"), exist_ok=True)
    steps = load_steps(runner_dir)
    repairs = load_repairs(runner_dir)
    ip_to_node = {ip: n for n, ip in hosts.items()}
    iface = cfg["collector"]["iface"]
    a = cfg["analysis"]
    _, t_max = day_window(steps, days) if days is not None else (None, None)
    if days is not None and t_max is None and not allow_unsealed:
        raise SystemExit(f"no runner steps for days {days} under {runner_dir}: refusing to read raw files without a "
                         "day boundary (it would open sealed days)")
    summary = {}
    t_seen = 0.0
    gap = optional(cfg, ("analysis", "ingest_max_end_gap_s"))
    for arm, spec in cfg["arms"].items():
        for node in spec["nodes"]:
            files = node_files(raw_dir, node)
            if not files:
                if gap is not None and t_max is not None:
                    raise SystemExit(f"{node}: no raw files under {raw_dir} (A10 9.4: every node must cover the days)")
                continue
            hdr, recs = load_node_records(files, t_max)
            if recs:
                t_seen = max(t_seen, float(recs[-1]["t"]))
            if gap is not None and t_max is not None:
                last = float(recs[-1]["t"]) if recs else float("-inf")
                if last < t_max - float(gap):
                    raise SystemExit(f"{node}: last record at {last:.0f} ends {t_max - last:.0f} s before the end of "
                                     f"days {days} ({t_max:.0f}); A10 9.4: a node's data must reach the window "
                                     "taken from the runner's steps")
            iv = records_to_intervals(recs, hdr, node, iface)
            if iv.empty:
                continue
            iv = iv.copy()
            iv["arm"] = arm
            iv = derive_basic(iv)
            iv = attach_steps(iv, steps, repairs, arm, node, cfg["schedule"]["transient_s"])
            if days is not None:
                iv = iv[iv["day"].isin(days)]
            x100 = (capacity.get(arm, {}).get("x100", {}) or {}).get(node)
            if not x100:
                # fallback: the 95% blocks of the training days only, so the bins do not move when test days arrive
                ref = iv[(iv["seg"] == "block") & (iv["level_pct"] == 95) & iv["ok"]
                         & iv["day"].isin(days_of(cfg)["final_training"])]
                x100 = float(ref["x_req"].median() / 0.95) if len(ref) else float(iv["x_req"].quantile(0.99))
            iv = assign_bins(iv, x100, a["load_bins_pct"])
            # A7 (the hotspot coordinator's own intervals out of curve fitting and the bias, noise and count checks)
            # is applied when the tables are loaded (checks.apply_hotspot_rule), so analysis.exclude_hotspot_coordinator
            # takes effect without a new ingest; the "hot" column keeps the information
            iv["usable"] = iv["ok"] & ~iv["excluded"] & ~iv["transient"] & (iv["bin"] >= 0)
            iv["fa_set"] = iv["ok"] & ~iv["excluded"]
            iv = assign_segments(iv, int(a["segment_intervals"]))
            iv.to_csv(os.path.join(out_dir, "intervals", f"{node}.csv.gz"), index=False)
            lk = link_intervals(recs, node, ip_to_node)
            if days is not None and len(lk):
                lk = lk[lk["g"].isin(set(iv["g"]))]
            lk.to_csv(os.path.join(out_dir, "links", f"{node}.csv.gz"), index=False)
            summary[node] = {"intervals": int(len(iv)), "days": sorted(int(x) for x in iv["day"].unique() if x >= 0),
                             "x100": x100, "links": int(len(lk))}
    with open(os.path.join(out_dir, "ingest.json"), "w") as f:
        json.dump(summary, f, indent=2)
    import time as _time
    with open(os.path.join(out_dir, "ingest_log.jsonl"), "a") as f:     # append-only: the freeze audits it
        f.write(json.dumps({"time": _time.time(), "days": sorted(set(days)) if days is not None else None,
                            "t_max": t_max, "last_record_t": t_seen, "unsealed": bool(allow_unsealed),
                            "nodes": sorted(summary)}) + "\n")
    return summary


def load_intervals(work: str, node: str) -> pd.DataFrame:
    p = os.path.join(work, "intervals", f"{node}.csv.gz")
    return pd.read_csv(p, low_memory=False) if os.path.exists(p) else pd.DataFrame()


def load_links(work: str, node: str) -> pd.DataFrame:
    p = os.path.join(work, "links", f"{node}.csv.gz")
    return pd.read_csv(p) if os.path.exists(p) and os.path.getsize(p) > 30 else pd.DataFrame()
