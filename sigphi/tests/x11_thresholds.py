#!/usr/bin/env python3
"""EXPLORE-11 (killtest/results/confirm/explore/PLAN-11.md, 31 October 2026): how the campaign could set F11's and
LINKR's thresholds honestly. Exploratory, decides nothing. ktlib, the frozen model and the archive are read only.

    killtest/.venv/bin/python sigphi/tests/x11_thresholds.py --out sigphi/tests/out/explore-11

Five fixed variants (PLAN-11.md §2): V1 training-day threshold; V2 count increments clipped at h/3 (self-consistent
clip; the frozen-h/3 clip for information as V2f); V3 no evidence during any node's repair run (repairs.jsonl); V4 no
evidence for the change interval and the 60 s after a >10 % change of the node's x_req (links: either end); V5 =
V2 + V3 + V4. Each variant's k is the smallest value (steps of 0.1 upward from 2.0) whose training-day (4–6) excursion
count over the field's units does not exceed floor(training exposure / target_arl); judged on days 7–10 and on the
22 fault episodes of day 11. Writes <out>/report.md, <out>/summary.json and <out>/alarms_<variant>_<field>.csv.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import math
import os
import sys
import time

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "killtest"))
from ktlib import config as KC  # noqa: E402
from ktlib.analysis import checks as C  # noqa: E402
from ktlib.analysis import cusum as K  # noqa: E402
from ktlib.analysis import fields as FD  # noqa: E402
from ktlib.analysis import stages as S  # noqa: E402
from ktlib.analysis.curves import Curve  # noqa: E402
from ktlib.analysis.ingest import load_intervals  # noqa: E402

LN10 = math.log(10.0)
CONF = os.path.join(ROOT, "killtest", "results", "confirm")
WORK = os.path.join(CONF, "work")
TRAIN, TEST, FAULT = [4, 5, 6], [7, 8, 9, 10], 11
ALL = sorted(set(TRAIN) | set(TEST) | {FAULT})
FIELDS = ["F11", "LINKR"]
# name -> (clip mode, repair mask, load mask). clip: None, "self" (k ln10 / 3) or "frozen" (frozen h / 3)
VARIANTS = {
    "frozen": (None, False, False),      # the registered detector at the frozen threshold: replication only
    "V1": (None, False, False),
    "V2": ("self", False, False),
    "V2f": ("frozen", False, False),     # for information only (PLAN-11 §2, V2)
    "V3": (None, True, False),
    "V4": (None, False, True),
    "V5": ("self", True, True),
}
JUDGED = ["V1", "V2", "V3", "V4", "V5", "V2f"]
LOAD_CHANGE = 0.10
LOAD_MASK_ROWS = 7                        # the change interval and the six after it (60 s)


def utc(t):
    return "" if not np.isfinite(t) else dt.datetime.fromtimestamp(float(t), dt.UTC).strftime("%Y-%m-%d %H:%M:%S")


def md_table(rows, cols):
    out = ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    return "\n".join(out)


def f(x, nd=3):
    if x is None:
        return ""
    if isinstance(x, (bool, np.bool_)):
        return "yes" if x else "no"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    if not np.isfinite(x):
        return "inf" if x > 0 else "-inf"
    return f"{x:,.{nd}f}"


def td_txt(x):
    return "none" if x is None or not np.isfinite(x) else f"{x:,.1f}"


# ---------------------------------------------------------------- vectorised path and excursion count (search only)
def path_vec(ell: np.ndarray) -> np.ndarray:
    """G_g = max(0, G_{g-1} + l_g) with a NaN increment holding G: G_g = S_g - min_{0<=j<=g} S_j over the finite rows."""
    ell = np.asarray(ell, float)
    fin = np.isfinite(ell)
    out = np.zeros(len(ell))
    if fin.any():
        s = np.concatenate([[0.0], np.cumsum(ell[fin])])
        g = s[1:] - np.minimum.accumulate(s)[1:]
        out[fin] = g
        # hold over the NaN rows
        idx = np.where(fin, np.arange(len(ell)), -1)
        idx = np.maximum.accumulate(idx)
        out = np.where(idx >= 0, out[np.maximum(idx, 0)], 0.0)
    return out


def n_excursions(phi: np.ndarray, k: float) -> int:
    """Onsets at level k with re-arm below k - 1 (cusum.excursions), vectorised."""
    a = phi >= k
    b = phi < k - 1.0
    idx = np.flatnonzero(a | b)
    if len(idx) == 0:
        return 0
    typ = a[idx]
    prev = np.concatenate([[False], typ[:-1]])
    return int(np.sum(typ & ~prev))


class Variant:
    def __init__(self, name, clip, rep, load):
        self.name, self.clip, self.rep, self.load = name, clip, rep, load

    def masked(self, unit):
        """The increments with this variant's masks applied (no clipping)."""
        e = unit["ell"].copy()
        m = np.zeros(len(e), bool)
        if self.rep:
            m |= unit["mask_rep"]
        if self.load:
            m |= unit["mask_load"]
        e[m] = np.nan
        return e

    def clipped(self, e, k, h_frozen):
        if self.clip == "self":
            return np.minimum(e, k * LN10 / 3.0)
        if self.clip == "frozen":
            return np.minimum(e, h_frozen / 3.0)
        return e

    def ell(self, unit, k, h_frozen):
        return self.clipped(self.masked(unit), k, h_frozen)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "sigphi", "tests", "out", "explore-11"))
    ap.add_argument("--config", default=os.path.join(ROOT, "killtest", "config", "confirm.yaml"))
    ap.add_argument("--k-step", type=float, default=0.1)
    a = ap.parse_args()
    t_start = time.time()
    os.makedirs(a.out, exist_ok=True)
    cfg = KC.load(a.config)
    model = json.load(open(os.path.join(WORK, "frozen", "model.json")))
    verdict = json.load(open(os.path.join(WORK, "stages", "verdict.json")))
    faults = json.load(open(os.path.join(WORK, "stages", "faults.json")))
    attribution = json.load(open(os.path.join(WORK, "stages", "attribution.json")))
    episodes = [json.loads(l) for l in open(os.path.join(CONF, "faults", "faults.jsonl")) if l.strip()]
    episodes = [e for e in episodes if e.get("event") == "episode"]
    an = cfg["analysis"]
    TARGET = KC.target_arl(cfg)
    IPW = KC.intervals_per_week(cfg)
    BUDGET = float(an["target_fa_per_pair_week"]) / float(an["n_cusums_per_pair"])
    arm = "dedicated"
    summary: dict = {"target_arl": TARGET, "intervals_per_week": IPW, "budget_per_pair_week_per_cusum": BUDGET,
                     "model_sha256": open(os.path.join(WORK, "frozen", "model.sha256")).read().split()[0],
                     "variants": {n: {"clip": c, "repair_mask": r, "load_mask": l} for n, (c, r, l) in VARIANTS.items()},
                     "fields": {}}
    rep: list[str] = []
    rep.append("# EXPLORE-11: F11's and LINKR's thresholds set on the training days alone — results\n")
    rep.append(f"Generated {utc(time.time())} UTC by `sigphi/tests/x11_thresholds.py`. Exploratory, decides nothing. Frozen model "
               f"SHA-256 `{summary['model_sha256'][:8]}…`; ktlib read only. Plan: `killtest/results/confirm/explore/PLAN-11.md`.\n")
    rep.append(f"Budget per CUSUM: one alarm per {TARGET:,.0f} intervals ({BUDGET:.4f} per pair-week). Threshold rule: smallest k "
               f"(steps of {a.k_step}, upward from 2.0) whose training-day (4–6) excursion count over the field's units is at most "
               f"floor(training exposure / {TARGET:,.0f}). Judged on days 7–10 (one run from the first row of day 7) and on the 22 "
               f"fault episodes of day 11 (`_fault_field` replica).\n")

    # ---------------------------------------------------------------- data
    print("loading the archive (days 4–11) …", flush=True)
    ad = C.ArmData(WORK, cfg, arm, days=ALL)
    nodes = list(ad.iv)
    iv_full = {n: load_intervals(WORK, n).sort_values("g").reset_index(drop=True) for n in nodes}

    # V3: repair runs of any node (runner/dedicated/repairs.jsonl)
    runs = [json.loads(l) for l in open(os.path.join(CONF, "runner", arm, "repairs.jsonl")) if l.strip()]
    runs = [(float(r["start"]), float(r["end"])) for r in runs if r.get("event") == "end" and r.get("end")]
    R0 = np.array([r[0] for r in runs]); R1 = np.array([r[1] for r in runs])
    run_days = sorted(set(json.loads(l)["day"] for l in open(os.path.join(CONF, "runner", arm, "repairs.jsonl")) if l.strip()))

    def repair_mask(g):
        t0 = np.asarray(g, float) * 10.0
        t1 = t0 + 10.0
        return ((t0[:, None] < R1[None, :]) & (t1[:, None] > R0[None, :])).any(axis=1)

    # V4: load changes per node
    load_masks = {}
    change_stats = {}
    for n in nodes:
        d = iv_full[n]
        g = d["g"].to_numpy(float).astype(np.int64)
        x = d["x_req"].to_numpy(float)
        prev_ok = np.concatenate([[False], g[1:] == g[:-1] + 1])
        xp = np.concatenate([[np.nan], x[:-1]])
        with np.errstate(invalid="ignore", divide="ignore"):
            chg = prev_ok & np.isfinite(x) & np.isfinite(xp) & (xp > 0) & (np.abs(x / xp - 1.0) > LOAD_CHANGE)
        zero_prev = prev_ok & np.isfinite(x) & (x > 0) & (xp == 0)
        gmin = int(g.min())
        M = np.zeros(int(g.max()) - gmin + LOAD_MASK_ROWS + 1, bool)
        for off in range(LOAD_MASK_ROWS):
            M[g[chg] - gmin + off] = True
        load_masks[n] = (gmin, M)
        change_stats[n] = {"change_intervals": int(chg.sum()), "zero_previous_not_flagged": int(zero_prev.sum()), "rows": len(g)}

    def load_mask(node, g):
        gmin, M = load_masks[node]
        idx = np.asarray(g, float).astype(np.int64) - gmin
        out = np.zeros(len(idx), bool)
        ok = (idx >= 0) & (idx < len(M))
        out[ok] = M[idx[ok]]
        return out

    data = {}
    for fid in FIELDS:
        fm = model["arms"][arm][fid]
        v = next(x for x in FD.registry()[fid] if x.name == fm["variant"])
        part = v.parts[0]
        pm = fm["parts"][part.name]
        F = C.part_frame(ad, v, part, fm.get("coef"))
        ps = C.PartSet(F, v.kind, cfg, TRAIN, ALL, peer=v.peer, scope=v.scope, floor_rate=pm.get("floor_rate", 0.0))
        for u in list(ps.units):
            ps.point[u] = Curve.from_dict(pm["units"][u]["curve"])
        E = ps.residuals(ps.point, winsorise=False)
        models = {u: K.model_from_dict(d["model"]) for u, d in pm["units"].items()}
        units = {}
        for u in sorted(ps.units):
            U = ps.units[u]
            m = models[u]
            ok = np.isfinite(E[u]) & (U.bin >= 0)
            ell = K.count_increments(U.n, E[u], ok, m)
            mon, tgt = (u.split(">") + [u])[:2] if ">" in u else (u, u)
            units[u] = dict(g=U.g, day=U.day, n=U.n, mu0=E[u], ell=ell, h=m.h, k=m.h / LN10, model=m,
                            mask_rep=repair_mask(U.g), mask_load=load_mask(mon, U.g) | load_mask(tgt, U.g),
                            monitor=mon, target=tgt)
        data[fid] = dict(units=units, models=models, pm=pm, kind=v.kind, scope=v.scope)
        print(f"{fid}: {len(units)} units, {sum(len(x['g']) for x in units.values()):,} fa_set rows", flush=True)

    # ---------------------------------------------------------------- the masks' reach
    rep.append("## 1. What the masks remove (rows of the false-alarm set with a finite frozen increment)\n")
    mrows = []
    for fid in FIELDS:
        for days, label in ((TRAIN, "days 4–6"), (TEST, "days 7–10"), ([FAULT], "day 11")):
            tot = rep_n = load_n = both_n = 0
            for u, x in data[fid]["units"].items():
                sel = np.isin(x["day"], days) & np.isfinite(x["ell"])
                tot += int(sel.sum()); rep_n += int((sel & x["mask_rep"]).sum()); load_n += int((sel & x["mask_load"]).sum())
                both_n += int((sel & (x["mask_rep"] | x["mask_load"])).sum())
            mrows.append({"field": fid, "days": label, "exposure (frozen)": f(tot), "V3 repair mask": f"{rep_n:,} ({100 * rep_n / tot:.2f} %)",
                          "V4 load mask": f"{load_n:,} ({100 * load_n / tot:.2f} %)", "V5 either": f"{both_n:,} ({100 * both_n / tot:.2f} %)"})
            summary["fields"].setdefault(fid, {}).setdefault("mask_share", {})[label] = {
                "exposure": tot, "repair": rep_n, "load": load_n, "either": both_n}
    rep.append(md_table(mrows, ["field", "days", "exposure (frozen)", "V3 repair mask", "V4 load mask", "V5 either"]))
    rep.append(f"\nRepair runs: {len(runs)} `start`–`end` pairs on days {run_days[0]}–{run_days[-1]} (none on day 11), "
               f"{np.median(R1 - R0):.0f} s median, {(R1 - R0).sum() / 60:.1f} min in all. Load changes (> {LOAD_CHANGE:.0%} between "
               f"consecutive intervals of a node, all days): "
               + ", ".join(f"{n} {change_stats[n]['change_intervals']:,}" for n in nodes)
               + f"; intervals following an x_req of exactly 0 (not flagged by the rule): "
               + ", ".join(f"{n} {change_stats[n]['zero_previous_not_flagged']}" for n in nodes) + ".\n")
    summary["repair_runs"] = {"n": len(runs), "days": run_days, "median_s": float(np.median(R1 - R0)), "total_min": float((R1 - R0).sum() / 60)}
    summary["load_changes"] = change_stats

    # ---------------------------------------------------------------- replication of the registered files at the frozen threshold
    print("replicating the registered frozen-threshold results …", flush=True)
    mism = []
    at = an["attribution"]
    res_of = {fx: r for r, fs in at["resources"].items() for fx in fs}
    margin = float(at["margin"])

    def run_days_fn(fid, var: Variant, k_by_unit, days):
        """One CUSUM run per unit over the given days from G = 0; returns per-unit onsets (row indices into the day rows)."""
        out = {}
        for u, x in data[fid]["units"].items():
            sel = np.isin(x["day"], days)
            k = k_by_unit[u]
            e = var.ell(x, k, x["h"])[sel]
            phi = K.cusum_path(e) / LN10
            out[u] = dict(onsets=K.excursions(phi, k), exposure=int(np.isfinite(e).sum()), phi=phi, g=x["g"][sel], day=x["day"][sel],
                          ell=e, n=x["n"][sel], mu0=x["mu0"][sel], sel=sel)
        return out

    def fault_field(fid, var: Variant, k_by_unit, units, win):
        res = {"units": units, "field": fid}
        tds = []
        for u in units:
            x = data[fid]["units"][u]
            k = k_by_unit[u]
            h = k * LN10
            t = x["g"] * 10.0
            idx = np.flatnonzero(t >= win["base"][0])
            sl = slice(idx[0], None)
            e = var.ell(x, k, x["h"])[sl]
            path = K.cusum_path(e)
            tt = t[sl]
            after = np.flatnonzero((tt + 10.0 > win["onset"]) & (path >= h))
            td = float(tt[after[0]] + 10.0 - win["onset"]) if len(after) else float("inf")
            pre = np.flatnonzero(tt + 10.0 <= win["onset"])
            at_onset = bool(len(pre) and path[pre[-1]] >= h)
            infw = (tt + 10.0 > win["onset"]) & (tt < win["end"])
            exc = float((path[infw].max() - h) / LN10) if infw.any() else float("nan")
            alarm = bool(np.isfinite(td) and td <= win["end"] - win["onset"])
            censored = not np.isfinite(td) or td > win["censor"]
            masked_in_fault = int(np.sum(infw & ~np.isfinite(e)))
            res.setdefault("td_unit", {})[u] = {"td_s": None if at_onset or censored else td, "alarm_at_onset": at_onset,
                                                "alarm_in_fault": alarm and not at_onset, "max_excess_phi": exc,
                                                "masked_rows_in_fault_window": masked_in_fault}
            if not at_onset:
                tds.append(td if td <= win["censor"] else float("inf"))
        res["td_s"] = tds
        return res

    def attribute(rec):
        comp, alarm = {}, False
        for pn, fx in rec["fields"].items():
            r = res_of.get(fx.get("field", pn))
            if r is None:
                continue
            for u, x in (fx.get("td_unit") or {}).items():
                if x["alarm_at_onset"]:
                    continue
                alarm |= bool(x["alarm_in_fault"])
                e = x["max_excess_phi"]
                if e is not None and np.isfinite(e):
                    comp[r] = max(comp.get(r, -np.inf), e)
        named = None
        if alarm:
            order = sorted(comp.items(), key=lambda kv: -kv[1])
            top = order[0] if order else (None, -np.inf)
            second = order[1][1] if len(order) > 1 else -np.inf
            named = top[0] if top[0] is not None and top[1] - second >= margin else "unattributed"
        return alarm, comp, named

    frozen = Variant("frozen", None, False, False)
    k_frozen = {fid: {u: x["k"] for u, x in data[fid]["units"].items()} for fid in FIELDS}
    frozen_test = {}
    for fid in FIELDS:
        r = run_days_fn(fid, frozen, k_frozen[fid], TEST)
        fa = verdict["arms"][arm]["fields"][fid]["parts"][fid]["fa"]["per_unit_test"]
        for u, x in r.items():
            if len(x["onsets"]) != fa[u]["frozen_alarms"] or x["exposure"] != fa[u]["exposure"]:
                mism.append(f"{fid} {u}: {len(x['onsets'])}/{x['exposure']} vs verdict.json {fa[u]['frozen_alarms']}/{fa[u]['exposure']}")
        frozen_test[fid] = r
        # the vectorised search helpers against ktlib's on the same series
        for u, x in r.items():
            e = x["ell"]
            pv = path_vec(e) / LN10
            if not np.allclose(pv, x["phi"], atol=1e-6, rtol=0):
                mism.append(f"{fid} {u}: path_vec differs from cusum.cusum_path (max |Δφ| {np.max(np.abs(pv - x['phi'])):.2e})")
            for kk in (2.0, 3.0, k_frozen[fid][u], 20.0):
                if n_excursions(x["phi"], kk) != len(K.excursions(x["phi"], kk)):
                    mism.append(f"{fid} {u}: n_excursions differs from cusum.excursions at k = {kk}")
    for ep in episodes:
        rec = next(r for r in faults["episodes"] if r["n"] == ep["n"])
        arow = next(r for r in attribution["episodes"] if r["n"] == ep["n"])
        win = S._episode_windows(ep, cfg)
        for fid in FIELDS:
            ref = rec["fields"][fid]
            new = fault_field(fid, frozen, k_frozen[fid], ref["units"], win)
            for u in ref["units"]:
                for key in ("td_s", "alarm_at_onset", "alarm_in_fault", "max_excess_phi"):
                    xv, yv = new["td_unit"][u][key], ref["td_unit"][u][key]
                    same = (xv is None and yv is None) or (xv is not None and yv is not None and
                                                           (xv == yv or (isinstance(xv, float) and isinstance(yv, float) and
                                                                         ((math.isnan(xv) and math.isnan(yv)) or abs(xv - yv) <= 1e-6 * max(1.0, abs(yv))))))
                    if not same:
                        mism.append(f"ep {ep['n']} {fid} {u} {key}: {xv} vs faults.json {yv}")
        det, comp, named = attribute(rec)
        if arow["detected"] != det or (det and arow.get("named") != named):
            mism.append(f"ep {ep['n']}: attribution replica {det}/{named} vs attribution.json {arow['detected']}/{arow.get('named')}")
    rep.append("## 2. Replication of the registered files at the frozen threshold\n")
    rep.append("Before any variant is read: the frozen CUSUM on days 7–10 reproduces `verdict.json`'s per-unit alarms and exposure for "
               "F11 and LINKR, the fault-day `td_unit` records reproduce `faults.json` for both fields in all 22 episodes, the attribution "
               "rule reproduces `attribution.json`, and the vectorised search helpers agree with `cusum.cusum_path` / `cusum.excursions`: "
               + ("**identical**." if not mism else "**MISMATCHES**: " + "; ".join(mism)) + "\n")
    summary["replication_mismatches"] = mism
    assert not mism, mism

    # ---------------------------------------------------------------- the thresholds
    print("choosing thresholds on days 4–6 …", flush=True)
    rep.append("## 3. Thresholds from the training days (4–6) by the budget rule\n")
    chosen: dict = {}
    trows = []
    for fid in FIELDS:
        units = data[fid]["units"]
        summary["fields"][fid]["variants"] = {}
        for vn in JUDGED:
            var = Variant(vn, *VARIANTS[vn])
            tr = {u: np.isin(x["day"], TRAIN) for u, x in units.items()}
            # training exposure after the masks (clipping removes nothing); the clip is applied per candidate k below
            e0 = {u: var.masked(x)[tr[u]] for u, x in units.items()}
            hf = {u: x["h"] for u, x in units.items()}
            exposure = int(sum(np.isfinite(e).sum() for e in e0.values()))
            allowed = int(math.floor(exposure / TARGET))
            kmax = max(float(np.nanmax(path_vec(e) / LN10)) for e in e0.values())      # the unclipped path bounds every clipped one
            if var.clip != "self":
                phis = {u: path_vec(var.clipped(e, float("nan"), hf[u])) / LN10 for u, e in e0.items()}
            kmax = max(kmax, 2.0)
            ks = np.round(np.arange(2.0, kmax + 1.0 + a.k_step, a.k_step), 1)
            counts = np.zeros(len(ks), int)
            for i, kk in enumerate(ks):
                if var.clip == "self":
                    counts[i] = sum(n_excursions(path_vec(var.clipped(e, kk, hf[u])) / LN10, kk) for u, e in e0.items())
                else:
                    counts[i] = sum(n_excursions(p, kk) for p in phis.values())
            meets = counts <= allowed
            if not meets.any():
                k_star = float(ks[-1] + a.k_step)
                first = len(ks)
            else:
                first = int(np.argmax(meets))
                k_star = float(ks[first])
            non_mono = [float(ks[i]) for i in range(first + 1, len(ks)) if not meets[i]]
            # the unit-level count at k* (ktlib's functions)
            per_unit = {}
            for u, x in units.items():
                e = var.ell(x, k_star, x["h"])[tr[u]]
                per_unit[u] = len(K.excursions(K.cusum_path(e) / LN10, k_star))
            k_by_unit = {u: k_star for u in units}
            assert sum(per_unit.values()) <= allowed, (fid, vn, k_star, per_unit, allowed)   # ktlib's count at k* agrees with the search
            # the frozen k's training alarms under this variant, for scale
            tr_frozen = sum(len(K.excursions(K.cusum_path(var.ell(x, x["k"], x["h"])[tr[u]]) / LN10, x["k"])) for u, x in units.items())
            chosen[(fid, vn)] = dict(k=k_star, allowed=allowed, exposure=exposure, count=int(sum(per_unit.values())), per_unit=per_unit,
                                     non_monotone=non_mono, grid=list(zip([float(x) for x in ks], [int(c) for c in counts])),
                                     k_by_unit=k_by_unit, train_alarms_at_frozen_k=tr_frozen)
            grid_pick = {int(round(kk)): int(c) for kk, c in zip(ks, counts) if abs(kk - round(kk)) < 1e-9 and (kk <= 20 or int(round(kk)) % 10 == 0)}
            trows.append({"field": fid, "variant": vn, "training exposure": f(exposure), "allowed excursions": allowed, "k": f"{k_star:.1f}",
                          "excursions at k": int(sum(per_unit.values())), "frozen k": f"{np.mean([x['k'] for x in units.values()]):.2f}",
                          "training alarms at the frozen k under this variant": tr_frozen,
                          "excursions at k = 3 / 10 / 20 / 50": " / ".join(str(grid_pick.get(kk, "")) for kk in (3, 10, 20, 50)),
                          "non-monotone above k": "none" if not non_mono else f"{len(non_mono)} values ({non_mono[0]:.1f}–{non_mono[-1]:.1f})"})
            summary["fields"][fid]["variants"][vn] = {"k": k_star, "allowed": allowed, "training_exposure": exposure,
                                                     "training_excursions_at_k": int(sum(per_unit.values())), "per_unit_training": per_unit,
                                                     "non_monotone_k": non_mono, "train_alarms_at_frozen_k": tr_frozen,
                                                     "grid_integer_k": {str(kk): c for kk, c in grid_pick.items()}}
            print(f"  {fid} {vn}: exposure {exposure:,} allowed {allowed} -> k = {k_star:.1f} (count {sum(per_unit.values())})", flush=True)
    rep.append(md_table(trows, ["field", "variant", "training exposure", "allowed excursions", "k", "excursions at k", "frozen k",
                                "training alarms at the frozen k under this variant", "excursions at k = 3 / 10 / 20 / 50", "non-monotone above k"]))
    rep.append("\nV2's clip is `k ln 10 / 3` for the candidate k itself; V2f (for information) clips at the frozen `h / 3` of each unit. "
               "\"Non-monotone above k\" lists candidate thresholds above the chosen one whose count exceeds the allowed number.\n")

    # ---------------------------------------------------------------- days 7-10
    print("judging days 7–10 …", flush=True)
    rep.append("## 4. Days 7–10 at each variant's k: alarms, rate per pair-week, against the budget\n")
    jrows = []
    for fid in FIELDS:
        units = data[fid]["units"]
        n_units = len(units)
        for vn in ["frozen"] + JUDGED:
            var = Variant(vn, *VARIANTS[vn])
            kb = k_frozen[fid] if vn == "frozen" else chosen[(fid, vn)]["k_by_unit"]
            r = run_days_fn(fid, var, kb, TEST)
            alarms = sum(len(x["onsets"]) for x in r.values())
            exposure = sum(x["exposure"] for x in r.values())
            per_day = {d: int(sum(np.isin(x["day"][x["onsets"]], [d]).sum() for x in r.values())) for d in TEST}
            rate = alarms / exposure * IPW if exposure else float("nan")
            allowed_test = exposure / TARGET
            per_unit = {u: len(x["onsets"]) for u, x in r.items()}
            worst = max(per_unit.items(), key=lambda kv: kv[1])
            # alarm rows
            arows = []
            for u, x in r.items():
                mon = units[u]["monitor"]
                tt = iv_full[mon].set_index("g").reindex(x["g"])
                for i in x["onsets"]:
                    arows.append({"unit": u, "g": int(x["g"][i]), "day": int(x["day"][i]), "t0_utc": utc(float(x["g"][i]) * 10.0),
                                  "seg": tt["seg"].iloc[i], "level_pct": tt["level_pct"].iloc[i], "transient": bool(tt["transient"].iloc[i]),
                                  "in_repair": bool(tt["in_repair"].iloc[i]),
                                  "s_since_step": float(x["g"][i] * 10.0 - float(tt["step_start"].iloc[i])) if pd.notna(tt["step_start"].iloc[i]) else np.nan,
                                  "n": float(x["n"][i]), "mu0": float(x["mu0"][i]), "phi_onset": float(x["phi"][i]), "k": kb[u]})
            A = pd.DataFrame(arows)
            A.to_csv(os.path.join(a.out, f"alarms_{vn}_{fid}.csv"), index=False)
            tr_share = float(A["transient"].mean()) if len(A) else float("nan")
            k_txt = f"{np.mean(list(kb.values())):.2f}" if vn == "frozen" else f"{list(kb.values())[0]:.1f}"
            jrows.append({"field": fid, "variant": vn, "k": k_txt, "alarms": alarms, "exposure": f(exposure),
                          "per day 7/8/9/10": " / ".join(str(per_day[d]) for d in TEST),
                          "per pair-week": f(rate, 3), "× budget": f(rate / BUDGET, 1), "budget allows over this exposure": f(allowed_test, 2),
                          "units with an alarm": f"{sum(1 for v in per_unit.values() if v)} of {n_units}",
                          "worst unit": f"{worst[0]} ({worst[1]})" if worst[1] else "—",
                          "share in a step transient": f"{100 * tr_share:.0f} %" if len(A) else "—"})
            summary["fields"][fid]["variants"].setdefault(vn, {}).update({
                "test_alarms": alarms, "test_exposure": exposure, "per_pair_week": rate, "factor_vs_budget": rate / BUDGET,
                "budget_allows": allowed_test, "per_day": per_day, "per_unit_test": per_unit, "transient_share": tr_share})
            print(f"  {fid} {vn}: {alarms} alarms over {exposure:,} ({rate / BUDGET:.1f}x budget)", flush=True)
    rep.append(md_table(jrows, ["field", "variant", "k", "alarms", "exposure", "per day 7/8/9/10", "per pair-week", "× budget",
                                "budget allows over this exposure", "units with an alarm", "worst unit", "share in a step transient"]))
    rep.append("\n`frozen` is the registered detector (verdict.json's line), for scale. The budget's 1/9 per pair-week equals one alarm per "
               f"{TARGET:,.0f} intervals, so over days 7–10 it allows the number in the 'budget allows' column; any variant with more alarms "
               "than that is over budget, and '× budget' says by how much.\n")

    # ---------------------------------------------------------------- day 11
    print("judging the 22 fault episodes …", flush=True)
    rep.append("## 5. The 22 fault episodes of day 11 at each variant's k\n")
    rep.append("F11's and LINKR's records are recomputed as `_fault_field` does with the variant's increments and k; the episode's T_D "
               "(judged fields / any field) follows `_episode_td` and the named resource the attribution rule, with every other field's "
               "record as frozen (`faults.json`). LINKR's T_D is the earliest of its five monitor links below threshold at onset. "
               "'masked' counts rows without evidence inside the fault window on the faulted node's F11 CUSUM (V4's own effect on the fault).\n")
    ep_summary = {}
    net_rows, other_rows = [], []
    for ep in sorted(episodes, key=lambda e: (e["fault"] != "net", e["n"])):
        rec = next(r for r in faults["episodes"] if r["n"] == ep["n"])
        arow = next(r for r in attribution["episodes"] if r["n"] == ep["n"])
        win = S._episode_windows(ep, cfg)
        node = ep["node"]
        det_f, comp_f, named_f = attribute(rec)
        row = {"ep": ep["n"], "fault": ep["fault"], "load": ep["level_pct"], "node": node, "injected": arow["injected"],
               "frozen: F11 T_D / LINKR T_D": f"{td_txt(rec['fields']['F11']['td_unit'][node]['td_s'])} / "
                                              f"{td_txt(min([x['td_s'] for x in rec['fields']['LINKR']['td_unit'].values() if x['td_s'] is not None], default=None))}",
               "frozen: episode T_D judged / any": f"{td_txt(rec['td']['judged_s'])} / {td_txt(rec['td']['any_s'])} ({rec['td']['any_field'] or '—'})",
               "frozen: named": f"{arow.get('named', '—')}{' ✓' if arow.get('correct') else (' ✗' if arow.get('detected') else '')}"}
        ep_summary[ep["n"]] = {"fault": ep["fault"], "load": ep["level_pct"], "node": node, "injected": arow["injected"],
                               "frozen": {"td_judged": rec["td"]["judged_s"], "td_any": rec["td"]["any_s"], "any_field": rec["td"]["any_field"],
                                          "named": arow.get("named"), "detected": arow["detected"], "correct": arow.get("correct")},
                               "variants": {}}
        for vn in JUDGED:
            var = Variant(vn, *VARIANTS[vn])
            rec2 = copy.deepcopy(rec)
            for fid in FIELDS:
                rec2["fields"][fid] = fault_field(fid, var, chosen[(fid, vn)]["k_by_unit"], rec["fields"][fid]["units"], win)
            td_new = S._episode_td(rec2, cfg)
            det_n, comp_n, named_n = attribute(rec2)
            f11 = rec2["fields"]["F11"]["td_unit"][node]
            lk = [x["td_s"] for x in rec2["fields"]["LINKR"]["td_unit"].values() if x["td_s"] is not None]
            named_txt = f"{named_n if det_n else '—'}{' ✓' if det_n and named_n == arow['injected'] else (' ✗' if det_n else '')}"
            row[f"{vn}: F11 / LINKR T_D"] = (f"{td_txt(f11['td_s']) if not f11['alarm_at_onset'] else 'at onset'} / {td_txt(min(lk, default=None))}"
                                             + (f" [masked {f11['masked_rows_in_fault_window']}]" if f11["masked_rows_in_fault_window"] else ""))
            row[f"{vn}: episode T_D / named"] = f"{td_txt(td_new['judged_s'])} / {td_txt(td_new['any_s'])} ({td_new['any_field'] or '—'}); {named_txt}"
            ep_summary[ep["n"]]["variants"][vn] = {
                "f11_td": f11["td_s"], "f11_at_onset": f11["alarm_at_onset"], "f11_excess": f11["max_excess_phi"], "f11_masked_rows": f11["masked_rows_in_fault_window"],
                "linkr_td_min": min(lk, default=None), "linkr_alarms": int(sum(1 for x in rec2["fields"]["LINKR"]["td_unit"].values() if x["alarm_in_fault"])),
                "td_judged": td_new["judged_s"], "td_any": td_new["any_s"], "any_field": td_new["any_field"], "detected": det_n, "named": named_n,
                "correct": bool(det_n and named_n == arow["injected"]), "network_component": comp_n.get("network"),
                "changed_named": (named_n if det_n else None) != (arow.get("named") if arow["detected"] else None),
                "changed_detected": det_n != det_f}
        (net_rows if ep["fault"] == "net" else other_rows).append(row)
    cols_net = ["ep", "fault", "load", "node", "injected", "frozen: F11 T_D / LINKR T_D", "frozen: episode T_D judged / any", "frozen: named"]
    for vn in ["V1", "V2", "V3", "V4", "V5"]:
        cols_net += [f"{vn}: F11 / LINKR T_D", f"{vn}: episode T_D / named"]
    rep.append("### The four network faults\n")
    rep.append(md_table(net_rows, cols_net))
    rep.append("\n### The other 18 episodes\n")
    rep.append(md_table(other_rows, cols_net))
    # a compact per-variant summary over the 22
    rep.append("\n### Summary over the 22 episodes\n")
    srows = []
    for vn in JUDGED:
        ch_named = sum(1 for e in ep_summary.values() if e["variants"][vn]["changed_named"])
        ch_det = sum(1 for e in ep_summary.values() if e["variants"][vn]["changed_detected"])
        correct = sum(1 for e in ep_summary.values() if e["variants"][vn]["correct"])
        correct_f = sum(1 for e in ep_summary.values() if e["frozen"]["correct"])
        net = [e for e in ep_summary.values() if e["fault"] == "net"]
        net_td = [e["variants"][vn]["f11_td"] for e in net]
        net_td_f = [e["frozen"]["td_judged"] for e in net]
        masked = sum(e["variants"][vn]["f11_masked_rows"] for e in ep_summary.values())
        srows.append({"variant": vn, "F11 k / LINKR k": f"{chosen[('F11', vn)]['k']:.1f} / {chosen[('LINKR', vn)]['k']:.1f}",
                      "episodes detected (frozen)": f"{sum(1 for e in ep_summary.values() if e['variants'][vn]['detected'])} ({sum(1 for e in ep_summary.values() if e['frozen']['detected'])})",
                      "named correctly (frozen)": f"{correct} ({correct_f})", "named resource changed": ch_named, "detected changed": ch_det,
                      "net faults: F11 T_D (frozen judged T_D)": "; ".join(f"{td_txt(x)} ({td_txt(y)})" for x, y in zip(net_td, net_td_f)),
                      "F11 rows masked in fault windows (22 episodes)": masked})
        summary["fields"].setdefault("episodes", {})[vn] = {"changed_named": ch_named, "changed_detected": ch_det, "correct": correct,
                                                             "net_f11_td": net_td, "masked_rows": masked}
    rep.append(md_table(srows, ["variant", "F11 k / LINKR k", "episodes detected (frozen)", "named correctly (frozen)", "named resource changed",
                                "detected changed", "net faults: F11 T_D (frozen judged T_D)", "F11 rows masked in fault windows (22 episodes)"]))
    summary["episodes"] = ep_summary

    # ---------------------------------------------------------------- the eight largest training excursions per variant (what sets k)
    rep.append("\n## 6. What sets each k: the largest training-day excursions under each variant (F11)\n")
    for vn in JUDGED:
        var = Variant(vn, *VARIANTS[vn])
        kk = chosen[("F11", vn)]["k"]
        top = []
        for u, x in data["F11"]["units"].items():
            tr = np.isin(x["day"], TRAIN)
            e = var.ell(x, kk, x["h"])[tr]
            phi = K.cusum_path(e) / LN10
            g = x["g"][tr]
            tt = iv_full[u].set_index("g")
            # excursions at k = 3 for the listing, their peak
            on = K.excursions(phi, 3.0)
            for i in on:
                j = i
                while j + 1 < len(phi) and phi[j + 1] >= 2.0:
                    j += 1
                pk = int(i + np.argmax(phi[i:j + 1]))
                r0 = tt.loc[g[i]] if g[i] in tt.index else None
                top.append({"node": u, "day": int(x["day"][tr][i]), "onset (UTC)": utc(g[i] * 10.0), "peak φ": float(phi[pk]), "rows ≥ 2": j - i + 1,
                            "seg": r0["seg"] if r0 is not None else "", "s since step": f(float(g[i] * 10.0 - r0["step_start"]), 0) if r0 is not None and pd.notna(r0["step_start"]) else "",
                            "in a repair run": bool(x["mask_rep"][tr][i]), "load-masked": bool(x["mask_load"][tr][i])})
        top = sorted(top, key=lambda r: -r["peak φ"])[:6]
        for r in top:
            r["peak φ"] = f(r["peak φ"], 1)
        rep.append(f"### {vn} (k = {kk:.1f}): the six largest excursions at k = 3 on days 4–6\n")
        rep.append(md_table(top, ["node", "day", "onset (UTC)", "peak φ", "rows ≥ 2", "seg", "s since step", "in a repair run", "load-masked"]))
        rep.append("")

    summary["seconds"] = time.time() - t_start
    open(os.path.join(a.out, "report.md"), "w").write("\n".join(rep) + "\n")
    json.dump(summary, open(os.path.join(a.out, "summary.json"), "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("\n".join(rep))
    print(f"\ndone in {time.time() - t_start:.0f} s -> {a.out}")


if __name__ == "__main__":
    main()
