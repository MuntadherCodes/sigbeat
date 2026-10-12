"""WP1 acceptance check of the centring fix (AMENDMENT_A10.md section 8; IMPLEMENT_A10.md WP1), on the kill-test
archive. Read-only on results/killtest/; writes results/confirm/centring/.

Units: every continuous unit of the frozen model (final curves on days 2-3) and of model A (EXPLORE-02's burn-in
model, results/killtest/explore/tables/q2_model_A_<arm>.json, final curves on days 3-4): F2, F3, F7 and LINK as each
model stores them, plus D7 (F7's pre-registered "slave" variant, loop0), fitted on the same days.

Each unit's curve is refitted with the frozen fitter (checks.PartSet -> curves.ContFitter) and its centring step run
in each mode (analysis.centring). The refit with `solve` must reproduce the stored curve exactly (checked; D7 has no
stored curve).

  (a) no offset jump between neighbouring knots (sorted by off_x) above 0.5 log units, on any unit;
  (b) on units whose old fit (`solve`) has its largest jump below 0.5, the fitted values change by less than 0.01 log
      units at every bin centre (Curve.centers; the largest change over the knots is reported beside it).

--per-unit (A10, Clarification 12 October 2026 (WP1)): judges analysis.centring = per_unit instead, with LINK left
out of (a) (report-only) and its flags reported; writes acceptance_per_unit*.

bin_means is accepted if (a) and (b) hold on every unit. If not, the ridge (analysis.centring_ridge) is tried on a
fixed grid of strengths, judged on (a) and (b) only, and the smallest passing strength is reported. If neither passes
the script says so; the decision goes to the author (A10 section 8, the user's instruction of 12 October).

Run from killtest/ (detached, single-threaded):  .venv/bin/python results/confirm/tools/centring_acceptance.py
"""
from __future__ import annotations

import os

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]                 # killtest/
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from ktlib import config as KC                             # noqa: E402
from ktlib.analysis import checks as C                     # noqa: E402
from ktlib.analysis import curves as CV                    # noqa: E402
from ktlib.analysis import stages as ST                    # noqa: E402
from ktlib.analysis.curves import Curve                    # noqa: E402

W = ROOT / "results" / "killtest" / "work"
T = ROOT / "results" / "killtest" / "explore" / "tables"
OUT = ROOT / "results" / "confirm" / "centring"
CONT = ("F2", "F3", "F7", "LINK")
JUMP_LIMIT = 0.5          # (a), log units
MOVE_LIMIT = 0.01         # (b), log units
RIDGE_GRID = [float(x) for x in 10.0 ** np.arange(-4.0, 4.01, 0.25)]
assert tuple(RIDGE_GRID) == CV.PER_UNIT_RIDGE_GRID and JUMP_LIMIT == CV.PER_UNIT_JUMP


def max_jump(c: Curve) -> float:
    ox, ov = np.asarray(c.off_x, float), np.asarray(c.off_v, float)
    if len(ov) < 2:
        return 0.0
    o = np.argsort(ox, kind="stable")
    return float(np.max(np.abs(np.diff(ov[o]))))


def max_move(new: Curve, old: Curve, at) -> float:
    at = np.asarray(at, float)
    if at.size == 0:
        return 0.0
    d = np.abs(new.predict(at) - old.predict(at))
    return float(np.nanmax(d)) if np.isfinite(d).any() else 0.0


def same_curve(a: Curve, b: Curve) -> bool:
    return all(np.array_equal(np.asarray(getattr(a, k), float), np.asarray(getattr(b, k), float))
               for k in ("centers", "values", "off_x", "off_v", "win_lo", "win_hi"))


def fitters(cfg, model_label, arm, model, train_days):
    """Yield (field label, unit, fitter, stored curve or None) for every continuous unit of one model and arm."""
    ad = C.ArmData(str(W), cfg, arm, days=list(train_days))
    todo = [(fid, model[fid]["variant"], model[fid]) for fid in CONT if model.get(fid) and model[fid]["variant"]]
    todo.append(("D7", "slave", None))
    for label, vname, fm in todo:
        v = ST._variant("F7" if label == "D7" else label, vname)
        for part in v.parts:
            pm = fm["parts"].get(part.name) if fm else None
            if fm and not pm:
                continue
            F = C.part_frame(ad, v, part, fm.get("coef") if fm else None)
            if F.empty:
                continue
            ps = C.PartSet(F, v.kind, cfg, list(train_days), [max(train_days)], peer=v.peer, scope=v.scope,
                           floor_rate=pm.get("floor_rate", 0.0) if pm else 0.0)
            for u, U in sorted(ps.units.items()):
                stored = Curve.from_dict(pm["units"][u]["curve"]) if pm and u in pm["units"] else None
                yield (label if len(v.parts) == 1 else part.name), u, U.fitter, stored


