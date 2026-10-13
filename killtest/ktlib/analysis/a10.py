"""Reports beside the confirmatory verdict (amendment A10, section 8, "Also reported"). Descriptive: nothing here
changes a verdict, a threshold or a model. Run after `kt verdict` (and `kt faults` for the episode reports) with
`kt reports`; the result is stages/reports.json.

  exploratory_cpu   EXPLORATORY, labelled: F3-rel's checks with only the load bins up to 50% entering them, and that
                    restricted bias check's power from the power stage's inputs
  knee_variants     the knee variants of F3-rel and F7-rel, s* chosen on the reference day by the plan's rule at the
                    freeze (frozen/knee_model.json), judged on the test days
  burn_in           the burn-in days' residuals against the frozen (final) curves, per node and load bin, in Δ0
  hourly_corr       the hourly cross-node correlation of F3's (non-peer) residuals against the frozen curves
  contention        per disk-contention episode: I/O rate and ms per I/O of the root disk and loop0, baseline and
                    fault minutes 2-5, from the raw per-second diskstats (the vda - loop0 split)
  disk_use          per-node data-disk use with merge (compaction) times, when the day captures exist
  gate_flags        every fault-day episode started flagged (gate_flagged: 15-minute timeout; gate_crashed: three
                    consecutive gate crashes) with its gate-crash count from the faults log's gate_crash records,
                    plus the crash count of episodes that started unflagged
"""
from __future__ import annotations

import datetime as dt
import glob
import gzip
import json
import os
import time

import numpy as np
import pandas as pd

from ..config import days as day_roles, delta0, judged_fields, optional
from . import checks as C
from .curves import Curve
from .stages import (_episode_windows, _rng, _variant, design_pass_prob, judge_field, load_model, read_json,
                     stage_path, write_stage)

LABEL_EXPLORATORY = "EXPLORATORY (A10 section 8): decides nothing in this test"


def _reports_cfg(cfg: dict) -> dict:
    r = optional(cfg, ("analysis", "reports"))
    if not r:
        raise SystemExit("kt reports needs analysis.reports in the configuration")
    return r


def max_bin_for(cfg: dict, max_load_pct: float) -> int:
    """The last load bin whose load is at most max_load_pct."""
    pct = cfg["analysis"]["load_bins_pct"]
    ok = [i for i, p in enumerate(pct) if p <= max_load_pct]
    if not ok:
        raise SystemExit(f"no load bin at or below {max_load_pct}%")
    return max(ok)


# ------------------------------------------------------------------ exploratory CPU below 50% load
def exploratory_cpu(work: str, cfg: dict, test_days, reps: int, ci: float) -> dict:
    rc = _reports_cfg(cfg).get("exploratory_cpu") or {}
    max_pct = float(rc.get("max_load_pct", 50))
    fields = list(rc.get("fields", ["F3"]))
    mb = max_bin_for(cfg, max_pct)
    model = load_model(work)
    pw_p = stage_path(work, "power")
    pw = read_json(pw_p) if os.path.exists(pw_p) else None
    dr = day_roles(cfg)
    out = {"label": LABEL_EXPLORATORY, "max_load_pct": max_pct, "max_bin": mb, "arms": {}}
    for arm in model["arms"]:
        ad = C.ArmData(work, cfg, arm, days=sorted(set(dr["final_training"]) | set(test_days)))
        out["arms"][arm] = {}
        for fid in fields:
            fm = model["arms"][arm].get(fid)
            if not fm or fm["variant"] is None:
                continue
            r = judge_field(ad, cfg, fm, fid, list(test_days), ci, reps, _rng(cfg, f"explore_cpu/{arm}/{fid}"),
                            max_bin=mb)
            e = {"verdict": r["verdict"], "reasons": r["reasons"],
                 "checks": {pn: {k: (p.get(k) or {}).get("status") for k in ("bias", "noise", "fa", "detection")}
                            for pn, p in r["parts"].items()},
                 "bias_max_abs_pooled_D0": {pn: (p.get("bias") or {}).get("max_abs_pooled_D0")
                                            for pn, p in r["parts"].items()}}
            if pw and pw.get("mode") == "reference":
                for pn in r["parts"]:
                    x = pw["fields"].get(f"{arm}/{pn}")
                    if not x:
                        continue
                    sd = {int(k): v for k, v in x["sd_bin"].items()}
                    sig = [sd.get(b, np.nan) if b <= mb else np.nan for b in range(len(x["rows_per_bin"]))]
                    e.setdefault("power", {})[pn] = design_pass_prob(
                        cfg, sig, x["rho"], x["rows_per_bin"], x["r_nodes"], x["units"],
                        x["rule"].startswith("node_interval"), pw["train_days"], pw["test_days"])
            out["arms"][arm][fid] = e
    return out


