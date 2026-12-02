#!/usr/bin/env python3
"""EXPLORE-14 (killtest/results/confirm/explore/PLAN-14-16.md §3, Part A): three changes on the frozen curves.
Exploratory, decides nothing. ktlib, the frozen model, the stage files and the archive are read only.

    killtest/.venv/bin/python sigphi/tests/x14_frozen_curves.py --out sigphi/tests/out/explore-14

A0  F7-rel at a counted-alarm threshold: rule R0 (EXPLORE-11's budget rule on days 4-6) with one k for the signal and
    one k per unit for information; alarms on days 7-10; the four disk-delay episodes; the 22 episodes with the deployed
    set reduced to F11 and LINKR at EXPLORE-11's V1 thresholds and F7-rel at the pooled k.
A1  Peer-adjusted counts for F11: r_i(g) = (sum_{j!=i} n_j + a) / (sum_{j!=i} mu0_j + a), a = 5, over the other nodes
    with a finite increment in g (fewer than 3: r = 1); mu0'_i = mu0_i max(1, r_i); increments by
    cusum.count_increments(n, mu0', ok, model); threshold by R0; with and without V3's repair mask, beside V1 and V3.
A2  Evidence cap and time to trust: one continuous CUSUM per unit from the first row of day 7 to the end of day 11,
    uncapped and capped at G <= (k + 5) ln 10, for F11 (V1, V3, A1) and F7-rel (A0).

Replication first (PLAN §2): the frozen thresholds on days 7-10 against verdict.json (F11 518, F7 95, LINKR 579, per
unit, with exposure), every td_unit record of faults.json for the three fields in the 22 episodes, attribution.json,
and EXPLORE-11's k (F11 V1 166.3, V3 41.2; LINKR V1 41.4) with its day-7-10 and network-fault numbers
(tables/x11_summary.json). The script stops if any differs.

Writes <out>/report.md, <out>/summary.json, <out>/alarms_<variant>_<field>.csv and <out>/a2_spans.csv.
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
CONT = TEST + [FAULT]                      # A2's continuous run: the first row of day 7 to the end of day 11
FIELDS = ["F11", "LINKR", "F7"]
# F11's variants: name -> (peer-adjusted expected count, repair mask, mu0 floored inside the peer sum)
F11_VARIANTS = {"V1": (False, False, False), "V3": (False, True, False),
                "A1": (True, False, False), "A1m": (True, True, False),
                "A1f": (True, False, True)}      # A1f: for information only (the other reading of mu0_j, see report)
A_PEER = 5.0
PEER_MIN_A1 = 3
CAP_EXTRA = 5.0
NET_EPS, DDELAY_EPS = [1, 5, 11, 14], [2, 7, 12, 16]
X11 = {"F11": {"V1": 166.3, "V3": 41.2}, "LINKR": {"V1": 41.4}}     # the registered exploration's k (EXPLORE-11 §2)
EXPECT_FROZEN = {"F11": 518, "F7": 95}
EXPECT_F7_UNITS = {"d01": 37, "d02": 4, "d03": 0, "d04": 24, "d05": 30, "d06": 0}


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


# ---------------------------------------------------------------- vectorised path and excursion count (search only; as x11)
def path_vec(ell: np.ndarray) -> np.ndarray:
    ell = np.asarray(ell, float)
    fin = np.isfinite(ell)
    out = np.zeros(len(ell))
    if fin.any():
        s = np.concatenate([[0.0], np.cumsum(ell[fin])])
        g = s[1:] - np.minimum.accumulate(s)[1:]
        out[fin] = g
        idx = np.where(fin, np.arange(len(ell)), -1)
        idx = np.maximum.accumulate(idx)
        out = np.where(idx >= 0, out[np.maximum(idx, 0)], 0.0)
    return out


def n_excursions(phi: np.ndarray, k: float) -> int:
    a = phi >= k
    b = phi < k - 1.0
    idx = np.flatnonzero(a | b)
    if len(idx) == 0:
        return 0
    typ = a[idx]
    prev = np.concatenate([[False], typ[:-1]])
    return int(np.sum(typ & ~prev))


def path_capped(ell: np.ndarray, cap: float) -> np.ndarray:
    """cusum.cusum_path with the evidence capped: G_g = min(cap, max(0, G_{g-1} + l_g)); a NaN increment holds G."""
    out = np.empty(len(ell))
    g = 0.0
    for i, x in enumerate(np.asarray(ell, float).tolist()):
        if x == x:
            g = g + x
            if g < 0.0:
                g = 0.0
            elif g > cap:
                g = cap
        out[i] = g
    return out


def spans(phi: np.ndarray, k: float) -> list[tuple[int, int | None]]:
    """Suspected spans as cusum.excursions defines them: (onset row, re-arm row or None if never below k - 1)."""
    out = []
    on = None
    for i, p in enumerate(np.asarray(phi, float).tolist()):
        if on is None and p >= k:
            on = i
        elif on is not None and p < k - 1.0:
            out.append((on, i))
            on = None
    if on is not None:
        out.append((on, None))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "sigphi", "tests", "out", "explore-14"))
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
    x11 = json.load(open(os.path.join(CONF, "explore", "tables", "x11_summary.json")))
    episodes = [json.loads(l) for l in open(os.path.join(CONF, "faults", "faults.jsonl")) if l.strip()]
    episodes = sorted([e for e in episodes if e.get("event") == "episode"], key=lambda e: e["n"])
    EP = {e["n"]: e for e in episodes}
    an = cfg["analysis"]
    TARGET = KC.target_arl(cfg)
    IPW = KC.intervals_per_week(cfg)
    BUDGET = float(an["target_fa_per_pair_week"]) / float(an["n_cusums_per_pair"])
    arm = "dedicated"
    summary: dict = {"target_arl": TARGET, "intervals_per_week": IPW, "budget_per_pair_week_per_cusum": BUDGET,
                     "model_sha256": open(os.path.join(WORK, "frozen", "model.sha256")).read().split()[0],
                     "a_peer": A_PEER, "peer_min_a1": PEER_MIN_A1, "cap_extra_phi": CAP_EXTRA}
    rep: list[str] = []
    rep.append("# EXPLORE-14 (Part A): three changes on the frozen curves — results\n")
    rep.append(f"Generated {utc(time.time())} UTC by `sigphi/tests/x14_frozen_curves.py`. Exploratory, decides nothing. Frozen model "
               f"SHA-256 `{summary['model_sha256'][:8]}…`; ktlib read only. Plan: `killtest/results/confirm/explore/PLAN-14-16.md` §3.\n")
    rep.append(f"Rule R0: one alarm per {TARGET:,.0f} intervals per CUSUM ({BUDGET:.4f} per pair-week); k the smallest value (steps of "
               f"{a.k_step}, upward from 2.0) whose training-day (4–6) excursion count does not exceed floor(training exposure / "
               f"{TARGET:,.0f}). Judged on days 7–10 (one run from the first row of day 7) and on day 11's 22 episodes "
               f"(each from its baseline start).\n")

    # ---------------------------------------------------------------- data
    print("loading the archive (days 4–11) …", flush=True)
    ad = C.ArmData(WORK, cfg, arm, days=ALL)
    nodes = list(ad.iv)
    iv_full = {n: load_intervals(WORK, n).sort_values("g").reset_index(drop=True) for n in nodes}

    runs = [json.loads(l) for l in open(os.path.join(CONF, "runner", arm, "repairs.jsonl")) if l.strip()]
    runs = [(float(r["start"]), float(r["end"])) for r in runs if r.get("event") == "end" and r.get("end")]
    R0s = np.array([r[0] for r in runs]); R1s = np.array([r[1] for r in runs])

    def repair_mask(g):
        t0 = np.asarray(g, float) * 10.0
        t1 = t0 + 10.0
        return ((t0[:, None] < R1s[None, :]) & (t1[:, None] > R0s[None, :])).any(axis=1)

    data = {}
    n_bins = None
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
        n_bins = ps.n_bins
        units = {}
        for u in sorted(ps.units):
            U = ps.units[u]
            m = models[u]
            ok = np.isfinite(E[u]) & ps.knee_ok(u, fm["knee"]) & (U.bin >= 0)
            mon, tgt = (u.split(">") + [u])[:2] if ">" in u else (u, u)
            x = dict(g=U.g, day=U.day, t=U.g * 10.0, bin=U.bin, ok=ok, h=m.h, k=m.h / LN10, model=m, kind=v.kind,
                     mask_rep=repair_mask(U.g), monitor=mon, target=tgt)
            if v.kind == "count":
                x.update(n=U.n, mu0=E[u], ell=K.count_increments(U.n, E[u], ok, m))
            else:
                x.update(e=E[u])
            units[u] = x
        data[fid] = dict(units=units, kind=v.kind, scope=v.scope, variant=v.name, peer=v.peer, knee=fm["knee"])
        print(f"{fid} ({v.name}, {v.kind}): {len(units)} units, {sum(len(x['g']) for x in units.values()):,} fa_set rows", flush=True)
    assert data["F7"]["variant"] == "peer" and data["F7"]["knee"] is None, data["F7"]

    # ---------------------------------------------------------------- A1's expected count (computed here, read after replication)
    f11 = data["F11"]["units"]
    f11_nodes = sorted(f11)
    allg = np.unique(np.concatenate([x["g"] for x in f11.values()]))
    pos = {u: np.searchsorted(allg, f11[u]["g"]) for u in f11_nodes}
    Nm = np.zeros((len(f11_nodes), len(allg))); Mm = np.zeros_like(Nm); Mfl = np.zeros_like(Nm)
    FIN = np.zeros(Nm.shape, bool)
    for i, u in enumerate(f11_nodes):
        x = f11[u]
        fin = np.isfinite(x["ell"])                                  # a finite increment in g (frozen expected count)
        FIN[i, pos[u]] = fin
        Nm[i, pos[u]] = np.where(fin, x["n"], 0.0)
        Mm[i, pos[u]] = np.where(fin, x["mu0"], 0.0)
        Mfl[i, pos[u]] = np.where(fin, np.maximum(x["mu0"], x["model"].mu_min), 0.0)
    cnt = FIN.sum(axis=0)
    for i, u in enumerate(f11_nodes):
        x = f11[u]
        pc = (cnt - FIN[i])[pos[u]]
        pn = (Nm.sum(axis=0) - Nm[i])[pos[u]]
        for key, MM in (("", Mm), ("_f", Mfl)):
            pmu = (MM.sum(axis=0) - MM[i])[pos[u]]
            r = np.where(pc >= PEER_MIN_A1, (pn + A_PEER) / (pmu + A_PEER), 1.0)
            ratio = np.maximum(1.0, r)
            x["r" + key] = r
            x["ratio" + key] = ratio
            x["ell_a1" + key] = K.count_increments(x["n"], x["mu0"] * ratio, x["ok"], x["model"])
        x["peers"] = pc
    # self-check of the peer sums against a row-by-row computation (300 rows per node, fixed seed)
    rng = np.random.default_rng(14)
    lookup = {u: dict(zip(f11[u]["g"].tolist(), range(len(f11[u]["g"])))) for u in f11_nodes}
    for u in f11_nodes:
        x = f11[u]
        for i in rng.choice(len(x["g"]), 300, replace=False):
            sn = sm = 0.0; c = 0
            for v in f11_nodes:
                j = lookup[v].get(float(x["g"][i])) if v != u else None
                if j is not None and np.isfinite(f11[v]["ell"][j]):
                    sn += f11[v]["n"][j]; sm += f11[v]["mu0"][j]; c += 1
            want = (sn + A_PEER) / (sm + A_PEER) if c >= PEER_MIN_A1 else 1.0
            assert c == x["peers"][i] and abs(want - x["r"][i]) <= 1e-9 * max(1.0, want), (u, i, want, x["r"][i], c, x["peers"][i])

    def inc(fid, vn, u, idx):
        """Increments of unit u on the rows idx (ascending row indices) under variant vn; one CUSUM run's input."""
        x = data[fid]["units"][u]
        if x["kind"] == "cont":
            return K.cont_increments(x["e"][idx], x["bin"][idx], x["ok"][idx], x["g"][idx], x["model"], n_bins)
        adj, rm, fl = F11_VARIANTS[vn] if fid == "F11" and vn in F11_VARIANTS else (False, False, False)
        e = (x["ell_a1_f"] if fl else x["ell_a1"])[idx].copy() if adj else x["ell"][idx].copy()
        if rm:
            e[x["mask_rep"][idx]] = np.nan
        return e

    def rows_of(fid, u, days):
        return np.flatnonzero(np.isin(data[fid]["units"][u]["day"], days))

    def run_days(fid, vn, kmap, days):
        out = {}
        for u, x in data[fid]["units"].items():
            idx = rows_of(fid, u, days)
            e = inc(fid, vn, u, idx)
            phi = K.cusum_path(e) / LN10
            out[u] = dict(onsets=K.excursions(phi, kmap[u]), exposure=int(np.isfinite(e).sum()), phi=phi, idx=idx, ell=e,
                          g=x["g"][idx], day=x["day"][idx])
        return out

    def fault_field(fid, vn, kmap, units, win):
        """stages._fault_field's td_unit record (td_rule below_at_onset) with the variant's increments and k."""
        res = {"units": units, "field": fid}
        tds = []
        for u in units:
            x = data[fid]["units"][u]
            h = kmap[u] * LN10
            i0 = np.flatnonzero(x["t"] >= win["base"][0])
            idx = np.arange(i0[0], len(x["t"]))
            e = inc(fid, vn, u, idx)
            path = K.cusum_path(e)
            tt = x["t"][idx]
            after = np.flatnonzero((tt + 10.0 > win["onset"]) & (path >= h))
            td = float(tt[after[0]] + 10.0 - win["onset"]) if len(after) else float("inf")
            pre = np.flatnonzero(tt + 10.0 <= win["onset"])
            at_onset = bool(len(pre) and path[pre[-1]] >= h)
            infw = (tt + 10.0 > win["onset"]) & (tt < win["end"])
            exc = float((path[infw].max() - h) / LN10) if infw.any() else float("nan")
            alarm = bool(np.isfinite(td) and td <= win["end"] - win["onset"])
            censored = not np.isfinite(td) or td > win["censor"]
            res.setdefault("td_unit", {})[u] = {"td_s": None if at_onset or censored else td, "alarm_at_onset": at_onset,
                                                "alarm_in_fault": alarm and not at_onset, "max_excess_phi": exc}
            if not at_onset:
                tds.append(td if td <= win["censor"] else float("inf"))
        res["td_s"] = tds
        return res

    at = an["attribution"]
    res_of = {fx: r for r, fs in at["resources"].items() for fx in fs}
    margin = float(at["margin"])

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

    def r0_search(ells: dict):
        """Rule R0 on the given training-run increments (unit -> array): k, the allowed number, the grid."""
        exposure = int(sum(np.isfinite(e).sum() for e in ells.values()))
        allowed = int(math.floor(exposure / TARGET))
        phis = {u: path_vec(e) / LN10 for u, e in ells.items()}
        kmax = max(2.0, max(float(np.max(p)) if len(p) else 0.0 for p in phis.values()))
        ks = np.round(np.arange(2.0, kmax + 1.0 + a.k_step, a.k_step), 1)
        counts = np.array([sum(n_excursions(p, kk) for p in phis.values()) for kk in ks], int)
        meets = counts <= allowed
        first = int(np.argmax(meets)) if meets.any() else len(ks)
        k_star = float(ks[first]) if meets.any() else float(ks[-1] + a.k_step)
        non_mono = [float(ks[i]) for i in range(first + 1, len(ks)) if not meets[i]]
        per_unit = {u: len(K.excursions(K.cusum_path(e) / LN10, k_star)) for u, e in ells.items()}   # ktlib's own count at k*
        assert sum(per_unit.values()) <= allowed, (k_star, per_unit, allowed)
        grid = {int(round(kk)): int(c) for kk, c in zip(ks, counts) if abs(kk - round(kk)) < 1e-9}
        peak = {u: float(np.max(p)) if len(p) else 0.0 for u, p in phis.items()}
        return dict(k=k_star, allowed=allowed, exposure=exposure, count=int(sum(per_unit.values())), per_unit=per_unit,
                    non_monotone=non_mono, grid=grid, peak_phi=peak)

    def train_ells(fid, vn):
        return {u: inc(fid, vn, u, rows_of(fid, u, TRAIN)) for u in data[fid]["units"]}

    def grid_txt(g):
        return " / ".join(str(g.get(kk, 0)) for kk in (3, 10, 20, 50))

    # ---------------------------------------------------------------- 1. replication
    print("replicating the registered numbers …", flush=True)
    mism = []
    k_frozen = {fid: {u: x["k"] for u, x in data[fid]["units"].items()} for fid in FIELDS}
    frozen_test = {}
    rrows = []
    for fid in FIELDS:
        r = run_days(fid, "frozen", k_frozen[fid], TEST)
        part = list(verdict["arms"][arm]["fields"][fid]["parts"])[0]
        fa = verdict["arms"][arm]["fields"][fid]["parts"][part]["fa"]["per_unit_test"]
        for u, x in r.items():
            if len(x["onsets"]) != fa[u]["frozen_alarms"] or x["exposure"] != fa[u]["exposure"]:
                mism.append(f"{fid} {u}: {len(x['onsets'])}/{x['exposure']} vs verdict.json {fa[u]['frozen_alarms']}/{fa[u]['exposure']}")
            pv = path_vec(x["ell"]) / LN10
            if not np.allclose(pv, x["phi"], atol=1e-6, rtol=0):
                mism.append(f"{fid} {u}: path_vec differs from cusum.cusum_path")
            for kk in (2.0, 3.0, k_frozen[fid][u], 20.0):
                if n_excursions(x["phi"], kk) != len(K.excursions(x["phi"], kk)):
                    mism.append(f"{fid} {u}: n_excursions differs from cusum.excursions at k = {kk}")
                if len(spans(x["phi"], kk)) != len(K.excursions(x["phi"], kk)) or \
                        [s[0] for s in spans(x["phi"], kk)] != list(K.excursions(x["phi"], kk)):
                    mism.append(f"{fid} {u}: spans differs from cusum.excursions at k = {kk}")
            if not np.array_equal(path_capped(x["ell"], float("inf")), K.cusum_path(x["ell"])):
                mism.append(f"{fid} {u}: path_capped(inf) differs from cusum.cusum_path")
        frozen_test[fid] = r
        tot = sum(len(x["onsets"]) for x in r.values()); expo = sum(x["exposure"] for x in r.values())
        if fid in EXPECT_FROZEN and tot != EXPECT_FROZEN[fid]:
            mism.append(f"{fid}: {tot} frozen alarms on days 7–10, expected {EXPECT_FROZEN[fid]}")
        rrows.append({"field": fid, "frozen alarms days 7–10": tot, "exposure": f(expo),
                      "per unit": ", ".join(f"{u} {len(x['onsets'])}" for u, x in r.items()) if fid != "LINKR" else "(30 links)",
                      "verdict.json": "identical per unit" })
        summary.setdefault("replication", {})[fid] = {"frozen_alarms": tot, "exposure": expo,
                                                      "per_unit": {u: len(x["onsets"]) for u, x in r.items()}}
    got = {u: len(x["onsets"]) for u, x in frozen_test["F7"].items()}
    if got != EXPECT_F7_UNITS:
        mism.append(f"F7 per unit {got} vs the plan's {EXPECT_F7_UNITS}")
    for ep in episodes:
        rec = next(r for r in faults["episodes"] if r["n"] == ep["n"])
        arow = next(r for r in attribution["episodes"] if r["n"] == ep["n"])
        win = S._episode_windows(ep, cfg)
        for fid in FIELDS:
            ref = rec["fields"][fid]
            new = fault_field(fid, "frozen", k_frozen[fid], ref["units"], win)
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

    # EXPLORE-11's rule and numbers
    chosen: dict = {}
    for fid, vn in (("F11", "V1"), ("F11", "V3"), ("LINKR", "V1")):
        c = r0_search(train_ells(fid, vn))
        chosen[(fid, vn)] = c
        ref = x11["fields"][fid]["variants"][vn]
        if abs(c["k"] - X11[fid][vn]) > 1e-9 or abs(c["k"] - ref["k"]) > 1e-9 or c["exposure"] != ref["training_exposure"] \
                or c["allowed"] != ref["allowed"]:
            mism.append(f"{fid} {vn}: k {c['k']} exposure {c['exposure']} allowed {c['allowed']} vs x11 {ref['k']} "
                        f"{ref['training_exposure']} {ref['allowed']}")
        kmap = {u: c["k"] for u in data[fid]["units"]}
        r = run_days(fid, vn, kmap, TEST)
        tot = sum(len(x["onsets"]) for x in r.values()); expo = sum(x["exposure"] for x in r.values())
        if tot != ref["test_alarms"] or expo != ref["test_exposure"]:
            mism.append(f"{fid} {vn}: days 7–10 {tot}/{expo} vs x11 {ref['test_alarms']}/{ref['test_exposure']}")
        c.update(test=r, test_alarms=tot, test_exposure=expo, kmap=kmap)
        if fid == "F11":
            for n in NET_EPS:
                ff = fault_field("F11", vn, kmap, [EP[n]["node"]], S._episode_windows(EP[n], cfg))
                td = ff["td_unit"][EP[n]["node"]]["td_s"]
                ref_td = x11["episodes"][str(n)]["variants"][vn]["f11_td"]
                if td is None or ref_td is None or abs(td - ref_td) > 1e-6:
                    mism.append(f"ep {n} F11 {vn}: T_D {td} vs x11 {ref_td}")
    rep.append("## 1. Replication (before any variant is read)\n")
    rep.append(md_table(rrows, ["field", "frozen alarms days 7–10", "exposure", "per unit", "verdict.json"]))
    rep.append("\nThe frozen CUSUMs on days 7–10 reproduce `verdict.json`'s per-unit alarms and exposure for F11, LINKR and F7 "
               "(peer-relative); the fault-day `td_unit` records reproduce `faults.json` for the three fields in all 22 episodes; the "
               "attribution rule reproduces `attribution.json`; rule R0 gives "
               + ", ".join(f"{fid} {vn} k = {chosen[(fid, vn)]['k']:.1f}" for fid, vn in chosen)
               + " with EXPLORE-11's training exposure, day-7–10 alarms and exposure, and the four network faults' F11 T_D under V1 "
                 "and V3 (`tables/x11_summary.json`); the vectorised helpers and the capped path with an infinite cap agree with "
                 "`cusum.cusum_path` / `cusum.excursions`: "
               + ("**identical**." if not mism else "**MISMATCHES**: " + "; ".join(mism)) + "\n")
    summary["replication_mismatches"] = mism
    summary["replication"]["x11_k"] = {f"{fid}/{vn}": chosen[(fid, vn)]["k"] for fid, vn in chosen}
    if mism:
        open(os.path.join(a.out, "report.md"), "w").write("\n".join(rep) + "\n")
        json.dump(summary, open(os.path.join(a.out, "summary.json"), "w"), indent=1, default=str)
        print("\n".join(rep))
        raise SystemExit("replication failed: stop (PLAN §2)")
    print("replication identical", flush=True)

    # ---------------------------------------------------------------- helpers for the judged parts
    def judge_test(fid, vn, kmap, label):
        r = run_days(fid, vn, kmap, TEST)
        units = data[fid]["units"]
        alarms = sum(len(x["onsets"]) for x in r.values())
        exposure = sum(x["exposure"] for x in r.values())
        per_day = {d: int(sum((x["day"][x["onsets"]] == d).sum() for x in r.values())) for d in TEST}
        per_unit = {u: len(x["onsets"]) for u, x in r.items()}
        rate = alarms / exposure * IPW if exposure else float("nan")
        arows = []
        for u, x in r.items():
            tt = iv_full[units[u]["monitor"]].set_index("g").reindex(x["g"])
            for i in x["onsets"]:
                arows.append({"unit": u, "g": int(x["g"][i]), "day": int(x["day"][i]), "t0_utc": utc(float(x["g"][i]) * 10.0),
                              "seg": tt["seg"].iloc[i], "level_pct": tt["level_pct"].iloc[i], "transient": bool(tt["transient"].iloc[i]),
                              "in_repair": bool(tt["in_repair"].iloc[i]),
                              "s_since_step": float(x["g"][i] * 10.0 - float(tt["step_start"].iloc[i])) if pd.notna(tt["step_start"].iloc[i]) else np.nan,
                              "phi_onset": float(x["phi"][i]), "k": kmap[u]})
        A = pd.DataFrame(arows)
        A.to_csv(os.path.join(a.out, f"alarms_{label}_{fid}.csv"), index=False)
        return dict(alarms=alarms, exposure=exposure, per_day=per_day, per_unit=per_unit, per_pair_week=rate,
                    factor_vs_budget=rate / BUDGET, budget_allows=exposure / TARGET,
                    transient_share=float(A["transient"].mean()) if len(A) else None,
                    in_repair_share=float(A["in_repair"].mean()) if len(A) else None, rows=arows)

    def largest_training(fid, vn, n_top=6):
        top = []
        for u, x in data[fid]["units"].items():
            idx = rows_of(fid, u, TRAIN)
            phi = K.cusum_path(inc(fid, vn, u, idx)) / LN10
            g = x["g"][idx]
            tt = iv_full[x["monitor"]].set_index("g")
            for i in K.excursions(phi, 3.0):
                j = i
                while j + 1 < len(phi) and phi[j + 1] >= 2.0:
                    j += 1
                pk = int(i + np.argmax(phi[i:j + 1]))
                r0 = tt.loc[g[i]] if g[i] in tt.index else None
                top.append({"unit": u, "day": int(x["day"][idx][i]), "onset (UTC)": utc(g[i] * 10.0), "peak φ": float(phi[pk]),
                            "rows ≥ 2": j - i + 1, "seg": r0["seg"] if r0 is not None else "",
                            "load %": r0["level_pct"] if r0 is not None else "",
                            "s since step": f(float(g[i] * 10.0 - r0["step_start"]), 0) if r0 is not None and pd.notna(r0["step_start"]) else "",
                            "transient": bool(r0["transient"]) if r0 is not None else "",
                            "in a repair run": bool(x["mask_rep"][idx][i])})
        top = sorted(top, key=lambda r: -r["peak φ"])[:n_top]
        for r in top:
            r["peak φ"] = round(r["peak φ"], 1)
        return top

    TOPCOLS = ["unit", "day", "onset (UTC)", "peak φ", "rows ≥ 2", "seg", "load %", "s since step", "transient", "in a repair run"]

    # ---------------------------------------------------------------- 2. A0
    print("A0: F7-rel at a counted-alarm threshold …", flush=True)
    f7u = data["F7"]["units"]
    tr7 = train_ells("F7", "A0")
    c7 = r0_search(tr7)
    k_pool = c7["k"]
    per_unit_k = {u: r0_search({u: tr7[u]}) for u in f7u}
    kmap_pool = {u: k_pool for u in f7u}
    kmap_unit = {u: per_unit_k[u]["k"] for u in f7u}
    j_fro = judge_test("F7", "frozen", k_frozen["F7"], "frozen")
    j_pool = judge_test("F7", "A0", kmap_pool, "A0")
    j_unit = judge_test("F7", "A0", kmap_unit, "A0u")
    tr_frozen = {u: len(K.excursions(K.cusum_path(tr7[u]) / LN10, f7u[u]["k"])) for u in f7u}
    rep.append("## 2. A0: F7-rel at a counted-alarm threshold\n")
    rep.append(f"Training exposure (days 4–6, finite increments, six units) {c7['exposure']:,}; allowed excursions {c7['allowed']}; "
               f"**pooled k = {k_pool:.1f}** ({c7['count']} training excursions at k; excursions at k = 3 / 10 / 20 / 50: "
               f"{grid_txt(c7['grid'])}; non-monotone above k: {'none' if not c7['non_monotone'] else c7['non_monotone']}). "
               f"The frozen per-unit k (h / ln 10) are {min(f7u[u]['k'] for u in f7u):.2f}–{max(f7u[u]['k'] for u in f7u):.2f}.\n")
    urows = []
    for u in f7u:
        pu = per_unit_k[u]
        urows.append({"unit": u, "frozen k": f"{f7u[u]['k']:.2f}", "training exposure": f(pu["exposure"]),
                      "training alarms at the frozen k": tr_frozen[u], "largest training φ": f"{c7['peak_phi'][u]:.1f}",
                      "per-unit k (R0, allowed 0)": f"{pu['k']:.1f}", "training excursions at k = 3 / 10 / 20 / 50": grid_txt(pu["grid"]),
                      "days 7–10 exposure": f(frozen_test["F7"][u]["exposure"]),
                      "days 7–10 alarms: frozen k": j_fro["per_unit"][u], f"pooled k {k_pool:.1f}": j_pool["per_unit"][u],
                      "per-unit k": j_unit["per_unit"][u]})
    urows.append({"unit": "all", "frozen k": "", "training exposure": f(c7["exposure"]), "training alarms at the frozen k": sum(tr_frozen.values()),
                  "largest training φ": f"{max(c7['peak_phi'].values()):.1f}", "per-unit k (R0, allowed 0)": "",
                  "training excursions at k = 3 / 10 / 20 / 50": grid_txt(c7["grid"]), "days 7–10 exposure": f(j_pool["exposure"]),
                  "days 7–10 alarms: frozen k": j_fro["alarms"], f"pooled k {k_pool:.1f}": j_pool["alarms"], "per-unit k": j_unit["alarms"]})
    rep.append(md_table(urows, list(urows[0])))
    rep.append("")
    jr = []
    for lab, j in (("frozen k", j_fro), (f"pooled k {k_pool:.1f}", j_pool), ("per-unit k", j_unit)):
        jr.append({"threshold": lab, "alarms": j["alarms"], "exposure": f(j["exposure"]),
                   "per day 7/8/9/10": " / ".join(str(j["per_day"][d]) for d in TEST), "per pair-week": f(j["per_pair_week"], 3),
                   "× budget": f(j["factor_vs_budget"], 1), "budget allows over this exposure": f(j["budget_allows"], 2),
                   "share in a step transient": "—" if j["transient_share"] is None else f"{100 * j['transient_share']:.0f} %"})
    rep.append(md_table(jr, list(jr[0])))
    rep.append("\n### What sets k: the six largest training-day excursions of F7-rel (listed at k = 3, days 4–6)\n")
    top7 = largest_training("F7", "A0")
    rep.append(md_table(top7, TOPCOLS))
    # the four disk-delay episodes
    drows = []
    a0_dd = {}
    for n in DDELAY_EPS:
        ep = EP[n]; node = ep["node"]; win = S._episode_windows(ep, cfg)
        rec = next(r for r in faults["episodes"] if r["n"] == n)
        ff_p = fault_field("F7", "A0", kmap_pool, [node], win)["td_unit"][node]
        ff_u = fault_field("F7", "A0", kmap_unit, [node], win)["td_unit"][node]
        fr = rec["fields"]["F7"]["td_unit"][node]
        drows.append({"ep": n, "load": ep["level_pct"], "node": node, "frozen k": f"{f7u[node]['k']:.2f}", "frozen T_D (s)": td_txt(fr["td_s"]),
                      "frozen peak excess φ": f(fr["max_excess_phi"], 1),
                      f"pooled k {k_pool:.1f}: T_D (s)": "at onset" if ff_p["alarm_at_onset"] else td_txt(ff_p["td_s"]),
                      "pooled: peak excess φ": f(ff_p["max_excess_phi"], 1),
                      "per-unit k": f"{kmap_unit[node]:.1f}", "per-unit k: T_D (s)": "at onset" if ff_u["alarm_at_onset"] else td_txt(ff_u["td_s"])})
        a0_dd[n] = {"node": node, "load": ep["level_pct"], "frozen_td": fr["td_s"], "pooled_td": ff_p["td_s"], "pooled_at_onset": ff_p["alarm_at_onset"],
                    "pooled_excess": ff_p["max_excess_phi"], "unit_k": kmap_unit[node], "unit_td": ff_u["td_s"], "unit_at_onset": ff_u["alarm_at_onset"]}
    rep.append("\n### The four disk-delay episodes (F7-rel on the faulted node, CUSUM from the baseline start)\n")
    rep.append(md_table(drows, list(drows[0])))
    # the per-interval gain inside the fault (expectation 1: the 3-sigma clip limits it)
    gain = {}
    for n in DDELAY_EPS:
        ep = EP[n]; node = ep["node"]; x = f7u[node]
        idx = np.flatnonzero((x["t"] + 10.0 > ep["fault_start"]) & (x["t"] < ep["fault_end"]))
        e = inc("F7", "A0", node, np.arange(idx[0] - 1, idx[-1] + 1))[1:]
        gain[n] = {"mean_phi": float(np.nanmean(e) / LN10), "max_phi": float(np.nanmax(e) / LN10), "rows": int(np.isfinite(e).sum())}
    rep.append("\nPer-interval gain inside the fault window (φ per interval, mean / largest; the Huber clip at 3 bounds it at "
               "d (3 − d/2) / ln 10): " + "; ".join(f"ep {n} {gain[n]['mean_phi']:.2f} / {gain[n]['max_phi']:.2f} over {gain[n]['rows']} rows"
                                                    for n in DDELAY_EPS) + ".\n")
    # the 22 episodes with the deployed set reduced to F11, LINKR and F7-rel
    kV1 = {"F11": chosen[("F11", "V1")]["kmap"], "LINKR": chosen[("LINKR", "V1")]["kmap"], "F7": kmap_pool}
    erows, ep_sum = [], {}
    for ep in episodes:
        rec = next(r for r in faults["episodes"] if r["n"] == ep["n"])
        arow = next(r for r in attribution["episodes"] if r["n"] == ep["n"])
        win = S._episode_windows(ep, cfg)
        node = ep["node"]
        rec2 = {"fault": rec["fault"], "fields": {}}
        for fid, vn in (("F11", "V1"), ("LINKR", "V1"), ("F7", "A0")):
            rec2["fields"][fid] = fault_field(fid, vn, kV1[fid], rec["fields"][fid]["units"], win)
        td = S._episode_td(rec2, cfg)
        det, comp, named = attribute(rec2)
        x11r = rec2["fields"]["F11"]["td_unit"][node]; x7 = rec2["fields"]["F7"]["td_unit"][node]
        lk = [x["td_s"] for x in rec2["fields"]["LINKR"]["td_unit"].values() if x["td_s"] is not None]
        lk_al = int(sum(1 for x in rec2["fields"]["LINKR"]["td_unit"].values() if x["alarm_in_fault"]))
        correct = bool(det and named == arow["injected"])
        erows.append({"ep": ep["n"], "fault": ep["fault"], "load": ep["level_pct"], "node": node, "injected": arow["injected"],
                      "frozen full set: T_D judged / any (field)": f"{td_txt(rec['td']['judged_s'])} / {td_txt(rec['td']['any_s'])} ({rec['td']['any_field'] or '—'})",
                      "frozen full set: named": f"{arow.get('named', '—')}{' ✓' if arow.get('correct') else (' ✗' if arow.get('detected') else '')}",
                      "F11 T_D": "at onset" if x11r["alarm_at_onset"] else td_txt(x11r["td_s"]),
                      "LINKR T_D (links alarmed)": f"{td_txt(min(lk, default=None))} ({lk_al})",
                      "F7-rel T_D": "at onset" if x7["alarm_at_onset"] else td_txt(x7["td_s"]),
                      "reduced set: T_D judged / any (field)": f"{td_txt(td['judged_s'])} / {td_txt(td['any_s'])} ({td['any_field'] or '—'})",
                      "reduced set: detected": f(det), "reduced set: named": f"{named if det else '—'}{' ✓' if correct else (' ✗' if det else '')}"})
        ep_sum[ep["n"]] = {"fault": ep["fault"], "load": ep["level_pct"], "node": node, "injected": arow["injected"],
                           "frozen": {"td_judged": rec["td"]["judged_s"], "td_any": rec["td"]["any_s"], "any_field": rec["td"]["any_field"],
                                      "detected": arow["detected"], "named": arow.get("named"), "correct": arow.get("correct")},
                           "reduced": {"f11_td": x11r["td_s"], "f7_td": x7["td_s"], "linkr_td_min": min(lk, default=None), "linkr_alarms": lk_al,
                                       "td_judged": td["judged_s"], "td_any": td["any_s"], "any_field": td["any_field"], "detected": det,
                                       "named": named, "correct": correct, "components": comp,
                                       "f11_excess": x11r["max_excess_phi"], "f7_excess": x7["max_excess_phi"]}}
    rep.append(f"### The 22 episodes with the deployed set reduced to F11 (V1, k {chosen[('F11', 'V1')]['k']:.1f}), LINKR (V1, k "
               f"{chosen[('LINKR', 'V1')]['k']:.1f}) and F7-rel (A0, pooled k {k_pool:.1f})\n")
    rep.append(md_table(erows, list(erows[0])))
    n_det = sum(1 for e in ep_sum.values() if e["reduced"]["detected"]); n_cor = sum(1 for e in ep_sum.values() if e["reduced"]["correct"])
    n_det_f = sum(1 for e in ep_sum.values() if e["frozen"]["detected"]); n_cor_f = sum(1 for e in ep_sum.values() if e["frozen"]["correct"])
    claimed = NET_EPS + DDELAY_EPS
    rep.append(f"\nReduced set: {n_det} of 22 detected (frozen full set {n_det_f}), {n_cor} named correctly (frozen full set {n_cor_f}); "
               f"of the eight claimed faults {sum(1 for n in claimed if ep_sum[n]['reduced']['detected'])} detected and "
               f"{sum(1 for n in claimed if ep_sum[n]['reduced']['correct'])} named correctly; wrong or unattributed namings: "
               + (", ".join(f"ep {n} ({e['fault']}) → {e['reduced']['named']}" for n, e in ep_sum.items()
                            if e["reduced"]["detected"] and not e["reduced"]["correct"]) or "none") + ".\n")
    summary["A0"] = {"k_pooled": k_pool, "training_exposure": c7["exposure"], "allowed": c7["allowed"], "grid": c7["grid"],
                     "non_monotone": c7["non_monotone"], "peak_training_phi": c7["peak_phi"],
                     "per_unit_k": {u: per_unit_k[u]["k"] for u in f7u}, "frozen_k": {u: f7u[u]["k"] for u in f7u},
                     "train_alarms_at_frozen_k": tr_frozen,
                     "test": {lab: {k2: v2 for k2, v2 in j.items() if k2 != "rows"} for lab, j in (("frozen", j_fro), ("pooled", j_pool), ("per_unit", j_unit))},
                     "largest_training": top7, "ddelay": a0_dd, "fault_gain_phi": gain,
                     "episodes": ep_sum, "reduced_detected": n_det, "reduced_correct": n_cor}

    # ---------------------------------------------------------------- 3. A1
    print("A1: peer-adjusted counts for F11 …", flush=True)
    rep.append("## 3. A1: peer-adjusted counts for F11\n")
    rep.append(f"μ0′ = μ0 · max(1, r), r = (Σ peers' n + {A_PEER:g}) / (Σ peers' μ0 + {A_PEER:g}) over the other nodes with a finite "
               f"frozen increment in the interval (fewer than {PEER_MIN_A1}: r = 1); μ0 is the frozen expected count (curve rate × sent "
               "segments), floored at `mu_min` by `count_increments` as for every count field. A1m is A1 with V3's repair mask. A1f, for "
               "information only, floors each peer's μ0 at `mu_min` inside the sum (the other reading of μ0_j).\n")
    a1rows, a1 = [], {}
    for vn in ("V1", "V3", "A1", "A1m", "A1f"):
        c = chosen.get(("F11", vn)) or r0_search(train_ells("F11", vn))
        kmap = {u: c["k"] for u in f11}
        j = judge_test("F11", vn, kmap, vn)
        tds, exc = {}, {}
        for n in NET_EPS:
            node = EP[n]["node"]
            ff = fault_field("F11", vn, kmap, [node], S._episode_windows(EP[n], cfg))["td_unit"][node]
            tds[n] = None if ff["alarm_at_onset"] else ff["td_s"]; exc[n] = ff["max_excess_phi"]
        tr_fro = sum(len(K.excursions(K.cusum_path(e) / LN10, f11[u]["k"])) for u, e in train_ells("F11", vn).items())
        a1[vn] = dict(k=c["k"], exposure=c["exposure"], allowed=c["allowed"], grid=c["grid"], non_monotone=c["non_monotone"],
                      peak_training_phi=c["peak_phi"], train_alarms_at_frozen_k=tr_fro,
                      test={k2: v2 for k2, v2 in j.items() if k2 != "rows"}, net_td=tds, net_excess=exc, kmap=kmap)
        a1rows.append({"variant": vn + (" (information)" if vn == "A1f" else ""), "training exposure": f(c["exposure"]), "allowed": c["allowed"],
                       "k": f"{c['k']:.1f}", "training excursions at k = 3 / 10 / 20 / 50": grid_txt(c["grid"]),
                       "training alarms at the frozen k": tr_fro,
                       "non-monotone above k": "none" if not c["non_monotone"] else f"{len(c['non_monotone'])} values",
                       "days 7–10 alarms": j["alarms"], "exposure": f(j["exposure"]), "per day 7/8/9/10": " / ".join(str(j["per_day"][d]) for d in TEST),
                       "× budget": f(j["factor_vs_budget"], 1),
                       "net faults F11 T_D (s), ep 1 / 5 / 11 / 14": " / ".join(td_txt(tds[n]) for n in NET_EPS),
                       "peak excess φ, ep 1 / 5 / 11 / 14": " / ".join(f(exc[n], 0) for n in NET_EPS)})
    rep.append(md_table(a1rows, list(a1rows[0])))
    for vn in ("A1", "A1m"):
        rep.append(f"\n### {vn} (k = {a1[vn]['k']:.1f}): the six largest training-day excursions (listed at k = 3, days 4–6)\n")
        a1[vn]["largest_training"] = largest_training("F11", vn)
        rep.append(md_table(a1[vn]["largest_training"], TOPCOLS))
        if a1[vn]["test"]["alarms"]:
            rows = judge_test("F11", vn, a1[vn]["kmap"], vn)["rows"]
            rep.append(f"\n{vn}'s alarms on days 7–10: " + "; ".join(
                f"{r['unit']} day {r['day']} {r['t0_utc']} ({r['seg']}, {r['level_pct']} %, {f(r['s_since_step'], 0)} s since the step"
                f"{', transient' if r['transient'] else ''}{', in repair' if r['in_repair'] else ''})" for r in rows) + ".")
    # the ratio inside the fault windows, and on healthy days for scale
    qrows, ratio_sum = [], {}
    for n in NET_EPS:
        ep = EP[n]; node = ep["node"]; x = f11[node]
        infw = (x["t"] + 10.0 > ep["fault_start"]) & (x["t"] < ep["fault_end"]) & np.isfinite(x["ell"])
        peers_r = [float(np.mean(f11[v]["ratio"][(f11[v]["t"] + 10.0 > ep["fault_start"]) & (f11[v]["t"] < ep["fault_end"]) & np.isfinite(f11[v]["ell"])]))
                   for v in f11_nodes if v != node]
        own = float(np.sum(x["n"][infw]) / np.sum(x["mu0"][infw]))
        ratio_sum[n] = {"node": node, "rows": int(infw.sum()), "mean_ratio": float(np.mean(x["ratio"][infw])), "max_ratio": float(np.max(x["ratio"][infw])),
                        "mean_r_raw": float(np.mean(x["r"][infw])), "min_peers": int(np.min(x["peers"][infw])),
                        "own_n_over_mu0": own, "peers_mean_ratio": peers_r, "mean_ratio_floored_reading": float(np.mean(x["ratio_f"][infw]))}
        qrows.append({"ep": n, "load": ep["level_pct"], "faulted node": node, "rows": int(infw.sum()),
                      "mean μ0′/μ0 (faulted node)": f(ratio_sum[n]["mean_ratio"], 3), "largest": f(ratio_sum[n]["max_ratio"], 2),
                      "mean r before max(1, ·)": f(ratio_sum[n]["mean_r_raw"], 3), "fewest peers": ratio_sum[n]["min_peers"],
                      "faulted node's own n / μ0": f(own, 1),
                      "mean μ0′/μ0 on each peer": " / ".join(f"{v:.2f}" for v in peers_r)})
    rep.append("\n### μ0′/μ0 inside the four network fault windows\n")
    rep.append(md_table(qrows, list(qrows[0])))
    hrat = {}
    for days, lab in ((TRAIN, "days 4–6"), (TEST, "days 7–10")):
        vals = np.concatenate([x["ratio"][np.isin(x["day"], days) & np.isfinite(x["ell"])] for x in f11.values()])
        rep_rows = np.concatenate([x["ratio"][np.isin(x["day"], days) & np.isfinite(x["ell"]) & x["mask_rep"]] for x in f11.values()])
        hrat[lab] = {"mean": float(vals.mean()), "share_above_1": float((vals > 1).mean()), "p99": float(np.quantile(vals, 0.99)),
                     "max": float(vals.max()), "mean_in_repair_runs": float(rep_rows.mean()) if len(rep_rows) else None}
    rep.append("\nFor scale, μ0′/μ0 over all six nodes' rows with evidence: "
               + "; ".join(f"{lab}: mean {v['mean']:.3f}, above 1 in {100 * v['share_above_1']:.1f} % of rows, 99th percentile {v['p99']:.2f}, "
                           f"largest {v['max']:.1f}, mean inside repair runs {v['mean_in_repair_runs']:.2f}" for lab, v in hrat.items()) + ".\n")
    crit_k = a1["A1"]["k"] <= 60.0
    crit_td = all(a1["A1"]["net_td"][n] is not None and a1["A1"]["net_td"][n] <= 60.0 for n in NET_EPS)
    rep.append(f"**Criterion (PLAN §3, A1).** k without the repair mask at most 60: {a1['A1']['k']:.1f} → {'met' if crit_k else 'NOT met'}. "
               f"The four network faults detected within 60 s: {', '.join(td_txt(a1['A1']['net_td'][n]) for n in NET_EPS)} s → "
               f"{'met' if crit_td else 'NOT met'}. **A1 {'meets' if crit_k and crit_td else 'does NOT meet'} its criterion.** "
               f"(Under the A1f reading: k {a1['A1f']['k']:.1f}, T_D {', '.join(td_txt(a1['A1f']['net_td'][n]) for n in NET_EPS)} s.)\n")
    summary["A1"] = {vn: {k2: v2 for k2, v2 in d.items() if k2 != "kmap"} for vn, d in a1.items()}
    summary["A1"]["ratio_in_fault_windows"] = ratio_sum
    summary["A1"]["ratio_healthy"] = hrat
    summary["A1"]["criterion"] = {"k_at_most_60": crit_k, "net_faults_within_60s": crit_td, "met": bool(crit_k and crit_td)}

    # ---------------------------------------------------------------- 4. A2
    print("A2: evidence cap and time to trust …", flush=True)
    rep.append("## 4. A2: evidence cap and time to trust\n")
    rep.append(f"One continuous CUSUM per unit over the false-alarm-set rows of days 7–11 (from the first row of day 7, G = 0), uncapped "
               f"and capped at G ≤ (k + {CAP_EXTRA:g}) ln 10. Suspected = from an onset (φ ≥ k while armed) to the re-arm (φ < k − 1). "
               "Time to trust = from the fault's end to the end of the interval in which the faulted unit re-arms.\n")
    rep.append("The rows `F7 A0u` use A0's per-unit k (PLAN §3, A0: one k per unit, for information). They were added after the first "
               "run of this script (2 December, 23:24 UTC) showed that F7-rel at the pooled k is never suspected in a disk-delay "
               "episode, so its time to trust cannot be measured there; they are information only, and no criterion, branch or "
               "\"capped = uncapped\" statement below counts them.\n")
    a2_cfg = [("F11", "V1", a1["V1"]["kmap"], NET_EPS), ("F11", "V3", a1["V3"]["kmap"], NET_EPS), ("F11", "A1", a1["A1"]["kmap"], NET_EPS),
              ("F7", "A0", kmap_pool, DDELAY_EPS), ("F7", "A0u", kmap_unit, DDELAY_EPS)]
    INFO = {"F7/A0u"}
    a2: dict = {}
    trows, hrows, detrows, span_rows = [], [], [], []
    for fid, vn, kmap, eps in a2_cfg:
        units = data[fid]["units"]
        key = f"{fid}/{vn}"
        one_k = len(set(kmap.values())) == 1
        res = {"k": float(list(kmap.values())[0]) if one_k else dict(kmap), "faults": {}, "healthy": {}}
        k_txt = f"{list(kmap.values())[0]:.1f}" if one_k else "per unit"
        paths = {}
        for u, x in units.items():
            idx = rows_of(fid, u, CONT)
            e = inc(fid, vn, u, idx)
            k = kmap[u]
            paths[u] = dict(idx=idx, t=x["t"][idx], day=x["day"][idx], g=x["g"][idx], e=e,
                            unc=K.cusum_path(e) / LN10, cap=path_capped(e, (k + CAP_EXTRA) * LN10) / LN10)
        # days 7-10: onsets and suspected time
        for mode in ("unc", "cap"):
            ons = susp = susp_rows = open_at_end = 0
            per_unit = {}
            for u, p in paths.items():
                te = np.flatnonzero(np.isin(p["day"], TEST))
                last = te[-1]
                n_u = 0
                for on, off in spans(p[mode], kmap[u]):
                    if on > last:
                        continue
                    n_u += 1
                    end = last if off is None or off > last else off
                    open_at_end += int(off is None or off > last)
                    susp += (p["g"][end] - p["g"][on]) * 10.0
                    susp_rows += end - on
                    span_rows.append({"field": fid, "variant": vn, "mode": mode, "unit": u, "onset_utc": utc(p["t"][on]), "day": int(p["day"][on]),
                                      "rearm_utc": "" if off is None else utc(p["t"][off]), "suspected_s": (p["g"][end] - p["g"][on]) * 10.0,
                                      "clipped_at_day10_end": bool(off is None or off > last)})
                ons += n_u
                per_unit[u] = n_u
            res["healthy"][mode] = {"onsets": ons, "suspected_s": float(susp), "suspected_rows": int(susp_rows),
                                    "still_suspected_at_end_of_day_10": open_at_end, "per_unit": per_unit}
        # the judge run's own count at this k (the uncapped continuous run is the same run on days 7-10)
        jt = sum(len(x["onsets"]) for x in run_days(fid, vn, kmap, TEST).values())
        assert jt == res["healthy"]["unc"]["onsets"], (key, jt, res["healthy"]["unc"])
        hrows.append({"signal": fid, "variant": vn, "k": k_txt, "cap φ": "k + 5",
                      "onsets days 7–10: uncapped": res["healthy"]["unc"]["onsets"], "capped": res["healthy"]["cap"]["onsets"],
                      "suspected time days 7–10 (s): uncapped": f(res["healthy"]["unc"]["suspected_s"], 0),
                      "capped (s)": f(res["healthy"]["cap"]["suspected_s"], 0),
                      "still suspected at the end of day 10 (unc / cap)": f"{res['healthy']['unc']['still_suspected_at_end_of_day_10']} / "
                                                                         f"{res['healthy']['cap']['still_suspected_at_end_of_day_10']}"})
        for n in eps:
            ep = EP[n]; node = ep["node"]; win = S._episode_windows(ep, cfg)
            u = node
            p = paths[u]; k = kmap[u]
            restarted = fault_field(fid, vn, kmap, [u], win)["td_unit"][u]
            fr = {"restarted_td": restarted["td_s"], "restarted_at_onset": restarted["alarm_at_onset"]}
            later = [e2 for e2 in episodes if e2["node"] == node and e2["fault_start"] > ep["fault_end"]]
            for mode in ("unc", "cap"):
                phi = p[mode]; tt = p["t"]
                after = np.flatnonzero((tt + 10.0 > win["onset"]) & (phi >= k))
                td = float(tt[after[0]] + 10.0 - win["onset"]) if len(after) else float("inf")
                pre = np.flatnonzero(tt + 10.0 <= win["onset"])
                at_onset = bool(len(pre) and phi[pre[-1]] >= k)
                # the state machine's view: suspected (not re-armed) at onset
                sp = spans(phi, k)
                susp_at_onset = any(on <= pre[-1] and (off is None or off > pre[-1]) for on, off in sp) if len(pre) else False
                td_rec = None if at_onset or not np.isfinite(td) or td > win["censor"] else td
                i_end = np.flatnonzero(tt < win["end"])[-1]
                cur = [s for s in sp if s[0] <= i_end and (s[1] is None or s[1] > i_end)]
                phi_end = float(phi[i_end])
                if not cur:
                    trust, rearm_t, censored = None, None, False
                elif cur[0][1] is None:
                    trust, rearm_t, censored = float(tt[-1] + 10.0 - win["end"]), None, True
                else:
                    trust, rearm_t, censored = float(tt[cur[0][1]] + 10.0 - win["end"]), float(tt[cur[0][1]]), False
                    rows_to = cur[0][1] - i_end
                between = [e2["n"] for e2 in later if rearm_t is None and cur or (rearm_t is not None and e2["fault_start"] < rearm_t)] if cur else []
                peak = float(phi[(tt + 10.0 > win["onset"]) & (tt < win["end"])].max())
                b0 = np.flatnonzero(tt < win["base"][0])
                d11 = np.flatnonzero((p["day"] == FAULT) & (tt < win["base"][0]))
                fr[mode] = {"td": td_rec, "at_onset": at_onset, "suspected_at_onset": bool(susp_at_onset), "phi_at_fault_end": phi_end,
                            "phi_at_baseline_start": float(phi[b0[-1]]) if len(b0) else 0.0,
                            "phi_at_onset": float(phi[pre[-1]]) if len(pre) else 0.0,
                            "max_phi_day11_before_baseline": float(phi[d11].max()) if len(d11) else None,
                            "max_phi_day11_before_baseline_utc": utc(tt[d11[int(np.argmax(phi[d11]))]]) if len(d11) else None,
                            "peak_phi_in_fault": peak, "suspected_at_fault_end": bool(cur), "time_to_trust_s": trust, "censored_at_day_end": censored,
                            "rows_to_rearm": None if not cur or cur[0][1] is None else int(rows_to),
                            "mean_decrement_phi_per_row": None if not cur or cur[0][1] is None else float((phi_end - phi[cur[0][1]]) / max(rows_to, 1)),
                            "same_node_episodes_before_rearm": between}
            res["faults"][n] = fr

            def tt_txt(m):
                x = fr[m]
                if not x["suspected_at_fault_end"]:
                    return "not suspected at the fault's end"
                s = f"{x['time_to_trust_s']:,.0f} s ({x['time_to_trust_s'] / 60:.1f} min)"
                if x["censored_at_day_end"]:
                    s = "≥ " + s + " (still suspected at the end of day 11)"
                if x["same_node_episodes_before_rearm"]:
                    s += f" [ep {', '.join(str(i) for i in x['same_node_episodes_before_rearm'])} on the node before the re-arm]"
                return s

            def det_txt(m):
                x = fr[m]
                return "alarm at onset" if x["at_onset"] else td_txt(x["td"])
            trows.append({"signal": fid, "variant": vn + (" (information)" if key in INFO else ""), "k": f"{k:.1f}", "ep": n, "load": ep["level_pct"], "node": node,
                          "peak φ in the fault (uncapped)": f(fr["unc"]["peak_phi_in_fault"], 0), "φ at the fault's end (unc / cap)":
                              f"{fr['unc']['phi_at_fault_end']:,.0f} / {fr['cap']['phi_at_fault_end']:,.1f}",
                          "time to trust: uncapped": tt_txt("unc"),
                          "mean decrement, φ per row (uncapped)": f(fr["unc"]["mean_decrement_phi_per_row"], 2),
                          "time to trust: capped": tt_txt("cap")})
            same_cu = (fr["unc"]["td"] == fr["cap"]["td"]) and (fr["unc"]["at_onset"] == fr["cap"]["at_onset"])
            r_td = None if fr["restarted_at_onset"] else fr["restarted_td"]
            same_cr = (fr["cap"]["td"] is not None and r_td is not None and abs(fr["cap"]["td"] - r_td) < 1e-6) or (fr["cap"]["td"] is None and r_td is None and fr["cap"]["at_onset"] == fr["restarted_at_onset"])
            fr["capped_equals_uncapped"] = bool(same_cu); fr["capped_equals_restarted"] = bool(same_cr)
            detrows.append({"signal": fid, "variant": vn + (" (information)" if key in INFO else ""), "k": f"{k:.1f}", "ep": n, "node": node,
                            "T_D restarted at the baseline (s)": "alarm at onset" if fr["restarted_at_onset"] else td_txt(fr["restarted_td"]),
                            "continuous, uncapped (s)": det_txt("unc"), "continuous, capped (s)": det_txt("cap"),
                            "φ at the baseline start (unc / cap)": f"{fr['unc']['phi_at_baseline_start']:.1f} / {fr['cap']['phi_at_baseline_start']:.1f}",
                            "φ at onset (unc / cap)": f"{fr['unc']['phi_at_onset']:.1f} / {fr['cap']['phi_at_onset']:.1f}",
                            "capped = uncapped": f(same_cu), "capped = restarted": f(same_cr)})
        a2[key] = res
    rep.append("### Time from each claimed fault's end to re-arm\n")
    rep.append(md_table(trows, list(trows[0])))
    rep.append("\n### Days 7–10 under the cap: alarm onsets and suspected time\n")
    rep.append(md_table(hrows, list(hrows[0])))
    rep.append("\n### Detection times\n")
    rep.append(md_table(detrows, list(detrows[0])))
    all_cu = all(fr["capped_equals_uncapped"] for kk, r in a2.items() if kk not in INFO for fr in r["faults"].values())
    all_cr = all(fr["capped_equals_restarted"] for kk, r in a2.items() if kk not in INFO for fr in r["faults"].values())
    diff_cu = [f"{kk} ep {n}" for kk, r in a2.items() if kk not in INFO for n, fr in r["faults"].items() if not fr["capped_equals_uncapped"]]
    diff_cr = [f"{kk} ep {n}" for kk, r in a2.items() if kk not in INFO for n, fr in r["faults"].items() if not fr["capped_equals_restarted"]]
    per_var = {kk: all(fr["capped_equals_uncapped"] for fr in r["faults"].values()) for kk, r in a2.items()}
    rep.append(f"\nCapped against uncapped in the continuous run: {'every detection time unchanged' if all_cu else 'NOT all unchanged (' + ', '.join(diff_cu) + ')'}; "
               "per variant: " + ", ".join(f"{kk} {'unchanged' if v else 'changed'}" for kk, v in per_var.items()) + ". "
               f"Capped continuous against the CUSUM restarted at each baseline: {'every detection time unchanged' if all_cr else 'NOT all unchanged (' + ', '.join(diff_cr) + ')'}.\n")
    d01 = a2["F11/V1"]["faults"][1]["unc"]
    rep.append(f"Day 11's rows begin {utc(min(x['t'][x['day'] == FAULT].min() for x in f11.values()))} UTC, before episode 1's baseline "
               f"({utc(EP[1]['baseline_start'])}): in the continuous run d01's F11 (V1, uncapped) reaches φ {d01['max_phi_day11_before_baseline']:.1f} "
               f"at {d01['max_phi_day11_before_baseline_utc']} in those rows and stands at {d01['phi_at_onset']:.1f} at the onset.\n")
    summary["A2_detection_differences"] = {"capped_vs_uncapped": diff_cu, "capped_vs_restarted": diff_cr, "per_variant_capped_equals_uncapped": per_var}
    pd.DataFrame(span_rows).to_csv(os.path.join(a.out, "a2_spans.csv"), index=False)
    summary["A2"] = a2
    summary["A2_all_capped_equal_uncapped"] = bool(all_cu)
    summary["A2_all_capped_equal_restarted"] = bool(all_cr)

    summary["seconds"] = time.time() - t_start
    summary["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    rep.append(f"Run time {summary['seconds']:.0f} s, peak resident memory {summary['peak_rss_mb'] / 1024:.2f} GB.\n")
    open(os.path.join(a.out, "report.md"), "w").write("\n".join(rep) + "\n")
    json.dump(summary, open(os.path.join(a.out, "summary.json"), "w"), indent=1,
              default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("\n".join(rep))
    print(f"\ndone in {time.time() - t_start:.0f} s -> {a.out}")


if __name__ == "__main__":
    main()
