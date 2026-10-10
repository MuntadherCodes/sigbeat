"""EXPLORATORY (Q5 part 1, Jolokia ground truth; the switch from client latency is logged in explore/LOG.md, 12:07).
For every day-8 episode, on the faulted node: local read, local write and coordinator latency (read+write; read and
write also separately) in the fault window against the episode's own baseline (stages._episode_windows), as percent
change with a 90% moving-block bootstrap interval (blocks of 6 intervals, 2000 reps, seed 4242).
Run from killtest/:  .venv/bin/python results/killtest/explore/q5_jolokia.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
from ktlib import config as KC                       # noqa: E402
from ktlib.analysis import stages as ST              # noqa: E402
from ktlib.analysis.ingest import load_intervals     # noqa: E402

W = "results/killtest/work"
RK = "results/killtest"
T = os.path.join(RK, "explore", "tables")
REPS, BLOCK, SEED = 2000, 6, 4242
MEAS = {"local_read": (["tbl_read"],), "local_write": (["tbl_write"],), "coord": (["cr_read", "cr_write"],),
        "coord_read": (["cr_read"],), "coord_write": (["cr_write"],)}


def sums(iv, w, kinds):
    t = iv["t0"].to_numpy(float)
    m = (t >= w[0]) & (t + 10.0 <= w[1])
    x = iv[m]
    tot = sum(x[f"d_j_{k}_total_us"].fillna(0).to_numpy(float) for k in kinds)
    cnt = sum(x[f"d_j_{k}_count"].fillna(0).to_numpy(float) for k in kinds)
    return tot, cnt


def block_idx(n, rng):
    if n == 0:
        return np.zeros(0, int)
    nb = int(np.ceil(n / BLOCK))
    starts = rng.integers(0, max(n - BLOCK + 1, 1), size=nb)
    return np.concatenate([np.arange(s, min(s + BLOCK, n)) for s in starts])[:n]


def main():
    cfg = KC.load(None)
    rng = np.random.default_rng(SEED)
    eps = [json.loads(x) for x in open(os.path.join(RK, "faults/faults.jsonl"), encoding="utf-8") if x.strip()]
    eps = [e for e in eps if e.get("event") == "episode" and int(e.get("day", 8)) == 8]
    ivs, rows = {}, []
    for e in sorted(eps, key=lambda e: (e["arm"], e["n"])):
        if e["node"] not in ivs:
            iv = load_intervals(W, e["node"])
            ivs[e["node"]] = iv[iv["day"] == 8]
        iv = ivs[e["node"]]
        win = ST._episode_windows(e, cfg)
        row = {"arm": e["arm"], "n": e["n"], "fault": e["fault"], "level_pct": e["level_pct"], "node": e["node"],
               "gate_flagged": e.get("gate_flagged", False)}
        for lab, (kinds,) in MEAS.items():
            tb, cb = sums(iv, win["base"], kinds)
            tf, cf = sums(iv, win["fault"], kinds)
            if cb.sum() <= 0 or cf.sum() <= 0:
                continue
            lb, lf = tb.sum() / cb.sum() / 1000.0, tf.sum() / cf.sum() / 1000.0
            reps = np.empty(REPS)
            for r in range(REPS):
                ib, jf = block_idx(len(tb), rng), block_idx(len(tf), rng)
                reps[r] = (tf[jf].sum() / cf[jf].sum()) / (tb[ib].sum() / cb[ib].sum())
            lo, hi = np.nanpercentile(reps, [5, 95])
            row.update({f"{lab}_ms_base": lb, f"{lab}_ms_fault": lf, f"{lab}_pct": 100 * (lf / lb - 1),
                        f"{lab}_pct_lo": 100 * (lo - 1), f"{lab}_pct_hi": 100 * (hi - 1),
                        f"{lab}_n_base": len(tb), f"{lab}_n_fault": len(tf)})
        rows.append(row)
    R = pd.DataFrame(rows)
    order = {"cpu": 0, "cpu_large": 1, "mem": 2, "disk": 3, "ddelay": 4, "net": 5}
    R["o"] = R["fault"].map(order)
    R = R.sort_values(["o", "level_pct", "arm", "node"]).drop(columns="o")
    R.to_csv(os.path.join(T, "q5_jolokia.csv"), index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 100)
    for lab in ("coord", "local_read", "local_write"):
        print(f"--- {lab}: % change [90% interval]")
        x = R[["fault", "level_pct", "arm", "node", "n"]].copy()
        x[lab] = [f"{p:+.0f} [{a:+.0f}, {b:+.0f}]" for p, a, b in
                  zip(R[f"{lab}_pct"], R[f"{lab}_pct_lo"], R[f"{lab}_pct_hi"])]
        print(x.to_string(index=False))


if __name__ == "__main__":
    main()