# ------------------------------------------------------------------ knee variants
def knee_variants(work: str, cfg: dict, test_days, reps: int, ci: float) -> dict:
    kp = os.path.join(work, "frozen", "knee_model.json")
    if not os.path.exists(kp):
        return {"note": "no frozen knee variants (analysis.reports.knee_fields unset at the freeze)"}
    km = read_json(kp)
    dr = day_roles(cfg)
    out = {"label": "reported only (A10 section 8); s* chosen on the reference day by the plan's rule",
           "candidates": km["candidates"], "arms": {}}
    for arm, fs in km["arms"].items():
        ad = C.ArmData(work, cfg, arm, days=sorted(set(dr["final_training"]) | set(test_days)))
        out["arms"][arm] = {}
        for fid, e in fs.items():
            row = {"variant": e["variant"], "s_star": e["s_star"], "passed_on_reference_day": e.get("passed")}
            if e.get("model"):
                r = judge_field(ad, cfg, e["model"], fid, list(test_days), ci, reps, _rng(cfg, f"knee_v/{arm}/{fid}"))
                row.update(verdict=r["verdict"], reasons=r["reasons"],
                           checks={pn: {k: (p.get(k) or {}).get("status") for k in ("bias", "noise", "fa",
                                                                                     "detection")}
                                   for pn, p in r["parts"].items()})
            else:
                row["note"] = e.get("note")
            out["arms"][arm][fid] = row
    return out


# ------------------------------------------------------------------ residuals against the frozen curves
def _frozen_partset(ad, cfg, fm, fid, part, train_days, test_days, peer):
    v = _variant(fid, fm["variant"])
    pm = fm["parts"].get(part.name)
    F = C.part_frame(ad, v, part, fm.get("coef"))
    if F.empty or not pm or not F["day"].isin(test_days).any():
        return None
    ps = C.PartSet(F, "cont", cfg, train_days, test_days, peer=peer, scope=v.scope)
    for u in list(ps.units):
        if u in pm["units"]:
            ps.point[u] = Curve.from_dict(pm["units"][u]["curve"])
    return ps


def burn_in(work: str, cfg: dict) -> dict:
    dr = day_roles(cfg)
    if not dr["burn_in"]:
        return {"note": "no burn-in days (days.burn_in)"}
    D0 = delta0(cfg)
    model = load_model(work)
    out = {"days": dr["burn_in"], "unit": "mean residual per load bin against the frozen curves, in Δ0", "arms": {}}
    for arm in model["arms"]:
        ad = C.ArmData(work, cfg, arm, days=sorted(set(dr["final_training"]) | set(dr["burn_in"])))
        out["arms"][arm] = {}
        for fid in judged_fields(cfg):
            fm = model["arms"][arm].get(fid)
            if not fm or fm["variant"] is None:
                continue
            v = _variant(fid, fm["variant"])
            if v.kind != "cont":
                continue
            for part in v.parts:
                ps = _frozen_partset(ad, cfg, fm, fid, part, dr["final_training"], dr["burn_in"], v.peer)
                if ps is None:
                    continue
                E = ps.residuals(ps.point)
                per = {}
                pooled = {}
                for u, U in ps.units.items():
                    e = E[u]
                    ok = np.isfinite(e) & (U.bin >= 0) & U.usable
                    per[u] = {}
                    for b in np.unique(U.bin[ok]):
                        m = ok & (U.bin == b)
                        per[u][int(b)] = {"mean_D0": float(e[m].mean() / D0), "n": int(m.sum())}
                        pooled.setdefault(int(b), []).append(e[m])
                out["arms"][arm][part.name] = {
                    "variant": v.name, "per_unit": per,
                    "pooled": {b: {"mean_D0": float(np.concatenate(x).mean() / D0), "n": int(sum(len(y) for y in x))}
                               for b, x in sorted(pooled.items())}}
    return out


def hourly_corr(work: str, cfg: dict, test_days, field: str = "F3", min_common: int = 30) -> dict:
    """Mean pairwise Pearson correlation between nodes of the field's non-peer residuals (frozen curves), per hour
    with at least min_common common intervals for a pair."""
    dr = day_roles(cfg)
    model = load_model(work)
    days = sorted(set(dr["final_training"]) | set(test_days))
    out = {"field": field, "residuals": "non-peer, winsorised, against the frozen curves", "days": days, "arms": {}}
    for arm in model["arms"]:
        fm = model["arms"][arm].get(field)
        if not fm or fm["variant"] is None:
            continue
        v = _variant(field, fm["variant"])
        ad = C.ArmData(work, cfg, arm, days=days)
        ps = _frozen_partset(ad, cfg, fm, field, v.parts[0], dr["final_training"], days, False)
        if ps is None:
            continue
        E = ps.residuals(ps.point)
        S = pd.DataFrame({u: pd.Series(E[u], index=U.g.astype(np.int64)) for u, U in ps.units.items()})
        S["hour"] = (S.index.to_numpy() * int(cfg["interval_s"])) // 3600
        rows = []
        units = [u for u in ps.units]
        for h, G in S.groupby("hour"):
            rs = []
            for i in range(len(units)):
                for j in range(i + 1, len(units)):
                    x, y = G[units[i]], G[units[j]]
                    m = x.notna() & y.notna()
                    if m.sum() >= min_common and x[m].std() > 0 and y[m].std() > 0:
                        rs.append(float(np.corrcoef(x[m], y[m])[0, 1]))
            rows.append({"hour_utc": int(h) * 3600, "pairs": len(rs),
                         "mean_r": float(np.mean(rs)) if rs else None})
        out["arms"][arm] = rows
    return out


