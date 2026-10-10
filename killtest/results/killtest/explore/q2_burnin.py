"""EXPLORATORY (Q2 part 2). Burn-in refit (train days 3-4, test days 5-7), without (A) and with (B) data-disk use
as a second input, judged by the frozen checks. Plan: explore/LOG.md, 2026-10-09 23:39.
Checks of the method first: V1 rebuilds the frozen model from days 2-3 with freeze_like (added check);
V2 reruns the frozen checks on days 4-7 through the patched PartSet and must reproduce stages/verdict.json.
Run from killtest/:  .venv/bin/python results/killtest/explore/q2_burnin.py [V1 V2 A B]
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import q2_lib as L                                    # noqa: E402  (patches checks.PartSet / part_frame)
from ktlib import config as KC                       # noqa: E402

W = "results/killtest/work"
EX = "results/killtest/explore"
T = os.path.join(EX, "tables")


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not math.isfinite(float(o)) else float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return _jsonable(o.tolist())
    return o


def diff(a, b, path="", out=None, tol=1e-9):
    out = [] if out is None else out
    a, b = _jsonable(a), _jsonable(b)
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}/{k}: missing on one side")
            else:
                diff(a[k], b[k], f"{path}/{k}", out, tol)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} vs {len(b)}")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                diff(x, y, f"{path}[{i}]", out, tol)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        if abs(a - b) > tol * max(1.0, abs(a), abs(b)):
            out.append(f"{path}: {a} vs {b}")
    elif a != b:
        out.append(f"{path}: {a!r} vs {b!r}")
    return out


def dump(name, obj):
    with open(os.path.join(T, name), "w") as f:
        json.dump(_jsonable(obj), f)


def main(steps):
    cfg = KC.load(None)
    model = json.load(open(os.path.join(W, "frozen", "model.json")))
    choice = json.load(open(os.path.join(W, "stages", "choose.json")))
    verdict = json.load(open(os.path.join(W, "stages", "verdict.json")))
    U = L.disk_use_table(os.path.join(T, "state.csv.gz"))
    rows = []
    for arm in cfg["arms"]:
        t0 = time.time()
        if "V1" in steps:
            am = L.freeze_like(W, cfg, arm, choice, [2, 3], 2, 3, [2, 3])
            d = diff(am, model["arms"][arm])
            print(f"V1 {arm}: freeze_like(2,3,[2,3]) vs frozen model: {len(d)} differences", d[:5], flush=True)
        if "V2" in steps:
            out = L.judge(W, cfg, arm, model["arms"][arm], [2, 3, 4, 5, 6, 7], [2, 3], [4, 5, 6, 7])
            ref = verdict["arms"][arm]
            mism = []
            for fid, r in out["fields"].items():
                if r["verdict"] != ref["fields"][fid]["verdict"]:
                    mism.append(f"{fid} verdict {r['verdict']} vs {ref['fields'][fid]['verdict']}")
                for pn, p in r.get("parts", {}).items():
                    q = ref["fields"][fid]["parts"][pn]
                    for k in ("bias", "counts", "noise", "fa", "detection"):
                        if k in p and p[k].get("status") != q.get(k, {}).get("status"):
                            mism.append(f"{fid}/{pn}/{k} {p[k].get('status')} vs {q.get(k, {}).get('status')}")
            nd = len(diff(out["fields"], ref["fields"], tol=1e-9))
            print(f"V2 {arm}: statuses differing from verdict.json: {len(mism)} {mism[:5]}; numeric differences "
                  f"in the field results: {nd}", flush=True)
            rows += L.summary_rows("frozen (days 2-3 -> 4-7, rerun)", arm, out)
        if "A" in steps:
            amA = L.freeze_like(W, cfg, arm, choice, [3, 4], 3, 4, [3, 4])
            dump(f"q2_model_A_{arm}.json", amA)
            outA = L.judge(W, cfg, arm, amA, [3, 4, 5, 6, 7], [3, 4], [5, 6, 7])
            dump(f"q2_result_A_{arm}.json", outA)
            rows += L.summary_rows("A burn-in (3-4 -> 5-7)", arm, outA)
            print(f"A {arm}: " + ", ".join(f"{k} {v['verdict']}" for k, v in outA["fields"].items()), flush=True)
        if "B" in steps:
            hook = L.make_disk_hook(U)
            amB = L.freeze_like(W, cfg, arm, choice, [3, 4], 3, 4, [3, 4], hook=hook)
            dump(f"q2_model_B_{arm}.json", amB)
            outB = L.judge(W, cfg, arm, amB, [3, 4, 5, 6, 7], [3, 4], [5, 6, 7], hook=hook)
            dump(f"q2_result_B_{arm}.json", outB)
            rows += L.summary_rows("B burn-in + disk use (3-4 -> 5-7)", arm, outB)
            print(f"B {arm}: " + ", ".join(f"{k} {v['verdict']}" for k, v in outB["fields"].items()), flush=True)
            for fid in ("F2", "F3"):
                for pn, pd_ in amB[fid]["parts"].items():
                    print(f"   B {arm} {fid} beta per node:",
                          {u: round(d["curve"].get("beta", 0.0), 3) for u, d in pd_["units"].items()}, flush=True)
            print(f"   B {arm} F5 exposure b (unit, train days): ",
                  {f"{k[0]}{list(k[1])}": round(v[0], 3) for k, v in L.STATE.get("count_b", {}).items()
                   if k[0] in cfg["arms"][arm]["nodes"]}, flush=True)
        print(f"{arm} done in {time.time() - t0:.0f}s", flush=True)
    if rows:
        tag = "_".join(steps)
        pd.DataFrame(rows).to_csv(os.path.join(T, f"q2_burnin_{tag}.csv"), index=False)


if __name__ == "__main__":
    main(sys.argv[1:] or ["V1", "V2", "A", "B"])
