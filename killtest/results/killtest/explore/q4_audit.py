"""EXPLORATORY (Q4 part 1, audit). Plan: explore/LOG.md, 10:45.
For every continuous field and node in the frozen model (tests 4-7) and in model A (tests 5-7): the largest jump in
centring offset between neighbouring knots, and per load bin the share of test residuals beyond one winsorisation
bound (a bin is "all clipped" with >= 50 residuals and >= 99% beyond one bound). Root cause of A d01 F7's
oscillation: the centring system rebuilt with the frozen fitter's own data and `curves._centre_offsets`. F3's
per-node bias by load bin under A beside the pooled bias (from q2_result_A_<arm>.json).
Run from killtest/:  .venv/bin/python results/killtest/explore/q4_audit.py
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import q2_lib as L                                    # noqa: E402  (patches checks.PartSet / part_frame)
from ktlib import config as KC                       # noqa: E402
from ktlib.analysis import checks as C               # noqa: E402
from ktlib.analysis import curves as CV              # noqa: E402
from ktlib.analysis import stages as ST              # noqa: E402
from ktlib.analysis.curves import Curve              # noqa: E402

W = "results/killtest/work"
T = "results/killtest/explore/tables"
CONT = ("F2", "F3", "F7", "LINK")
JUMP_LIMIT = 0.5
ALL_CLIPPED = 0.99
MIN_N = 50


def bounds(c: Curve):
    return {int(b): (lo, hi) for b, lo, hi in zip(c.win_bins, c.win_lo, c.win_hi)}


def audit_model(cfg, label, arm, model, data_days, train_days, test_days, d0):
    L.STATE["train_override"] = list(train_days) if list(train_days) != [2, 3] else None
    ad = C.ArmData(W, cfg, arm, days=data_days)
    curves_rows, bin_rows = [], []
    for fid in CONT:
        fm = model.get(fid)
        if not fm or fm["variant"] is None:
            continue
        v = ST._variant(fid, fm["variant"])
        for part in v.parts:
            pm = fm["parts"].get(part.name)
            if not pm:
                continue
            F = C.part_frame(ad, v, part, fm.get("coef"))
            ps = C.PartSet(F, v.kind, cfg, [2, 3], test_days, peer=v.peer, scope=v.scope,
                           floor_rate=pm.get("floor_rate", 0.0))
            for u, d in pm["units"].items():
                if u in ps.units:
                    ps.point[u] = Curve.from_dict(d["curve"])
            E = ps.residuals(ps.point, winsorise=False)
            for u, d in pm["units"].items():
                c = Curve.from_dict(d["curve"])
                ox, ov = np.asarray(c.off_x, float), np.asarray(c.off_v, float)
                o = np.argsort(ox)
                jumps = np.abs(np.diff(ov[o])) if len(ov) > 1 else np.zeros(0)
                gaps = np.diff(ox[o]) if len(ox) > 1 else np.zeros(0)
                n_all = 0
                worst = 0.0
                if u in ps.units:
                    U = ps.units[u]
                    e = E[u]
                    for b, (lo, hi) in bounds(c).items():
                        m = U.usable & np.isfinite(e) & (U.bin == b)
                        n = int(m.sum())
                        if n == 0:
                            continue
                        below = float(np.mean(e[m] <= lo))
                        above = float(np.mean(e[m] >= hi))
                        share = max(below, above)
                        flag = n >= MIN_N and share >= ALL_CLIPPED
                        n_all += int(flag)
                        worst = max(worst, share if n >= MIN_N else 0.0)
                        bin_rows.append({"model": label, "arm": arm, "field": part.name, "unit": u, "bin": b, "n": n,
                                         "lo": lo, "hi": hi, "share_below": below, "share_above": above,
                                         "all_clipped": flag})
                jmax = float(jumps.max()) if len(jumps) else 0.0
                curves_rows.append({
                    "model": label, "arm": arm, "field": part.name, "unit": u,
                    "max_offset_jump": jmax, "max_offset_jump_D0": jmax / d0,
                    "gap_at_max_jump": float(gaps[int(np.argmax(jumps))]) if len(jumps) else np.nan,
                    "min_knot_gap": float(gaps.min()) if len(gaps) else np.nan,
                    "max_abs_offset": float(np.abs(ov).max()) if len(ov) else 0.0,
                    "all_clipped_bins": n_all, "worst_clipped_share": worst,
                    "artefact": bool(n_all > 0 or jmax > JUMP_LIMIT)})
    L.STATE["train_override"] = None
    return curves_rows, bin_rows


def centring_system(cfg, arm, model, unit, data_days, train_days, label):
    """Rebuild the centring step of the stored curve from the frozen fitter's own training data."""
    L.STATE["train_override"] = list(train_days) if list(train_days) != [2, 3] else None
    ad = C.ArmData(W, cfg, arm, days=data_days)
    fm = model["F7"]
    v = ST._variant("F7", fm["variant"])
    part = v.parts[0]
    pm = fm["parts"][part.name]
    F = C.part_frame(ad, v, part, fm.get("coef"))
    ps = C.PartSet(F, v.kind, cfg, [2, 3], [max(data_days)], peer=v.peer, scope=v.scope,
                   floor_rate=pm.get("floor_rate", 0.0))
    L.STATE["train_override"] = None
    f = ps.units[unit].fitter
    cur = f.point
    stored = Curve.from_dict(pm["units"][unit]["curve"])
    c, val = np.asarray(cur.centers, float), np.asarray(cur.values, float)
    e0 = f.yadj - (np.interp(f.lnx, c, val) if len(c) > 1 else val[0])
    nlb = int(f.lb.max()) + 2
    lbi = np.where(f.lb >= 0, f.lb, nlb - 1)
    ew = np.clip(e0, f.lo_pt, f.hi_pt)
    w = np.ones(f.n)
    sw = np.bincount(lbi, weights=w, minlength=nlb)
    sx = np.bincount(lbi, weights=w * f.lnx, minlength=nlb)
    se = np.bincount(lbi, weights=w * ew, minlength=nlb)
    wb = f.win[0]
    kept = [b for b in wb if sw[b] >= f.min_n]
    xb = np.array([sx[b] / sw[b] for b in kept])
    mb = np.array([se[b] / sw[b] for b in kept])
    order = np.argsort(xb)
    xb, mb, kept = xb[order], mb[order], [kept[i] for i in order]
    ov = CV._centre_offsets(f.lnx, lbi, w, kept, xb, mb)
    # the same matrix as _centre_offsets builds, for its condition number (diagnostic only)
    K = len(xb)
    sel = np.isin(lbi, kept)
    x, bb = f.lnx[sel], lbi[sel]
    idx = np.clip(np.searchsorted(xb, x), 1, K - 1)
    span = xb[idx] - xb[idx - 1]
    frac = np.clip(np.where(span > 0, (x - xb[idx - 1]) / np.where(span > 0, span, 1.0), 0.0), 0.0, 1.0)
    row = {b: i for i, b in enumerate(kept)}
    rows = np.array([row[b] for b in bb], int)
    A = np.zeros((K, K))
    np.add.at(A, (rows, idx - 1), 1.0 - frac)
    np.add.at(A, (rows, idx), frac)
    A = A / A.sum(axis=1, keepdims=True)
    out = []
    for i, b in enumerate(kept):
        lx = f.lnx[lbi == b]
        out.append({"model": label, "unit": unit, "bin": int(b), "n": int(sw[b]), "knot": float(xb[i]),
                    "lnx_p10": float(np.percentile(lx, 10)), "lnx_p90": float(np.percentile(lx, 90)),
                    "target_mean": float(mb[i]), "offset": float(ov[i]),
                    "diag_weight": float(A[i, i]), "cond_A": float(np.linalg.cond(A)),
                    "matches_stored": bool(np.allclose(ov, stored.off_v, atol=1e-9) and
                                           np.allclose(xb, stored.off_x, atol=1e-9))})
    return out


