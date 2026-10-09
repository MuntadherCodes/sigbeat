"""EXPLORATORY (Q1, run 4: checks added after run 3, not in the plan). Cross-node timing of large merges, hourly
confounding between disk use, steal, load and SSTables, and rho(residual, disk use) without day 2.
Run from killtest/:  .venv/bin/python results/killtest/explore/q1_checks.py
"""
import numpy as np
import pandas as pd

T = "results/killtest/explore/tables"
E = pd.read_csv(f"{T}/events.csv")
b = E[E.big & E.in_run]
arms = {"n": ["n01", "n02", "n03"], "d": ["d01", "d02", "d03"]}
off = [(e.node[0], np.min(np.abs(b[b.node == c].end - e.end)) / 60) for _, e in b.iterrows()
       for c in arms[e.node[0]] if c != e.node]
O = pd.DataFrame(off, columns=["arm", "minutes"])
print("nearest same-arm large merge (min):\n", O.groupby("arm").minutes.quantile([.25, .5, .75, .9]).round(1).unstack())
H = pd.read_csv(f"{T}/hourly.csv")
h = H[H.field == "F2"]
for n, g in h.groupby("node"):
    r = lambda a, c: g[a].rank().corr(g[c].rank())   # noqa: E731
    print(n, f"rho(used,steal)={r('used_frac','steal'):.2f} rho(used,load)={r('used_frac','load'):.2f} "
             f"rho(used,sstables)={r('used_frac','sstables'):.2f}")
x = H[H.day >= 3]
print("days 3-7 rho(resid, used):\n",
      x.groupby(["field", "node"]).apply(lambda g: round(g.resid.rank().corr(g.used_frac.rank()), 2)).unstack("node"))
