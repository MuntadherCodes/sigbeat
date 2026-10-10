"""EXPLORATORY (Q5 part 1). Ground truth for every day-8 episode: load-generator client latency (ops-weighted mean
of the per-second mean; median of the per-second p99; arm-wide) and Jolokia local read / write latency and
coordinator latency on the faulted node, in the real-fault check's fault window against the episode's own baseline
(stages._episode_windows). Stress runs in d8-s9000.out are split by elapsed time and matched to episodes by
load_start order; wall time = load_start + elapsed (start-up delay not corrected).
Run from killtest/:  .venv/bin/python results/killtest/explore/q5_truth.py
"""
from __future__ import annotations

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
OUT = {"shared": os.path.join(RK, "loadgen/w1/var-lib-sigphi-kt/runner/shared/stress/d8-s9000.out"),
       "dedicated": os.path.join(RK, "loadgen/w2/var-lib-sigphi-kt/runner/dedicated/stress/d8-s9000.out")}


def stress_runs(path):
    """Split the interleaved per-second 'total,' lines into runs: list of DataFrames (t, ops, mean, p99)."""
    runs = []
    for line in open(path, encoding="utf-8", errors="replace"):
        if not line.startswith("total,"):
            continue
        p = [x.strip() for x in line.split(",")]
        try:
            ops, mean, p99, t = float(p[2]), float(p[5]), float(p[8]), float(p[11])
        except (ValueError, IndexError):
            continue
        cand = [r for r in runs if abs(r[-1][0] - (t - 1.0)) < 0.5]
        if cand:
            cand[-1].append((t, ops, mean, p99))
        elif t <= 2.0:
            runs.append([(t, ops, mean, p99)])
        else:
            # a line that continues no run and starts none: keep it aside as its own fragment
            runs.append([(t, ops, mean, p99)])
    return [pd.DataFrame(r, columns=["t", "ops", "mean", "p99"]) for r in runs]


def win_stats(df, w):
    m = (df["wall"] >= w[0]) & (df["wall"] < w[1])
    x = df[m]
    if x.empty or x["ops"].sum() <= 0:
        return np.nan, np.nan, 0
    return float(np.average(x["mean"], weights=x["ops"])), float(np.median(x["p99"])), int(len(x))


def jolokia(iv, w, kind):
    t = iv["t0"].to_numpy(float)
    m = (t >= w[0]) & (t + 10.0 <= w[1])
    tot, cnt = iv.loc[m, f"d_j_{kind}_total_us"].sum(), iv.loc[m, f"d_j_{kind}_count"].sum()
    return float(tot / cnt / 1000.0) if cnt > 0 else np.nan


def main():
    cfg = KC.load(None)
    eps = [json.loads(x) for x in open(os.path.join(RK, "faults/faults.jsonl"), encoding="utf-8") if x.strip()]
    eps = [e for e in eps if e.get("event") == "episode" and int(e.get("day", 8)) == 8]
    ivs = {}
    rows, runinfo = [], []
    for arm, path in OUT.items():
        E = sorted([e for e in eps if e["arm"] == arm], key=lambda e: e["load_start"])
        runs = [r for r in stress_runs(path) if len(r) > 1 and r["t"].iloc[0] <= 2.0]
        frags = [r for r in stress_runs(path) if not (len(r) > 1 and r["t"].iloc[0] <= 2.0)]
        print(f"{arm}: {len(runs)} runs starting at t<=2 (+{len(frags)} fragments), {len(E)} episodes", flush=True)
        for k, r in enumerate(runs):
            runinfo.append({"arm": arm, "run": k, "t_first": r["t"].iloc[0], "t_last": r["t"].iloc[-1], "n": len(r),
                            "ops_median": float(r["ops"].median())})
        if len(runs) != len(E):
            print(f"{arm}: run count != episode count; client latency not assigned", flush=True)
        for k, e in enumerate(E):
            win = ST._episode_windows(e, cfg)
            row = {"arm": arm, "n": e["n"], "fault": e["fault"], "level_pct": e["level_pct"], "node": e["node"],
                   "gate_flagged": e.get("gate_flagged", False)}
            if len(runs) == len(E):
                df = runs[k].copy()
                df["wall"] = e["load_start"] + df["t"]
                for name, w in (("base", win["base"]), ("fault", win["fault"])):
                    mn, p99, ns = win_stats(df, w)
                    row[f"client_mean_ms_{name}"], row[f"client_p99_ms_{name}"], row[f"client_s_{name}"] = mn, p99, ns
            if e["node"] not in ivs:
                iv = load_intervals(W, e["node"])
                ivs[e["node"]] = iv[iv["day"] == 8]
            iv = ivs[e["node"]]
            for kind, lab in (("tbl_read", "local_read"), ("tbl_write", "local_write"), ("cr_read", "coord_read"),
                              ("cr_write", "coord_write")):
                for name, w in (("base", win["base"]), ("fault", win["fault"])):
                    row[f"{lab}_ms_{name}"] = jolokia(iv, w, kind)
            rows.append(row)
    R = pd.DataFrame(rows)
    for lab in ("client_mean", "client_p99", "local_read", "local_write", "coord_read", "coord_write"):
        b, f = f"{lab}_ms_base", f"{lab}_ms_fault"
        if b in R:
            R[f"{lab}_ratio"] = R[f] / R[b]
    R.to_csv(os.path.join(T, "q5_truth.csv"), index=False)
    pd.DataFrame(runinfo).to_csv(os.path.join(T, "q5_truth_runs.csv"), index=False)
    pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 100)
    cols = ["arm", "n", "fault", "level_pct", "node", "client_mean_ms_base", "client_mean_ms_fault", "client_mean_ratio",
            "client_p99_ms_base", "client_p99_ms_fault", "client_p99_ratio", "local_read_ratio", "local_write_ratio",
            "coord_read_ratio", "coord_write_ratio"]
    print(R[[c for c in cols if c in R]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
