#!/usr/bin/env python3
"""Threshold sweeps (PROTOCOL.md §5 grid, §6 curves) and SIG-phi sensitivity, by replay.

Each (detector, config, threshold) yields one point: lambda_M over healthy time and the
median episode-level T_D over fault episodes (overall and per resource). Results are
cached as CSV under <out>/sweeps/<campaign_id>/points.csv.

Gate-free detectors (timeout, phi-cassandra, phi-oob, iaso) have threshold-independent
levels, so one replay per (campaign, config) records every evaluation and the
transitions for every threshold are derived from it. phi-normal, sigphi and sigphi-rel learn
only while trusting (ALGORITHM §0), so they are replayed once per threshold.

Modes: quick (small grid, for tests), full (§5 thresholds, SIG-phi one-factor-at-a-time
around the default), factorial (full SIG-phi cross product; thousands of replays).
sigphi-rel (PROTOCOL §11 A1) gets the same sensitivity axes as sigphi plus min_peers as an
additional one-factor-at-a-time axis; in `quick` its non-threshold grid is reduced so the
test grid stays fast.

Every point also carries lambda_M over the *union* of the two spike-control windows
(`lambda_M_spike_union`), the healthy time on which the default-configuration rule of
PROTOCOL §11 A1 compares sigphi with sigphi-rel directly (`default_configuration`).

    sweeps.py --campaign <dir> --out <dir> [--quick|--mode full|factorial] [--jobs N]
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import detectors as det  # noqa: E402
import metrics as M  # noqa: E402
import replay as R  # noqa: E402

PHI_THRESHOLDS = [round(x, 1) for x in np.arange(1.0, 16.01, 0.5)]
GRID_FULL = {
    "timeout": {"timeout_s": [2, 3, 5, 8, 10, 15, 20]},
    "phi-cassandra": {"threshold": PHI_THRESHOLDS},
    "phi-normal": {"threshold": PHI_THRESHOLDS},
    "phi-oob": {"scale": [0.5, 0.75, 1.0, 1.5, 2.0]},
    "iaso": {"ratio": [round(x, 1) for x in np.arange(0.1, 0.91, 0.1)], "deadline_ms": [50, 100, 200, 500]},
    "sigphi": {"threshold": PHI_THRESHOLDS, "fusion": ["max", "wsum", "fisher"], "window": [50, 100, 200, 500],
               "tau_s": [1.0, 3.0, 10.0], "gamma": [0.0, 0.5, 1.0]},
    "sigphi-rel": {"threshold": PHI_THRESHOLDS, "fusion": ["max", "wsum", "fisher"], "window": [50, 100, 200, 500],
                   "tau_s": [1.0, 3.0, 10.0], "gamma": [0.0, 0.5, 1.0], "min_peers": [2, 3, 5]},
}
GRID_QUICK = {
    "timeout": {"timeout_s": [2, 5, 10, 20]},
    "phi-cassandra": {"threshold": [2.0, 4.0, 8.0, 12.0, 16.0]},
    "phi-normal": {"threshold": [4.0, 8.0, 12.0]},
    "phi-oob": {"scale": [0.5, 1.0, 2.0]},
    "iaso": {"ratio": [0.3, 0.5, 0.7], "deadline_ms": [100]},
    "sigphi": {"threshold": [4.0, 8.0, 12.0], "fusion": ["max", "wsum", "fisher"], "window": [50, 200, 500],
               "tau_s": [1.0, 3.0, 10.0], "gamma": [0.0, 0.5, 1.0]},
    # reduced non-threshold grid: the default curve plus the min_peers axis and one fusion variant
    "sigphi-rel": {"threshold": [4.0, 8.0, 12.0], "fusion": ["max", "fisher"], "window": [200],
                   "tau_s": [3.0], "gamma": [0.5], "min_peers": [2, 3, 5]},
}
SIGPHI_DEFAULT = dict(det.DEFAULT_PARAMS["sigphi"])
SIG_DEFAULTS = {k: dict(det.DEFAULT_PARAMS[k]) for k in M.SIG_CONFIGS}
SIG_FACTORS = {"sigphi": ("fusion", "window", "tau_s", "gamma"),
               "sigphi-rel": ("fusion", "window", "tau_s", "gamma", "min_peers")}
SWEEP_PARAM = {"timeout": "timeout_s", "phi-cassandra": "threshold", "phi-normal": "threshold",
               "phi-oob": "scale", "iaso": "ratio", "sigphi": "threshold", "sigphi-rel": "threshold"}
GATE_FREE = ("timeout", "phi-cassandra", "phi-oob", "iaso")


def _suspect(detector: str, level: np.ndarray, flag: np.ndarray, thr: float) -> np.ndarray:
    if detector == "phi-cassandra":
        return level > thr
    if detector == "phi-oob":
        return (level > thr) | flag
    return level >= thr    # timeout, iaso


def derive_transitions(evals: pd.DataFrame, detector: str, thr: float) -> pd.DataFrame:
    """Transitions for threshold `thr` from an eval series (one detector). Initial state T."""
    e = evals[(evals["kind"] == "eval") & (evals["detector"] == detector)]
    rows = []
    for (m, tg), g in e.groupby(["monitor", "target"], observed=True, sort=True):
        lv = g["level"].to_numpy(dtype=float)
        fl = g["oob_flag"].to_numpy() if "oob_flag" in g else np.zeros(len(g), dtype=bool)
        fl = np.array([bool(x) if x is not None and x == x else False for x in fl])
        s = _suspect(detector, lv, fl, thr)
        prev = np.concatenate(([False], s[:-1]))
        ch = np.flatnonzero(s != prev)
        tt = g["t"].to_numpy()
        for i in ch:
            rows.append(("transition", int(tt[i]), str(m), str(tg), detector, "T" if s[i] else "S",
                         "S" if s[i] else "T", float(lv[i]), thr, bool(s[i])))
    df = pd.DataFrame(rows, columns=["kind", "t", "monitor", "target", "detector", "from", "to", "level",
                                     "threshold", "suspect"])
    for c in ("attribution", "sig_age_ms", "oob_flag", "components"):
        df[c] = None
    return df


def _points_from_transitions(tr: pd.DataFrame, gt: list, fault_s: float, monitors: list, detector: str,
                             windows: M.Windows, healthy_hours: dict, campaign_id: str) -> dict:
    td = M.detection_times(tr, gt, fault_s, campaign_id, monitors=monitors, detectors=[detector])
    ep = M.episode_detection_times(td)
    ep = ep[ep["fault"].isin(M.FAIL_SLOW)]
    out = {"n_episodes": int(len(ep))}
    out["median_T_D"] = float(ep["T_D_median"].median()) if len(ep) else float("nan")
    out["frac_censored"] = float(ep["censored"].mean()) if len(ep) else float("nan")
    out["median_T_D_first"] = float(ep["T_D_first"].median()) if len(ep) else float("nan")
    for r in M.FAIL_SLOW:
        sub = ep[ep["fault"] == r]
        out[f"median_T_D_{r}"] = float(sub["T_D_median"].median()) if len(sub) else float("nan")
        out[f"frac_censored_{r}"] = float(sub["censored"].mean()) if len(sub) else float("nan")
    ts = tr[(tr["kind"] == "transition") & (tr["to"] == "S")]
    codes = windows.classify(ts["t"].to_numpy(), ts["target"].astype(str).to_numpy()) if len(ts) else np.zeros(0, dtype=np.int8)
    n_all = int(np.isin(codes, M.HEALTHY_CODES).sum())
    h_all = sum(healthy_hours.get(M.CAT_NAMES[c], 0.0) for c in M.HEALTHY_CODES)
    out["mistakes"] = n_all
    out["healthy_hours"] = h_all
    out["lambda_M"] = n_all / h_all if h_all > 0 else float("nan")
    for c in M.HEALTHY_CODES:
        name = M.CAT_NAMES[c]
        n_c = int((codes == c).sum())
        h_c = healthy_hours.get(name, 0.0)
        out[f"mistakes_{name}"] = n_c
        out[f"lambda_M_{name}"] = n_c / h_c if h_c > 0 else float("nan")
    # union of the two spike-control windows (default-configuration rule, PROTOCOL §11 A1)
    spike_codes = [M.SPIKE_KIND_CODE[k] for k in M.SPIKE_KINDS]
    n_u = int(np.isin(codes, spike_codes).sum())
    h_u = sum(healthy_hours.get(M.CAT_NAMES[c], 0.0) for c in spike_codes)
    out["mistakes_spike_union"] = n_u
    out["healthy_hours_spike_union"] = h_u
    out["lambda_M_spike_union"] = n_u / h_u if h_u > 0 else float("nan")
    return out


def _configs(detector: str, grid: dict, mode: str) -> list:
    """Non-threshold configs for a detector (dicts), the swept parameter excluded."""
    g = grid[detector]
    sweep = SWEEP_PARAM[detector]
    others = {k: v for k, v in g.items() if k != sweep}
    if not others:
        return [{}]
    if detector in M.SIG_CONFIGS and mode != "factorial":
        base = {k: SIG_DEFAULTS[detector][k] for k in others}
        cfgs = [dict(base)]
        for k, vals in others.items():
            for v in vals:
                c = dict(base); c[k] = v
                if c not in cfgs:
                    cfgs.append(c)
        return cfgs
    keys = list(others)
    return [dict(zip(keys, vs)) for vs in itertools.product(*[others[k] for k in keys])]


def _sweep_task(args) -> list:
    (campaign_dir, campaign_id, detector, cfg, thresholds, gt, fault_s, monitors, healthy_hours) = args
    windows = M.Windows(gt)
    rows = []
    sweep = SWEEP_PARAM[detector]
    if detector in GATE_FREE:
        params = {detector: dict(cfg)}
        params[detector][sweep] = thresholds[0]
        ev = R.replay_campaign(campaign_dir, params, [detector], emit_samples=False, emit_evals=True)
        for thr in thresholds:
            tr = derive_transitions(ev, detector, float(thr))
            pt = _points_from_transitions(tr, gt, fault_s, monitors, detector, windows, healthy_hours, campaign_id)
            rows.append(_row(campaign_id, detector, cfg, sweep, thr, pt))
    else:
        for thr in thresholds:
            params = {detector: dict(cfg)}
            params[detector][sweep] = thr
            tr = R.replay_campaign(campaign_dir, params, [detector], emit_samples=False)
            pt = _points_from_transitions(tr, gt, fault_s, monitors, detector, windows, healthy_hours, campaign_id)
            rows.append(_row(campaign_id, detector, cfg, sweep, thr, pt))
    return rows


def _row(campaign_id, detector, cfg, sweep, thr, pt) -> dict:
    r = {"campaign": campaign_id, "detector": detector, "config": json.dumps(cfg, sort_keys=True),
         "sweep_param": sweep, "threshold": float(thr)}
    for k in ("fusion", "window", "tau_s", "gamma", "min_peers", "deadline_ms"):
        r[k] = cfg.get(k)
    r.update(pt)
    return r


def healthy_hours_for(campaign_dir, gt: list, jobs: int = 1) -> dict:
    """Healthy seconds per category from one reference replay (timeout, samples only)."""
    ev = R.replay_campaign(campaign_dir, None, ["timeout"], emit_samples=True, jobs=jobs)
    hs = M.healthy_seconds(ev, M.Windows(gt))
    return {r.category: float(r.seconds) / 3600.0 for r in hs.itertuples()}


def sweep_campaign(campaign_dir, out_dir, mode: str = "full", jobs: int = 1,
                   detectors: Optional[list] = None, force: bool = False) -> pd.DataFrame:
    campaign_dir = Path(campaign_dir)
    manifest = M.load_manifest(campaign_dir)
    cid = manifest.get("campaign_id", campaign_dir.name)
    gt = M.load_ground_truth(campaign_dir)
    fault_s = float(manifest.get("params", {}).get("fault_s", 120))
    cache_dir = Path(out_dir) / "sweeps" / cid
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache = cache_dir / f"points_{mode}.csv"
    if cache.is_file() and not force:
        return pd.read_csv(cache)
    grid = GRID_QUICK if mode == "quick" else GRID_FULL
    monitors = R.campaign_monitors(campaign_dir)
    keys = detectors or list(det.DETECTOR_KEYS)
    mdirs = campaign_dir / "nodes"
    if not any((mdirs / m / "oob.jsonl").is_file() for m in monitors):
        keys = [k for k in keys if k != "phi-oob"]
    if not any((mdirs / m / "echo.jsonl").is_file() for m in monitors):
        keys = [k for k in keys if k != "iaso"]
    healthy_hours = healthy_hours_for(campaign_dir, gt, jobs=jobs)
    tasks = []
    for d in keys:
        thresholds = list(grid[d][SWEEP_PARAM[d]])
        for cfg in _configs(d, grid, mode):
            if d in GATE_FREE:
                tasks.append((str(campaign_dir), cid, d, cfg, thresholds, gt, fault_s, monitors, healthy_hours))
            else:
                for thr in thresholds:      # one task per threshold: replays are the expensive part
                    tasks.append((str(campaign_dir), cid, d, cfg, [thr], gt, fault_s, monitors, healthy_hours))
    if jobs > 1 and len(tasks) > 1:
        import multiprocessing as mp
        ctx = mp.get_context("fork") if hasattr(os, "fork") else mp.get_context()
        with ctx.Pool(min(jobs, len(tasks))) as pool:
            results = pool.map(_sweep_task, tasks, chunksize=1)
    else:
        results = [_sweep_task(t) for t in tasks]
    rows = [r for rs in results for r in rs]
    df = pd.DataFrame(rows)
    if len(df):
        df = df.sort_values(["detector", "config", "threshold"], kind="stable").reset_index(drop=True)
    df.to_csv(cache, index=False)
    return df


def is_default_sig(row, key: str = "sigphi") -> bool:
    """True if the sweep row uses the default non-threshold parameters of SIG-φ configuration `key`."""
    d = SIG_DEFAULTS[key]
    for f in SIG_FACTORS[key]:
        v = row.get(f)
        if f == "fusion":
            if v != d[f]:
                return False
        elif v is None or (isinstance(v, float) and np.isnan(v)) or float(v) != float(d[f]):
            return False
    return True


def is_default_sigphi(row) -> bool:
    return is_default_sig(row, "sigphi")


def main_curves(points: pd.DataFrame) -> pd.DataFrame:
    """The per-detector curve at default non-swept parameters (all campaigns pooled by mean
    of lambda_M and median T_D over campaigns per threshold). Both SIG-φ configurations are
    separate detectors here."""
    if points.empty:
        return points
    sel = []
    for _, r in points.iterrows():
        d = r["detector"]
        if d in M.SIG_CONFIGS:
            sel.append(is_default_sig(r, d))
        elif d == "iaso":
            sel.append(r.get("deadline_ms") in (100, 100.0, None) or pd.isna(r.get("deadline_ms")))
        else:
            sel.append(True)
    p = points[np.array(sel, dtype=bool)]
    extra = {}
    if "lambda_M_spike_union" in p.columns:
        extra["lambda_M_spike_union"] = ("lambda_M_spike_union", "mean")
    agg = p.groupby(["detector", "threshold"], sort=True).agg(
        lambda_M=("lambda_M", "mean"), median_T_D=("median_T_D", "median"),
        frac_censored=("frac_censored", "mean"),
        **{f"median_T_D_{r}": (f"median_T_D_{r}", "median") for r in M.FAIL_SLOW},
        **extra, n_campaigns=("campaign", "nunique")).reset_index()
    return agg


def _envelope(curves: pd.DataFrame, key: str, lam_col: str, col: str):
    """Lower envelope (x sorted, y = min T_D per lambda) of one detector's curve, or None."""
    c = curves[curves["detector"] == key].dropna(subset=[lam_col, col])
    if len(c) < 2:
        return None
    env = c.groupby(lam_col)[col].min().sort_index()
    return env.index.to_numpy(float), env.to_numpy(float)


