#!/usr/bin/env python3
"""EXPLORE-16 (killtest/results/confirm/explore/PLAN-14-16.md §5 C1, with the author's notes §12-§14): the dynamic
design, a walk-forward replay from a cold start on day 2 with no training days. Exploratory, decides nothing. ktlib,
the frozen model, the stage files and the archive are read only.

    P=killtest/.venv/bin/python; O=sigphi/tests/out/explore-16
    $P sigphi/tests/x16_walkforward.py prep      --out $O      # the archive on one grid (cache), once
    $P sigphi/tests/x16_walkforward.py replicate --out $O      # replication first; stops if anything differs
    $P sigphi/tests/x16_walkforward.py run       --out $O --W 8640 --m 1.25
    $P sigphi/tests/x16_walkforward.py scale     --out $O --W 8640 --m 1.25      # ordinary hourly curve movement
    $P sigphi/tests/x16_walkforward.py report    --out $O      # the tables of all runs

The design (PLAN §5 C1), for F11 (retransmits per sent segment against packets per second, with EXPLORE-14's A1 peer
adjustment) and F7-rel (latency per I/O against I/Os per second, relative to peers), six nodes:

  window     a unit's last W trusted intervals: false-alarm-set rows valid for the signal (step transients kept, usable
             not consulted, §12) while the node has no judged signal in state S; a suspicion of the node that ends
             within 300 s is a mistake and its rows join afterwards, a longer one never does
  refit      every hour (360 intervals from the first interval of day 2): the curve by ktlib's fit_count / fit_cont
             called as the freeze calls them, rho and sigma by fit_ar1 / fit_scale_df on the window's (peer-relative)
             residuals, the overdispersion as CountFitter's moment estimate
  bins       host-independent: eleven equal-width bins over the window's 1st-99th percentile of ln x, rows beyond take
             the nearest end bin; passed to fit_cont, to sigma per bin and to mu0 per bin
  threshold  k = max(5, m x the largest phi of the window replayed through the refitted model), one k per signal (the
             maximum over units)
  state      G carries over a refit, phi is compared with the new k; evidence capped at G <= (k + 5) ln 10 (§13)
  cold start no evidence before a unit's first refit and only inside the learned range; alarms suppressed
             (calibrating) until the window holds 2,160 rows

Replication first (PLAN §2): with the frozen model's curves and thresholds and no refit, this script's own replay loop
reproduces verdict.json's alarms and exposure on days 7-10 for F11 and F7 per unit, faults.json's td_unit records for
both fields in the 22 episodes, and EXPLORE-14's comparators (A1 at k 24.6, A0 at k 183.3: onsets, suspected time,
detection times, time to trust, capped and uncapped; tables/x14_summary.json).
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import math
import os
import pickle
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
from ktlib.analysis.curves import Curve, fit_cont, fit_count  # noqa: E402

LN10 = math.log(10.0)
CONF = os.path.join(ROOT, "killtest", "results", "confirm")
WORK = os.path.join(CONF, "work")
ARM = "dedicated"
BURN, TRAIN, TEST, FAULT = [2, 3], [4, 5, 6], [7, 8, 9, 10], 11
ALL = BURN + TRAIN + TEST + [FAULT]
SIGS = ["F11", "F7"]
A_PEER, PEER_MIN_A1, CAP_EXTRA = 5.0, 3, 5.0            # EXPLORE-14's A1 and A2
REFIT_G = 360                                           # one hour of 10-s intervals
N_HBINS = 11                                            # host-independent bins
MIN_CAL = 2160                                          # calibrating until the window holds this many rows
MISTAKE_S = 300.0
K_MIN = 5.0
NET_EPS, DDELAY_EPS = [1, 5, 11, 14], [2, 7, 12, 16]
CLAIMED = {"F11": NET_EPS, "F7": DDELAY_EPS}
M_VALUES = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0]
K_A1, K_A0 = 24.6, 183.3                                # EXPLORE-14: the comparators' thresholds
GATE_TD_S = 600.0
DAYTXT = {"days_2_3": "2–3", "days_4_6": "4–6", "days_7_10": "7–10", "day_11": "11", "days_2_10": "2–10"}


def utc(t):
    return "" if t is None or not np.isfinite(t) else dt.datetime.fromtimestamp(float(t), dt.UTC).strftime("%Y-%m-%d %H:%M:%S")


def md_table(rows, cols=None):
    if not rows:
        return "(none)"
    cols = cols or list(rows[0])
    out = ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    return "\n".join(out)


def td_txt(x):
    return "none" if x is None or not np.isfinite(x) else f"{x:,.1f}"


def jdefault(o):
    if hasattr(o, "item"):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def path_vec(ell: np.ndarray) -> np.ndarray:
    """cusum.cusum_path, vectorised (checked against it in the replication)."""
    ell = np.asarray(ell, float)
    fin = np.isfinite(ell)
    out = np.zeros(len(ell))
    if fin.any():
        s = np.concatenate([[0.0], np.cumsum(ell[fin])])
        out[fin] = s[1:] - np.minimum.accumulate(s)[1:]
        idx = np.maximum.accumulate(np.where(fin, np.arange(len(ell)), -1))
        out = np.where(idx >= 0, out[np.maximum(idx, 0)], 0.0)
    return out


def run_path(ell, pres, g, in_s, k, cap, cal):
    """One unit's CUSUM over consecutive grid rows, with its state carried in and out. A row where the node has no
    false-alarm-set row is skipped (G and the state hold). A NaN increment holds G. G is capped at cap (natural-log
    units; inf = no cap). The alarm rule is cusum.excursions': onset at phi >= k while armed (not while calibrating),
    re-arm below k - 1. Returns phi per row, the state S per row after the row, G and S at the end."""
    n = len(ell)
    phi = np.empty(n)
    st = np.empty(n, bool)
    e = np.asarray(ell, float).tolist()
    pr = np.asarray(pres, bool).tolist()
    for j in range(n):
        if pr[j]:
            x = e[j]
            if x == x:
                g = g + x
                if g < 0.0:
                    g = 0.0
                elif g > cap:
                    g = cap
            p = g / LN10
            if in_s:
                if p < k - 1.0:
                    in_s = False
            elif p >= k and not cal:
                in_s = True
        phi[j] = g / LN10
        st[j] = in_s
    return phi, st, g, in_s


def spans_of(st: np.ndarray, pres: np.ndarray):
    """(onset row, re-arm row or None) of each run of S over the rows where the unit is present."""
    out = []
    on = None
    prev = False
    for j in np.flatnonzero(pres).tolist():
        s = bool(st[j])
        if s and not prev:
            on = j
        elif prev and not s:
            out.append((on, j))
            on = None
        prev = s
    if on is not None:
        out.append((on, None))
    return out


def hbins(lnx, lo, hi):
    """Host-independent bin: eleven equal-width bins over [lo, hi]; rows beyond take the nearest end bin (§12 point 4)."""
    lnx = np.asarray(lnx, float)
    if not (np.isfinite(lo) and np.isfinite(hi)) or hi <= lo:
        return np.zeros(lnx.shape, int)
    b = np.floor((np.where(np.isfinite(lnx), lnx, lo) - lo) / (hi - lo) * N_HBINS)
    return np.clip(b, 0, N_HBINS - 1).astype(int)


# ====================================================================== the archive on one grid
def prep(a) -> dict:
    cfg = KC.load(a.config)
    model = json.load(open(os.path.join(WORK, "frozen", "model.json")))
    ad = C.ArmData(WORK, cfg, ARM, days=ALL)
    nodes = sorted(ad.iv)
    D: dict = {"nodes": nodes, "frozen": {}}
    parts = {}
    for fid in SIGS:
        fm = model["arms"][ARM][fid]
        v = next(x for x in FD.registry()[fid] if x.name == fm["variant"])
        part = v.parts[0]
        pm = fm["parts"][part.name]
        assert fm["knee"] is None and len(v.parts) == 1, (fid, fm["knee"])
        F = C.part_frame(ad, v, part, fm.get("coef"))
        ps = C.PartSet(F, v.kind, cfg, TRAIN, ALL, peer=v.peer, scope=v.scope, floor_rate=pm.get("floor_rate", 0.0))
        for u in list(ps.units):
            ps.point[u] = Curve.from_dict(pm["units"][u]["curve"])
        E = ps.residuals(ps.point, winsorise=False)
        parts[fid] = (ps, E)
        D["frozen"][fid] = {"variant": v.name, "kind": v.kind, "peer": v.peer, "floor_rate": pm.get("floor_rate", 0.0),
                            "curves": [pm["units"][u]["curve"] for u in nodes], "models": [pm["units"][u]["model"] for u in nodes]}
    G = np.unique(np.concatenate([parts[f][0].units[u].g for f in SIGS for u in nodes]))
    N = len(G)
    D["G"] = G
    day = np.full(N, -1, int)
    pres = np.zeros((6, N), bool)
    Z = lambda fill=np.nan: np.full((6, N), fill)      # noqa: E731
    D.update(bin=np.full((6, N), -1, int), transient=np.zeros((6, N), bool), in_repair=np.zeros((6, N), bool),
             level=Z(), step_start=Z(), seg=np.full((6, N), "", dtype=object),
             v7=np.zeros((6, N), bool), lnx7=Z(), y7=Z(), z7=Z(), E7=Z(),
             v11=np.zeros((6, N), bool), lnx11=Z(), n11=Z(), w11=Z(), E11=Z())
    scope = {}
    for i, u in enumerate(nodes):
        U7, U11 = parts["F7"][0].units[u], parts["F11"][0].units[u]
        assert np.array_equal(U7.g, U11.g) and np.array_equal(U7.bin, U11.bin)
        p = np.searchsorted(G, U7.g)
        pres[i, p] = True
        assert np.all(day[p][day[p] >= 0] == U7.day[day[p] >= 0])
        day[p] = U7.day
        D["bin"][i, p] = U7.bin
        D["v7"][i, p] = U7.valid; D["lnx7"][i, p] = U7.lnx; D["y7"][i, p] = U7.y; D["z7"][i, p] = U7.z
        D["E7"][i, p] = parts["F7"][1][u]
        D["v11"][i, p] = U11.valid; D["lnx11"][i, p] = U11.lnx; D["n11"][i, p] = U11.n; D["w11"][i, p] = U11.w
        D["E11"][i, p] = parts["F11"][1][u]
        iv = ad.iv[u]
        fa = iv[iv["fa_set"]].sort_values("g")
        assert np.array_equal(fa["g"].to_numpy(float), U7.g)
        D["transient"][i, p] = fa["transient"].to_numpy(bool)
        D["in_repair"][i, p] = fa["in_repair"].to_numpy(bool)
        D["level"][i, p] = pd.to_numeric(fa["level_pct"], errors="coerce").to_numpy(float)
        D["step_start"][i, p] = pd.to_numeric(fa["step_start"], errors="coerce").to_numpy(float)
        D["seg"][i, p] = fa["seg"].astype(str).to_numpy()
        scope[u] = {int(d): {"rows": int(len(x)), "excluded": int(x["excluded"].sum()), "fa_set": int(x["fa_set"].sum()),
                             "fa_transient": int((x["fa_set"] & x["transient"]).sum()),
                             "usable": int(x["usable"].sum())} for d, x in iv.groupby("day")}
    D["present"], D["day"], D["scope"] = pres, day, scope
    D["n_bins_frozen"] = parts["F7"][0].n_bins
    D["peer_min"] = parts["F7"][0].peer_min
    os.makedirs(a.out, exist_ok=True)
    pickle.dump(D, open(os.path.join(a.out, "grid.pkl"), "wb"), protocol=4)
    print(f"grid: {N:,} intervals, days {sorted(set(day.tolist()))}, rows per node {pres.sum(axis=1).tolist()}", flush=True)
    return D


def load_grid(a) -> dict:
    p = os.path.join(a.out, "grid.pkl")
    return pickle.load(open(p, "rb")) if os.path.exists(p) else prep(a)


# ====================================================================== the replay loop
class Walk:
    """The replay loop, fixed (given curves, models and thresholds, no refit) or dynamic (PLAN §5 C1)."""

    def __init__(self, D, cfg, start, end, dynamic, W=None, m=None, cap=True, a1=True, k_fixed=None, sigs=SIGS):
        self.D, self.cfg, self.start, self.end, self.dynamic = D, cfg, int(start), int(end), dynamic
        self.W, self.m, self.cap, self.a1, self.sigs = W, m, cap, a1, list(sigs)
        an = cfg["analysis"]
        self.an = an
        self.G = D["G"]
        self.T = self.G * 10.0
        self.N = N = len(self.G)
        self.peer_min = int(D["peer_min"])
        self.delta0 = KC.delta0(cfg)
        self.st = {}
        for s in self.sigs:
            fz = D["frozen"][s]
            st = dict(curves=[None] * 6, models=[None] * 6, edges=[(np.nan, np.nan)] * 6, k=np.full(6, np.inf),
                      cal=np.zeros(6, bool), g=np.zeros(6), inS=np.zeros(6, bool),
                      ell=np.full((6, N), np.nan), phi=np.full((6, N), np.nan), S=np.zeros((6, N), bool),
                      krow=np.full((6, N), np.nan), calrow=np.zeros((6, N), bool))
            if not dynamic:
                st["curves"] = [Curve.from_dict(c) for c in fz["curves"]]
                st["models"] = [K.model_from_dict(m_) for m_ in fz["models"]]
                st["k"] = np.array([k_fixed[s][i] if k_fixed and s in k_fixed else st["models"][i].h / LN10 for i in range(6)], float)
            else:
                st["cal"][:] = True
            self.st[s] = st
        self.trusted = np.zeros((6, N), bool)
        self.open_on = [-1] * 6
        self.node_spans: list = []
        self.refits: list = []
        self.refit_row = np.full(N, -1, int)
        self.last_refit_at = -1
        self.fit_seconds = 0.0

    # ------------------------------------------------------------ values under given curves
    def own(self, s, curves, lo, hi):
        """F7: the node's own residual y - F(ln x, z); F11: its expected count, rate(ln x) x sent segments.
        NaN where the row is absent, invalid for the signal, the unit has no curve, or ln x is outside its range."""
        D = self.D
        out = np.full((6, hi - lo), np.nan)
        for i in range(6):
            c = curves[i]
            if c is None or not c.ok:
                continue
            if s == "F7":
                pred = c.predict(D["lnx7"][i, lo:hi], D["z7"][i, lo:hi])
                out[i] = np.where(D["v7"][i, lo:hi], D["y7"][i, lo:hi] - pred, np.nan)
            else:
                pred = c.predict(D["lnx11"][i, lo:hi])
                out[i] = np.where(D["v11"][i, lo:hi], pred * D["w11"][i, lo:hi], np.nan)
        return out

    def peer_rel(self, e):
        """checks.PartSet.peer_transform on the grid: the node's residual less the mean of the other nodes' finite
        residuals in the same interval; NaN with fewer than peer_min of them."""
        f = np.isfinite(e)
        ez = np.where(f, e, 0.0)
        acc = ez.sum(axis=0)[None, :] - ez
        cnt = f.sum(axis=0)[None, :] - f
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(cnt >= self.peer_min, e - acc / np.maximum(cnt, 1), np.nan)

    def a1_ratio(self, n, mu0, fin):
        """EXPLORE-14's A1: max(1, r), r = (sum of the peers' n + a) / (sum of the peers' mu0 + a) over the other
        nodes with a finite increment in the interval; r = 1 with fewer than 3. Also returns the number of peers."""
        nz = np.where(fin, n, 0.0)
        mz = np.where(fin, mu0, 0.0)
        pc = fin.sum(axis=0)[None, :] - fin
        pn = nz.sum(axis=0)[None, :] - nz
        pm = mz.sum(axis=0)[None, :] - mz
        r = np.where(pc >= PEER_MIN_A1, (pn + A_PEER) / (pm + A_PEER), 1.0)
        return np.maximum(1.0, r), pc

    def bins(self, s, edges, lo, hi):
        D = self.D
        if not self.dynamic:
            return D["bin"][:, lo:hi]
        lnx = D["lnx7" if s == "F7" else "lnx11"]
        return np.stack([hbins(lnx[i, lo:hi], *edges[i]) for i in range(6)])

    def values(self, s, curves, edges, lo, hi):
        """What the CUSUM of signal s sees on rows [lo, hi) under the given curves: F7 -> (peer-relative residual,
        bins, ok); F11 -> (expected count mu0, bins, ok, mu0' / mu0, peers)."""
        D = self.D
        o = self.own(s, curves, lo, hi)
        b = self.bins(s, edges, lo, hi)
        okx = (b >= 0)
        if s == "F7":
            e = self.peer_rel(o)
            return dict(e=e, bins=b, ok=np.isfinite(e) & okx)
        fin = np.isfinite(o) & np.isfinite(D["n11"][:, lo:hi]) & okx
        if self.a1:
            ratio, pc = self.a1_ratio(D["n11"][:, lo:hi], o, fin)
        else:
            ratio, pc = np.ones_like(o), np.zeros(o.shape, int)
        return dict(mu0=o, bins=b, ok=fin, ratio=ratio, peers=pc)

    def increments(self, s, curves, models, edges, lo, hi):
        D = self.D
        v = self.values(s, curves, edges, lo, hi)
        ell = np.full((6, hi - lo), np.nan)
        for i in range(6):
            m = models[i]
            if m is None:
                continue
            if s == "F7":
                ell[i] = K.cont_increments(v["e"][i], np.maximum(v["bins"][i], 0), v["ok"][i], self.G[lo:hi], m, N_HBINS)
            else:
                ell[i] = K.count_increments(D["n11"][i, lo:hi], v["mu0"][i] * v["ratio"][i], v["ok"][i], m)
        return ell, v

    # ------------------------------------------------------------ one hour under the models in force
    def advance(self, a, b):
        D = self.D
        lo = a - 1 if a > self.start else a           # one row back for the AR(1) innovation of row a
        for s in self.sigs:
            st = self.st[s]
            ell, _ = self.increments(s, st["curves"], st["models"], st["edges"], lo, b)
            ell = ell[:, a - lo:]
            st["ell"][:, a:b] = ell
            for i in range(6):
                k = float(st["k"][i])
                cap = (k + CAP_EXTRA) * LN10 if (self.cap and np.isfinite(k)) else float("inf")
                phi, sv, st["g"][i], st["inS"][i] = run_path(ell[i], D["present"][i, a:b], float(st["g"][i]), bool(st["inS"][i]),
                                                             k, cap, bool(st["cal"][i]))
                st["phi"][i, a:b] = phi
                st["S"][i, a:b] = sv
                st["krow"][i, a:b] = k
                st["calrow"][i, a:b] = st["cal"][i]
        # the node's state: any judged signal in S. A suspicion that ends within 300 s is a mistake: its rows are
        # trusted from its end on; a longer one's rows never are.
        for i in range(6):
            ns = np.zeros(b - a, bool)
            for s in self.sigs:
                ns |= self.st[s]["S"][i, a:b]
            pr = D["present"][i, a:b]
            on = self.open_on[i]
            for j in np.flatnonzero(pr).tolist():
                r = a + j
                if ns[j]:
                    if on < 0:
                        on = r
                else:
                    if on >= 0:
                        dur = (self.G[r] - self.G[on]) * 10.0
                        mistake = dur <= MISTAKE_S
                        if mistake:
                            self.trusted[i, on:r] = D["present"][i, on:r]
                        self.node_spans.append((i, on, r, dur, mistake))
                        on = -1
                    self.trusted[i, r] = True
            self.open_on[i] = on

    # ------------------------------------------------------------ the hourly refit (dynamic)
    def refit(self, a):
        D, an = self.D, self.an
        t0 = time.time()
        width, min_n, margin = an["bin_width_lnx"], an["min_intervals_per_curve_bin"], an["range_margin_frac"]
        rec = {"a": int(a), "t": float(self.T[a]) if a < self.N else float(self.T[-1] + 10.0), "sig": {}}
        for s in self.sigs:
            st = self.st[s]
            vkey, xkey = ("v7", "lnx7") if s == "F7" else ("v11", "lnx11")
            idxs = []
            for i in range(6):
                cand = np.flatnonzero(self.trusted[i, :a] & D[vkey][i, :a])
                idxs.append(cand[-self.W:])
            if all(len(x) == 0 for x in idxs):
                continue
            edges, curves = [], []
            if s == "F11":
                # the freeze's floor: count_floor_per_node_day events per node-day of exposure, the median over the
                # units; here a node-day is 8,640 intervals at the window's mean sent segments per interval
                per = [float(np.mean(D["w11"][i, x])) * 8640.0 for i, x in enumerate(idxs) if len(x)]
                med = float(np.median(per)) if per else 0.0
                floor = (1.0 / med if med > 0 else 0.0) * float(an["count_floor_per_node_day"])
            for i in range(6):
                x = idxs[i]
                lnx = D[xkey][i, x]
                lo, hi = (np.percentile(lnx, [1.0, 99.0]) if len(x) else (np.nan, np.nan))
                edges.append((float(lo), float(hi)))
                if s == "F7":
                    z = D["z7"][i, x]
                    z = z if len(z) and np.isfinite(z).any() else None
                    c = fit_cont(lnx, D["y7"][i, x], z, hbins(lnx, lo, hi), width, min_n, margin,
                                 center=C.centre_curves(self.cfg), centring=KC.optional(self.cfg, ("analysis", "centring")),
                                 centring_ridge=KC.optional(self.cfg, ("analysis", "centring_ridge")))
                else:
                    c = fit_count(lnx, D["n11"][i, x], D["w11"][i, x], width, min_n, margin, floor)
                curves.append(c)
            a0 = min(int(x[0]) for x in idxs if len(x))
            v = self.values(s, curves, edges, a0, a)
            models, units = [], []
            for i in range(6):
                x = idxs[i] - a0
                u = {"n_win": int(len(x)), "first_row": int(idxs[i][0]) if len(x) else None,
                     "transient_share": float(D["transient"][i, idxs[i]].mean()) if len(x) else None,
                     "lo": edges[i][0], "hi": edges[i][1], "curve_ok": bool(curves[i].ok)}
                if not len(x) or not curves[i].ok:
                    models.append(None); u.update(max_phi=0.0, k_unit=K_MIN, evidence=0); units.append(u)
                    continue
                bn, ok, g = v["bins"][i, x], v["ok"][i, x], self.G[idxs[i]]
                if s == "F7":
                    E = v["e"][i, x]
                    rho = K.fit_ar1(E, ok, g)
                    uu = K.innovations(E, ok, g, rho)
                    sig, df, n_in = K.fit_scale_df(uu, bn)
                    mdl = K.ContModel(rho=rho, sigma_u=sig, weights=K.bin_weights(bn, ok), df=df, clip=float(an["huber_c"]),
                                      delta0=self.delta0, knee=None, n_innov=n_in)
                    ell = K.cont_increments(E, bn, ok, g, mdl, N_HBINS)
                    u.update(rho=rho, df=df, sigma=sig)
                else:
                    E = v["mu0"][i, x]
                    mu0 = {int(bb): float(np.median(E[ok & (bn == bb)])) for bb in np.unique(bn[ok])}
                    mdl = K.CountModel(r0=float(an["count_design_ratio"]), size=float(curves[i].nb_size), mu0=mu0,
                                       weights=K.bin_weights(bn, ok), mu_min=float(an.get("count_llr_min_mu", 0.1)))
                    ell = K.count_increments(D["n11"][i, idxs[i]], E * v["ratio"][i, x], ok, mdl)
                    u.update(size=float(curves[i].nb_size), floor=floor)
                mx = float(np.max(path_vec(ell))) / LN10 if len(ell) else 0.0
                u.update(max_phi=mx, k_unit=max(K_MIN, self.m * mx), evidence=int(np.isfinite(ell).sum()))
                models.append(mdl); units.append(u)
            k = max(u["k_unit"] for u in units)
            st["curves"], st["models"], st["edges"] = curves, models, edges
            st["k"][:] = k
            st["cal"][:] = [u["n_win"] < MIN_CAL for u in units]
            rec["sig"][s] = {"k": k, "units": units, "curves": curves, "models": models, "edges": edges,
                             "cal": st["cal"].copy()}
        self.refits.append(rec)
        self.fit_seconds += time.time() - t0

    def run(self, verbose=False):
        g0 = self.G[self.start]
        r = 0
        last_a = None
        while True:
            a = int(np.searchsorted(self.G, g0 + REFIT_G * r))
            b = min(int(np.searchsorted(self.G, g0 + REFIT_G * (r + 1))), self.end)
            if a >= self.end:
                break
            if b > a:
                if self.dynamic and r > 0 and a != last_a:
                    self.refit(a)
                    last_a = a
                    if verbose and len(self.refits) % 24 == 0:
                        x = self.refits[-1]["sig"]
                        print(f"  {utc(self.T[a])} day {self.D['day'][a]}: " + ", ".join(f"{s} k {x[s]['k']:.1f}" for s in x), flush=True)
                self.refit_row[a:b] = len(self.refits) - 1
                self.advance(a, b)
            r += 1
        return self

    # ------------------------------------------------------------ reading a finished walk
    def refit_at(self, row):
        return self.refits[self.refit_row[row]] if self.dynamic and self.refit_row[row] >= 0 else None

    def model_set(self, s, row):
        """(curves, edges) in force at a row."""
        if not self.dynamic:
            return self.st[s]["curves"], self.st[s]["edges"]
        r = self.refit_at(row)
        return (r["sig"][s]["curves"], r["sig"][s]["edges"]) if r and s in r["sig"] else ([None] * 6, [(np.nan, np.nan)] * 6)

    def rows_of_days(self, days):
        return np.flatnonzero(np.isin(self.D["day"], days))

    def spans(self, s, i):
        return spans_of(self.st[s]["S"][i], self.D["present"][i])

    def exposure(self, s, days, alarm_only=True):
        st = self.st[s]
        m = np.isin(self.D["day"], days)[None, :] & np.isfinite(st["ell"])
        if alarm_only:
            m &= ~st["calrow"]
        return int(m.sum())

    def onsets(self, s, days):
        """Per unit: onset rows whose day is in days."""
        out = {}
        for i in range(6):
            out[i] = [on for on, _ in self.spans(s, i) if self.D["day"][on] in days]
        return out

    def fault_td(self, s, i, win, restarted=False):
        """A10's T_D rule (stages._fault_field, td_rule below_at_onset) on this walk's rows: continuous, or with the
        CUSUM restarted at the baseline start (the same increments and thresholds; a continuous signal's first
        increment dropped, as a run that begins there has no previous residual)."""
        st, D = self.st[s], self.D
        tt = self.T
        pr = D["present"][i]
        if restarted:
            lo = int(np.flatnonzero((tt >= win["base"][0]) & pr)[0])
            ell = st["ell"][i, lo:].copy()
            if s == "F7":
                ell[0] = np.nan
            g = 0.0
            phi = np.empty(len(ell))
            kr = st["krow"][i, lo:]
            for j, x in enumerate(ell.tolist()):
                if x == x and pr[lo + j]:
                    g = max(0.0, g + x)
                    if self.cap and g > (kr[j] + CAP_EXTRA) * LN10:
                        g = (kr[j] + CAP_EXTRA) * LN10
                phi[j] = g / LN10
            tt, pr = tt[lo:], pr[lo:]
        else:
            phi, kr = st["phi"][i], st["krow"][i]
        after = np.flatnonzero((tt + 10.0 > win["onset"]) & (phi >= kr) & pr)
        td = float(tt[after[0]] + 10.0 - win["onset"]) if len(after) else float("inf")
        pre = np.flatnonzero((tt + 10.0 <= win["onset"]) & pr)
        at_onset = bool(len(pre) and phi[pre[-1]] >= kr[pre[-1]])
        infw = (tt + 10.0 > win["onset"]) & (tt < win["end"]) & pr
        return {"td": None if at_onset or not np.isfinite(td) or td > win["censor"] else td, "at_onset": at_onset,
                "phi_at_onset": float(phi[pre[-1]]) if len(pre) else 0.0,
                "max_excess_phi": float(np.max(phi[infw] - kr[infw])) if infw.any() else float("nan"),
                "alarm_in_fault": bool(np.isfinite(td) and td <= win["end"] - win["onset"]) and not at_onset}

    def time_to_trust(self, sv, i, win):
        """From the fault's end to the re-arm of the suspicion open at the fault's last row (None: not suspected
        then). sv: the state per row (one signal's S, or the node's)."""
        tt, pr = self.T, self.D["present"][i]
        ie = np.flatnonzero((tt < win["end"]) & pr)[-1]
        if not sv[ie]:
            return None
        later = np.flatnonzero(pr & (np.arange(self.N) > ie) & ~sv)
        if not len(later):
            return {"s": float(tt[np.flatnonzero(pr)[-1]] + 10.0 - win["end"]), "censored": True}
        return {"s": float(tt[later[0]] + 10.0 - win["end"]), "censored": False}

    def size_of_span(self, s, i, on, off):
        """§14's size over a suspected span [on, off): against the model in force at the onset, over the span's rows
        with evidence. F7: the median peer-relative residual (log units); F11: observed over expected retransmits
        (sum n / sum mu0, and / sum mu0')."""
        curves, edges = self.model_set(s, on)
        v = self.values(s, curves, edges, on, off)
        ev = np.isfinite(self.st[s]["ell"][i, on:off]) & v["ok"][i]
        if not ev.any():
            return {"rows": 0}
        if s == "F7":
            med = float(np.median(v["e"][i][ev]))
            return {"rows": int(ev.sum()), "median_residual": med, "in_delta0": med / self.delta0}
        n = float(np.sum(self.D["n11"][i, on:off][ev]))
        mu = float(np.sum(v["mu0"][i][ev])); mup = float(np.sum((v["mu0"][i] * v["ratio"][i])[ev]))
        return {"rows": int(ev.sum()), "n": n, "mu0": mu, "obs_over_exp": n / mu if mu > 0 else None,
                "obs_over_exp_adjusted": n / mup if mup > 0 else None}

    def alarm_rows(self, s, days, last_day=None):
        """Every onset whose day is in days: unit, span, context, size. A span still open at the end of last_day
        (or of the walk) is marked and its size taken up to there."""
        D = self.D
        end_row = int(self.rows_of_days([last_day])[-1]) + 1 if last_day is not None else self.end
        out = []
        for i in range(6):
            for on, off in self.spans(s, i):
                if D["day"][on] not in days:
                    continue
                open_ = off is None or off >= end_row
                e = end_row if open_ else off
                last = np.flatnonzero(D["present"][i, :e])[-1] if open_ else off
                sz = self.size_of_span(s, i, on, e)
                ss = D["step_start"][i, on]
                out.append({"signal": s, "unit": D["nodes"][i], "day": int(D["day"][on]), "onset_utc": utc(self.T[on]),
                            "rearm_utc": "" if open_ else utc(self.T[off]), "suspected_s": float((self.G[last] - self.G[on]) * 10.0),
                            "open_at_end": bool(open_), "k": float(self.st[s]["krow"][i, on]), "phi_onset": float(self.st[s]["phi"][i, on]),
                            "seg": D["seg"][i, on], "level_pct": float(D["level"][i, on]), "transient": bool(D["transient"][i, on]),
                            "in_repair": bool(D["in_repair"][i, on]),
                            "s_since_step": float(self.T[on] - ss) if np.isfinite(ss) else None, **{"size_" + k_: v_ for k_, v_ in sz.items()}})
        return sorted(out, key=lambda r: r["onset_utc"])


def size_txt(r):
    if not r.get("size_rows"):
        return "no rows with evidence"
    if r["signal"] == "F7":
        return f"{r['size_median_residual']:+.3f} ({r['size_in_delta0']:+.2f} Δ0)"
    a_, b_ = r.get("size_obs_over_exp"), r.get("size_obs_over_exp_adjusted")
    return f"{a_:.2f} (against μ0′: {b_:.2f})" if a_ is not None else "μ0 = 0"


def alarm_table(rows):
    return md_table([{"signal": r["signal"], "unit": r["unit"], "day": r["day"], "onset (UTC)": r["onset_utc"],
                      "suspected (s)": f"{r['suspected_s']:,.0f}" + (" (open)" if r["open_at_end"] else ""),
                      "k": f"{r['k']:.1f}", "step": f"{r['seg']} {r['level_pct']:.0f} %" + (", transient" if r["transient"] else "")
                      + (", in repair" if r["in_repair"] else ""), "rows with evidence": r.get("size_rows", 0), "size": size_txt(r)} for r in rows])


def load_common(a):
    cfg = KC.load(a.config)
    D = load_grid(a)
    eps = [json.loads(l) for l in open(os.path.join(CONF, "faults", "faults.jsonl")) if l.strip()]
    eps = sorted([e for e in eps if e.get("event") == "episode"], key=lambda e: e["n"])
    return cfg, D, eps


def first_row(D, day):
    return int(np.flatnonzero(D["day"] == day)[0])


def end_row(D, day):
    return int(np.flatnonzero(D["day"] == day)[-1]) + 1


def median_td(tds):
    x = sorted(float("inf") if t is None else t for t in tds)
    n = len(x)
    if not n:
        return None
    m = x[n // 2] if n % 2 else 0.5 * (x[n // 2 - 1] + x[n // 2])
    return m if np.isfinite(m) else None


# ====================================================================== replication and the comparators
def replicate(a) -> None:
    t_start = time.time()
    cfg, D, eps = load_common(a)
    EP = {e["n"]: e for e in eps}
    nodes = D["nodes"]
    ni = {u: i for i, u in enumerate(nodes)}
    verdict = json.load(open(os.path.join(WORK, "stages", "verdict.json")))
    faults = json.load(open(os.path.join(WORK, "stages", "faults.json")))
    x14 = json.load(open(os.path.join(CONF, "explore", "tables", "x14_summary.json")))
    IPW = KC.intervals_per_week(cfg)
    mism: list[str] = []
    out: dict = {}
    s7, e10, e11 = first_row(D, 7), end_row(D, 10), end_row(D, 11)

    # (a) the grid's peer transform and expected counts against checks.PartSet.residuals with the frozen curves
    w = Walk(D, cfg, 0, len(D["G"]), dynamic=False, cap=False, a1=False)
    for s, key in (("F7", "E7"), ("F11", "E11")):
        v = w.values(s, w.st[s]["curves"], None, 0, w.N)
        mine = v["e"] if s == "F7" else v["mu0"]
        same = (np.isfinite(mine) == np.isfinite(D[key])) & (np.isclose(mine, D[key], rtol=1e-12, atol=1e-12) | ~np.isfinite(mine))
        if not same.all():
            mism.append(f"{s}: {int((~same).sum())} grid values differ from PartSet.residuals")
    # the path helpers against ktlib
    rng = np.random.default_rng(16)
    for _ in range(20):
        e = rng.normal(-0.2, 1.0, 500); e[rng.random(500) < 0.1] = np.nan
        ref = K.cusum_path(e)
        phi, sv, _, _ = run_path(e, np.ones(500, bool), 0.0, False, 3.0, float("inf"), False)
        ons = [on for on, _ in spans_of(sv, np.ones(500, bool))]
        if not np.allclose(phi * LN10, ref, atol=1e-9) or not np.allclose(path_vec(e), ref, atol=1e-9) \
                or ons != list(K.excursions(ref / LN10, 3.0)):
            mism.append("run_path / path_vec / spans_of differ from cusum.cusum_path / cusum.excursions")
            break

    # (b) frozen curves and thresholds, no refit: days 7-10 against verdict.json, per unit
    wf = Walk(D, cfg, s7, e10, dynamic=False, cap=False, a1=False).run()
    rep_rows = []
    for s in SIGS:
        part = list(verdict["arms"][ARM]["fields"][s]["parts"])[0]
        fa = verdict["arms"][ARM]["fields"][s]["parts"][part]["fa"]["per_unit_test"]
        ons = wf.onsets(s, TEST)
        tot = expo = 0
        for u, i in ni.items():
            ex = int(np.isfinite(wf.st[s]["ell"][i, s7:e10]).sum())
            ref_path = K.cusum_path(wf.st[s]["ell"][i, s7:e10][D["present"][i, s7:e10]]) / LN10
            if not np.allclose(ref_path, wf.st[s]["phi"][i, s7:e10][D["present"][i, s7:e10]], atol=1e-9):
                mism.append(f"{s} {u}: the chunked loop's path differs from cusum.cusum_path over days 7–10")
            if len(ons[i]) != fa[u]["frozen_alarms"] or ex != fa[u]["exposure"]:
                mism.append(f"{s} {u}: {len(ons[i])}/{ex} vs verdict.json {fa[u]['frozen_alarms']}/{fa[u]['exposure']}")
            tot += len(ons[i]); expo += ex
        rep_rows.append({"field": s, "frozen alarms days 7–10": tot, "exposure": f"{expo:,}",
                         "per unit": ", ".join(f"{u} {len(ons[i])}" for u, i in ni.items())})
        out.setdefault("frozen_test", {})[s] = {"alarms": tot, "exposure": expo, "per_unit": {u: len(ons[i]) for u, i in ni.items()}}
    if out["frozen_test"]["F11"]["alarms"] != 518 or out["frozen_test"]["F7"]["alarms"] != 95:
        mism.append(f"frozen alarms {out['frozen_test']['F11']['alarms']} / {out['frozen_test']['F7']['alarms']}, expected 518 / 95")

    # (c) faults.json's td_unit for F11 and F7 in the 22 episodes (CUSUM restarted at the baseline, frozen thresholds)
    wd = Walk(D, cfg, first_row(D, FAULT), e11, dynamic=False, cap=False, a1=False).run()
    n_td = 0
    for ep in eps:
        rec = next(r for r in faults["episodes"] if r["n"] == ep["n"])
        win = S._episode_windows(ep, cfg)
        for s in SIGS:
            for u in rec["fields"][s]["units"]:
                ref = rec["fields"][s]["td_unit"][u]
                new = wd.fault_td(s, ni[u], win, restarted=True)
                pairs = [(new["td"], ref["td_s"]), (new["at_onset"], ref["alarm_at_onset"]), (new["alarm_in_fault"], ref["alarm_in_fault"]),
                         (new["max_excess_phi"], ref["max_excess_phi"])]
                for xv, yv in pairs:
                    ok = (xv is None and yv is None) or (xv is not None and yv is not None and
                                                         (xv == yv or abs(float(xv) - float(yv)) <= 1e-6 * max(1.0, abs(float(yv)))))
                    if not ok:
                        mism.append(f"ep {ep['n']} {s} {u}: {xv} vs faults.json {yv}")
                n_td += 1
    out["faults_json_records_checked"] = n_td

    # (d) EXPLORE-14's comparators through this loop: A1 (F11, k 24.6) and A0 (F7-rel, pooled k 183.3), one continuous
    #     run from the first row of day 7 to the end of day 11, uncapped and capped
    kfix = {"F11": [K_A1] * 6, "F7": [K_A0] * 6}
    comp = {}
    for mode, cap in (("unc", False), ("cap", True)):
        comp[mode] = Walk(D, cfg, s7, e11, dynamic=False, cap=cap, a1=True, k_fixed=kfix).run()
    cs: dict = {}
    for s, key, epsn in (("F11", "F11/A1", NET_EPS), ("F7", "F7/A0", DDELAY_EPS)):
        ref = x14["A2"][key]
        cs[s] = {"k": kfix[s][0], "healthy": {}, "faults": {}}
        for mode in ("unc", "cap"):
            wk = comp[mode]
            ons = wk.onsets(s, TEST)
            susp = 0.0
            last = e10 - 1
            for i in range(6):
                for on, off in wk.spans(s, i):
                    if on > last:
                        continue
                    pr_last = np.flatnonzero(D["present"][i, :e10])[-1]
                    end = pr_last if off is None or off > pr_last else off
                    susp += (wk.G[end] - wk.G[on]) * 10.0
            n_on = sum(len(v) for v in ons.values())
            cs[s]["healthy"][mode] = {"onsets": n_on, "suspected_s": susp, "exposure": wk.exposure(s, TEST),
                                      "per_unit": {nodes[i]: len(v) for i, v in ons.items()}}
            if n_on != ref["healthy"][mode]["onsets"] or abs(susp - ref["healthy"][mode]["suspected_s"]) > 1e-6:
                mism.append(f"{key} {mode}: onsets {n_on}, suspected {susp} vs x14 {ref['healthy'][mode]['onsets']}, {ref['healthy'][mode]['suspected_s']}")
        for n in epsn:
            ep = EP[n]; i = ni[ep["node"]]; win = S._episode_windows(ep, cfg)
            r14 = ref["faults"][str(n)]
            fr = {"node": ep["node"], "load": ep["level_pct"]}
            rs = comp["unc"].fault_td(s, i, win, restarted=True)
            fr["restarted_td"] = rs["td"]
            if not ((rs["td"] is None and r14["restarted_td"] is None) or (rs["td"] is not None and r14["restarted_td"] is not None
                                                                           and abs(rs["td"] - r14["restarted_td"]) < 1e-6)):
                mism.append(f"{key} ep {n} restarted T_D {rs['td']} vs x14 {r14['restarted_td']}")
            for mode in ("unc", "cap"):
                ct = comp[mode].fault_td(s, i, win)
                tr = comp[mode].time_to_trust(comp[mode].st[s]["S"][i], i, win)
                fr[mode] = {"td": ct["td"], "at_onset": ct["at_onset"], "time_to_trust_s": None if tr is None else tr["s"]}
                rr = r14[mode]
                if not ((ct["td"] is None and rr["td"] is None) or (ct["td"] is not None and rr["td"] is not None and abs(ct["td"] - rr["td"]) < 1e-6)) \
                        or ct["at_onset"] != rr["at_onset"]:
                    mism.append(f"{key} ep {n} {mode} T_D {ct['td']} vs x14 {rr['td']}")
                t14 = rr["time_to_trust_s"]
                if not ((tr is None and t14 is None) or (tr is not None and t14 is not None and abs(tr["s"] - t14) < 1e-6)):
                    mism.append(f"{key} ep {n} {mode} time to trust {tr} vs x14 {t14}")
            cs[s]["faults"][n] = fr
    a1t = x14["A1"]["A1"]
    if cs["F11"]["healthy"]["unc"]["exposure"] != a1t["test"]["exposure"] or cs["F7"]["healthy"]["unc"]["exposure"] != x14["A0"]["test"]["pooled"]["exposure"]:
        mism.append("comparator exposure on days 7–10 differs from x14")
    out["comparators"] = cs
    out["mismatches"] = mism
    rep = ["# EXPLORE-16: replication and the comparators\n",
           f"Generated {utc(time.time())} UTC by `sigphi/tests/x16_walkforward.py replicate`. Frozen model SHA-256 "
           f"`{open(os.path.join(WORK, 'frozen', 'model.sha256')).read().split()[0][:8]}…`.\n",
           "## Replication (before any walk-forward result is read)\n", md_table(rep_rows),
           f"\nWith the frozen model's curves and thresholds and no refit, the script's own replay loop (hourly chunks, state carried) "
           f"reproduces `verdict.json`'s alarms and exposure on days 7–10 for F11 and F7 per unit; the grid's peer transform and expected "
           f"counts equal `checks.PartSet.residuals`; the {n_td} `td_unit` records of `faults.json` for the two fields in the 22 episodes "
           f"are reproduced with the CUSUM restarted at each baseline; EXPLORE-14's comparators A1 (k {K_A1}) and A0 (k {K_A0}) run "
           f"through this loop from day 7 to day 11 give `x14_summary.json`'s onsets, suspected time, detection times (restarted, "
           f"continuous uncapped and capped) and time to trust: " + ("**identical**." if not mism else "**MISMATCHES**: " + "; ".join(mism)) + "\n"]
    if mism:
        open(os.path.join(a.out, "replication.md"), "w").write("\n".join(rep) + "\n")
        json.dump(out, open(os.path.join(a.out, "replication.json"), "w"), indent=1, default=jdefault)
        print("\n".join(rep))
        raise SystemExit("replication failed: stop (PLAN §2)")
    print("replication identical", flush=True)

    # ---- the comparators' alarm onsets on days 7-10 with their sizes (§14), capped and uncapped
    out["comparator_alarms"] = {}
    rep.append("## The comparators' alarm onsets on days 7–10 (PLAN §14, information)\n")
    for mode in ("unc", "cap"):
        rows = comp[mode].alarm_rows("F7", TEST, last_day=10) + comp[mode].alarm_rows("F11", TEST, last_day=10)
        out["comparator_alarms"][mode] = rows
        rep.append(f"{'Uncapped' if mode == 'unc' else 'Capped at k + 5'} (A0: F7-rel at k {K_A0}; A1: F11 at k {K_A1}):\n")
        rep.append(alarm_table(rows) + "\n")

    # ---- the frozen design: evidence per day (days 2-11), and its trade-off curve over k
    wall = Walk(D, cfg, 0, len(D["G"]), dynamic=False, cap=False, a1=True, k_fixed=kfix).run()
    out["frozen_evidence_per_day"] = {s: {int(d): {nodes[i]: int(np.isfinite(wall.st[s]["ell"][i, D["day"] == d]).sum()) for i in range(6)}
                                          for d in ALL} for s in SIGS}
    out["fa_rows_per_day"] = {int(d): {nodes[i]: int(D["present"][i, D["day"] == d].sum()) for i in range(6)} for d in ALL}
    np.save(os.path.join(a.out, "frozen_evidence.npy"), np.stack([np.isfinite(wall.st[s]["ell"]) for s in SIGS]))
    # the frozen sigma_u per row (F7), for the noise comparison
    sigF = np.full((6, len(D["G"])), np.nan)
    for i in range(6):
        sv = wall.st["F7"]["models"][i].sigma_vec(D["n_bins_frozen"])
        sigF[i] = np.where(D["bin"][i] >= 0, sv[np.clip(D["bin"][i], 0, len(sv) - 1)], np.nan)
    np.save(os.path.join(a.out, "frozen_sigma_f7.npy"), sigF)
    kgrid = [2, 3, 5, 7, 10, 15, 20, K_A1, 30, 40, 50, 75, 100, 150, K_A0, 200]
    tro = []
    wk = comp["unc"]                                     # increments do not depend on k
    for s, epsn in (("F11", NET_EPS), ("F7", DDELAY_EPS)):
        expo = wk.exposure(s, TEST)
        for kk in kgrid:
            al = 0
            for i in range(6):
                pr = D["present"][i, s7:e10]
                al += len(K.excursions(K.cusum_path(wk.st[s]["ell"][i, s7:e10][pr]) / LN10, kk))
            tds = []
            for n in epsn:
                ep = EP[n]; i = ni[ep["node"]]; win = S._episode_windows(ep, cfg)
                pr = D["present"][i]
                lo = int(np.flatnonzero((wk.T >= win["base"][0]) & pr)[0])
                ell = wk.st[s]["ell"][i, lo:][pr[lo:]].copy()
                if s == "F7":
                    ell[0] = np.nan
                tt = wk.T[lo:][pr[lo:]]
                path = K.cusum_path(ell) / LN10
                after = np.flatnonzero((tt + 10.0 > win["onset"]) & (path >= kk))
                pre = np.flatnonzero(tt + 10.0 <= win["onset"])
                at_on = bool(len(pre) and path[pre[-1]] >= kk)
                td = float(tt[after[0]] + 10.0 - win["onset"]) if len(after) else float("inf")
                tds.append(None if at_on or td > win["censor"] else td)
            tro.append({"signal": s, "k": kk, "alarms": al, "exposure": expo, "per_pair_week": al / expo * IPW,
                        "detected": sum(1 for t in tds if t is not None), "at_most_600s": sum(1 for t in tds if t is not None and t <= GATE_TD_S),
                        "median_td": median_td(tds), "tds": tds})
    out["frozen_tradeoff"] = tro
    rep.append("## The frozen design's trade-off over k (frozen curves; F11 with the A1 adjustment, F7-rel; uncapped; alarms on days "
               "7–10 from the first row of day 7, T_D with the CUSUM restarted at each baseline)\n")
    rep.append(md_table([{"signal": r["signal"], "k": r["k"], "alarms days 7–10": r["alarms"], "per pair-week": f"{r['per_pair_week']:.2f}",
                          "claimed faults detected": f"{r['detected']} of 4", "median T_D (s)": td_txt(r["median_td"]),
                          "T_D (s)": " / ".join(td_txt(t) for t in r["tds"])} for r in tro]))
    out["seconds"] = time.time() - t_start
    out["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    rep.append(f"\nRun time {out['seconds']:.0f} s, peak resident memory {out['peak_rss_mb'] / 1024:.2f} GB.\n")
    open(os.path.join(a.out, "replication.md"), "w").write("\n".join(rep) + "\n")
    json.dump(out, open(os.path.join(a.out, "replication.json"), "w"), indent=1, default=jdefault)
    print("\n".join(rep))


# ====================================================================== one walk-forward run
def run(a) -> None:
    t_start = time.time()
    cfg, D, eps = load_common(a)
    rp = os.path.join(a.out, "replication.json")
    if not os.path.exists(rp) or json.load(open(rp))["mismatches"]:
        raise SystemExit("replication has not passed: run `replicate` first (PLAN §2)")
    repl = json.load(open(rp))
    EP = {e["n"]: e for e in eps}
    nodes = D["nodes"]
    ni = {u: i for i, u in enumerate(nodes)}
    IPW = KC.intervals_per_week(cfg)
    TARGET = KC.target_arl(cfg)
    D0 = KC.delta0(cfg)
    tag = f"W{a.W}_m{a.m:g}"
    print(f"walk-forward {tag} from the first interval of day 2 …", flush=True)
    w = Walk(D, cfg, 0, len(D["G"]), dynamic=True, W=a.W, m=a.m, cap=True, a1=True).run(verbose=True)
    walk_s = time.time() - t_start
    G, T, day, pres = w.G, w.T, D["day"], D["present"]
    fz_ev = np.load(os.path.join(a.out, "frozen_evidence.npy"))
    sigF = np.load(os.path.join(a.out, "frozen_sigma_f7.npy"))
    R: dict = {"W": a.W, "m": a.m, "tag": tag, "refits": len(w.refits), "walk_seconds": walk_s, "fit_seconds": w.fit_seconds}

    # ---- readiness
    rd = {}
    for si, s in enumerate(SIGS):
        st = w.st[s]
        ev = np.isfinite(st["ell"])
        first = {nodes[i]: (float((G[np.flatnonzero(ev[i])[0]] - G[0]) * 10.0 / 3600.0) if ev[i].any() else None) for i in range(6)}
        first_alarmable = {nodes[i]: float((G[np.flatnonzero(pres[i] & ~st["calrow"][i] & (w.refit_row >= 0))[0]] - G[0]) * 10.0 / 3600.0) for i in range(6)}
        per_day = {}
        for d in ALL:
            dm = day == d
            c1 = int(ev[:, dm].sum()); fz = int(fz_ev[si][:, dm].sum()); rows = int(pres[:, dm].sum())
            per_day[int(d)] = {"rows": rows, "c1": c1, "frozen": fz, "c1_share": c1 / rows, "frozen_share": fz / rows,
                               "c1_over_frozen": c1 / fz if fz else None}
        t710 = np.isin(day, TEST)
        c1 = int(ev[:, t710].sum()); fz = int(fz_ev[si][:, t710].sum())
        # load bins (the frozen bin column, used here for reporting only): of the bins a unit visits in its first 24
        # hours, when the first row with evidence in that bin comes
        vkey = "v7" if s == "F7" else "v11"
        acq = []
        h24 = (G - G[0]) < 8640
        for i in range(6):
            for b in range(11):
                vis = np.flatnonzero(D[vkey][i] & (D["bin"][i] == b) & h24)
                if len(vis) < 30:
                    continue
                evb = np.flatnonzero(ev[i] & (D["bin"][i] == b))
                acq.append({"unit": nodes[i], "bin": b, "rows_24h": int(len(vis)), "first_visit_h": float((G[vis[0]] - G[0]) / 360.0),
                            "first_evidence_h": float((G[evb[0]] - G[0]) / 360.0) if len(evb) else None})
        fe = np.array([x["first_evidence_h"] if x["first_evidence_h"] is not None else np.inf for x in acq])
        dl = np.array([(x["first_evidence_h"] - x["first_visit_h"]) if x["first_evidence_h"] is not None else np.inf for x in acq])
        rd[s] = {"first_evidence_h": first, "first_alarmable_h": first_alarmable, "per_day": per_day,
                 "days_7_10": {"c1": c1, "frozen": fz, "c1_over_frozen": c1 / fz},
                 "bins": {"pairs": len(acq), "within_2h": int((fe <= 2).sum()), "within_4h": int((fe <= 4).sum()),
                          "within_8h": int((fe <= 8).sum()), "within_24h": int((fe <= 24).sum()),
                          "median_delay_from_first_visit_h": float(np.median(dl)) if len(dl) else None,
                          "within_2h_of_first_visit": int((dl <= 2).sum()), "within_4h_of_first_visit": int((dl <= 4).sum()), "detail": acq}}
    R["readiness"] = rd

    # ---- F7's noise against the frozen model's (per row: sigma_u in force / frozen sigma_u at the row's frozen bin)
    sig_c1 = np.full((6, w.N), np.nan)
    for r, rec in enumerate(w.refits):
        if "F7" not in rec["sig"]:
            continue
        rows = np.flatnonzero(w.refit_row == r)
        if not len(rows):
            continue
        lo, hi = rows[0], rows[-1] + 1
        for i in range(6):
            m_ = rec["sig"]["F7"]["models"][i]
            if m_ is None or not m_.sigma_u:
                continue
            sv = m_.sigma_vec(N_HBINS)
            sig_c1[i, lo:hi] = sv[hbins(D["lnx7"][i, lo:hi], *rec["sig"]["F7"]["edges"][i])]
    noise = {}
    for dn, days in (("days_7_10", TEST), ("days_4_6", TRAIN)):
        dm = np.isin(day, days)[None, :] & np.isfinite(w.st["F7"]["ell"]) & np.isfinite(sigF)
        noise[dn] = {nodes[i]: {"median_ratio": float(np.median((sig_c1[i] / sigF[i])[dm[i]])),
                                "mean_ratio": float(np.mean((sig_c1[i] / sigF[i])[dm[i]])),
                                "median_sigma_c1": float(np.median(sig_c1[i][dm[i]])), "median_sigma_frozen": float(np.median(sigF[i][dm[i]]))}
                     for i in range(6)}
    R["f7_noise"] = noise

    # ---- thresholds over time
    kt = {}
    for s in SIGS:
        ks = np.array([rec["sig"][s]["k"] for rec in w.refits if s in rec["sig"]])
        dy = np.array([day[min(rec["a"], w.N - 1)] for rec in w.refits if s in rec["sig"]])
        ku = np.array([[u["k_unit"] for u in rec["sig"][s]["units"]] for rec in w.refits if s in rec["sig"]])
        kt[s] = {grp: ({"min": float(ks[np.isin(dy, days)].min()), "median": float(np.median(ks[np.isin(dy, days)])),
                        "max": float(ks[np.isin(dy, days)].max()),
                        "unit_median": {nodes[i]: float(np.median(ku[np.isin(dy, days), i])) for i in range(6)},
                        "set_by": {nodes[i]: int((np.argmax(ku[np.isin(dy, days)], axis=1) == i).sum()) for i in range(6)}})
                 for grp, days in (("days_2_3", BURN), ("days_4_6", TRAIN), ("days_7_10", TEST), ("day_11", [FAULT]))}
    R["k"] = kt

    # ---- healthy alarms
    al = {}
    for s in SIGS:
        al[s] = {}
        for grp, days in (("days_2_3", BURN), ("days_4_6", TRAIN), ("days_7_10", TEST)):
            ons = w.onsets(s, days)
            n_on = sum(len(v) for v in ons.values())
            expo = w.exposure(s, days)
            al[s][grp] = {"onsets": n_on, "exposure": expo, "per_unit": {nodes[i]: len(v) for i, v in ons.items()},
                          "per_day": {int(d): int(sum(sum(1 for on in v if day[on] == d) for v in ons.values())) for d in days},
                          "per_pair_week": n_on / expo * IPW if expo else None, "budget_allows": expo / TARGET}
    R["alarms"] = al
    rows_alarm = w.alarm_rows("F7", BURN + TRAIN + TEST, last_day=10) + w.alarm_rows("F11", BURN + TRAIN + TEST, last_day=10)
    rows_alarm = sorted(rows_alarm, key=lambda r: r["onset_utc"])
    R["alarm_rows"] = rows_alarm
    R["node_spans"] = {"n": len(w.node_spans), "mistakes": int(sum(1 for x in w.node_spans if x[4])),
                       "untrusted_rows": {nodes[i]: int((pres[i] & ~w.trusted[i]).sum()) for i in range(6)}}
    susp = {}
    for s in SIGS:
        tot = 0.0
        for i in range(6):
            sv = w.st[s]["S"][i] & pres[i] & np.isin(day, TEST)
            tot += float(sv.sum()) * 10.0
        susp[s] = tot
    R["suspected_s_days_7_10"] = susp

    # ---- day 11: the 22 episodes
    def movement(s, i, win):
        """How far the faulted unit's curve moved at the fault's own rows, from the curve in force at the onset to
        each refit up to the first one at or after the fault's end (log units; F11: of the rate)."""
        rows = np.flatnonzero((T + 10.0 > win["onset"]) & (T < win["end"]) & pres[i] & D["v7" if s == "F7" else "v11"][i])
        if not len(rows):
            return None
        r0 = int(w.refit_row[np.flatnonzero((T + 10.0 > win["onset"]) & pres[i])[0]])
        later = [r for r in range(r0 + 1, len(w.refits)) if w.refits[r]["t"] >= win["end"]]
        r1 = later[0] if later else len(w.refits) - 1

        def pred(r):
            c = w.refits[r]["sig"][s]["curves"][i]
            if s == "F7":
                return c.predict(D["lnx7"][i, rows], D["z7"][i, rows])
            return np.log(c.predict(D["lnx11"][i, rows]))
        base = pred(r0)
        out_ = {"rows": int(len(rows)), "refit_at_onset_utc": utc(w.refits[r0]["t"]), "refits_after": r1 - r0}
        mx = 0.0
        for r in range(r0 + 1, r1 + 1):
            d = pred(r) - base
            d = d[np.isfinite(d)]
            if len(d):
                mx = max(mx, float(np.max(np.abs(d))))
                out_["last_max"] = float(np.max(np.abs(d))); out_["last_median"] = float(np.median(d))
        out_["max_abs"] = mx if r1 > r0 else None
        out_["max_abs_delta0"] = mx / D0 if r1 > r0 else None
        # for scale: the hour before the onset (the refit before the one in force), at the same rows
        if r0 >= 1 and s in w.refits[r0 - 1]["sig"]:
            d = base - pred(r0 - 1)
            d = d[np.isfinite(d)]
            out_["hour_before_max_abs_delta0"] = float(np.max(np.abs(d))) / D0 if len(d) else None
        return out_

    epr = []
    for ep in eps:
        n = ep["n"]; node = ep["node"]; i = ni[node]; win = S._episode_windows(ep, cfg)
        row = {"n": n, "fault": ep["fault"], "load": ep["level_pct"], "node": node}
        ns = np.zeros(w.N, bool)
        for s in SIGS:
            ns |= w.st[s]["S"][i]
        for s in SIGS:
            ct = w.fault_td(s, i, win)
            rs = w.fault_td(s, i, win, restarted=True)
            tr = w.time_to_trust(w.st[s]["S"][i], i, win)
            pre = np.flatnonzero((T + 10.0 <= win["onset"]) & pres[i])
            infw = (T + 10.0 > win["onset"]) & (T < win["end"]) & pres[i]
            others = sum(1 for j in range(6) if j != i for on, _ in w.spans(s, j) if win["onset"] <= T[on] + 10.0 and T[on] < win["end"])
            vv = w.values(s, *w.model_set(s, np.flatnonzero(infw)[0]), int(np.flatnonzero(infw)[0]), int(np.flatnonzero(infw)[-1]) + 1)
            row[s] = {"td": ct["td"], "at_onset": ct["at_onset"], "suspected_at_onset": bool(len(pre) and w.st[s]["S"][i, pre[-1]]),
                      "phi_at_onset": ct["phi_at_onset"], "restarted_td": rs["td"], "restarted_at_onset": rs["at_onset"],
                      "k": float(w.st[s]["krow"][i, np.flatnonzero(infw)[0]]),
                      "time_to_trust": tr, "mean_gain_phi": float(np.nanmean(w.st[s]["ell"][i][infw]) / LN10) if np.isfinite(w.st[s]["ell"][i][infw]).any() else None,
                      "evidence_rows": int(np.isfinite(w.st[s]["ell"][i][infw]).sum()), "rows": int(infw.sum()),
                      "other_units_onsets_in_fault": others, "movement": movement(s, i, win)}
            if s == "F11":
                row[s]["mean_ratio"] = float(np.nanmean(vv["ratio"][i][vv["ok"][i]])) if vv["ok"][i].any() else None
        row["node_time_to_trust"] = w.time_to_trust(ns, i, win)
        epr.append(row)
    R["episodes"] = epr

    # ---- the trade-off point and the gate (the gate is stated at m = 1.25, W = 8,640; computed for every run)
    comp = repl["comparators"]
    gate = {}
    for s in SIGS:
        claimed = [r for r in epr if r["n"] in CLAIMED[s]]
        tds = [r[s]["td"] for r in claimed]
        tds_r = [r[s]["restarted_td"] for r in claimed]
        cmp_on = comp[s]["healthy"]["cap"]["onsets"]
        c1_on = al[s]["days_7_10"]["onsets"]
        cmp_tds = [comp[s]["faults"][str(n)]["cap"]["td"] for n in CLAIMED[s]]
        med, med_c = median_td(tds), median_td(cmp_tds)
        det = [t is not None and t <= GATE_TD_S for t in tds]
        mv = [r[s]["movement"]["max_abs_delta0"] if r[s]["movement"] else None for r in claimed]
        mv_det = [x for x, dd in zip(mv, det) if dd and x is not None]
        g = {"c1_onsets": c1_on, "comparator_onsets": cmp_on, "cond1": c1_on <= cmp_on + 2,
             "tds": tds, "tds_restarted": tds_r, "cond2": all(det), "detected_within_600": int(sum(det)),
             "median_td": med, "comparator_tds": cmp_tds, "comparator_median_td": med_c,
             "movement_delta0": mv, "cond4": all(x <= 0.1 for x in mv_det) if mv_det else None,
             "per_pair_week": al[s]["days_7_10"]["per_pair_week"]}
        if med_c is None:
            g["cond3"] = bool(all(det))             # §13 point 2: no comparator median, the condition holds when 2 does
            g["cond3_ratio"] = None
        else:
            g["cond3"] = med is not None and med <= 1.5 * med_c
            g["cond3_ratio"] = med / med_c if med is not None else None
        gate[s] = g
    R["gate"] = gate

    # ---- scope: what the window held
    sc = D["scope"]
    R["scope"] = {grp: {"rows": sum(sc[u][d]["rows"] for u in nodes for d in days), "excluded": sum(sc[u][d]["excluded"] for u in nodes for d in days),
                        "fa_set": sum(sc[u][d]["fa_set"] for u in nodes for d in days),
                        "fa_transient": sum(sc[u][d]["fa_transient"] for u in nodes for d in days)}
                  for grp, days in (("days_2_10", BURN + TRAIN + TEST), ("days_7_10", TEST))}
    for grp in R["scope"]:
        x = R["scope"][grp]
        x["excluded_share"] = x["excluded"] / x["rows"]; x["fa_transient_share"] = x["fa_transient"] / x["fa_set"]
    ws = {}
    for s in SIGS:
        v = [u["transient_share"] for rec in w.refits if s in rec["sig"] and day[min(rec["a"], w.N - 1)] in TEST for u in rec["sig"][s]["units"]
             if u["transient_share"] is not None]
        nw = [u["n_win"] for rec in w.refits if s in rec["sig"] and day[min(rec["a"], w.N - 1)] in TEST for u in rec["sig"][s]["units"]]
        ws[s] = {"mean_transient_share_of_windows_days_7_10": float(np.mean(v)), "min": float(np.min(v)), "max": float(np.max(v)),
                 "window_rows_min": int(np.min(nw)), "window_rows_max": int(np.max(nw))}
    R["window"] = ws

    # ---- files
    od = os.path.join(a.out, tag)
    os.makedirs(od, exist_ok=True)
    pd.DataFrame(rows_alarm).to_csv(os.path.join(od, "alarms.csv"), index=False)
    rr = []
    for r, rec in enumerate(w.refits):
        for s in rec["sig"]:
            for i, u in enumerate(rec["sig"][s]["units"]):
                rr.append({"refit": r, "utc": utc(rec["t"]), "day": int(day[min(rec["a"], w.N - 1)]), "signal": s, "unit": nodes[i], "k": rec["sig"][s]["k"],
                           **{k_: v_ for k_, v_ in u.items() if k_ != "sigma"},
                           "sigma_median": float(np.median(list(u["sigma"].values()))) if u.get("sigma") else None,
                           "centres": len(rec["sig"][s]["curves"][i].centers)})
    pd.DataFrame(rr).to_csv(os.path.join(od, "refits.csv"), index=False)
    np.savez_compressed(os.path.join(od, "rows.npz"), G=G, day=day, refit_row=w.refit_row, trusted=w.trusted,
                        **{f"{s}_{k_}": w.st[s][k_] for s in SIGS for k_ in ("ell", "phi", "S", "krow", "calrow")})
    pickle.dump([{"a": rec["a"], "t": rec["t"], "sig": {s: {"k": x["k"], "edges": x["edges"], "curves": [c.to_dict() for c in x["curves"]],
                                                            "models": [None if m_ is None else m_.to_dict() for m_ in x["models"]]}
                                                        for s, x in rec["sig"].items()}} for rec in w.refits],
                open(os.path.join(od, "refits.pkl"), "wb"), protocol=4)
    R["seconds"] = time.time() - t_start
    R["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    json.dump(R, open(os.path.join(od, "summary.json"), "w"), indent=1, default=jdefault)
    g = R["gate"]
    print(f"{tag}: " + "; ".join(f"{s} onsets 7–10 {g[s]['c1_onsets']} (comparator {g[s]['comparator_onsets']}), T_D "
                                 f"{' / '.join(td_txt(t) for t in g[s]['tds'])}, k days 7–10 {kt[s]['days_7_10']['min']:.1f}–{kt[s]['days_7_10']['max']:.1f}"
                                 for s in SIGS) + f"; {R['seconds']:.0f} s, peak {R['peak_rss_mb'] / 1024:.2f} GB", flush=True)


# ====================================================================== the tables of all runs
def report(a) -> None:
    repl = json.load(open(os.path.join(a.out, "replication.json")))
    runs = {}
    for p in sorted(glob.glob(os.path.join(a.out, "W*_m*", "summary.json"))):
        r = json.load(open(p))
        runs[(r["W"], r["m"])] = r
    runs = dict(sorted(runs.items()))
    main = runs[(8640, 1.25)]
    nodes = sorted(main["readiness"]["F7"]["first_evidence_h"])
    rep = [f"# EXPLORE-16 (Part C1): the walk-forward design — tables\n",
           f"Generated {utc(time.time())} UTC by `sigphi/tests/x16_walkforward.py report` from {len(runs)} runs "
           f"(W × m: {', '.join(f'{W_}×{m_:g}' for W_, m_ in runs)}). Exploratory, decides nothing. Replication: "
           f"{'identical' if not repl['mismatches'] else 'MISMATCHES'} (`replication.md`).\n"]

    def gate_block(r, title):
        out = [f"## {title}\n"]
        rows = []
        for s in SIGS:
            g = r["gate"][s]
            name = "F7-rel (comparator A0, k 183.3)" if s == "F7" else "F11 (comparator A1, k 24.6)"
            c3 = ("holds with condition 2 (the comparator detected none; no ratio)" if g["comparator_median_td"] is None and g["cond3"]
                  else "not met (condition 2 fails; the comparator detected none; no ratio)" if g["comparator_median_td"] is None
                  else f"{td_txt(g['median_td'])} s against {td_txt(g['comparator_median_td'])} s"
                       + (f" (ratio {g['cond3_ratio']:.2f})" if g["cond3_ratio"] is not None else "") + (": met" if g["cond3"] else ": NOT met"))
            mv = [("—" if x is None else f"{x:.2f}") for x in g["movement_delta0"]]
            rows.append({"signal": name,
                         "1. onsets days 7–10 (comparator + 2)": f"{g['c1_onsets']} against {g['comparator_onsets']} + 2: {'met' if g['cond1'] else 'NOT met'}",
                         "2. claimed faults within 600 s, continuous": f"{g['detected_within_600']} of 4 ({' / '.join(td_txt(t) for t in g['tds'])} s): {'met' if g['cond2'] else 'NOT met'}",
                         "3. median T_D at most 1.5 × the comparator's": c3,
                         "4. curve movement in the faulted bins, Δ0 (limit 0.1)": " / ".join(mv) + (": n/a (no detected episode)" if g["cond4"] is None else ": met" if g["cond4"] else ": NOT met")})
        out.append(md_table(rows) + "\n")
        return out

    rep += gate_block(main, "Gate (PLAN §6) at m = 1.25, W = 8,640")
    for key, r in runs.items():
        W_, m_ = key
        if key == (8640, 1.25):
            continue
        if m_ == 1.25:
            rep += gate_block(r, f"The same four conditions at m = 1.25, W = {W_:,} (information; the gate is stated at W = 8,640)")

    for (W_, m_), r in runs.items():
        if m_ != 1.25:
            continue
        rep.append(f"\n## W = {W_:,}, m = 1.25\n")
        rep.append(f"{r['refits']} refits; run {r['seconds']:.0f} s (the hourly fits {r['fit_seconds']:.0f} s); peak resident memory {r['peak_rss_mb'] / 1024:.2f} GB.\n")
        rep.append("### Readiness\n")
        rows = []
        for s in SIGS:
            x = r["readiness"][s]
            rows.append({"signal": s, "first evidence (h from the cold start), d01–d06": " / ".join(f"{x['first_evidence_h'][u]:.2f}" for u in nodes),
                         "alarms possible from (h)": " / ".join(f"{x['first_alarmable_h'][u]:.1f}" for u in nodes),
                         "load bins visited in the first 24 h (unit × bin)": x["bins"]["pairs"],
                         "with evidence within 2 h / 4 h / 8 h / 24 h of the start": f"{x['bins']['within_2h']} / {x['bins']['within_4h']} / {x['bins']['within_8h']} / {x['bins']['within_24h']}",
                         "within 2 h / 4 h of the bin's first visit": f"{x['bins']['within_2h_of_first_visit']} / {x['bins']['within_4h_of_first_visit']}",
                         "evidence days 7–10: C1 / frozen": f"{x['days_7_10']['c1']:,} / {x['days_7_10']['frozen']:,} = {100 * x['days_7_10']['c1_over_frozen']:.1f} %"})
        rep.append(md_table(rows))
        rep.append("\nShare of false-alarm-set rows with evidence per day (C1 / frozen design):\n")
        rows = []
        for s in SIGS:
            x = r["readiness"][s]["per_day"]
            rows.append({"signal": s, **{f"day {d}": f"{100 * x[d]['c1_share']:.1f} / {100 * x[d]['frozen_share']:.1f}" for d in x}})
        rep.append(md_table(rows))
        rep.append("\nF7's innovation SD in force against the frozen model's at the same rows (median of the per-row ratio):\n")
        rep.append(md_table([{"days": dn.replace("days_", "").replace("_", "–"), **{u: f"{v[u]['median_ratio']:.2f} ({v[u]['median_sigma_c1']:.3f} / {v[u]['median_sigma_frozen']:.3f})" for u in nodes}}
                             for dn, v in r["f7_noise"].items()]))
        rep.append("\n### The threshold k over the hourly refits (one per signal: the maximum over units)\n")
        rows = []
        for s in SIGS:
            for grp, x in r["k"][s].items():
                rows.append({"signal": s, "days": DAYTXT[grp], "k min / median / max": f"{x['min']:.1f} / {x['median']:.1f} / {x['max']:.1f}",
                             "per-unit k, median (d01–d06)": " / ".join(f"{x['unit_median'][u]:.1f}" for u in nodes),
                             "refits at which the unit sets k": " / ".join(str(x["set_by"][u]) for u in nodes)})
        rep.append(md_table(rows))
        rep.append("\n### Healthy alarms\n")
        rows = []
        for s in SIGS:
            for grp, x in r["alarms"][s].items():
                rows.append({"signal": s, "days": DAYTXT[grp], "onsets": x["onsets"], "per day": " / ".join(str(v) for v in x["per_day"].values()),
                             "per unit d01–d06": " / ".join(str(x["per_unit"][u]) for u in nodes), "exposure": f"{x['exposure']:,}",
                             "per pair-week": "—" if x["per_pair_week"] is None else f"{x['per_pair_week']:.2f}", "budget allows": f"{x['budget_allows']:.2f}"})
        rep.append(md_table(rows))
        rep.append(f"\nSuspected time on days 7–10: " + ", ".join(f"{s} {r['suspected_s_days_7_10'][s]:,.0f} s" for s in SIGS)
                   + f". Node suspicions over the run: {r['node_spans']['n']} closed, {r['node_spans']['mistakes']} of them within 300 s (mistakes, rows re-joined); "
                   + "rows never trusted: " + ", ".join(f"{u} {v:,}" for u, v in r["node_spans"]["untrusted_rows"].items()) + ".\n")
        rep.append("Every alarm onset on days 2–10 (PLAN §14; the span is the capped one, from the onset to the re-arm; the size is against "
                   "the model in force at the onset, over the span's rows with evidence — F7: median peer-relative residual, log units and "
                   "design shifts; F11: observed over expected retransmits):\n")
        rep.append(alarm_table(r["alarm_rows"]))
        rep.append("\n### Day 11: the 22 episodes (the faulted node's two signals)\n")
        rows = []
        for e in r["episodes"]:
            def cell(s):
                x = e[s]
                c = "at onset" if x["at_onset"] else td_txt(x["td"])
                rs = "at onset" if x["restarted_at_onset"] else td_txt(x["restarted_td"])
                return f"{c} / {rs}"

            def trust(x):
                return "—" if x is None else (f"≥ {x['s']:,.0f}" if x["censored"] else f"{x['s']:,.0f}")

            def mv(s):
                x = e[s]["movement"]
                return "—" if not x or x.get("max_abs_delta0") is None else f"{x['max_abs_delta0']:.2f}"
            rows.append({"ep": e["n"], "fault": e["fault"], "load": e["load"], "node": e["node"],
                         "F11 T_D continuous / restarted (s)": cell("F11"), "F11 k": f"{e['F11']['k']:.1f}",
                         "F7-rel T_D continuous / restarted (s)": cell("F7"), "F7 k": f"{e['F7']['k']:.1f}",
                         "time to trust, node (s)": trust(e["node_time_to_trust"]),
                         "curve movement F11 / F7 (Δ0)": f"{mv('F11')} / {mv('F7')}",
                         "other units' onsets in the fault F11 / F7": f"{e['F11']['other_units_onsets_in_fault']} / {e['F7']['other_units_onsets_in_fault']}"})
        rep.append(md_table(rows))
        rep.append("\nThe eight claimed faults:\n")
        rows = []
        for e in r["episodes"]:
            for s in SIGS:
                if e["n"] not in CLAIMED[s]:
                    continue
                x = e[s]; mvx = x["movement"] or {}
                cmp_ = repl["comparators"][s]["faults"][str(e["n"])]
                rows.append({"ep": e["n"], "signal": s, "load": e["load"], "node": e["node"], "k": f"{x['k']:.1f}",
                             "T_D continuous (s)": "at onset" if x["at_onset"] else td_txt(x["td"]),
                             "restarted (s)": "at onset" if x["restarted_at_onset"] else td_txt(x["restarted_td"]),
                             "comparator, continuous capped / restarted (s)": f"{td_txt(cmp_['cap']['td'])} / {td_txt(cmp_['restarted_td'])}",
                             "φ at onset": f"{x['phi_at_onset']:.1f}", "mean gain (φ per interval)": "—" if x["mean_gain_phi"] is None else f"{x['mean_gain_phi']:.2f}",
                             "rows with evidence": f"{x['evidence_rows']} of {x['rows']}",
                             "time to trust: signal (s)": "—" if x["time_to_trust"] is None else f"{x['time_to_trust']['s']:,.0f}",
                             "comparator, capped (s)": "—" if cmp_["cap"]["time_to_trust_s"] is None else f"{cmp_['cap']['time_to_trust_s']:,.0f}",
                             "curve movement, largest (Δ0)": "—" if mvx.get("max_abs_delta0") is None else f"{mvx['max_abs_delta0']:.3f}",
                             "for scale: the hour before the onset (Δ0)": "—" if mvx.get("hour_before_max_abs_delta0") is None else f"{mvx['hour_before_max_abs_delta0']:.3f}",
                             **({"mean μ0′/μ0 in the fault": f"{x['mean_ratio']:.2f}"} if s == "F11" and x.get("mean_ratio") is not None else {})})
        rep.append(md_table(rows, ["ep", "signal", "load", "node", "k", "T_D continuous (s)", "restarted (s)", "comparator, continuous capped / restarted (s)",
                                   "φ at onset", "mean gain (φ per interval)", "rows with evidence", "mean μ0′/μ0 in the fault", "time to trust: signal (s)",
                                   "comparator, capped (s)", "curve movement, largest (Δ0)", "for scale: the hour before the onset (Δ0)"]))
        msp = os.path.join(a.out, r["tag"], "movement_scale.json")
        if os.path.exists(msp):
            ms = json.load(open(msp))
            r["movement_scale"] = ms
            rep.append("\nFor scale (stage `scale`): the same measure between consecutive hourly refits, at the rows of the hour the newer one "
                       "governs, every unit (largest change over the hour's rows, in Δ0):\n")
            rep.append(md_table([{"signal": s, "days": DAYTXT[grp], "unit-hours": x["unit_hours"], "median": f"{x['median']:.3f}",
                                  "90th percentile": f"{x['p90']:.3f}", "largest": f"{x['max']:.2f}", "above 0.1 Δ0": f"{100 * x['share_above_0.1']:.0f} %"}
                                 for s in SIGS for grp, x in ms[s].items()]))
        rep.append("\n### Scope: what the window held\n")
        sc = r["scope"]
        rep.append(md_table([{"days": DAYTXT[grp], "scheduled rows": f"{x['rows']:,}", "excluded": f"{x['excluded']:,} ({100 * x['excluded_share']:.1f} %)",
                              "false-alarm-set rows": f"{x['fa_set']:,}", "of them flagged transient": f"{x['fa_transient']:,} ({100 * x['fa_transient_share']:.1f} %)"}
                             for grp, x in sc.items()]))
        rep.append("\nThe windows in force on days 7–10: " + "; ".join(
            f"{s} {r['window'][s]['window_rows_min']:,}–{r['window'][s]['window_rows_max']:,} rows, transient share mean "
            f"{100 * r['window'][s]['mean_transient_share_of_windows_days_7_10']:.1f} % ({100 * r['window'][s]['min']:.1f}–{100 * r['window'][s]['max']:.1f} %)"
            for s in SIGS) + ".\n")

    rep.append("\n## Trade-off: alarms per pair-week on days 7–10 against the median detection time of the claimed faults\n")
    rows = []
    for (W_, m_), r in sorted(runs.items()):
        for s in SIGS:
            g = r["gate"][s]
            rows.append({"W": f"{W_:,}", "m": f"{m_:g}", "signal": s, "k on days 7–10 (min–max)": f"{r['k'][s]['days_7_10']['min']:.1f}–{r['k'][s]['days_7_10']['max']:.1f}",
                         "onsets days 7–10": g["c1_onsets"], "per pair-week": f"{g['per_pair_week']:.2f}",
                         "claimed faults within 600 s": f"{g['detected_within_600']} of 4", "median T_D continuous (s)": td_txt(g["median_td"]),
                         "T_D continuous (s)": " / ".join(td_txt(t) for t in g["tds"]), "restarted (s)": " / ".join(td_txt(t) for t in g["tds_restarted"]),
                         "onsets days 2–3 / 4–6": f"{r['alarms'][s]['days_2_3']['onsets']} / {r['alarms'][s]['days_4_6']['onsets']}"})
    rep.append(md_table(rows))
    rep.append("\nThe frozen design's curve over k (frozen curves; F11 with the A1 adjustment; uncapped; T_D restarted at each baseline):\n")
    rep.append(md_table([{"signal": r["signal"], "k": r["k"], "alarms days 7–10": r["alarms"], "per pair-week": f"{r['per_pair_week']:.2f}",
                          "claimed faults detected": f"{r['detected']} of 4", "median T_D (s)": td_txt(r["median_td"]),
                          "T_D (s)": " / ".join(td_txt(t) for t in r["tds"])} for r in repl["frozen_tradeoff"]]))
    rep.append("\n## The comparators' alarm onsets on days 7–10 (PLAN §14)\n")
    for mode in ("unc", "cap"):
        rep.append(f"{'Uncapped' if mode == 'unc' else 'Capped at k + 5'}:\n")
        rep.append(alarm_table(repl["comparator_alarms"][mode]) + "\n")
    rep.append("\nRun time and peak resident memory per run (the 13 runs other than W = 8,640, m = 1.25 ran side by side on 12 cores): "
               + "; ".join(f"{W_:,} × {m_:g}: {r['seconds']:.0f} s, {r['peak_rss_mb'] / 1024:.2f} GB" for (W_, m_), r in runs.items()) + ".\n")
    open(os.path.join(a.out, "report.md"), "w").write("\n".join(rep) + "\n")

    def slim(r, full):
        x = {k_: v_ for k_, v_ in r.items() if k_ not in ("readiness", "alarm_rows", "episodes")}
        x["readiness"] = {s: {kk: vv for kk, vv in v_.items() if kk != "bins"} | {"bins": {kk: vv for kk, vv in v_["bins"].items() if kk != "detail"}}
                          for s, v_ in r["readiness"].items()}
        if full:
            x["alarm_rows"], x["episodes"] = r["alarm_rows"], r["episodes"]
        else:
            x["episodes_claimed"] = [{"n": e["n"], "node": e["node"], **{s: e[s] for s in SIGS if e["n"] in CLAIMED[s]}} for e in r["episodes"]
                                     if e["n"] in NET_EPS + DDELAY_EPS]
        return x
    summ = {"replication": {k_: v_ for k_, v_ in repl.items() if k_ not in ("frozen_evidence_per_day", "fa_rows_per_day")},
            "runs": {f"W{W_}_m{m_:g}": slim(r, m_ == 1.25) for (W_, m_), r in runs.items()}}
    json.dump(summ, open(os.path.join(a.out, "summary.json"), "w"), indent=1, default=jdefault)
    print("\n".join(rep))


# ====================================================================== for scale: ordinary hour-to-hour curve movement
def scale(a) -> None:
    """Reads a finished run's saved refits: how far each unit's curve moves from one hourly refit to the next, at
    the rows of the hour the newer refit governs (the measure of gate condition 4, on every unit and hour)."""
    cfg, D, _ = load_common(a)
    D0 = KC.delta0(cfg)
    tag = f"W{a.W}_m{a.m:g}"
    od = os.path.join(a.out, tag)
    RF = pickle.load(open(os.path.join(od, "refits.pkl"), "rb"))
    Z = dict(np.load(os.path.join(od, "rows.npz")))
    out = {}
    for s in SIGS:
        vkey, xkey = ("v7", "lnx7") if s == "F7" else ("v11", "lnx11")
        rows_out = []
        for r in range(1, len(RF)):
            if s not in RF[r]["sig"] or s not in RF[r - 1]["sig"]:
                continue
            hr = np.flatnonzero(Z["refit_row"] == r)
            if not len(hr):
                continue
            for i in range(6):
                rows = hr[D[vkey][i, hr]]
                if not len(rows):
                    continue
                c1, c0 = (Curve.from_dict(RF[q]["sig"][s]["curves"][i]) for q in (r, r - 1))
                if s == "F7":
                    d = c1.predict(D["lnx7"][i, rows], D["z7"][i, rows]) - c0.predict(D["lnx7"][i, rows], D["z7"][i, rows])
                else:
                    d = np.log(c1.predict(D["lnx11"][i, rows])) - np.log(c0.predict(D["lnx11"][i, rows]))
                d = d[np.isfinite(d)]
                if len(d):
                    rows_out.append((int(D["day"][hr[0]]), i, float(np.max(np.abs(d))) / D0))
        out[s] = {}
        for grp, days in (("days_4_6", TRAIN), ("days_7_10", TEST), ("day_11", [FAULT])):
            v = np.array([x[2] for x in rows_out if x[0] in days])
            out[s][grp] = {"unit_hours": int(len(v)), "median": float(np.median(v)), "p90": float(np.quantile(v, 0.9)), "max": float(v.max()),
                           "share_above_0.1": float((v > 0.1).mean())}
    json.dump(out, open(os.path.join(od, "movement_scale.json"), "w"), indent=1)
    print(tag, json.dumps(out))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["prep", "replicate", "run", "scale", "report"])
    ap.add_argument("--out", default=os.path.join(ROOT, "sigphi", "tests", "out", "explore-16"))
    ap.add_argument("--config", default=os.path.join(ROOT, "killtest", "config", "confirm.yaml"))
    ap.add_argument("--W", type=int, default=8640)
    ap.add_argument("--m", type=float, default=1.25)
    a = ap.parse_args()
    {"prep": prep, "replicate": replicate, "run": run, "scale": scale, "report": report}[a.stage](a)


if __name__ == "__main__":
    main()
