"""DIAGNOSTIC for the WP1 report, not an acceptance criterion and not a chosen method. For each unit whose kill-test
fit (`solve`) has an offset jump above 0.5: the smallest ridge strength on centring_acceptance.RIDGE_GRID whose
offsets have no jump above 0.5, and the in-sample bin bias it leaves (delta0). Shows what a per-unit fallback
("solve where clean, otherwise the weakest ridge that removes the jump") would give.
Writes results/confirm/centring/diag_unit_ridge.csv. Run from killtest/, single-threaded."""
import os
import sys

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import centring_acceptance as CA  # noqa: E402


def bin_bias(f, c):
    e0 = f.yadj - np.interp(f.lnx, c.centers, c.values)
    ew = np.clip(e0, f.lo_pt, f.hi_pt)
    off = c.offset(f.lnx)
    b = [float(np.mean(ew[f.lb == k]) - np.mean(off[f.lb == k])) for k in f.win[0] if (f.lb == k).sum() >= f.min_n]
    return float(np.max(np.abs(b))) if b else 0.0


cfg = CA.KC.load(CA.ROOT / "config" / "killtest.yaml")
d0 = CA.ST.delta0(cfg)
frozen = json.load(open(CA.W / "frozen" / "model.json"))["arms"]
rows = []
for arm in ("shared", "dedicated"):
    for label, model, tr in (("frozen", frozen[arm], [2, 3]),
                             ("A", json.load(open(CA.T / f"q2_model_A_{arm}.json")), [3, 4])):
        for field, u, f, _ in CA.fitters(cfg, label, arm, model, tr):
            old = CA.refit(f, "solve")
            if CA.max_jump(old) <= CA.JUMP_LIMIT:
                continue
            bm = CA.refit(f, "bin_means")
            r = {"model": label, "arm": arm, "field": field, "unit": u, "old_jump": CA.max_jump(old),
                 "old_bias_D0": bin_bias(f, old) / d0, "bm_jump": CA.max_jump(bm), "bm_bias_D0": bin_bias(f, bm) / d0,
                 "ridge": None, "ridge_jump": None, "ridge_bias_D0": None}
            for lam in CA.RIDGE_GRID:
                c = CA.refit(f, "ridge", lam)
                if CA.max_jump(c) <= CA.JUMP_LIMIT:
                    r.update(ridge=lam, ridge_jump=CA.max_jump(c), ridge_bias_D0=bin_bias(f, c) / d0)
                    break
            rows.append(r)
R = pd.DataFrame(rows)
R.to_csv(CA.OUT / "diag_unit_ridge.csv", index=False)
pd.set_option("display.width", 200)
print(R.round(4).to_string(index=False))
