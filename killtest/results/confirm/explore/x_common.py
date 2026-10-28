"""EXPLORE-07..09 (exploratory, labelled; decides nothing): shared helpers. Imports the frozen code (ktlib) unchanged.

Paths: the registered work folder results/confirm/work and the stall-masked results/confirm/work-stall, config
config/confirm.yaml. Builds the two deployed paths the frozen stages use:
  test path  judge_field's (stages.py:717-734): frozen curves on the final training + test days, residuals not
             winsorised (CUSUM) and winsorised (bias, noise)
  ref path   _freeze_field's (stages.py:592-597): the curve days' curve, reference-day residuals
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
import resource
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))   # killtest/
os.chdir(ROOT)
sys.path.insert(0, ROOT)

import numpy as np  # noqa: E402

from ktlib.analysis import checks as C  # noqa: E402
from ktlib.analysis import cusum as K  # noqa: E402
from ktlib.analysis import oc as OC  # noqa: E402
from ktlib.analysis import stages as ST  # noqa: E402
from ktlib.analysis.curves import Curve  # noqa: E402
from ktlib.config import days as day_roles, delta0, load as load_config, target_arl  # noqa: E402

CONFIG = "config/confirm.yaml"
WORKS = {"registered": "results/confirm/work", "stall_masked": "results/confirm/work-stall"}
TEST_DAYS = [7, 8, 9, 10]
ARM = "dedicated"
OUT = "results/confirm/explore/tables"
LABEL = "EXPLORATORY, labelled; decides nothing"

cfg = load_config(CONFIG)
A = cfg["analysis"]
DR = day_roles(cfg)
CD, RD, FD = list(DR["curve"]), DR["reference"], list(DR["final_training"])
D0 = delta0(cfg)
CI = float(A["bias"]["ci"])
REPS = int(A["bootstrap_reps"])
PCT = list(A["load_bins_pct"])


def env_check():
    th = {k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}
    lim = resource.getrlimit(resource.RLIMIT_AS)[0]
    print(f"env {th} RLIMIT_AS {lim} python {sys.executable}", flush=True)
    if any(v != "1" for v in th.values()):
        raise SystemExit("BLAS threads must be 1")


def bound_count_cache():
    """The bounded memo cache (EXPLORE-05): count tables in an LRU of 64 instead of 4,096."""
    from functools import lru_cache
    K._count_table_cached = lru_cache(maxsize=64)(K._count_table)


def peak_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def log(msg):
    print(f"[{time.strftime('%H:%M:%S', time.gmtime())}] {msg} (peak {peak_mb():.0f} MB)", flush=True)


def jdump(obj, path):
    def d(o):
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return None if not np.isfinite(o) else float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, float) and not math.isfinite(o):
            return None
        return str(o)
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, default=d)


def read_json(p):
    return json.load(open(p))


def model_of(work):
    return ST.load_model(work)


def arm_data(work, days):
    return C.ArmData(work, cfg, ARM, days=sorted(days))


def test_path(ad, fm, fid):
    """judge_field's path for the field's single part."""
    v = ST._variant(fid, fm["variant"])
    part = v.parts[0]
    pm = fm["parts"][part.name]
    F = C.part_frame(ad, v, part, fm.get("coef"))
    ps = C.PartSet(F, v.kind, cfg, FD, TEST_DAYS, peer=v.peer, scope=v.scope, floor_rate=pm.get("floor_rate", 0.0))
    for u, d in pm["units"].items():
        if u in ps.units:
            ps.point[u] = Curve.from_dict(d["curve"])
    E = ps.residuals(ps.point, winsorise=False)
    Ew = ps.residuals(ps.point) if v.kind == "cont" else E
    models = {u: K.model_from_dict(d["model"]) for u, d in pm["units"].items()}
    return v, part, pm, ps, E, Ew, models


def ref_path(ad_ref, fm, fid):
    """_freeze_field's reference-day path (curve days' curve, reference-day residuals), frozen models."""
    v = ST._variant(fid, fm["variant"])
    part = v.parts[0]
    pm = fm["parts"][part.name]
    coefs = ST._costmodel_coefs(ad_ref, cfg, CD) if v.needs_fit else None
    F = C.part_frame(ad_ref, v, part, coefs)
    ps = C.PartSet(F, v.kind, cfg, CD, [RD], peer=v.peer, scope=v.scope, floor_rate=pm.get("floor_rate", 0.0))
    E = ps.residuals(ps.point, winsorise=False)
    Ew = ps.residuals(ps.point) if v.kind == "cont" else E
    models = {u: K.model_from_dict(d["model"]) for u, d in pm["units"].items()}
    return ps, E, Ew, models


# ------------------------------------------------------------------ restricted pieces (method A, EXPLORE-08)
def keep_rows(ps, u, max_bin=None, drop_units=()):
    U = ps.units[u]
    if u in drop_units:
        return np.zeros(len(U.g), bool)
    k = U.bin >= 0
    if max_bin is not None:
        k &= U.bin <= int(max_bin)
    return k


def restrict_kb(kbk, units, max_bin=None, drop_units=()):
    """A boot_bias result with bins above max_bin taken out of the claim and dropped units' rows removed."""
    keep = [i for i, u in enumerate(units) if u not in drop_units]
    out = dict(kbk)
    out["point"] = np.asarray(kbk["point"])[keep]
    out["count"] = np.asarray(kbk["count"], float)[keep].copy()
    out["reps"] = np.asarray(kbk["reps"])[:, keep]
    cov = np.asarray(kbk["coverage_bin"], float).copy()
    if max_bin is not None:
        cov[int(max_bin) + 1:] = np.nan
        out["count"][:, int(max_bin) + 1:] = 0.0
    out["coverage_bin"] = cov
    return out, [units[i] for i in keep]


