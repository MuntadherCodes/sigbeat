"""EXPLORATORY (Q4 parts 2 and 3). Model A's burn-in throughout (curve day 3, thresholds from day 4, x1.27, final
curves days 3-4; tests 5-7). Plan: explore/LOG.md, 10:45.
(2) F3 with CUSUM design shift c x D0, c in {1, 1.5, 2}: thresholds rebuilt the frozen way for each c (only
    ContModel.delta0 changes, inside checks.fit_cont_model); the FA go line kept at go_pooled x D0 by passing
    go_pooled / c to bias_equivalent_ratio; judged with the frozen judge_field; detection times for injected shifts
    of 1, 2, 3 D0; day-8 cpu / cpu_large episodes' F3 lower bounds under A's curves against each c.
(3) Peer-relative F2 and F3 (variant 'peer') built the A way and judged with the frozen judge_field.
Run from killtest/:  .venv/bin/python results/killtest/explore/q4_design.py [design] [peer]
"""
from __future__ import annotations

import copy
import json
import math
import os
import sys
import time

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import q2_lib as L                                    # noqa: E402  (patches checks.PartSet / part_frame)
import q3_alarms as Q3                                # noqa: E402
from q2_burnin import dump                            # noqa: E402
from ktlib import config as KC                       # noqa: E402
from ktlib.analysis import checks as C               # noqa: E402
from ktlib.analysis import cusum as K                # noqa: E402
from ktlib.analysis import stages as ST              # noqa: E402
from ktlib.analysis.curves import Curve              # noqa: E402

W = "results/killtest/work"
T = "results/killtest/explore/tables"
CS = (1.0, 1.5, 2.0)
INJ = (1, 2, 3)                                       # injected shifts in D0 -> losses 1 - 0.75^k

_ORIG_FIT = C.fit_cont_model
_ORIG_D0 = C._delta0
_ORIG_BER = C.bias_equivalent_ratio
SCALE = {"c": 1.0}


def _fit(ps, E, u, knee, cfg, target):
    C._delta0 = (lambda cf: SCALE["c"] * _ORIG_D0(cf))
    try:
        return _ORIG_FIT(ps, E, u, knee, cfg, target)
    finally:
        C._delta0 = _ORIG_D0


def _ber(model, cfg, k=2.0):
    cf = copy.deepcopy(cfg)
    cf["analysis"]["bias"]["go_pooled"] = cfg["analysis"]["bias"]["go_pooled"] / SCALE["c"]
    return _ORIG_BER(model, cf, k)


C.fit_cont_model = _fit
C.bias_equivalent_ratio = _ber


def only(choice, arm, fields, variant=None):
    ch = copy.deepcopy(choice)
    for fid in list(ch["arms"][arm]):
        if fid not in fields:
            ch["arms"][arm][fid] = {"variant": None, "knee": None, "note": "not built in Q4"}
        elif variant:
            ch["arms"][arm][fid]["variant"] = variant
    return ch


def summary(label, arm, fid, r, c=None):
    p = list(r["parts"].values())[0] if r.get("parts") else {}
    b, n, f, d = (p.get(k, {}) for k in ("bias", "noise", "fa", "detection"))
    return {"version": label, "arm": arm, "field": fid, "c": c, "verdict": r["verdict"],
            "bias": b.get("status"), "bias_pooled_max_D0": b.get("max_abs_pooled_D0"),
            "bias_node_max_D0": b.get("max_abs_node_D0"), "bias_killed_cells": len(b.get("killed_cells", [])),
            "noise": n.get("status"), "noise_ratio": n.get("ratio"), "noise_sd_test": n.get("sd_test"),
            "noise_sd_ref": n.get("sd_ref"), "fa": f.get("status"), "fa_k2_test": f.get("k2_test"),
            "fa_k2_ref": f.get("k2_ref"), "fa_ratio_k2": f.get("ratio_k2"), "fa_ratio_go_line": f.get("ratio_go_line"),
            "fa_implied": f.get("implied_factor"), "fa_implied_at_kill": f.get("implied_factor_at_kill_threshold"),
            "detection": d.get("status"), "det_median_s_10": (d.get("median_s") or {}).get("0.1", (d.get("median_s") or {}).get(0.1)),
            "det_median_s_25": (d.get("median_s") or {}).get("0.25", (d.get("median_s") or {}).get(0.25)),
            "det_median_s_50": (d.get("median_s") or {}).get("0.5", (d.get("median_s") or {}).get(0.5)),
            "reasons": "; ".join(r.get("reasons", []))}