def refit(f, mode: str, ridge: float | None = None) -> Curve:
    f.centring, f.centring_ridge, f.centring_choice = mode, ridge, None
    try:
        return f.fit(None, _set_win=(mode == "per_unit"))    # per_unit chooses on the point fit
    finally:
        f.centring, f.centring_ridge = "solve", None


def judge(rows: pd.DataFrame, col_jump: str, col_move: str, a_excludes=()) -> dict:
    fit = rows[rows["fitted"]]
    a_bad = fit[(fit[col_jump] > JUMP_LIMIT) & ~fit["field"].isin(a_excludes)]
    clean = fit[fit["old_jump"] < JUMP_LIMIT]
    b_bad = clean[clean[col_move] >= MOVE_LIMIT]
    return {"a_pass": a_bad.empty, "b_pass": b_bad.empty, "pass": a_bad.empty and b_bad.empty,
            "units": int(len(fit)), "units_clean_under_old_fit": int(len(clean)),
            "a_failures": a_bad[["model", "arm", "field", "unit", col_jump]].round(4).values.tolist(),
            "b_failures": b_bad[["model", "arm", "field", "unit", col_move]].round(4).values.tolist(),
            "largest_jump": float(fit[col_jump].max()), "largest_move_clean": float(clean[col_move].max())}


def main_per_unit():
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    cfg = KC.load(ROOT / "config" / "killtest.yaml")
    frozen = json.load(open(W / "frozen" / "model.json"))["arms"]
    rows = []
    for arm in ("shared", "dedicated"):
        for label, model, tr in (("frozen", frozen[arm], [2, 3]),
                                 ("A", json.load(open(T / f"q2_model_A_{arm}.json")), [3, 4])):
            for field, u, f, stored in fitters(cfg, label, arm, model, tr):
                old = refit(f, "solve")
                r = {"model": label, "arm": arm, "field": field, "unit": u, "fitted": bool(old.off_x),
                     "reproduces_stored": None if stored is None else same_curve(old, stored),
                     "old_jump": max_jump(old)}
                if r["fitted"]:
                    pu = refit(f, "per_unit")
                    ch = f.centring_choice
                    r.update(pu_mode=ch["mode"], pu_ridge=ch["ridge"], pu_flagged=ch["flagged"],
                             pu_jump=max_jump(pu), pu_move_centres=max_move(pu, old, old.centers),
                             pu_move_knots=max_move(pu, old, old.off_x))
                rows.append(r)
            print(f"{label} {arm} done ({time.time() - t0:.0f} s)", flush=True)
    R = pd.DataFrame(rows)
    fit = R[R["fitted"]]
    res = {"time": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), "code_sha256": ST.code_hash()["code_sha256"],
           "rule": "A10, Clarification 12 October 2026 (WP1): analysis.centring = per_unit; LINK not in (a)",
           "limits": {"jump": JUMP_LIMIT, "move": MOVE_LIMIT}, "units_total": int(len(R)),
           "units_not_fitted": R.loc[~R["fitted"], ["model", "arm", "field", "unit"]].values.tolist(),
           "solve_reproduces_stored": {"checked": int(R["reproduces_stored"].notna().sum()),
                                       "failed": R.loc[R["reproduces_stored"] == False,  # noqa: E712
                                                       ["model", "arm", "field", "unit"]].values.tolist()},
           "per_unit": judge(R, "pu_jump", "pu_move_centres", a_excludes=("LINK",)),
           "per_unit_at_knots": judge(R, "pu_jump", "pu_move_knots", a_excludes=("LINK",)),
           "choices": fit.groupby(["pu_mode"]).size().to_dict(),
           "changed_units": fit.loc[fit["pu_mode"] != "solve",
                                    ["model", "arm", "field", "unit", "old_jump", "pu_mode", "pu_ridge", "pu_jump"]]
           .round(4).values.tolist(),
           "flagged": fit.loc[fit["pu_flagged"].astype(bool), ["model", "arm", "field", "unit", "pu_jump"]]
           .round(4).values.tolist(),
           "link_over_limit": fit.loc[(fit["field"] == "LINK") & (fit["pu_jump"] > JUMP_LIMIT),
                                      ["model", "arm", "field", "unit", "pu_jump"]].round(4).values.tolist()}
    res["accepted"] = "per_unit" if res["per_unit"]["pass"] else None
    res["seconds"] = round(time.time() - t0)
    R.to_csv(OUT / "acceptance_per_unit_units.csv", index=False)
    with open(OUT / "acceptance_per_unit.json", "w") as fh:
        json.dump(res, fh, indent=1)
    pd.set_option("display.width", 220)
    pd.set_option("display.max_rows", 400)
    print(R.round(4).to_string(index=False))
    print(json.dumps(res, indent=1))
    print("ACCEPTED: per_unit" if res["accepted"] else "per_unit FAILS: STOP")


