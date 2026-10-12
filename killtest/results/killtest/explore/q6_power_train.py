"""EXPLORATORY design calculation (extends run 27). P(bias go | stable) for F3-rel and F7-rel on six nodes, A5's
per-node rule, for t = 2..6 training days and k = 1..8 test days: the curve's error shrinks with the training rows
(n_train = t x rows per day), the test error with k (n_test = k x rows per day). Inputs are run 27's, read from
tables/q6_power.json (case A: the primary's per-bin SD, mean rho and cross-node r; dedicated arm, model A).
Also, for F3-rel, each load bin's own pass probability (the same simulation restricted to that bin), which shows the
bins that limit it.
Run from killtest/:  .venv/bin/python results/killtest/explore/q6_power_train.py
"""
from __future__ import annotations

import os

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import json  # noqa: E402
import sys  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, os.getcwd())
from ktlib import config as KC                       # noqa: E402
from ktlib.analysis import oc as OC                  # noqa: E402
from ktlib.analysis import stages as ST              # noqa: E402

T = "results/killtest/explore/tables"
TRAIN, KS, TARGET = [2, 3, 4, 5, 6], list(range(1, 9)), 0.90


def p(cfg, sig, rho, rows, r, t, k):
    a = cfg["analysis"]
    return OC.bias_pass_prob(sig, rho, t * rows, k * rows, nodes=6, ci=a["bias"]["ci"],
                             go_pooled=a["bias"]["go_pooled"], go_node=a["bias"]["go_node"], delta0=ST.delta0(cfg),
                             reps=int(a["power"]["oc_reps"]), r_nodes=r, peer=True)


def main():
    cfg = KC.load(None)
    inp = json.load(open(os.path.join(T, "q6_power.json")))
    rows, best, bins = [], {}, []
    for fid in ("F3", "F7"):
        x = inp[fid]
        sig, rho, r = np.asarray(x["sig_bin"], float), x["rho"], x["r_nodes"]
        rpd = np.asarray(x["rows_per_day"], float)
        for t in TRAIN:
            for k in KS:
                rows.append({"field": f"{fid}-rel", "train_days": t, "test_days": k, "pass_prob": p(cfg, sig, rho, rpd, r, t, k)})
        ok = [rw for rw in rows if rw["field"] == f"{fid}-rel" and rw["pass_prob"] >= TARGET]
        best[fid] = (sorted(ok, key=lambda rw: (rw["train_days"] + rw["test_days"], rw["train_days"]))[0] if ok else None)
        if fid == "F3":
            for t, k in ((2, 4), (6, 8)):
                for b in range(len(sig)):
                    s1 = np.full_like(sig, np.nan); s1[b] = sig[b]
                    bins.append({"field": "F3-rel", "train_days": t, "test_days": k, "bin": b,
                                 "sd": sig[b], "rows_per_day": rpd[b], "pass_prob_bin": p(cfg, s1, rho, rpd, r, t, k)})
    G = pd.DataFrame(rows)
    G.to_csv(os.path.join(T, "q6_power_train.csv"), index=False)
    B = pd.DataFrame(bins)
    B.to_csv(os.path.join(T, "q6_power_bins.csv"), index=False)
    for f in ("F3-rel", "F7-rel"):
        print(f); print(G[G.field == f].pivot(index="train_days", columns="test_days", values="pass_prob").round(3).to_string())
    print("cheapest reaching", TARGET, {k: v for k, v in best.items()})
    print(B.round(3).to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