def fault_lbs(cfg, arm, fm, d0):
    a = cfg["analysis"]["real_faults"]
    z = float(stats.norm.ppf(a["ci_one_sided"]))
    eps = [json.loads(x) for x in open("results/killtest/faults/faults.jsonl", encoding="utf-8") if x.strip()]
    eps = [e for e in eps if e.get("event") == "episode" and e.get("fault_start") and e.get("fault_end")
           and int(e.get("day", 8)) == 8 and e.get("arm") == arm and str(e.get("fault", "")).startswith("cpu")]
    L.STATE["train_override"] = [3, 4]
    ad = C.ArmData(W, cfg, arm, days=[3, 4, 8])
    v = ST._variant("F3", fm["variant"])
    part = v.parts[0]
    pm = fm["parts"][part.name]
    F = C.part_frame(ad, v, part, fm.get("coef"))
    ps = C.PartSet(F, v.kind, cfg, [2, 3], [8], peer=v.peer, scope=v.scope, floor_rate=pm.get("floor_rate", 0.0))
    L.STATE["train_override"] = None
    for u in list(ps.units):
        if u in pm["units"]:
            ps.point[u] = Curve.from_dict(pm["units"][u]["curve"])
    E = ps.residuals(ps.point, winsorise=False)
    models = {u: K.model_from_dict(d["model"]) for u, d in pm["units"].items()}
    out = []
    for ep in eps:
        win = ST._episode_windows(ep, cfg)
        units = [ep["node"]]
        r = ST._fault_field(ps, E, models, units, fm["knee"], win, v.kind, cfg, z, d0)
        out.append({"arm": arm, "n": ep["n"], "fault": ep["fault"], "level_pct": ep["level_pct"], "node": ep["node"],
                    "gate_flagged": ep.get("gate_flagged", False), "shift_D0_A": r.get("shift_D0"),
                    "lb_D0_A": r.get("lb_D0"), "td_s_A_c1": r["td_s"][0] if r["td_s"] else None})
    return out


