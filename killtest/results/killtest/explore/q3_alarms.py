"""EXPLORATORY (Q3 parts 1 and 2). Model A (train days 3-4, tests 5-7) throughout. Plan: explore/LOG.md, 10:10.
(1) F3 and F7, both arms: CUSUM alarms on days 5-7 at A's thresholds (and k = 2 excursions), tagged by the 5 min
    before each alarm (merge >= 25 MB/10 s, large merge from events.csv, steal above the node's day 3-4 median,
    load bin, minutes since the last schedule step); share of alarms vs share of exposure; alarms and implied FA
    factor when merge-tagged intervals carry no evidence (as the knee rule does).
(2) Dedicated F7: per node daily mean A residual by load bin, days 3-7; F7 covariate range days 3-4 vs 5-7.
Run from killtest/:  .venv/bin/python results/killtest/explore/q3_alarms.py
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
from ktlib.analysis import cusum as K                # noqa: E402
from ktlib.analysis import stages as ST              # noqa: E402
from ktlib.analysis.curves import Curve              # noqa: E402
from ktlib.analysis.ingest import load_intervals     # noqa: E402

W = "results/killtest/work"
EX = "results/killtest/explore"
T = os.path.join(EX, "tables")
CPU = ["user", "nice", "sys", "idle", "iowait", "irq", "softirq", "steal"]
MERGE_BYTES = 25e6          # per 10-s interval, fixed in the plan
LOOK = 300                  # s; the 30 intervals ending at the alarm interval
STEP_CLASSES = [0, 5, 15, 30, 60, np.inf]
STEP_LABELS = ["0-5", "5-15", "15-30", "30-60", ">=60"]


def node_context(nodes, events):
    """Per node, indexed by g: merge tag, large-merge tag, 5-min mean steal, minutes since step, day."""
    out = {}
    for n in nodes:
        iv = load_intervals(W, n)
        iv = iv[iv["day"].isin([3, 4, 5, 6, 7])].sort_values("t0")
        tot = sum(iv[f"d_cpu_{c}"].fillna(0) for c in CPU)
        d = pd.DataFrame({"t0": iv["t0"].to_numpy(float), "day": iv["day"].to_numpy(int),
                          "usable": iv["usable"].to_numpy(bool),
                          "cp": iv["d_j_cp_bytes"].to_numpy(float),
                          "steal": (iv["d_cpu_steal"] / tot.where(tot > 0)).to_numpy(float),
                          "step_start": iv["step_start"].to_numpy(float)})
        d["g"] = np.round(d["t0"] / 10.0).astype(np.int64)
        d = d.drop_duplicates("g").set_index(pd.to_datetime(d["t0"], unit="s"))
        roll = d[["cp", "steal"]].rolling(f"{LOOK}s", closed="right")
        d["merge"] = (roll["cp"].max() >= MERGE_BYTES).to_numpy()
        d["steal5"] = roll["steal"].mean().to_numpy()
        med = float(np.nanmedian(d.loc[d["day"].isin([3, 4]) & d["usable"], "steal"]))
        d["steal_hi"] = d["steal5"] > med
        ev = events[events["node"] == n]
        lm = np.zeros(len(d), bool)
        t = d["t0"].to_numpy()
        for s, e in zip(ev["start"].to_numpy(float), ev["end"].to_numpy(float)):
            lm |= (t >= s) & (t <= e + LOOK)
        d["large_merge"] = lm
        d["since_step_min"] = (d["t0"] - d["step_start"]) / 60.0
        d["step_class"] = pd.cut(d["since_step_min"], STEP_CLASSES, right=False, labels=STEP_LABELS).astype(str)
        d["steal_median_d34"] = med
        out[n] = d.reset_index(drop=True).set_index("g")
    return out


def build(cfg, ad, fm, fid, test_days):
    v = ST._variant(fid, fm["variant"])
    part = v.parts[0]
    pm = fm["parts"][part.name]
    F = C.part_frame(ad, v, part, fm.get("coef"))
    ps = C.PartSet(F, v.kind, cfg, [2, 3], test_days, peer=v.peer, scope=v.scope,
                   floor_rate=pm.get("floor_rate", 0.0))       # [2, 3] -> [3, 4] via the q2_lib override
    for u, d in pm["units"].items():
        if u in ps.units:
            ps.point[u] = Curve.from_dict(d["curve"])
    models = {u: K.model_from_dict(d["model"]) for u, d in pm["units"].items()}
    E = ps.residuals(ps.point, winsorise=False)
    return v, ps, E, models


def fa_numbers(cfg, v, ps, E, knee, models):
    a = cfg["analysis"]
    target = ST._part_target(cfg, len(v.parts))
    exc = C.excursion_counts(ps, E, knee, models)
    impk = C.implied_factor(ps, E, knee, models, cfg, target, a["fa_check"]["kill_threshold_factor"], None)
    return {"alarms_h": sum(x["frozen_alarms"] or 0 for x in exc.values()), "k2": sum(x["k2"] for x in exc.values()),
            "exposure": sum(x["exposure"] for x in exc.values()), "implied_at_kill": impk["factor"]}


def part1(cfg, models_A, ctx, results_A):
    alarms, shares, masked, checks = [], [], [], []
    for arm in ("shared", "dedicated"):
        ad = C.ArmData(W, cfg, arm, days=[3, 4, 5, 6, 7])
        for fid in ("F3", "F7"):
            fm = models_A[arm][fid]
            knee = fm["knee"]
            v, ps, E, models = build(cfg, ad, fm, fid, [5, 6, 7])
            base = fa_numbers(cfg, v, ps, E, knee, models)
            ref = list(results_A[arm]["fields"][fid]["parts"].values())[0]["fa"]
            checks.append({"arm": arm, "field": fid, "alarms_h": base["alarms_h"],
                           "alarms_h_q2": sum(x["frozen_alarms"] for x in ref["per_unit_test"].values()),
                           "k2": base["k2"], "k2_q2": ref["k2_test"], "implied_at_kill": base["implied_at_kill"],
                           "implied_at_kill_q2": ref["implied_factor_at_kill_threshold"]})
            expo = []
            for u, U in ps.units.items():
                m = models.get(u)
                ell = C.unit_series(ps, E, u, knee, m)
                phi = K.cusum_path(ell) / K.LN10
                cx = ctx[u].reindex(U.g)
                fin = np.isfinite(ell)
                e = pd.DataFrame({"g": U.g[fin], "bin": U.bin[fin]})
                for c in ("merge", "large_merge", "steal_hi", "step_class"):
                    e[c] = cx[c].to_numpy()[fin]
                e["unit"] = u
                expo.append(e)
                for kind, lev in (("h", m.h / K.LN10), ("k2", 2.0)):
                    for i in K.excursions(phi, lev):
                        r = cx.iloc[i]
                        alarms.append({"arm": arm, "field": fid, "unit": u, "kind": kind, "g": int(U.g[i]),
                                       "t": float(U.g[i]) * 10.0, "day": int(U.day[i]), "bin": int(U.bin[i]),
                                       "merge": bool(r["merge"]), "large_merge": bool(r["large_merge"]),
                                       "steal_hi": bool(r["steal_hi"]), "steal5": float(r["steal5"]),
                                       "since_step_min": float(r["since_step_min"]),
                                       "step_class": r["step_class"]})
            X = pd.concat(expo, ignore_index=True)
            for c in ("merge", "large_merge", "steal_hi"):
                X[c] = X[c].fillna(False).astype(bool)
            A = pd.DataFrame([a for a in alarms if a["arm"] == arm and a["field"] == fid])
            for kind in ("h", "k2"):
                Ak = A[A["kind"] == kind] if len(A) else A
                nA = len(Ak)

                def add(tag, val, a_mask, x_mask, a_base=None, x_base=None):
                    ab = np.ones(nA, bool) if a_base is None else a_base
                    xb = np.ones(len(X), bool) if x_base is None else x_base
                    sa = float(a_mask[ab].mean()) if ab.sum() else np.nan
                    sx = float(x_mask[xb].mean()) if xb.sum() else np.nan
                    shares.append({"arm": arm, "field": fid, "alarms": kind, "n_alarms": int(ab.sum()), "tag": tag,
                                   "value": val, "share_alarms": sa, "share_time": sx,
                                   "ratio": sa / sx if sx and np.isfinite(sx) and sx > 0 else np.nan})
                if nA == 0:
                    shares.append({"arm": arm, "field": fid, "alarms": kind, "n_alarms": 0, "tag": "none"})
                    continue
                am = Ak["merge"].to_numpy(bool)
                add("merge", True, am, X["merge"].to_numpy())
                add("large_merge", True, Ak["large_merge"].to_numpy(bool), X["large_merge"].to_numpy())
                add("steal_hi", True, Ak["steal_hi"].to_numpy(bool), X["steal_hi"].to_numpy())
                add("steal_hi | no merge", True, Ak["steal_hi"].to_numpy(bool), X["steal_hi"].to_numpy(),
                    ~am, ~X["merge"].to_numpy())
                add("merge or steal_hi", True, am | Ak["steal_hi"].to_numpy(bool),
                    X["merge"].to_numpy() | X["steal_hi"].to_numpy())
                for b in sorted(X["bin"].unique()):
                    add("bin", int(b), Ak["bin"].to_numpy() == b, X["bin"].to_numpy() == b)
                for s in STEP_LABELS:
                    add("since_step", s, Ak["step_class"].to_numpy() == s, X["step_class"].to_numpy() == s)
            masked.append({"arm": arm, "field": fid, "mask": "none", **base, "exposure_removed": 0.0})
            for tag in ("merge", "large_merge"):
                E2 = {}
                for u, U in ps.units.items():
                    mk = ctx[u][tag].reindex(U.g).fillna(False).to_numpy(bool)
                    E2[u] = np.where(mk, np.nan, E[u])
                r = fa_numbers(cfg, v, ps, E2, knee, models)
                r["exposure_removed"] = 1.0 - r["exposure"] / base["exposure"]
                masked.append({"arm": arm, "field": fid, "mask": tag, **r})
            print(f"{arm} {fid}: alarms at h {base['alarms_h']}, k2 {base['k2']}, implied {base['implied_at_kill']:.1f}",
                  flush=True)
    return pd.DataFrame(alarms), pd.DataFrame(shares), pd.DataFrame(masked), pd.DataFrame(checks)


def part2(cfg, models_A):
    arm, fid = "dedicated", "F7"
    ad = C.ArmData(W, cfg, arm, days=[3, 4, 5, 6, 7])
    v, ps, E, models = build(cfg, ad, models_A[arm][fid], fid, [3, 4, 5, 6, 7])
    d0 = ST.delta0(cfg)
    rows, hourly, zr = [], [], []
    for u, U in ps.units.items():
        ok = np.isfinite(E[u]) & U.usable & (U.bin >= 0)
        df = pd.DataFrame({"day": U.day[ok], "bin": U.bin[ok], "e": E[u][ok] / d0, "g": U.g[ok]})
        for (day, b), x in df.groupby(["day", "bin"]):
            rows.append({"node": u, "day": int(day), "bin": int(b), "n": len(x), "mean_D0": float(x["e"].mean())})
        df["e_dm"] = df["e"] - df.groupby("bin")["e"].transform("mean")
        df["hour"] = (df["g"] * 10 // 3600).astype(int)
        h = df.groupby("hour").agg(day=("day", "first"), e=("e", "mean"), e_dm=("e_dm", "mean"), n=("e", "size"))
        h["node"] = u
        hourly.append(h.reset_index())
        z = U.z
        tr = np.isin(U.day, [3, 4]) & np.isfinite(z) & U.usable
        te = np.isin(U.day, [5, 6, 7]) & np.isfinite(z) & U.usable
        lo, hi = np.nanmin(z[tr]), np.nanmax(z[tr])
        p1, p99 = np.nanpercentile(z[tr], [1, 99])
        zr.append({"node": u, "z_min_d34": lo, "z_max_d34": hi, "z_p1_d34": p1, "z_p99_d34": p99,
                   "z_median_d34": float(np.nanmedian(z[tr])), "z_median_d567": float(np.nanmedian(z[te])),
                   "share_d567_in_minmax": float(((z[te] >= lo) & (z[te] <= hi)).mean()),
                   "share_d567_in_p1p99": float(((z[te] >= p1) & (z[te] <= p99)).mean())})
        for day in (3, 4, 5, 6, 7):
            m = U.day == day
            zr[-1][f"z_median_day{day}"] = float(np.nanmedian(z[m & np.isfinite(z)])) if m.any() else np.nan
    return pd.DataFrame(rows), pd.concat(hourly, ignore_index=True), pd.DataFrame(zr)


def main():
    cfg = KC.load(None)
    models_A = {arm: json.load(open(os.path.join(T, f"q2_model_A_{arm}.json"))) for arm in ("shared", "dedicated")}
    results_A = {arm: json.load(open(os.path.join(T, f"q2_result_A_{arm}.json"))) for arm in ("shared", "dedicated")}
    events = pd.read_csv(os.path.join(T, "events.csv"))
    nodes = [n for arm in ("shared", "dedicated") for n in cfg["arms"][arm]["nodes"]]
    L.STATE["train_override"] = [3, 4]
    ctx = node_context(nodes, events)
    al, sh, mk, ck = part1(cfg, models_A, ctx, results_A)
    al.to_csv(os.path.join(T, "q3_alarms.csv"), index=False)
    sh.to_csv(os.path.join(T, "q3_tag_shares.csv"), index=False)
    mk.to_csv(os.path.join(T, "q3_merge_masked.csv"), index=False)
    ck.to_csv(os.path.join(T, "q3_check_vs_q2.csv"), index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300); pd.set_option("display.max_columns", 30)
    print(ck.to_string(index=False))
    dm, hr, zr = part2(cfg, models_A)
    L.STATE["train_override"] = None
    dm.to_csv(os.path.join(T, "q3_f7_dedicated_daybin.csv"), index=False)
    hr.to_csv(os.path.join(T, "q3_f7_dedicated_hourly.csv"), index=False)
    zr.to_csv(os.path.join(T, "q3_f7_dedicated_zrange.csv"), index=False)
    print("written", flush=True)


if __name__ == "__main__":
    main()
