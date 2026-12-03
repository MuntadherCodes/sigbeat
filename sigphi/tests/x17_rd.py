#!/usr/bin/env python3
"""EXPLORE-17 and -18 (killtest/results/confirm/explore/PLAN-17-18.md, with the author's readings in its §11): the
revised dynamic design RD = C1 of EXPLORE-16 with six changes, each an argument. Exploratory, decides nothing. ktlib,
the frozen models, the stage files and both archives are read only; x16_walkforward.py is imported unedited (helpers
only: the loop is written again here for any node count, and checked against EXPLORE-16's saved run on every row).

    P=killtest/.venv/bin/python; X=sigphi/tests/x17_rd.py; O=sigphi/tests/out/explore-17
    $P $X replicate-c1     --out $O                                  # every change off = EXPLORE-16's saved run
    $P $X replicate-frozen --out $O --archive killtest --arm dedicated --nodes 3   # registered alarms and td_s
    $P $X run    --out $O --changes R1          # one change alone (R1 .. R6), or C1, or RD (= R1,R2,R3,R4,R5,R6)
    $P $X run    --out $O --changes RD --m 1.25
    $P $X report --out $O
    # EXPLORE-18, by arguments alone:
    $P $X run --out <explore-18> --archive killtest --arm dedicated --nodes 3 --peer-min 2 --changes RD --m 1.25

The changes (PLAN §1; readings §10 points 1-5 and §11 point 9):

  R1  thresholds per node: k_u = max(5, m x M_u), no maximum over units
  R2  a node suspicion's withheld rows begin at the excursion's first row (the last row at or before the onset where
      the alarming signal's G was zero; the earliest such start among the signals in S during the suspicion). The
      rows are withdrawn at the onset and returned if the suspicion closes within 300 s
  R3  at a refit a unit that is not in S does not get a k below its phi + 1. The floor is set once (at the first
      refit where the rule's k is below phi + 1) and held: later k = max(rule's k, floor); it is dropped when the
      unit alarms or at a refit where its phi is below the rule's k. With R1 off the floor lifts that unit alone
  R4  re-arm when phi < 0.75 k (C1: k - 1). The cap stays (k + 5) ln 10
  R5  M_u = the largest peak among the unit's closed excursions that hold no withheld row, over (a) the in-sample
      replay of the curve window (closed inside the window; a withheld row between its first and last row in time
      disqualifies it) and (b) the live record: live, capped phi, excursions that closed within the 60,480 intervals
      before the refit. An excursion owns its rows from the zero row that starts it up to, not including, the zero
      row that closes it
  R6  curve window per signal: F7-rel 8,640 rows, F11 25,920 rows
  R7  (revision 1, PLAN §12; the switch --r7, off = ktlib's registered increment exactly) for F7-rel only: the CUSUM's
      design shift is 2 Delta0; the clip stays 3 where the standardised design shift d = (1 - rho) 2 Delta0 / sigma_u
      is at most 3 and is d/2 + 4.5/d above it (both sides), so that a row at the clip adds 4.5 nats. "At design
      size" stays at Delta0. `--changes RD` is R1-R6; RD of §12 is `--changes RD --r7`

The design's analysis settings (curve fits, design shift, design ratio) are always the confirmatory config's; the
archive's own config loads its tables, gives its day roles and episode windows, and serves its frozen replication.
"""
from __future__ import annotations

import argparse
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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import x16_walkforward as X  # noqa: E402  (unedited; helpers and ktlib imports)

KC, C, K, FD, S = X.KC, X.C, X.K, X.FD, X.S
Curve, fit_cont, fit_count = X.Curve, X.fit_cont, X.fit_count
path_vec, hbins, spans_of, md_table, utc, td_txt, jdefault, median_td = (X.path_vec, X.hbins, X.spans_of, X.md_table, X.utc,
                                                                         X.td_txt, X.jdefault, X.median_td)
ROOT, LN10 = X.ROOT, X.LN10
SIGS = ["F11", "F7"]
A_PEER, CAP_EXTRA, REFIT_G, N_HBINS, MIN_CAL, MISTAKE_S, K_MIN = (X.A_PEER, X.CAP_EXTRA, X.REFIT_G, X.N_HBINS, X.MIN_CAL,
                                                                   X.MISTAKE_S, X.K_MIN)
REARM_FRAC = 0.75                                       # R4
RECORD_G = 60480                                        # R5: 7 days of 10-s intervals
W_BASE, W_R6 = 8640, {"F7": 8640, "F11": 25920}         # R6
CHANGES = ["R1", "R2", "R3", "R4", "R5", "R6"]
CLAIM = {"net": "F11", "ddelay": "F7"}                  # claimed faults: network loss and disk delay
LIMIT_S = {"F11": 60.0, "F7": 600.0}                    # D1 / H1
DESIGN_CONFIG = os.path.join(ROOT, "killtest", "config", "confirm.yaml")
KT = os.path.join(ROOT, "killtest")
ARCHIVES = {
    "confirm": {"work": os.path.join(KT, "results", "confirm", "work"), "config": os.path.join(KT, "config", "confirm.yaml"),
                "faults": os.path.join(KT, "results", "confirm", "faults", "faults.jsonl"), "days": list(range(2, 12)),
                "train": [4, 5, 6], "groups": {"2–3": [2, 3], "4–6": [4, 5, 6], "7–10": [7, 8, 9, 10]}, "judged": "7–10",
                "fault_day": 11},
    "killtest": {"work": os.path.join(KT, "results", "killtest", "work"), "config": os.path.join(KT, "config", "killtest.yaml"),
                 "faults": os.path.join(KT, "results", "killtest", "faults", "faults.jsonl"), "days": list(range(2, 9)),
                 "train": [2, 3], "groups": {"2–3": [2, 3], "4–7": [4, 5, 6, 7]}, "judged": "4–7", "fault_day": 8},
}


def parse_changes(txt: str) -> frozenset:
    t = txt.strip().upper()
    if t in ("", "C1", "NONE"):
        return frozenset()
    if t == "RD":
        return frozenset(CHANGES)
    out = frozenset(x.strip() for x in t.split(",") if x.strip())
    assert out <= set(CHANGES), txt
    return out


def changes_tag(R: frozenset, r7: bool = False) -> str:
    return ("C1" if not R else "RD" if R == frozenset(CHANGES) else "".join(sorted(R))) + ("+R7" if r7 else "")


def cont_increments_r7(e, bins, ok, g, model, n_bins):
    """cusum.cont_increments with R7's clip: per row, model.clip (3) where d <= model.clip and d/2 + (clip^2/2)/d
    above it. model.delta0 holds the design shift in force (2 Delta0). Returns the increments and d per row."""
    e = np.asarray(e, float)
    bins = np.asarray(bins, int)
    ok = np.asarray(ok, bool) & np.isfinite(e) & (bins >= 0)
    u = K.innovations(e, ok, g, model.rho)
    sig = model.sigma_vec(max(n_bins, int(bins.max()) + 1 if bins.size else 1))
    s_ = sig[np.clip(bins, 0, len(sig) - 1)]
    c = float(model.clip)
    with np.errstate(invalid="ignore", divide="ignore"):
        d = (1.0 - model.rho) * model.delta0 / s_
        cl = np.where(d > c, d / 2.0 + (c * c / 2.0) / d, c)
        z = np.clip(u / s_, -cl, cl)
        ell = d * (z - d / 2.0)
    return np.where(ok & np.isfinite(ell), ell, np.nan), d


def run_path(ell, pres, g, in_s, k, rearm, cap, cal):
    """x16_walkforward.run_path with the re-arm level as an argument (C1: k - 1; R4: 0.75 k)."""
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
                if p < rearm:
                    in_s = False
            elif p >= k and not cal:
                in_s = True
        phi[j] = g / LN10
        st[j] = in_s
    return phi, st, g, in_s


# ====================================================================== the archive on one grid
def prep(P: dict, arm: str) -> dict:
    """As x16_walkforward.prep, for any archive, arm and node count. The raw columns of F7 are the same for the
    variants `primary` and `peer` (both use fields.f7_primary); the frozen curves and models are the archive's own."""
    cfg = KC.load(P["config"])
    model = json.load(open(os.path.join(P["work"], "frozen", "model.json")))
    ad = C.ArmData(P["work"], cfg, arm, days=P["days"])
    nodes = sorted(ad.iv)
    n = len(nodes)
    D: dict = {"nodes": nodes, "frozen": {}, "arm": arm}
    parts = {}
    reg = FD.registry()
    f7fn = {v.name: v.parts[0].fn for v in reg["F7"]}
    assert f7fn["primary"] is f7fn["peer"]
    for fid in SIGS:
        fm = model["arms"][arm][fid]
        v = next(x for x in reg[fid] if x.name == fm["variant"])
        part = v.parts[0]
        pm = fm["parts"][part.name]
        assert fm["knee"] is None and len(v.parts) == 1 and not v.needs_fit, (fid, fm["knee"])
        F = C.part_frame(ad, v, part, fm.get("coef"))
        ps = C.PartSet(F, v.kind, cfg, P["train"], P["days"], peer=v.peer, scope=v.scope, floor_rate=pm.get("floor_rate", 0.0))
        for u in list(ps.units):
            ps.point[u] = Curve.from_dict(pm["units"][u]["curve"])
        E = ps.residuals(ps.point, winsorise=False)
        parts[fid] = (ps, E)
        D["frozen"][fid] = {"variant": v.name, "kind": v.kind, "peer": bool(v.peer), "floor_rate": pm.get("floor_rate", 0.0),
                            "curves": [pm["units"][u]["curve"] for u in nodes], "models": [pm["units"][u]["model"] for u in nodes]}
    G = np.unique(np.concatenate([parts[f][0].units[u].g for f in SIGS for u in nodes]))
    N = len(G)
    D["G"] = G
    day = np.full(N, -1, int)
    pres = np.zeros((n, N), bool)
    Z = lambda fill=np.nan: np.full((n, N), fill)      # noqa: E731
    D.update(bin=np.full((n, N), -1, int), transient=np.zeros((n, N), bool), in_repair=np.zeros((n, N), bool),
             level=Z(), step_start=Z(), seg=np.full((n, N), "", dtype=object),
             v7=np.zeros((n, N), bool), lnx7=Z(), y7=Z(), z7=Z(), E7=Z(),
             v11=np.zeros((n, N), bool), lnx11=Z(), n11=Z(), w11=Z(), E11=Z())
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
    D["present"], D["day"] = pres, day
    D["n_bins_frozen"] = parts["F7"][0].n_bins
    D["peer_min_frozen"] = parts["F7"][0].peer_min
    return D


