"""EXPLORATORY (Q2 part 2). The frozen method with the days as parameters, for the burn-in refit.

Nothing in ktlib is edited. Two things are swapped at run time, inside this process only:
  * checks.PartSet: its training days can be overridden (judge_field hard-codes [2, 3]);
  * checks.part_frame: an optional hook adds data-disk use as a second input after the frozen field function.
freeze_like() is a copy of stages.stage_freeze's model building with the days as parameters (same calls, same order).
judge() calls the frozen stages.judge_field itself.
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import brentq

sys.path.insert(0, os.getcwd())
from ktlib.analysis import checks as C               # noqa: E402
from ktlib.analysis import cusum as K                # noqa: E402
from ktlib.analysis import stages as ST              # noqa: E402

_ORIG_PARTSET = C.PartSet
_ORIG_PART_FRAME = C.part_frame
STATE = {"train_override": None, "hook": None, "train_for_hook": None}


class _PartSet(_ORIG_PARTSET):
    def __init__(self, F, kind, cfg, train_days, test_days, **kw):
        if STATE["train_override"] is not None and list(train_days) == [2, 3]:
            train_days = STATE["train_override"]
        super().__init__(F, kind, cfg, train_days, test_days, **kw)


def _part_frame(ad, variant, part, coef=None):
    F = _ORIG_PART_FRAME(ad, variant, part, coef)
    if STATE["hook"] is not None and not F.empty:
        F = STATE["hook"](F, part.name, ad.cfg, STATE["train_for_hook"])
    return F


C.PartSet = _PartSet
C.part_frame = _part_frame


# ------------------------------------------------------------------ second input: data-disk use
def disk_use_table(path):
    S = pd.read_csv(path, usecols=["node", "t", "used_frac"])
    S["g"] = np.round(S["t"] / 10.0).astype(np.int64)
    return S.set_index(["node", "g"])["used_frac"]


def make_disk_hook(U: pd.Series, fields=("F2", "F3", "F5")):
    def hook(F, pname, cfg, train_days):
        if pname not in fields:
            return F
        F = F.copy()
        key = pd.MultiIndex.from_arrays([F["unit"].astype(str), np.round(F["g"]).astype(np.int64)])
        u = U.reindex(key).to_numpy(float)
        if "y" in F:                                        # continuous: the fitter's own linear covariate
            F["z"] = np.where(F["valid"], u, np.nan)
            F["valid"] = F["valid"] & np.isfinite(F["z"])
            return F
        return _count_exposure(F, u, cfg, train_days)        # count: exposure adjustment (not in frozen method)
    return hook


def _count_exposure(F, u, cfg, train_days):
    a = cfg["analysis"]
    F = F.copy()
    F["zc"] = u
    w0 = F["w"].to_numpy(float).copy()
    tr = F["day"].isin(train_days).to_numpy() & F["valid"].to_numpy(bool) & F["usable"].to_numpy(bool) \
        & np.isfinite(u)
    floor = ST.count_floor(F, train_days) * float(a["count_floor_per_node_day"])
    for unit in F["unit"].unique():
        m_all = (F["unit"] == unit).to_numpy()
        m = m_all & tr
        if m.sum() < 50:
            continue
        zref = float(np.median(u[m]))
        b = 0.0
        for _ in range(3):
            F.loc[m_all, "w"] = w0[m_all] * np.exp(b * (np.nan_to_num(u[m_all], nan=zref) - zref))
            Ft = F[m]
            ps = _ORIG_PARTSET(Ft, "count", cfg, list(train_days), [], floor_rate=floor)
            cur = ps.point.get(unit)
            if cur is None or not cur.ok:
                break
            pred = cur.predict(Ft["lnx"].to_numpy(float)) * w0[m]
            n = Ft["n"].to_numpy(float)
            dz = u[m] - zref
            ok = np.isfinite(pred) & (pred > 0) & np.isfinite(n)

            def score(bb):
                return float(np.sum(n[ok] * dz[ok]) - np.sum(pred[ok] * np.exp(bb * dz[ok]) * dz[ok]))
            try:
                b = brentq(score, -30, 30, xtol=1e-8)
            except ValueError:
                break
        F.loc[m_all, "w"] = w0[m_all] * np.exp(b * (np.nan_to_num(u[m_all], nan=zref) - zref))
        STATE.setdefault("count_b", {})[(unit, tuple(train_days))] = (b, zref)
    return F.drop(columns=["zc"])


# ------------------------------------------------------------------ model building (copy of stage_freeze)
def freeze_like(work, cfg, arm, choice, data_days, curve_day, ref_day, final_days, hook=None):
    """stage_freeze's model building for one arm: curve on curve_day -> threshold model and references on the
    residuals of ref_day -> final curves on final_days. The frozen version is (2, 3, [2, 3])."""
    a = cfg["analysis"]
    STATE["hook"] = hook
    ad = C.ArmData(work, cfg, arm, days=data_days)
    am = {}
    for fid in ST.CUSUM_FIELDS:
        ch = choice["arms"][arm][fid]
        if ch["variant"] is None:
            am[fid] = {"variant": None, "knee": None, "alternative_used": False, "knee_used": False,
                       "coef": None, "parts": {}, "choice_note": ch.get("note")}
            continue
        v = ST._variant(fid, ch["variant"])
        knee = ch["knee"]
        coefs_all = ST._costmodel_coefs(ad, cfg, final_days) if v.needs_fit else None
        coefs_one = ST._costmodel_coefs(ad, cfg, [curve_day]) if v.needs_fit else None
        parts = {}
        for part in v.parts:
            target = ST._part_target(cfg, len(v.parts))
            STATE["train_for_hook"] = [curve_day]
            F2 = C.part_frame(ad, v, part, coefs_one)
            if F2.empty:
                continue
            floor = (ST.count_floor(F2, final_days) * float(a["count_floor_per_node_day"])) \
                if v.kind == "count" else 0.0
            ps23 = _ORIG_PARTSET(F2, v.kind, cfg, [curve_day], [ref_day], peer=v.peer, scope=v.scope,
                                 floor_rate=floor)
            E3 = ps23.residuals(ps23.point, winsorise=False)
            models = {}
            for u in ps23.units:
                if not ps23.point[u].ok:
                    continue
                if v.kind == "cont":
                    models[u] = C.fit_cont_model(ps23, E3, u, knee, cfg, target)
                else:
                    models[u] = C.fit_count_model(ps23, E3, u, cfg, target, ps23.point[u])
            exc = C.excursion_counts(ps23, E3, knee, models)
            ref = {"excursions": exc}
            if v.kind == "cont":
                km = (lambda uu: ps23.knee_ok(uu, knee))
                sd, sd_bin = C.pooled_sd(ps23.residuals(ps23.point), ps23, km)
                ref.update(noise_sd=sd, noise_sd_bin=sd_bin)
            rgo = [C.bias_equivalent_ratio(m, cfg) for m in models.values() if np.isfinite(m.h0)]
            fa = a["fa_check"]
            mode = fa.get("ratio_go_mode", "bias_equivalent")
            r_be = float(np.nanmedian(rgo)) if rgo else float("nan")
            ref["ratio_go_bias_equivalent"] = r_be
            ref["ratio_go_line"] = float(fa["ratio_ub_max"]) if mode == "fixed" or not np.isfinite(r_be) \
                else max(float(fa["ratio_ub_max"]), r_be)
            ref["predicted_excursions"] = {u: {f"k{k}": m.rate(k * K.LN10) * exc[u]["exposure"] for k in (2, 3)}
                                           for u, m in models.items() if u in exc}
            STATE["train_for_hook"] = list(final_days)
            F23 = C.part_frame(ad, v, part, coefs_all)
            psF = _ORIG_PARTSET(F23, v.kind, cfg, list(final_days), [], peer=v.peer, scope=v.scope, floor_rate=floor)
            units = {}
            for u in psF.units:
                if u not in models:
                    continue
                units[u] = {"curve": psF.point[u].to_dict(), "model": models[u].to_dict()}
            parts[part.name] = {"kind": v.kind, "units": units, "ref": ref, "floor_rate": floor}
        am[fid] = {"variant": v.name, "knee": knee, "alternative_used": v.name != "primary",
                   "knee_used": knee is not None, "coef": coefs_all, "parts": parts, "choice_note": ch.get("note")}
    STATE["hook"] = None
    return am


# ------------------------------------------------------------------ checks (the frozen judge_field)
def judge(work, cfg, arm, arm_model, data_days, train_days, test_days, hook=None, fields=None):
    a = cfg["analysis"]
    ci = float(a["bias"]["ci"])
    reps = int(a["bootstrap_reps"])
    STATE["train_override"] = list(train_days) if list(train_days) != [2, 3] else None
    STATE["hook"] = hook
    STATE["train_for_hook"] = list(train_days)
    ad = C.ArmData(work, cfg, arm, days=data_days)
    res = {}
    for fid in (fields or ST.CUSUM_FIELDS):
        if fid not in arm_model:
            continue
        rng = ST._rng(cfg, f"verdict/{arm}/{fid}")
        res[fid] = ST.judge_field(ad, cfg, arm_model[fid], fid, list(test_days), ci, reps, rng)
    STATE["train_override"] = None
    STATE["hook"] = None
    return {"fields": res, "resources": ST.rollup(res)}


def summary_rows(label, arm, out):
    rows = []
    for fid, r in out["fields"].items():
        row = {"version": label, "arm": arm, "field": fid, "verdict": r["verdict"]}
        for pn, p in r.get("parts", {}).items():
            row["bias_or_counts"] = p.get("bias", p.get("counts", {})).get("status")
            row["noise"] = p.get("noise", {}).get("status")
            row["fa"] = p.get("fa", {}).get("status")
            row["detection"] = p.get("detection", {}).get("status")
            b = p.get("bias", {})
            row["max_abs_pooled_bias_D0"] = b.get("max_abs_pooled_D0")
            row["fa_implied_at_kill"] = p.get("fa", {}).get("implied_factor_at_kill_threshold")
            row["counts_R"] = p.get("counts", {}).get("ratio")
        rows.append(row)
    return rows