def main():
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    cfg = KC.load(ROOT / "config" / "killtest.yaml")
    frozen = json.load(open(W / "frozen" / "model.json"))["arms"]
    models = []
    for arm in ("shared", "dedicated"):
        models.append(("frozen", arm, frozen[arm], [2, 3]))
        models.append(("A", arm, json.load(open(T / f"q2_model_A_{arm}.json")), [3, 4]))
    rows, ridge_curves = [], []
    for label, arm, model, tr in models:
        for field, u, f, stored in fitters(cfg, label, arm, model, tr):
            old = refit(f, "solve")
            r = {"model": label, "arm": arm, "field": field, "unit": u, "fitted": bool(old.off_x),
                 "reproduces_stored": None if stored is None else same_curve(old, stored),
                 "n_knots": len(old.off_x), "n_centres": len(old.centers), "old_jump": max_jump(old)}
            if r["fitted"]:
                bm = refit(f, "bin_means")
                r.update(bm_jump=max_jump(bm), bm_move_centres=max_move(bm, old, old.centers),
                         bm_move_knots=max_move(bm, old, old.off_x))
                ridge_curves.append((len(rows), f, old))
            rows.append(r)
        print(f"{label} {arm} done ({time.time() - t0:.0f} s)", flush=True)
    R = pd.DataFrame(rows)
    res = {"time": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), "code_sha256": ST.code_hash()["code_sha256"],
           "limits": {"jump": JUMP_LIMIT, "move": MOVE_LIMIT}, "units_total": int(len(R)),
           "units_not_fitted": R.loc[~R["fitted"], ["model", "arm", "field", "unit"]].values.tolist(),
           "solve_reproduces_stored": {"checked": int(R["reproduces_stored"].notna().sum()),
                                       "failed": R.loc[R["reproduces_stored"] == False,  # noqa: E712
                                                       ["model", "arm", "field", "unit"]].values.tolist()},
           "old_fit": {"units_with_jump_over_limit": R.loc[R["fitted"] & (R["old_jump"] > JUMP_LIMIT),
                                                           ["model", "arm", "field", "unit", "old_jump"]]
                       .round(4).values.tolist()},
           "bin_means": judge(R, "bm_jump", "bm_move_centres"),
           "bin_means_at_knots": judge(R, "bm_jump", "bm_move_knots")}
    res["ridge"] = None
    if not res["bin_means"]["pass"]:
        grid = []
        for lam in RIDGE_GRID:
            jl, mc, mk = {}, {}, {}
            for i, f, old in ridge_curves:
                c = refit(f, "ridge", lam)
                jl[i], mc[i], mk[i] = max_jump(c), max_move(c, old, old.centers), max_move(c, old, old.off_x)
            Rl = R.assign(rg_jump=pd.Series(jl), rg_move_centres=pd.Series(mc), rg_move_knots=pd.Series(mk))
            j = judge(Rl, "rg_jump", "rg_move_centres")
            grid.append({"ridge": lam, **{k: j[k] for k in ("a_pass", "b_pass", "pass", "largest_jump",
                                                            "largest_move_clean")},
                         "n_a_failures": len(j["a_failures"]), "n_b_failures": len(j["b_failures"])})
            print(f"ridge {lam:g}: {'PASS' if j['pass'] else 'fail'} jump {j['largest_jump']:.3f} "
                  f"move {j['largest_move_clean']:.4f}", flush=True)
        passing = [g["ridge"] for g in grid if g["pass"]]
        res["ridge"] = {"grid": grid, "smallest_passing": min(passing) if passing else None}
        pd.DataFrame(grid).to_csv(OUT / "acceptance_ridge_grid.csv", index=False)
    res["accepted"] = ("bin_means" if res["bin_means"]["pass"] else
                       f"ridge {res['ridge']['smallest_passing']:g}" if res["ridge"]["smallest_passing"] is not None
                       else None)
    res["seconds"] = round(time.time() - t0)
    R.to_csv(OUT / "acceptance_units.csv", index=False)
    with open(OUT / "acceptance.json", "w") as fh:
        json.dump(res, fh, indent=1)
    pd.set_option("display.width", 220)
    pd.set_option("display.max_rows", 400)
    print(R.round(4).to_string(index=False))
    print(json.dumps({k: v for k, v in res.items() if k != "ridge"}, indent=1))
    print(f"ACCEPTED: {res['accepted']}" if res["accepted"] else "NEITHER bin_means NOR any ridge passes: STOP")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-unit", action="store_true")
    main_per_unit() if ap.parse_args().per_unit else main()