def load_grid(a, P) -> dict:
    os.makedirs(a.out, exist_ok=True)
    p = os.path.join(a.out, f"grid_{a.archive}_{a.arm}.pkl")
    if os.path.exists(p):
        D = pickle.load(open(p, "rb"))
    else:
        t0 = time.time()
        D = prep(P, a.arm)
        pickle.dump(D, open(p, "wb"), protocol=4)
        print(f"grid {a.archive}/{a.arm}: {len(D['G']):,} intervals, nodes {D['nodes']}, {time.time() - t0:.0f} s", flush=True)
    return D


def take_nodes(D: dict, n: int) -> dict:
    """The arm's first n nodes (all of them in every run of the plan)."""
    if n == len(D["nodes"]):
        return D
    assert 2 <= n < len(D["nodes"])
    out = dict(D)
    out["nodes"] = D["nodes"][:n]
    for k_, v in D.items():
        if isinstance(v, np.ndarray) and v.ndim == 2 and v.shape[0] == len(D["nodes"]):
            out[k_] = v[:n]
    out["frozen"] = {}                                   # the frozen models are the full arm's; not used on a subset
    return out


def load_episodes(P, arm):
    eps = [json.loads(l) for l in open(P["faults"]) if l.strip()]
    eps = [e for e in eps if e.get("event") == "episode" and e.get("fault_start") and e.get("fault_end")
           and e.get("arm", arm) == arm and int(e.get("day", P["fault_day"])) == P["fault_day"]]
    return sorted(eps, key=lambda e: e["n"])


def first_row(D, day):
    return int(np.flatnonzero(D["day"] == day)[0])


def end_row(D, day):
    return int(np.flatnonzero(D["day"] == day)[-1]) + 1


