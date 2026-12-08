#!/usr/bin/env python3
"""EXPLORE-21 (killtest/results/confirm/explore/PLAN-21-22.md, with the readings of its §12): slowed resources read
passively, at fixed levels in physical units, on the 10-s interval tables and the link tables. Exploratory, decides
nothing. ktlib, the stage files, the configs and both archives are read only; ktlib is called
(ingest.load_intervals, ingest.load_links, stages._episode_windows, stages._in, stages._slowed, and for the
replication fields.f7_primary, f11_primary, link_rtt, link_retrans, link_frame), never edited.

    P=killtest/.venv/bin/python; X=sigphi/tests/x21_slowdown.py; O=sigphi/tests/out/explore-21
    $P $X selftest                                              # the rule, window and lower-median code on made-up rows
    $P $X replicate --archive confirm  --arm dedicated --out $O # PLAN §7 item 2; writes the reference constants
    $P $X fault     --archive confirm  --arm dedicated --out $O # the fault day: slowdown matrix, detection, naming, harm
    $P $X healthy   --archive confirm  --arm dedicated --out $O # the healthy days: levels, blind share, onsets
    $P $X fault|healthy --archive killtest --arm dedicated|shared --out $O
    $P $X report    --out $O                                    # the rule, E1-E13, the committed tables, the figure

Measures (PLAN §3), per 10-s interval of node j:
  D-T  = (d_dm_rms + d_dm_wms) / (d_dm_reads + d_dm_writes)      ms per I/O of the data device
  D-S  = D-T / D*(j);  D-A = D-T - D*(j)                          D* = median of D-T on the reference days
  N-P  = lower median over the usable monitors i of r(i>j) / R*(i>j);  N-PA the same of r(i>j) - R*(i>j)
  N-S, N-SA = the node's own view: over the usable targets i, r(j>i) and R*(j>i)
  N-L  = 100 * d_tcp_retrans / d_tcp_outsegs
  N-O  = 100 * sum d_retrans(j>i) / sum d_segs(j>i) over the node's own link rows of the slot
Valid (the plan's minimums): D-*: ok and >= 1000 I/Os; a pair value: rtt_ms finite and d_segs >= 100, and N-P, N-S
need >= 3 usable pairs (both on the kill test); N-L: ok and >= 5000 segments; N-O: >= 5000 segments. The same
measures with the registered minimums (10 I/Os; any finite rtt_ms; one segment) carry the suffix @reg.
Rule R(c, m): at or above c in m consecutive valid intervals (successive grid numbers g; a missing row ends a run).
Primary: D-S at 2, N-P at 2, N-L at 0.2 %; second forms: D-A at 0.4 ms, N-PA at 0.4 ms, N-O at 0.2 %; m = 2.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import resource
import sys
import time

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KT = os.path.join(ROOT, "killtest")
sys.path.insert(0, KT)
from ktlib import config as KC  # noqa: E402
from ktlib.analysis import fields as KF  # noqa: E402
from ktlib.analysis import ingest as ING  # noqa: E402
from ktlib.analysis import stages as S  # noqa: E402

T_START = time.time()
EXPL = os.path.join(KT, "results", "confirm", "explore")
ARCHIVES = {
    "confirm": {"work": os.path.join(KT, "results", "confirm", "work"), "config": os.path.join(KT, "config", "confirm.yaml"),
                "faults": os.path.join(KT, "results", "confirm", "faults", "faults.jsonl"),
                "ref": [4, 5, 6], "judged": [7, 8, 9, 10], "other": {"reference": [4, 5, 6], "days 2-3": [2, 3]},
                "fault_day": 11, "quiet_max": 3, "expo_min": 12.0, "need_pairs": 3, "arms": ["dedicated"]},
    "killtest": {"work": os.path.join(KT, "results", "killtest", "work"), "config": os.path.join(KT, "config", "killtest.yaml"),
                 "faults": os.path.join(KT, "results", "killtest", "faults", "faults.jsonl"),
                 "ref": [2, 3], "judged": [4, 5, 6, 7], "other": {"reference": [2, 3]},
                 "fault_day": 8, "quiet_max": 1, "expo_min": 6.0, "need_pairs": 2, "arms": ["dedicated", "shared"]},
}
MIN_IOS, MIN_PAIR_SEGS, MIN_SEGS = 1000.0, 100.0, 5000.0          # the plan's minimums (§3)
REG_IOS, REG_SEGS = 10.0, 1.0                                     # the registered minimums (§3; §12 point 10)
KEEP = ["node", "t0", "t1", "dt", "g", "ok", "d_dm_reads", "d_dm_writes", "d_dm_rms", "d_dm_wms", "d_dm_rsect", "d_dm_wsect",
        "d_sl_reads", "d_sl_writes", "d_sl_rms", "d_sl_wms", "d_sl_rsect", "d_sl_wsect", "d_tcp_retrans", "d_tcp_outsegs",
        "d_net_tx_pkts", "d_net_rx_pkts", "d_net_rx_drop", "d_net_tx_drop", "d_net_rx_errs", "d_net_tx_errs",
        "x_disk", "x_net", "x_req", "disk_util", "psi_io_frac", "clk_tck", "day", "seq", "seg", "phase", "level_pct", "idle",
        "in_repair", "transient", "step_start", "d_j_tbl_read_total_us", "d_j_tbl_read_count",
        "d_j_cr_read_total_us", "d_j_cr_read_count", "d_j_cr_write_total_us", "d_j_cr_write_count",
        "d_j_cr_read_timeouts", "d_j_cr_write_timeouts", "d_j_drop_mutation", "d_j_drop_read"]
SLOW, ADDED, SHARE = ["D-S", "N-P", "N-S"], ["D-A", "N-PA", "N-SA"], ["N-L", "N-O"]
MEAS = ["D-S", "D-A", "N-P", "N-PA", "N-S", "N-SA", "N-L", "N-O"]                      # the measures with a rule
REG = [m + "@reg" for m in MEAS]
LEVEL = {**{m: 2.0 for m in SLOW}, **{m: 0.4 for m in ADDED}, **{m: 0.2 for m in SHARE}}
GRID_C = {**{m: [1.5, 2.0, 3.0, 4.0] for m in SLOW}, **{m: [0.2, 0.4, 0.6, 0.8] for m in ADDED},
          **{m: [0.1, 0.2, 0.3, 0.4] for m in SHARE}}
GRID_M, M_PRIMARY = [1, 2, 3], 2
BESIDE = ["D-T", "D-Tr", "D-Tw", "D-Sr", "D-Sw", "L-T", "dm-loop", "bytes_io", "x_disk", "disk_util", "psi_io_frac", "x_net",
          "x_req", "N-Lpeer", "drop_err_pkt", "ios", "outsegs", "segs_own", "n_use_P", "n_use_S"]
WORK = {"D-S": "ios", "D-A": "ios", "N-L": "outsegs", "N-O": "segs_own", "N-P": "minsegs_P", "N-PA": "minsegs_P",
        "N-S": "minsegs_S", "N-SA": "minsegs_S"}
CLASSES = {
    "disk delay": {"fault": "ddelay", "primary": "D-S", "second": "D-A", "second_name": "met with the added-time form",
                   "size": {"D-S": ("D-T", 0.50, 1.15), "D-A": ("D-T", 0.50, 1.15)}},
    "network delay": {"fault": "net", "primary": "N-P", "second": "N-PA", "second_name": "met with the added-time form",
                      "size": {"N-P": ("N-PA", 0.85, 1.15), "N-PA": ("N-PA", 0.85, 1.15)}},
    "network loss": {"fault": "net", "primary": "N-L", "second": "N-O", "second_name": "met on the internode connections",
                     "size": {"N-L": ("N-L", 0.25, 0.575), "N-O": ("N-O", 0.425, 0.575)}},
}
MEANS = {"met": "the agent's first version reads this quantity from the kernel's counters whenever the service gives it enough work, and probes only in the blind intervals",
         "not met": "the active probe is the primary measurement of the class, and the passive reading is carried only to explain a verdict",
         "met except on d01": "as \"met\", and the design must say how a disk that saturates under its own load is told from a slowed one",
         "not testable": "the design keeps the probe, and the runs of the registered protocol test it"}
SPEED_S = 30.0


def base(m):
    return m.split("@")[0]


def utc(t):
    return "" if t is None or not np.isfinite(t) else dt.datetime.fromtimestamp(float(t), dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return None if not math.isfinite(o) else float(o)
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def wjson(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(clean(obj), f, indent=1)


def usage():
    return {"run_s": round(time.time() - T_START, 1), "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)}


def num(iv, c):
    return pd.to_numeric(iv[c], errors="coerce").to_numpy(float) if c in iv else np.full(len(iv), np.nan)


# ---------------------------------------------------------------------------------------------- loading
def load_iv(work: str, node: str, days=None) -> pd.DataFrame:
    iv = ING.load_intervals(work, node)
    iv = iv[[k for k in KEEP if k in iv.columns]]
    if days is not None:
        iv = iv[iv["day"].isin(days)]
    return iv.sort_values("t0").drop_duplicates(subset="g", keep="last").reset_index(drop=True)


def load_lk(work: str, node: str) -> tuple[pd.DataFrame, int]:
    """A monitor's link rows indexed by (target, g); of two rows for one (target, g) the last is kept (§12 point 3)."""
    lk = ING.load_links(work, node)
    n0 = len(lk)
    lk = lk.drop_duplicates(subset=["target", "g"], keep="last")
    dup = n0 - len(lk)
    lk = lk.assign(g=lk["g"].astype(np.int64)).set_index(["target", "g"]).sort_index()
    return lk, dup


class Arm:
    """The interval tables and link tables of one arm, the days asked for."""

    def __init__(self, archive: str, arm: str, days, refs: dict | None):
        self.a = ARCHIVES[archive]
        self.archive, self.arm = archive, arm
        self.cfg = KC.load(self.a["config"])
        self.nodes = list(self.cfg["arms"][arm]["nodes"])
        self.raw = {n: load_iv(self.a["work"], n, days) for n in self.nodes}
        self.links, self.dups = {}, {}
        for n in self.nodes:
            self.links[n], self.dups[n] = load_lk(self.a["work"], n)
        self.refs = refs
        self.iv = {n: measures(self, n) for n in self.nodes} if refs is not None else {}

    def pair(self, i: str, j: str, g: np.ndarray):
        """r(i>j), d_retrans and d_segs of monitor i towards target j at the slots g (NaN where there is no row)."""
        L = self.links[i]
        if j not in L.index.get_level_values(0):
            e = np.full(len(g), np.nan)
            return e, e.copy(), e.copy()
        P = L.xs(j, level=0).reindex(g)
        return P["rtt_ms"].to_numpy(float), P["d_retrans"].to_numpy(float), P["d_segs"].to_numpy(float)


def lower_median(X: np.ndarray, usable: np.ndarray, need: int):
    """Per row, the ceil(n/2)-th smallest of the usable values; NaN with fewer than `need` usable (PLAN §3)."""
    Y = np.where(usable, X, np.nan)
    n = usable.sum(axis=1)
    Ys = np.sort(Y, axis=1)                                   # NaN sorts last
    k = np.clip(np.ceil(n / 2.0).astype(np.int64) - 1, 0, X.shape[1] - 1)
    v = Ys[np.arange(len(Ys)), k]
    v = np.where(n >= need, v, np.nan)
    return v, n


def disk_parts(iv: pd.DataFrame) -> dict:
    r, w = num(iv, "d_dm_reads"), num(iv, "d_dm_writes")
    rm, wm = num(iv, "d_dm_rms"), num(iv, "d_dm_wms")
    ios = r + w
    with np.errstate(divide="ignore", invalid="ignore"):
        DT = np.where(ios > 0, (rm + wm) / ios, np.nan)
        DTr = np.where(r > 0, rm / r, np.nan)
        DTw = np.where(w > 0, wm / w, np.nan)
    ok = iv["ok"].astype(bool).to_numpy()
    fin = np.isfinite(r) & np.isfinite(w) & np.isfinite(rm) & np.isfinite(wm)
    return {"ios": ios, "D-T": DT, "D-Tr": DTr, "D-Tw": DTw, "r": r, "w": w, "ok": ok,
            "v": ok & fin & (ios >= MIN_IOS), "v_reg": ok & fin & (ios >= REG_IOS)}


