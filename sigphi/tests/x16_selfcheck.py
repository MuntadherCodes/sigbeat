#!/usr/bin/env python3
"""EXPLORE-16: a spot check of one walk-forward run's saved outputs (sigphi/tests/out/explore-16/<tag>/), written
apart from x16_walkforward.py's loop. It covers what the frozen replication cannot: (1) phi and the state S recomputed
from the saved increments, thresholds and calibrating flags, with the cap; (2) the trusted rows recomputed from S (a
node suspicion of at most 300 s re-joins, a longer one never does); (3) six refits recomputed from scratch with ktlib
(windows, host-independent bins, fit_cont / fit_count, fit_ar1 / fit_scale_df, the A1 adjustment, the threshold):
curves exactly, models and k to 1e-9.

    killtest/.venv/bin/python sigphi/tests/x16_selfcheck.py W8640_m1.25 8640 1.25      # prints "BAD: none"
"""
import sys, os, json, pickle, math
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "killtest"))
from ktlib import config as KC
from ktlib.analysis import cusum as K
from ktlib.analysis.curves import fit_cont, fit_count, Curve
O = os.path.join(ROOT, "sigphi/tests/out/explore-16")
tag, W, m = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
D = pickle.load(open(os.path.join(O, "grid.pkl"), "rb"))
Z = dict(np.load(os.path.join(O, tag, "rows.npz")))
RF = pickle.load(open(os.path.join(O, tag, "refits.pkl"), "rb"))
cfg = KC.load(os.path.join(ROOT, "killtest/config/confirm.yaml"))
G, pres, LN10 = D["G"], D["present"], math.log(10)
N = len(G)
bad = []
# 1. phi and S from the saved increments, thresholds and calibrating flags
S = {}
for s in ("F11", "F7"):
    ell, kr, cal = Z[f"{s}_ell"], Z[f"{s}_krow"], Z[f"{s}_calrow"]
    S[s] = np.zeros((6, N), bool)
    for i in range(6):
        g = 0.0; st = False
        for j in range(N):
            if pres[i, j]:
                x = ell[i, j]; k = kr[i, j]
                if not np.isnan(x):
                    g = min(max(0.0, g + x), (k + 5) * LN10 if np.isfinite(k) else np.inf)
                p = g / LN10
                if st and p < k - 1: st = False
                elif (not st) and p >= k and not cal[i, j]: st = True
            if abs(g / LN10 - Z[f"{s}_phi"][i, j]) > 1e-9: bad.append(("phi", s, i, j)); break
            S[s][i, j] = st
        if not np.array_equal(S[s][i], Z[f"{s}_S"][i]): bad.append(("S", s, i))
# 2. trust as of each row count a: rows not in a node suspicion, plus suspicions closed before a that lasted <= 300 s
nodeS = S["F11"] | S["F7"]
def trusted_asof(i, a):
    t = np.zeros(N, bool)
    rows = np.flatnonzero(pres[i])
    on = None
    for r in rows:
        if r >= a: break
        if nodeS[i, r]:
            if on is None: on = r
        else:
            if on is not None:
                if (G[r] - G[on]) * 10 <= 300: t[on:r] = pres[i, on:r]
                on = None
            t[r] = True
    return t
for i in range(6):
    if not np.array_equal(trusted_asof(i, N), Z["trusted"][i]): bad.append(("trusted", i))
# 3. three refits recomputed from scratch with ktlib
an = cfg["analysis"]
def hb(x, lo, hi):
    return np.clip(np.floor((x - lo) / (hi - lo) * 11), 0, 10).astype(int)
