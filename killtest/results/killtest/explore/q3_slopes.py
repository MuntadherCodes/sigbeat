"""EXPLORATORY (Q3 part 3). B's final disk-use slope for F2 and F3 (days 3-4, curve units, / D0) against part 1's
b (days 3-7, frozen-model residuals with bin effects, D0 per unit of used_frac) with its 90% hour-bootstrap interval.
Run from killtest/:  .venv/bin/python results/killtest/explore/q3_slopes.py
"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.getcwd())
from ktlib import config as KC                 # noqa: E402
from ktlib.analysis import stages as ST        # noqa: E402

T = "results/killtest/explore/tables"
d0 = ST.delta0(KC.load(None))
S = pd.read_csv(os.path.join(T, "q2_size.csv"))
rows = []
for arm in ("shared", "dedicated"):
    mB = json.load(open(os.path.join(T, f"q2_model_B_{arm}.json")))
    for fid in ("F2", "F3"):
        for pn, pm in mB[fid]["parts"].items():
            for u, d in pm["units"].items():
                s = S[(S["node"] == u) & (S["field"] == fid)].iloc[0]
                rng = s["used_p95"] - s["used_p5"]
                bB = d["curve"].get("beta", float("nan")) / d0
                lo, hi = s["effect_lo"] / rng, s["effect_hi"] / rng
                rows.append({"arm": arm, "node": u, "field": fid, "beta_B_curve": d["curve"].get("beta"),
                             "zref_B": d["curve"].get("zref"), "b_B_D0": bB, "b_part1_D0": s["b"],
                             "part1_lo": lo, "part1_hi": hi, "ratio_B_over_part1": bB / s["b"],
                             "B_inside_part1_90": bool(lo <= bB <= hi)})
R = pd.DataFrame(rows)
R.to_csv(os.path.join(T, "q3_slopes.csv"), index=False)
pd.set_option("display.width", 250)
print(R.round(3).to_string(index=False))
