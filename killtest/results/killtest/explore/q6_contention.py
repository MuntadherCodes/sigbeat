"""EXPLORATORY (EXPLORE-06). Day-8 disk-contention episodes: does the rise in vda's completed I/Os per second, minus
the rise in loop0's, match fio's configured rate? Raw per-second diskstats only (raw/<node>/*.jsonl.gz, keys
disk.vda and disk.loop0; loop0 is dm-0's only slave on every node, collector header `devices`).

Windows: the frozen stages._episode_windows (baseline [baseline_start, fault_start]; fault [fault_start + 60 s,
fault_end], i.e. fault minutes 2-5). For each window and device: completed I/Os per second = (reads + writes at the
last record <= window end - the same at the last record <= window start) / (time between those two records); the
same for ms per I/O ((rms + wms) / (reads + writes)).
fio's configured rate: kt-fault.sh:92, int(frac x KT_DISK_IOPS), frac from the episode's params (0.25 throughout),
KT_DISK_IOPS from DAY1.md:326.
Expectation (LOG.md, run 28): every episode's (rise in vda I/O/s - rise in loop0 I/O/s) / configured rate lies in
[0.8, 1.2].
Run from killtest/:  .venv/bin/python results/killtest/explore/q6_contention.py
"""
from __future__ import annotations

import os

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import datetime as dt  # noqa: E402
import glob  # noqa: E402
import gzip  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, os.getcwd())
from ktlib import config as KC                       # noqa: E402
from ktlib.analysis import stages as ST              # noqa: E402

RK = "results/killtest"
T = os.path.join(RK, "explore", "tables")
KT_DISK_IOPS = {"n01": 19119, "n02": 23426, "n03": 6193, "d01": 15514, "d02": 21970, "d03": 22751}   # DAY1.md:326
DEVS = ("vda", "loop0")
# diskstats fields after the name: 0 reads, 2 rsect, 3 rms, 4 writes, 6 wsect, 7 wms
IDX = {"ios": (0, 4), "ms": (3, 7)}


def series(node, t0, t1):
    """Per-second cumulative (ios, ms) of vda and loop0 from the raw files covering [t0, t1]."""
    ts, rows = [], []
    for p in sorted(glob.glob(os.path.join(RK, "raw", node, f"{node}-*.jsonl.gz"))):
        h = dt.datetime.strptime(os.path.basename(p)[len(node) + 1:-9], "%Y%m%dT%H%M%S").replace(
            tzinfo=dt.timezone.utc).timestamp()
        if h + 3600 < t0 - 60 or h > t1 + 60:
            continue
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for line in f:
                if '"disk"' not in line:
                    continue
                r = json.loads(line)
                t, d = r.get("t"), r.get("disk") or {}
                if t is None or not all(k in d for k in DEVS):
                    continue
                ts.append(float(t))
                rows.append([sum(d[k][i] for i in IDX[q]) for k in DEVS for q in ("ios", "ms")])
    o = np.argsort(ts)
    return np.asarray(ts)[o], np.asarray(rows, float)[o]


def window(t, V, w):
    i0 = np.searchsorted(t, w[0], side="right") - 1
    i1 = np.searchsorted(t, w[1], side="right") - 1
    if i0 < 0 or i1 <= i0:
        return None
    dtt = t[i1] - t[i0]
    D = V[i1] - V[i0]
    out = {"span_s": dtt, "t_first": t[i0], "t_last": t[i1]}
    for j, k in enumerate(DEVS):
        ios, ms = D[2 * j], D[2 * j + 1]
        out[f"{k}_iops"] = ios / dtt
        out[f"{k}_ms_per_io"] = ms / ios if ios > 0 else np.nan
    return out


def main():
    cfg = KC.load(None)
    eps = [json.loads(l) for l in open(os.path.join(RK, "faults", "faults.jsonl")) if l.strip()]
    eps = [e for e in eps if e.get("event") == "episode" and e.get("fault") == "disk"]
    rows = []
    for e in sorted(eps, key=lambda x: (x["arm"], x["n"])):
        w = ST._episode_windows(e, cfg)
        node = e["node"]
        t, V = series(node, w["base"][0], w["fault"][1])
        b, f = window(t, V, w["base"]), window(t, V, w["fault"])
        rate = max(int(KT_DISK_IOPS[node] * float(e["params"][0])), 1)
        r = {"arm": e["arm"], "n": e["n"], "level_pct": e["level_pct"], "node": node, "frac": float(e["params"][0]),
             "configured_iops": rate}
        for nm, x in (("base", b), ("fault", f)):
            for k, v in x.items():
                r[f"{nm}_{k}"] = v
        r["d_vda_iops"] = f["vda_iops"] - b["vda_iops"]
        r["d_loop0_iops"] = f["loop0_iops"] - b["loop0_iops"]
        r["excess_iops"] = r["d_vda_iops"] - r["d_loop0_iops"]
        r["excess_over_configured"] = r["excess_iops"] / rate
        r["within_20pct"] = bool(0.8 <= r["excess_over_configured"] <= 1.2)
        rows.append(r)
    D = pd.DataFrame(rows)
    D.to_csv(os.path.join(T, "q6_contention.csv"), index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
    cols = ["arm", "n", "level_pct", "node", "configured_iops", "base_vda_iops", "fault_vda_iops", "base_loop0_iops",
            "fault_loop0_iops", "excess_iops", "excess_over_configured", "within_20pct", "base_vda_ms_per_io",
            "fault_vda_ms_per_io", "base_loop0_ms_per_io", "fault_loop0_ms_per_io", "base_span_s", "fault_span_s"]
    print(D[cols].round(3).to_string(index=False))
    print(f"expectation held in {int(D['within_20pct'].sum())} of {len(D)} episodes", flush=True)


if __name__ == "__main__":
    main()
