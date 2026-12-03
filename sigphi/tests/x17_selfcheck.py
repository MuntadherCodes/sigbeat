#!/usr/bin/env python3
"""EXPLORE-17: a self-check of x17_rd.py's rule code on a saved run, written apart from the loop (PLAN-17-18 §1 with
§11). From the saved per-row arrays alone (increments, phi, k, state, trust) and refits.csv it recomputes:

  1. phi from the increments (G carried, capped at (k + 5) ln 10), and the state S from phi and k (onset at
     phi >= k, re-arm below 0.75 k under R4, below k - 1 otherwise);
  2. the node suspicions, each one's excursion start (the last row at or before a signal's onset with G = 0), and
     the trusted rows (R2: withheld from the excursion start when the suspicion is longer than 300 s);
  3. under R5, the live record at every refit (closed excursions of the last 60,480 intervals without a withheld
     row; here with the trust as it stood at the end of the run) against refits.csv's record_live;
  4. k in force at every refit = max(5, m x max(record_replay, record_live)) per node under R1 and R5, apart from
     R3's floors.

    killtest/.venv/bin/python sigphi/tests/x17_selfcheck.py sigphi/tests/out/explore-17/confirm_dedicated_n6_RD_m1.25
"""
import json
import math
import pickle
import sys

import numpy as np
import pandas as pd

LN10 = math.log(10.0)
od = sys.argv[1]
grid = sys.argv[2] if len(sys.argv) > 2 else od.rsplit("/", 1)[0] + "/grid_confirm_dedicated.pkl"
R = json.load(open(od + "/summary.json"))
Z = dict(np.load(od + "/rows.npz"))
D = pickle.load(open(grid, "rb"))
ch, m, nodes = set(R["changes"]), R["m"], R["nodes"]
n = len(nodes)
pres, G = D["present"][:n], Z["G"]
N = len(G)
rf = pd.read_csv(od + "/refits.csv")
bad = {}
xstart, exc = {}, {}
for s in ("F11", "F7"):
    ell, phi, k, cal, S = (Z[f"{s}_{q}"] for q in ("ell", "phi", "krow", "calrow", "S"))
    xstart[s] = np.full((n, N), -1)
    exc[s] = [[] for _ in range(n)]
    e1 = e2 = 0
    for i in range(n):
        g, ins, start, peak = 0.0, False, -1, 0.0
        for r in np.flatnonzero(pres[i]):
            x = ell[i, r]
            if np.isfinite(x):
                g = min(max(0.0, g + x), (k[i, r] + 5.0) * LN10 if np.isfinite(k[i, r]) else np.inf)
            p = g / LN10
            if ins:
                if p < (0.75 * k[i, r] if "R4" in ch else k[i, r] - 1.0):
                    ins = False
            elif p >= k[i, r] and not cal[i, r]:
                ins = True
            e1 += abs(p - phi[i, r]) > 1e-9
            e2 += ins != S[i, r]
            if p == 0.0:
                if peak > 0.0:
                    exc[s][i].append((start, r, peak))
                start, peak = r, 0.0
            else:
                start = r if start < 0 else start
                peak = max(peak, p)
            xstart[s][i, r] = start
    bad[f"{s}: phi rows differing"] = int(e1)
    bad[f"{s}: state rows differing"] = int(e2)
# 2. node suspicions and trust
trusted = np.zeros((n, N), bool)
e3 = 0
for i in range(n):
    ns = Z["F11_S"][i] | Z["F7_S"][i]
    rows = np.flatnonzero(pres[i])
    on = -1
    for r in rows:
        if ns[r]:
            on = r if on < 0 else on
        else:
            if on >= 0:
                long_ = (G[r] - G[on]) * 10.0 > 300.0
                if long_:
                    e0 = on
                    if "R2" in ch:
                        for s in ("F11", "F7"):
                            q = on + np.flatnonzero(Z[f"{s}_S"][i, on:r] & pres[i, on:r])
                            if len(q):
                                e0 = min(e0, int(xstart[s][i, q].min()))
                    trusted[i, e0:r] = False
                else:
                    trusted[i, on:r] = pres[i, on:r]
                on = -1
            trusted[i, r] = True
    if on >= 0 and "R2" in ch:
        e0 = min(int(xstart[s][i, on + np.flatnonzero(Z[f"{s}_S"][i, on:] & pres[i, on:])].min()) for s in ("F11", "F7") if Z[f"{s}_S"][i, on:].any())
        trusted[i, min(e0, on):on] = False
    e3 += int((trusted[i] != Z["trusted"][i])[pres[i]].sum())
bad["trusted rows differing"] = e3
# 3 and 4. the live record and k at every refit
if "R5" in ch and "R1" in ch:
    fl = {(x["signal"], x["unit"]) for x in R["r3_floor_events"]}
    e4 = e5 = n4 = 0
    RF = pickle.load(open(od + "/refits.pkl", "rb"))["refits"]
    wc = [np.concatenate([[0], np.cumsum(pres[i] & ~Z["trusted"][i])]) for i in range(n)]
    for _, x in rf.iterrows():
        s, i = x["signal"], nodes.index(x["unit"])
        a, g_ref = RF[int(x["refit"])]["a"], RF[int(x["refit"])]["t"] / 10.0
        best = 0.0
        for st_, cl_, pk in exc[s][i]:
            if cl_ < a and G[cl_] >= g_ref - 60480 and wc[i][cl_] - wc[i][st_] == 0:
                best = max(best, pk)
        n4 += 1
        e4 += abs(best - x["record_live"]) > 1e-9
        kk = max(5.0, m * max(x["record_live"], x["record_replay"] if np.isfinite(x["record_replay"]) else 0.0))
        if (s, x["unit"]) not in fl:
            e5 += abs(kk - x["k"]) > 1e-9
    bad[f"live record differing (of {n4} unit-refits; trust taken as at the end of the run)"] = int(e4)
    bad["k in force differing from max(5, m x record), units without an R3 floor"] = int(e5)
print(json.dumps(bad, indent=1))
json.dump(bad, open(od + "/selfcheck.json", "w"), indent=1)