def excursions_restricted(ps, E, knee, models, max_bin=None, drop_units=(), ks=(2, 3)):
    """Excursions on the full deployed path, counted where their first row (phi reaches k) is kept; exposure =
    finite increments in kept rows. Unrestricted, this equals checks.excursion_counts."""
    out, starts = {}, {}
    for u in ps.units:
        m = models.get(u)
        if m is None or u in drop_units:
            continue
        keep = keep_rows(ps, u, max_bin)
        ell = C.unit_series(ps, E, u, knee, m)
        phi = K.cusum_path(ell) / K.LN10
        rec = {"exposure": int((np.isfinite(ell) & keep).sum())}
        for k in ks:
            ix = K.excursions(phi, k)
            rec[f"k{k}"] = int(keep[ix].sum()) if len(ix) else 0
        if np.isfinite(m.h):
            ix = K.excursions(phi, m.h / K.LN10)
            rec["frozen_alarms"] = int(keep[ix].sum()) if len(ix) else 0
            starts[u] = ix[keep[ix]] if len(ix) else ix
        else:
            rec["frozen_alarms"] = None
        out[u] = rec
    return out, starts


def implied_restricted(ps, E, knee, models, target, h_factor=1.0, max_bin=None, drop_units=()):
    """checks.implied_factor with the per-bin innovation means and SDs taken from kept rows only and the model's bin
    weights restricted to kept bins (renormalised). Unrestricted, this equals checks.implied_factor."""
    rates, wts, per = [], [], {}
    for u, U in ps.units.items():
        m = models.get(u)
        if m is None or not np.isfinite(m.h) or u in drop_units:
            continue
        h = m.h * h_factor
        ok = np.isfinite(E[u]) & ps.knee_ok(u, knee) & (U.bin >= 0)
        zz = K.std_innovations(E[u], U.bin, ok, U.g, m, ps.n_bins)
        fin = np.isfinite(zz) & keep_rows(ps, u, max_bin)
        mus, taus = {}, {}
        for b in np.unique(U.bin[fin]):
            x = np.clip(zz[fin & (U.bin == b)], -10.0, 10.0)
            if len(x) >= 10:
                mus[int(b)] = float(np.mean(x))
                taus[int(b)] = float(np.std(x))
        _, df_t, _ = K.fit_scale_df(np.where(fin, zz, np.nan), np.where(fin, 0, -1), min_n=50)
        df_use = df_t if np.isfinite(df_t) else m.df
        mm = m
        if max_bin is not None:
            w = {b: x for b, x in m.weights.items() if 0 <= b <= int(max_bin)}
            s = sum(w.values())
            if s <= 0:
                continue
            mm = dataclasses.replace(m, weights={b: x / s for b, x in w.items()})
        r = mm.rate(h, mus=mus, taus={b: max(t, 1e-3) for b, t in taus.items()}, df=df_use)
        per[u] = r * target
        n = int(fin.sum())
        if n == 0:
            continue
        rates.append(r)
        wts.append(max(n, 1))
    pooled = float(np.average(rates, weights=wts)) * target if rates else float("nan")
    return {"factor": pooled, "per_unit": per}


