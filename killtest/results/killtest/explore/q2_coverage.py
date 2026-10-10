"""EXPLORATORY (Q2, added descriptive check). Share of day 5-7 intervals whose data-disk use lies inside the
range seen on days 3-4 (the training days of version B), per node, over the rows the F2 residuals use
(usable & valid). Run from killtest/:  .venv/bin/python results/killtest/explore/q2_coverage.py
"""
import numpy as np
import pandas as pd

T = "results/killtest/explore/tables"
R = pd.read_csv(f"{T}/residuals.csv.gz", usecols=["node", "field", "t", "day"])
R = R[R.field == "F2"]
S = pd.read_csv(f"{T}/state.csv.gz", usecols=["node", "t", "used_frac"])
R["tk"], S["tk"] = np.round(R.t).astype(np.int64), np.round(S.t).astype(np.int64)
R = R.merge(S[["node", "tk", "used_frac"]], on=["node", "tk"])
rows = []
for n, g in R.groupby("node"):
    tr, te = g[g.day.isin([3, 4])].used_frac, g[g.day.isin([5, 6, 7])].used_frac
    lo, hi = tr.min(), tr.max()
    p1, p99 = tr.quantile(0.01), tr.quantile(0.99)
    rows.append({"node": n, "train_min": lo, "train_max": hi, "test_min": te.min(), "test_max": te.max(),
                 "share_in_minmax": float(((te >= lo) & (te <= hi)).mean()),
                 "share_in_p1_p99": float(((te >= p1) & (te <= p99)).mean()), "test_n": len(te)})
out = pd.DataFrame(rows)
out.to_csv(f"{T}/q2_coverage.csv", index=False)
print(out.round(4).to_string(index=False))
