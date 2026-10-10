"""EXPLORATORY (Q5 part 2, explanation only). Cross-node correlation of model A's F3 residuals (unwinsorised, usable,
finite) on days 5-7, averaged over clock-aligned windows of 10 s, 1 min, 10 min and 1 h (a window counts if it
holds >= 1/3 of its intervals); Pearson correlation per node pair over windows present on both; per arm the pairs
and their mean.
Run from killtest/:  .venv/bin/python results/killtest/explore/q5_corr.py
"""
import itertools
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import q2_lib as L                                    # noqa: E402
import q3_alarms as Q3                                # noqa: E402
from ktlib import config as KC                       # noqa: E402
from ktlib.analysis import checks as C               # noqa: E402

T = "results/killtest/explore/tables"
WINS = {"10 s": 10, "1 min": 60, "10 min": 600, "1 h": 3600}
cfg = KC.load(None)
rows = []
for arm in ("shared", "dedicated"):
    fm = json.load(open(os.path.join(T, f"q2_model_A_{arm}.json")))["F3"]
    L.STATE["train_override"] = [3, 4]
    ad = C.ArmData(Q3.W, cfg, arm, days=[3, 4, 5, 6, 7])
    v, ps, E, models = Q3.build(cfg, ad, fm, "F3", [5, 6, 7])
    L.STATE["train_override"] = None
    S = {}
    for u, U in ps.units.items():
        ok = np.isfinite(E[u]) & U.usable
        S[u] = pd.Series(E[u][ok], index=(U.g[ok] * 10).astype(np.int64))
    for wl, w in WINS.items():
        need = max(1, int(np.ceil(w / 10 / 3)))
        A = {}
        for u, s in S.items():
            k = s.index // w
            g = s.groupby(k)
            A[u] = g.mean()[g.size() >= need]
        for a, b in itertools.combinations(sorted(A), 2):
            j = A[a].index.intersection(A[b].index)
            r = float(np.corrcoef(A[a][j], A[b][j])[0, 1]) if len(j) > 2 else np.nan
            rows.append({"arm": arm, "window": wl, "pair": f"{a}-{b}", "n_windows": len(j), "r": r})
R = pd.DataFrame(rows)
R.to_csv(os.path.join(T, "q5_corr.csv"), index=False)
M = R.groupby(["arm", "window"], sort=False)["r"].agg(["mean", "min", "max"]).reset_index()
M.to_csv(os.path.join(T, "q5_corr_summary.csv"), index=False)
pd.set_option("display.width", 200)
print(R.round(3).to_string(index=False))
print(M.round(3).to_string(index=False))