for r in [0, 5, 60, 130, 200, len(RF) - 3]:
    rec = RF[r]; a = rec["a"]
    tr = [trusted_asof(i, a) for i in range(6)]
    # F7
    idx = [np.flatnonzero(tr[i][:a] & D["v7"][i, :a])[-W:] for i in range(6)]
    cur, ed = [], []
    for i in range(6):
        x = D["lnx7"][i, idx[i]]; lo, hi = np.percentile(x, [1, 99]); ed.append((lo, hi))
        c = fit_cont(x, D["y7"][i, idx[i]], D["z7"][i, idx[i]], hb(x, lo, hi), 0.1, 6, 0.10, center=True, centring="per_unit")
        cur.append(c)
        if c.to_dict() != rec["sig"]["F7"]["curves"][i]: bad.append(("F7 curve", r, i))
    own = np.full((6, a), np.nan)
    for i in range(6):
        own[i] = np.where(D["v7"][i, :a], D["y7"][i, :a] - cur[i].predict(D["lnx7"][i, :a], D["z7"][i, :a]), np.nan)
    ks = []
    for i in range(6):
        oth = np.delete(own, i, axis=0)
        cnt = np.isfinite(oth).sum(axis=0)
        e = np.where(cnt >= 3, own[i] - np.nansum(oth, axis=0) / np.maximum(cnt, 1), np.nan)[idx[i]]
        bn = hb(D["lnx7"][i, idx[i]], *ed[i]); ok = np.isfinite(e); g = G[idx[i]]
        rho = K.fit_ar1(e, ok, g); sig, df, n = K.fit_scale_df(K.innovations(e, ok, g, rho), bn)
        md = K.ContModel(rho=rho, sigma_u=sig, df=df, clip=3.0, delta0=KC.delta0(cfg))
        sm = rec["sig"]["F7"]["models"][i]
        ss = {int(k): v for k, v in sm["sigma_u"].items()}
        if abs(sm["rho"] - rho) > 1e-9 or set(ss) != set(sig) or max(abs(ss[b] / sig[b] - 1) for b in sig) > 1e-9: bad.append(("F7 model", r, i, sm["rho"] - rho))
        ks.append(max(5.0, m * K.cusum_path(K.cont_increments(e, bn, ok, g, md, 11)).max() / LN10))
    if abs(max(ks) - rec["sig"]["F7"]["k"]) > 1e-9: bad.append(("F7 k", r, max(ks), rec["sig"]["F7"]["k"]))
    # F11
    idx = [np.flatnonzero(tr[i][:a] & D["v11"][i, :a])[-W:] for i in range(6)]
    floor = 1.0 / np.median([D["w11"][i, idx[i]].mean() * 8640 for i in range(6)])
    cur, ed = [], []
    for i in range(6):
        x = D["lnx11"][i, idx[i]]; ed.append(tuple(np.percentile(x, [1, 99])))
        c = fit_count(x, D["n11"][i, idx[i]], D["w11"][i, idx[i]], 0.1, 6, 0.10, floor)
        cur.append(c)
        if c.to_dict() != rec["sig"]["F11"]["curves"][i]: bad.append(("F11 curve", r, i))
    mu = np.stack([np.where(D["v11"][i, :a], cur[i].predict(D["lnx11"][i, :a]) * D["w11"][i, :a], np.nan) for i in range(6)])
    fin = np.isfinite(mu)
    ks = []
    for i in range(6):
        o = [j for j in range(6) if j != i]
        pc = fin[o].sum(axis=0); pn = np.where(fin[o], D["n11"][o][:, :a], 0).sum(axis=0); pm = np.where(fin[o], mu[o], 0).sum(axis=0)
        ratio = np.maximum(1.0, np.where(pc >= 3, (pn + 5) / (pm + 5), 1.0))
        md = K.CountModel(r0=3.0, size=float(cur[i].nb_size), mu_min=0.1)
        ell = K.count_increments(D["n11"][i, idx[i]], (mu[i] * ratio)[idx[i]], fin[i, idx[i]], md)
        ks.append(max(5.0, m * K.cusum_path(ell).max() / LN10))
    if abs(max(ks) - rec["sig"]["F11"]["k"]) > 1e-9: bad.append(("F11 k", r, max(ks), rec["sig"]["F11"]["k"]))
    print("refit", r, "rows", a, "floor", floor, "k F7/F11", rec["sig"]["F7"]["k"], rec["sig"]["F11"]["k"])
print("BAD:", bad if bad else "none")
