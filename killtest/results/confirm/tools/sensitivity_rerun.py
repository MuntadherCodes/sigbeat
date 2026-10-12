"""WP3 (IMPLEMENT_A10.md; AMENDMENT_A10.md section 8 and 12.3): SENSITIVITY CHECK. The kill test re-run with the
centring fix (analysis.centring = per_unit, A10 Clarification 12 October 2026 (WP1)); everything else frozen:

  choices from the frozen stages/choose.json; freeze on days 2-3; verdict on days 4-7 (the committed ci and reps);
  faults on day 8 and the final stage.

It does not change the kill test's verdict. It works on a copy of results/killtest/work/ in
results/confirm/sensitivity/work/ (interval and link tables not committed) and never writes to results/killtest/.
Writes results/confirm/sensitivity/comparison.json and comparison.csv: every field's checks and verdicts beside the
kill test's.

Run from killtest/ (detached, single-threaded):  .venv/bin/python results/confirm/tools/sensitivity_rerun.py
"""
from __future__ import annotations

import os

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import copy  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]                 # killtest/
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from ktlib import config as KC                             # noqa: E402
from ktlib.analysis import stages as ST                    # noqa: E402

WORK = ROOT / "results" / "killtest" / "work"
FAULTS_LOG = ROOT / "results" / "killtest" / "faults" / "faults.jsonl"
OUT = ROOT / "results" / "confirm" / "sensitivity"
COPY = OUT / "work"
DEVIATION = ("SENSITIVITY CHECK (A10 section 8, WP3): the kill test re-run with analysis.centring = per_unit; "
             "not the kill test's verdict")
CHECKS = ("bias", "noise", "fa", "detection", "coverage", "oc")


def load(p):
    with open(p) as f:
        return json.load(f)


def log(msg):
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def rows_for(label, verdict, final):
    out = []
    for arm, a in verdict["arms"].items():
        for fid, f in a["fields"].items():
            fin = final["arms"][arm]["fields"].get(fid, {})
            base = {"run": label, "arm": arm, "field": fid, "variant": f.get("variant"), "knee": f.get("knee"),
                    "healthy": f.get("verdict"), "final": fin.get("final"),
                    "real_faults": json.dumps(fin.get("real_faults", {}), sort_keys=True)}
            for pn, p in (f.get("parts") or {}).items():
                r = dict(base, part=pn, part_status=p.get("status"))
                for c in CHECKS:
                    r[c] = (p.get(c) or {}).get("status") if isinstance(p.get(c), dict) else None
                b, fa, nz = p.get("bias") or {}, p.get("fa") or {}, p.get("noise") or {}
                r.update(bias_max_abs_pooled_D0=b.get("max_abs_pooled_D0"),
                         bias_max_abs_node_D0=b.get("max_abs_node_D0"), noise_ratio=nz.get("ratio"),
                         fa_ratio_k2_ub=fa.get("ratio_k2_ub"), fa_ratio_go_line=fa.get("ratio_go_line"),
                         fa_implied_factor=fa.get("implied_factor"),
                         fa_implied_factor_at_kill=fa.get("implied_factor_at_kill_threshold"))
                out.append(r)
            if not f.get("parts"):
                out.append(dict(base, part=None))
    return out


def main():
    t0 = time.time()
    if COPY.exists():
        raise SystemExit(f"{COPY} exists; a re-run goes to a new directory (results are never overwritten)")
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copytree(WORK, COPY)
    for p in ("frozen/model.json", "frozen/model.sha256", "stages/verdict.json", "stages/faults.json",
              "stages/final.json"):
        (COPY / p).unlink()
    log(f"copied {WORK} -> {COPY}; removed the kill test's model and verdict stages from the copy")
    cfg = KC.load(ROOT / "config" / "killtest.yaml")
    cfg = copy.deepcopy(cfg)
    cfg["analysis"]["centring"] = "per_unit"
    KC.check_switches(cfg)
    ref_v = load(WORK / "stages" / "verdict.json")
    ref_fin = load(WORK / "stages" / "final.json")
    ref_faults = load(WORK / "stages" / "faults.json")

    ST.stage_freeze(str(COPY), cfg, force_days=True)            # choices from the copy's (frozen) choose.json
    log(f"freeze done ({time.time() - t0:.0f} s)")
    ST.stage_verdict(str(COPY), cfg, ref_v["test_days"], ci=ref_v["ci"], reps=ref_v["reps"], deviation=DEVIATION)
    log(f"verdict done ({time.time() - t0:.0f} s)")
    ST.stage_faults(str(COPY), cfg, str(FAULTS_LOG), deviation=DEVIATION, day=int(ref_faults["day"]))
    log(f"faults and final done ({time.time() - t0:.0f} s)")

    new_v = load(COPY / "stages" / "verdict.json")
    new_fin = load(COPY / "stages" / "final.json")
    R = pd.DataFrame(rows_for("killtest", ref_v, ref_fin) + rows_for("sensitivity", new_v, new_fin))
    R.to_csv(OUT / "comparison.csv", index=False)
    key = ["arm", "field", "part"]
    W_ = R.pivot_table(index=key, columns="run", values=["healthy", "final"] + list(CHECKS), aggfunc="first",
                       dropna=False)
    changed = []
    for idx, row in W_.iterrows():
        for col in ["healthy", "final"] + list(CHECKS):
            a, b = row.get((col, "killtest")), row.get((col, "sensitivity"))
            if a != b and not (pd.isna(a) and pd.isna(b)):
                changed.append({"arm": idx[0], "field": idx[1], "part": idx[2], "what": col, "killtest": a,
                                "sensitivity": b})
    res = {"label": "SENSITIVITY CHECK: does not change the kill test's verdict",
           "time": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), "code_sha256": ST.code_hash()["code_sha256"],
           "config_change": {"analysis.centring": "per_unit"}, "deviation": DEVIATION,
           "seconds": round(time.time() - t0), "changed": changed,
           "resources": {arm: {"killtest": ref_fin["arms"][arm].get("resources"),
                               "sensitivity": new_fin["arms"][arm].get("resources")} for arm in ref_fin["arms"]},
           "issues": {"verdict": new_v.get("issues"), "faults": load(COPY / "stages" / "faults.json").get("issues")}}
    with open(OUT / "comparison.json", "w") as f:
        json.dump(res, f, indent=1, default=str)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 200)
    pd.set_option("display.max_columns", 40)
    print(R.round(3).to_string(index=False))
    print(json.dumps({k: v for k, v in res.items() if k != "resources"}, indent=1, default=str))
    print(json.dumps(res["resources"], indent=1))
    log("done")


if __name__ == "__main__":
    main()
