"""EXPLORATORY (Q2 part 2, reporting). Side-by-side of the frozen verdict (train 2-3, test 4-7), A and B
(train 3-4, test 5-7) per field and arm, with bias, noise and false alarms shown separately.
Reads stages/verdict.json and tables/q2_result_{A,B}_<arm>.json; writes tables/q2_burnin_compare.csv.
Run from killtest/:  .venv/bin/python results/killtest/explore/q2_compare.py
"""
import json
import os

import pandas as pd

W = "results/killtest/work"
T = "results/killtest/explore/tables"


def rows(version, arm, fields):
    out = []
    for fid, r in fields.items():
        row = {"arm": arm, "field": fid, "version": version, "verdict": r["verdict"]}
        for p in r.get("parts", {}).values():
            b, c, n, f, d = (p.get(k, {}) for k in ("bias", "counts", "noise", "fa", "detection"))
            row.update({
                "bias": b.get("status"), "bias_pooled_max_D0": b.get("max_abs_pooled_D0"),
                "bias_node_max_D0": b.get("max_abs_node_D0"),
                "bias_killed_cells": len(b["killed_cells"]) if "killed_cells" in b else None,
                "counts": c.get("status"), "counts_R": c.get("ratio"),
                "noise": n.get("status"), "noise_ratio": n.get("ratio"),
                "fa": f.get("status"), "fa_ratio_k2": f.get("ratio_k2"),
                "fa_implied_at_kill": f.get("implied_factor_at_kill_threshold"),
                "detection": d.get("status")})
        out.append(row)
    return out


verdict = json.load(open(os.path.join(W, "stages", "verdict.json")))
R = []
for arm in ("shared", "dedicated"):
    R += rows("frozen 2-3 -> 4-7", arm, verdict["arms"][arm]["fields"])
    for v in ("A", "B"):
        R += rows(f"{v} 3-4 -> 5-7", arm, json.load(open(os.path.join(T, f"q2_result_{v}_{arm}.json")))["fields"])
df = pd.DataFrame(R)
df.to_csv(os.path.join(T, "q2_burnin_compare.csv"), index=False)
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 200)
print(df.round(3).to_string(index=False))
