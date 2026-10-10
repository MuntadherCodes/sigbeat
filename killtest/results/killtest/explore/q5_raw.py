"""EXPLORATORY (Q5 part 3, inputs). Per-interval deltas, days 3-8, of counters that the interval tables do not keep:
the Cassandra cgroup's PSI memory full and io some/full (us), and the diskstats of vda (the disk holding the loop
file). For each interval row [t0, t1] of work/intervals/<node>.csv.gz: counter at the last raw record <= t1 minus
the counter at the last raw record <= t0. Writes tables/q5_raw.csv.gz (not committed; rebuilt by this script).
Run from killtest/:  .venv/bin/python results/killtest/explore/q5_raw.py
"""
from __future__ import annotations

import glob
import gzip
import json
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
from ktlib.analysis.ingest import DISK_COLS, load_intervals   # noqa: E402

W = "results/killtest/work"
RK = "results/killtest"
T = os.path.join(RK, "explore", "tables")
T_FROM = pd.Timestamp("2026-10-03 21:00", tz="UTC").timestamp() - 600
# Correction (LOG.md 2026-10-10 16:00): was 21:00 + 600 s, which dropped every record after 21:10:00 and left day 8's
# last episode (18, 21:21-21:40) without raw values. Day 8's interval rows run to 21:49:30; the raw files to 21:59:59.
T_TO = pd.Timestamp("2026-10-09 22:00", tz="UTC").timestamp() + 600
NODES = ["n01", "n02", "n03", "d01", "d02", "d03"]
COLS = ["cg_mem_full_us", "cg_io_some_us", "cg_io_full_us"] + [f"vda_{c}" for c in DISK_COLS]


def node_table(n: str) -> pd.DataFrame:
    ts, vals = [], []
    for p in sorted(glob.glob(os.path.join(RK, "raw", n, f"{n}-*.jsonl.gz"))):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for line in f:
                if '"cg"' not in line:
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                t = r.get("t")
                if t is None or t < T_FROM or t > T_TO:
                    continue
                cg = r.get("cg") or {}
                mp, ip = cg.get("memory_psi") or [np.nan, np.nan], cg.get("io_psi") or [np.nan, np.nan]
                vd = (r.get("disk") or {}).get("vda") or []
                row = [float(mp[1]) if len(mp) > 1 else np.nan, float(ip[0]) if ip else np.nan,
                       float(ip[1]) if len(ip) > 1 else np.nan]
                row += [float(vd[i]) if i < len(vd) else np.nan for i in range(len(DISK_COLS))]
                ts.append(float(t))
                vals.append(row)
    t = np.asarray(ts)
    V = np.asarray(vals, float)
    o = np.argsort(t, kind="stable")
    t, V = t[o], V[o]
    iv = load_intervals(W, n)
    iv = iv[iv["day"].isin([3, 4, 5, 6, 7, 8])]
    t0, t1 = iv["t0"].to_numpy(float), iv["t1"].to_numpy(float)
    i0 = np.searchsorted(t, t0, side="right") - 1
    i1 = np.searchsorted(t, t1, side="right") - 1
    ok = (i0 >= 0) & (i1 > i0)
    D = np.full((len(iv), V.shape[1]), np.nan)
    D[ok] = V[i1[ok]] - V[i0[ok]]
    # inflight is a gauge: keep the value at t1, not a difference
    k = COLS.index("vda_inflight")
    D[ok, k] = V[i1[ok], k]
    out = pd.DataFrame(D, columns=COLS)
    out.insert(0, "g", iv["g"].to_numpy())
    out.insert(0, "node", n)
    out["raw_dt"] = np.where(ok, t[np.clip(i1, 0, None)] - t[np.clip(i0, 0, None)], np.nan)
    print(f"{n}: {len(t)} raw records, {int(ok.sum())} of {len(iv)} intervals", flush=True)
    return out


if __name__ == "__main__":
    with Pool(6) as p:
        parts = p.map(node_table, NODES)
    R = pd.concat(parts, ignore_index=True)
    R.to_csv(os.path.join(T, "q5_raw.csv.gz"), index=False)
    print(R.describe().T.round(3).to_string())