def measures(A: Arm, j: str) -> pd.DataFrame:
    """The measures of PLAN §3 and the quantities reported beside them, on node j's rows."""
    iv = A.raw[j].copy()
    refs, need = A.refs, A.a["need_pairs"]
    g = iv["g"].to_numpy(float).astype(np.int64)
    d = disk_parts(iv)
    ok = d["ok"]
    D = refs["D"][j]
    Ds, Dr, Dw = (float("nan") if D.get(k) is None else float(D[k]) for k in ("D*", "Dr*", "Dw*"))
    new = {"ios": d["ios"], "D-T": d["D-T"], "D-Tr": d["D-Tr"], "D-Tw": d["D-Tw"]}
    new["D-S"], new["D-A"] = d["D-T"] / Ds, d["D-T"] - Ds
    new["D-Sr"], new["D-Sw"] = d["D-Tr"] / Dr, d["D-Tw"] / Dw
    val = {"D-S": d["v"], "D-A": d["v"], "D-T": d["v"], "D-S@reg": d["v_reg"], "D-A@reg": d["v_reg"],
           "D-Tr": d["v"] & (d["r"] > 0), "D-Tw": d["v"] & (d["w"] > 0)}
    val["D-Sr"], val["D-Sw"] = val["D-Tr"], val["D-Tw"]
    new["D-S@reg"], new["D-A@reg"] = new["D-S"], new["D-A"]
    sr, sw = num(iv, "d_sl_reads"), num(iv, "d_sl_writes")
    with np.errstate(divide="ignore", invalid="ignore"):
        LT = np.where(sr + sw > 0, (num(iv, "d_sl_rms") + num(iv, "d_sl_wms")) / (sr + sw), np.nan)
        new["bytes_io"] = np.where(d["ios"] > 0, (num(iv, "d_dm_rsect") + num(iv, "d_dm_wsect")) * 512.0 / d["ios"], np.nan)
        pk = num(iv, "d_net_rx_pkts") + num(iv, "d_net_tx_pkts")
        new["drop_err_pkt"] = np.where(pk > 0, (num(iv, "d_net_rx_drop") + num(iv, "d_net_tx_drop") + num(iv, "d_net_rx_errs")
                                                + num(iv, "d_net_tx_errs")) / pk, np.nan)
        outs, retr = num(iv, "d_tcp_outsegs"), num(iv, "d_tcp_retrans")
        NL = np.where(outs > 0, 100.0 * retr / outs, np.nan)
    new["L-T"], new["dm-loop"] = LT, d["D-T"] - LT
    val["L-T"] = d["v"] & np.isfinite(LT)
    val["dm-loop"] = val["L-T"]
    new["outsegs"], new["N-L"], new["N-L@reg"] = outs, NL, NL
    finl = np.isfinite(outs) & np.isfinite(retr)
    val["N-L"], val["N-L@reg"] = ok & finl & (outs >= MIN_SEGS), ok & finl & (outs >= REG_SEGS)
    others = [n for n in A.nodes if n != j]
    for view in ("P", "S"):
        prs = [(i, j) for i in others] if view == "P" else [(j, i) for i in others]
        R, DR, DS = (np.column_stack(x) for x in zip(*[A.pair(a, b, g) for a, b in prs]))
        ref = np.array([float("nan") if refs["R"].get(f"{a}>{b}", {}).get("R*") is None else refs["R"][f"{a}>{b}"]["R*"] for a, b in prs])
        hasref = np.isfinite(ref)[None, :]
        for tag, usable in (("", np.isfinite(R) & (DS >= MIN_PAIR_SEGS) & hasref), ("@reg", np.isfinite(R) & hasref)):
            with np.errstate(invalid="ignore", divide="ignore"):
                ratio, nuse = lower_median(R / ref[None, :], usable, need)
                diff, _ = lower_median(R - ref[None, :], usable, need)
            new[f"N-{view}{tag}"], new[f"N-{view}A{tag}"] = ratio, diff
            val[f"N-{view}{tag}"] = np.isfinite(ratio)
            val[f"N-{view}A{tag}"] = np.isfinite(diff)
            if not tag:
                new[f"n_use_{view}"] = nuse.astype(float)
                with np.errstate(invalid="ignore"):
                    ms = np.where(usable, DS, np.inf).min(axis=1)
                new[f"minsegs_{view}"] = np.where(np.isfinite(ms), ms, np.nan)
        fin = np.isfinite(DR) & np.isfinite(DS)
        sr_, ss_ = np.where(fin, DR, 0.0).sum(axis=1), np.where(fin, DS, 0.0).sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            share = np.where(ss_ > 0, 100.0 * sr_ / ss_, np.nan)
        if view == "S":                                       # the node's own outgoing internode connections: N-O
            new["segs_own"], new["N-O"], new["N-O@reg"] = np.where(fin.any(axis=1), ss_, np.nan), share, share
            val["N-O"], val["N-O@reg"] = fin.any(axis=1) & (ss_ >= MIN_SEGS), fin.any(axis=1) & (ss_ >= REG_SEGS)
        else:                                                 # the peers' share towards the node (beside)
            new["N-Lpeer"] = share
            val["N-Lpeer"] = fin.any(axis=1) & (ss_ >= 1)
    for m in ("bytes_io", "x_disk", "disk_util", "psi_io_frac", "x_net", "x_req", "drop_err_pkt", "ios", "outsegs", "segs_own",
              "n_use_P", "n_use_S", "minsegs_P", "minsegs_S"):
        x = new[m] if m in new else num(iv, m)
        new[m] = x
        val[m] = (ok if m not in ("segs_own", "n_use_P", "n_use_S", "minsegs_P", "minsegs_S") else np.ones(len(iv), bool)) & np.isfinite(x)
    cols = {}
    for m, x in new.items():
        cols[m] = np.asarray(x, float)
        cols[f"v_{m}"] = np.asarray(val[m], bool) & np.isfinite(cols[m])
    return pd.concat([iv.drop(columns=[c for c in cols if c in iv.columns]), pd.DataFrame(cols, index=iv.index)], axis=1)


# ---------------------------------------------------------------------------------------------- the rule
class Grid:
    """A node's rows laid on the 10-s grid g (a missing row is an invalid interval)."""

    def __init__(self, iv: pd.DataFrame):
        g = iv["g"].to_numpy(float).astype(np.int64)
        self.g0 = int(g.min())
        self.n = int(g.max()) - self.g0 + 1
        self.pos = g - self.g0
        self.row = np.full(self.n, -1, np.int64)
        self.row[self.pos] = np.arange(len(iv))
        self.iv = iv
        self.t0 = self._lay(iv["t0"].to_numpy(float))
        self.t1 = self._lay(iv["t1"].to_numpy(float))
        self.day = self._lay(iv["day"].to_numpy(float))

    def _lay(self, x, fill=np.nan):
        a = np.full(self.n, fill, float)
        a[self.pos] = x
        return a

    def value(self, m, mask=None):
        v = self.iv[f"v_{m}"].to_numpy(bool)
        if mask is not None:
            v = v & mask
        return self._lay(np.where(v, self.iv[m].to_numpy(float), np.nan))

    def flag(self, m, c, mask=None):
        v = self.value(m, mask)
        with np.errstate(invalid="ignore"):
            return np.isfinite(v) & (v >= c)


def runs_of(flag: np.ndarray):
    if not flag.any():
        return []
    d = np.diff(np.concatenate(([0], flag.astype(np.int8), [0])))
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def onsets(G: Grid, m: str, c: float, mm: int, mask=None):
    """One onset per run of at least mm intervals: the completion of the run (its mm-th interval)."""
    v = G.value(m, mask)
    out = []
    for a, b in runs_of(G.flag(m, c, mask)):
        if b - a >= mm:
            k = a + mm - 1
            out.append({"k": int(k), "a": int(a), "b": int(b), "day": int(G.day[k]), "t_onset": float(G.t1[k]),
                        "t_start": float(G.t0[a]), "length_s": int(10 * (b - a)), "peak": float(v[a:b].max())})
    return out


def detect(G: Grid, m: str, c: float, mm: int, fs: float, fe: float) -> dict:
    """Detection time of an episode (PLAN §4; PLAN-19-20 §12 point 3). The run is counted as a live rule counts it;
    'alarm at onset' when the mm rows before the onset interval all meet the rule. Beside: the time with the count
    restarted at the onset interval."""
    f = G.flag(m, c)
    have = np.isfinite(G.t1)
    idx = np.flatnonzero(have & (G.t1 > fs))
    if not len(idx):
        return {"td_s": None, "alarm_at_onset": False, "uses_baseline": False, "td_restart_s": None}
    i0 = int(idx[0])
    at_onset = bool(i0 - mm >= 0 and f[i0 - mm:i0].all())
    out = {"td_s": None, "alarm_at_onset": at_onset, "uses_baseline": False, "td_restart_s": None}

    def first(start_lo):
        for j in range(max(i0, start_lo + mm - 1), G.n):
            if not np.isfinite(G.t1[j]):
                continue
            if G.t1[j] > fe:
                break
            if j - mm + 1 >= start_lo and f[j - mm + 1:j + 1].all():
                return j
        return None
    jr = first(i0)
    out["td_restart_s"] = None if jr is None else float(G.t1[jr] - fs)
    if not at_onset:
        j = first(0)
        if j is not None:
            out["td_s"] = float(G.t1[j] - fs)
            out["uses_baseline"] = bool(j - mm + 1 < i0)
    return out


# ---------------------------------------------------------------------------------------------- reference constants
def reference(A: Arm) -> dict:
    """D*(j) and R*(i>j): medians on the reference days alone (PLAN §3; §12 points 2 and 4)."""
    ref_days = A.a["ref"]
    out = {"days": ref_days, "D": {}, "R": {}}

    def stat(x):
        return {"n": int(len(x)), "median": float(np.median(x)) if len(x) else None,
                "p10": float(np.percentile(x, 10)) if len(x) else None, "p90": float(np.percentile(x, 90)) if len(x) else None}
    for j in A.nodes:
        iv = A.raw[j]
        d = disk_parts(iv)
        inref = iv["day"].isin(ref_days).to_numpy()
        s = stat(d["D-T"][d["v"] & inref])
        sr = stat(d["D-Tr"][d["v"] & inref & (d["r"] > 0)])
        sw = stat(d["D-Tw"][d["v"] & inref & (d["w"] > 0)])
        out["D"][j] = {"D*": s["median"], "n": s["n"], "p10": s["p10"], "p90": s["p90"], "Dr*": sr["median"], "n_r": sr["n"],
                       "Dw*": sw["median"], "n_w": sw["n"]}
    for j in A.nodes:                                         # the target: its rows of the reference days give the slots
        iv = A.raw[j]
        g = iv.loc[iv["day"].isin(ref_days), "g"].to_numpy(float).astype(np.int64)
        for i in A.nodes:
            if i == j:
                continue
            r, _, ds = A.pair(i, j, g)
            s = stat(r[np.isfinite(r) & (ds >= MIN_PAIR_SEGS)])
            out["R"][f"{i}>{j}"] = {"R*": s["median"], "n": s["n"], "p10": s["p10"], "p90": s["p90"], "slots": int(len(g)),
                                    "finite_rtt": int(np.isfinite(r).sum())}
    return out


def refs_path(out, archive, arm):
    return os.path.join(out, f"refs-{archive}-{arm}.json")


def load_refs(out, archive, arm):
    p = refs_path(out, archive, arm)
    if not os.path.exists(p):
        raise SystemExit(f"no reference constants at {p}: run `replicate` first")
    return json.load(open(p))


# ---------------------------------------------------------------------------------------------- episodes
def read_episodes(a: dict, arm: str):
    eps = [json.loads(l) for l in open(a["faults"], encoding="utf-8") if l.strip()]
    eps = [e for e in eps if e.get("event") == "episode" and e.get("fault_start") and e.get("fault_end")
           and int(e.get("day", a["fault_day"])) == a["fault_day"] and e.get("arm") == arm]
    return sorted(eps, key=lambda e: e["n"])


