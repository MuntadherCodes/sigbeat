"""EXPLORATORY (Q3 part 2, platform). From the raw collector files, the `plat` record (every 60 s) on days 2-8 for
d01-d03 and n01-n03: any change in CPU model, kernel, or the set of `cpu MHz` values, with its time.
Run from killtest/:  .venv/bin/python results/killtest/explore/q3_platform.py
"""
import glob
import gzip
import json
import os

import pandas as pd

RK = "results/killtest"
T = os.path.join(RK, "explore", "tables")
D2 = pd.Timestamp("2026-10-02 21:00", tz="UTC").timestamp()
D8END = pd.Timestamp("2026-10-09 21:00", tz="UTC").timestamp()

rows, changes = [], []
for n in ("d01", "d02", "d03", "n01", "n02", "n03"):
    recs = []
    for p in sorted(glob.glob(os.path.join(RK, "raw", n, f"{n}-*.jsonl.gz"))):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for line in f:
                if '"plat"' not in line:
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                t = r.get("t")
                if t is None or t < D2 or t >= D8END:
                    continue
                pl = r["plat"]
                recs.append((float(t), pl.get("model"), pl.get("kernel"), tuple(sorted(set(pl.get("mhz") or [])))))
    recs.sort()
    prev = None
    for t, model, kern, mhz in recs:
        cur = (model, kern, mhz)
        if prev is not None and cur != prev:
            changes.append({"node": n, "t": t, "utc": pd.Timestamp(t, unit="s", tz="UTC").isoformat(),
                            "before": repr(prev), "after": repr(cur)})
        prev = cur
    mh = [x for r in recs for x in r[3]]
    rows.append({"node": n, "n_records": len(recs), "first": pd.Timestamp(recs[0][0], unit="s", tz="UTC").isoformat(),
                 "last": pd.Timestamp(recs[-1][0], unit="s", tz="UTC").isoformat(),
                 "models": "; ".join(sorted({str(r[1]) for r in recs})), "kernels": "; ".join(sorted({str(r[2]) for r in recs})),
                 "mhz_sets": len({r[3] for r in recs}), "mhz_min": min(mh) if mh else None, "mhz_max": max(mh) if mh else None,
                 "n_changes": sum(c["node"] == n for c in changes)})
S = pd.DataFrame(rows)
S.to_csv(os.path.join(T, "q3_platform.csv"), index=False)
pd.DataFrame(changes, columns=["node", "t", "utc", "before", "after"]).to_csv(os.path.join(T, "q3_platform_changes.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 20); pd.set_option("display.max_colwidth", 60)
print(S.to_string(index=False))
print(f"changes: {len(changes)}")
for c in changes[:20]:
    print(c)