# ------------------------------------------------------------------ disk contention: root disk vs loop0
def _raw_series(raw_dir: str, node: str, t0: float, t1: float, devs) -> tuple[np.ndarray, np.ndarray]:
    ts, rows = [], []
    for p in sorted(glob.glob(os.path.join(raw_dir, node, f"{node}-*.jsonl.gz"))):
        try:
            h = dt.datetime.strptime(os.path.basename(p)[len(node) + 1:-9], "%Y%m%dT%H%M%S").replace(
                tzinfo=dt.timezone.utc).timestamp()
        except ValueError:
            continue
        if h + 3600 < t0 - 60 or h > t1 + 60:
            continue
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for line in f:
                if '"disk"' not in line:
                    continue
                r = json.loads(line)
                t, d = r.get("t"), r.get("disk") or {}
                if t is None or not all(k in d for k in devs):
                    continue
                ts.append(float(t))
                # diskstats after the name: 0 reads, 3 rms, 4 writes, 7 wms
                rows.append([x for k in devs for x in (d[k][0] + d[k][4], d[k][3] + d[k][7])])
    if not ts:
        return np.zeros(0), np.zeros((0, 2 * len(devs)))
    o = np.argsort(ts)
    return np.asarray(ts)[o], np.asarray(rows, float)[o]


def _rates(t, V, w, devs):
    i0 = np.searchsorted(t, w[0], side="right") - 1
    i1 = np.searchsorted(t, w[1], side="right") - 1
    if i0 < 0 or i1 <= i0:
        return None
    span = t[i1] - t[i0]
    D = V[i1] - V[i0]
    out = {"span_s": float(span)}
    for j, k in enumerate(devs):
        ios, ms = D[2 * j], D[2 * j + 1]
        out[f"{k}_iops"] = float(ios / span)
        out[f"{k}_ms_per_io"] = float(ms / ios) if ios > 0 else None
    return out


def contention(cfg: dict, raw_dir: str, faults_file: str, day: int) -> dict:
    devs = list((_reports_cfg(cfg).get("contention") or {}).get("devices", ["vda", "loop0"]))
    eps = [json.loads(x) for x in open(faults_file, encoding="utf-8") if x.strip()]
    eps = [e for e in eps if e.get("event") == "episode" and e.get("fault") == "disk"
           and int(e.get("day", day)) == int(day) and e.get("fault_start") and e.get("fault_end")]
    rows = []
    for e in sorted(eps, key=lambda x: (x.get("arm", ""), x["n"])):
        w = _episode_windows(e, cfg)
        t, V = _raw_series(raw_dir, e["node"], w["base"][0], w["fault"][1], devs)
        b, f = _rates(t, V, w["base"], devs), _rates(t, V, w["fault"], devs)
        r = {"arm": e.get("arm"), "n": e["n"], "level_pct": e["level_pct"], "node": e["node"], "base": b, "fault": f}
        if b and f:
            r["rise_iops"] = {k: f[f"{k}_iops"] - b[f"{k}_iops"] for k in devs}
            r["split_iops"] = r["rise_iops"][devs[0]] - r["rise_iops"][devs[1]]
        rows.append(r)
    return {"devices": devs, "windows": "baseline and fault minutes 2-5 (stages._episode_windows)", "episodes": rows}