def curve_dominates(curves: pd.DataFrame, a: str = "sigphi", b: str = "phi-cassandra",
                    lam_max: float = 2.0, col: str = "median_T_D", lam_col: str = "lambda_M") -> Optional[bool]:
    """True if detector a's (lambda_M, T_D) curve lies at or below b's over lambda_M in [0, lam_max]:
    for each point of b in range, a's T_D linearly interpolated at the same lambda_M is <= b's
    (the lower envelope of a's points is used where a has several thresholds at one lambda_M)."""
    env = _envelope(curves, a, lam_col, col)
    cb = curves[curves["detector"] == b].dropna(subset=[lam_col, col])
    if env is None or len(cb) < 1:
        return None
    xa, ya = env
    ok_any = False
    for _, r in cb.iterrows():
        lam = float(r[lam_col])
        if lam > lam_max or lam < xa.min() or lam > xa.max():
            continue
        ok_any = True
        if float(np.interp(lam, xa, ya)) > float(r[col]) + 1e-9:
            return False
    return True if ok_any else None


DEFAULT_RULE_GRID = np.concatenate(([0.0], np.logspace(np.log10(0.01), np.log10(2.0), 20)))


def default_configuration(curves: pd.DataFrame, lam_max: float = 2.0, col: str = "median_T_D",
                          lam_col: str = "lambda_M_spike_union", grid=None) -> dict:
    """PROTOCOL §11 A1 default-configuration rule, comparing the two SIG-φ configurations directly
    (no baseline involved): each configuration's threshold-sweep curve of median fail-slow T_D
    against lambda_M measured over the union of the two spike-control windows (`lam_col`) is reduced
    to its lower envelope and interpolated on a common lambda_M grid over [0, lam_max] — the grid
    contains lambda_M = 0 exactly (best T_D with no spike mistakes) plus 20 log-spaced points up to
    lam_max. sigphi-rel becomes the default iff its interpolated T_D is strictly lower at every grid
    point where both envelopes are defined (at least one such point required); ties, no overlap and
    non-evaluable cases resolve to sigphi. Returns {"default", "ablation", "n_points", "n_rel_lower",
    "n_sig_lower", "n_ties", "evaluable", "lam_col", "grid"}."""
    if grid is None:
        grid = DEFAULT_RULE_GRID if lam_max == 2.0 else np.concatenate(([0.0], np.logspace(-2, np.log10(lam_max), 20)))
    grid = [float(g) for g in grid]
    out = {"default": "sigphi", "ablation": "sigphi-rel", "n_points": 0, "n_rel_lower": 0, "n_sig_lower": 0,
           "n_ties": 0, "evaluable": False, "lam_col": lam_col, "grid": grid, "points": []}
    if curves is None or len(curves) == 0 or lam_col not in curves.columns:
        return out
    ea = _envelope(curves, "sigphi", lam_col, col)
    eb = _envelope(curves, "sigphi-rel", lam_col, col)
    if ea is None or eb is None:
        return out
    (xa, ya), (xb, yb) = ea, eb
    lo, hi = max(xa.min(), xb.min()), min(xa.max(), xb.max())
    for lam in grid:
        if lam > lam_max or lam < lo or lam > hi:
            continue
        ta, tb = float(np.interp(lam, xa, ya)), float(np.interp(lam, xb, yb))
        out["n_points"] += 1
        out["points"].append({"lambda_M": lam, "T_D_sigphi": ta, "T_D_sigphi_rel": tb})
        if tb < ta - 1e-9:
            out["n_rel_lower"] += 1
        elif ta < tb - 1e-9:
            out["n_sig_lower"] += 1
        else:
            out["n_ties"] += 1
    out["evaluable"] = out["n_points"] > 0
    if out["evaluable"] and out["n_rel_lower"] == out["n_points"]:
        out["default"], out["ablation"] = "sigphi-rel", "sigphi"
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--campaign", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", choices=["quick", "full", "factorial"], default="full")
    ap.add_argument("--quick", action="store_true", help="same as --mode quick")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--detectors", nargs="*", default=None)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    mode = "quick" if args.quick else args.mode
    df = sweep_campaign(args.campaign, args.out, mode, args.jobs, args.detectors, args.force)
    print(f"{len(df)} sweep points -> {Path(args.out) / 'sweeps'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
