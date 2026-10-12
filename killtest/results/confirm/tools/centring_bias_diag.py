"""DIAGNOSTIC for the WP1 report, not an acceptance criterion: for each continuous unit (as in centring_acceptance.py),
the in-sample bias left in each load bin by each centring mode, i.e. the bin's mean winsorised training residual
around the centred curve (zero under `solve` by construction when its solution is kept). In log units and in delta0.
Writes results/confirm/centring/diag_insample_bias.csv. Run from killtest/, single-threaded.
"""
import os
import sys

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import centring_acceptance as CA  # noqa: E402

cfg = CA.KC.load(CA.ROOT / "config" / "killtest.yaml")
d0 = CA.ST.delta0(cfg)
frozen = json.load(open(CA.W / "frozen" / "model.json"))["arms"]
rows = []
for arm in ("shared", "dedicated"):
    for label, model, tr in (("frozen", frozen[arm], [2, 3]),
                             ("A", json.load(open(CA.T / f"q2_model_A_{arm}.json")), [3, 4])):
        for field, u, f, _ in CA.fitters(cfg, label, arm, model, tr):
            for mode in ("solve", "bin_means"):
                c = CA.refit(f, mode)
                # exactly what the solve targets: mean of the winsorised residuals around the base curve minus
                # the mean interpolated offset, per load bin (training weights 1)
                e0 = f.yadj - np.interp(f.lnx, c.centers, c.values)
                ew = np.clip(e0, f.lo_pt, f.hi_pt)
                off = c.offset(f.lnx)
                bias = [float(np.mean(ew[f.lb == b]) - np.mean(off[f.lb == b])) for b in f.win[0]
                        if (f.lb == b).sum() >= f.min_n]
                mx = float(np.nanmax(np.abs(bias))) if bias else 0.0
                rows.append({"model": label, "arm": arm, "field": field, "unit": u, "mode": mode,
                             "max_abs_bin_bias": mx, "max_abs_bin_bias_D0": mx / d0})
R = pd.DataFrame(rows)
R.to_csv(CA.OUT / "diag_insample_bias.csv", index=False)
P = R.pivot_table(index=["model", "arm", "field", "unit"], columns="mode", values="max_abs_bin_bias_D0")
pd.set_option("display.width", 200); pd.set_option("display.max_rows", 200)
print(f"delta0 = {d0}")
print(P.round(3).to_string())
print(R.groupby(["field", "mode"])["max_abs_bin_bias_D0"].max().round(3).to_string())