def windows(ep: dict, cfg: dict) -> dict:
    w = S._episode_windows(ep, cfg)
    fs, fe = float(ep["fault_start"]), float(ep["fault_end"])
    return {"base": w["base"], "shift": w["fault"], "fault": (fs, fe), "recovery": (fe, float(ep["recovery_end"])),
            "fs": fs, "fe": fe, "ktlib": w}


def episode_rows(iv: pd.DataFrame, ep: dict, W: dict, key: dict) -> tuple[list, dict]:
    """Slowdown-matrix rows of one episode on the faulted node: one per measure (with a rule, and beside)."""
    t0, t1 = iv["t0"].to_numpy(float), iv["t1"].to_numpy(float)
    rows, per = [], {}
    for m in MEAS + BESIDE:
        x = iv[m].to_numpy(float)
        v = iv[f"v_{m}"].to_numpy(bool)

        def mean(w):
            k = S._in(t0, w) & v
            return (float(x[k].mean()) if k.any() else float("nan")), int(k.sum())
        b, nb = mean(W["base"])
        sh, ns = mean(W["shift"])
        wh, nw = mean(W["fault"])
        rec, nr = mean(W["recovery"])
        kf = S._in(t0, W["fault"]) & v
        on = np.flatnonzero((t0 <= W["fs"]) & (W["fs"] < t1))
        onset = float(x[on[0]]) if len(on) and v[on[0]] else float("nan")
        ff = np.flatnonzero((t0 >= W["fs"]) & v)
        first_full = float(x[ff[0]]) if len(ff) else float("nan")
        af = np.flatnonzero((t0 >= W["fe"]) & v)
        r = {**key, "measure": m, "baseline": b, "onset_interval": onset, "first_full": first_full,
             "first_full_t0_after_s": float(t0[ff[0]] - W["fs"]) if len(ff) else float("nan"),
             "mean_min2_5": sh, "rise": sh - b, "whole_fault": wh, "max_fault": float(x[kf].max()) if kf.any() else float("nan"),
             "min_fault": float(x[kf].min()) if kf.any() else float("nan"),
             "first_after_end": float(x[af[0]]) if len(af) else float("nan"), "recovery": rec,
             "n_base": nb, "n_min2_5": ns, "n_fault": nw, "n_recovery": nr,
             "rows_base": int(S._in(t0, W["base"]).sum()), "rows_min2_5": int(S._in(t0, W["shift"]).sum()),
             "rows_fault": int(S._in(t0, W["fault"]).sum())}
        rows.append(r)
        per[m] = r
    return rows, per


def harm(A: Arm, ep: dict, W: dict, day: int) -> dict:
    """PLAN §4 with §12 point 24: local reads by stages._slowed unchanged; coordinator reads and writes of the faulted
    node and of the other nodes pooled by the same function on a table whose two read columns hold those columns."""
    node, e = ep["node"], dict(ep, arm=A.arm)
    me = A.raw[node]
    out = {"local_read": S._slowed(A.a["work"], A.cfg, e, W["ktlib"], day, {node: me})}
    others = [n for n in A.nodes if n != node]
    gs = set(me["g"].astype(np.int64))
    for n in others:
        gs &= set(A.raw[n]["g"].astype(np.int64))
    gs = np.array(sorted(gs), np.int64)
    idx = {n: A.raw[n].assign(g=A.raw[n]["g"].astype(np.int64)).set_index("g").reindex(gs) for n in A.nodes}
    for kind in ("read", "write"):
        tot, cnt = f"d_j_cr_{kind}_total_us", f"d_j_cr_{kind}_count"
        c = me.copy()
        c["d_j_tbl_read_total_us"], c["d_j_tbl_read_count"] = c[tot], c[cnt]
        out[f"coord_{kind}"] = S._slowed(A.a["work"], A.cfg, e, W["ktlib"], day, {node: c})
        pooled = pd.DataFrame({"t0": idx[node]["t0"].to_numpy(float),
                               "d_j_tbl_read_total_us": sum(idx[n][tot].fillna(0).to_numpy(float) for n in others),
                               "d_j_tbl_read_count": sum(idx[n][cnt].fillna(0).to_numpy(float) for n in others)})
        out[f"others_coord_{kind}"] = S._slowed(A.a["work"], A.cfg, e, W["ktlib"], day, {node: pooled})
    sums = {}
    for who, ns in (("faulted", [node]), ("others", others)):
        for wname in ("base", "fault"):
            for col in ("d_j_cr_read_timeouts", "d_j_cr_write_timeouts", "d_j_drop_mutation", "d_j_drop_read"):
                tot_, rows_ = 0.0, 0
                for n in ns:
                    k = S._in(A.raw[n]["t0"].to_numpy(float), W[wname])
                    tot_ += float(np.nansum(num(A.raw[n], col)[k]))
                    rows_ += int(k.sum())
                sums[f"{who}_{wname}_{col[4:]}"] = tot_
                sums[f"{who}_{wname}_rows"] = rows_
    out["sums"] = sums
    return out


def cmd_fault(args):
    a = ARCHIVES[args.archive]
    dry = int(getattr(args, "dry_shift_days", 0) or 0)
    out = os.path.join(args.out, f"{args.archive}-{args.arm}", "dry-fault" if dry else "fault")
    os.makedirs(out, exist_ok=True)
    eps = read_episodes(a, args.arm)
    day = a["fault_day"]
    if dry:        # a crash test before the script is committed: the episodes' times moved back onto a reference day
        assert a["fault_day"] - dry in a["ref"], "the dry run must land on a reference day"
        eps = [dict(e, **{k: e[k] - 86400.0 * dry for k in ("baseline_start", "fault_start", "fault_end", "recovery_end")}) for e in eps]
        day = a["fault_day"] - dry
    A = Arm(args.archive, args.arm, [day], load_refs(args.out, args.archive, args.arm))
    frozen = {(e["arm"], e["n"]): e for e in json.load(open(os.path.join(a["work"], "stages", "faults.json")))["episodes"]}
    grids = {n: Grid(A.iv[n]) for n in A.nodes}
    matrix, det, trade, naming, harms, series = [], [], [], [], [], []
    for ep in eps:
        node, iv, G = ep["node"], A.iv[ep["node"]], grids[ep["node"]]
        W = windows(ep, A.cfg)
        key = {"archive": args.archive, "arm": args.arm, "n": ep["n"], "fault": ep["fault"], "level_pct": ep["level_pct"], "node": node}
        rows, per = episode_rows(iv, ep, W, key)
        matrix += rows
        fz = frozen.get((args.arm, ep["n"]), {})
        td = fz.get("td") or {}
        ftd = {f: (v.get("td_s") or [None]) for f, v in (fz.get("fields") or {}).items() if f in ("F7", "D7", "F10", "F11", "LINK", "LINKR")}
        for m in MEAS + REG:
            c = LEVEL[base(m)]
            d = detect(G, m, c, M_PRIMARY, W["fs"], W["fe"])
            d1 = detect(G, m, c, 1, W["fs"], W["fe"])
            det.append({**key, "measure": m, "c": c, "m": M_PRIMARY, **d, "first_interval_at_level_s": d1["td_restart_s"],
                        "frozen_judged_s": td.get("judged_s"), "frozen_any_s": td.get("any_s"),
                        "frozen_any_field": td.get("any_field"), "frozen_fields_td_s": json.dumps(ftd)})
            if m in MEAS:
                for cc in GRID_C[m]:
                    for m2 in GRID_M:
                        trade.append({**key, "measure": m, "c": cc, "m": m2, **detect(G, m, cc, m2, W["fs"], W["fe"])})
        fired = {n: [] for n in A.nodes}                     # §12 point 19, on every node of the arm
        for n in A.nodes:
            for m in MEAS:
                d = detect(grids[n], m, LEVEL[m], M_PRIMARY, W["fs"], W["fe"])
                if d["td_s"] is not None or d["alarm_at_onset"]:
                    fired[n].append(m + (" (at onset)" if d["alarm_at_onset"] else f" ({d['td_s']:.0f} s)"))
        naming.append({**key, "fired_on_faulted": ", ".join(fired[node]) or "none",
                       "fired_on_others": "; ".join(f"{n}: {', '.join(v)}" for n, v in fired.items() if n != node and v) or "none",
                       "fired_json": json.dumps(fired)})
        h = harm(A, ep, W, day)
        harms.append({**key, "DT_base": per["D-T"]["baseline"], "DT_rise": per["D-T"]["rise"], "NPA_rise": per["N-PA"]["rise"],
                      "NSA_rise": per["N-SA"]["rise"], "NL_rise": per["N-L"]["rise"], "NO_rise": per["N-O"]["rise"],
                      "DS_min2_5": per["D-S"]["mean_min2_5"], "NP_min2_5": per["N-P"]["mean_min2_5"],
                      "x_req_base": per["x_req"]["baseline"], "x_req_change": per["x_req"]["rise"],
                      "x_req_change_pct": 100 * per["x_req"]["rise"] / per["x_req"]["baseline"] if per["x_req"]["baseline"] else None,
                      "frozen_slowed": (fz.get("slowed") or {}).get("slowed"), **h})
        t0 = iv["t0"].to_numpy(float)
        k = (t0 >= W["fs"] - 330) & (t0 <= W["fe"] + 630)
        s = iv.loc[k, ["t0", "t1", "g", "ok", "level_pct"]].copy()
        for m in MEAS + ["D-T", "N-Lpeer", "ios", "outsegs", "n_use_P"]:
            s[m] = np.where(iv.loc[k, f"v_{m}"].to_numpy(bool), iv.loc[k, m].to_numpy(float), np.nan)
        s.insert(0, "n", ep["n"]); s.insert(1, "node", node); s.insert(2, "fault", ep["fault"])
        s["rel_s"] = s["t0"] - W["fs"]
        s["fault_len_s"] = W["fe"] - W["fs"]
        series.append(s)
    day_onsets = []                                           # every onset on the fault day, on any node (PLAN-19-20 §12 point 14)
    for n in A.nodes:
        for m in MEAS:
            for o in onsets(grids[n], m, LEVEL[m], M_PRIMARY):
                own = [e["n"] for e in eps if e["node"] == n and e["fault_start"] < o["t_onset"] <= e["fault_end"]]
                anyf = [(e["n"], e["fault"], e["node"]) for e in eps if e["fault_start"] < o["t_onset"] <= e["fault_end"]]
                win = [(e["n"], e["fault"], e["node"]) for e in eps if e["fault_start"] - 30 < o["t_start"] and o["t_onset"] <= e["recovery_end"]]
                day_onsets.append({"archive": args.archive, "arm": args.arm, "node": n, "measure": m, "utc": utc(o["t_onset"]),
                                   "run_start_utc": utc(o["t_start"]), "length_s": o["length_s"], "peak": o["peak"],
                                   "inside_own_fault_of_episode": own[0] if own else None,
                                   "inside_fault_of": f"{anyf[0][0]} ({anyf[0][1]} on {anyf[0][2]})" if anyf else None,
                                   "in_episode_window_of": f"{win[0][0]} ({win[0][1]} on {win[0][2]})" if win else None})
    pd.DataFrame(matrix).to_csv(os.path.join(out, "matrix.csv"), index=False)
    pd.DataFrame(det).to_csv(os.path.join(out, "detection.csv"), index=False)
    pd.DataFrame(trade).to_csv(os.path.join(out, "tradeoff_detection.csv"), index=False)
    pd.DataFrame(naming).to_csv(os.path.join(out, "naming.csv"), index=False)
    pd.DataFrame(day_onsets, columns=["archive", "arm", "node", "measure", "utc", "run_start_utc", "length_s", "peak",
                                      "inside_own_fault_of_episode", "inside_fault_of", "in_episode_window_of"]
                 ).to_csv(os.path.join(out, "fault_day_onsets.csv"), index=False)
    pd.concat(series).to_csv(os.path.join(out, "episode_series.csv"), index=False)
    wjson(os.path.join(out, "harm.json"), harms)
    wjson(os.path.join(out, "run.json"), {"archive": args.archive, "arm": args.arm, "episodes": len(eps), "day": day,
                                           "rows": {n: int(len(A.iv[n])) for n in A.nodes}, "link_duplicates": A.dups, **usage()})
    print(f"fault {args.archive}/{args.arm}: {len(eps)} episodes on day {day} -> {out}", usage())