# ====================================================================== the replay loop
class Walk:
    """The replay loop for n nodes: fixed (given curves, models and thresholds, no refit) or dynamic (C1 with the
    changes in R). cfg is the design's config when dynamic and the archive's own when fixed."""

    def __init__(self, D, cfg, start, end, dynamic, m=None, R=frozenset(), cap=True, a1=True, k_fixed=None, peer_min=3,
                 W=W_BASE, sigs=SIGS, r7=False):
        self.r7 = bool(r7)
        self.D, self.cfg, self.start, self.end, self.dynamic = D, cfg, int(start), int(end), dynamic
        self.m, self.R, self.cap, self.a1, self.sigs = m, frozenset(R), cap, a1, list(sigs)
        self.n = n = len(D["nodes"])
        self.Wd = {s: (W_R6[s] if "R6" in self.R else int(W)) for s in SIGS}
        self.an = cfg["analysis"]
        self.G = D["G"]
        self.T = self.G * 10.0
        self.N = N = len(self.G)
        self.peer_min = int(peer_min)
        self.delta0 = KC.delta0(cfg)
        self.delta_f7 = 2.0 * self.delta0 if self.r7 else self.delta0     # R7: the design shift of F7-rel's CUSUM
        self.drow = np.full((n, N), np.nan)                               # F7-rel: the standardised design shift in force per row
        self.st = {}
        for s in self.sigs:
            st = dict(curves=[None] * n, models=[None] * n, edges=[(np.nan, np.nan)] * n, k=np.full(n, np.inf),
                      cal=np.zeros(n, bool), g=np.zeros(n), inS=np.zeros(n, bool),
                      ell=np.full((n, N), np.nan), phi=np.full((n, N), np.nan), S=np.zeros((n, N), bool),
                      krow=np.full((n, N), np.nan), calrow=np.zeros((n, N), bool),
                      floor=np.full(n, np.nan),                      # R3
                      xstart=np.full((n, N), -1, np.int32),          # the row that starts the excursion a row is in
                      xs=[-1] * n, xpk=[0.0] * n, exc=[[] for _ in range(n)],   # live excursions [start, close, peak, last refit that counted it]
                      used=np.full((n, N), -1, np.int32))            # last refit row whose window held the row
            if not dynamic:
                fz = D["frozen"][s]
                st["curves"] = [Curve.from_dict(c) for c in fz["curves"]]
                st["models"] = [K.model_from_dict(m_) for m_ in fz["models"]]
                st["k"] = np.array([k_fixed[s][i] if k_fixed and s in k_fixed else st["models"][i].h / LN10 for i in range(n)], float)
            else:
                st["cal"][:] = True
            self.st[s] = st
        self.f7_peer = True if dynamic else bool(D["frozen"]["F7"]["peer"])
        self.trusted = np.zeros((n, N), bool)
        self.open_on = [-1] * n
        self.open_e0 = [-1] * n
        self.open_saved: list = [[] for _ in range(n)]
        self.node_spans: list = []                       # (unit, onset row, close row, seconds, mistake, excursion start)
        self.refits: list = []
        self.refit_row = np.full(N, -1, int)
        self.floor_events: list = []
        self.fit_seconds = 0.0

    # ------------------------------------------------------------ values under given curves
    def own(self, s, curves, lo, hi):
        D = self.D
        out = np.full((self.n, hi - lo), np.nan)
        for i in range(self.n):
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
        f = np.isfinite(e)
        ez = np.where(f, e, 0.0)
        acc = ez.sum(axis=0)[None, :] - ez
        cnt = f.sum(axis=0)[None, :] - f
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(cnt >= self.peer_min, e - acc / np.maximum(cnt, 1), np.nan)

    def a1_ratio(self, n, mu0, fin):
        nz = np.where(fin, n, 0.0)
        mz = np.where(fin, mu0, 0.0)
        pc = fin.sum(axis=0)[None, :] - fin
        pn = nz.sum(axis=0)[None, :] - nz
        pm = mz.sum(axis=0)[None, :] - mz
        r = np.where(pc >= self.peer_min, (pn + A_PEER) / (pm + A_PEER), 1.0)
        return np.maximum(1.0, r), pc

    def bins(self, s, edges, lo, hi):
        D = self.D
        if not self.dynamic:
            return D["bin"][:, lo:hi]
        lnx = D["lnx7" if s == "F7" else "lnx11"]
        return np.stack([hbins(lnx[i, lo:hi], *edges[i]) for i in range(self.n)])

    def values(self, s, curves, edges, lo, hi):
        D = self.D
        o = self.own(s, curves, lo, hi)
        b = self.bins(s, edges, lo, hi)
        okx = (b >= 0)
        if s == "F7":
            e = self.peer_rel(o) if self.f7_peer else o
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
        nb = N_HBINS if self.dynamic else int(D["n_bins_frozen"])
        ell = np.full((self.n, hi - lo), np.nan)
        for i in range(self.n):
            m = models[i]
            if m is None:
                continue
            if s == "F7":
                ell[i] = self.cont_inc(v["e"][i], np.maximum(v["bins"][i], 0), v["ok"][i], self.G[lo:hi], m, nb)
                if self.dynamic:
                    sg = m.sigma_vec(max(nb, int(v["bins"][i].max()) + 1))
                    with np.errstate(invalid="ignore", divide="ignore"):
                        self.drow[i, lo:hi] = (1.0 - m.rho) * m.delta0 / sg[np.clip(v["bins"][i], 0, len(sg) - 1)]
            else:
                ell[i] = K.count_increments(D["n11"][i, lo:hi], v["mu0"][i] * v["ratio"][i], v["ok"][i], m)
        return ell, v

    def cont_inc(self, e, bins, ok, g, model, nb):
        if not self.r7:
            return K.cont_increments(e, bins, ok, g, model, nb)             # the registered increment, exactly
        return cont_increments_r7(e, bins, ok, g, model, nb)[0]

    # ------------------------------------------------------------ one hour under the models in force
    def advance(self, a, b):
        D = self.D
        R2, R4 = "R2" in self.R, "R4" in self.R
        lo = a - 1 if a > self.start else a
        for s in self.sigs:
            st = self.st[s]
            keep = self.drow[:, lo].copy()
            ell, _ = self.increments(s, st["curves"], st["models"], st["edges"], lo, b)
            if lo < a:
                self.drow[:, lo] = keep                      # the row before the hour keeps the d it was judged under
            ell = ell[:, a - lo:]
            st["ell"][:, a:b] = ell
            for i in range(self.n):
                k = float(st["k"][i])
                cap = (k + CAP_EXTRA) * LN10 if (self.cap and np.isfinite(k)) else float("inf")
                rearm = REARM_FRAC * k if R4 else k - 1.0
                was = bool(st["inS"][i])
                pr = D["present"][i, a:b]
                phi, sv, st["g"][i], st["inS"][i] = run_path(ell[i], pr, float(st["g"][i]), was, k, rearm, cap, bool(st["cal"][i]))
                st["phi"][i, a:b] = phi
                st["S"][i, a:b] = sv
                st["krow"][i, a:b] = k
                st["calrow"][i, a:b] = st["cal"][i]
                # live excursions: from the last row with G = 0 to the next row with G = 0
                xs, xpk, exc, xst = st["xs"][i], st["xpk"][i], st["exc"][i], st["xstart"][i]
                prev = was
                for j in np.flatnonzero(pr).tolist():
                    r = a + j
                    p = phi[j]
                    if p == 0.0:
                        if xpk > 0.0:
                            exc.append([xs, r, xpk, -1])
                        xs, xpk = r, 0.0
                    else:
                        if xs < 0:
                            xs = r
                        if p > xpk:
                            xpk = p
                    xst[r] = xs
                    if sv[j] and not prev:
                        st["floor"][i] = np.nan              # R3: the floor is dropped when the unit alarms
                    prev = bool(sv[j])
                st["xs"][i], st["xpk"][i] = xs, xpk
        # the node's state: any judged signal in S. A suspicion that ends within 300 s is a mistake: its rows are
        # trusted from its end on; a longer one's rows never are. R2: the rows from the excursion's start to the onset
        # are withdrawn at the onset and returned with a mistake's own rows.
        for i in range(self.n):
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
                        self.open_e0[i] = r
                        self.open_saved[i] = []
                    if R2:
                        e0 = min(int(self.st[s]["xstart"][i, r]) for s in self.sigs if self.st[s]["S"][i, r])
                        if 0 <= e0 < self.open_e0[i]:
                            hi = self.open_e0[i]
                            self.open_saved[i].append((e0, hi, self.trusted[i, e0:hi].copy()))
                            self.trusted[i, e0:hi] = False
                            self.open_e0[i] = e0
                else:
                    if on >= 0:
                        dur = (self.G[r] - self.G[on]) * 10.0
                        mistake = dur <= MISTAKE_S
                        if mistake:
                            self.trusted[i, on:r] = D["present"][i, on:r]
                            for lo_, hi_, sv_ in self.open_saved[i]:
                                self.trusted[i, lo_:hi_] = sv_
                        self.node_spans.append((i, on, r, dur, mistake, self.open_e0[i]))
                        self.open_saved[i] = []
                        on = -1
                    self.trusted[i, r] = True
            self.open_on[i] = on

    # ------------------------------------------------------------ R5: the record behind M_u
    @staticmethod
    def replay_closed_peak(p, rows, wcum):
        """(a): the largest peak (natural-log units) among the replay's excursions that closed inside the window
        and have no withheld row between their first and last row in time."""
        n = len(p)
        pos = p > 0.0
        if not pos.any():
            return 0.0
        d = np.diff(np.concatenate([[0], pos.astype(np.int8), [0]]))
        starts, ends = np.flatnonzero(d == 1), np.flatnonzero(d == -1)      # runs [start, end); the zero row that closes one is `end`
        keep = ends < n
        starts, ends = starts[keep], ends[keep]
        if not len(starts):
            return 0.0
        first = np.maximum(starts - 1, 0)                                    # the zero row that starts it (or the window's first row)
        clean = (wcum[rows[ends]] - wcum[rows[first] + 1]) == 0
        pk = np.maximum.reduceat(np.concatenate([p, [0.0]]), np.column_stack([starts, ends]).ravel())[::2]
        return float(pk[clean].max()) if clean.any() else 0.0

    def live_record_peak(self, s, i, a, g_ref, wcum):
        """(b): the largest live phi among the unit's excursions that closed within the 60,480 intervals before the
        refit and hold no row withheld at the refit."""
        best = 0.0
        for x in reversed(self.st[s]["exc"][i]):
            if self.G[x[1]] < g_ref - RECORD_G:
                break
            if wcum[x[1]] - wcum[x[0]] > 0:
                continue
            x[3] = a
            if x[2] > best:
                best = x[2]
        return best

    # ------------------------------------------------------------ the hourly refit (dynamic)
    def refit(self, a, g_ref):
        D, an, n = self.D, self.an, self.n
        R1, R3, R5 = "R1" in self.R, "R3" in self.R, "R5" in self.R
        t0 = time.time()
        width, min_n, margin = an["bin_width_lnx"], an["min_intervals_per_curve_bin"], an["range_margin_frac"]
        rec = {"a": int(a), "t": float(g_ref * 10.0), "sig": {}}
        wcum = [np.concatenate([[0], np.cumsum(D["present"][i, :a] & ~self.trusted[i, :a])]) for i in range(n)] if R5 else None
        for s in self.sigs:
            st = self.st[s]
            vkey, xkey = ("v7", "lnx7") if s == "F7" else ("v11", "lnx11")
            idxs = []
            for i in range(n):
                cand = np.flatnonzero(self.trusted[i, :a] & D[vkey][i, :a])
                idxs.append(cand[-self.Wd[s]:])
            if all(len(x) == 0 for x in idxs):
                continue
            edges, curves = [], []
            if s == "F11":
                per = [float(np.mean(D["w11"][i, x])) * 8640.0 for i, x in enumerate(idxs) if len(x)]
                med = float(np.median(per)) if per else 0.0
                floor = (1.0 / med if med > 0 else 0.0) * float(an["count_floor_per_node_day"])
            for i in range(n):
                x = idxs[i]
                st["used"][i, x] = a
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
            v = self.values_dyn(s, curves, edges, a0, a)
            models, units = [], []
            for i in range(n):
                x = idxs[i] - a0
                u = {"n_win": int(len(x)), "first_row": int(idxs[i][0]) if len(x) else None,
                     "lo": edges[i][0], "hi": edges[i][1], "curve_ok": bool(curves[i].ok)}
                mb = self.live_record_peak(s, i, a, g_ref, wcum[i]) if R5 else None
                if not len(x) or not curves[i].ok:
                    mx = mb if R5 else 0.0
                    models.append(None); u.update(max_phi=mx, k_unit=max(K_MIN, self.m * mx), evidence=0, record_live=mb); units.append(u)
                    continue
                bn, ok, g = v["bins"][i, x], v["ok"][i, x], self.G[idxs[i]]
                if s == "F7":
                    E = v["e"][i, x]
                    rho = K.fit_ar1(E, ok, g)
                    uu = K.innovations(E, ok, g, rho)
                    sig, df, n_in = K.fit_scale_df(uu, bn)
                    mdl = K.ContModel(rho=rho, sigma_u=sig, weights=K.bin_weights(bn, ok), df=df, clip=float(an["huber_c"]),
                                      delta0=self.delta_f7, knee=None, n_innov=n_in)
                    ell = self.cont_inc(E, bn, ok, g, mdl, N_HBINS)
                    u.update(rho=rho, df=df)
                else:
                    E = v["mu0"][i, x]
                    mu0 = {int(bb): float(np.median(E[ok & (bn == bb)])) for bb in np.unique(bn[ok])}
                    mdl = K.CountModel(r0=float(an["count_design_ratio"]), size=float(curves[i].nb_size), mu0=mu0,
                                       weights=K.bin_weights(bn, ok), mu_min=float(an.get("count_llr_min_mu", 0.1)))
                    ell = K.count_increments(D["n11"][i, idxs[i]], E * v["ratio"][i, x], ok, mdl)
                    u.update(size=float(curves[i].nb_size), floor=floor)
                pth = path_vec(ell)
                if R5:
                    ma = self.replay_closed_peak(pth, idxs[i], wcum[i]) / LN10
                    mx = max(ma, mb)
                    u.update(record_replay=ma, record_live=mb, replay_max=float(np.max(pth)) / LN10 if len(pth) else 0.0)
                else:
                    mx = float(np.max(pth)) / LN10 if len(ell) else 0.0
                u.update(max_phi=mx, k_unit=max(K_MIN, self.m * mx), evidence=int(np.isfinite(ell).sum()))
                models.append(mdl); units.append(u)
            kp = max(u["k_unit"] for u in units)
            st["curves"], st["models"], st["edges"] = curves, models, edges
            kin = np.empty(n)
            for i in range(n):
                rule = units[i]["k_unit"] if R1 else kp
                ki = rule
                if R3 and not st["inS"][i]:
                    ph = float(st["g"][i]) / LN10
                    fl = float(st["floor"][i])
                    if fl == fl and ph < rule:
                        fl = float("nan")                                    # dropped: phi is below the rule's k
                    if fl != fl and rule < ph + 1.0:
                        fl = ph + 1.0                                        # set once
                        self.floor_events.append({"a": int(a), "signal": s, "unit": i, "phi": ph, "rule_k": float(rule), "floor": fl})
                    if fl == fl:
                        ki = max(rule, fl)
                    st["floor"][i] = fl
                else:
                    st["floor"][i] = np.nan
                kin[i] = ki
                units[i]["k"] = float(ki)
            st["k"][:] = kin
            st["cal"][:] = [u["n_win"] < MIN_CAL for u in units]
            rec["sig"][s] = {"k": kp, "k_in_force": kin.copy(), "units": units, "curves": curves, "models": models, "edges": edges,
                             "cal": st["cal"].copy()}
        self.refits.append(rec)
        self.fit_seconds += time.time() - t0

    def values_dyn(self, s, curves, edges, lo, hi):
        return self.values(s, curves, edges, lo, hi)

    def run(self, verbose=False):
        g0 = self.G[self.start]
        r = 0
        last_a = None
        while True:
            a = int(np.searchsorted(self.G, g0 + REFIT_G * r))
            b = min(int(np.searchsorted(self.G, g0 + REFIT_G * (r + 1))), self.end)
            if a >= self.end:
                break
            if b > a:                                        # hours without rows are skipped, as x16_walkforward.py has it
                if self.dynamic and r > 0 and a != last_a:
                    self.refit(a, g0 + REFIT_G * r)
                    last_a = a
                    if verbose and len(self.refits) % 24 == 0:
                        x = self.refits[-1]["sig"]
                        print(f"  {utc(self.T[a])} day {self.D['day'][a]}: " + ", ".join(
                            f"{s} k {np.min(x[s]['k_in_force']):.1f}–{np.max(x[s]['k_in_force']):.1f}" for s in x), flush=True)
                self.refit_row[a:b] = len(self.refits) - 1
                self.advance(a, b)
            r += 1
        return self

    # ------------------------------------------------------------ reading a finished walk
    def model_set(self, s, row):
        if not self.dynamic:
            return self.st[s]["curves"], self.st[s]["edges"]
        r = self.refits[self.refit_row[row]] if self.refit_row[row] >= 0 else None
        return (r["sig"][s]["curves"], r["sig"][s]["edges"]) if r and s in r["sig"] else ([None] * self.n, [(np.nan, np.nan)] * self.n)

    def rows_of_days(self, days):
        return np.flatnonzero(np.isin(self.D["day"], days))

    def spans(self, s, i):
        return spans_of(self.st[s]["S"][i], self.D["present"][i])

    def exposure(self, s, days, unit=None):
        """Rows with evidence where an alarm is possible (EXPLORE-16's exposure; §11 point 6)."""
        st = self.st[s]
        m = np.isin(self.D["day"], days)[None, :] & np.isfinite(st["ell"]) & ~st["calrow"]
        return int(m.sum()) if unit is None else int(m[unit].sum())

    def onsets(self, s, days):
        return {i: [on for on, _ in self.spans(s, i) if self.D["day"][on] in days] for i in range(self.n)}

    def fault_td(self, s, i, win):
        """RD's detection rule on both archives (§11 point 11): continuous CUSUM, from the fault's start to the first
        row in state S, no time when the signal is in S at the start, censored at the archive's censor."""
        st, pr, tt = self.st[s], self.D["present"][i], self.T
        pre = np.flatnonzero((tt + 10.0 <= win["onset"]) & pr)
        in_s0 = bool(len(pre) and st["S"][i, pre[-1]])
        after = np.flatnonzero((tt + 10.0 > win["onset"]) & st["S"][i] & pr)
        td = float(tt[after[0]] + 10.0 - win["onset"]) if len(after) else float("inf")
        det = (not in_s0) and np.isfinite(td) and td <= win["censor"]
        return {"td": td if det else None, "in_s_at_start": in_s0, "onset_row": int(after[0]) if det else None,
                "phi_at_start": float(st["phi"][i, pre[-1]]) if len(pre) else 0.0}

    def fault_td_x16(self, s, i, win, restarted=False, at_onset_rule=True):
        """x16_walkforward.Walk.fault_td (first row with phi >= k after the fault's start; A10's rule). With
        at_onset_rule False it is the kill test's own rule (stages._fault_field without td_rule): no exclusion."""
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
        cens = (not np.isfinite(td)) or td > win["censor"]
        return {"td": None if (at_onset and at_onset_rule) or cens else td, "at_onset": at_onset,
                "max_excess_phi": float(np.max(phi[infw] - kr[infw])) if infw.any() else float("nan"),
                "alarm_in_fault": bool(np.isfinite(td) and td <= win["end"] - win["onset"]) and not at_onset}

    def time_to_trust(self, sv, i, win):
        tt, pr = self.T, self.D["present"][i]
        ie = np.flatnonzero((tt < win["end"]) & pr)[-1]
        if not sv[ie]:
            return None
        later = np.flatnonzero(pr & (np.arange(self.N) > ie) & ~sv)
        if not len(later):
            return {"s": float(tt[np.flatnonzero(pr)[-1]] + 10.0 - win["end"]), "censored": True}
        return {"s": float(tt[later[0]] + 10.0 - win["end"]), "censored": False}

    def size_of_span(self, s, i, on, off):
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

    def alarm_rows(self, s, days, last_day):
        """Every suspicion whose onset is on one of the days: unit, span, k, step, size (PLAN-14-16 §14), and whether
        it is at design size (PLAN-17-18 §2: at least 600 s, and F7 median residual >= Delta0 / F11 observed over
        expected, against mu0, >= the design ratio)."""
        D = self.D
        end_ = int(self.rows_of_days([last_day])[-1]) + 1
        r0 = float(self.an["count_design_ratio"])
        out = []
        for i in range(self.n):
            for on, off in self.spans(s, i):
                if D["day"][on] not in days:
                    continue
                open_ = off is None or off >= end_
                e = end_ if open_ else off
                last = np.flatnonzero(D["present"][i, :e])[-1] if open_ else off
                sz = self.size_of_span(s, i, on, e)
                dur = float((self.G[last] - self.G[on]) * 10.0)
                big = (sz.get("in_delta0") is not None and sz["in_delta0"] >= 1.0) if s == "F7" else \
                      (sz.get("obs_over_exp") is not None and sz["obs_over_exp"] >= r0)
                ss = D["step_start"][i, on]
                out.append({"signal": s, "unit": D["nodes"][i], "day": int(D["day"][on]), "onset_utc": utc(self.T[on]),
                            "rearm_utc": "" if open_ else utc(self.T[off]), "suspected_s": dur, "open_at_end": bool(open_),
                            "k": float(self.st[s]["krow"][i, on]), "phi_onset": float(self.st[s]["phi"][i, on]),
                            "seg": D["seg"][i, on], "level_pct": float(D["level"][i, on]), "transient": bool(D["transient"][i, on]),
                            "in_repair": bool(D["in_repair"][i, on]), "s_since_step": float(self.T[on] - ss) if np.isfinite(ss) else None,
                            "at_design_size": bool(dur >= 600.0 and big), **{"size_" + k_: v_ for k_, v_ in sz.items()}})
        return sorted(out, key=lambda r: r["onset_utc"])

    # ------------------------------------------------------------ the checks on the rules (PLAN §2)
    def node_suspicions(self):
        """Closed node suspicions and the ones still open at the end: (unit, onset, close or None, seconds, mistake,
        excursion start as R2 has it, or as it would have it when R2 is off)."""
        out = []
        for i, on, r, dur, mistake, e0 in self.node_spans:
            out.append({"unit": i, "on": on, "close": r, "dur": dur, "mistake": mistake})
        for i in range(self.n):
            if self.open_on[i] >= 0:
                on = self.open_on[i]
                last = int(np.flatnonzero(self.D["present"][i, :self.end])[-1])
                out.append({"unit": i, "on": on, "close": None, "dur": float((self.G[last] - self.G[on]) * 10.0), "mistake": False})
        for x in out:                                    # the excursion start, computed from the saved paths (not from R2's own state)
            i, on, cl = x["unit"], x["on"], x["close"] if x["close"] is not None else self.end
            e0 = on
            for s in self.sigs:
                rows = on + np.flatnonzero(self.st[s]["S"][i, on:cl] & self.D["present"][i, on:cl])
                if len(rows):
                    e0 = min(e0, int(self.st[s]["xstart"][i, rows].min()))
            x["e0"] = e0
        return sorted(out, key=lambda x: x["on"])

    def check_i1(self):
        """No row between a long suspicion's excursion start and its re-arm is in any later window (a refit after the
        onset row) or record (a live excursion counted at such a refit)."""
        viol = []
        for x in self.node_suspicions():
            if x["mistake"]:
                continue
            i, e0, on = x["unit"], x["e0"], x["on"]
            cl = x["close"] if x["close"] is not None else self.end
            for s in self.sigs:
                st = self.st[s]
                w = int((st["used"][i, e0:cl] > on).sum())
                rec = sum(1 for e in st["exc"][i] if e[3] > on and e[0] < cl and e[1] > e0)
                if w or rec:
                    viol.append({"unit": self.D["nodes"][i], "signal": s, "onset_utc": utc(self.T[on]), "excursion_start_utc": utc(self.T[e0]),
                                 "rows_before_onset": int(self.D["present"][i, e0:on].sum()), "rows_in_later_windows": w, "excursions_in_later_records": rec})
        long_ = [x for x in self.node_suspicions() if not x["mistake"]]
        return {"holds": not viol, "long_suspicions": len(long_), "violations": viol}

    def check_i2(self):
        """No onset on the first row after a refit unless phi rose on that row (above its value on the unit's
        previous row)."""
        viol, n_first = [], 0
        for s in self.sigs:
            st = self.st[s]
            for i in range(self.n):
                rows = np.flatnonzero(self.D["present"][i])
                pos = {int(r): j for j, r in enumerate(rows)}
                for on, _ in self.spans(s, i):
                    j = pos[on]
                    if j == 0 or self.refit_row[rows[j - 1]] == self.refit_row[on]:
                        continue
                    n_first += 1
                    p0, p1 = float(st["phi"][i, rows[j - 1]]), float(st["phi"][i, on])
                    if not p1 > p0:
                        viol.append({"unit": self.D["nodes"][i], "signal": s, "onset_utc": utc(self.T[on]), "day": int(self.D["day"][on]),
                                     "phi_before": p0, "phi_at": p1, "k_before": float(st["krow"][i, rows[j - 1]]), "k_at": float(st["krow"][i, on])})
        return {"holds": not viol, "onsets_on_a_first_row_after_a_refit": n_first, "violations": viol}


