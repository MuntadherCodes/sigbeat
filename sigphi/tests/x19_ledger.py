#!/usr/bin/env python3
"""EXPLORE-19 (killtest/results/confirm/explore/PLAN-19-20.md, with the readings of its §12 and the author's note 1,
its §13): the capacity ledger on the 10-s interval tables. Exploratory, decides nothing. ktlib, the stage files, the configs and both archives are read
only; ktlib is called (ingest.load_intervals, stages._episode_windows, stages._slowed), never edited.

    P=killtest/.venv/bin/python; X=sigphi/tests/x19_ledger.py; O=sigphi/tests/out/explore-19
    $P $X selftest                                              # the rule and window code on made-up rows
    $P $X replicate --archive confirm  --arm dedicated --out $O # PLAN §7 item 2 (before the script is committed)
    $P $X fault     --archive confirm  --arm dedicated --out $O # the fault day: ledger matrix, detection, harm
    $P $X healthy   --archive confirm  --arm dedicated --out $O # the healthy days: levels, onsets, rates
    $P $X fault|healthy --archive killtest --arm dedicated|shared --out $O
    $P $X report    --out $O                                    # go-on rule, E1-E7, the committed tables, the figure

Measures (PLAN §3 as changed by §13), per 10-s interval; T = the eight d_cpu_* columns summed; K = dt * 2 * clk_tck,
the node's CPU time in ticks (§13 point 3):
  C-S = (d_cpu_user + d_cpu_nice + d_cpu_sys - d_proc_ut - d_proc_st) / K
  C-U = (d_cpu_user + d_cpu_nice - d_proc_ut) / K
  C-I = (K - d_cpu_idle - d_cpu_iowait - d_cpu_irq - d_cpu_softirq - d_cpu_steal - d_proc_ut - d_proc_st) / K   (§13 point 4)
  C-S/T, C-U/T = the first two as first written (divided by T); reported beside, they decide nothing
  M-A = mem_avail / 2^20 (MB, at the interval's end)
Beside, all over K: Cassandra's own share, user + nice + system, steal, irq + softirq, iowait, the collector; T / K and
the shortfall 1 - T / K (so C-I = C-S + shortfall).
A valid interval has ok true and every input finite (and K > 0). Rule R(c, m): at or beyond c in m consecutive valid
intervals (successive grid numbers g; a missing row ends a run). Primary: the CPU forms at 0.10, M-A at 500 MB, m = 2.
The go-on rule for CPU (§13 point 5): C-S, C-U, C-I in this order, the first form that meets all three conditions.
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
from ktlib.analysis import ingest as ING  # noqa: E402
from ktlib.analysis import stages as S  # noqa: E402

EXPL = os.path.join(KT, "results", "confirm", "explore")
ARCHIVES = {
    "confirm": {"work": os.path.join(KT, "results", "confirm", "work"), "config": os.path.join(KT, "config", "confirm.yaml"),
                "faults": os.path.join(KT, "results", "confirm", "faults", "faults.jsonl"),
                "train": [4, 5, 6], "judged": [7, 8, 9, 10], "other": [2, 3, 4, 5, 6], "fault_day": 11,
                "quiet_max": 3, "arms": ["dedicated"]},
    "killtest": {"work": os.path.join(KT, "results", "killtest", "work"), "config": os.path.join(KT, "config", "killtest.yaml"),
                 "faults": os.path.join(KT, "results", "killtest", "faults", "faults.jsonl"),
                 "train": [2, 3], "judged": [4, 5, 6, 7], "other": [2, 3], "fault_day": 8,
                 "quiet_max": 1, "arms": ["dedicated", "shared"]},
}
CPU = ["d_cpu_user", "d_cpu_nice", "d_cpu_sys", "d_cpu_idle", "d_cpu_iowait", "d_cpu_irq", "d_cpu_softirq", "d_cpu_steal"]
KEEP = ["node", "t0", "t1", "dt", "g", "ok", *CPU, "d_proc_ut", "d_proc_st", "d_self_ut", "d_self_st", "d_cg_usage_us",
        "d_cg_throttled_us", "mem_avail", "x_disk", "x_req", "clk_tck", "day", "seq", "seg", "phase", "level_pct", "idle",
        "in_repair", "transient", "step_start", "d_j_tbl_read_total_us", "d_j_tbl_read_count", "d_j_tbl_write_total_us",
        "d_j_tbl_write_count"]
JUDGED_CPU = ["C-S", "C-U", "C-I"]                         # the go-on rule's order (§13 point 5)
OVER_T = ["C-S/T", "C-U/T"]                                # as first written; beside, decide nothing (§13 point 3)
CPU_FORMS = JUDGED_CPU + OVER_T
MEAS = CPU_FORMS + ["M-A"]
SHARES = ["cass", "uns", "steal", "irqsoft", "iowait", "self", "TK", "shortfall"]
BESIDE = SHARES + ["throttled_us", "x_disk", "x_req"]
LEVEL_ONLY = ["TK", "cass", "uns"]                         # levels by load beside the forms; no rule
SIGN = {**{m: 1 for m in CPU_FORMS}, "M-A": -1}            # +1: at or above the level; -1: at or below
PRIMARY = {**{m: (0.10, 2) for m in CPU_FORMS}, "M-A": (500.0, 2)}
GRID_C = {**{m: [0.05, 0.10, 0.15, 0.20] for m in CPU_FORMS}, "M-A": [400.0, 500.0, 750.0, 1000.0]}
NEEDS = {"C-S": "today's signature is enough", "C-U": "the signature needs two more quantities",
         "C-I": "the signature needs the idle time"}
GRID_M = [1, 2, 3]
INJ = {"cpu": 0.25, "cpu_large": 0.50}
CLASS = {"cpu": "cpu", "cpu_large": "cpu", "mem": "memory", "disk": "disk", "net": "control", "ddelay": "control"}
RESOURCE = {"cpu": "CPU", "cpu_large": "CPU", "mem": "memory", "disk": "disk", "net": "none (control)", "ddelay": "none (control)"}
SPEED_S, SIZE_TOL, STEAL_MAX = 30.0, 0.15, 0.05


def utc(t):
    return "" if t is None or not np.isfinite(t) else dt.datetime.fromtimestamp(float(t), dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def jdefault(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, float) and not math.isfinite(o):
        return None
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def wjson(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(clean(obj), f, indent=1, default=jdefault)


# ---------------------------------------------------------------------------------------------- the measures
def add_measures(iv: pd.DataFrame) -> pd.DataFrame:
    """The ledger measures and the quantities reported beside them, on a node's interval table (PLAN §3)."""
    iv = iv.copy()
    c = {k: pd.to_numeric(iv[k], errors="coerce").to_numpy(float) for k in CPU}
    T = sum(c.values())
    put = pd.to_numeric(iv["d_proc_ut"], errors="coerce").to_numpy(float)
    pst = pd.to_numeric(iv["d_proc_st"], errors="coerce").to_numpy(float)
    sut = pd.to_numeric(iv["d_self_ut"], errors="coerce").to_numpy(float)
    sst = pd.to_numeric(iv["d_self_st"], errors="coerce").to_numpy(float)
    ok = iv["ok"].astype(bool).to_numpy()
    K = (pd.to_numeric(iv["dt"], errors="coerce").to_numpy(float) * 2.0
         * pd.to_numeric(iv["clk_tck"], errors="coerce").to_numpy(float))
    with np.errstate(divide="ignore", invalid="ignore"):
        Tp = np.where(T > 0, T, np.nan)
        Kp = np.where(K > 0, K, np.nan)
        iv["T"], iv["K"] = T, K
        iv["C-S"] = (c["d_cpu_user"] + c["d_cpu_nice"] + c["d_cpu_sys"] - put - pst) / Kp
        iv["C-U"] = (c["d_cpu_user"] + c["d_cpu_nice"] - put) / Kp
        iv["C-I"] = (K - c["d_cpu_idle"] - c["d_cpu_iowait"] - c["d_cpu_irq"] - c["d_cpu_softirq"] - c["d_cpu_steal"] - put - pst) / Kp
        iv["C-S/T"] = (c["d_cpu_user"] + c["d_cpu_nice"] + c["d_cpu_sys"] - put - pst) / Tp
        iv["C-U/T"] = (c["d_cpu_user"] + c["d_cpu_nice"] - put) / Tp
        iv["M-A"] = pd.to_numeric(iv["mem_avail"], errors="coerce").to_numpy(float) / 2.0 ** 20
        iv["cass"] = (put + pst) / Kp
        iv["uns"] = (c["d_cpu_user"] + c["d_cpu_nice"] + c["d_cpu_sys"]) / Kp
        iv["steal"] = c["d_cpu_steal"] / Kp
        iv["irqsoft"] = (c["d_cpu_irq"] + c["d_cpu_softirq"]) / Kp
        iv["iowait"] = c["d_cpu_iowait"] / Kp
        iv["self"] = (sut + sst) / Kp
        iv["TK"] = T / Kp
        iv["shortfall"] = 1.0 - T / Kp
    iv["throttled_us"] = pd.to_numeric(iv["d_cg_throttled_us"], errors="coerce")
    for m in MEAS + LEVEL_ONLY:                              # valid: ok and every input finite
        iv[f"v_{m}"] = ok & np.isfinite(iv[m].to_numpy(float))
    return iv