# ---------------------------------------------------------------------------------------------- healthy days
def cmd_healthy(args, groups=None, tag="healthy"):
    a = ARCHIVES[args.archive]
    groups = groups or {"judged": a["judged"], **a["other"]}
    alld = sorted(set(sum(groups.values(), [])))
    out = os.path.join(args.out, f"{args.archive}-{args.arm}", tag)
    os.makedirs(out, exist_ok=True)
    A = Arm(args.archive, args.arm, alld, load_refs(args.out, args.archive, args.arm))
    counts, levels, olist, notes = [], [], [], {}
    pool = {}
    for n in A.nodes:
        iv = A.iv[n]
        G = Grid(iv)
        ok = iv["ok"].astype(bool).to_numpy()
        idle = iv["idle"].astype(bool).to_numpy()
        lv = iv["level_pct"].to_numpy(float)
        dd = iv["day"].to_numpy(float)
        aside = ~(iv["transient"].astype(bool).to_numpy() | iv["in_repair"].astype(bool).to_numpy())
        tr, rp = G._lay(iv["transient"].astype(float).to_numpy(), 0.0) > 0, G._lay(iv["in_repair"].astype(float).to_numpy(), 0.0) > 0
        notes[n] = {"NP_values_at_ok_false": int((iv["v_N-P"].to_numpy(bool) & ~ok).sum()),
                    "NS_values_at_ok_false": int((iv["v_N-S"].to_numpy(bool) & ~ok).sum()),
                    "NO_values_at_ok_false": int((iv["v_N-O"].to_numpy(bool) & ~ok).sum()), "rows": int(len(iv)),
                    "rows_ok_false": int((~ok).sum()), "link_duplicates": A.dups[n]}
        L = A.links[n]
        gl = L.index.get_level_values(1).to_numpy()
        span = (L["t1"] - L["t0"]).to_numpy(float)
        ing = np.isin(gl, iv["g"].to_numpy(float).astype(np.int64))
        notes[n]["link_rows_in_days"] = int(ing.sum())
        notes[n]["link_rows_span_outside_5_15"] = int((ing & ~((span >= 5) & (span <= 15))).sum())
        for m in MEAS + REG:
            bm = base(m)
            for gname, gd in groups.items():
                dmask = np.isin(G.day, gd)
                for am, mask in ((False, None), (True, aside)):
                    expo = int((np.isfinite(G.value(m, mask)) & dmask).sum())
                    for c in GRID_C[bm]:
                        for mm in GRID_M:
                            if am and not (c == LEVEL[bm] and mm == M_PRIMARY):
                                continue
                            os_ = [o for o in onsets(G, m, c, mm, mask) if o["day"] in gd]
                            counts.append({"archive": args.archive, "arm": args.arm, "group": gname, "node": n, "measure": m,
                                           "set_aside": am, "c": c, "m": mm, "onsets": len(os_), "valid": expo,
                                           "node_days": expo / 8640.0,
                                           "by_day": json.dumps({str(d): sum(1 for o in os_ if o["day"] == d) for d in gd})})
                            if not am and c == LEVEL[bm] and mm == M_PRIMARY:
                                for o in os_:
                                    r = iv.iloc[int(G.row[o["k"]])]
                                    r0 = iv.iloc[int(G.row[o["a"]])]
                                    olist.append({"archive": args.archive, "arm": args.arm, "group": gname, "node": n, "measure": m,
                                                  "day": o["day"], "utc": utc(o["t_onset"]), "run_start_utc": utc(o["t_start"]),
                                                  "length_s": o["length_s"], "peak": o["peak"], "level_pct": r["level_pct"],
                                                  "idle": bool(r["idle"]), "in_repair": bool(r["in_repair"]),
                                                  "transient": bool(r["transient"]),
                                                  "run_any_transient": bool(tr[o["a"]:o["b"]].any()),
                                                  "run_any_repair": bool(rp[o["a"]:o["b"]].any()),
                                                  "seg": r["seg"], "phase": r["phase"], "seq": r["seq"],
                                                  "step_start_utc": utc(r["step_start"]), "s_into_step": float(r["t0"] - r["step_start"]),
                                                  "work_first_interval": float(r0[WORK[bm]]), "ok": bool(r["ok"])})
        for m in MEAS + REG + ["D-T"]:                         # levels and blind share by node and load level
            x = iv[m].to_numpy(float)
            v = iv[f"v_{m}"].to_numpy(bool)
            for gname, gd in groups.items():
                dm = np.isin(dd, gd)
                cells = [("idle", dm & idle)] + [(f"{int(Lv)}", dm & ~idle & (lv == Lv)) for Lv in sorted(set(lv[dm & ~idle & np.isfinite(lv)]))]
                cells += [("no level", dm & ~idle & ~np.isfinite(lv)), ("all", dm)]
                for name, k in cells:
                    if not k.any():
                        continue
                    p = pool.setdefault((gname, m, name), {"x": [], "rows": 0, "ok": 0, "valid": 0, "valid_ok": 0})
                    p["x"].append(x[k & v]); p["rows"] += int(k.sum()); p["ok"] += int((k & ok).sum())
                    p["valid"] += int((k & v).sum()); p["valid_ok"] += int((k & v & ok).sum())
                    levels.append(level_row(args, gname, n, m, name, x[k & v], int(k.sum()), int((k & ok).sum()), int((k & v & ok).sum())))
    for (gname, m, name), p in pool.items():
        levels.append(level_row(args, gname, "all", m, name, np.concatenate(p["x"]), p["rows"], p["ok"], p["valid_ok"]))
    pd.DataFrame(counts).to_csv(os.path.join(out, "onset_counts.csv"), index=False)
    pd.DataFrame(levels).to_csv(os.path.join(out, "levels.csv"), index=False)
    pd.DataFrame(olist, columns=["archive", "arm", "group", "node", "measure", "day", "utc", "run_start_utc", "length_s", "peak",
                                 "level_pct", "idle", "in_repair", "transient", "run_any_transient", "run_any_repair", "seg",
                                 "phase", "seq", "step_start_utc", "s_into_step", "work_first_interval", "ok"]
                 ).to_csv(os.path.join(out, "onsets.csv"), index=False)
    wjson(os.path.join(out, "run.json"), {"archive": args.archive, "arm": args.arm, "groups": groups, "notes": notes, **usage()})
    print(f"{tag} {args.archive}/{args.arm}: days {alld} -> {out}", usage())


def level_row(args, gname, node, m, name, q, rows, n_ok, n_valid_ok):
    bm = base(m) if base(m) in GRID_C else None
    r = {"archive": args.archive, "arm": args.arm, "group": gname, "node": node, "measure": m, "level": name, "rows": rows,
         "rows_ok": n_ok, "valid": int(len(q)), "valid_ok": n_valid_ok, "blind_share": (1.0 - n_valid_ok / n_ok) if n_ok else None,
         "median": float(np.median(q)) if len(q) else None, "p99": float(np.percentile(q, 99)) if len(q) else None,
         "p99_9": float(np.percentile(q, 99.9)) if len(q) else None, "max": float(q.max()) if len(q) else None,
         "min": float(q.min()) if len(q) else None, "mean": float(q.mean()) if len(q) else None}
    for i, c in enumerate(GRID_C[bm] if bm else []):
        r[f"share_ge_c{i + 1}"] = float((q >= c).mean()) if len(q) else None
    return r


# ---------------------------------------------------------------------------------------------- replication
def cmd_replicate(args):
    """PLAN §7 item 2 with §12 points 17 and 18. Reads the reference days and, for the two ktlib checks, the fault
    day's episodes; computes no measure of the plan on a judged day or a fault day. Writes the reference constants."""
    a = ARCHIVES[args.archive]
    cfg = KC.load(a["config"])
    nodes = cfg["arms"][args.arm]["nodes"]
    res = {"archive": args.archive, "arm": args.arm, "checks": {}}
    eps = read_episodes(a, args.arm)
    fz = [e for e in json.load(open(os.path.join(a["work"], "stages", "faults.json")))["episodes"] if e["arm"] == args.arm]
    mine = [(e["n"], e["fault"], e["level_pct"], e["node"]) for e in eps]
    theirs = sorted((e["n"], e["fault"], e["level_pct"], e["node"]) for e in fz)
    res["checks"]["episodes"] = {"ok": mine == theirs, "n_log": len(mine), "n_stage": len(theirs)}
    rec = {e["n"]: e["slowed"] for e in fz if "slowed" in e}
    sl = {"ok": True, "episodes": {}}
    full = {n: ING.load_intervals(a["work"], n) for n in nodes}       # ktlib's own tables, whole
    if rec:
        cache = {}
        for ep in eps:
            if ep["n"] not in rec:
                continue
            if ep["node"] not in cache:
                cache[ep["node"]] = full[ep["node"]][full[ep["node"]]["day"] == a["fault_day"]]
            r = S._slowed(a["work"], cfg, dict(ep, arm=args.arm), S._episode_windows(ep, cfg), a["fault_day"], cache)
            same = r.get("slowed") == rec[ep["n"]].get("slowed") and all(
                abs(float(r[k]) - float(rec[ep["n"]][k])) <= 1e-9 * max(1.0, abs(float(rec[ep["n"]][k])))
                for k in ("base_ms", "fault_ms", "pct", "pct_lo", "pct_hi"))
            sl["episodes"][ep["n"]] = {"fault": ep["fault"], "slowed": r.get("slowed"), "recorded": rec[ep["n"]].get("slowed"),
                                       "pct": r.get("pct"), "recorded_pct": rec[ep["n"]].get("pct"), "identical": bool(same)}
            sl["ok"] = sl["ok"] and bool(same)
        del cache
    else:
        sl["note"] = "this archive's faults.json holds no slowed record"
    res["checks"]["slowed"] = sl
    # the script's inputs against ktlib's field parts, on the reference days, row for row
    A = Arm(args.archive, args.arm, a["ref"], None)
    fp = {"ok": True, "nodes": {}}
    tol = 1e-9
    for n in nodes:
        F = full[n][full[n]["day"].isin(a["ref"])]
        F = F.sort_values("t0").drop_duplicates(subset="g", keep="last").reset_index(drop=True)
        mine_iv = A.raw[n]
        q = {"rows": int(len(F)), "rows_script": int(len(mine_iv)), "duplicate_g_rows": int(full[n]["g"].duplicated().sum())}
        same_rows = len(F) == len(mine_iv) and bool((F["g"].to_numpy() == mine_iv["g"].to_numpy()).all())
        d = disk_parts(mine_iv)
        f7 = KF.f7_primary(F, cfg)
        v7 = f7["valid"].to_numpy(bool)
        P7 = np.exp(f7["y"].to_numpy(float))
        cmp7 = v7 & (P7 > 0.01 * (1 + 1e-12))
        with np.errstate(invalid="ignore"):
            bad7 = cmp7 & ~(np.abs(d["D-T"] - P7) <= tol * np.maximum(1.0, np.abs(P7)))
        q.update({"f7_valid": int(v7.sum()), "f7_compared": int(cmp7.sum()), "f7_at_floor": int((v7 & ~cmp7).sum()),
                  "f7_differ": int(bad7.sum()), "DT_valid_plan": int(d["v"].sum()),
                  "plan_valid_not_f7_valid": int((d["v"] & ~v7).sum())})
        f11 = KF.f11_primary(F, cfg)
        v11 = f11["valid"].to_numpy(bool)
        retr, outs = num(mine_iv, "d_tcp_retrans"), num(mine_iv, "d_tcp_outsegs")
        bad11 = v11 & ~((retr == f11["n"].to_numpy(float)) & (outs == f11["w"].to_numpy(float)))
        q.update({"f11_valid": int(v11.sum()), "f11_differ": int(bad11.sum())})
        # this node as a monitor: its link rows on link_frame against the script's pair values
        LF = KF.link_frame(ING.load_links(a["work"], n), full)
        LF = LF[LF["day"].isin(a["ref"])].drop_duplicates(subset=["target", "g"], keep="last").reset_index(drop=True)
        lr, lc = KF.link_rtt(LF, cfg), KF.link_retrans(LF, cfg)
        bad_r = bad_c = cmp_r = cmp_c = 0
        for tgt, ix in LF.groupby("target").groups.items():
            g = LF.loc[ix, "g"].to_numpy(float).astype(np.int64)
            r, dr, ds = A.pair(n, tgt, g)
            vr = lr.loc[ix, "valid"].to_numpy(bool)
            y = np.exp(lr.loc[ix, "y"].to_numpy(float))
            with np.errstate(invalid="ignore"):
                bad_r += int((vr & ~(np.abs(r - y) <= tol * np.maximum(1.0, np.abs(y)))).sum())
            cmp_r += int(vr.sum())
            vc = lc.loc[ix, "valid"].to_numpy(bool)
            bad_c += int((vc & ~((dr == lc.loc[ix, "n"].to_numpy(float)) & (ds == lc.loc[ix, "w"].to_numpy(float)))).sum())
            cmp_c += int(vc.sum())
        q.update({"link_frame_rows": int(len(LF)), "link_rtt_compared": cmp_r, "link_rtt_differ": bad_r,
                  "link_retrans_compared": cmp_c, "link_retrans_differ": bad_c, "link_duplicates_all_days": A.dups[n]})
        q["ok"] = bool(same_rows and q["f7_differ"] == 0 and q["f11_differ"] == 0 and bad_r == 0 and bad_c == 0
                       and q["f7_compared"] > 0 and q["f11_valid"] > 0 and cmp_r > 0 and cmp_c > 0)
        fp["nodes"][n] = q
        fp["ok"] = fp["ok"] and q["ok"]
    res["checks"]["field_parts"] = fp
    refs = reference(A)
    wjson(refs_path(args.out, args.archive, args.arm), refs)
    res["reference_ok"] = bool(all(v["D*"] is not None and v["D*"] > 0 for v in refs["D"].values())
                               and all(v["R*"] is not None and v["R*"] > 0 for v in refs["R"].values()))
    res["ok"] = bool(res["checks"]["episodes"]["ok"] and sl["ok"] and fp["ok"] and res["reference_ok"])
    res.update(usage())
    wjson(os.path.join(args.out, f"replication-{args.archive}-{args.arm}.json"), res)
    print(json.dumps(clean({"archive": args.archive, "arm": args.arm, **{c: x["ok"] for c, x in res["checks"].items()},
                            "reference_ok": res["reference_ok"]})))
    print("slowed:", json.dumps(clean(sl["episodes"]) if rec else sl.get("note")))
    for n, q in fp["nodes"].items():
        print(f"  {n}: {json.dumps(clean(q))}")
    for n, v in refs["D"].items():
        print(f"  D*({n}) = {v['D*']:.4f} ms  n {v['n']}  p10 {v['p10']:.4f}  p90 {v['p90']:.4f}  reads {v['Dr*']:.4f}  writes {v['Dw*']:.4f}")
    rs = [v["R*"] for v in refs["R"].values() if v["R*"] is not None]
    print(f"  R*: {len(rs)} of {len(refs['R'])} pairs, {min(rs):.4f} to {max(rs):.4f} ms; n {min(v['n'] for v in refs['R'].values())} to {max(v['n'] for v in refs['R'].values())}")
    print("REPLICATION", "PASSED" if res["ok"] else "FAILED", usage())
    return 0 if res["ok"] else 1