# ====================================================================== replication 1: every change off = EXPLORE-16
def replicate_c1(a) -> None:
    t0 = time.time()
    assert a.archive == "confirm" and a.arm == "dedicated"
    P = ARCHIVES["confirm"]
    cfg = KC.load(DESIGN_CONFIG)
    D = load_grid(a, P)
    ref_dir = os.path.join(ROOT, "sigphi", "tests", "out", "explore-16")
    mism = []
    D16 = pickle.load(open(os.path.join(ref_dir, "grid.pkl"), "rb"))
    for k_ in ("G", "day", "present", "bin", "v7", "lnx7", "y7", "z7", "v11", "lnx11", "n11", "w11", "transient", "in_repair", "level", "step_start"):
        if not np.array_equal(D[k_], D16[k_], equal_nan=D[k_].dtype.kind == "f"):
            mism.append(f"grid column {k_} differs from explore-16/grid.pkl")
    Z = dict(np.load(os.path.join(ref_dir, "W8640_m1.25", "rows.npz")))
    ref = json.load(open(os.path.join(ref_dir, "W8640_m1.25", "summary.json")))
    w = Walk(D, cfg, 0, len(D["G"]), dynamic=True, m=1.25, R=frozenset(), cap=True, a1=True, peer_min=3, W=8640).run(verbose=True)
    rows = {}
    for name, mine in [("trusted", w.trusted), ("refit_row", w.refit_row)] + [(f"{s}_{k_}", w.st[s][k_]) for s in SIGS for k_ in ("ell", "phi", "S", "krow", "calrow")]:
        same = np.array_equal(mine, Z[name], equal_nan=mine.dtype.kind == "f")
        rows[name] = bool(same)
        if not same:
            mism.append(f"{name}: {int((~((mine == Z[name]) | ((mine != mine) & (Z[name] != Z[name])))).sum())} values differ from the saved run")
    eps = load_episodes(P, a.arm)
    arch_cfg = KC.load(P["config"])
    ni = {u: i for i, u in enumerate(D["nodes"])}
    tds = {}
    for ep in eps:
        s = CLAIM.get(ep["fault"])
        if not s:
            continue
        win = S._episode_windows(ep, arch_cfg)
        mine = w.fault_td(s, ni[ep["node"]], win)["td"]
        old = w.fault_td_x16(s, ni[ep["node"]], win)["td"]
        sv = next(e for e in ref["episodes"] if e["n"] == ep["n"])[s]["td"]
        tds[ep["n"]] = {"signal": s, "rd_rule": mine, "x16_rule": old, "saved": sv}
        if not (mine is not None and old is not None and sv is not None and abs(mine - sv) < 1e-9 and abs(old - sv) < 1e-9):
            mism.append(f"episode {ep['n']} {s}: T_D {mine} (RD rule) / {old} (x16 rule) vs saved {sv}")
    T710 = P["groups"]["7–10"]
    ons = {s: sum(len(v) for v in w.onsets(s, T710).values()) for s in SIGS}
    susp = {s: float((w.st[s]["S"] & D["present"] & np.isin(D["day"], T710)[None, :]).sum()) * 10.0 for s in SIGS}
    for s in SIGS:
        if ons[s] != ref["alarms"][s]["days_7_10"]["onsets"] or susp[s] != ref["suspected_s_days_7_10"][s] \
                or w.exposure(s, T710) != ref["alarms"][s]["days_7_10"]["exposure"]:
            mism.append(f"{s}: onsets {ons[s]}, suspected {susp[s]}, exposure {w.exposure(s, T710)} vs the saved summary")
    out = {"what": "x17 with every change off against EXPLORE-16's saved run W8640_m1.25 (rows.npz, every row; summary.json)",
           "arrays_identical": rows, "refits": len(w.refits), "onsets_days_7_10": ons, "suspected_s_days_7_10": susp, "claimed_td": tds,
           "mismatches": mism, "seconds": time.time() - t0, "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0}
    json.dump(out, open(os.path.join(a.out, "replication_c1.json"), "w"), indent=1, default=jdefault)
    print(json.dumps({k_: v for k_, v in out.items() if k_ != "claimed_td"}, indent=1, default=jdefault))
    if mism:
        raise SystemExit("replication failed: stop (PLAN §3 item 2)")
    print("replication of EXPLORE-16's saved run: identical on every row", flush=True)


# ====================================================================== replication 2: an archive's registered records
def replicate_frozen(a) -> None:
    """Given the archive's frozen model and no refit, the loop reproduces the registered alarms and exposure per
    unit on the judged days (verdict.json, fa.per_unit_test) and the registered detection records of F7 and F11
    (faults.json: td_unit where the archive has A10's rule, td_s by the kill test's own rule otherwise). Prints pass
    or fail and the registered numbers only."""
    t0 = time.time()
    P = ARCHIVES[a.archive]
    cfg = KC.load(P["config"])
    D = load_grid(a, P)
    assert a.nodes == len(D["nodes"]), "the frozen replication runs on the whole arm"
    nodes = D["nodes"]
    ni = {u: i for i, u in enumerate(nodes)}
    verdict = json.load(open(os.path.join(P["work"], "stages", "verdict.json")))
    faults = json.load(open(os.path.join(P["work"], "stages", "faults.json")))
    judged = P["groups"][P["judged"]]
    assert list(verdict["test_days"]) == judged and int(faults["day"]) == P["fault_day"]
    mism, out = [], {"archive": a.archive, "arm": a.arm, "frozen": {s: {"variant": D["frozen"][s]["variant"], "peer": D["frozen"][s]["peer"]} for s in SIGS}}
    pmf = int(D["peer_min_frozen"])
    # the grid's values against checks.PartSet.residuals with the frozen curves
    w0 = Walk(D, cfg, 0, len(D["G"]), dynamic=False, cap=False, a1=False, peer_min=pmf)
    for s, key in (("F7", "E7"), ("F11", "E11")):
        v = w0.values(s, w0.st[s]["curves"], None, 0, w0.N)
        mine = v["e"] if s == "F7" else v["mu0"]
        same = (np.isfinite(mine) == np.isfinite(D[key])) & (np.isclose(mine, D[key], rtol=1e-12, atol=1e-12) | ~np.isfinite(mine))
        if not same.all():
            mism.append(f"{s}: {int((~same).sum())} grid values differ from PartSet.residuals")
    # (1) registered alarms and exposure on the judged days, per unit
    sj, ej = first_row(D, judged[0]), end_row(D, judged[-1])
    wf = Walk(D, cfg, sj, ej, dynamic=False, cap=False, a1=False, peer_min=pmf).run()
    out["alarms"] = {}
    for s in SIGS:
        fl = verdict["arms"][a.arm]["fields"][s]
        assert fl["variant"] == D["frozen"][s]["variant"]
        fa = fl["parts"][list(fl["parts"])[0]]["fa"]["per_unit_test"]
        ons = wf.onsets(s, judged)
        for u, i in ni.items():
            ex = int(np.isfinite(wf.st[s]["ell"][i, sj:ej]).sum())
            pr = D["present"][i, sj:ej]
            if not np.allclose(K.cusum_path(wf.st[s]["ell"][i, sj:ej][pr]) / LN10, wf.st[s]["phi"][i, sj:ej][pr], atol=1e-9):
                mism.append(f"{s} {u}: the chunked loop's path differs from cusum.cusum_path")
            if len(ons[i]) != fa[u]["frozen_alarms"] or ex != fa[u]["exposure"]:
                mism.append(f"{s} {u}: alarms / exposure differ from verdict.json")
        out["alarms"][s] = {"registered_per_unit": {u: fa[u]["frozen_alarms"] for u in nodes}, "registered_exposure": {u: fa[u]["exposure"] for u in nodes},
                            "reproduced": all(len(ons[ni[u]]) == fa[u]["frozen_alarms"] and
                                              int(np.isfinite(wf.st[s]["ell"][ni[u], sj:ej]).sum()) == fa[u]["exposure"] for u in nodes)}
    # (2) the registered detection records
    eps = {e["n"]: e for e in load_episodes(P, a.arm)}
    wd = Walk(D, cfg, first_row(D, P["fault_day"]), end_row(D, P["fault_day"]), dynamic=False, cap=False, a1=False, peer_min=pmf).run()
    a10 = KC.optional(cfg, ("analysis", "real_faults", "td_rule")) == "below_at_onset"
    recs = []

    def same_num(x, y):
        return (x is None and y is None) or (x is not None and y is not None and (x == y or abs(float(x) - float(y)) <= 1e-6 * max(1.0, abs(float(y)))))
    for rec in faults["episodes"]:
        if rec["arm"] != a.arm:
            continue
        ep = eps[rec["n"]]
        win = S._episode_windows(ep, cfg)
        for s in SIGS:
            if s not in rec["fields"]:
                continue
            fr = rec["fields"][s]
            for j, u in enumerate(fr["units"]):
                if a10:
                    ref = fr["td_unit"][u]
                    new = wd.fault_td_x16(s, ni[u], win, restarted=True)
                    ok = same_num(new["td"], ref["td_s"]) and new["at_onset"] == ref["alarm_at_onset"] and \
                        new["alarm_in_fault"] == ref["alarm_in_fault"] and same_num(new["max_excess_phi"], ref["max_excess_phi"])
                    reg = ref["td_s"]
                else:
                    reg = fr["td_s"][j]
                    reg = None if reg is None or not np.isfinite(float(reg)) else float(reg)
                    new = wd.fault_td_x16(s, ni[u], win, restarted=True, at_onset_rule=False)
                    ok = same_num(new["td"], reg)
                recs.append({"n": rec["n"], "fault": rec["fault"], "signal": s, "unit": u, "registered_td_s": reg, "reproduced": bool(ok)})
                if not ok:
                    mism.append(f"episode {rec['n']} {s} {u}: the detection record differs from faults.json")
    out["detection_records"] = recs
    out["mismatches"] = mism
    out["seconds"] = time.time() - t0
    out["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    json.dump(out, open(os.path.join(a.out, f"replication_frozen_{a.archive}_{a.arm}.json"), "w"), indent=1, default=jdefault)
    print(f"{a.archive}/{a.arm}: frozen model, no refit — " + ("PASS" if not mism else "FAIL: " + "; ".join(mism)))
    for s in SIGS:
        x = out["alarms"][s]
        print(f"  {s} ({out['frozen'][s]['variant']}) registered alarms days {P['judged']}: " + ", ".join(f"{u} {v}" for u, v in x["registered_per_unit"].items())
              + f"; exposure {sum(x['registered_exposure'].values()):,}; reproduced: {x['reproduced']}")
    print("  registered td_s: " + "; ".join(f"ep {r['n']} {r['fault']} {r['signal']} {td_txt(r['registered_td_s'])}" + ("" if r["reproduced"] else " (NOT reproduced)") for r in recs))
    print(f"  {out['seconds']:.0f} s, peak {out['peak_rss_mb'] / 1024:.2f} GB", flush=True)
    if mism:
        raise SystemExit("replication failed: stop")


# ====================================================================== one run
def run_tag(a, R) -> str:
    return f"{a.archive}_{a.arm}_n{a.nodes}_{changes_tag(R, a.r7)}_m{a.m:g}"


def run(a) -> None:
    t_start = time.time()
    P = ARCHIVES[a.archive]
    R = parse_changes(a.changes)
    cfg = KC.load(DESIGN_CONFIG)                         # the design's analysis settings
    arch_cfg = KC.load(P["config"])                      # episode windows, censor
    D = take_nodes(load_grid(a, P), a.nodes)
    nodes, n = D["nodes"], len(D["nodes"])
    ni = {u: i for i, u in enumerate(nodes)}
    eps = [e for e in load_episodes(P, a.arm) if e["node"] in ni]
    tag = run_tag(a, R)
    print(f"{tag}: changes {sorted(R) or 'none (C1)'}, R7 {'on' if a.r7 else 'off'}, peer minimum {a.peer_min}, windows {W_R6 if 'R6' in R else W_BASE} …", flush=True)
    w = Walk(D, cfg, 0, len(D["G"]), dynamic=True, m=a.m, R=R, cap=True, a1=True, peer_min=a.peer_min, W=W_BASE, r7=a.r7).run(verbose=True)
    G, T, day, pres = w.G, w.T, D["day"], D["present"]
    groups = dict(P["groups"])
    healthy = [d for g_ in groups.values() for d in g_]
    last_healthy = max(healthy)
    Rr: dict = {"tag": tag, "archive": a.archive, "arm": a.arm, "nodes": nodes, "peer_min": a.peer_min, "m": a.m, "changes": sorted(R), "r7": bool(a.r7),
                "windows": {s: w.Wd[s] for s in SIGS}, "refits": len(w.refits), "judged": P["judged"]}

    # ---- measures (PLAN §2) per group of healthy days
    meas = {}
    for s in SIGS:
        meas[s] = {}
        for grp, days in list(groups.items()) + [("healthy", healthy)]:
            ons = w.onsets(s, days)
            n_on = sum(len(v) for v in ons.values())
            expo = w.exposure(s, days)
            dm = np.isin(day, days)[None, :]
            srows = int((w.st[s]["S"] & pres & dm).sum())
            spans = [x for x in w.alarm_rows(s, days, max(days))]
            meas[s][grp] = {"transitions": n_on, "per_unit": {nodes[i]: len(v) for i, v in ons.items()},
                            "per_day": {int(d): int(sum(sum(1 for on in v if day[on] == d) for v in ons.values())) for d in days},
                            "exposure": expo, "node_days": expo / 8640.0, "lambda_M": n_on / (expo / 8640.0) if expo else None,
                            "suspected_s": srows * 10.0, "mean_suspected_s": (float(np.mean([x["suspected_s"] for x in spans])) if spans else None),
                            "share": srows / expo if expo else None, "P_A": 1.0 - srows / expo if expo else None,
                            "at_design_size": int(sum(1 for x in spans if x["at_design_size"])),
                            "open_at_end": int(sum(1 for x in spans if x["open_at_end"]))}
    Rr["measures"] = meas
    # F7-rel: the standardised design shift d in force, per node, over the rows with evidence (and R7's clip)
    dst = {}
    for grp, days in list(groups.items()) + [(f"day {P['fault_day']}", [P["fault_day"]])]:
        dst[grp] = {}
        for i in range(n):
            mk = np.isin(day, days) & np.isfinite(w.st["F7"]["ell"][i]) & np.isfinite(w.drow[i])
            dv = w.drow[i][mk]
            if not len(dv):
                continue
            cl = np.where(dv > 3.0, dv / 2.0 + 4.5 / dv, 3.0) if a.r7 else np.full(len(dv), 3.0)
            dst[grp][nodes[i]] = {"rows": int(len(dv)), "min": float(dv.min()), "median": float(np.median(dv)), "max": float(dv.max()),
                                  "share_above_3": float((dv > 3.0).mean()), "share_from_6": float((dv >= 6.0).mean()),
                                  "clip_max": float(cl.max()), "largest_increment_nats": float((dv * (cl - dv / 2.0)).max())}
    Rr["d_f7"] = dst
    al = sorted(w.alarm_rows("F7", healthy, last_healthy) + w.alarm_rows("F11", healthy, last_healthy), key=lambda r: r["onset_utc"])
    Rr["suspicions"] = al

    # ---- thresholds
    kt = {}
    for s in SIGS:
        recs = [rec for rec in w.refits if s in rec["sig"]]
        dy = np.array([day[min(rec["a"], w.N - 1)] for rec in recs])
        kin = np.array([rec["sig"][s]["k_in_force"] for rec in recs])
        kun = np.array([[u["k_unit"] for u in rec["sig"][s]["units"]] for rec in recs])
        kt[s] = {}
        for grp, days in list(groups.items()) + [(f"day {P['fault_day']}", [P["fault_day"]])]:
            mk = np.isin(dy, days)
            if not mk.any():
                continue
            kt[s][grp] = {"refits": int(mk.sum()),
                          "in_force": {nodes[i]: {"min": float(kin[mk, i].min()), "median": float(np.median(kin[mk, i])), "max": float(kin[mk, i].max())} for i in range(n)},
                          "rule_unit_median": {nodes[i]: float(np.median(kun[mk, i])) for i in range(n)},
                          "pooled": {"min": float(kun[mk].max(axis=1).min()), "median": float(np.median(kun[mk].max(axis=1))), "max": float(kun[mk].max(axis=1).max())},
                          "set_by": {nodes[i]: int((np.argmax(kun[mk], axis=1) == i).sum()) for i in range(n)}}
    Rr["k"] = kt
    Rr["r3_floor_events"] = [{**x, "unit": nodes[x["unit"]], "utc": utc(T[min(x["a"], w.N - 1)]), "day": int(day[min(x["a"], w.N - 1)])} for x in w.floor_events]

    # ---- the fault day: every episode, the faulted node's two signals
    def k_after(s, i, row):
        """k in force for the unit at the first refit after a row."""
        later = [rec for rec in w.refits if rec["a"] > row and s in rec["sig"]]
        return (float(later[0]["sig"][s]["k_in_force"][i]), utc(later[0]["t"])) if later else (None, None)

    sus = w.node_suspicions()
    epr = []
    for ep in eps:
        i = ni[ep["node"]]
        win = S._episode_windows(ep, arch_cfg)
        row = {"n": ep["n"], "fault": ep["fault"], "load": ep["level_pct"], "node": ep["node"], "claimed": CLAIM.get(ep["fault"]),
               "fault_s": float(ep["fault_end"] - ep["fault_start"]), "censor_s": win["censor"]}
        nsv = np.zeros(w.N, bool)
        for s in SIGS:
            nsv |= w.st[s]["S"][i]
        infw = (T + 10.0 > win["onset"]) & (T < win["end"]) & pres[i]
        for s in SIGS:
            ct = w.fault_td(s, i, win)
            tr = w.time_to_trust(w.st[s]["S"][i], i, win)
            others = sum(1 for j in range(n) if j != i for on, _ in w.spans(s, j) if win["onset"] <= T[on] + 10.0 and T[on] < win["end"])
            x = {"td": ct["td"], "in_s_at_start": ct["in_s_at_start"], "phi_at_start": ct["phi_at_start"],
                 "k": float(w.st[s]["krow"][i, np.flatnonzero(infw)[0]]) if infw.any() else None, "time_to_trust": tr,
                 "evidence_rows": int(np.isfinite(w.st[s]["ell"][i][infw]).sum()), "rows": int(infw.sum()),
                 "other_units_onsets_in_fault": others}
            if ct["onset_row"] is not None:
                on = ct["onset_row"]
                sp = next((o, f) for o, f in w.spans(s, i) if o == on)
                nsp = next(z for z in sus if z["unit"] == i and z["on"] <= on and (z["close"] is None or z["close"] > on))
                ka, ka_utc = k_after(s, i, sp[1]) if sp[1] is not None else (None, None)
                k_on = float(w.st[s]["krow"][i, on])
                x.update(k_at_onset=k_on, rearm_utc="" if sp[1] is None else utc(T[sp[1]]), node_suspicion_s=nsp["dur"],
                         node_suspicion_long=not nsp["mistake"], k_first_refit_after_rearm=ka, k_ratio=(ka / k_on if ka is not None else None),
                         faulted_rows_trusted_at_end=int((w.trusted[i] & infw).sum()),
                         faulted_rows_in_later_windows=int(((w.st["F7"]["used"][i] > on) | (w.st["F11"]["used"][i] > on))[infw].sum()))
            row[s] = x
        row["node_time_to_trust"] = w.time_to_trust(nsv, i, win)
        epr.append(row)
    Rr["episodes"] = epr

    # ---- the checks I1-I3
    i1, i2 = w.check_i1(), w.check_i2()
    i3rows = []
    for e in epr:
        s = e["claimed"]
        if not s:
            continue
        x = e[s]
        r3 = {"n": e["n"], "signal": s, "node": e["node"], "detected": x["td"] is not None}
        if x["td"] is not None:
            r3.update(k_at_onset=x["k_at_onset"], k_after=x["k_first_refit_after_rearm"], ratio=x["k_ratio"], long=x["node_suspicion_long"],
                      applies=bool(x["node_suspicion_long"]),            # §11 point 12: I3 applies to a long suspicion
                      holds=(x["k_ratio"] is None or x["k_ratio"] <= 1.25 + 1e-12) if x["node_suspicion_long"] else None)
        i3rows.append(r3)
    i3 = {"holds": all(r.get("holds") is not False for r in i3rows), "faults": i3rows}
    Rr["checks"] = {"I1": i1, "I2": i2, "I3": i3}

    # ---- the bar of §3 (stated for RD at m = 1.25 on the confirmatory archive; computed for every run)
    claimed = {s: [e for e in epr if e["claimed"] == s] for s in SIGS}
    d1 = {s: {"tds": [e[s]["td"] for e in claimed[s]], "in_s_at_start": [e[s]["in_s_at_start"] for e in claimed[s]], "limit_s": LIMIT_S[s],
              "episodes": [e["n"] for e in claimed[s]],
              "met": all(e[s]["td"] is not None and e[s]["td"] <= LIMIT_S[s] for e in claimed[s])} for s in SIGS}
    Rr["D1"] = d1
    Rr["median_td"] = {s: median_td(d1[s]["tds"]) for s in SIGS}
    Rr["node_spans"] = {"closed": len(w.node_spans), "mistakes": int(sum(1 for x in w.node_spans if x[4])),
                        "open_at_end": int(sum(1 for i in range(n) if w.open_on[i] >= 0)),
                        "untrusted_rows": {nodes[i]: int((pres[i] & ~w.trusted[i]).sum()) for i in range(n)},
                        "long": [{"unit": nodes[x["unit"]], "onset_utc": utc(T[x["on"]]), "day": int(day[x["on"]]), "seconds": x["dur"],
                                  "open": x["close"] is None, "rows_withheld_before_onset": int(pres[x["unit"], x["e0"]:x["on"]].sum())}
                                 for x in sus if not x["mistake"]]}

    od = os.path.join(a.out, tag)
    os.makedirs(od, exist_ok=True)
    pd.DataFrame(al).to_csv(os.path.join(od, "suspicions.csv"), index=False)
    rr = []
    for r, rec in enumerate(w.refits):
        for s in rec["sig"]:
            for i, u in enumerate(rec["sig"][s]["units"]):
                rr.append({"refit": r, "utc": utc(rec["t"]), "day": int(day[min(rec["a"], w.N - 1)]), "signal": s, "unit": nodes[i],
                           "k_pooled_rule": rec["sig"][s]["k"], **u})
    pd.DataFrame(rr).to_csv(os.path.join(od, "refits.csv"), index=False)
    np.savez_compressed(os.path.join(od, "rows.npz"), G=G, day=day, refit_row=w.refit_row, trusted=w.trusted,
                        F7_drow=w.drow,
                        **{f"{s}_{k_}": w.st[s][k_] for s in SIGS for k_ in ("ell", "phi", "S", "krow", "calrow", "xstart", "used")})
    pickle.dump({"refits": [{"a": rec["a"], "t": rec["t"], "sig": {s: {"k": x["k"], "k_in_force": x["k_in_force"], "edges": x["edges"],
                                                                      "curves": [c.to_dict() for c in x["curves"]],
                                                                      "models": [None if m_ is None else m_.to_dict() for m_ in x["models"]]}
                                                                  for s, x in rec["sig"].items()}} for rec in w.refits],
                 "excursions": {s: w.st[s]["exc"] for s in SIGS}, "node_spans": w.node_spans},
                open(os.path.join(od, "refits.pkl"), "wb"), protocol=4)
    Rr["seconds"] = time.time() - t_start
    Rr["fit_seconds"] = w.fit_seconds
    Rr["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    json.dump(Rr, open(os.path.join(od, "summary.json"), "w"), indent=1, default=jdefault)
    j = P["judged"]
    print(f"{tag}: " + "; ".join(
        f"{s} transitions days {j} {meas[s][j]['transitions']}, share {100 * meas[s][j]['share']:.3f} %, T_D {' / '.join(td_txt(t) for t in d1[s]['tds'])}"
        for s in SIGS) + f"; I1 {i1['holds']} I2 {i2['holds']} I3 {i3['holds']}; {Rr['seconds']:.0f} s, peak {Rr['peak_rss_mb'] / 1024:.2f} GB", flush=True)


def replicate_saved(a) -> None:
    """With R7 off, the loop reproduces a saved run of the same arguments on every row (PLAN §12 item 1)."""
    t0 = time.time()
    assert not a.r7
    P = ARCHIVES[a.archive]
    R = parse_changes(a.changes)
    D = take_nodes(load_grid(a, P), a.nodes)
    od = os.path.join(a.out, run_tag(a, R))
    Z = dict(np.load(os.path.join(od, "rows.npz")))
    w = Walk(D, KC.load(DESIGN_CONFIG), 0, len(D["G"]), dynamic=True, m=a.m, R=R, cap=True, a1=True, peer_min=a.peer_min, W=W_BASE, r7=False).run()
    res = {}
    for name, mine in [("trusted", w.trusted), ("refit_row", w.refit_row)] + [(f"{s}_{k_}", w.st[s][k_]) for s in SIGS
                                                                              for k_ in ("ell", "phi", "S", "krow", "calrow", "xstart", "used")]:
        res[name] = bool(np.array_equal(mine, Z[name], equal_nan=mine.dtype.kind == "f"))
    out = {"what": f"x17 with R7 off against the saved run {run_tag(a, R)} (rows.npz, every row)", "arrays_identical": res,
           "mismatches": [k_ for k_, v in res.items() if not v], "seconds": time.time() - t0,
           "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0}
    json.dump(out, open(os.path.join(a.out, f"replication_r7off_{run_tag(a, R)}.json"), "w"), indent=1, default=jdefault)
    print(json.dumps(out, indent=1, default=jdefault))
    if out["mismatches"]:
        raise SystemExit("replication failed: stop (PLAN §12 item 1)")


# ====================================================================== the tables of all runs
def name_of(s):
    return "F7-rel" if s == "F7" else s


def susp_table(rows):
    def size(r):
        if not r.get("size_rows"):
            return "no rows with evidence"
        if r["signal"] == "F7":
            return f"{r['size_median_residual']:+.3f} ({r['size_in_delta0']:+.2f} Δ0)"
        a_, b_ = r.get("size_obs_over_exp"), r.get("size_obs_over_exp_adjusted")
        return f"{a_:.2f} (against μ0′: {b_:.2f})" if a_ is not None else "μ0 = 0"
    return md_table([{"signal": name_of(r["signal"]), "unit": r["unit"], "day": r["day"], "onset (UTC)": r["onset_utc"],
                      "suspected (s)": f"{r['suspected_s']:,.0f}" + (" (open)" if r["open_at_end"] else ""), "k": f"{r['k']:.1f}",
                      "step": f"{r['seg']} {r['level_pct']:.0f} %" + (", transient" if r["transient"] else "") + (", in repair" if r["in_repair"] else ""),
                      "rows with evidence": r.get("size_rows", 0), "size": size(r), "at design size": "yes" if r["at_design_size"] else ""} for r in rows])


def report(a) -> None:
    runs = {}
    for p in sorted(glob.glob(os.path.join(a.out, f"{a.archive}_{a.arm}_n{a.nodes}_*", "summary.json"))):
        r = json.load(open(p))
        if bool(r.get("r7")) and not a.r7:
            continue                                     # the tables of EXPLORE-17 as first run (before PLAN §12)
        runs[(changes_tag(frozenset(r["changes"]), bool(r.get("r7"))), r["m"])] = r
    RDT = "RD+R7" if a.r7 else "RD"
    P = ARCHIVES[a.archive]
    j = P["judged"]
    fday = f"day {P['fault_day']}"
    c1 = runs.get(("C1", 1.25))
    rd = runs.get((RDT, 1.25))
    rep = [f"# EXPLORE-{a.label}: the revised dynamic design — tables ({a.archive} archive, arm `{a.arm}`, {a.nodes} nodes)\n",
           f"Generated {utc(time.time())} UTC by `sigphi/tests/x17_rd.py report` from {len(runs)} runs "
           f"({', '.join(f'{t} m={m_:g}' for t, m_ in runs)}). Exploratory, decides nothing.\n"]
    for nm in ("replication_c1.json", f"replication_frozen_{a.archive}_{a.arm}.json", "replication_frozen_killtest_dedicated.json", "replication_frozen_killtest_shared.json"):
        p = os.path.join(a.out, nm)
        if os.path.exists(p):
            x = json.load(open(p))
            rep.append(f"- `{nm}`: " + ("identical" if not x["mismatches"] else "MISMATCHES: " + "; ".join(x["mismatches"])) + f" ({x['seconds']:.0f} s, peak {x['peak_rss_mb'] / 1024:.2f} GB).")
    rep.append("")

    def tds(r, s):
        return " / ".join(("in S at onset" if q else td_txt(t)) for t, q in zip(r["D1"][s]["tds"], r["D1"][s]["in_s_at_start"]))

    def kcell(r, s, grp):
        x = r["k"][s].get(grp)
        return "—" if not x else " / ".join(f"{x['in_force'][u]['median']:.1f}" for u in r["nodes"])

    def bar(r):
        out = {}
        for s in SIGS:
            m_ = r["measures"][s][j]
            out[s] = {"D1": r["D1"][s]["met"], "transitions": m_["transitions"], "share": m_["share"]}
        return out

    # ---- one change at a time
    rep.append(f"## One change at a time against C1 (m = 1.25)\n")
    rows = []
    for t in (["C1", "C1+R7", "RD", "RD+R7"] if a.r7 else ["C1"] + CHANGES + ["RD"]):
        r = runs.get((t, 1.25))
        if not r:
            continue
        for s in SIGS:
            m_ = r["measures"][s][j]
            ck = r["checks"]
            rows.append({"run": t, "signal": name_of(s), f"transitions days {j}": m_["transitions"], "per unit": " / ".join(str(v) for v in m_["per_unit"].values()),
                         f"suspected time days {j} (s)": f"{m_['suspected_s']:,.0f}", "share": f"{100 * m_['share']:.3f} %",
                         f"k in force, median per node, days {j}": kcell(r, s, j), f"{fday}": kcell(r, s, fday),
                         "T_D of the claimed faults (s)": tds(r, s),
                         "I1 / I2 / I3": " / ".join("holds" if ck[c]["holds"] else "fails" for c in ("I1", "I2", "I3"))})
    rep.append(md_table(rows) + "\n")

    def full(r, title):
        out = [f"## {title}\n", f"{r['refits']} refits; run {r['seconds']:.0f} s (the hourly fits {r['fit_seconds']:.0f} s); peak resident memory {r['peak_rss_mb'] / 1024:.2f} GB. "
               f"Changes: {', '.join(r['changes']) or 'none'}; windows {r['windows']}; peer minimum {r['peer_min']}.\n", "### Measures (PLAN §2)\n"]
        rows_ = []
        for s in SIGS:
            for grp, m_ in r["measures"][s].items():
                if grp == "healthy":
                    continue
                rows_.append({"signal": name_of(s), "days": grp, "S-transitions": m_["transitions"], "per day": " / ".join(str(v) for v in m_["per_day"].values()),
                              "per unit": " / ".join(str(v) for v in m_["per_unit"].values()), "exposure (rows)": f"{m_['exposure']:,}",
                              "node-days": f"{m_['node_days']:.2f}", "λ_M (per node-day)": f"{m_['lambda_M']:.3f}",
                              "suspected time (s)": f"{m_['suspected_s']:,.0f}", "mean (s)": "—" if m_["mean_suspected_s"] is None else f"{m_['mean_suspected_s']:,.0f}",
                              "share": f"{100 * m_['share']:.3f} %", "P_A": f"{m_['P_A']:.5f}", "at design size": m_["at_design_size"],
                              "transitions without them": m_["transitions"] - m_["at_design_size"]})
        out.append(md_table(rows_))
        out.append("\n### The threshold in force (per node; min / median / max over the hourly refits)\n")
        rows_ = []
        for s in SIGS:
            for grp, x in r["k"][s].items():
                rows_.append({"signal": name_of(s), "days": grp, **{u: f"{x['in_force'][u]['min']:.1f} / {x['in_force'][u]['median']:.1f} / {x['in_force'][u]['max']:.1f}" for u in r["nodes"]},
                              "the rule's pooled k (max over units)": f"{x['pooled']['min']:.1f} / {x['pooled']['median']:.1f} / {x['pooled']['max']:.1f}"})
        out.append(md_table(rows_))
        if r.get("d_f7"):
            out.append("\n### F7-rel: the standardised design shift d in force (per node, over the rows with evidence: min / median / max; share of rows with d above 3)\n")
            out.append(md_table([{"days": grp, **{u: f"{x[u]['min']:.2f} / {x[u]['median']:.2f} / {x[u]['max']:.2f}; {100 * x[u]['share_above_3']:.1f} %" for u in r["nodes"] if u in x},
                                  "largest clip": f"{max(v['clip_max'] for v in x.values()):.2f}", "rows with d from 6": sum(int(round(v['share_from_6'] * v['rows'])) for v in x.values())}
                                 for grp, x in r["d_f7"].items() if x]))
        fe = r["r3_floor_events"]
        out.append(f"\nR3 floors set: {len(fe)}" + (" (" + "; ".join(f"{name_of(x['signal'])} {x['unit']} {x['utc']} φ {x['phi']:.1f}, rule k {x['rule_k']:.1f} → {x['floor']:.1f}" for x in fe[:40]) + ")" if fe else "") + ".\n")
        ns = r["node_spans"]
        out.append(f"Node suspicions: {ns['closed']} closed, {ns['mistakes']} of them within 300 s (rows returned), {ns['open_at_end']} open at the end. Rows never trusted: "
                   + ", ".join(f"{u} {v:,}" for u, v in ns["untrusted_rows"].items()) + ".\n")
        out.append(f"### Every suspicion on the healthy days\n")
        out.append(susp_table(r["suspicions"]))
        out.append(f"\n### {fday}: the episodes (the faulted node's two signals)\n")

        def trust(x):
            return "—" if x is None else (f"≥ {x['s']:,.0f}" if x["censored"] else f"{x['s']:,.0f}")

        def cell(e, s):
            return "in S at onset" if e[s]["in_s_at_start"] else td_txt(e[s]["td"])
        out.append(md_table([{"ep": e["n"], "fault": e["fault"], "load": e["load"], "node": e["node"], "claimed": name_of(e["claimed"]) if e["claimed"] else "",
                              "F11 T_D (s)": cell(e, "F11"), "F11 k": "—" if e["F11"]["k"] is None else f"{e['F11']['k']:.1f}",
                              "F7-rel T_D (s)": cell(e, "F7"), "F7 k": "—" if e["F7"]["k"] is None else f"{e['F7']['k']:.1f}",
                              "time to trust F11 / F7-rel / node (s)": f"{trust(e['F11']['time_to_trust'])} / {trust(e['F7']['time_to_trust'])} / {trust(e['node_time_to_trust'])}",
                              "other units' onsets in the fault F11 / F7": f"{e['F11']['other_units_onsets_in_fault']} / {e['F7']['other_units_onsets_in_fault']}"} for e in r["episodes"]]))
        out.append("\nThe claimed faults:\n")
        rows_ = []
        for e in r["episodes"]:
            s = e["claimed"]
            if not s:
                continue
            x = e[s]
            rows_.append({"ep": e["n"], "signal": name_of(s), "load": e["load"], "node": e["node"], "T_D (s)": cell(e, s), "limit (s)": f"{min(LIMIT_S[s], e['censor_s']):.0f}",
                          "k at onset": "—" if x.get("k_at_onset") is None else f"{x['k_at_onset']:.1f}",
                          "φ at the fault's start": f"{x['phi_at_start']:.1f}", "time to trust, signal (s)": trust(x["time_to_trust"]),
                          "node suspicion (s)": "—" if x.get("node_suspicion_s") is None else f"{x['node_suspicion_s']:,.0f}" + ("" if x["node_suspicion_long"] else " (short)"),
                          "k at the first refit after the re-arm": "—" if x.get("k_first_refit_after_rearm") is None else f"{x['k_first_refit_after_rearm']:.1f}",
                          "ratio (I3: at most 1.25)": "—" if x.get("k_ratio") is None else f"{x['k_ratio']:.3f}",
                          "faulted rows in later windows": x.get("faulted_rows_in_later_windows", "—")})
        out.append(md_table(rows_))
        ck = r["checks"]
        out.append("\n### The checks on the rules\n")
        out.append(f"- **I1** {'holds' if ck['I1']['holds'] else 'FAILS'}: {ck['I1']['long_suspicions']} long node suspicions (or open at the end); "
                   + ("no row between an excursion's start and the re-arm is in a later window or record." if ck["I1"]["holds"] else
                      f"{len(ck['I1']['violations'])} suspicion × signal pairs with rows in later windows or records: "
                      + "; ".join(f"{v['unit']} {name_of(v['signal'])} {v['onset_utc']} ({v['rows_in_later_windows']} rows, {v['excursions_in_later_records']} excursions)" for v in ck["I1"]["violations"][:30])))
        out.append(f"- **I2** {'holds' if ck['I2']['holds'] else 'FAILS'}: {ck['I2']['onsets_on_a_first_row_after_a_refit']} onsets fall on a first row after a refit; "
                   + ("φ rose on each." if ck["I2"]["holds"] else "; ".join(f"{v['unit']} {name_of(v['signal'])} {v['onset_utc']}: φ {v['phi_before']:.1f} → {v['phi_at']:.1f}, k {v['k_before']:.1f} → {v['k_at']:.1f}" for v in ck["I2"]["violations"])))
        out.append(f"- **I3** {'holds' if ck['I3']['holds'] else 'FAILS'}: " + "; ".join(
            f"ep {x['n']} {name_of(x['signal'])} " + ("not detected" if not x["detected"] else
                                                        (f"k {x['k_at_onset']:.1f} → {x['k_after']:.1f} (×{x['ratio']:.3f})" if x.get("ratio") is not None else f"k {x['k_at_onset']:.1f}, no refit after the re-arm")
                                                        + ("" if x["applies"] else " — short suspicion, I3 not applied (§11 point 12)")) for x in ck["I3"]["faults"]) + "\n")
        return out

    if rd:
        b = bar(rd)
        rep.append(f"## The bar (PLAN §3 item 5) for {RDT} at m = 1.25\n")
        lim = {"F11": 3, "F7": 9}
        rows = []
        for s in SIGS:
            rows.append({"signal": name_of(s), "D1: claimed faults within the limit": f"{tds(rd, s)} s against {LIMIT_S[s]:.0f} s: {'met' if b[s]['D1'] else 'NOT met'}",
                         f"D2: S-transitions days {j}, at most C1's": f"{b[s]['transitions']} against {lim[s]}: {'met' if b[s]['transitions'] <= lim[s] else 'NOT met'}",
                         "D2: suspected-time share at most 1 %": f"{100 * b[s]['share']:.3f} %: {'met' if b[s]['share'] <= 0.01 else 'NOT met'}"})
        rep.append(md_table(rows))
        ck = rd["checks"]
        rep.append(f"\nD3: I1 {'holds' if ck['I1']['holds'] else 'FAILS'}, I2 {'holds' if ck['I2']['holds'] else 'FAILS'}, I3 {'holds' if ck['I3']['holds'] else 'FAILS'}.\n")
        rep += full(rd, f"{RDT} (all changes), m = 1.25")
    if c1 and not a.r7:
        rep += full(c1, "C1 (every change off; EXPLORE-16's design, for reference), m = 1.25")
    for t in (["C1+R7"] if a.r7 else CHANGES):
        r = runs.get((t, 1.25))
        if r:
            rep += full(r, f"{t} alone, m = 1.25")

    rep.append(f"\n## Trade-off: λ_M on days {j} against the median detection time of the claimed faults (RD)\n")
    rows = []
    for (t, m_), r in sorted(runs.items(), key=lambda kv: (kv[0][0] != RDT, kv[0][1])):
        if t != RDT:
            continue
        for s in SIGS:
            x = r["measures"][s][j]
            rows.append({"m": f"{m_:g}", "signal": name_of(s), f"k in force, median per node, days {j}": kcell(r, s, j), f"S-transitions days {j}": x["transitions"],
                         "λ_M (per node-day)": f"{x['lambda_M']:.3f}", "share": f"{100 * x['share']:.3f} %", "median T_D (s)": td_txt(r["median_td"][s]),
                         "T_D (s)": tds(r, s), "within the limit": f"{sum(1 for t_ in r['D1'][s]['tds'] if t_ is not None and t_ <= LIMIT_S[s])} of {len(r['D1'][s]['tds'])}",
                         "I1 / I2 / I3": " / ".join("holds" if r["checks"][c]["holds"] else "fails" for c in ("I1", "I2", "I3"))})
    rep.append(md_table(rows))
    p16 = os.path.join(ROOT, "sigphi", "tests", "out", "explore-16", "replication.json")
    if a.archive == "confirm" and os.path.exists(p16):
        tro = json.load(open(p16))["frozen_tradeoff"]
        rep.append("\nBeside it, the frozen curves' over k (quoted from EXPLORE-16's replication: frozen curves, F11 with the A1 adjustment, uncapped, "
                   "T_D with the CUSUM restarted at each baseline; alarms on days 7–10 over the exposure, per node-day of 8,640 intervals):\n")
        rep.append(md_table([{"signal": name_of(r["signal"]), "k": r["k"], "alarms days 7–10": r["alarms"], "λ_M (per node-day)": f"{r['alarms'] / r['exposure'] * 8640:.3f}",
                              "claimed faults detected": f"{r['detected']} of 4", "median T_D (s)": td_txt(r["median_td"])} for r in tro]))
    rep.append("\nRun time and peak resident memory per run: " + "; ".join(f"{t} m={m_:g}: {r['seconds']:.0f} s, {r['peak_rss_mb'] / 1024:.2f} GB" for (t, m_), r in runs.items()) + ".\n")
    sfx = "_R7" if a.r7 else ""
    open(os.path.join(a.out, f"report_{a.archive}_{a.arm}{sfx}.md"), "w").write("\n".join(rep) + "\n")
    summ = {"runs": {f"{t}_m{m_:g}": r for (t, m_), r in runs.items()}}
    for nm in ("replication_c1.json", "replication_frozen_killtest_dedicated.json", "replication_frozen_killtest_shared.json", f"replication_frozen_{a.archive}_{a.arm}.json",
               f"replication_r7off_{a.archive}_{a.arm}_n{a.nodes}_RD_m1.25.json"):
        p = os.path.join(a.out, nm)
        if os.path.exists(p):
            summ[nm[:-5]] = json.load(open(p))
    json.dump(summ, open(os.path.join(a.out, f"summary_{a.archive}_{a.arm}{sfx}.json"), "w"), indent=1, default=jdefault)
    print(f"report: {len(runs)} runs → report_{a.archive}_{a.arm}{sfx}.md, summary_{a.archive}_{a.arm}{sfx}.json")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["replicate-c1", "replicate-frozen", "replicate-saved", "run", "report"])
    ap.add_argument("--out", default=os.path.join(ROOT, "sigphi", "tests", "out", "explore-17"))
    ap.add_argument("--archive", choices=list(ARCHIVES), default="confirm")
    ap.add_argument("--arm", default="dedicated")
    ap.add_argument("--nodes", type=int, default=6, help="node count: the arm's first n nodes")
    ap.add_argument("--peer-min", type=int, default=3, help="peer minimum of the F7 peer reference and of A1")
    ap.add_argument("--changes", default="RD", help="C1, RD, or a comma list of R1..R6")
    ap.add_argument("--m", type=float, default=1.25)
    ap.add_argument("--r7", action="store_true", help="R7 (PLAN §12): F7-rel's design shift 2 Delta0 with the widened clip")
    ap.add_argument("--label", default="17")
    a = ap.parse_args()
    {"replicate-c1": replicate_c1, "replicate-frozen": replicate_frozen, "replicate-saved": replicate_saved, "run": run, "report": report}[a.stage](a)


if __name__ == "__main__":
    main()