def load_node(work: str, node: str, days=None) -> pd.DataFrame:
    iv = ING.load_intervals(work, node)
    iv = iv[[k for k in KEEP if k in iv.columns]]
    if days is not None:
        iv = iv[iv["day"].isin(days)]
    iv = iv.sort_values("t0").drop_duplicates(subset="g", keep="last").reset_index(drop=True)
    return add_measures(iv)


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

    def value(self, m):
        return self._lay(np.where(self.iv[f"v_{m}"].to_numpy(bool), self.iv[m].to_numpy(float), np.nan))

    def valid(self, m):
        a = np.zeros(self.n, bool)
        a[self.pos] = self.iv[f"v_{m}"].to_numpy(bool)
        return a

    def flag(self, m, c):
        v = self.value(m)
        with np.errstate(invalid="ignore"):
            return np.isfinite(v) & ((v >= c) if SIGN[m] > 0 else (v <= c))


def runs_of(flag: np.ndarray):
    """(start, end) of every run of true, end exclusive."""
    if not flag.any():
        return []
    d = np.diff(np.concatenate(([0], flag.astype(np.int8), [0])))
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def onsets(G: Grid, m: str, c: float, mm: int):
    """One onset per run of at least mm intervals: the completion of the run (its mm-th interval)."""
    v = G.value(m)
    out = []
    for a, b in runs_of(G.flag(m, c)):
        if b - a >= mm:
            k = a + mm - 1
            seg = v[a:b]
            out.append({"k": int(k), "a": int(a), "b": int(b), "day": int(G.day[k]), "t_onset": float(G.t1[k]),
                        "t_start": float(G.t0[a]), "length_s": int(10 * (b - a)),
                        "peak": float(seg.max() if SIGN[m] > 0 else seg.min())})
    return out