# ---------------------------------------------------------------------------------------------- self-test
def cmd_selftest(args):
    """The window, rule, lower-median and measure code on made-up rows with known answers. Reads no archive."""
    n = 200
    g = np.arange(1000, 1000 + n)
    t0 = g * 10.0 + 3.0
    x = np.zeros(n)
    fs, fe = t0[50] + 4.0, t0[140] + 4.0                     # the fault starts 4 s into interval 50
    x[50] = 2.5; x[51:140] = 5.0; x[140] = 2.1; x[20] = 6.0
    iv = pd.DataFrame({"g": g, "t0": t0, "t1": t0 + 10.0, "day": 5.0, "D-S": x, "v_D-S": True})
    iv.loc[60, "v_D-S"] = False                               # an invalid interval ends a run
    iv = iv.drop(index=70).reset_index(drop=True)             # a missing row ends a run
    G = Grid(iv)
    d = detect(G, "D-S", 2.0, 2, fs, fe)
    assert abs(d["td_s"] - 16.0) < 1e-9 and not d["alarm_at_onset"] and not d["uses_baseline"], d
    assert abs(detect(G, "D-S", 3.0, 2, fs, fe)["td_s"] - 26.0) < 1e-9
    assert abs(detect(G, "D-S", 2.0, 1, fs, fe)["td_s"] - 6.0) < 1e-9
    assert detect(G, "D-S", 7.0, 2, fs, fe)["td_s"] is None
    os_ = onsets(G, "D-S", 2.0, 2)
    assert [(o["a"], o["b"]) for o in os_] == [(50, 60), (61, 70), (71, 141)], os_
    assert len(onsets(G, "D-S", 2.0, 1)) == 4
    mask = np.ones(len(iv), bool); mask[55] = False           # an interval set aside ends a run too
    assert [(o["a"], o["b"]) for o in onsets(G, "D-S", 2.0, 2, mask)] == [(50, 55), (56, 60), (61, 70), (71, 141)]
    y = x.copy(); y[49] = 2.0
    iv2 = pd.DataFrame({"g": g, "t0": t0, "t1": t0 + 10.0, "day": 5.0, "D-S": y, "v_D-S": True})
    d2 = detect(Grid(iv2), "D-S", 2.0, 2, fs, fe)
    assert abs(d2["td_s"] - 6.0) < 1e-9 and d2["uses_baseline"] and abs(d2["td_restart_s"] - 16.0) < 1e-9, d2
    y[48] = 2.0
    d3 = detect(Grid(iv2.assign(**{"D-S": y})), "D-S", 2.0, 2, fs, fe)
    assert d3["alarm_at_onset"] and d3["td_s"] is None, d3
    assert int(S._in(t0, (t0[20], t0[50] + 4.0)).sum()) == 30   # intervals wholly inside, as stages._in
    # the lower median: the ceil(n/2)-th smallest of the usable values
    X = np.array([[5.0, 1.0, 3.0, 2.0, 4.0], [5.0, 1.0, 3.0, 2.0, 4.0], [5.0, 1.0, 3.0, 2.0, 4.0], [5.0, 1.0, 3.0, 2.0, 4.0]])
    U = np.array([[1, 1, 1, 1, 1], [1, 0, 1, 1, 1], [1, 0, 1, 0, 1], [1, 0, 0, 0, 1]], bool)
    v, k = lower_median(X, U, 3)
    assert list(k) == [5, 4, 3, 2] and v[0] == 3.0 and v[1] == 3.0 and v[2] == 4.0 and np.isnan(v[3]), (v, k)
    v2, _ = lower_median(X[:, :2], U[:, :2], 2)               # two monitors: the smaller, and only with both
    assert v2[0] == 1.0 and np.isnan(v2[1])
    # the measures on a made-up arm of four nodes (need 3 pairs), one row each
    class Fake(Arm):
        def __init__(self):
            self.a = {"need_pairs": 3}
            self.nodes = ["a", "b", "c", "d"]
            row = {"g": 7, "t0": 73.0, "t1": 83.0, "dt": 10.0, "ok": True, "day": 5, "d_dm_reads": 1500, "d_dm_writes": 500,
                   "d_dm_rms": 600, "d_dm_wms": 400, "d_dm_rsect": 16000, "d_dm_wsect": 16000, "d_sl_reads": 1500, "d_sl_writes": 500,
                   "d_sl_rms": 300, "d_sl_wms": 100, "d_tcp_retrans": 30, "d_tcp_outsegs": 10000, "d_net_rx_pkts": 5000,
                   "d_net_tx_pkts": 5000, "d_net_rx_drop": 1, "d_net_tx_drop": 0, "d_net_rx_errs": 0, "d_net_tx_errs": 0,
                   "x_disk": 200.0, "x_net": 500.0, "x_req": 100.0, "disk_util": 0.1, "psi_io_frac": 0.0}
            self.raw = {n: pd.DataFrame([row, dict(row, g=8, d_dm_reads=400, d_tcp_outsegs=4000)]) for n in self.nodes}
            lk = []
            for i in self.nodes:
                for j in self.nodes:
                    if i != j:
                        rtt = {"b": 0.9, "c": 1.5, "d": 0.6}.get(i, 0.5) if j == "a" else 0.5
                        lk.append({"monitor": i, "target": j, "g": 7, "t0": 73.0, "t1": 83.0, "rtt_ms": rtt, "d_retrans": 2.0,
                                   "d_segs": 3000.0 if not (i == "d" and j == "a") else 50.0})
            L = pd.DataFrame(lk)
            self.links = {n: L[L["monitor"] == n].set_index(["target", "g"]).sort_index() for n in self.nodes}
            self.refs = {"D": {n: {"D*": 0.25, "Dr*": 0.2, "Dw*": 0.4} for n in self.nodes},
                         "R": {f"{i}>{j}": {"R*": 0.3} for i in self.nodes for j in self.nodes if i != j}}
    F = Fake()
    q = measures(F, "a")
    r = q.iloc[0]
    want = {"D-T": 0.5, "D-S": 2.0, "D-A": 0.25, "D-Tr": 0.4, "D-Tw": 0.8, "L-T": 0.2, "dm-loop": 0.3, "N-L": 0.3,
            "N-P": 3.0, "N-PA": 0.6, "N-P@reg": 3.0, "N-O": 100 * 6 / 9000.0, "N-S": 0.5 / 0.3, "n_use_P": 2.0, "bytes_io": 8192.0}
    for k_, v_ in want.items():
        if k_ in ("N-P", "N-PA"):                             # only b and c are usable (d sent 50 segments): not valid
            assert not bool(r[f"v_{k_}"]) and np.isnan(r[k_]), (k_, r[k_])
        else:
            assert abs(r[k_] - v_) < 1e-12, (k_, r[k_], v_)
    assert bool(r["v_N-P@reg"]) and abs(r["N-PA@reg"] - 0.6) < 1e-12   # b 0.9, c 1.5, d 0.6: the lower median is 0.9
    assert bool(r["v_D-S"]) and bool(r["v_N-L"]) and bool(r["v_N-O"]) and bool(r["v_N-S"])
    r2 = q.iloc[1]                                            # 900 I/Os, 4000 segments, no link row: blind
    assert not bool(r2["v_D-S"]) and bool(r2["v_D-S@reg"]) and not bool(r2["v_N-L"]) and bool(r2["v_N-L@reg"])
    assert not bool(r2["v_N-O"]) and not bool(r2["v_N-S"]) and not bool(r2["v_N-O@reg"])
    print("selftest: ok")
    return 0


# ---------------------------------------------------------------------------------------------- report
def fmt(x, nd=3):
    if x is None or (isinstance(x, (float, np.floating)) and not math.isfinite(x)):
        return "–"
    if isinstance(x, (bool, np.bool_)):
        return "yes" if x else "no"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, (float, np.floating)):
        return f"{x:.{nd}f}"
    return str(x)