def design(cfg, choice, d0):
    rows, det_rows, lb_rows = [], [], []
    frozen_faults = json.load(open(os.path.join(W, "stages", "faults.json")))["episodes"]
    resA = {arm: json.load(open(os.path.join(T, f"q2_result_A_{arm}.json"))) for arm in ("shared", "dedicated")}
    for arm in ("shared", "dedicated"):
        ch = only(choice, arm, ["F3"])
        for c in CS:
            t0 = time.time()
            SCALE["c"] = c
            am = L.freeze_like(W, cfg, arm, ch, [3, 4], 3, 4, [3, 4])
            out = L.judge(W, cfg, arm, am, [3, 4, 5, 6, 7], [3, 4], [5, 6, 7], fields=["F3"])
            dump(f"q4_design_{arm}_c{c}.json", {"model": am["F3"], "result": out["fields"]["F3"]})
            rows.append(summary("A, design shift", arm, "F3", out["fields"]["F3"], c))
            if c == 1.0:
                ref = resA[arm]["fields"]["F3"]
                same = L_diff(out["fields"]["F3"], ref)
                print(f"{arm} c=1 vs q2 A F3: {len(same)} differences {same[:3]}", flush=True)
            # detection times for injected 1, 2, 3 D0 (frozen checks.detection, fresh rng with the verdict salt)
            L.STATE["train_override"] = [3, 4]
            ad = C.ArmData(W, cfg, arm, days=[3, 4, 5, 6, 7])
            v, ps, E, models = Q3.build(cfg, ad, am["F3"], "F3", [5, 6, 7])
            L.STATE["train_override"] = None
            losses = [1.0 - 0.75 ** k for k in INJ]
            det = C.detection(ps, E, am["F3"]["knee"], models, cfg, ST._rng(cfg, f"verdict/{arm}/F3"), losses=losses)
            for k, s in zip(INJ, losses):
                dd = det[s]
                det_rows.append({"arm": arm, "c": c, "inject_D0": k, "loss": s, **dd})
            hs = [m.h for m in models.values()]
            rows[-1]["h_min"], rows[-1]["h_max"] = float(np.min(hs)), float(np.max(hs))
            print(f"{arm} c={c}: verdict {rows[-1]['verdict']}, FA {rows[-1]['fa']} implied@kill "
                  f"{rows[-1]['fa_implied_at_kill']:.3g}, det {rows[-1]['detection']}; "
                  f"{time.time() - t0:.0f}s", flush=True)
            if c == 1.0:
                lbs = fault_lbs(cfg, arm, am["F3"], d0)
                for r in lbs:
                    fz = [e for e in frozen_faults if e["arm"] == arm and e["n"] == r["n"] and e["fault"] == r["fault"]]
                    r["lb_D0_frozen"] = fz[0]["fields"].get("F3", {}).get("lb_D0") if fz else None
                    r["shift_D0_frozen"] = fz[0]["fields"].get("F3", {}).get("shift_D0") if fz else None
                    for cc in CS:
                        r[f"A_reaches_{cc}"] = bool(r["lb_D0_A"] is not None and r["lb_D0_A"] >= cc)
                        r[f"frozen_reaches_{cc}"] = bool(r["lb_D0_frozen"] is not None and r["lb_D0_frozen"] >= cc)
                lb_rows += lbs
    SCALE["c"] = 1.0
    return pd.DataFrame(rows), pd.DataFrame(det_rows), pd.DataFrame(lb_rows)


def L_diff(a, b):
    from q2_burnin import diff
    return diff(a, b, tol=1e-9)


def peer(cfg, choice):
    rows = []
    resA = {arm: json.load(open(os.path.join(T, f"q2_result_A_{arm}.json"))) for arm in ("shared", "dedicated")}
    for arm in ("shared", "dedicated"):
        t0 = time.time()
        ch = only(choice, arm, ["F2", "F3"], variant="peer")
        am = L.freeze_like(W, cfg, arm, ch, [3, 4], 3, 4, [3, 4])
        out = L.judge(W, cfg, arm, am, [3, 4, 5, 6, 7], [3, 4], [5, 6, 7], fields=["F2", "F3"])
        dump(f"q4_peer_{arm}.json", {"model": {k: am[k] for k in ("F2", "F3")}, "result": out["fields"]})
        for fid in ("F2", "F3"):
            rows.append(summary("A, primary (EXPLORE-02)", arm, fid, resA[arm]["fields"][fid]))
            rows.append(summary("A, peer", arm, fid, out["fields"][fid]))
        print(f"{arm} peer: " + ", ".join(f"{k} {v['verdict']}" for k, v in out["fields"].items()),
              f"{time.time() - t0:.0f}s", flush=True)
    return pd.DataFrame(rows)


def main(steps):
    cfg = KC.load(None)
    d0 = ST.delta0(cfg)
    choice = json.load(open(os.path.join(W, "stages", "choose.json")))
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)
    if "design" in steps:
        D, DT, LB = design(cfg, choice, d0)
        D.to_csv(os.path.join(T, "q4_design.csv"), index=False)
        DT.to_csv(os.path.join(T, "q4_design_detection.csv"), index=False)
        LB.to_csv(os.path.join(T, "q4_cpu_lower_bounds.csv"), index=False)
        print(D.round(3).to_string(index=False)); print(DT.round(3).to_string(index=False))
        print(LB.round(3).to_string(index=False))
    if "peer" in steps:
        P = peer(cfg, choice)
        P.to_csv(os.path.join(T, "q4_peer.csv"), index=False)
        print(P.round(3).to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1:] or ["design", "peer"])