# ------------------------------------------------------------------ gate flags and gate crashes
def gate_flags(faults_file: str, day: int) -> dict:
    """Per flagged episode (gate_flagged or gate_crashed), the number of gate crashes logged for it. The crash
    counter of the gate rule resets on "phi not below 1" (A10 Clarification 2), so a gate_flagged episode can carry
    crashes; every crash is a gate_crash record (day, arm, n) in the faults log, counted here."""
    recs = [json.loads(x) for x in open(faults_file, encoding="utf-8") if x.strip()]
    recs = [r for r in recs if r.get("day") is not None and int(r["day"]) == int(day)]
    crashes: dict = {}
    for r in recs:
        if r.get("event") == "gate_crash":
            k = (r.get("arm"), r.get("n"))
            crashes[k] = crashes.get(k, 0) + 1
    eps = sorted((r for r in recs if r.get("event") == "episode"), key=lambda r: (r.get("arm", ""), r["n"]))
    flagged = [{"arm": r.get("arm"), "n": r["n"], "fault": r["fault"], "level_pct": r["level_pct"], "node": r["node"],
                "flag": "gate_crashed" if r.get("gate_crashed") else "gate_flagged",
                "gate_wait_s": r.get("gate_wait_s"), "gate_crashes": crashes.get((r.get("arm"), r["n"]), 0)}
               for r in eps if r.get("gate_flagged") or r.get("gate_crashed")]
    keys = {(f["arm"], f["n"]) for f in flagged}
    return {"episodes": len(eps), "flagged": flagged,
            "crashes_total": sum(crashes.values()),
            "crashes_unflagged": sum(v for k, v in crashes.items() if k not in keys)}


# ------------------------------------------------------------------ data-disk use and merges
def _raw_disk_use(raw_dir: str, nodes, every_s: int = 600) -> list[dict]:
    """The collector's data file-system use ("dsk" records), one sample per every_s per node."""
    out = []
    for n in nodes:
        last = -1e18
        for p in sorted(glob.glob(os.path.join(raw_dir, n, f"{n}-*.jsonl.gz"))):
            with gzip.open(p, "rt", encoding="utf-8") as f:
                for line in f:
                    if '"dsk"' not in line:
                        continue
                    r = json.loads(line)
                    t, d = r.get("t"), r.get("dsk") or {}
                    if t is None or t - last < every_s:
                        continue
                    last = t
                    out.append({"node": n, "t": float(t), "used_frac": d.get("used_frac"),
                                "free_bytes": d.get("free_bytes"),
                                "root_used_frac": (d.get("root") or {}).get("used_frac")})
    return out


def disk_use(cfg: dict, capture_dir: str | None, raw_dir: str | None = None) -> dict:
    """A10 section 3: per-node data-disk use (the collector's "dsk" records, sampled every 10 minutes) with merge
    times (system.compaction_history captured daily by `kt-sync --captures` with cqlsh: compacted_at, bytes in/out)."""
    nodes = [n for spec in cfg["arms"].values() for n in spec["nodes"]]
    use = _raw_disk_use(raw_dir, nodes) if raw_dir and os.path.isdir(raw_dir) else []
    merges = []
    if capture_dir and os.path.isdir(capture_dir):
        seen = set()
        for p in sorted(glob.glob(os.path.join(capture_dir, "compaction_history-*.csv"))):
            node = os.path.basename(p).split("-")[1]
            try:
                D = pd.read_csv(p)
            except (ValueError, OSError, pd.errors.EmptyDataError):
                continue
            for r in D.to_dict("records"):
                if (node, r.get("id")) in seen:          # daily captures overlap: each merge once
                    continue
                seen.add((node, r.get("id")))
                merges.append(dict(r, node=node))
    if not use and not merges:
        return {"note": "no day captures found"}
    return {"disk_use": use, "merges": merges}


# ------------------------------------------------------------------ stage
def stage_reports(work: str, cfg: dict, raw_dir: str | None = None, faults_file: str | None = None,
                  capture_dir: str | None = None, reps: int | None = None) -> dict:
    rc = _reports_cfg(cfg)
    v = read_json(stage_path(work, "verdict"))
    test_days, ci = v["test_days"], float(v["ci"])
    reps = int(reps or v["reps"])
    out = {"stage": "reports", "time": time.time(), "test_days": test_days,
           "note": "Descriptive reports beside the verdict (A10 section 8); none changes a verdict."}
    if rc.get("exploratory_cpu") is not None:
        out["exploratory_cpu"] = exploratory_cpu(work, cfg, test_days, reps, ci)
    if rc.get("knee_fields"):
        out["knee_variants"] = knee_variants(work, cfg, test_days, reps, ci)
    if rc.get("burn_in", True):
        out["burn_in"] = burn_in(work, cfg)
    if rc.get("hourly_corr_field"):
        out["hourly_corr"] = hourly_corr(work, cfg, test_days, rc["hourly_corr_field"])
    if raw_dir and faults_file and os.path.exists(faults_file):
        out["contention"] = contention(cfg, raw_dir, faults_file, int(day_roles(cfg)["fault"]))
    if faults_file and os.path.exists(faults_file):
        out["gate_flags"] = gate_flags(faults_file, int(day_roles(cfg)["fault"]))
    out["disk_use"] = disk_use(cfg, capture_dir, raw_dir)
    write_stage(work, "reports", out)
    return out
