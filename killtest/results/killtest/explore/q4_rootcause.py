"""EXPLORATORY (Q4 part 1, root cause; added check, not in the plan). For dedicated F7 (A d01-d03, frozen d01-d03):
solve the centring system of `curves._centre_offsets` without its fallback and compare max|offset| with the
fallback cap 10 x (max|target| + 1e-3). If the cap is exceeded the frozen code returns the targets (smooth); if not,
it keeps the raw solution. Run from killtest/:  .venv/bin/python results/killtest/explore/q4_rootcause.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import q2_lib as L                                    # noqa: E402,F401
import q4_audit as QA                                 # noqa: E402
from ktlib import config as KC                       # noqa: E402
from ktlib.analysis import curves as CV              # noqa: E402

T = QA.T
captured = []
_orig = CV._centre_offsets


def _spy(lnx, lbi, w, kept, knots, means):
    out = _orig(lnx, lbi, w, kept, knots, means)
    K = len(knots)
    raw = np.full(K, np.nan)
    if K > 1:
        sel = np.isin(lbi, kept)
        x, bb, ww = lnx[sel], lbi[sel], w[sel]
        idx = np.clip(np.searchsorted(knots, x), 1, K - 1)
        span = knots[idx] - knots[idx - 1]
        frac = np.clip(np.where(span > 0, (x - knots[idx - 1]) / np.where(span > 0, span, 1.0), 0.0), 0.0, 1.0)
        row = {b: i for i, b in enumerate(kept)}
        rows = np.array([row[b] for b in bb], int)
        A = np.zeros((K, K))
        np.add.at(A, (rows, idx - 1), ww * (1.0 - frac))
        np.add.at(A, (rows, idx), ww * frac)
        A = A / A.sum(axis=1, keepdims=True)
        try:
            raw = np.linalg.solve(A, means)
        except np.linalg.LinAlgError:
            pass
    captured.append((np.asarray(means, float), raw, np.asarray(out, float)))
    return out


CV._centre_offsets = _spy
cfg = KC.load(None)
A = json.load(open(os.path.join(T, "q2_model_A_dedicated.json")))
Fz = json.load(open(os.path.join("results/killtest/work", "frozen", "model.json")))["arms"]["dedicated"]
rows = []
for label, model, dd, tr in (("A", A, [3, 4, 5, 6, 7], [3, 4]), ("frozen", Fz, [2, 3, 4], [2, 3])):
    for unit in ("d01", "d02", "d03"):
        captured.clear()
        QA.centring_system(cfg, "dedicated", model, unit, dd, tr, label)
        means, raw, out = captured[-1]          # the final call is the explicit rebuild in centring_system
        cap = 10 * (np.max(np.abs(means)) + 1e-3)
        rows.append({"model": label, "unit": unit, "max_abs_target": float(np.max(np.abs(means))), "cap": float(cap),
                     "max_abs_raw_solution": float(np.nanmax(np.abs(raw))),
                     "fallback_used": bool(np.allclose(out, means)), "max_abs_returned": float(np.max(np.abs(out)))})
R = pd.DataFrame(rows)
R.to_csv(os.path.join(T, "q4_rootcause.csv"), index=False)
pd.set_option("display.width", 200)
print(R.round(3).to_string(index=False))