def f3_bias(results_A, d0):
    rows = []
    for arm, r in results_A.items():
        p = list(r["fields"]["F3"]["parts"].values())[0]
        b = p["bias"]
        units = p["units"]
        for i in range(len(b["pooled"])):
            row = {"arm": arm, "bin": i, "pooled": b["pooled"][i] / d0, "pooled_lo": b["lo"][i] / d0,
                   "pooled_hi": b["hi"][i] / d0}
            for j, u in enumerate(units):
                row[u] = b["node_point"][j][i] / d0
                row[f"{u}_lo"] = b["node_lo"][j][i] / d0
                row[f"{u}_hi"] = b["node_hi"][j][i] / d0
            row["killed_cells"] = str([c for c in b["killed_cells"] if c[1] == i])
            rows.append(row)
    return pd.DataFrame(rows)


def main():
    cfg = KC.load(None)
    d0 = ST.delta0(cfg)
    frozen = json.load(open(os.path.join(W, "frozen", "model.json")))["arms"]
    A = {arm: json.load(open(os.path.join(T, f"q2_model_A_{arm}.json"))) for arm in ("shared", "dedicated")}
    resA = {arm: json.load(open(os.path.join(T, f"q2_result_A_{arm}.json"))) for arm in ("shared", "dedicated")}
    cr, br = [], []
    for arm in ("shared", "dedicated"):
        for label, model, dd, tr, te in (("frozen", frozen[arm], [2, 3, 4, 5, 6, 7], [2, 3], [4, 5, 6, 7]),
                                         ("A", A[arm], [3, 4, 5, 6, 7], [3, 4], [5, 6, 7])):
            c_, b_ = audit_model(cfg, label, arm, model, dd, tr, te, d0)
            cr += c_
            br += b_
            print(f"audit {label} {arm} done", flush=True)
    CR, BR = pd.DataFrame(cr), pd.DataFrame(br)
    CR.to_csv(os.path.join(T, "q4_audit_curves.csv"), index=False)
    BR.to_csv(os.path.join(T, "q4_audit_bins.csv"), index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300); pd.set_option("display.max_columns", 30)
    print(CR.round(3).to_string(index=False))
    sysrows = []
    for label, model, dd, tr, unit in (("A", A["dedicated"], [3, 4, 5, 6, 7], [3, 4], "d01"),
                                       ("A", A["dedicated"], [3, 4, 5, 6, 7], [3, 4], "d02"),
                                       ("A", A["dedicated"], [3, 4, 5, 6, 7], [3, 4], "d03"),
                                       ("frozen", frozen["dedicated"], [2, 3, 4], [2, 3], "d01")):
        sysrows += centring_system(cfg, "dedicated", model, unit, dd, tr, label)
    SY = pd.DataFrame(sysrows)
    SY.to_csv(os.path.join(T, "q4_centring_f7_dedicated.csv"), index=False)
    print(SY.round(4).to_string(index=False))
    FB = f3_bias(resA, d0)
    FB.to_csv(os.path.join(T, "q4_f3_bias_A.csv"), index=False)
    print(FB.round(3).to_string(index=False))
    bad = CR[CR["artefact"] & CR["field"].isin(["F2", "F3"])]
    print("ARTEFACT IN F2/F3:", len(bad))
    if len(bad):
        print(bad.to_string(index=False))


if __name__ == "__main__":
    main()