def detect(G: Grid, m: str, c: float, mm: int, fs: float, fe: float) -> dict:
    """Detection time of an episode (PLAN §4, reading §12 point 3). The run is counted as a live rule counts it;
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


def inwin(t0: np.ndarray, w) -> np.ndarray:
    return S._in(t0, w)


def episode_rows(iv: pd.DataFrame, ep: dict, W: dict, arch: str, arm: str) -> tuple[list, dict]:
    """Ledger-matrix rows of one episode: one per measure (ledger and beside)."""
    t0, t1 = iv["t0"].to_numpy(float), iv["t1"].to_numpy(float)
    rows, per = [], {}
    for m in MEAS + BESIDE:
        x = iv[m].to_numpy(float)
        v = iv[f"v_{m}"].to_numpy(bool) if m in MEAS else (iv["ok"].astype(bool).to_numpy() & np.isfinite(x))

        def mean(w):
            k = inwin(t0, w) & v
            return (float(x[k].mean()) if k.any() else float("nan")), int(k.sum())
        base, nb = mean(W["base"])
        shift, ns = mean(W["shift"])
        whole, nw = mean(W["fault"])
        rec, nr = mean(W["recovery"])
        on = np.flatnonzero((t0 <= W["fs"]) & (W["fs"] < t1))
        onset = float(x[on[0]]) if len(on) and v[on[0]] else float("nan")
        ff = np.flatnonzero((t0 >= W["fs"]) & v)
        first_full = float(x[ff[0]]) if len(ff) else float("nan")
        ff_t0 = float(t0[ff[0]] - W["fs"]) if len(ff) else float("nan")
        af = np.flatnonzero((t0 >= W["fe"]) & v)
        after = float(x[af[0]]) if len(af) else float("nan")
        r = {"archive": arch, "arm": arm, "n": ep["n"], "fault": ep["fault"], "level_pct": ep["level_pct"], "node": ep["node"],
             "measure": m, "baseline": base, "onset_interval": onset, "first_full": first_full,
             "first_full_rise": first_full - base, "first_full_t0_after_s": ff_t0, "mean_min2_5": shift,
             "rise": shift - base, "whole_fault": whole, "first_after_end": after, "recovery": rec,
             "n_base": nb, "n_min2_5": ns, "n_fault": nw, "n_recovery": nr,
             "onset_frac_in_fault": float((t1[on[0]] - W["fs"]) / (t1[on[0]] - t0[on[0]])) if len(on) else float("nan")}
        rows.append(r)
        per[m] = r
    return rows, per


def harm(a: dict, cfg: dict, arm: str, ep: dict, W: dict, iv_day: pd.DataFrame) -> dict:
    """PLAN §4: local reads by stages._slowed unchanged; local writes by the same function on a copy whose read
    columns hold the write columns (§12 point 10); the change in x_req."""
    e = dict(ep, arm=arm)
    rd = S._slowed(a["work"], cfg, e, W["ktlib"], a["fault_day"], {ep["node"]: iv_day})
    wr_iv = iv_day.copy()
    wr_iv["d_j_tbl_read_total_us"] = wr_iv["d_j_tbl_write_total_us"]
    wr_iv["d_j_tbl_read_count"] = wr_iv["d_j_tbl_write_count"]
    wr = S._slowed(a["work"], cfg, e, W["ktlib"], a["fault_day"], {ep["node"]: wr_iv})
    return {"read": rd, "write": wr}


def cmd_fault(args):
    a = ARCHIVES[args.archive]
    cfg = KC.load(a["config"])
    nodes = cfg["arms"][args.arm]["nodes"]
    dry = int(getattr(args, "dry_shift_days", 0) or 0)
    out = os.path.join(args.out, f"{args.archive}-{args.arm}", "dry-fault" if dry else "fault")
    os.makedirs(out, exist_ok=True)
    eps = read_episodes(a, args.arm)
    days = [a["fault_day"]]
    if dry:        # a crash test before the script is committed: the episodes' times moved back onto a training day
        assert a["fault_day"] - dry in a["train"], "the dry run must land on a training day"
        eps = [dict(e, **{k: e[k] - 86400.0 * dry for k in ("baseline_start", "fault_start", "fault_end", "recovery_end")}) for e in eps]
        days = [a["fault_day"] - dry]
    frozen = {(e["arm"], e["n"]): e for e in json.load(open(os.path.join(a["work"], "stages", "faults.json")))["episodes"]}
    data = {n: load_node(a["work"], n, days) for n in nodes}
    grids = {n: Grid(data[n]) for n in nodes}
    matrix, det, trade, dose, naming, series = [], [], [], [], [], []
    for ep in eps:
        node, iv, G = ep["node"], data[ep["node"]], grids[ep["node"]]
        W = windows(ep, cfg)
        rows, per = episode_rows(iv, ep, W, args.archive, args.arm)
        matrix += rows
        key = {"archive": args.archive, "arm": args.arm, "n": ep["n"], "fault": ep["fault"], "level_pct": ep["level_pct"], "node": node}
        fz = frozen.get((args.arm, ep["n"]), {})
        td = fz.get("td") or {}
        judged_td = {f: (v.get("td_s") or [None]) for f, v in (fz.get("fields") or {}).items()}
        fired, fired_t = [], []
        for m in MEAS:
            c, mm = PRIMARY[m]
            d = detect(G, m, c, mm, W["fs"], W["fe"])
            d1 = detect(G, m, c, 1, W["fs"], W["fe"])
            det.append({**key, "measure": m, "c": c, "m": mm, **d, "first_interval_at_level_s": d1["td_restart_s"],
                        "frozen_judged_s": td.get("judged_s"), "frozen_any_s": td.get("any_s"),
                        "frozen_any_field": td.get("any_field"), "frozen_fields_td_s": json.dumps(judged_td)})
            if d["td_s"] is not None or d["alarm_at_onset"]:
                (fired_t if m in OVER_T else fired).append(m + (" (at onset)" if d["alarm_at_onset"] else ""))
            for cc in GRID_C[m]:
                for m2 in GRID_M:
                    g = detect(G, m, cc, m2, W["fs"], W["fe"])
                    trade.append({**key, "measure": m, "c": cc, "m": m2, **g})
        naming.append({**key, "injected_resource": RESOURCE[ep["fault"]], "primary_rules_fired": ", ".join(fired) or "none",
                       "over_T_forms_fired": ", ".join(fired_t) or "none"})
        h = harm(a, cfg, args.arm, ep, W, iv)
        xr = per["x_req"]
        dose.append({**key, "injected_share": INJ.get(ep["fault"]),
                     "vcpu_taken_CS": 2 * per["C-S"]["rise"], "vcpu_taken_CU": 2 * per["C-U"]["rise"],
                     "vcpu_taken_CI": 2 * per["C-I"]["rise"],
                     "shortfall_base": per["shortfall"]["baseline"], "shortfall_first_full": per["shortfall"]["first_full"],
                     "shortfall_min2_5": per["shortfall"]["mean_min2_5"],
                     "mb_taken": per["M-A"]["baseline"] - per["M-A"]["mean_min2_5"],
                     "ma_baseline_mb": per["M-A"]["baseline"], "ma_min2_5_mb": per["M-A"]["mean_min2_5"],
                     "steal_fault": per["steal"]["whole_fault"], "steal_base": per["steal"]["baseline"],
                     "cass_rise": per["cass"]["rise"], "cass_base": per["cass"]["baseline"],
                     "read": h["read"], "write": h["write"],
                     "x_req_base": xr["baseline"], "x_req_min2_5": xr["mean_min2_5"], "x_req_change": xr["rise"],
                     "x_req_change_pct": 100 * xr["rise"] / xr["baseline"] if xr["baseline"] else None,
                     "frozen_slowed": (fz.get("slowed") or {}).get("slowed")})
        t0 = iv["t0"].to_numpy(float)
        k = (t0 >= W["fs"] - 330) & (t0 <= W["fe"] + 630)
        s = iv.loc[k, ["t0", "t1", "g", "ok", *MEAS, *BESIDE, "level_pct"]].copy()
        s.insert(0, "n", ep["n"]); s.insert(1, "node", node); s.insert(2, "fault", ep["fault"])
        s["rel_s"] = s["t0"] - W["fs"]
        s["fault_len_s"] = W["fe"] - W["fs"]
        series.append(s)
    # every onset of a primary rule on the fault day, on any node (§12 point 14)
    day_onsets = []
    for n in nodes:
        for m in MEAS:
            c, mm = PRIMARY[m]
            for o in onsets(grids[n], m, c, mm):
                inside = [e["n"] for e in eps if e["node"] == n and e["fault_start"] < o["t_onset"] <= e["fault_end"]]
                near = [e["n"] for e in eps if e["node"] == n and e["fault_start"] - 30 < o["t_start"] and o["t_onset"] <= e["recovery_end"]]
                day_onsets.append({"archive": args.archive, "arm": args.arm, "node": n, "measure": m, "utc": utc(o["t_onset"]),
                                   "run_start_utc": utc(o["t_start"]), "length_s": o["length_s"], "peak": o["peak"],
                                   "inside_fault_of_episode": inside[0] if inside else None,
                                   "in_episode_window": near[0] if near else None})
    pd.DataFrame(matrix).to_csv(os.path.join(out, "ledger_matrix.csv"), index=False)
    pd.DataFrame(det).to_csv(os.path.join(out, "detection.csv"), index=False)
    pd.DataFrame(trade).to_csv(os.path.join(out, "tradeoff_detection.csv"), index=False)
    pd.DataFrame(naming).to_csv(os.path.join(out, "naming.csv"), index=False)
    pd.DataFrame(day_onsets).to_csv(os.path.join(out, "fault_day_onsets.csv"), index=False)
    pd.concat(series).to_csv(os.path.join(out, "episode_series.csv"), index=False)
    wjson(os.path.join(out, "dose_harm.json"), dose)
    wjson(os.path.join(out, "run.json"), {"archive": args.archive, "arm": args.arm, "episodes": len(eps),
                                           "rows_fault_day": {n: int(len(data[n])) for n in nodes}, **usage()})
    print(f"fault {args.archive}/{args.arm}: {len(eps)} episodes -> {out}")


# ---------------------------------------------------------------------------------------------- healthy days
def cmd_healthy(args, days_override=None, tag="healthy"):
    a = ARCHIVES[args.archive]
    cfg = KC.load(a["config"])
    nodes = cfg["arms"][args.arm]["nodes"]
    groups = {"judged": a["judged"], "other": a["other"]} if days_override is None else {"selftest": days_override}
    alld = sorted(set(sum(groups.values(), [])))
    out = os.path.join(args.out, f"{args.archive}-{args.arm}", tag)
    os.makedirs(out, exist_ok=True)
    counts, levels, olist, share = [], [], [], []
    for n in nodes:
        iv = load_node(a["work"], n, alld)
        G = Grid(iv)
        for m in MEAS + LEVEL_ONLY:
            valid, val = G.valid(m), G.value(m)
            for gname, gd in (groups.items() if m in MEAS else ()):
                dmask = np.isin(G.day, gd)
                expo = int((valid & dmask).sum())
                for c in GRID_C[m]:
                    f = G.flag(m, c)
                    share.append({"archive": args.archive, "arm": args.arm, "group": gname, "node": n, "measure": m, "c": c,
                                  "valid": expo, "at_or_beyond": int((f & dmask).sum())})
                    for mm in GRID_M:
                        os_ = [o for o in onsets(G, m, c, mm) if o["day"] in gd]
                        counts.append({"archive": args.archive, "arm": args.arm, "group": gname, "node": n, "measure": m, "c": c,
                                       "m": mm, "onsets": len(os_), "valid": expo, "node_days": expo / 8640.0,
                                       "by_day": json.dumps({str(d): sum(1 for o in os_ if o["day"] == d) for d in gd})})
                        if (c, mm) == PRIMARY[m]:
                            for o in os_:
                                r = iv.iloc[int(G.row[o["k"]])]
                                olist.append({"archive": args.archive, "arm": args.arm, "group": gname, "node": n, "measure": m,
                                              "day": o["day"], "utc": utc(o["t_onset"]), "run_start_utc": utc(o["t_start"]),
                                              "length_s": o["length_s"], "peak": o["peak"],
                                              "level_pct": r["level_pct"], "idle": bool(r["idle"]),
                                              "in_repair": bool(r["in_repair"]), "transient": bool(r["transient"]),
                                              "seg": r["seg"], "phase": r["phase"], "seq": r["seq"],
                                              "step_start_utc": utc(r["step_start"])})
            # levels by node and load level; the idle steps on their own row
            x = iv[m].to_numpy(float)
            v = iv[f"v_{m}"].to_numpy(bool)
            idle = iv["idle"].astype(bool).to_numpy()
            lv = iv["level_pct"].to_numpy(float)
            dd = iv["day"].to_numpy(float)
            for gname, gd in groups.items():
                dm = np.isin(dd, gd) & v
                cells = [("idle", dm & idle)] + [(f"{int(L)}", dm & ~idle & (lv == L)) for L in sorted(set(lv[dm & ~idle & np.isfinite(lv)]))]
                cells += [("no level", dm & ~idle & ~np.isfinite(lv)), ("all", dm)]
                for name, k in cells:
                    if not k.any():
                        continue
                    q = x[k]
                    levels.append({"archive": args.archive, "arm": args.arm, "group": gname, "node": n, "measure": m,
                                   "level": name, "n": int(k.sum()), "median": float(np.median(q)),
                                   "p01": float(np.percentile(q, 1)), "p99": float(np.percentile(q, 99)),
                                   "p0_1": float(np.percentile(q, 0.1)), "p99_9": float(np.percentile(q, 99.9)),
                                   "min": float(q.min()), "max": float(q.max()), "mean": float(q.mean())})
        del iv, G
    pd.DataFrame(counts).to_csv(os.path.join(out, "onset_counts.csv"), index=False)
    pd.DataFrame(levels).to_csv(os.path.join(out, "levels.csv"), index=False)
    pd.DataFrame(share).to_csv(os.path.join(out, "share_beyond.csv"), index=False)
    pd.DataFrame(olist, columns=["archive", "arm", "group", "node", "measure", "day", "utc", "run_start_utc", "length_s", "peak",
                                 "level_pct", "idle", "in_repair", "transient", "seg", "phase", "seq", "step_start_utc"]
                 ).to_csv(os.path.join(out, "onsets.csv"), index=False)
    wjson(os.path.join(out, "run.json"), {"archive": args.archive, "arm": args.arm, "groups": groups, **usage()})
    print(f"{tag} {args.archive}/{args.arm}: days {alld} -> {out}")


# ---------------------------------------------------------------------------------------------- replication
def cmd_replicate(args):
    """PLAN §7 item 2. Reads the training days and, for the two ktlib checks, the fault day's episodes; computes no
    ledger measure on a judged day or a fault day."""
    a = ARCHIVES[args.archive]
    cfg = KC.load(a["config"])
    nodes = cfg["arms"][args.arm]["nodes"]
    res = {"archive": args.archive, "arm": args.arm, "checks": {}}
    # (1) the episodes equal those of work/stages/faults.json
    eps = read_episodes(a, args.arm)
    fz = [e for e in json.load(open(os.path.join(a["work"], "stages", "faults.json")))["episodes"] if e["arm"] == args.arm]
    mine = [(e["n"], e["fault"], e["level_pct"], e["node"]) for e in eps]
    theirs = sorted((e["n"], e["fault"], e["level_pct"], e["node"]) for e in fz)
    res["checks"]["episodes"] = {"ok": mine == theirs, "n_log": len(mine), "n_stage": len(theirs)}
    # (2) stages._slowed reproduces the recorded "slowed" records (the confirmatory archive's ddelay and mem)
    rec = {e["n"]: e["slowed"] for e in fz if "slowed" in e}
    sl = {"ok": True, "episodes": {}}
    if rec:
        cache = {}
        for ep in eps:
            if ep["n"] not in rec:
                continue
            if ep["node"] not in cache:
                iv = ING.load_intervals(a["work"], ep["node"])
                cache[ep["node"]] = iv[iv["day"] == a["fault_day"]]
            r = S._slowed(a["work"], cfg, dict(ep, arm=args.arm), S._episode_windows(ep, cfg), a["fault_day"], cache)
            same = r.get("slowed") == rec[ep["n"]].get("slowed") and all(
                abs(float(r[k]) - float(rec[ep["n"]][k])) <= 1e-9 * max(1.0, abs(float(rec[ep["n"]][k])))
                for k in ("base_ms", "fault_ms", "pct", "pct_lo", "pct_hi"))
            sl["episodes"][ep["n"]] = {"fault": ep["fault"], "slowed": r.get("slowed"), "recorded": rec[ep["n"]].get("slowed"),
                                       "pct": r.get("pct"), "recorded_pct": rec[ep["n"]].get("pct"), "identical": bool(same)}
            sl["ok"] = sl["ok"] and bool(same)
    else:
        sl["note"] = "this archive's faults.json holds no slowed record"
    res["checks"]["slowed"] = sl
    # (3) the CPU-time basis on the training days, as §13 point 6 has it:
    #     - condition: (d_proc_ut + d_proc_st) / clk_tck agrees with d_cg_usage_us / 1e6 within 2% per node-day (§7 item 2);
    #     - condition (new): on the idle steps the median of T / K lies in 0.98-1.02 on every node; a failure on the
    #       confirmatory archive stops, on the kill-test archive it is reported; no idle step in the arm: not applied;
    #     - finding (withdrawn as a condition): T / K per node-day and by node and load level, with Cassandra's own
    #       share beside the user + nice + system share.
    basis = {"ok": True, "node_days": [], "per_interval": {}, "idle": {}, "by_level": [], "idle_ok": True, "idle_applied": False}
    for n in nodes:
        iv = load_node(a["work"], n, a["train"])
        ok = iv["ok"].astype(bool).to_numpy() & np.isfinite(iv["TK"].to_numpy(float))
        T, den, ratio = iv["T"].to_numpy(float), iv["K"].to_numpy(float), iv["TK"].to_numpy(float)
        own = (iv["d_proc_ut"].to_numpy(float) + iv["d_proc_st"].to_numpy(float)) / iv["clk_tck"].to_numpy(float)
        cg = iv["d_cg_usage_us"].to_numpy(float) / 1e6
        r_ok = ratio[ok]
        outside = (r_ok < 0.98) | (r_ok > 1.02)
        basis["per_interval"][n] = {"valid": int(ok.sum()), "outside": int(outside.sum()), "min": float(r_ok.min()),
                                    "max": float(r_ok.max()), "median": float(np.median(r_ok)),
                                    "worst": [{"utc": utc(t), "ratio": float(r), "dt": float(d)} for t, r, d in sorted(
                                        zip(iv["t0"].to_numpy(float)[ok][outside], r_ok[outside], iv["dt"].to_numpy(float)[ok][outside]),
                                        key=lambda z: -abs(z[1] - 1))[:5]]}
        for d in a["train"]:
            k = ok & (iv["day"].to_numpy(float) == d)
            k2 = k & np.isfinite(own) & np.isfinite(cg)
            rs = float(T[k].sum() / den[k].sum())
            rc = float(own[k2].sum() / cg[k2].sum())
            good = abs(rc - 1) <= 0.02
            basis["node_days"].append({"node": n, "day": d, "valid": int(k.sum()), "T_over_K": rs,
                                       "proc_ticks_over_cgroup": rc, "ok": bool(good)})
            basis["ok"] = basis["ok"] and good
        idle = iv["idle"].astype(bool).to_numpy()
        lv = iv["level_pct"].to_numpy(float)
        cells = [("idle", ok & idle)] + [(f"{int(L)}", ok & ~idle & (lv == L)) for L in sorted(set(lv[ok & ~idle & np.isfinite(lv)]))]
        for name, k in cells:
            if k.any():
                basis["by_level"].append({"node": n, "level": name, "n": int(k.sum()), "TK_median": float(np.median(ratio[k])),
                                          "TK_p01": float(np.percentile(ratio[k], 1)), "TK_p99": float(np.percentile(ratio[k], 99)),
                                          "cass_median": float(np.median(iv["cass"].to_numpy(float)[k])),
                                          "uns_median": float(np.median(iv["uns"].to_numpy(float)[k])),
                                          "shortfall_median": float(np.median(1.0 - ratio[k]))})
        ki = ok & idle
        if ki.any():
            med = float(np.median(ratio[ki]))
            basis["idle"][n] = {"n": int(ki.sum()), "median": med, "ok": bool(0.98 <= med <= 1.02)}
            basis["idle_applied"] = True
            basis["idle_ok"] = basis["idle_ok"] and basis["idle"][n]["ok"]
        else:
            basis["idle"][n] = {"n": 0, "median": None, "ok": None}
    if not basis["idle_applied"]:
        basis["idle_note"] = "the training days of this arm have no idle step: the lowest load level is reported, the check not applied"
    res["checks"]["cpu_basis"] = basis
    stop_idle = args.archive == "confirm" and not basis["idle_ok"]
    res["ok"] = bool(res["checks"]["episodes"]["ok"] and sl["ok"] and basis["ok"] and not stop_idle)
    res["idle_check"] = ("not applied" if not basis["idle_applied"] else ("passed" if basis["idle_ok"] else
                         ("failed: stop" if stop_idle else "failed: reported, this archive does not decide")))
    res.update(usage())
    wjson(os.path.join(args.out, f"replication-{args.archive}-{args.arm}.json"), res)
    print(json.dumps(clean({k: (v if k != "checks" else {c: x["ok"] for c, x in v.items()}) for k, v in res.items()}), default=jdefault))
    print("slowed:", json.dumps(clean(sl["episodes"]) if rec else sl.get("note")))
    for r in basis["node_days"]:
        print(f"  {r['node']} day {r['day']}: T/K {r['T_over_K']:.5f} (finding)  proc/cgroup {r['proc_ticks_over_cgroup']:.5f}  valid {r['valid']}")
    for n, q in basis["idle"].items():
        print(f"  {n}: idle steps n {q['n']} median T/K {q['median'] if q['median'] is None else round(q['median'], 5)} -> {q['ok']}")
    for r in basis["by_level"]:
        print(f"  {r['node']} level {r['level']:>4}: n {r['n']:6d}  T/K {r['TK_median']:.4f}  own {r['cass_median']:.4f}  user+nice+sys {r['uns_median']:.4f}")
    print("idle check:", res["idle_check"])
    print("REPLICATION", "PASSED" if res["ok"] else "FAILED")
    return 0 if res["ok"] else 1


# ---------------------------------------------------------------------------------------------- self-test
def cmd_selftest(args):
    """The window and rule code on made-up rows with known answers. Reads no archive."""
    n = 200
    g = np.arange(1000, 1000 + n)
    t0 = g * 10.0 + 3.0
    iv = pd.DataFrame({"g": g, "t0": t0, "t1": t0 + 10.0, "day": 5.0})
    x = np.zeros(n)
    fs, fe = t0[50] + 4.0, t0[140] + 4.0                     # the fault starts 4 s into interval 50
    x[50] = 0.15; x[51:140] = 0.25; x[140] = 0.1; x[20] = 0.3
    iv["C-S"], iv["v_C-S"] = x, True
    iv.loc[60, "v_C-S"] = False                               # an invalid interval ends a run
    iv = iv.drop(index=70).reset_index(drop=True)             # a missing row ends a run
    G = Grid(iv)
    d = detect(G, "C-S", 0.10, 2, fs, fe)
    assert abs(d["td_s"] - 16.0) < 1e-9 and not d["alarm_at_onset"] and not d["uses_baseline"], d
    assert abs(detect(G, "C-S", 0.20, 2, fs, fe)["td_s"] - 26.0) < 1e-9
    assert abs(detect(G, "C-S", 0.10, 1, fs, fe)["td_s"] - 6.0) < 1e-9
    assert detect(G, "C-S", 0.40, 2, fs, fe)["td_s"] is None
    os_ = onsets(G, "C-S", 0.10, 2)
    assert [(o["a"], o["b"]) for o in os_] == [(50, 60), (61, 70), (71, 141)], os_
    assert len(onsets(G, "C-S", 0.10, 1)) == 4
    y = x.copy(); y[49] = 0.2
    iv2 = pd.DataFrame({"g": g, "t0": t0, "t1": t0 + 10.0, "day": 5.0, "C-S": y, "v_C-S": True})
    d2 = detect(Grid(iv2), "C-S", 0.10, 2, fs, fe)
    assert abs(d2["td_s"] - 6.0) < 1e-9 and d2["uses_baseline"] and abs(d2["td_restart_s"] - 16.0) < 1e-9, d2
    y[48] = 0.2
    iv3 = iv2.assign(**{"C-S": y})
    d3 = detect(Grid(iv3), "C-S", 0.10, 2, fs, fe)
    assert d3["alarm_at_onset"] and d3["td_s"] is None, d3
    z = np.full(n, 3000.0); z[51:140] = 300.0
    iv4 = pd.DataFrame({"g": g, "t0": t0, "t1": t0 + 10.0, "day": 5.0, "M-A": z, "v_M-A": True})
    assert abs(detect(Grid(iv4), "M-A", 500.0, 2, fs, fe)["td_s"] - 26.0) < 1e-9
    w = (t0[20], t0[50] + 4.0)
    assert int(inwin(t0, w).sum()) == 30                      # intervals wholly inside, as stages._in
    # the measures with the divisor K (§13 points 3 and 4) on one made-up row: K = 10 s x 2 x 100 = 2000 ticks
    row = {"d_cpu_user": 600, "d_cpu_nice": 0, "d_cpu_sys": 200, "d_cpu_idle": 1000, "d_cpu_iowait": 20, "d_cpu_irq": 5,
           "d_cpu_softirq": 15, "d_cpu_steal": 10, "d_proc_ut": 500, "d_proc_st": 150, "d_self_ut": 2, "d_self_st": 2,
           "d_cg_throttled_us": 0, "mem_avail": 1024 * 2 ** 20, "dt": 10.0, "clk_tck": 100, "ok": True}
    q = add_measures(pd.DataFrame([row, dict(row, ok=False), dict(row, dt=float("nan"))]))
    r = q.iloc[0]
    want = {"C-S": 0.075, "C-U": 0.05, "C-I": 0.15, "C-S/T": 150 / 1850, "C-U/T": 100 / 1850, "M-A": 1024.0, "cass": 0.325,
            "uns": 0.4, "steal": 0.005, "irqsoft": 0.01, "iowait": 0.01, "self": 0.002, "TK": 0.925, "shortfall": 0.075}
    for k_, v_ in want.items():
        assert abs(r[k_] - v_) < 1e-12, (k_, r[k_], v_)
    assert abs(r["C-I"] - r["C-S"] - r["shortfall"]) < 1e-12   # C-I = C-S + the shortfall
    assert all(bool(r[f"v_{m}"]) for m in MEAS) and not any(bool(q.iloc[1][f"v_{m}"]) for m in MEAS)
    assert not any(bool(q.iloc[2][f"v_{m}"]) for m in JUDGED_CPU) and bool(q.iloc[2]["v_C-S/T"])
    print("selftest: ok")
    return 0


# ---------------------------------------------------------------------------------------------- report
def fmt(x, nd=3):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "–"
    if isinstance(x, (bool, np.bool_)):
        return "yes" if x else "no"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def md(rows, cols):
    out = ["| " + " | ".join(c for c, _ in cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for r in rows:
        out.append("| " + " | ".join(f(r) if callable(f) else fmt(r.get(f)) for _, f in cols) + " |")
    return "\n".join(out)


def nn(x):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) else x


def load_out(base, archive, arm, ftag="fault", htag="healthy"):
    d = os.path.join(base, f"{archive}-{arm}")
    o = {}
    f = os.path.join(d, ftag)
    if os.path.exists(os.path.join(f, "ledger_matrix.csv")):
        o["matrix"] = pd.read_csv(os.path.join(f, "ledger_matrix.csv"))
        o["det"] = pd.read_csv(os.path.join(f, "detection.csv"))
        o["trade"] = pd.read_csv(os.path.join(f, "tradeoff_detection.csv"))
        o["naming"] = pd.read_csv(os.path.join(f, "naming.csv"))
        o["day_onsets"] = pd.read_csv(os.path.join(f, "fault_day_onsets.csv"))
        o["dose"] = json.load(open(os.path.join(f, "dose_harm.json")))
    h = os.path.join(d, htag)
    if os.path.exists(os.path.join(h, "onset_counts.csv")):
        o["counts"] = pd.read_csv(os.path.join(h, "onset_counts.csv"))
        o["levels"] = pd.read_csv(os.path.join(h, "levels.csv"))
        o["onsets"] = pd.read_csv(os.path.join(h, "onsets.csv"))
        o["share"] = pd.read_csv(os.path.join(h, "share_beyond.csv"))
    return o


def tdv(x):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) or pd.isna(x) else float(x)


def conditions(o: dict, archive: str, arm: str) -> dict:
    """The three conditions of PLAN §5 for every CPU form (class CPU; C-S/T and C-U/T beside, deciding nothing) and
    for M-A (memory, a first reading)."""
    a = ARCHIVES[archive]
    res = {}
    M, D = o["matrix"], o["det"]
    dose = {d["n"]: d for d in o["dose"]}
    for m in MEAS:
        faults = ["cpu", "cpu_large"] if m != "M-A" else ["mem"]
        eps = []
        for _, r in M[(M["measure"] == m) & M["fault"].isin(faults)].iterrows():
            d = D[(D["measure"] == m) & (D["n"] == r["n"])].iloc[0]
            td = tdv(d["td_s"])
            e = {"n": int(r["n"]), "fault": r["fault"], "level_pct": int(r["level_pct"]), "node": r["node"],
                 "baseline": r["baseline"], "first_full": r["first_full"], "first_full_rise": r["first_full_rise"],
                 "mean_min2_5": r["mean_min2_5"], "rise": r["rise"], "td_s": td, "alarm_at_onset": bool(d["alarm_at_onset"]),
                 "uses_baseline": bool(d["uses_baseline"]), "td_restart_s": tdv(d["td_restart_s"]),
                 "steal_fault": dose[int(r["n"])]["steal_fault"]}
            e["speed_ok"] = td is not None and td <= SPEED_S
            if m == "M-A":
                e["size_ok"] = bool(r["mean_min2_5"] <= PRIMARY[m][0])
                e["size_read"] = True
            else:
                inj = INJ[r["fault"]]
                e["injected"] = inj
                e["size_ok"] = bool(inj * (1 - SIZE_TOL) <= r["rise"] <= inj * (1 + SIZE_TOL))
                e["size_e1"] = bool(abs(r["rise"] - inj) <= 0.02)
                e["size_read"] = not (arm == "shared" and not (nn(e["steal_fault"]) is not None and e["steal_fault"] < STEAL_MAX))
            eps.append(e)
        c = {"episodes": eps, "speed": all(e["speed_ok"] for e in eps),
             "size": all(e["size_ok"] for e in eps if e["size_read"]),
             "size_n_read": sum(1 for e in eps if e["size_read"])}
        if "counts" in o:
            C = o["counts"]
            k = C[(C["measure"] == m) & (C["group"] == "judged") & (C["c"] == PRIMARY[m][0]) & (C["m"] == PRIMARY[m][1])]
            c["onsets"] = int(k["onsets"].sum())
            c["node_days"] = float(k["node_days"].sum())
            c["rate"] = c["onsets"] / c["node_days"] if c["node_days"] else None
            c["quiet"] = c["onsets"] <= a["quiet_max"]
            c["quiet_max"] = a["quiet_max"]
            c["met"] = bool(c["speed"] and c["size"] and c["quiet"])
        res[m] = c
    return res


def go_on_cpu(cond: dict) -> dict:
    """§13 point 5: the three forms in the fixed order C-S, C-U, C-I; CPU is met with the first that meets all three."""
    if not all("met" in cond[m] for m in JUDGED_CPU):
        return {"met": None, "form": None, "line": "CPU: the quiet condition was not computed"}
    for m in JUDGED_CPU:
        if cond[m]["met"]:
            return {"met": True, "form": m, "line": f"CPU: **met with {m}** ({NEEDS[m]})"}
    return {"met": False, "form": None, "line": "CPU: **not met** (no form meets all three conditions)"}


def expectations(o: dict, cond: dict, archive: str, arm: str) -> dict:
    """E1-E6 and E11 on one archive and arm, read with K (§13 point 8); E7 is these on the kill-test archive."""
    M, D = o["matrix"], o["det"]
    dose = {d["n"]: d for d in o["dose"]}
    E = {}
    cpu = {m: cond[m]["episodes"] for m in CPU_FORMS}
    E["E1"] = {m: {"held": all(e["size_e1"] for e in cpu[m]),
                   "rise_minus_injected": {e["n"]: e["rise"] - e["injected"] for e in cpu[m]}} for m in ("C-S", "C-U")}
    E["E2"] = {m: {"held": all(e["speed_ok"] and e["first_full_rise"] >= (0.40 if e["fault"] == "cpu_large" else 0.20) for e in cpu[m]),
                   "td_s": {e["n"]: e["td_s"] for e in cpu[m]},
                   "first_full_rise": {e["n"]: e["first_full_rise"] for e in cpu[m]}} for m in ("C-S", "C-U")}
    if "levels" in o:
        LV = o["levels"]
        k = LV[(LV["measure"] == "C-U") & (LV["group"] == "judged")]
        lvl = k[k["level"].astype(str).str.isdigit()]
        idle = k[k["level"] == "idle"]
        worst = lvl.loc[lvl["median"].abs().idxmax()] if len(lvl) else None
        E["E3"] = {"medians_within_0.03": bool((lvl["median"].abs() <= 0.03).all()),
                   "n_cells": int(len(lvl)), "n_cells_outside": int((lvl["median"].abs() > 0.03).sum()),
                   "worst": None if worst is None else {"node": worst["node"], "level": str(worst["level"]), "median": float(worst["median"])},
                   "idle_row_within_0.03": bool((idle["median"].abs() <= 0.03).all()) if len(idle) else None,
                   "onsets": cond["C-U"].get("onsets"), "onsets_at_most_3": cond["C-U"].get("onsets", 99) <= 3,
                   "onsets_at_most_arm_count": cond["C-U"].get("quiet")}
        E["E3"]["held"] = bool(E["E3"]["medians_within_0.03"] and E["E3"]["onsets_at_most_3"])
        E["E5_onsets"] = cond["M-A"].get("onsets")
    ctl = {}
    for m in ("C-S", "C-U"):
        rows = M[(M["measure"] == m) & M["fault"].isin(["net", "ddelay"])]
        dd = D[(D["measure"] == m) & D["fault"].isin(["net", "ddelay"])]
        ctl[m] = {"detects": {int(r["n"]): bool(tdv(r["td_s"]) is not None or r["alarm_at_onset"]) for _, r in dd.iterrows()},
                  "rise": {int(r["n"]): float(r["rise"]) for _, r in rows.iterrows()}}
        ctl[m]["held"] = bool(not any(ctl[m]["detects"].values()) and all(abs(v) <= 0.03 for v in ctl[m]["rise"].values()))
    E["E4"] = {**ctl, "held": bool(ctl["C-S"]["held"] and ctl["C-U"]["held"])}
    ma = cond["M-A"]["episodes"]
    E["E5"] = {"td_s": {e["n"]: e["td_s"] for e in ma}, "within_30s": all(e["speed_ok"] for e in ma),
               "judged_onsets": cond["M-A"].get("onsets"),
               "held": bool(ma and all(e["speed_ok"] for e in ma) and cond["M-A"].get("onsets") == 0)}
    e6 = {}
    for d in o["dose"]:
        if d["fault"] == "cpu_large" or (d["fault"] == "cpu" and int(d["level_pct"]) == 85):
            rd = d["read"]
            e6[d["n"]] = {"pct": rd.get("pct"), "pct_lo": rd.get("pct_lo"), "pct_hi": rd.get("pct_hi"),
                          "ok": bool(rd.get("pct_lo") is not None and rd["pct_lo"] > 0)}
    E["E6"] = {"episodes": e6, "held": bool(e6 and all(v["ok"] for v in e6.values()))}
    # E11 (§13 point 8), on the CPU episodes
    cs = {e["n"]: e for e in cpu["C-S"]}
    ci = {e["n"]: e for e in cpu["C-I"]}
    exc = {n: e["rise"] - e["injected"] for n, e in cs.items()}
    large = [exc[n] for n, e in cs.items() if e["fault"] == "cpu_large"]
    small = [exc[n] for n, e in cs.items() if e["fault"] == "cpu"]
    a1 = all(0 < v <= 0.09 for v in exc.values())
    a2 = bool(large and small and min(large) > max(small))
    bdev = {n: e["rise"] - e["injected"] for n, e in ci.items()}
    sf = {n: {"baseline": dose[n]["shortfall_base"], "first_full": dose[n]["shortfall_first_full"], "min2_5": dose[n]["shortfall_min2_5"]} for n in cs}
    E["E11"] = {"a": {"excess_CS": exc, "above_by_at_most_0.09": bool(a1), "cpu_large_more_than_cpu": a2,
                      "mean_excess_cpu_large": float(np.mean(large)) if large else None,
                      "mean_excess_cpu": float(np.mean(small)) if small else None, "held": bool(a1 and a2)},
                "b": {"CI_rise_minus_injected": bdev, "held": bool(all(abs(v) <= 0.02 for v in bdev.values()))},
                "c": {"shortfall": sf, "held": bool(all(v["min2_5"] < v["baseline"] for v in sf.values()))}}
    E["E11"]["held"] = bool(E["E11"]["a"]["held"] and E["E11"]["b"]["held"] and E["E11"]["c"]["held"])
    return E


def cmd_report(args):
    base = args.out
    dry = bool(args.dry)
    tabs = os.path.join(base, "dry-tables") if dry else os.path.join(EXPL, "tables")
    os.makedirs(tabs, exist_ok=True)
    summary, L = {}, []
    for archive, a in ARCHIVES.items():
        for arm in a["arms"]:
            o = load_out(base, archive, arm, *(("dry-fault", "selftest-train") if dry else ("fault", "healthy")))
            if dry and "counts" in o:
                for k_ in ("counts", "levels", "onsets", "share"):
                    o[k_] = o[k_].assign(group="judged") if len(o[k_]) else o[k_]
            if "matrix" not in o:
                continue
            tag = f"{archive}_{arm}"
            cond = conditions(o, archive, arm)
            go = go_on_cpu(cond)
            exp = expectations(o, cond, archive, arm)
            summary[tag] = {"conditions": cond, "go_on_cpu": go, "expectations": exp}
            for name in ("matrix", "det", "naming", "day_onsets", "counts", "levels", "onsets", "share"):
                if name in o:
                    fn = {"matrix": "ledger_matrix", "det": "detection", "naming": "naming", "day_onsets": "fault_day_onsets",
                          "counts": "onset_counts", "levels": "levels", "onsets": "onsets", "share": "share_beyond"}[name]
                    o[name].to_csv(os.path.join(tabs, f"x19_{tag}_{fn}.csv"), index=False, float_format="%.6g")
            wjson(os.path.join(tabs, f"x19_{tag}_dose_harm.json"), o["dose"])
            L.append(f"\n## {archive} archive, arm {arm}\n")
            # go-on rule lines
            L.append(f"### The go-on rule for CPU (PLAN §13 point 5; forms read in the order C-S, C-U, C-I)\n\n- {go['line']}\n")
            for m in MEAS:
                c = cond[m]
                L.append(f"### {m}: the three conditions ({'CPU' if m in JUDGED_CPU else ('CPU, as first written (÷ T): beside, decides nothing' if m in OVER_T else 'memory, first reading')})\n")
                tds = [e["td_s"] for e in c["episodes"]]
                L.append(f"- speed (every episode within 30 s): **{'met' if c['speed'] else 'not met'}** — detection times "
                         + ", ".join(f"ep {e['n']} {fmt(e['td_s'], 1)} s" + (" (at onset)" if e["alarm_at_onset"] else "") for e in c["episodes"]))
                if m == "M-A":
                    L.append(f"- size (mean over fault minutes 2–5 at or below 500 MB): **{'met' if c['size'] else 'not met'}** — "
                             + ", ".join(f"ep {e['n']} {fmt(e['mean_min2_5'], 0)} MB" for e in c["episodes"]))
                else:
                    L.append(f"- size (mean rise within ±15% of the injected share; {c['size_n_read']} of {len(c['episodes'])} episodes read): "
                             f"**{'met' if c['size'] else 'not met'}** — "
                             + ", ".join(f"ep {e['n']} {fmt(e['rise'], 4)} of {e['injected']}" + ("" if e["size_read"] else " (not read: steal)") for e in c["episodes"]))
                if "onsets" in c:
                    L.append(f"- quiet (at most {c['quiet_max']} onsets on the judged days): **{'met' if c['quiet'] else 'not met'}** — "
                             f"{c['onsets']} onsets in {c['node_days']:.2f} node-days, {fmt(c['rate'], 3)} per node-day")
                    L.append(f"- all three: **{'met' if c['met'] else 'not met'}**\n")
                del tds
            L.append("### Expectations on this archive and arm, read with K (E7 is E1–E3 on the kill-test archive)\n")
            for en in ("E1", "E2"):
                for m in ("C-S", "C-U"):
                    q = exp[en][m]
                    vals = q["rise_minus_injected"] if en == "E1" else q["first_full_rise"]
                    L.append(f"- {en}, {m}: **{'held' if q['held'] else 'not held'}** — " + ("rise − injected: " if en == "E1" else "first-full rise: ")
                             + ", ".join(f"ep {n_} {fmt(v, 4)}" for n_, v in vals.items())
                             + ("" if en == "E1" else "; detection s: " + ", ".join(f"ep {n_} {fmt(v, 1)}" for n_, v in q["td_s"].items())))
            if "E3" in exp:
                q = exp["E3"]
                L.append(f"- E3 (C-U): **{'held' if q['held'] else 'not held'}** — {q['n_cells_outside']} of {q['n_cells']} node × load medians outside ±0.03 "
                         f"(worst {q['worst']}); idle row within ±0.03: {fmt(q['idle_row_within_0.03'])}; onsets {q['onsets']}")
            q = exp["E4"]
            L.append(f"- E4: **{'held' if q['held'] else 'not held'}** — " + "; ".join(
                f"{m}: detects in {sum(q[m]['detects'].values())} of {len(q[m]['detects'])}, rises " + ", ".join(f"ep {n_} {fmt(v, 4)}" for n_, v in q[m]["rise"].items())
                for m in ("C-S", "C-U")))
            q = exp["E5"]
            L.append(f"- E5: **{'held' if q['held'] else 'not held'}** — detection s: " + ", ".join(f"ep {n_} {fmt(v, 1)}" for n_, v in q["td_s"].items())
                     + f"; judged-day onsets {q['judged_onsets']}")
            q = exp["E6"]
            L.append(f"- E6: **{'held' if q['held'] else 'not held'}** — local reads: " + ", ".join(
                f"ep {n_} {fmt(v['pct'], 1)}% [{fmt(v['pct_lo'], 1)}, {fmt(v['pct_hi'], 1)}]" for n_, v in q["episodes"].items()))
            q = exp["E11"]
            L.append(f"- E11 (a): **{'held' if q['a']['held'] else 'not held'}** — rise of C-S − injected: "
                     + ", ".join(f"ep {n_} {fmt(v, 4)}" for n_, v in q["a"]["excess_CS"].items())
                     + f"; above by at most 0.09 in all: {fmt(q['a']['above_by_at_most_0.09'])}; each cpu_large above each cpu: {fmt(q['a']['cpu_large_more_than_cpu'])}"
                     + f" (means {fmt(q['a']['mean_excess_cpu_large'], 4)} against {fmt(q['a']['mean_excess_cpu'], 4)})")
            L.append(f"- E11 (b): **{'held' if q['b']['held'] else 'not held'}** — rise of C-I − injected: "
                     + ", ".join(f"ep {n_} {fmt(v, 4)}" for n_, v in q["b"]["CI_rise_minus_injected"].items()))
            L.append(f"- E11 (c): **{'held' if q['c']['held'] else 'not held'}** — shortfall baseline → fault minutes 2–5: "
                     + ", ".join(f"ep {n_} {fmt(v['baseline'], 4)} → {fmt(v['min2_5'], 4)}" for n_, v in q["c"]["shortfall"].items()) + "\n")
            # ledger matrix
            M = o["matrix"]
            for m in MEAS:
                nd = 0 if m == "M-A" else 4
                L.append(f"\n### Ledger matrix, {m}\n")
                L.append(md(M[M["measure"] == m].to_dict("records"), [
                    ("ep", "n"), ("fault", "fault"), ("load", "level_pct"), ("node", "node"),
                    ("baseline", lambda r: fmt(r["baseline"], nd)), ("onset interval", lambda r: fmt(r["onset_interval"], nd)),
                    ("first full", lambda r: fmt(r["first_full"], nd)), ("mean min 2–5", lambda r: fmt(r["mean_min2_5"], nd)),
                    ("rise", lambda r: fmt(r["rise"], nd)), ("whole fault", lambda r: fmt(r["whole_fault"], nd)),
                    ("first after end", lambda r: fmt(r["first_after_end"], nd)), ("recovery", lambda r: fmt(r["recovery"], nd))]))
            L.append("\n### The shortfall 1 − T ÷ K per episode (PLAN §13 point 7)\n")
            L.append(md(M[M["measure"] == "shortfall"].to_dict("records"), [
                ("ep", "n"), ("fault", "fault"), ("load", "level_pct"), ("node", "node"), ("baseline", lambda r: fmt(r["baseline"], 4)),
                ("first full interval", lambda r: fmt(r["first_full"], 4)), ("fault minutes 2–5", lambda r: fmt(r["mean_min2_5"], 4)),
                ("change", lambda r: fmt(r["rise"], 4))]))
            L.append("\n### Beside the ledger (shares ÷ K): baseline → mean over fault minutes 2–5\n")
            rows = []
            for n_, grp in M.groupby("n"):
                r = {"n": int(n_), "fault": grp["fault"].iloc[0], "node": grp["node"].iloc[0]}
                for m in BESIDE:
                    q = grp[grp["measure"] == m].iloc[0]
                    nd = 4 if m in SHARES else 0
                    r[m] = f"{fmt(q['baseline'], nd)} → {fmt(q['mean_min2_5'], nd)}"
                rows.append(r)
            L.append(md(rows, [("ep", "n"), ("fault", "fault"), ("node", "node"), ("Cassandra share", "cass"), ("user+nice+sys", "uns"),
                               ("T ÷ K", "TK"), ("steal", "steal"),
                               ("irq+softirq", "irqsoft"), ("iowait", "iowait"), ("collector", "self"),
                               ("throttled µs", "throttled_us"), ("x_disk", "x_disk"), ("x_req", "x_req")]))
            # detection
            D = o["det"]
            L.append("\n### Detection, primary rules, beside the frozen design's record\n")
            rows = []
            for n_, grp in D.groupby("n"):
                r = {"n": int(n_), "fault": grp["fault"].iloc[0], "load": int(grp["level_pct"].iloc[0]), "node": grp["node"].iloc[0]}
                for m in MEAS:
                    q = grp[grp["measure"] == m].iloc[0]
                    td = tdv(q["td_s"])
                    r[m] = "at onset" if q["alarm_at_onset"] else ("none" if td is None else f"{td:.1f}" + (" *" if q["uses_baseline"] else ""))
                q = grp.iloc[0]
                r["judged"] = fmt(tdv(q["frozen_judged_s"]), 1) if "frozen_judged_s" in q else "–"
                r["any"] = (f"{fmt(tdv(q['frozen_any_s']), 1)} ({q['frozen_any_field']})" if tdv(q["frozen_any_s"]) is not None else "–")
                r["fields"] = q["frozen_fields_td_s"] if archive == "killtest" else ""
                rows.append(r)
            cols = [("ep", "n"), ("fault", "fault"), ("load", "load"), ("node", "node")] + [(f"{m} s", m) for m in MEAS]
            cols += ([("frozen: judged field s", "judged"), ("frozen: any field s", "any")] if archive == "confirm"
                     else [("frozen: td_s of the listed fields", "fields")])
            L.append(md(rows, cols))
            L.append("\n\\* the detecting run holds a baseline interval (§12 point 3).\n")
            L.append("\n### Naming\n")
            L.append(md(o["naming"].to_dict("records"), [("ep", "n"), ("fault", "fault"), ("load", "level_pct"), ("node", "node"),
                                                         ("injected resource", "injected_resource"), ("primary rules fired", "primary_rules_fired"),
                                                         ("÷ T forms fired (beside)", "over_T_forms_fired")]))
            L.append("\n### Onsets of the primary rules on the fault day, every node\n")
            L.append(md(o["day_onsets"].to_dict("records"), [("node", "node"), ("measure", "measure"), ("onset UTC", "utc"),
                                                             ("length s", "length_s"), ("peak", lambda r: fmt(r["peak"], 3)),
                                                             ("inside the fault of ep", lambda r: fmt(tdv(r["inside_fault_of_episode"]), 0)),
                                                             ("within the windows of ep", lambda r: fmt(tdv(r["in_episode_window"]), 0))])
                     if len(o["day_onsets"]) else "none")
            # dose and harm
            L.append("\n### Dose and harm\n")
            rows = []
            for d in o["dose"]:
                rd, wr = d["read"], d["write"]

                def hs(h):
                    if h.get("slowed") is None:
                        return h.get("reason", "–")
                    return f"{h['pct']:+.1f}% [{h['pct_lo']:+.1f}, {h['pct_hi']:+.1f}] {'slowed' if h['slowed'] else 'no'}"
                rows.append({**d, "reads": hs(rd), "writes": hs(wr)})
            L.append(md(rows, [("ep", "n"), ("fault", "fault"), ("load", "level_pct"), ("node", "node"),
                               ("vCPU taken (C-S)", lambda r: fmt(r["vcpu_taken_CS"], 3)), ("vCPU taken (C-U)", lambda r: fmt(r["vcpu_taken_CU"], 3)),
                               ("vCPU taken (C-I)", lambda r: fmt(r["vcpu_taken_CI"], 3)),
                               ("MB taken", lambda r: fmt(r["mb_taken"], 0)), ("steal in fault", lambda r: fmt(r["steal_fault"], 4)),
                               ("Cassandra share rise", lambda r: fmt(r["cass_rise"], 4)),
                               ("local reads, change [90%]", "reads"), ("local writes, change [90%]", "writes"),
                               ("x_req change %", lambda r: fmt(r["x_req_change_pct"], 2))]))
            if "counts" in o:
                C, LV, ON, SH = o["counts"], o["levels"], o["onsets"], o["share"]
                L.append("\n### Healthy days: onsets and rate, primary rules\n")
                rows = []
                for m in MEAS:
                    for grp in (("judged",) if dry else ("judged", "other")):
                        k = C[(C["measure"] == m) & (C["group"] == grp) & (C["c"] == PRIMARY[m][0]) & (C["m"] == PRIMARY[m][1])]
                        nd_ = float(k["node_days"].sum())
                        rows.append({"measure": m, "days": grp + " " + str(a[grp]), "onsets": int(k["onsets"].sum()), "node_days": nd_,
                                     "rate": (k["onsets"].sum() / nd_) if nd_ else None,
                                     "per_node": ", ".join(f"{r['node']} {int(r['onsets'])}" for _, r in k.iterrows())})
                L.append(md(rows, [("measure", "measure"), ("days", "days"), ("onsets", "onsets"), ("node-days", lambda r: fmt(r["node_days"], 2)),
                                   ("per node-day", lambda r: fmt(r["rate"], 3)), ("per node", "per_node")]))
                summary[tag]["healthy"] = rows
                L.append("\n### Healthy days: every onset of a primary rule\n")
                L.append(md(ON.to_dict("records"), [("days", "group"), ("node", "node"), ("measure", "measure"), ("day", "day"), ("onset UTC", "utc"),
                                                    ("length s", "length_s"), ("peak", lambda r: fmt(r["peak"], 3)),
                                                    ("load", lambda r: "idle" if r["idle"] else fmt(tdv(r["level_pct"]), 0)), ("in_repair", "in_repair"),
                                                    ("transient", "transient"), ("step", lambda r: f"{r['seg']} {r['phase'] if isinstance(r['phase'], str) else ''} #{fmt(tdv(r['seq']), 0)} from {r['step_start_utc']}")])
                         if len(ON) else "none")
                for m in MEAS + LEVEL_ONLY:
                    nd = 0 if m == "M-A" else 4
                    L.append(f"\n### Healthy days: level of {m} by load, judged days (median; 99th and 99.9th percentile; extreme)\n")
                    k = LV[(LV["measure"] == m) & (LV["group"] == "judged")]
                    lv_order = sorted(k["level"].unique(), key=lambda s: (0, int(s)) if str(s).isdigit() else (1 if s == "idle" else (2 if s == "no level" else 3), 0))
                    rows = []
                    for lvn in lv_order:
                        r = {"level": lvn}
                        for _, q in k[k["level"] == lvn].iterrows():
                            if m == "M-A":
                                r[q["node"]] = f"{fmt(q['median'], nd)}; {fmt(q['p01'], nd)}, {fmt(q['p0_1'], nd)}; {fmt(q['min'], nd)}"
                            else:
                                r[q["node"]] = f"{fmt(q['median'], nd)}; {fmt(q['p99'], nd)}, {fmt(q['p99_9'], nd)}; {fmt(q['max'], nd)}"
                        rows.append(r)
                    L.append(md(rows, [("load", "level")] + [(n_, n_) for n_ in sorted(k["node"].unique())]))
                    if m == "M-A":
                        L.append("\n(for M-A the percentiles are the 1st and 0.1st and the extreme is the minimum.)\n")
                L.append("\n### The dead zone of C-S and C-U on the judged days (PLAN §13 point 7): where the median is below zero, "
                         "the use by others needed to bring it to 0.10 (0.10 − median, as a share of the two vCPUs)\n")
                rows = []
                for m in ("C-S", "C-U"):
                    k = LV[(LV["measure"] == m) & (LV["group"] == "judged") & (LV["level"] != "all") & (LV["median"] < 0)]
                    for _, q in k.iterrows():
                        rows.append({"measure": m, "node": q["node"], "level": q["level"], "median": q["median"], "needed": 0.10 - q["median"]})
                rows.sort(key=lambda r: (r["measure"], (0, int(r["level"])) if str(r["level"]).isdigit() else (1, 0), r["node"]))
                L.append(md(rows, [("form", "measure"), ("load", "level"), ("node", "node"), ("median", lambda r: fmt(r["median"], 4)),
                                   ("needed to reach 0.10", lambda r: fmt(r["needed"], 4)),
                                   ("in vCPU", lambda r: fmt(2 * r["needed"], 3))]) if rows else "no median below zero")
                summary[tag]["dead_zone"] = rows
                L.append("\n### Healthy days: share of valid intervals at or beyond each level, judged days\n")
                k = SH[SH["group"] == "judged"].groupby(["measure", "c"], as_index=False)[["valid", "at_or_beyond"]].sum()
                k["share_pct"] = 100 * k["at_or_beyond"] / k["valid"]
                L.append(md(k.to_dict("records"), [("measure", "measure"), ("level", lambda r: fmt(r["c"], 2)), ("valid", "valid"),
                                                   ("at or beyond", "at_or_beyond"), ("share %", lambda r: fmt(r["share_pct"], 4))]))
                L.append("\n### Trade-off: onsets per node-day on the judged days against the detection times of the class's episodes\n")
                T = o["trade"]
                rows = []
                for m in MEAS:
                    faults = ["cpu", "cpu_large"] if m != "M-A" else ["mem"]
                    for c_ in GRID_C[m]:
                        for mm in GRID_M:
                            k = C[(C["measure"] == m) & (C["group"] == "judged") & (C["c"] == c_) & (C["m"] == mm)]
                            t = T[(T["measure"] == m) & (T["c"] == c_) & (T["m"] == mm) & T["fault"].isin(faults)].sort_values("n")
                            tds = ["at onset" if r["alarm_at_onset"] else ("none" if tdv(r["td_s"]) is None else f"{r['td_s']:.0f}") for _, r in t.iterrows()]
                            rows.append({"measure": m, "c": c_, "m": mm, "onsets": int(k["onsets"].sum()),
                                         "rate": k["onsets"].sum() / k["node_days"].sum(), "tds": ", ".join(tds)})
                L.append(md(rows, [("measure", "measure"), ("level", lambda r: fmt(r["c"], 2)), ("m", "m"), ("onsets", "onsets"),
                                   ("per node-day", lambda r: fmt(r["rate"], 3)), ("detection s, the class's episodes in order", "tds")]))
                summary[tag]["tradeoff"] = rows
    L.append("\n## The replication's finding (PLAN §13 point 6): T ÷ K on the training days, by node and load level\n")
    for archive, a in ARCHIVES.items():
        for arm in a["arms"]:
            rp = os.path.join(base, f"replication-{archive}-{arm}.json")
            if not os.path.exists(rp):
                continue
            R = json.load(open(rp))
            b = R["checks"]["cpu_basis"]
            summary.setdefault(f"{archive}_{arm}", {})["replication"] = {
                "ok": R["ok"], "idle_check": R.get("idle_check"), "idle": b.get("idle"), "node_days": b["node_days"], "by_level": b.get("by_level")}
            pd.DataFrame(b.get("by_level", [])).to_csv(os.path.join(tabs, f"x19_{archive}_{arm}_train_TK_by_level.csv"), index=False, float_format="%.6g")
            L.append(f"\n### {archive} archive, arm {arm}, training days {a['train']}: idle-step check {R.get('idle_check')}\n")
            L.append("Per node-day, T ÷ K (ratio of the sums): " + ", ".join(f"{r['node']} d{r['day']} {r['T_over_K']:.4f}" for r in b["node_days"]) + "\n")
            L.append(md(b.get("by_level", []), [("node", "node"), ("load", "level"), ("valid intervals", "n"),
                                                ("T ÷ K, median", lambda r: fmt(r["TK_median"], 4)),
                                                ("1st pct", lambda r: fmt(r["TK_p01"], 4)), ("99th pct", lambda r: fmt(r["TK_p99"], 4)),
                                                ("Cassandra's own share", lambda r: fmt(r["cass_median"], 4)),
                                                ("user + nice + system share", lambda r: fmt(r["uns_median"], 4))]))
    wjson(os.path.join(tabs, "x19_summary.json"), summary)
    with open(os.path.join(tabs, "x19_report.md"), "w", encoding="utf-8") as f:
        f.write("# EXPLORE-19: tables as generated by `sigphi/tests/x19_ledger.py report`\n" + "\n".join(L) + "\n")
    print("report ->", os.path.join(tabs, "x19_report.md"))
    if not args.no_figure and not dry:
        figure(base)


def figure(base):
    """PLAN §7 item 5: the six CPU episodes of the confirmatory archive, C-S and C-U per interval."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as e:                                    # noqa: BLE001
        print("no figure: matplotlib is not in the venv:", e)
        return
    p = os.path.join(base, "confirm-dedicated", "fault", "episode_series.csv")
    if not os.path.exists(p):
        print("no figure: the confirmatory fault stage has not run")
        return
    s = pd.read_csv(p)
    s = s[s["fault"].isin(["cpu", "cpu_large"])]
    eps = sorted(s["n"].unique())
    blue, orange, green, ink, ink2, grid = "#257de0", "#f47230", "#1a9a6c", "#191919", "#666666", "#e6e6e6"
    fig, axes = plt.subplots(2, 3, figsize=(13, 6.6), sharex=True, sharey=True)
    for ax, n in zip(axes.ravel(), eps):
        e = s[s["n"] == n].sort_values("rel_s")
        flen = float(e["fault_len_s"].iloc[0])
        e = e[(e["rel_s"] >= -300) & (e["rel_s"] <= flen + 600)]
        inj = INJ[e["fault"].iloc[0]]
        ax.axvspan(0, flen, color="#f2f2f2", zorder=0)
        ax.axhline(inj, color=ink2, lw=1, ls=(0, (4, 3)), zorder=1)
        ax.axhline(0, color=grid, lw=1, zorder=1)
        x = e["rel_s"].to_numpy(float) + 5.0
        ax.plot(x, e["C-S"], color=blue, lw=2, label="C-S (signature form)", zorder=3)
        ax.plot(x, e["C-U"], color=orange, lw=2, label="C-U (user-time form)", zorder=3)
        ax.plot(x, e["C-I"], color=green, lw=2, label="C-I (idle-clock form)", zorder=3)
        ax.set_title(f"Episode {n}: {e['fault'].iloc[0]}, {int(e['level_pct'].dropna().iloc[0]) if e['level_pct'].notna().any() else ''}% load, {e['node'].iloc[0]}",
                     fontsize=10, color=ink, loc="left")
        ax.text(flen + 590, inj + 0.012, f"injected {inj:.2f}", ha="right", va="bottom", fontsize=8, color=ink2)
        ax.text(8, 0.685, "fault", fontsize=8, color=ink2, va="top")
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(grid)
        ax.tick_params(colors=ink2, labelsize=8)
        ax.grid(axis="y", color=grid, lw=0.6)
        ax.set_ylim(-0.08, 0.7)
    for ax in axes[1]:
        ax.set_xlabel("seconds from fault_start", fontsize=9, color=ink2)
    for ax in axes[:, 0]:
        ax.set_ylabel("share of the two vCPUs (÷ K)", fontsize=9, color=ink2)
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper left", bbox_to_anchor=(0.005, 0.955), ncol=3, frameon=False, fontsize=9)
    fig.suptitle("CPU used by others, per 10-s interval, in the six CPU episodes of the confirmatory archive (EXPLORE-19)",
                 fontsize=11, color=ink, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.91))
    out = os.path.join(EXPL, "figs", "x19_cpu_ledger.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.savefig(out, dpi=140)
    print("figure ->", out)


def usage():
    return {"run_s": round(time.time() - T_START, 1), "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)}


T_START = time.time()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("replicate", "fault", "healthy", "selftest-train"):
        p = sub.add_parser(name)
        p.add_argument("--archive", choices=list(ARCHIVES), required=True)
        p.add_argument("--arm", required=True)
        p.add_argument("--out", required=True)
        if name == "fault":
            p.add_argument("--dry-shift-days", type=int, default=0,
                           help="crash test: move the episodes back this many days, onto a training day")
    sub.add_parser("selftest")
    p = sub.add_parser("report")
    p.add_argument("--out", required=True)
    p.add_argument("--no-figure", action="store_true")
    p.add_argument("--dry", action="store_true", help="report the dry runs (training days) into <out>/dry-tables")
    args = ap.parse_args()
    if args.cmd == "selftest":
        return cmd_selftest(args)
    if args.cmd == "report":
        return cmd_report(args)
    if args.arm not in ARCHIVES[args.archive]["arms"]:
        raise SystemExit(f"arm {args.arm} is not in the {args.archive} archive")
    if args.cmd == "replicate":
        return cmd_replicate(args)
    if args.cmd == "selftest-train":                         # the healthy-day code on the training days only (a crash test)
        return cmd_healthy(args, days_override=ARCHIVES[args.archive]["train"], tag="selftest-train")
    if args.cmd == "fault":
        return cmd_fault(args)
    return cmd_healthy(args)


if __name__ == "__main__":
    sys.exit(main() or 0)