def md(rows, cols):
    out = ["| " + " | ".join(c for c, _ in cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for r in rows:
        out.append("| " + " | ".join(f(r) if callable(f) else fmt(r.get(f)) for _, f in cols) + " |")
    return "\n".join(out)


def tdv(x):
    return None if x is None or pd.isna(x) else float(x)


def tds(d):
    """A detection as text: its time, 'at onset' or 'none'."""
    if bool(d["alarm_at_onset"]):
        return "at onset"
    t = tdv(d["td_s"])
    return "none" if t is None else f"{t:.1f}" + ("*" if bool(d["uses_baseline"]) else "")


def load_out(basedir, archive, arm, ftag="fault", htag="healthy"):
    d = os.path.join(basedir, f"{archive}-{arm}")
    o = {}
    f = os.path.join(d, ftag)
    if os.path.exists(os.path.join(f, "matrix.csv")):
        o["matrix"] = pd.read_csv(os.path.join(f, "matrix.csv"))
        o["det"] = pd.read_csv(os.path.join(f, "detection.csv"))
        o["trade"] = pd.read_csv(os.path.join(f, "tradeoff_detection.csv"))
        o["naming"] = pd.read_csv(os.path.join(f, "naming.csv"))
        o["day_onsets"] = pd.read_csv(os.path.join(f, "fault_day_onsets.csv"))
        o["harm"] = json.load(open(os.path.join(f, "harm.json")))
        o["fault_run"] = json.load(open(os.path.join(f, "run.json")))
    h = os.path.join(d, htag)
    if os.path.exists(os.path.join(h, "onset_counts.csv")):
        o["counts"] = pd.read_csv(os.path.join(h, "onset_counts.csv"))
        o["levels"] = pd.read_csv(os.path.join(h, "levels.csv"), dtype={"level": str})
        o["onsets"] = pd.read_csv(os.path.join(h, "onsets.csv"))
        o["healthy_run"] = json.load(open(os.path.join(h, "run.json")))
    p = refs_path(basedir, archive, arm)
    if os.path.exists(p):
        o["refs"] = json.load(open(p))
    return o


def cell(M, n, m, col):
    r = M[(M["n"] == n) & (M["measure"] == m)]
    return float(r[col].iloc[0]) if len(r) else float("nan")


def quiet(o, m, group="judged", nodes=None, aside=False):
    C = o["counts"]
    k = C[(C["measure"] == m) & (C["group"] == group) & (C["c"] == LEVEL[base(m)]) & (C["m"] == M_PRIMARY) & (C["set_aside"] == aside)]
    if nodes is not None:
        k = k[k["node"].isin(nodes)]
    return int(k["onsets"].sum()), float(k["node_days"].sum()), {r["node"]: int(r["onsets"]) for _, r in k.iterrows()}


def rule_conditions(o: dict, archive: str, cname: str, rule: str, reg: bool = False) -> dict:
    """The three conditions of PLAN §5 for one rule of one class (§12 points 11 and 12)."""
    a, cl = ARCHIVES[archive], CLASSES[cname]
    M, D = o["matrix"], o["det"]
    sm, lo, hi = cl["size"][rule]
    rk = rule + ("@reg" if reg else "")
    eps = []
    for n in sorted(M.loc[M["fault"] == cl["fault"], "n"].unique()):
        d = D[(D["measure"] == rk) & (D["n"] == n)].iloc[0]
        td = tdv(d["td_s"])
        rise = cell(M, n, sm, "rise")
        eps.append({"n": int(n), "level_pct": int(d["level_pct"]), "node": d["node"], "td": tds(d), "td_s": td,
                    "td_restart_s": tdv(d["td_restart_s"]), "first_interval_at_level_s": tdv(d["first_interval_at_level_s"]),
                    "alarm_at_onset": bool(d["alarm_at_onset"]), "uses_baseline": bool(d["uses_baseline"]),
                    "speed_ok": td is not None and td <= SPEED_S, "size_measure": sm, "rise": rise,
                    "size_ok": bool(np.isfinite(rise) and lo <= rise <= hi),
                    "baseline": cell(M, n, rule, "baseline"), "first_full": cell(M, n, rule, "first_full"),
                    "mean_min2_5": cell(M, n, rule, "mean_min2_5"), "max_fault": cell(M, n, rule, "max_fault")})
    c = {"class": cname, "rule": rk, "level": LEVEL[rule], "episodes": eps, "band": [lo, hi], "size_measure": sm,
         "speed": bool(eps) and all(e["speed_ok"] for e in eps), "size": bool(eps) and all(e["size_ok"] for e in eps)}
    if "counts" in o:
        c["onsets"], c["node_days"], c["by_node"] = quiet(o, rk)
        c["rate"] = c["onsets"] / c["node_days"] if c["node_days"] else None
        c["onsets_aside"], c["node_days_aside"], _ = quiet(o, rk, aside=True)
        c["quiet_max"], c["expo_min"] = a["quiet_max"], a["expo_min"]
        c["quiet"] = c["onsets"] <= a["quiet_max"]
        c["testable"] = c["node_days"] >= a["expo_min"]
        c["met"] = bool(c["speed"] and c["size"] and c["quiet"] and c["testable"])
        if "d01" in c["by_node"] and archive == "confirm":
            c["onsets_d01"] = c["by_node"]["d01"]
            c["onsets_d02_d06"] = c["onsets"] - c["onsets_d01"]
    return c


def class_outcome(o: dict, archive: str, cname: str) -> dict:
    """§12 point 13: (a) met; (b) the second form; (c) disk only: met except on d01; (d) not testable; (e) not met."""
    cl = CLASSES[cname]
    p, s = rule_conditions(o, archive, cname, cl["primary"]), rule_conditions(o, archive, cname, cl["second"])
    out = {"primary": p, "second": s}
    if "met" not in p:
        out["outcome"] = None
        return out
    qm = p["quiet_max"]
    if p["met"]:
        oc = "met"
    elif s["met"]:
        oc = cl["second_name"]
    elif (cname == "disk delay" and archive == "confirm" and p["speed"] and p["size"] and p["testable"]
          and p["onsets_d02_d06"] <= qm and p["onsets_d01"] > qm):
        oc = "met except on d01"
    elif p["speed"] and p["size"] and not p["testable"]:
        oc = "not testable"
    else:
        oc = "not met"
    out["outcome"] = oc
    out["means"] = MEANS["met" if oc.startswith("met ") and oc != "met except on d01" else oc]
    if cname == "disk delay" and archive == "confirm":
        out["open_d01_case"] = bool(p["speed"] and p["size"] and not p["quiet"] and p["onsets_d02_d06"] <= qm and p["onsets_d01"] <= qm)
        out["second_except_d01"] = bool(s["speed"] and s["size"] and s["onsets_d02_d06"] <= qm and s["onsets_d01"] > qm)
    return out


def lvl(o, m, level, node="all", group="judged"):
    L = o["levels"]
    r = L[(L["measure"] == m) & (L["level"] == str(level)) & (L["node"] == node) & (L["group"] == group)]
    return r.iloc[0].to_dict() if len(r) else None


def fired_on(o, n, node=None):
    """Rules fired during the fault of episode n: on the faulted node, or on every other node (dict node -> names)."""
    r = o["naming"][o["naming"]["n"] == n].iloc[0]
    f = {k: [x.split(" (")[0] for x in v] for k, v in json.loads(r["fired_json"]).items()}
    return f[r["node"]] if node is None else {k: v for k, v in f.items() if k != r["node"]}


def expectations(o: dict, archive: str, arm: str) -> dict:
    """E1-E12 on the confirmatory archive; E13 on the kill-test archive's arms (called per arm)."""
    M, D = o["matrix"], o["det"]
    epn = lambda f: sorted(int(x) for x in M.loc[M["fault"] == f, "n"].unique())   # noqa: E731
    dd, nn_ = epn("ddelay"), epn("net")

    def det(m, n):
        return D[(D["measure"] == m) & (D["n"] == n)].iloc[0]

    def within(m, n):
        t = tdv(det(m, n)["td_s"])
        return t is not None and t <= SPEED_S

    def detected(m, n):
        return tdv(det(m, n)["td_s"]) is not None
    E = {}
    if archive == "killtest":
        if arm == "dedicated":
            np_ = rule_conditions(o, archive, "network delay", "N-P")
            nl = rule_conditions(o, archive, "network loss", "N-L")
            ds_max = [cell(M, n, "D-S", "max_fault") for n in dd]
            E["E13"] = {"held": bool(np_["speed"] and np_["size"] and nl["speed"] and nl["size"] and all(x < 2 for x in ds_max)
                                     and all(detected("D-A", n) for n in dd)),
                        "NP_speed": np_["speed"], "NP_size": np_["size"], "NL_speed": nl["speed"], "NL_size": nl["size"],
                        "NP": [(e["n"], e["td"], e["rise"]) for e in np_["episodes"]], "NL": [(e["n"], e["td"], e["rise"]) for e in nl["episodes"]],
                        "DS_max_fault": ds_max, "DS_mean_min2_5": [cell(M, n, "D-S", "mean_min2_5") for n in dd],
                        "DA_td": [tds(det("D-A", n)) for n in dd], "DS_td": [tds(det("D-S", n)) for n in dd]}
        else:
            below = [cell(M, n, "N-P", "max_fault") < 2 for n in nn_]
            E["E13"] = {"held": bool(sum(below) >= 3 and all(detected("N-PA", n) for n in nn_) and all(detected("D-S", n) for n in dd)),
                        "NP_max_fault": [cell(M, n, "N-P", "max_fault") for n in nn_],
                        "NP_mean_min2_5": [cell(M, n, "N-P", "mean_min2_5") for n in nn_], "NP_below_2": int(sum(below)),
                        "NPA_td": [tds(det("N-PA", n)) for n in nn_], "NP_td": [tds(det("N-P", n)) for n in nn_],
                        "DS_td": [tds(det("D-S", n)) for n in dd], "DS_max_fault": [cell(M, n, "D-S", "max_fault") for n in dd]}
        return E
    r = [cell(M, n, "D-T", "rise") for n in dd]
    E["E1"] = {"held": all(0.80 <= x <= 1.05 for x in r), "DT_rise": r}
    ff = [cell(M, n, "D-S", "first_full") for n in dd]
    E["E2"] = {"held": all(within("D-S", n) and within("D-A", n) for n in dd) and all(x >= 3 for x in ff),
               "DS_td": [tds(det("D-S", n)) for n in dd], "DA_td": [tds(det("D-A", n)) for n in dd], "DS_first_full": ff}
    r1, r2 = [cell(M, n, "N-PA", "rise") for n in nn_], [cell(M, n, "N-SA", "rise") for n in nn_]
    E["E4"] = {"held": all(0.90 <= x <= 1.10 for x in r1 + r2), "NPA_rise": r1, "NSA_rise": r2}
    E["E5"] = {"held": all(within("N-P", n) and within("N-S", n) for n in nn_),
               "NP_td": [tds(det("N-P", n)) for n in nn_], "NS_td": [tds(det("N-S", n)) for n in nn_]}
    oth = {n: {k: [x for x in v if x in ("N-P", "N-S")] for k, v in fired_on(o, n, "others").items()} for n in nn_}
    oth = {n: {k: v for k, v in d.items() if v} for n, d in oth.items()}
    E["E6"] = {"held": not any(oth.values()), "others_fired": oth}
    E["E7"] = {"held": None, "note": "no prediction"}
    r1, r2 = [cell(M, n, "N-L", "rise") for n in nn_], [cell(M, n, "N-O", "rise") for n in nn_]
    E["E8"] = {"held": all(0.30 <= x <= 0.55 for x in r1) and all(0.45 <= x <= 0.60 for x in r2), "NL_rise": r1, "NO_rise": r2,
               "NL_part": all(0.30 <= x <= 0.55 for x in r1), "NO_part": all(0.45 <= x <= 0.60 for x in r2)}
    E["E9"] = {"held": all(within("N-L", n) and within("N-O", n) for n in nn_),
               "NL_td": [tds(det("N-L", n)) for n in nn_], "NO_td": [tds(det("N-O", n)) for n in nn_]}
    prim = ("D-S", "N-P", "N-L")
    ctl = {n: [x for x in fired_on(o, n) if x in prim] for f in ("cpu", "cpu_large", "disk") for n in epn(f)}
    dsk = {n: cell(M, n, "D-S", "max_fault") for n in epn("disk")}
    cross_dd = {n: [x for x in fired_on(o, n) if x in ("N-P", "N-S", "N-L")] for n in dd}
    cross_net = {n: [x for x in fired_on(o, n) if x == "D-S"] for n in nn_}
    E["E11"] = {"held": not any(ctl.values()) and all(v < 1.5 for v in dsk.values()) and not any(cross_dd.values()) and not any(cross_net.values()),
                "cpu_disk_primary_fired": {k: v for k, v in ctl.items() if v}, "disk_DS_max_fault": dsk,
                "disk_DS_mean_min2_5": {n: cell(M, n, "D-S", "mean_min2_5") for n in epn("disk")},
                "ddelay_network_fired": {k: v for k, v in cross_dd.items() if v}, "net_DS_fired": {k: v for k, v in cross_net.items() if v},
                "mem_fired": {n: fired_on(o, n) for n in epn("mem")}}
    if "counts" in o:
        on, nd_, by = quiet(o, "D-S")
        onr, _, _ = quiet(o, "D-S@reg")
        O = o["onsets"]
        Or = O[(O["measure"] == "D-S@reg") & (O["group"] == "judged")]
        idle_r = int(Or["idle"].astype(bool).sum())
        d01, rest = by.get("d01", 0), on - by.get("d01", 0)
        E["E3"] = {"held": bool(d01 > 3 and rest <= 3 and onr > on and idle_r > onr / 2.0), "d01": d01, "d02_d06": rest,
                   "part_a": bool(d01 > 3 and rest <= 3), "onsets_1000": on, "onsets_10": onr, "onsets_10_idle": idle_r,
                   "part_b": bool(onr > on and idle_r > onr / 2.0)}
        onl, _, _ = quiet(o, "N-L")
        Ol = O[(O["measure"] == "N-L") & (O["group"] == "judged")]
        trn = int(Ol["transient"].astype(bool).sum())
        E["E10"] = {"held": bool(onl > 3 and trn > onl / 2.0), "onsets": onl, "in_transient": trn,
                    "run_any_transient": int(Ol["run_any_transient"].astype(bool).sum()), "in_repair": int(Ol["in_repair"].astype(bool).sum()),
                    "NO_onsets": quiet(o, "N-O")[0]}
        L = o["levels"]
        lv = sorted({x for x in L.loc[(L["group"] == "judged") & (L["node"] == "all"), "level"].unique() if x.isdigit()}, key=int)
        hi_ = [x for x in lv if int(x) >= 50]
        tab = {m: {x: (1.0 - lvl(o, m, x)["blind_share"]) for x in lv + ["idle"] if lvl(o, m, x) is not None} for m in prim}
        worst = {m: min((1.0 - r["blind_share"], r["node"], r["level"]) for _, r in L[(L["group"] == "judged") & (L["measure"] == m)
                        & (L["node"] != "all") & L["level"].isin(hi_)].iterrows()) for m in prim}
        a_ = all(tab[m][x] >= 0.95 for m in prim for x in hi_)
        b_ = all(tab[m].get("idle", 0.0) < 0.5 for m in ("D-S", "N-L"))
        E["E12"] = {"held": bool(a_ and b_), "part_a": bool(a_), "part_b": bool(b_), "valid_share": tab,
                    "worst_node_at_50_up": {m: list(w) for m, w in worst.items()},
                    "node_alone_changes_a": bool(a_ and any(w[0] < 0.95 for w in worst.values()))}
    return E


def cmd_report(args):
    basedir = args.out
    dry = bool(getattr(args, "dry", False))
    ft, ht = ("dry-fault", "selftest-ref") if dry else ("fault", "healthy")
    tdir = os.path.join(basedir, "dry-tables") if dry else os.path.join(EXPL, "tables")
    os.makedirs(tdir, exist_ok=True)
    outs = {(ar, arm): load_out(basedir, ar, arm, ft, ht) for ar in ARCHIVES for arm in ARCHIVES[ar]["arms"]}
    outs = {k: v for k, v in outs.items() if "matrix" in v}
    if dry:
        for o in outs.values():                               # the dry healthy run has one group; read it as the judged days
            for k in ("counts", "levels", "onsets"):
                if k in o:
                    o[k] = o[k].assign(group="judged")
    summary, body = {}, []

    def cat(key):
        fr = [o[key] for o in outs.values() if key in o]
        return pd.concat(fr, ignore_index=True) if fr else pd.DataFrame()
    for name, key in (("matrix", "matrix"), ("detection", "det"), ("tradeoff_detection", "trade"), ("naming", "naming"),
                      ("fault_day_onsets", "day_onsets"), ("onset_counts", "counts"), ("levels", "levels"), ("onsets", "onsets")):
        df = cat(key)
        if key == "naming" and len(df):
            df = df.drop(columns=["fired_json"])
        df.to_csv(os.path.join(tdir, f"x21_{name}.csv"), index=False)
    refrows = []
    for (ar, arm), o in outs.items():
        for n, v in o.get("refs", {}).get("D", {}).items():
            refrows.append({"archive": ar, "arm": arm, "constant": f"D*({n})", "value": v["D*"], "n": v["n"], "p10": v["p10"], "p90": v["p90"],
                            "reads": v["Dr*"], "writes": v["Dw*"]})
        for k, v in o.get("refs", {}).get("R", {}).items():
            refrows.append({"archive": ar, "arm": arm, "constant": f"R*({k})", "value": v["R*"], "n": v["n"], "p10": v["p10"], "p90": v["p90"]})
    pd.DataFrame(refrows).to_csv(os.path.join(tdir, "x21_reference.csv"), index=False)
    hrows = []
    for (ar, arm), o in outs.items():
        for h in o["harm"]:
            r = {k: v for k, v in h.items() if not isinstance(v, dict)}
            for k in ("local_read", "coord_read", "coord_write", "others_coord_read", "others_coord_write"):
                for q in ("slowed", "base_ms", "fault_ms", "pct", "pct_lo", "pct_hi"):
                    r[f"{k}_{q}"] = (h.get(k) or {}).get(q)
            r.update(h.get("sums") or {})
            hrows.append(r)
    H = pd.DataFrame(hrows)
    H.to_csv(os.path.join(tdir, "x21_harm.csv"), index=False)

    for (ar, arm), o in outs.items():
        key = f"{ar}/{arm}"
        cls = {c: class_outcome(o, ar, c) for c in CLASSES}
        E = expectations(o, ar, arm)
        own = {m: rule_conditions(o, ar, "network delay", "N-P") for m in ()}
        M, D = o["matrix"], o["det"]
        body.append(f"\n## {key}\n")
        # the rule
        for c, r in cls.items():
            body.append(f"\n### {c}: **{r['outcome']}**\n")
            for which in ("primary", "second"):
                q = r[which]
                body.append(f"\n{which} rule {q['rule']} at {q['level']} (size on {q['size_measure']}, band {q['band'][0]}–{q['band'][1]}): "
                            f"speed {'met' if q['speed'] else 'not met'}; size {'met' if q['size'] else 'not met'}"
                            + (f"; quiet {'met' if q['quiet'] else 'not met'} ({q['onsets']} onsets in {q['node_days']:.2f} node-days, by node {q['by_node']}; "
                               f"set aside: {q['onsets_aside']} in {q['node_days_aside']:.2f}); testable {q['testable']}" if "quiet" in q else "") + "\n")
                body.append(md(q["episodes"], [("ep", "n"), ("load", "level_pct"), ("node", "node"), ("baseline", "baseline"), ("first full", "first_full"),
                                               ("mean min 2–5", "mean_min2_5"), ("max in fault", "max_fault"), ("detection (s)", "td"),
                                               ("restarted (s)", lambda e: fmt(e["td_restart_s"], 1)), ("first at level (s)", lambda e: fmt(e["first_interval_at_level_s"], 1)),
                                               ("speed", "speed_ok"), (f"rise of {q['size_measure']}", lambda e: fmt(e["rise"], 4)), ("size", "size_ok")]))
            if "open_d01_case" in r:
                body.append(f"\nopen d01 case: {r['open_d01_case']}; second form 'except d01' pattern: {r['second_except_d01']}\n")
        # the eight episodes in full
        body.append("\n### slowdown matrix, `net` and `ddelay` episodes (baseline → first full → mean minutes 2–5; rise)\n")
        sub = M[M["fault"].isin(["net", "ddelay"]) & M["measure"].isin(MEAS + ["D-T", "D-Tr", "D-Tw", "L-T", "dm-loop", "N-Lpeer", "x_req", "x_disk", "ios", "outsegs", "segs_own", "n_use_P", "drop_err_pkt", "bytes_io", "disk_util", "psi_io_frac"])]
        body.append(md(sub.to_dict("records"), [("ep", "n"), ("fault", "fault"), ("load", "level_pct"), ("node", "node"), ("measure", "measure"),
                                                ("baseline", lambda r: fmt(r["baseline"], 4)), ("onset int.", lambda r: fmt(r["onset_interval"], 4)),
                                                ("first full", lambda r: fmt(r["first_full"], 4)), ("mean 2–5", lambda r: fmt(r["mean_min2_5"], 4)),
                                                ("rise", lambda r: fmt(r["rise"], 4)), ("max", lambda r: fmt(r["max_fault"], 4)),
                                                ("after end", lambda r: fmt(r["first_after_end"], 4)), ("n base/2–5", lambda r: f"{r['n_base']}/{r['n_min2_5']} of {r['rows_base']}/{r['rows_min2_5']}")]))
        body.append("\n### detection, all episodes (seconds; * the run holds a baseline interval)\n")
        drows = []
        for n in sorted(D["n"].unique()):
            d0 = D[D["n"] == n]
            r = {"n": int(n), "fault": d0["fault"].iloc[0], "level_pct": int(d0["level_pct"].iloc[0]), "node": d0["node"].iloc[0],
                 "frozen": d0["frozen_fields_td_s"].iloc[0], "frozen_judged": tdv(d0["frozen_judged_s"].iloc[0])}
            for m in MEAS + REG:
                r[m] = tds(d0[d0["measure"] == m].iloc[0])
            drows.append(r)
        body.append(md(drows, [("ep", "n"), ("fault", "fault"), ("load", "level_pct"), ("node", "node")] + [(m, m) for m in MEAS]
                       + [("frozen judged", lambda r: fmt(r["frozen_judged"], 1)), ("frozen fields", "frozen")]))
        body.append("\n### detection with the registered minimums\n")
        body.append(md(drows, [("ep", "n"), ("fault", "fault"), ("node", "node")] + [(m, m) for m in REG]))
        body.append("\n### naming\n")
        body.append(md(o["naming"].to_dict("records"), [("ep", "n"), ("fault", "fault"), ("load", "level_pct"), ("node", "node"),
                                                        ("fired on the faulted node", "fired_on_faulted"), ("fired on other nodes", "fired_on_others")]))
        body.append("\n### max in the fault of each rule measure, all episodes (the faulted node)\n")
        xr = []
        for n in sorted(M["n"].unique()):
            r = {"n": int(n), "fault": M.loc[M["n"] == n, "fault"].iloc[0], "node": M.loc[M["n"] == n, "node"].iloc[0]}
            for m in MEAS + ["D-T"]:
                r[m] = f"{fmt(cell(M, n, m, 'baseline'))} → {fmt(cell(M, n, m, 'mean_min2_5'))} (max {fmt(cell(M, n, m, 'max_fault'))})"
            xr.append(r)
        body.append(md(xr, [("ep", "n"), ("fault", "fault"), ("node", "node")] + [(m, m) for m in ["D-T"] + MEAS]))
        body.append("\n### harm\n")
        hh = [h for h in hrows if h["archive"] == ar and h["arm"] == arm]

        def hs(k):
            return lambda r: (f"{fmt(r.get(k + '_base_ms'))} → {fmt(r.get(k + '_fault_ms'))} ms, {fmt(r.get(k + '_pct'), 1)}% [{fmt(r.get(k + '_pct_lo'), 1)}, {fmt(r.get(k + '_pct_hi'), 1)}]"
                              + (" slowed" if r.get(k + "_slowed") else ""))
        body.append(md(hh, [("ep", "n"), ("fault", "fault"), ("load", "level_pct"), ("node", "node"), ("D-T rise", lambda r: fmt(r["DT_rise"], 3)),
                            ("N-PA rise", lambda r: fmt(r["NPA_rise"], 3)), ("N-L rise", lambda r: fmt(r["NL_rise"], 3)),
                            ("local reads", hs("local_read")), ("coord. reads", hs("coord_read")), ("coord. writes", hs("coord_write")),
                            ("others coord. reads", hs("others_coord_read")), ("others coord. writes", hs("others_coord_write")),
                            ("x_req %", lambda r: fmt(r["x_req_change_pct"], 1))]))
        body.append(md(hh, [("ep", "n"), ("fault", "fault"), ("node", "node")] + [(f"{w} {wn} {c}", f"{w}_{wn}_{c}") for w in ("faulted", "others")
                            for c in ("cr_read_timeouts", "cr_write_timeouts", "drop_mutation", "drop_read") for wn in ("base", "fault")]
                       + [("rows f b/f", lambda r: f"{r.get('faulted_base_rows')}/{r.get('faulted_fault_rows')}"), ("rows o b/f", lambda r: f"{r.get('others_base_rows')}/{r.get('others_fault_rows')}")]))
        if "counts" in o:
            C, L, O = o["counts"], o["levels"], o["onsets"]
            body.append("\n### healthy days: onsets of each rule (level of the rule, m = 2)\n")
            qrows = []
            for g_ in C["group"].unique():
                for m in MEAS + REG:
                    for am in (False, True):
                        on, nd_, by = quiet(o, m, g_, aside=am)
                        qrows.append({"group": g_, "measure": m, "aside": am, "onsets": on, "node_days": nd_, "rate": on / nd_ if nd_ else None, "by": json.dumps(by)})
            body.append(md(qrows, [("days", "group"), ("measure", "measure"), ("set aside", "aside"), ("onsets", "onsets"), ("node-days", lambda r: fmt(r["node_days"], 2)),
                                   ("per node-day", lambda r: fmt(r["rate"], 3)), ("by node", "by")]))
            body.append("\n### healthy days: levels and blind share by load level, all nodes pooled (judged days)\n")
            lrows = L[(L["group"] == "judged") & (L["node"] == "all")].to_dict("records")
            body.append(md(lrows, [("measure", "measure"), ("load", "level"), ("rows ok", "rows_ok"), ("valid", "valid"), ("blind share", lambda r: fmt(r["blind_share"], 4)),
                                   ("median", lambda r: fmt(r["median"], 4)), ("p99", lambda r: fmt(r["p99"], 4)), ("p99.9", lambda r: fmt(r["p99_9"], 4)),
                                   ("max", lambda r: fmt(r["max"], 3))] + [(f"≥ c{i}", (lambda i: lambda r: fmt(r.get(f"share_ge_c{i}"), 5))(i)) for i in (1, 2, 3, 4)]))
            body.append("\n### healthy days: levels by node, all load levels (judged days)\n")
            lrows = L[(L["group"] == "judged") & (L["node"] != "all") & (L["level"] == "all") & L["measure"].isin(MEAS + ["D-T"])].to_dict("records")
            body.append(md(lrows, [("measure", "measure"), ("node", "node"), ("rows ok", "rows_ok"), ("valid", "valid"), ("blind share", lambda r: fmt(r["blind_share"], 4)),
                                   ("median", lambda r: fmt(r["median"], 4)), ("p99", lambda r: fmt(r["p99"], 4)), ("p99.9", lambda r: fmt(r["p99_9"], 4)), ("max", lambda r: fmt(r["max"], 3))]))
            body.append("\n### judged-day onsets of the primary rules and second forms (plan's minimums)\n")
            oj = O[(O["group"] == "judged") & O["measure"].isin(MEAS)]
            body.append(f"\n{len(oj)} onsets; by measure {oj['measure'].value_counts().to_dict()}\n")
            body.append(md(oj.head(400).to_dict("records"), [("measure", "measure"), ("node", "node"), ("day", "day"), ("UTC", "utc"), ("length s", "length_s"), ("peak", lambda r: fmt(r["peak"], 3)),
                                                             ("load", lambda r: "idle" if r["idle"] else fmt(r["level_pct"], 0)), ("repair", "in_repair"), ("transient", "transient"),
                                                             ("step", lambda r: f"{r['seg']}/{r['phase']} +{fmt(r['s_into_step'], 0)} s"), ("work", lambda r: fmt(r["work_first_interval"], 0))]))
            body.append("\n### trade-off: judged-day onsets per node-day against detection times\n")
            T = o["trade"]
            trows = []
            for m in MEAS:
                f = "ddelay" if m.startswith("D-") else "net"
                for c in GRID_C[m]:
                    for mm in GRID_M:
                        k = C[(C["measure"] == m) & (C["group"] == "judged") & (C["c"] == c) & (C["m"] == mm) & (~C["set_aside"])]
                        t = T[(T["measure"] == m) & (T["c"] == c) & (T["m"] == mm) & (T["fault"] == f)].sort_values("n")
                        trows.append({"measure": m, "c": c, "m": mm, "onsets": int(k["onsets"].sum()), "node_days": float(k["node_days"].sum()),
                                      "rate": float(k["onsets"].sum() / k["node_days"].sum()) if k["node_days"].sum() else None,
                                      "td": ", ".join(tds(r) for _, r in t.iterrows())})
            pd.DataFrame(trows).assign(archive=ar, arm=arm).to_csv(os.path.join(tdir, f"x21_tradeoff_{ar}_{arm}.csv"), index=False)
            body.append(md(trows, [("measure", "measure"), ("c", lambda r: fmt(r["c"], 2)), ("m", "m"), ("onsets", "onsets"), ("per node-day", lambda r: fmt(r["rate"], 3)), ("detection times of the class's episodes (s)", "td")]))
            body.append("\n### notes of the healthy run\n\n```\n" + json.dumps(o["healthy_run"].get("notes"), indent=0) + "\n```\n")
        body.append("\n### fault-day onsets outside any fault\n")
        do = o["day_onsets"]
        body.append(f"\n{len(do)} onsets on the fault day; inside a fault of any episode: {int(do['inside_fault_of'].notna().sum())}; outside: {int(do['inside_fault_of'].isna().sum())}\n")
        body.append(md(do[do["inside_fault_of"].isna()].head(200).to_dict("records"), [("node", "node"), ("measure", "measure"), ("UTC", "utc"), ("length s", "length_s"), ("peak", lambda r: fmt(r["peak"], 3)), ("in the window of", "in_episode_window_of")]))
        body.append("\n### expectations\n\n```\n" + json.dumps(clean(E), indent=1) + "\n```\n")
        if "refs" in o:
            body.append("\n### reference constants\n")
            body.append(md([r for r in refrows if r["archive"] == ar and r["arm"] == arm], [("constant", "constant"), ("value (ms)", lambda r: fmt(r["value"], 4)), ("n", "n"), ("p10", lambda r: fmt(r["p10"], 4)), ("p90", lambda r: fmt(r["p90"], 4)), ("reads", lambda r: fmt(r.get("reads"), 4)), ("writes", lambda r: fmt(r.get("writes"), 4))]))
        summary[key] = {"classes": cls, "expectations": E, "fault_run": o.get("fault_run"), "healthy_run": {k: v for k, v in (o.get("healthy_run") or {}).items() if k != "notes"}}
        del own
    wjson(os.path.join(tdir, "x21_summary.json"), summary)
    with open(os.path.join(basedir, "dry-report_body.md" if dry else "report_body.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(body) + "\n")
    for key, s in summary.items():
        print(key, {c: r["outcome"] for c, r in s["classes"].items()}, {e: v["held"] for e, v in s["expectations"].items()})
    if not args.no_figure:
        figure(basedir, dry)
    return 0


def figure(basedir, dry=False):
    """PLAN §7 item 5: three rows of four panels on the confirmatory archive."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as e:                                    # noqa: BLE001
        print("no figure: matplotlib is not in the venv:", e)
        return
    p = os.path.join(basedir, "confirm-dedicated", "dry-fault" if dry else "fault", "episode_series.csv")
    if not os.path.exists(p):
        print("no figure: the confirmatory fault stage has not run")
        return
    s = pd.read_csv(p)
    blue, ink, ink2, grid = "#257de0", "#191919", "#666666", "#e6e6e6"
    rows = [("ddelay", "D-S", "D-S: time per I/O ÷ commissioning", [(2.0, "level 2")], (0, 8)),
            ("net", "N-PA", "N-PA: peers' round trip, added (ms)", [(1.0, "injected 1 ms"), (0.4, "level 0.4 ms")], (-0.3, 1.8)),
            ("net", "N-L", "N-L: retransmitted share (%)", [(0.5, "injected 0.5%"), (0.2, "level 0.2%")], (0, 1.2))]
    fig, axes = plt.subplots(3, 4, figsize=(15, 9.2))
    for axr, (fault, m, ylab, lines, ylim) in zip(axes, rows):
        eps = sorted(s.loc[s["fault"] == fault, "n"].unique())
        for ax, n in zip(axr, eps):
            e = s[s["n"] == n].sort_values("rel_s")
            flen = float(e["fault_len_s"].iloc[0])
            e = e[(e["rel_s"] >= -300) & (e["rel_s"] <= flen + 600)]
            ax.axvspan(0, flen, color="#f2f2f2", zorder=0)
            for i, (yv, lab) in enumerate(lines):
                ax.axhline(yv, color=ink2, lw=1, ls=(0, (4, 3)) if i == len(lines) - 1 else (0, (1, 2)), zorder=1)
                ax.text(flen + 590, yv, lab, ha="right", va="bottom", fontsize=7.5, color=ink2)
            ax.plot(e["rel_s"].to_numpy(float) + 5.0, e[m].to_numpy(float), color=blue, lw=1.8, zorder=3)
            lv = e["level_pct"].dropna()
            ax.set_title(f"Episode {n}: {fault}, {int(lv.iloc[0]) if len(lv) else ''}% load, {e['node'].iloc[0]}", fontsize=9.5, color=ink, loc="left")
            for sp in ("top", "right"):
                ax.spines[sp].set_visible(False)
            for sp in ("left", "bottom"):
                ax.spines[sp].set_color(grid)
            ax.tick_params(colors=ink2, labelsize=8)
            ax.grid(axis="y", color=grid, lw=0.6)
            top = np.nanmax(e[m].to_numpy(float)) if np.isfinite(e[m].to_numpy(float)).any() else ylim[1]
            ax.set_ylim(ylim[0], max(ylim[1], 1.08 * top))
        axr[0].set_ylabel(ylab, fontsize=9, color=ink2)
    for ax in axes[-1]:
        ax.set_xlabel("seconds from fault_start (fault shaded)", fontsize=9, color=ink2)
    fig.suptitle("Slowed disk and slowed network read passively, per 10-s interval, confirmatory archive (EXPLORE-21)"
                 + (" — DRY RUN on a reference day, no fault" if dry else ""), fontsize=11, color=ink, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out = os.path.join(basedir, "dry-x21_slowdown.png") if dry else os.path.join(EXPL, "figs", "x21_slowdown.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.savefig(out, dpi=140)
    print("figure ->", out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("replicate", "fault", "healthy", "selftest-ref"):
        p = sub.add_parser(name)
        p.add_argument("--archive", choices=list(ARCHIVES), required=True)
        p.add_argument("--arm", required=True)
        p.add_argument("--out", required=True)
        if name == "fault":
            p.add_argument("--dry-shift-days", type=int, default=0,
                           help="crash test: move the episodes back this many days, onto a reference day")
    sub.add_parser("selftest")
    p = sub.add_parser("report")
    p.add_argument("--out", required=True)
    p.add_argument("--no-figure", action="store_true")
    p.add_argument("--dry", action="store_true", help="report the dry runs (reference days) into <out>/dry-tables")
    args = ap.parse_args()
    if args.cmd == "selftest":
        return cmd_selftest(args)
    if args.cmd == "report":
        return cmd_report(args)
    if args.arm not in ARCHIVES[args.archive]["arms"]:
        raise SystemExit(f"arm {args.arm} is not in the {args.archive} archive")
    if args.cmd == "replicate":
        return cmd_replicate(args)
    if args.cmd == "selftest-ref":                            # the healthy-day code on the reference days only (a crash test)
        return cmd_healthy(args, groups={"selftest": ARCHIVES[args.archive]["ref"]}, tag="selftest-ref")
    if args.cmd == "fault":
        return cmd_fault(args)
    return cmd_healthy(args)


if __name__ == "__main__":
    sys.exit(main() or 0)
