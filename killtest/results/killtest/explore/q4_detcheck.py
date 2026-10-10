"""EXPLORATORY (Q4 part 2; added check, not in the plan). Share of F3 exposure intervals on days 5-7 at which the
deployed CUSUM (no injected shift) already sits at or above h, per arm and design shift: an onset there is
'detected' in the first interval by the frozen detection check. Uses the models in tables/q4_design_<arm>_c<c>.json.
Run from killtest/:  .venv/bin/python results/killtest/explore/q4_detcheck.py
"""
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
from ktlib.analysis import cusum as K                # noqa: E402

T = "results/killtest/explore/tables"
cfg = KC.load(None)
rows = []
for arm in ("shared", "dedicated"):
    L.STATE["train_override"] = [3, 4]
    ad = C.ArmData(Q3.W, cfg, arm, days=[3, 4, 5, 6, 7])
    for c in (1.0, 1.5, 2.0):
        fm = json.load(open(os.path.join(T, f"q4_design_{arm}_c{c}.json")))["model"]
        v, ps, E, models = Q3.build(cfg, ad, fm, "F3", [5, 6, 7])
        for u, U in ps.units.items():
            m = models[u]
            ell = C.unit_series(ps, E, u, fm["knee"], m)
            path = K.cusum_path(ell)
            fin = np.isfinite(ell)
            rows.append({"arm": arm, "c": c, "unit": u, "share_at_or_above_h": float(np.mean(path[fin] >= m.h)),
                         "share_above_half_h": float(np.mean(path[fin] >= 0.5 * m.h))})
    L.STATE["train_override"] = None
R = pd.DataFrame(rows)
R.to_csv(os.path.join(T, "q4_detcheck.csv"), index=False)
print(R.round(3).to_string(index=False))