def detection_restricted(ps, E, knee, models, rng, max_bin=None, drop_units=(), losses=None):
    """checks.detection, with an onset qualifying only if its W intervals are contiguous and all kept."""
    det = A["detection"]
    losses = list(losses or det["losses"])
    W = int(det["window_s"]) // int(cfg["interval_s"])
    n_on = int(det["onsets_per_node"])
    res = {}
    for s in losses:
        dlt = math.log(1.0 / (1.0 - s))
        tds, n_cand = [], {}
        for u, U in ps.units.items():
            m = models.get(u)
            if m is None or not np.isfinite(m.h) or ps.kind != "cont" or u in drop_units:
                continue
            ok = np.isfinite(E[u]) & ps.knee_ok(u, knee) & (U.bin >= 0)
            ell = K.cont_increments(E[u], U.bin, ok, U.g, m, ps.n_bins)
            path = K.cusum_path(ell)
            n = len(U.g)
            if n < W + 2:
                continue
            cand = np.arange(1, n - W)
            contig = (U.g[cand + W - 1] - U.g[cand]) == (W - 1)
            cand = cand[contig & ok[cand]]
            if max_bin is not None and len(cand):
                bad = np.concatenate([[0], np.cumsum(~keep_rows(ps, u, max_bin))])
                cand = cand[(bad[cand + W] - bad[cand]) == 0]
            n_cand[u] = int(len(cand))
            if len(cand) == 0:
                continue
            st = rng.choice(cand, size=min(n_on, len(cand)), replace=False)
            rows = []
            for s0 in st:
                sl = slice(s0 - 1, s0 + W)
                e_w = E[u][sl].copy()
                e_w[1:] = e_w[1:] + dlt
                rows.append(K.cont_increments(e_w, U.bin[sl], ok[sl], U.g[sl], m, ps.n_bins)[1:])
            hit = K.run_windows(None, st, path[st - 1], W, m.h, shift_ell=np.stack(rows))
            tds += [((hh + 1) * 10.0 if hh >= 0 else np.inf) for hh in hit]
        tds = np.asarray(tds, float)
        q = (lambda qq: float(np.quantile(tds, qq, method="inverted_cdf")) if len(tds) else float("nan"))
        res[s] = {"n": int(len(tds)), "median_s": q(0.5), "censored": float(np.mean(~np.isfinite(tds)))
                  if len(tds) else float("nan"), "q25_s": q(0.25), "q75_s": q(0.75), "candidates_per_unit": n_cand}
    return res


def bias_summary(jb, units):
    pt = np.asarray(jb["node_point"], float) / D0
    claim = np.asarray(jb["claim_bins"], bool)
    return {"status": jb["status"], "max_abs_pooled_D0": jb["max_abs_pooled_D0"],
            "max_abs_node_D0": jb["max_abs_node_D0"], "go_pooled_or_A5": jb["go_pooled"], "node_ok": jb["node_ok"],
            "killed_cells": [(units[i], PCT[j]) for i, j in jb["killed_cells"]],
            "claim_bins_pct": [PCT[j] for j in range(len(claim)) if claim[j]],
            "node_point_D0": {units[i]: {PCT[j]: (None if not np.isfinite(pt[i, j]) else round(float(pt[i, j]), 4))
                                         for j in range(pt.shape[1]) if claim[j]} for i in range(pt.shape[0])},
            "node_lo_D0": {units[i]: {PCT[j]: _r(np.asarray(jb["node_lo"], float)[i, j] / D0)
                                      for j in range(pt.shape[1]) if claim[j]} for i in range(pt.shape[0])},
            "node_hi_D0": {units[i]: {PCT[j]: _r(np.asarray(jb["node_hi"], float)[i, j] / D0)
                                      for j in range(pt.shape[1]) if claim[j]} for i in range(pt.shape[0])},
            "pooled_D0": {PCT[j]: _r(jb["pooled"][j] / D0) for j in range(len(claim)) if claim[j]},
            "coverage": jb["coverage"]}


def _r(x, n=4):
    try:
        return None if x is None or not np.isfinite(x) else round(float(x), n)
    except TypeError:
        return None


def fa_summary(jf):
    keys = ("status", "k2_test", "k2_ref", "exposure_test", "exposure_ref", "ratio_k2", "ratio_k2_ub", "ratio_go_line",
            "k3_test", "k3_ref", "implied_factor", "implied_factor_at_kill_threshold", "go_ratio", "go_implied",
            "ratio_note")
    return {k: jf.get(k) for k in keys}


def det_summary(jd):
    d = jd.get("detail") or {}
    return {"status": jd["status"], "median_s": jd.get("median_s"),
            "detail": {str(k): {kk: vv for kk, vv in v.items()} for k, v in d.items()}}


def support(bias_st, noise_st, fa_st, det):
    """The author's support rule: bias go, noise go, false alarms go, median T_D of the 25% loss <= 600 s."""
    m25 = (det.get(0.25) or det.get("0.25") or {}) if isinstance(det, dict) else {}
    td_ok = bool(m25.get("n", 0) > 0 and m25.get("median_s") is not None and np.isfinite(m25["median_s"])
                 and m25["median_s"] <= float(A["detection"]["go_median_s"]))
    parts = {"bias": bias_st == C.GO, "noise": noise_st == C.GO, "fa": fa_st == C.GO, "detection_25_le_600": td_ok}
    return {"met": all(parts.values()), **parts}
