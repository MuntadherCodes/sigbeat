"""Day-2 (burn-in) check of the claim fields in the achieved-guard steps (author's request, 19 Oct 2026).

Read-only on results/. Runs the frozen ingest (days [2] only) into --work, outside results/confirm/work, then applies
the registered field functions (ktlib/analysis/fields.py) to its intervals:

  F11    retransmitted / sent segments per 10-s interval (f11_primary, n/w)
  LINKR  link retransmissions per segment sent, monitor side, per link (link_retrans, n/w)
  F7     mean latency per I/O on dm-0, ms (f7_primary, exp(y))
  F7-rel ln F7 of the node minus the mean ln F7 of the other nodes in the same interval (at least 3 peers).
         The registered F7-rel works on residuals against curves fitted on training days, which do not exist yet;
         at a fixed offered load the curve term is close to constant, so this raw peer-relative value stands in for it.

Guard steps: day-2 steps with achieved_ratio < 0.98. Comparison: passing steps (>= 0.98, normal mix) at the same
offered level. Intervals: `usable` (not transient, not excluded, in a bin). Per unit (node, or link monitor>target)
and offered level, the passing steps' 95th percentile; the share of guard-step intervals strictly above it, pooled.

usage: .venv/bin/python results/confirm/tools/day2_claimfields.py --work <scratch dir> [--skip-ingest]
"""
import argparse, json, os, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)
from ktlib import config as KC                                   # noqa: E402
from ktlib.analysis import fields as F                           # noqa: E402
from ktlib.analysis.ingest import ingest, load_intervals, load_links   # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--skip-ingest", action="store_true")
a = ap.parse_args()
C = os.path.join(ROOT, "results", "confirm")
cfg = KC.load(os.path.join(ROOT, "config", "confirm.yaml"))
nodes = [n for spec in cfg["arms"].values() for n in spec["nodes"]]
if not a.skip_ingest:
    hosts = json.load(open(os.path.join(C, "hosts.json")))
    cap = {"dedicated": json.load(open(os.path.join(C, "capacity-dedicated.json")))}
    ingest(os.path.join(C, "raw"), os.path.join(C, "runner", "dedicated"), hosts, cap, cfg, a.work, [2])

steps = [json.loads(l) for l in open(os.path.join(C, "runner", "dedicated", "steps.jsonl"))]
steps = [s for s in steps if s["day"] == 2 and s.get("achieved_ratio") is not None]
guard = {s["seq"] for s in steps if s["achieved_ratio"] < 0.98}
levels = {s["level_pct"] for s in steps if s["seq"] in guard}
passing = {s["seq"] for s in steps if s["achieved_ratio"] >= 0.98 and s["mix"] == "normal" and s["level_pct"] in levels}

IV = {n: load_intervals(a.work, n) for n in nodes}


def tag(df):
    df = df[(df["day"] == 2) & df["usable"].astype(bool)].copy()
    df["grp"] = np.where(df["seq"].isin(guard), "guard", np.where(df["seq"].isin(passing), "pass", ""))
    return df[df["grp"] != ""]


rows = []                                                          # unit, level, grp, value
for n, iv in IV.items():
    f11 = F.f11_primary(iv, cfg)
    f7 = F.f7_primary(iv, cfg)
    d = iv.assign(F11=(f11["n"] / f11["w"]).where(f11["valid"]), lnF7=f7["y"].where(f7["valid"]))
    IV[n] = d
lnF7 = pd.concat([d.set_index("g")["lnF7"].rename(n) for n, d in IV.items()], axis=1)
for n, d in IV.items():
    others = lnF7.drop(columns=n)
    cnt = others.notna().sum(axis=1)
    rel = (lnF7[n] - others.mean(axis=1)).where(cnt >= 3)
    d = d.assign(F7rel=d["g"].map(rel), F7=np.exp(d["lnF7"]))
    for fld in ("F11", "F7", "F7rel"):
        t = tag(d)
        rows += [(fld, n, lv, g, v) for lv, g, v in zip(t["level_pct"], t["grp"], t[fld]) if np.isfinite(v)]
for m in nodes:
    lk = F.link_frame(load_links(a.work, m), IV)
    if lk.empty:
        continue
    lr = F.link_retrans(lk, cfg)
    lk = lk.assign(LINKR=(lr["n"] / lr["w"]).where(lr["valid"]))
    t = tag(lk)
    rows += [("LINKR", f"{m}>{tg}", lv, g, v) for tg, lv, g, v in zip(t["target"], t["level_pct"], t["grp"], t["LINKR"])
             if np.isfinite(v)]

R = pd.DataFrame(rows, columns=["field", "unit", "level", "grp", "v"])
print(f"guard steps {sorted(guard)}; levels {sorted(levels)}; passing steps at those levels {sorted(passing)}")
out = {}
for fld, G in R.groupby("field"):
    p95 = G[G.grp == "pass"].groupby(["unit", "level"])["v"].quantile(0.95).rename("p95")
    g = G[G.grp == "guard"].join(p95, on=["unit", "level"])
    g = g[g["p95"].notna()]
    share = float((g["v"] > g["p95"]).mean()) if len(g) else float("nan")
    res = {"guard_n": int(len(g)), "pass_n": int((G.grp == "pass").sum()), "units": int(G.unit.nunique()),
           "guard_median": float(G[G.grp == "guard"]["v"].median()), "pass_median": float(G[G.grp == "pass"]["v"].median()),
           "share_above_pass_p95": share,
           "share_by_unit_max": float(g.assign(a=g["v"] > g["p95"]).groupby("unit")["a"].mean().max()) if len(g) else None}
    out[fld] = res
    print(f"{fld:6s} {json.dumps(res)}")
json.dump(out, open(os.path.join(a.work, "day2_claimfields.json"), "w"), indent=2)
