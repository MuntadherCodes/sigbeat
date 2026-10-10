"""EXPLORATORY (Q5 report step). Day-8 shifts of the memory and disk candidates (run 24) graded against the frozen
real-fault lines, the added view (LOG.md 12:16: episodes whose faulted node clearly slowed, local read 90% interval
above zero), expectation (c) (LOG.md 11:42), with the faulted node's Jolokia latency (run 23) beside each episode.
Reads tables/q5_cand_day8_<arm>.csv, q5_cand_checks_<arm>.csv, q5_jolokia.csv; writes tables/q5_view.csv and
tables/q5_view_summary.csv. Run from killtest/:  .venv/bin/python results/killtest/explore/q5_view.py
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
from ktlib import config as KC                        # noqa: E402

T = "results/killtest/explore/tables"
RF = KC.load(None)["analysis"]["real_faults"]
LINES = {"cont": (RF["go_lb"], RF["kill_lb"]), "count": (RF["count_go_lb"], RF["count_kill_lb"])}
# the view, fixed at 12:16 before any candidate result: these episodes, and only these, clearly slowed
VIEW = {("dedicated", "mem", 30, "d02"), ("dedicated", "mem", 60, "d02"), ("dedicated", "mem", 60, "d03"),
        ("dedicated", "mem", 85, "d02"), ("shared", "mem", 85, "n02"),
        ("dedicated", "disk", 60, "d03"), ("dedicated", "disk", 85, "d02"),
        ("shared", "disk", 60, "n02"), ("shared", "disk", 85, "n02")}


def grade(kind, lb):
    # the frozen real-fault rule for one episode (stages.py:923-931): go if lb >= go line, kill if lb < kill line
    if lb is None or not np.isfinite(lb):
        return "no data"
    go, kill = LINES[kind]
    return "go" if lb >= go else ("kill" if lb < kill else "between")


def main():
    J = pd.read_csv(os.path.join(T, "q5_jolokia.csv"))
    cols = ["local_read_pct", "local_read_pct_lo", "local_read_pct_hi", "local_write_pct", "local_write_pct_lo",
            "local_write_pct_hi", "coord_pct", "coord_pct_lo", "coord_pct_hi"]
    J = J[J["fault"].isin(["mem", "disk"])][["arm", "n", "fault", "level_pct", "node"] + cols]
    J["slowed"] = J["local_read_pct_lo"] > 0
    got = {(r.arm, r.fault, int(r.level_pct), r.node) for r in J.itertuples() if r.slowed}
    assert got == VIEW, f"slowed episodes differ from the 12:16 list: {sorted(got ^ VIEW)}"
    rows = []
    for arm in ("dedicated", "shared"):
        D = pd.read_csv(os.path.join(T, f"q5_cand_day8_{arm}.csv"), keep_default_na=False, na_values=[""])
        for r in D.itertuples():
            lb = r.lb_D0 if r.kind == "cont" else r.rate_ratio_lb
            pt = r.shift_D0 if r.kind == "cont" else r.rate_ratio
            rows.append({"arm": arm, "cand": r.cand, "group": r.cand[0], "kind": r.kind, "n": r.n, "fault": r.fault,
                         "level_pct": r.level_pct, "node": r.node, "point": pt, "lb": lb, "grade": grade(r.kind, lb),
                         "n_base": r.n_base, "n_fault": r.n_fault, "td_s": r.td_s})
    V = pd.DataFrame(rows).merge(J, on=["arm", "n", "fault", "level_pct", "node"], how="left", validate="m:1")
    assert V["local_read_pct"].notna().all()
    V.to_csv(os.path.join(T, "q5_view.csv"), index=False)

    C = pd.concat([pd.read_csv(os.path.join(T, f"q5_cand_checks_{a}.csv"), keep_default_na=False, na_values=[""])
                   for a in ("dedicated", "shared")])
    S = []
    for (arm, cand), g in V.groupby(["arm", "cand"], sort=False):
        own = "mem" if cand[0] == "M" else "disk"            # a memory candidate is judged on mem episodes
        o, ov = g[g["fault"] == own], g[(g["fault"] == own) & g["slowed"]]
        ck = C[(C["arm"] == arm) & (C["cand"] == cand)].iloc[0]
        S.append({"arm": arm, "cand": cand, "burnin": ck["verdict"],
                  "own_all": " ".join(o["grade"].str[0]), "own_all_go": int((o["grade"] == "go").sum()),
                  "own_all_n": len(o), "own_view_go": int((ov["grade"] == "go").sum()), "own_view_n": len(ov),
                  "own_view_nodata": int((ov["grade"] == "no data").sum()),
                  "answer": ck["verdict"] == "go" and len(ov) > 0 and (ov["grade"] == "go").all()})
    S = pd.DataFrame(S)
    S.to_csv(os.path.join(T, "q5_view_summary.csv"), index=False)

    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 600)
    print(S.to_string(index=False))
    # expectation (c): dedicated, one memory candidate at go in the 60% and the 85% mem episode
    d = V[(V["arm"] == "dedicated") & (V["group"] == "M") & (V["fault"] == "mem")]
    print("\n(c) dedicated memory candidates, mem episodes:")
    print(d.pivot_table(index="cand", columns=["level_pct", "node"], values="grade", aggfunc="first").to_string())
    print(d.pivot_table(index="cand", columns=["level_pct", "node"], values="lb", aggfunc="first").round(3).to_string())


if __name__ == "__main__":
    main()
