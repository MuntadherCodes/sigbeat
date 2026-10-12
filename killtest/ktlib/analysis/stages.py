"""Pre-registered stages: sample size (after day 2), choice (day 3), freeze (early day 4), verdict (day 4),
confirmation (days 4-5) and the real-fault checks (day 6).

Every stage writes one JSON file into <work>/stages/. The freeze writes <work>/frozen/model.json with the chosen
definitions, the frozen curves and CUSUM parameters, and the hashes of the code and configuration; the later
stages refuse to run if the code or configuration changed since (unless a deviation is declared).
"""
from __future__ import annotations

import glob
import hashlib
import json
import math
import os
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import PACKAGE_ROOT, delta0, target_arl
from ..config import cusum_fields, days as day_roles, days_text, judged_fields, optional, report_only_fields
from . import checks as C
from . import cusum as K
from . import oc as OC
from .curves import Curve
from .fields import fit_costmodel, registry
from .ingest import load_intervals

RESOURCES = {"cpu": ["F2", "F3", "F4"], "memory": ["F5"], "disk": ["F7"], "network": ["F10", "F11", "LINK", "LINKR"]}
FAULT_FIELDS = {"cpu": ["F3", "F2"], "cpu_large": ["F3", "F2"], "mem": ["F5"], "disk": ["F7"], "ddelay": ["F7"],
                "net": ["F11", "LINK", "LINKR", "F10"]}


# ====================================================================== bookkeeping
def _jdefault(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, float) and not math.isfinite(o):
        return None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return str(o)


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, float) and not math.isfinite(o):
        return None
    if isinstance(o, np.floating):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return _clean(o.tolist())
    return o


def write_json(path: str, obj) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(_clean(obj), f, indent=1, default=_jdefault)
    os.replace(tmp, path)


def read_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def code_hash() -> dict:
    """SHA-256 over the analysis code, the command-line tools (which hold the sealing checks) and the node scripts.
    CRLF is read as LF, so a Windows checkout of the same commit hashes the same."""
    files = sorted(glob.glob(str(PACKAGE_ROOT / "ktlib" / "**" / "*.py"), recursive=True)
                   + glob.glob(str(PACKAGE_ROOT / "bin" / "*"))
                   + glob.glob(str(PACKAGE_ROOT / "node" / "*.py")) + glob.glob(str(PACKAGE_ROOT / "node" / "*.sh")))
    files = [p for p in files if os.path.isfile(p) and "__pycache__" not in p and not p.endswith(".pyc")]
    h = hashlib.sha256()
    for p in files:
        h.update(Path(p).relative_to(PACKAGE_ROOT).as_posix().encode())
        h.update(Path(p).read_bytes().replace(b"\r\n", b"\n"))
    return {"code_sha256": h.hexdigest(), "files": len(files)}


def config_hash(cfg: dict) -> str:
    return hashlib.sha256(json.dumps(_clean(cfg), sort_keys=True).encode()).hexdigest()


# What the pre-registration freezes (CLAUDE_KILLTEST.md rule 3). Results, raw data and generated files elsewhere in
# killtest/ are expected to be untracked during the test and do not make the tree "dirty".
FROZEN_PATHS = ["ktlib", "bin", "node", "config", "PREREG.md", "infra/ansible/vars"]


def git_state() -> dict:
    try:
        r = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=PACKAGE_ROOT, capture_output=True,
                           text=True, timeout=5)
        rev = r.stdout.strip() if r.returncode == 0 and len(r.stdout.strip()) == 40 else ""
        paths = [x for x in FROZEN_PATHS if (PACKAGE_ROOT / x).exists()]
        dirty = subprocess.run(["git", "status", "--porcelain", "--", *paths], cwd=PACKAGE_ROOT, capture_output=True,
                               text=True, timeout=5).stdout.strip() if paths else ""
        return {"commit": rev or None, "dirty": bool(dirty)}
    except (OSError, subprocess.SubprocessError):
        return {"commit": None, "dirty": None}


def ingested_days(work: str) -> list[int]:
    p = os.path.join(work, "ingest.json")
    if not os.path.exists(p):
        return []
    d = set()
    for v in read_json(p).values():
        d |= set(v.get("days", []))
    return sorted(d)


def ingest_refusal(work: str, cfg: dict, days, unsealed_ok: bool = False) -> str | None:
    """Why `kt ingest --days <days>` must not run now, or None. Sealed days (from days.first_test, kill test: day 4)
    open only after the freeze and its commit; days after the test days stay sealed until the verdict is written.
    The test days are days.test, or (kill test) as many as the sample-size rule asked for."""
    days_roles = day_roles(cfg)
    first = int(days_roles["first_test"])
    if not any(int(d) >= first for d in days) or unsealed_ok:
        return None
    if not os.path.exists(os.path.join(work, "frozen", "model.json")):
        return "refusing to ingest a sealed test day before `kt freeze`"
    if not is_synthetic(cfg) and model_committed(work) is False:
        return "commit frozen/model.json before opening a test day (the report carries its commit)"
    if days_roles["test"] is not None:
        tdays = sorted(int(x) for x in days_roles["test"])
    else:
        n_test = 1
        pp = stage_path(work, "power")
        if os.path.exists(pp):
            n_test = int(read_json(pp)["recommendation"]["test_days"])
        tdays = list(range(first, first + n_test))
    later = [int(d) for d in days if int(d) > max(tdays)]
    if later and not os.path.exists(stage_path(work, "verdict")):
        return (f"days {later} are confirmation days: they stay sealed until `kt verdict` on days "
                f"{tdays} has been written")
    return None


def stage_path(work: str, name: str) -> str:
    return os.path.join(work, "stages", f"{name}.json")


def write_stage(work: str, name: str, obj: dict) -> None:
    """Write a stage file; an earlier run of the same stage is kept under stages/history/ and counted, so the
    report shows every re-run."""
    p = stage_path(work, name)
    prev = 0
    if os.path.exists(p):
        try:
            prev = int(read_json(p).get("previous_runs", 0)) + 1
        except (ValueError, OSError):
            prev = 1
        hist = os.path.join(work, "stages", "history")
        os.makedirs(hist, exist_ok=True)
        os.replace(p, os.path.join(hist, f"{name}-{int(os.path.getmtime(p))}.json"))
    obj["previous_runs"] = prev
    write_json(p, obj)


def ingest_log(work: str) -> list[dict]:
    p = os.path.join(work, "ingest_log.jsonl")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def is_synthetic(cfg: dict) -> bool:
    return bool(cfg.get("synthetic_scale"))


def _rng(cfg: dict, salt: str) -> np.random.Generator:
    seed = int(cfg["analysis"]["detection"]["seed"]) + int(hashlib.md5(salt.encode()).hexdigest()[:6], 16)
    return np.random.default_rng(seed)


def _part_target(cfg: dict, n_parts: int) -> float:
    return target_arl(cfg) * n_parts


def count_floor(F: pd.DataFrame, days) -> float:
    """Floor rate = count_floor_per_node_day events per node-day of exposure (on the training days)."""
    k = F["day"].isin(days) & F["valid"] & F["usable"]
    if not k.any():
        return 0.0
    per = F[k].groupby(["unit", "day"])["w"].sum()
    med = float(per.median()) if len(per) else 0.0
    return 1.0 / med if med > 0 else 0.0


def _knees(cfg: dict, variant) -> list:
    if not variant.knee:
        return [None]
    return [None] + [float(k) for k in cfg["analysis"]["knee"]["candidates"]]


def _variant(fid: str, name: str):
    for v in registry()[fid]:
        if v.name == name:
            return v
    raise KeyError(f"{fid}.{name}")


def _choice_days(cfg: dict) -> list[int]:
    """The days the choice sees: the curve days and the reference day (kill test: days 2-3)."""
    d = day_roles(cfg)
    return sorted(set(d["curve"]) | {d["reference"]})


def _uninformative(ad: C.ArmData, cfg: dict, v, coefs) -> str | None:
    """Why a definition carries no evidence on the choice days (kill test: days 2-3), or None. A part whose values are
    constant over every usable interval of those days (a count part: no event at all) cannot show a shift, so a pass
    of the reference-day check would be empty; choose skips such a definition (PREREG.md, Deviations, 5 October
    2026)."""
    cd = _choice_days(cfg)
    for part in v.parts:
        F = C.part_frame(ad, v, part, coefs)
        if F.empty:
            return None                       # no data at all: _try_variant reports it as before
        k = F["day"].isin(cd) & F["usable"] & F["valid"]
        if not k.any():
            return None
        if v.kind == "count":
            if float(F.loc[k, "n"].sum()) == 0.0:
                return f"{part.name}: no events in {int(k.sum())} usable intervals of {days_text(cd)}"
        elif F.loc[k, "y"].nunique() <= 1:
            return f"{part.name}: constant over {int(k.sum())} usable intervals of {days_text(cd)}"
    return None


def _costmodel_coefs(ad: C.ArmData, cfg: dict, days) -> dict:
    out = {}
    for n, iv in ad.iv.items():
        sub = iv[iv["day"].isin(days)]
        out[n] = fit_costmodel(sub, cfg) if len(sub) else [1.0, 1.0, 1.0, 0.0]
    return out


# ====================================================================== sample-size rule (after day 2)
def stage_power(work: str, cfg: dict, arms=None) -> dict:
    if optional(cfg, ("analysis", "power", "mode")) == "reference":
        return _power_reference(work, cfg, arms)
    a = cfg["analysis"]
    D0 = delta0(cfg)
    arms = arms or list(cfg["arms"])
    out = {"stage": "power", "time": time.time(), "fields": {}, "notes": []}
    worst = {k: 1.0 for k in (1, 2, 3, 4)}
    cd = day_roles(cfg)["curve"]
    for arm in arms:
        ad = C.ArmData(work, cfg, arm, days=cd)
        for fid in cusum_fields(cfg):
            v = registry()[fid][0]
            if v.kind != "cont":
                continue
            for part in v.parts:
                F = C.part_frame(ad, v, part)
                if F.empty:
                    continue
                ps = C.PartSet(F, "cont", cfg, cd, cd, scope=v.scope)
                E = ps.residuals(ps.point)
                sd_all, sd_bin = C.pooled_sd(E, ps)
                rhos = [K.fit_ar1(E[u], np.isfinite(E[u]), ps.units[u].g) for u in ps.units]
                rho = float(np.nanmean(rhos)) if rhos else 0.5
                rows = ps.row_counts("test", E)            # usable rows per node and bin on one day
                rx = ps.node_correlation(E)
                sig = np.array([sd_bin.get(b, np.nan) for b in range(ps.n_bins)])
                probs = {}
                for k in (1, 2, 3, 4):
                    probs[k] = OC.bias_pass_prob(sig, rho, 2 * rows, k * rows, nodes=len(ps.units), ci=a["bias"]["ci"],
                                                 go_pooled=a["bias"]["go_pooled"], go_node=a["bias"]["go_node"],
                                                 delta0=D0, reps=int(a["power"]["oc_reps"]), r_nodes=rx)
                    if np.isfinite(probs[k]):
                        worst[k] = min(worst[k], probs[k])
                out["fields"][f"{arm}/{part.name}"] = {"sd": sd_all, "sd_bin": sd_bin, "rho": rho, "r_nodes": rx,
                                                      "rows_per_bin": rows.tolist(), "pass_prob": probs}
    rec = OC.recommend_test_days(worst, a["power"]["min_pass_prob"], int(a["power"]["max_extra_days"]))
    out["worst_pass_prob"] = worst
    out["recommendation"] = rec
    ref = day_roles(cfg)["reference"]
    out["notes"].append(f"Residuals are {days_text(cd).replace('day ', 'day-').replace('days ', 'days-')} in-sample "
                        "(the curve is fitted on the same day), so noise is "
                        f"slightly understated; the day-{ref} choice stage re-checks out of sample.")
    write_stage(work, "power", out)
    return out


def design_pass_prob(cfg: dict, sig, rho: float, rows_per_day, r_nodes: float, nodes: int, peer: bool, t: int,
                     k: int) -> float:
    """P(bias go | stable) with t training and k test days of rows_per_day rows per node and bin (oc.bias_pass_prob,
    the sample-size rule's simulation; A5's per-node rule when peer)."""
    a = cfg["analysis"]
    rows = np.asarray(rows_per_day, float)
    return OC.bias_pass_prob(np.asarray(sig, float), rho, t * rows, k * rows, nodes=nodes, ci=a["bias"]["ci"],
                             go_pooled=a["bias"]["go_pooled"], go_node=a["bias"]["go_node"], delta0=delta0(cfg),
                             reps=int(a["power"]["oc_reps"]), r_nodes=r_nodes, peer=peer)


def _power_reference(work: str, cfg: dict, arms=None) -> dict:
    """A10 Clarification 3 (analysis.power.mode: reference): the sample-size rule re-run on the training days' noise,
    for reporting and for the undecided rule. Inputs per judged continuous field: the reference day's residuals
    (winsorised, non-peer) against the curve days' curves; per-bin SD, mean lag-1 autocorrelation, cross-node
    correlation of 7-minute segment means, and usable rows per node and bin on that one day. The simulation
    (oc.bias_pass_prob) uses the arm's nodes, A5's per-node rule for peer variants (the pooled rule otherwise),
    t = len(days.final_training) training days and k = 1..len(days.test) test days; the design value is k =
    len(days.test). The test days are fixed (days.test), so nothing is recommended."""
    dr = day_roles(cfg)
    if dr["test"] is None:
        raise SystemExit("analysis.power.mode: reference needs fixed test days (days.test)")
    cd, ref = dr["curve"], dr["reference"]
    t, kd = len(dr["final_training"]), len(dr["test"])
    fixed = _fixed_choice(cfg, ["_"])["_"] if optional(cfg, ("analysis", "choice")) == "fixed" else {}
    arms = arms or list(cfg["arms"])
    out = {"stage": "power", "mode": "reference", "time": time.time(), "curve_days": cd, "reference_day": ref,
           "train_days": t, "test_days": kd, "fields": {}, "notes": []}
    for arm in arms:
        ad = C.ArmData(work, cfg, arm, days=sorted(set(cd) | {ref}))
        for fid in judged_fields(cfg):
            vname = (fixed.get(fid) or {}).get("variant") or registry()[fid][0].name
            v = _variant(fid, vname)
            if v.kind != "cont":
                continue
            prim = registry()[fid][0]
            for part, ppart in zip(v.parts, prim.parts):
                F = C.part_frame(ad, prim, ppart)
                if F.empty:
                    continue
                ps = C.PartSet(F, "cont", cfg, cd, [ref], scope=v.scope)
                E = ps.residuals(ps.point)
                sd_all, sd_bin = C.pooled_sd(E, ps)
                rhos = [K.fit_ar1(E[u], np.isfinite(E[u]), ps.units[u].g) for u in ps.units]
                rho = float(np.nanmean(rhos)) if rhos else 0.5
                rows = ps.row_counts("test", E)            # usable rows per node and bin on the reference day
                rx = ps.node_correlation(E)
                sig = np.array([sd_bin.get(b, np.nan) for b in range(ps.n_bins)])
                peer = C.peer_rule(cfg, v.peer)
                probs = {k: design_pass_prob(cfg, sig, rho, rows, rx, len(ps.units), peer, t, k)
                         for k in range(1, kd + 1)}
                out["fields"][f"{arm}/{part.name}"] = {
                    "field": fid, "variant": v.name, "rule": "node_interval (A5)" if peer else "pooled",
                    "report_only": fid in report_only_fields(cfg), "units": len(ps.units), "sd": sd_all,
                    "sd_bin": sd_bin, "rho": rho, "rho_units": dict(zip(ps.units, rhos)), "r_nodes": rx,
                    "rows_per_bin": rows.tolist(), "pass_prob": probs, "design_pass_prob": probs[kd]}
    out["recommendation"] = {"test_days": kd, "fixed": True}
    out["notes"].append(f"Residuals of {days_text([ref])} against the {days_text(cd)} curves (out of sample); "
                        f"simulated with {t} training and 1-{kd} test days; design value at k = {kd}.")
    write_stage(work, "power", out)
    return out


def design_power(work: str, cfg: dict) -> dict | None:
    """{arm/part: P(bias go | stable) at the design} from the reference-mode power stage, for the undecided rule
    (analysis.power.undecided_below); None when the rule is off."""
    if optional(cfg, ("analysis", "power", "undecided_below")) is None:
        return None
    p = stage_path(work, "power")
    pw = read_json(p) if os.path.exists(p) else None
    if not pw or pw.get("mode") != "reference":
        raise SystemExit("analysis.power.undecided_below needs `kt power` in reference mode before the freeze")
    return {k: v["design_pass_prob"] for k, v in pw["fields"].items()}


# ====================================================================== choice (day 3 against the day-2 curve)
def _try_variant(ad, cfg, v, reps, rng, coefs, ci) -> dict:
    """Day-3 check of one variant for every knee candidate. Returns {knee: passed} and diagnostics.

    choice_rule "go_column" (the plan): a definition passes when the day-3 check meets the go column.
    choice_rule "kill_column": it passes unless the day-3 check meets the kill column, so the primary is kept
    unless day 3 shows it broken (fewer alternatives chosen by noise; see PREREG.md, open choice C1)."""
    rule = cfg["analysis"].get("choice_rule", "go_column")
    ok_status = (C.GO,) if rule == "go_column" else (C.GO, C.BETWEEN)
    knees = _knees(cfg, v)
    passed = {kn: True for kn in knees}
    diag = {}
    cd, ref = day_roles(cfg)["curve"], day_roles(cfg)["reference"]
    for part in v.parts:
        F = C.part_frame(ad, v, part, coefs)
        if F.empty:
            return {"passed": {kn: False for kn in knees}, "diag": {part.name: "no data"}}
        if v.kind == "cont":
            ps = C.PartSet(F, "cont", cfg, cd, [ref], peer=v.peer, scope=v.scope)
            kb = C.boot_bias(ps, reps, rng, knees=knees)
            for kn in knees:
                jb = C.judge_bias(kb["knees"][kn], cfg, ci, peer=v.peer)
                passed[kn] &= jb["status"] in ok_status
                diag[f"{part.name}@{kn}"] = {"status": jb["status"], "max_abs_pooled_D0": jb["max_abs_pooled_D0"],
                                             "coverage": jb["coverage"]}
        else:
            floor = count_floor(F, cd) * float(cfg["analysis"]["count_floor_per_node_day"])
            ps = C.PartSet(F, "count", cfg, cd, [ref], scope=v.scope, floor_rate=floor)
            E = ps.residuals(ps.point)
            models = [C.fit_count_model(ps, E, u, cfg, _part_target(cfg, len(v.parts)), ps.point[u])
                      for u in ps.units if ps.point[u].ok]
            models = [m for m in models if np.isfinite(m.h0)]
            kc = C.boot_counts(ps, reps, rng)
            jc = C.judge_counts(kc, models, cfg, ci, _part_target(cfg, len(v.parts))) if models \
                else {"status": C.BETWEEN, "ratio": kc["ratio"]}
            passed[None] &= jc["status"] in ok_status
            diag[part.name] = {"status": jc["status"], "ratio": jc.get("ratio"), "mult_hi": jc.get("mult_hi")}
    return {"passed": passed, "diag": diag}


def _fixed_choice(cfg: dict, arms) -> dict:
    """analysis.choice: fixed (A10): every judged field takes the variant named in analysis.fixed_variants (the
    primary if not named), with no knee; nothing is tried on data."""
    fv = cfg["analysis"].get("fixed_variants") or {}
    unknown = sorted(set(fv) - set(judged_fields(cfg)))
    if unknown:
        raise SystemExit(f"analysis.fixed_variants names {unknown}, which are not judged fields")
    res = {}
    for fid in judged_fields(cfg):
        if fid not in registry():
            raise SystemExit(f"field {fid} (analysis.cusum_fields / report_only_fields) is not defined in fields.py")
        name = fv.get(fid, registry()[fid][0].name)
        if name not in [x.name for x in registry()[fid]]:
            raise SystemExit(f"analysis.fixed_variants: {fid} has no variant '{name}' "
                             f"({', '.join(x.name for x in registry()[fid])})")
        # fixed before any data (A10 section 2, item 6): not an alternative chosen on data, so a go stays possible
        res[fid] = {"variant": name, "knee": None, "alternative_used": False, "knee_used": False, "fixed": True,
                    "log": [{"variant": name, "fixed": "analysis.choice: fixed; nothing tried on data"}], "note": None}
    return {arm: dict(res) for arm in arms}


def stage_choose(work: str, cfg: dict, arms=None, reps: int | None = None) -> dict:
    a = cfg["analysis"]
    reps = _check_reps(cfg, reps)
    arms = arms or list(cfg["arms"])
    out = {"stage": "choose", "time": time.time(), "reps": reps, "arms": {}}
    if optional(cfg, ("analysis", "choice")) == "fixed":
        out["choice"] = "fixed"
        out["arms"] = _fixed_choice(cfg, arms)
        write_stage(work, "choose", out)
        return out
    cdays = _choice_days(cfg)
    for arm in arms:
        ad = C.ArmData(work, cfg, arm, days=cdays)
        res = {}
        for fid in judged_fields(cfg):
            rng = _rng(cfg, f"choose/{arm}/{fid}")
            log, chosen = [], None
            for v in registry()[fid]:
                coefs = _costmodel_coefs(ad, cfg, day_roles(cfg)["curve"]) if v.needs_fit else None
                why = _uninformative(ad, cfg, v, coefs)
                if why:
                    log.append({"variant": v.name, "skipped": why})
                    continue
                r = _try_variant(ad, cfg, v, reps, rng, coefs, a["bias"]["ci"])
                log.append({"variant": v.name, "passed": {str(k): bool(p) for k, p in r["passed"].items()},
                            "diag": r["diag"]})
                for kn in _knees(cfg, v):
                    if r["passed"].get(kn):
                        chosen = (v.name, kn)
                        break
                if chosen:
                    break
            note = None
            tried = [e["variant"] for e in log if "skipped" not in e]
            if chosen is None and not tried:
                res[fid] = {"variant": None, "knee": None, "alternative_used": False, "knee_used": False, "log": log,
                            "note": f"no informative definition on {days_text(cdays)}; the field is reported as "
                                    "undecided"}
                continue
            if chosen is None:
                chosen = (tried[0], None)
                rd = day_roles(cfg)["reference"]
                note = (f"no definition passed the day-{rd} go check; the primary is kept and judged as is"
                        if tried[0] == registry()[fid][0].name else
                        f"no definition passed the day-{rd} go check; the first informative definition "
                        f"'{tried[0]}' is kept and judged as is")
            res[fid] = {"variant": chosen[0], "knee": chosen[1], "alternative_used": chosen[0] != "primary",
                        "knee_used": chosen[1] is not None, "log": log, "note": note}
        out["arms"][arm] = res
    write_stage(work, "choose", out)
    return out


# ====================================================================== freeze (early day 4)
def _sealed_breach(work: str, cfg: dict) -> list[str]:
    """Any ingest (now or earlier) that reached the first sealed day (kill test: day 4): a freeze after it would not
    be blind."""
    first = int(day_roles(cfg)["first_test"])
    out = []
    for e in ingest_log(work):
        if any(int(d) >= first for d in e.get("days", [])):
            out.append(f"{time.strftime('%Y-%m-%d %H:%M', time.gmtime(e.get('time', 0)))} UTC ingested days {e['days']}")
        elif e.get("unsealed"):
            out.append(f"ingest without sealing at {e.get('time')}")
    if any(d >= first for d in ingested_days(work)):
        out.append(f"ingested now: {ingested_days(work)}")
    return out


def stage_freeze(work: str, cfg: dict, arms=None, reps: int | None = None, force_days: bool = False) -> dict:
    breach = _sealed_breach(work, cfg)
    if breach and not force_days:
        raise SystemExit("refusing to freeze: sealed days were opened before the freeze (" + "; ".join(breach) +
                         f"). The freeze must precede opening day {day_roles(cfg)['first_test']}.")
    mp = os.path.join(work, "frozen", "model.json")
    if os.path.exists(mp) and not force_days:
        raise SystemExit("a frozen model exists already; re-freezing needs --force and a Deviations entry")
    a = cfg["analysis"]
    arms = arms or list(cfg["arms"])
    cpath = stage_path(work, "choose")
    choice = read_json(cpath) if os.path.exists(cpath) else stage_choose(work, cfg, arms, reps)
    ing_p = os.path.join(work, "ingest.json")
    x100 = {n: v.get("x100") for n, v in (read_json(ing_p).items() if os.path.exists(ing_p) else [])}
    model = {"meta": {"frozen_at": time.time(), "git": git_state(), **code_hash(), "config_sha256": config_hash(cfg),
                      "days_seen": ingested_days(work), "ingest_log": ingest_log(work), "x100": x100,
                      "forced": bool(force_days), "breach": breach, "target_arl": target_arl(cfg),
                      "delta0": delta0(cfg)},
             "arms": {}}
    dp = design_power(work, cfg)
    if dp is not None:
        model["meta"]["design_power"] = dp
    dr = day_roles(cfg)
    cd, rd, fd = dr["curve"], dr["reference"], dr["final_training"]
    for arm in arms:
        ad = C.ArmData(work, cfg, arm, days=sorted(set(cd) | {rd} | set(fd)))
        am = {}
        for fid in judged_fields(cfg):
            am[fid] = _freeze_field(ad, cfg, fid, choice["arms"][arm][fid])
        model["arms"][arm] = am
    if (optional(cfg, ("analysis", "reports")) or {}).get("knee_fields"):
        kp = _freeze_knee_variants(work, cfg, arms, choice, reps)
        model["meta"]["knee_model_sha256"] = file_sha256(kp)
    write_json(mp, model)
    with open(os.path.join(work, "frozen", "model.sha256"), "w") as f:
        f.write(file_sha256(mp) + "\n")
    return model


def _freeze_knee_variants(work: str, cfg: dict, arms, choice: dict, reps) -> str:
    """A10 section 8 (reported only): the knee variants of analysis.reports.knee_fields (F3-rel, F7-rel), with s*
    chosen by the plan's rule on the choice days (the first knee candidate whose check on the reference day passes,
    the kill test's search order), frozen with the model in frozen/knee_model.json. They decide nothing."""
    a = cfg["analysis"]
    reps = _check_reps(cfg, reps)
    dr = day_roles(cfg)
    out = {"arms": {}, "candidates": [float(k) for k in a["knee"]["candidates"]]}
    for arm in arms:
        ad = C.ArmData(work, cfg, arm, days=sorted(set(dr["curve"]) | {dr["reference"]} | set(dr["final_training"])))
        out["arms"][arm] = {}
        for fid in optional(cfg, ("analysis", "reports"))["knee_fields"]:
            v = _variant(fid, choice["arms"][arm][fid]["variant"])
            if not v.knee:
                out["arms"][arm][fid] = {"variant": v.name, "s_star": None, "note": "no knee for this definition"}
                continue
            r = _try_variant(ad, cfg, v, reps, _rng(cfg, f"knee/{arm}/{fid}"), None, a["bias"]["ci"])
            s_star = next((k for k in _knees(cfg, v) if k is not None and r["passed"].get(k)), None)
            e = {"variant": v.name, "s_star": s_star, "passed": {str(k): bool(x) for k, x in r["passed"].items()},
                 "diag": r["diag"]}
            if s_star is not None:
                e["model"] = _freeze_field(ad, cfg, fid, {"variant": v.name, "knee": s_star, "fixed": True})
            else:
                e["note"] = "no knee candidate passed on the reference day"
            out["arms"][arm][fid] = e
    kp = os.path.join(work, "frozen", "knee_model.json")
    write_json(kp, out)
    return kp


def _freeze_field(ad, cfg: dict, fid: str, ch: dict) -> dict:
    """One field's frozen entry: threshold models and references from the reference day's residuals against the
    curve days' curve, and the curves refitted on the final training days."""
    a = cfg["analysis"]
    dr = day_roles(cfg)
    cd, rd, fd = dr["curve"], dr["reference"], dr["final_training"]
    if ch["variant"] is None:            # no informative definition: no curve, no CUSUM, undecided
        return {"variant": None, "knee": None, "alternative_used": False, "knee_used": False,
                "coef": None, "parts": {}, "choice_note": ch.get("note")}
    v = _variant(fid, ch["variant"])
    knee = ch["knee"]
    coefs23 = _costmodel_coefs(ad, cfg, fd) if v.needs_fit else None
    coefs2 = _costmodel_coefs(ad, cfg, cd) if v.needs_fit else None
    parts = {}
    for part in v.parts:
        target = _part_target(cfg, len(v.parts))
        # threshold model and references: reference-day residuals of the curve-day curve (kill test: day-3
        # residuals of the day-2 curve)
        F2 = C.part_frame(ad, v, part, coefs2)
        if F2.empty:
            continue
        floor = (count_floor(F2, fd) * float(a["count_floor_per_node_day"])) if v.kind == "count" else 0.0
        ps23 = C.PartSet(F2, v.kind, cfg, cd, [rd], peer=v.peer, scope=v.scope, floor_rate=floor)
        E3 = ps23.residuals(ps23.point, winsorise=False)          # the CUSUM sees raw residuals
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
            sd, sd_bin = C.pooled_sd(ps23.residuals(ps23.point), ps23, km)   # winsorised, as the bias
            ref.update(noise_sd=sd, noise_sd_bin=sd_bin)
        rgo = [C.bias_equivalent_ratio(m, cfg) for m in models.values() if np.isfinite(m.h0)]
        fa = a["fa_check"]
        mode = fa.get("ratio_go_mode", "bias_equivalent")
        r_be = float(np.nanmedian(rgo)) if rgo else float("nan")
        ref["ratio_go_bias_equivalent"] = r_be
        ref["ratio_go_line"] = float(fa["ratio_ub_max"]) if mode == "fixed" or not np.isfinite(r_be) \
            else max(float(fa["ratio_ub_max"]), r_be)
        # model-predicted excursion counts at k = 2, 3 (cross-check of the threshold model on day 3)
        ref["predicted_excursions"] = {u: {f"k{k}": m.rate(k * K.LN10) * exc[u]["exposure"] for k in (2, 3)}
                                       for u, m in models.items() if u in exc}
        # frozen curves: refit on the final training days (kill test: days 2-3)
        F23 = C.part_frame(ad, v, part, coefs23)
        psF = C.PartSet(F23, v.kind, cfg, fd, [], peer=v.peer, scope=v.scope, floor_rate=floor)
        units = {}
        for u in psF.units:
            if u not in models:
                continue
            units[u] = {"curve": psF.point[u].to_dict(), "model": models[u].to_dict()}
        parts[part.name] = {"kind": v.kind, "units": units, "ref": ref, "floor_rate": floor}
    return {"variant": v.name, "knee": knee,
            "alternative_used": False if ch.get("fixed") else v.name != "primary",
            "knee_used": knee is not None, "coef": coefs23, "parts": parts, "choice_note": ch.get("note")}


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_model(work: str) -> dict:
    p = os.path.join(work, "frozen", "model.json")
    if not os.path.exists(p):
        raise SystemExit("no frozen model: run `kt freeze` first")
    return read_json(p)


def model_committed(work: str) -> bool | None:
    """True if frozen/model.json is tracked by git and unchanged; None when the work dir is not in a repository.
    Paths are absolute and git runs inside the frozen/ directory, so a relative --work resolves correctly."""
    d = os.path.abspath(os.path.join(work, "frozen"))
    try:
        r = subprocess.run(["git", "-C", d, "ls-files", "--error-unmatch", "model.json"], capture_output=True,
                           text=True, timeout=5)
        if r.returncode != 0:
            inside = subprocess.run(["git", "-C", d, "rev-parse", "--is-inside-work-tree"], capture_output=True,
                                    text=True, timeout=5).stdout.strip() == "true"
            return False if inside else None
        diff = subprocess.run(["git", "-C", d, "diff", "--quiet", "HEAD", "--", "model.json"], capture_output=True,
                              timeout=5)
        return diff.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return None


def check_frozen(model: dict, cfg: dict, allow_deviation: str | None = None, work: str | None = None) -> list[str]:
    """Refuse (or record a declared deviation) if the code, the configuration, the frozen model or the load-bin
    scale changed since the freeze, or if the frozen model was never committed."""
    issues = []
    if code_hash()["code_sha256"] != model["meta"]["code_sha256"]:
        issues.append("analysis code changed since the freeze")
    if config_hash(cfg) != model["meta"]["config_sha256"]:
        issues.append("configuration changed since the freeze")
    if work:
        sp = os.path.join(work, "frozen", "model.sha256")
        mp = os.path.join(work, "frozen", "model.json")
        if not os.path.exists(sp) or open(sp).read().strip() != file_sha256(mp):
            issues.append("frozen/model.json differs from the hash written at the freeze")
        ip = os.path.join(work, "ingest.json")
        if os.path.exists(ip) and model["meta"].get("x100"):
            now = {n: v.get("x100") for n, v in read_json(ip).items()}
            moved = [n for n, x in model["meta"]["x100"].items()
                     if x and now.get(n) and abs(now[n] / x - 1.0) > 1e-6]
            if moved:
                issues.append(f"load-bin scale x100 changed since the freeze for {moved}")
        if not is_synthetic(cfg) and model_committed(work) is False:
            issues.append("frozen/model.json is not committed (or changed since its commit)")
    if issues and not allow_deviation:
        raise SystemExit("; ".join(issues) + ". Revert, or declare the deviation with --deviation 'reason' "
                                             "(it is written into the report).")
    return issues


# ====================================================================== verdict / confirmation
def judge_field(ad: C.ArmData, cfg: dict, fm: dict, fid: str, test_days, ci: float, reps: int,
                rng: np.random.Generator, power: dict | None = None, max_bin: int | None = None) -> dict:
    a = cfg["analysis"]
    if fm["variant"] is None:
        return {"field": fid, "variant": None, "knee": None, "verdict": "undecided",
                "reasons": [fm.get("choice_note") or f"no informative definition on {days_text(_choice_days(cfg))}"],
                "parts": {}}
    v = _variant(fid, fm["variant"])
    knee = fm["knee"]
    coefs = fm.get("coef")
    part_res = {}
    for part in v.parts:
        pm = fm["parts"].get(part.name)
        if not pm or not pm["units"]:
            part_res[part.name] = {"status": C.NA, "reason": "no frozen model"}
            continue
        F = C.part_frame(ad, v, part, coefs)
        if max_bin is not None:                  # A10 section 8, exploratory: only the load bins up to max_bin
            F = F[F["bin"] <= int(max_bin)]
        if F.empty or not F["day"].isin(test_days).any():
            part_res[part.name] = {"status": C.NA, "reason": "no test data"}
            continue
        ps = C.PartSet(F, v.kind, cfg, day_roles(cfg)["final_training"], test_days, peer=v.peer, scope=v.scope,
                       floor_rate=pm.get("floor_rate", 0.0))
        frozen = {u: Curve.from_dict(d["curve"]) for u, d in pm["units"].items()}
        models = {u: K.model_from_dict(d["model"]) for u, d in pm["units"].items()}
        drift = [u for u in ps.units if u in frozen and ps.point[u].ok and
                 (np.shape(ps.point[u].values) != np.shape(frozen[u].values) or
                  not np.allclose(ps.point[u].values, frozen[u].values, rtol=1e-6, atol=1e-9))]
        for u in list(ps.units):
            if u in frozen:
                ps.point[u] = frozen[u]
        E = ps.residuals(ps.point, winsorise=False)        # deployed CUSUM input
        Ew = ps.residuals(ps.point) if v.kind == "cont" else E
        res = {"units": sorted(ps.units), "refit_differs": drift}
        target = _part_target(cfg, len(v.parts))
        kb = None
        if v.kind == "cont":
            kb = C.boot_bias(ps, reps, rng, knees=(knee,))
            jb = C.judge_bias(kb["knees"][knee], cfg, ci, peer=v.peer)
            km = (lambda uu: ps.knee_ok(uu, knee))
            sd, sd_bin = C.pooled_sd(Ew, ps, km)
            jn = C.judge_noise(sd, pm["ref"].get("noise_sd", float("nan")), cfg)
            jn["sd_bin"] = sd_bin
            res.update(bias=jb, noise=jn)
            cov = jb["coverage"]
            r_go_c, r_kill_c = None, None
        else:
            kc = C.boot_counts(ps, reps, rng)
            jc = C.judge_counts(kc, [m for m in models.values()], cfg, ci, target)
            jc["by_bin"] = kc["by_bin"]
            res.update(counts=jc)
            cov = kc["coverage"]
            # the implied-rate lines use the count check's bounds, not its point estimate
            r_go_c, r_kill_c = jc.get("hi"), jc.get("lo")
        exc = C.excursion_counts(ps, E, knee, models)
        imp = C.implied_factor(ps, E, knee, models, cfg, target, 1.0, r_go_c)
        impk = C.implied_factor(ps, E, knee, models, cfg, target, a["fa_check"]["kill_threshold_factor"], r_kill_c)
        jf = C.judge_fa(exc, pm["ref"]["excursions"], imp, impk, pm["ref"]["ratio_go_line"], cfg, ci)
        jf["per_unit_test"] = exc
        jf["implied_per_unit"] = {u: x.get("rate_factor") for u, x in imp["per_unit"].items()}
        res["fa"] = jf
        if v.kind == "cont":
            det = C.detection(ps, E, knee, models, cfg, rng)
            res["detection"] = C.judge_detection(det, cfg)
        else:
            res["detection"] = {"status": C.NA, "reason": "count fields are checked on the real faults only"}
        res["coverage"] = cov
        # operating characteristic of this check set at the measured noise (reported beside the verdict)
        res["oc"] = _oc(ps, kb["knees"][knee] if kb else None, res, pm, cfg, ci, v.peer, models)
        checks = [res.get("bias", res.get("counts", {})).get("status", C.NA), res.get("noise", {}).get("status", C.NA),
                  jf["status"], res["detection"]["status"]]
        res["status"] = C.combine(checks)
        part_res[part.name] = res
    statuses = [r["status"] for r in part_res.values()]
    st = C.combine(statuses)
    thr = a["coverage"]["conditional_below"]
    cov_ok = all(r.get("coverage") is None or (r["coverage"] is not None and r["coverage"] >= thr)
                 for r in part_res.values() if r.get("status") != C.NA)
    if st == C.KILL:
        verdict = "kill"
    elif st == C.GO and cov_ok and not fm["alternative_used"] and not fm["knee_used"]:
        verdict = "go"
    elif st == C.NA:
        verdict = "undecided"
    else:
        verdict = "conditional"
    # A10 section 4: between the lines with design power below analysis.power.undecided_below -> undecided
    ub = optional(cfg, ("analysis", "power", "undecided_below"))
    low_power = None
    if ub is not None and st == C.BETWEEN and power is not None:
        pw = [power.get(f"{ad.arm}/{p}") for p in part_res]
        pw = [x for x in pw if x is not None and np.isfinite(x)]
        if pw and min(pw) < float(ub):
            low_power = min(pw)
            verdict = "undecided"
    reasons = []
    if fm["alternative_used"]:
        reasons.append(f"uses the pre-registered alternative '{fm['variant']}'")
    if fm["knee_used"]:
        reasons.append(f"uses the knee rule s* = {fm['knee']}")
    if not cov_ok:
        reasons.append("coverage below 95%")
    if st == C.BETWEEN:
        reasons.append("a check fell between the go and kill columns")
    if low_power is not None:
        reasons.append(f"design power {low_power:.3f} below {ub} (A10: between the lines is undecided)")
    return {"field": fid, "variant": fm["variant"], "knee": knee, "verdict": verdict, "reasons": reasons,
            "parts": part_res}


def _oc(ps, kbk, res, pm, cfg, ci, peer, models) -> dict:
    """P(pass | stable) of this part's check set, from the run's own bootstrap (bias) or bootstrap SE (counts)
    and the excursion counts (false-alarm ratio)."""
    a = cfg["analysis"]
    D0 = delta0(cfg)
    out = {}
    if ps.kind == "cont" and kbk is not None:
        kbk = dict(kbk)
        kbk["claim"] = np.asarray(res["bias"]["claim_bins"], bool)
        out["bias_pass_prob"] = OC.bias_pass_prob_boot(kbk, ci, a["bias"]["go_pooled"] * D0, a["bias"]["go_node"] * D0,
                                                       peer=C.peer_rule(cfg, peer),
                                                       min_cell=float(a["bias"].get("min_cell_intervals", 1)))
    elif ps.kind == "count":
        se = res.get("counts", {}).get("se_log_ratio", float("nan"))
        ratios = [C.count_go_ratio(m, cfg) for m in models.values()]
        ratios = [r for r in ratios if np.isfinite(r)]
        r_go = float(np.median(ratios)) if ratios else float("nan")
        out["count_go_ratio"] = r_go
        out["count_pass_prob"] = OC.count_pass_prob(se, r_go, ci)
    fa = res["fa"]
    t3, t4 = fa["exposure_ref"], fa["exposure_test"]
    x3 = fa["k2_ref"]
    if fa.get("ratio_note"):
        out["fa_pass_prob"] = 1.0            # ratio line n/a (sparse): it cannot fail
    elif t3 > 0 and x3 > 0:
        out["fa_pass_prob"] = OC.fa_ratio_pass_prob(x3, x3 * t4 / t3, pm["ref"]["ratio_go_line"], ci)
    probs = [v for k, v in out.items() if k.endswith("pass_prob") and v is not None and np.isfinite(v)]
    out["pass_prob"] = float(np.prod(probs)) if probs else float("nan")
    return out


def _check_reps(cfg: dict, reps) -> int:
    pre = int(cfg["analysis"]["bootstrap_reps"])
    if reps is None:
        return pre
    if int(reps) != pre and not is_synthetic(cfg):
        raise SystemExit(f"--reps {reps} differs from the pre-registered {pre}; allowed only for synthetic dry runs")
    return int(reps)


def stage_verdict(work: str, cfg: dict, test_days, name: str = "verdict", ci: float | None = None,
                  reps: int | None = None, deviation: str | None = None, fields=None, arms=None,
                  write: bool = True) -> dict:
    a = cfg["analysis"]
    model = load_model(work)
    issues = check_frozen(model, cfg, deviation, work)
    ci = float(ci or a["bias"]["ci"])
    reps = _check_reps(cfg, reps)
    arms = arms or list(model["arms"])
    out = {"stage": name, "time": time.time(), "test_days": list(test_days), "ci": ci, "reps": reps,
           "deviation": deviation, "issues": issues, "frozen": {k: v for k, v in model["meta"].items()
                                                                if k != "ingest_log"},
           "model_sha256": file_sha256(os.path.join(work, "frozen", "model.json")), "git": git_state(),
           "ingest_log": ingest_log(work), "arms": {}}
    for arm in arms:
        ad = C.ArmData(work, cfg, arm, days=sorted(set(day_roles(cfg)["final_training"] + list(test_days))))
        res = {}
        for fid in (fields or judged_fields(cfg)):
            if fid not in model["arms"][arm]:
                continue
            rng = _rng(cfg, f"{name}/{arm}/{fid}")
            res[fid] = judge_field(ad, cfg, model["arms"][arm][fid], fid, list(test_days), ci, reps, rng,
                                   power=model["meta"].get("design_power"))
        out["arms"][arm] = {"fields": res, "resources": rollup(res, exclude=report_only_fields(cfg))}
    if write:
        write_stage(work, name, out)
        if name == "verdict" and os.path.exists(stage_path(work, "faults")):
            stage_final(work, cfg)
    return out


def stage_confirm(work: str, cfg: dict, days, reps: int | None = None, deviation: str | None = None,
                  verdict_name: str = "verdict") -> dict:
    """Conditional fields judged again, unchanged, on the pooled days with a 95% interval. A field that fails
    the go column is killed only if a stable field would pass this pooled test with probability >= 0.9."""
    a = cfg["analysis"]
    first = read_json(stage_path(work, verdict_name))
    if set(days) <= set(first["test_days"]):
        raise SystemExit(f"the verdict already used days {first['test_days']}; a confirmation needs at least one "
                         "more held-out day (add a healthy day, see PREREG.md section 9)")
    conf = stage_verdict(work, cfg, days, name="confirm", ci=a["confirm_ci"], reps=reps, deviation=deviation,
                         write=False)
    minp = a["power"]["min_pass_prob"]
    for arm, ar in conf["arms"].items():
        for fid, r in ar["fields"].items():
            prev = first["arms"].get(arm, {}).get("fields", {}).get(fid, {}).get("verdict")
            r["first_verdict"] = prev
            if prev in ("go", "kill"):
                r["final"] = prev
                continue
            parts = [p for p in r["parts"].values() if p.get("status") != C.NA]
            go_col = bool(parts) and all(p["status"] == C.GO for p in parts)
            kill_col = any(p["status"] == C.KILL for p in parts)
            pw = np.array([p.get("oc", {}).get("pass_prob", np.nan) for p in parts], float)
            power = float(np.nanmin(pw)) if np.isfinite(pw).any() else float("nan")
            r["confirm_power"] = power
            if kill_col:
                r["final"] = "kill"
            elif go_col:
                r["final"] = "go (confirmed)"
            elif np.isfinite(power) and power >= minp:
                r["final"] = "kill (failed the powered confirmation)"
            else:
                r["final"] = "undecided (confirmation under-powered: add healthy days)"
        ar["resources"] = rollup(ar["fields"], key="final", exclude=report_only_fields(cfg))
    write_stage(work, "confirm", conf)
    if os.path.exists(stage_path(work, "faults")):
        stage_final(work, cfg)
    return conf


def rollup(fields: dict, key: str = "verdict", exclude=()) -> dict:
    """A resource keeps its claims if at least one of its fields is go or conditional. The CPU stop rule fires
    when both its cost (F2) and its waiting (F3) field are killed. Report-only fields (`exclude`) never count."""
    def val(fid):
        return str(fields.get(fid, {}).get(key, fields.get(fid, {}).get("verdict", "")))
    out = {}
    for res, fids in RESOURCES.items():
        passing = [f for f in fids if f not in exclude and val(f).startswith(("go", "conditional"))]
        out[res] = {"passing": passing, "status": "kept" if passing else "dropped"}
    if val("F2").startswith("kill") and val("F3").startswith("kill"):
        out["cpu"]["status"] = "STOP: CPU lost both its cost (F2) and waiting (F3) fields - redesign first"
    return out


# ====================================================================== real faults (fault day)
def _episode_windows(ep: dict, cfg: dict) -> dict:
    f = cfg["faults"]
    skip = float(cfg["analysis"]["real_faults"]["skip_first_s"])
    fs, fe = float(ep["fault_start"]), float(ep["fault_end"])
    # A10 Clarification 1: the shift window ends shift_end_s after onset (fault minutes 2-5); the kill test: fault end
    se = optional(cfg, ("analysis", "real_faults", "shift_end_s"))
    shift_end = fe if se is None else min(fe, fs + float(se))
    return {"base": (float(ep.get("baseline_start", fs - f["baseline_s"])), fs), "fault": (fs + skip, shift_end),
            "onset": fs, "censor": float(cfg["analysis"]["real_faults"]["censor_s"]), "end": fe}


def _in(t: np.ndarray, w: tuple) -> np.ndarray:
    """Intervals [t, t + 10) that lie wholly inside the window."""
    return (t >= w[0]) & (t + 10.0 <= w[1])


def _shift_stats(e: np.ndarray, t: np.ndarray, win: dict, rho: float) -> dict:
    b = _in(t, win["base"]) & np.isfinite(e)
    f = _in(t, win["fault"]) & np.isfinite(e)
    if b.sum() < 3 or f.sum() < 3:
        return {"n_base": int(b.sum()), "n_fault": int(f.sum()), "shift": float("nan"), "se": float("nan")}
    fac = OC.ar_factor(rho)
    se = math.sqrt(np.var(e[b], ddof=1) * fac / b.sum() + np.var(e[f], ddof=1) * fac / f.sum())
    return {"n_base": int(b.sum()), "n_fault": int(f.sum()), "shift": float(e[f].mean() - e[b].mean()), "se": se}


def fault_targets(cfg: dict) -> dict:
    """Fault type -> judged fields: analysis.real_faults.targets, or the kill test's episodes.TARGETS."""
    from ..episodes import TARGETS
    t = optional(cfg, ("analysis", "real_faults", "targets"))
    return dict(TARGETS) if t is None else {k: list(v) for k, v in t.items()}


def _slowed(work: str, cfg: dict, ep: dict, win: dict, day: int, cache: dict) -> dict:
    """A10 section 4: did the faulted node measurably slow? The change in its local read latency (Jolokia table
    reads: total time / count) in the shift window against the baseline, with a 90% moving-block bootstrap
    interval (blocks of 6 intervals, 2000 reps); slowed when the interval lies wholly above zero."""
    from .ingest import load_intervals
    node = ep["node"]
    if node not in cache:
        iv = load_intervals(work, node)
        cache[node] = iv[iv["day"] == day] if "day" in iv else iv
    iv = cache[node]
    if "d_j_tbl_read_total_us" not in iv or "d_j_tbl_read_count" not in iv:
        return {"slowed": None, "reason": "no Jolokia read latency in the interval table"}
    t = iv["t0"].to_numpy(float)

    def sums(w):
        m = (t >= w[0]) & (t + 10.0 <= w[1])
        return (iv.loc[m, "d_j_tbl_read_total_us"].fillna(0).to_numpy(float),
                iv.loc[m, "d_j_tbl_read_count"].fillna(0).to_numpy(float))
    tb, cb = sums(win["base"])
    tf, cf = sums(win["fault"])
    if cb.sum() <= 0 or cf.sum() <= 0:
        return {"slowed": None, "reason": "no local reads in a window"}
    rng = _rng(cfg, f"slowed/{ep.get('arm')}/{ep['n']}")

    def bidx(n):
        nb = int(np.ceil(n / 6))
        st = rng.integers(0, max(n - 6 + 1, 1), size=nb)
        return np.concatenate([np.arange(x, min(x + 6, n)) for x in st])[:n]
    reps = np.empty(2000)
    for r in range(len(reps)):
        ib, jf = bidx(len(tb)), bidx(len(tf))
        reps[r] = (tf[jf].sum() / cf[jf].sum()) / (tb[ib].sum() / cb[ib].sum())
    lo, hi = np.nanpercentile(reps, [5, 95])
    base, flt = tb.sum() / cb.sum() / 1000.0, tf.sum() / cf.sum() / 1000.0
    return {"slowed": bool(lo > 1.0), "base_ms": base, "fault_ms": flt, "pct": 100 * (flt / base - 1),
            "pct_lo": 100 * (lo - 1), "pct_hi": 100 * (hi - 1), "n_base": len(tb), "n_fault": len(tf)}


def stage_faults(work: str, cfg: dict, faults_file: str, deviation: str | None = None, day: int | None = None) -> dict:
    from scipy import stats
    from ..episodes import MUST_NOT_MOVE
    a = cfg["analysis"]["real_faults"]
    D0 = delta0(cfg)
    day = int(day_roles(cfg)["fault"] if day is None else day)
    fd = day_roles(cfg)["final_training"]
    model = load_model(work)
    issues = check_frozen(model, cfg, deviation, work)
    eps = [json.loads(l) for l in open(faults_file, encoding="utf-8") if l.strip()]
    eps = [e for e in eps if e.get("event") == "episode" and e.get("fault_start") and e.get("fault_end")
           and int(e.get("day", day)) == int(day)]
    out = {"stage": "faults", "time": time.time(), "day": day, "issues": issues, "deviation": deviation,
           "episodes": [], "summary": {}}
    z = float(stats.norm.ppf(a["ci_one_sided"]))
    for arm in model["arms"]:
        ad = C.ArmData(work, cfg, arm, days=sorted(set(fd) | {day}))
        cache, icache = {}, {}
        all_fields = optional(cfg, ("analysis", "real_faults", "all_fields"))
        gated = optional(cfg, ("analysis", "real_faults", "slowed_gate"))
        for ep in [e for e in eps if e.get("arm") == arm]:
            win = _episode_windows(ep, cfg)
            node = ep["node"]
            if all_fields:                   # A10 sections 6-7: every judged field, for T_D by any field and attribution
                fields = list(dict.fromkeys(judged_fields(cfg)))
            else:
                fields = list(dict.fromkeys(FAULT_FIELDS.get(ep["fault"], []) + MUST_NOT_MOVE.get(ep["fault"], [])))
            rec = {"arm": arm, "n": ep["n"], "fault": ep["fault"], "level_pct": ep["level_pct"], "node": node,
                   "gate_flagged": ep.get("gate_flagged", False), "fields": {}}
            if ep.get("gate_crashed"):
                rec["gate_crashed"] = True
            if ep["fault"] in gated:
                rec["slowed"] = _slowed(work, cfg, dict(ep, arm=arm), win, day, icache)
            for fid in fields:
                fm = model["arms"][arm].get(fid)
                if not fm or fm["variant"] is None:
                    continue
                v = _variant(fid, fm["variant"])
                for part in v.parts:
                    pm = fm["parts"].get(part.name)
                    if not pm:
                        continue
                    key = (fid, part.name)
                    if key not in cache:
                        F = C.part_frame(ad, v, part, fm.get("coef"))
                        ps = C.PartSet(F, v.kind, cfg, fd, [day], peer=v.peer, scope=v.scope,
                                       floor_rate=pm.get("floor_rate", 0.0))
                        for u in list(ps.units):
                            if u in pm["units"]:
                                ps.point[u] = Curve.from_dict(pm["units"][u]["curve"])
                        E = ps.residuals(ps.point, winsorise=False)
                        cache[key] = (ps, E, {u: K.model_from_dict(d["model"]) for u, d in pm["units"].items()})
                    ps, E, models = cache[key]
                    units = [u for u in ps.units if (u == node if v.scope == "node" else u.endswith(">" + node))]
                    rec["fields"][part.name] = _fault_field(ps, E, models, units, fm["knee"], win, v.kind, cfg, z, D0)
                    if all_fields:
                        rec["fields"][part.name]["field"] = fid
            if all_fields:
                rec["td"] = _episode_td(rec, cfg)
            out["episodes"].append(rec)
    out["summary"] = _fault_summary(out["episodes"], cfg, D0)
    if gated:                            # A10 section 4: results without the slowed-node gate, side by side
        out["summary_ungated"] = _fault_summary(out["episodes"], cfg, D0, gate=False)
    if all_fields:
        out["td_summary"] = _td_summary(out["episodes"], cfg)
    write_stage(work, "faults", out)
    stage_final(work, cfg)
    return out


def _fault_field(ps, E, models, units, knee, win, kind, cfg, z, D0) -> dict:
    res = {"units": units}
    shifts, ses, tds, obs = [], [], [], []
    for u in units:
        U = ps.units[u]
        t = U.g * 10.0
        m = models.get(u)
        if kind == "cont":
            st = _shift_stats(E[u], t, win, m.rho if m else 0.5)
            shifts.append(st["shift"]); ses.append(st["se"])
            res.setdefault("per_unit", {})[u] = st
        else:
            b = _in(t, win["base"]) & np.isfinite(E[u]) & np.isfinite(U.n)
            f = _in(t, win["fault"]) & np.isfinite(E[u]) & np.isfinite(U.n)
            obs.append((float(U.n[f].sum()), float(E[u][f].sum()), float(U.n[b].sum()), float(E[u][b].sum())))
            res.setdefault("per_unit", {})[u] = {"fault_obs": obs[-1][0], "fault_exp": obs[-1][1],
                                                 "base_obs": obs[-1][2], "base_exp": obs[-1][3]}
        if m is not None and np.isfinite(m.h):
            idx = np.flatnonzero(t >= win["base"][0])
            if len(idx):
                sl = slice(idx[0], None)
                ok = np.isfinite(E[u][sl]) & ps.knee_ok(u, knee)[sl] & (U.bin[sl] >= 0)
                if kind == "cont":
                    ell = K.cont_increments(E[u][sl], U.bin[sl], ok, U.g[sl], m, ps.n_bins)
                else:
                    ell = K.count_increments(U.n[sl], E[u][sl], ok, m)
                path = K.cusum_path(ell)
                tt = t[sl]
                after = np.flatnonzero((tt + 10.0 > win["onset"]) & (path >= m.h))
                td = float(tt[after[0]] + 10.0 - win["onset"]) if len(after) else float("inf")
                if optional(cfg, ("analysis", "real_faults", "td_rule")) == "below_at_onset":
                    # A10 section 7: a CUSUM already at or above its threshold at onset is "alarm at onset", left
                    # out of T_D; the excess phi - k over the fault window feeds attribution (section 6)
                    pre = np.flatnonzero(tt + 10.0 <= win["onset"])
                    at_onset = bool(len(pre) and path[pre[-1]] >= m.h)
                    infw = (tt + 10.0 > win["onset"]) & (tt < win["end"])
                    exc = float((path[infw].max() - m.h) / K.LN10) if infw.any() else float("nan")
                    alarm = bool(np.isfinite(td) and td <= win["end"] - win["onset"])
                    censored = not np.isfinite(td) or td > win["censor"]
                    res.setdefault("td_unit", {})[u] = {"td_s": None if at_onset or censored else td,
                                                        "alarm_at_onset": at_onset, "alarm_in_fault": alarm
                                                        and not at_onset, "max_excess_phi": exc}
                    if at_onset:
                        continue
                tds.append(td if td <= win["censor"] else float("inf"))
    if kind == "cont":
        sh = np.array(shifts, float)
        se = np.array(ses, float)
        k = np.isfinite(sh) & np.isfinite(se)
        if k.any():
            mean = float(sh[k].mean())
            sep = float(math.sqrt(np.sum(se[k] ** 2)) / k.sum())
            res.update(shift_D0=mean / D0, lb_D0=(mean - z * sep) / D0, se_D0=sep / D0)
    else:
        fo, fe, bo, be = (sum(x[i] for x in obs) for i in range(4)) if obs else (0, 0, 0, 0)
        res.update(obs=[fo, fe, bo, be])
        if fe > 0 and be > 0:
            rr = (fo / fe) / (bo / be) if bo > 0 else float("inf")
            lb = float(OC.ratio_lower(fo, fe, bo, be, conf=cfg["analysis"]["real_faults"]["ci_one_sided"]))
            res.update(rate_ratio=rr, rate_ratio_lb=lb)
    res["td_s"] = tds
    return res


def _episode_td(rec: dict, cfg: dict) -> dict:
    """A10 section 7: an episode's T_D, from onset to the first crossing by a CUSUM that was below its threshold at
    onset, taken by the fields the fault is judged on and by any field of the deployed set (report-only fields
    out). inf = censored (no crossing within analysis.real_faults.censor_s)."""
    censor = float(cfg["analysis"]["real_faults"]["censor_s"])
    judged = set(fault_targets(cfg).get(rec["fault"], []))
    ro = set(report_only_fields(cfg))
    out = {"judged_s": float("inf"), "any_s": float("inf"), "any_field": None, "alarm_at_onset": []}
    for pn, f in rec["fields"].items():
        fid = f.get("field", pn)
        if fid in ro:
            continue
        for u, x in (f.get("td_unit") or {}).items():
            if x["alarm_at_onset"]:
                out["alarm_at_onset"].append(f"{pn}/{u}")
                continue
            td = x["td_s"]
            if td is None or td > censor:
                continue
            if td < out["any_s"]:
                out["any_s"], out["any_field"] = td, pn
            if fid in judged:
                out["judged_s"] = min(out["judged_s"], td)
    return out


def _td_summary(episodes: list[dict], cfg: dict) -> dict:
    """Kaplan-Meier medians of the per-episode T_D by fault type (all loads, and per load), censored at censor_s,
    with the share detected within the detection line (A10: 10 minutes; descriptive only)."""
    censor = float(cfg["analysis"]["real_faults"]["censor_s"])
    line = float(cfg["analysis"]["detection"]["go_median_s"])
    out = {}
    for arm in sorted(set(e["arm"] for e in episodes)):
        out[arm] = {}
        for fault in sorted(set(e["fault"] for e in episodes if e["arm"] == arm)):
            rows = [e for e in episodes if e["arm"] == arm and e["fault"] == fault and "td" in e]
            for lvl in [None] + sorted(set(e["level_pct"] for e in rows)):
                sel = [e for e in rows if lvl is None or e["level_pct"] == lvl]
                key = fault if lvl is None else f"{fault}@{lvl}"
                out[arm][key] = {}
                for by in ("judged_s", "any_s"):
                    t = [e["td"][by] for e in sel]
                    out[arm][key][by[:-2]] = {"km_median_s": _km_median(t, censor), "episodes": len(t),
                                              "censored": int(sum(not np.isfinite(x) for x in t)),
                                              "within_line": int(sum(np.isfinite(x) and x <= line for x in t)),
                                              "line_s": line}
    return out


def stage_attribution(work: str, cfg: dict) -> dict:
    """A10 section 6 (descriptive): for each detected episode (an alarm on the target during the fault window), each
    resource's component is the largest excess over threshold, phi - k, among its fields' CUSUMs that were below
    threshold at onset (LINKR: every monitor's link CUSUM to the target), over the fault window. The resource with
    the largest component is named if it exceeds the runner-up by at least the margin; otherwise the episode is
    unattributed (wrong). Correct only if the named resource is the injected one."""
    at = optional(cfg, ("analysis", "attribution"))
    if not at:
        raise SystemExit("kt attribution needs analysis.attribution in the configuration")
    flt = read_json(stage_path(work, "faults"))
    res_of = {f: r for r, fs in at["resources"].items() for f in fs}
    margin = float(at["margin"])
    rows = []
    for ep in flt["episodes"]:
        comp, alarm = {}, False
        for pn, f in ep["fields"].items():
            r = res_of.get(f.get("field", pn))
            if r is None:
                continue
            for u, x in (f.get("td_unit") or {}).items():
                if x["alarm_at_onset"]:
                    continue
                alarm |= bool(x["alarm_in_fault"])
                e = x["max_excess_phi"]
                if e is not None and np.isfinite(e):
                    comp[r] = max(comp.get(r, -np.inf), e)
        row = {"arm": ep["arm"], "n": ep["n"], "fault": ep["fault"], "level_pct": ep["level_pct"], "node": ep["node"],
               "injected": at["fault_resource"].get(ep["fault"]), "detected": alarm,
               "components": {k: float(v) for k, v in comp.items()}}
        if alarm:
            order = sorted(comp.items(), key=lambda kv: -kv[1])
            top = order[0] if order else (None, -np.inf)
            second = order[1][1] if len(order) > 1 else -np.inf
            row["named"] = top[0] if top[0] is not None and top[1] - second >= margin else "unattributed"
            row["correct"] = row["named"] == row["injected"]
        rows.append(row)
    conf = {}
    for r in rows:
        c = conf.setdefault(r["arm"], {}).setdefault(r["fault"], {"episodes": 0, "undetected": 0, "named": {},
                                                                   "correct": 0})
        c["episodes"] += 1
        if not r["detected"]:
            c["undetected"] += 1
            continue
        c["named"][r["named"]] = c["named"].get(r["named"], 0) + 1
        c["correct"] += int(r["correct"])
    out = {"stage": "attribution", "time": time.time(), "margin": margin, "resources": at["resources"],
           "episodes": rows, "confusion": conf,
           "note": "Descriptive only (A10 section 6): no go or kill line. Memory episodes: only naming memory is "
                   "correct. Contention episodes are scored as disk episodes. CPU, memory and contention carry no claim."}
    write_stage(work, "attribution", out)
    return out


def _km_median(times: list[float], censor: float) -> float:
    """Kaplan-Meier median of detection times censored at `censor` (inf = censored)."""
    t = np.sort(np.asarray([x if np.isfinite(x) else np.inf for x in times], float))
    n = len(t)
    if n == 0:
        return float("nan")
    s = 1.0
    at_risk = n
    for x in np.unique(t[np.isfinite(t)]):
        d = int(np.sum(t == x))
        s *= 1.0 - d / at_risk
        at_risk -= d
        if s <= 0.5:
            return float(x)
    return float("inf")


def _parts_of(fid: str, names) -> list[str]:
    if fid == "F7":
        return sorted(n for n in names if n in ("F7", "F7r", "F7w"))
    return [n for n in names if n == fid]


def _fault_summary(episodes: list[dict], cfg: dict, D0: float, gate: bool = True) -> dict:
    """Per arm and fault type: the target field's lower bound at each load (the episodes at a load are pooled: in the
    kill test 60% pools n02 and n03), the verdict. With analysis.real_faults.slowed_gate, episodes of those fault
    types count only where the node measurably slowed (gate=False: all episodes, reported beside)."""
    from scipy import stats
    a = cfg["analysis"]["real_faults"]
    z = float(stats.norm.ppf(a["ci_one_sided"]))
    out = {}
    for arm in sorted(set(e["arm"] for e in episodes)):
        out[arm] = {}
        for fault, fids in fault_targets(cfg).items():
            rows = [e for e in episodes if e["arm"] == arm and e["fault"] == fault]
            if gate:
                rows = [e for e in rows if "slowed" not in e or e["slowed"].get("slowed")]
            names = set(p for e in rows for p in e["fields"])
            for fid in fids:
                for p in _parts_of(fid, names):
                    lv = {}
                    for level in (30, 60, 85):
                        sel = [e["fields"][p] for e in rows if e["level_pct"] == level and p in e["fields"]]
                        if not sel:
                            continue
                        sh = [s["shift_D0"] for s in sel if s.get("shift_D0") is not None]
                        se = [s["se_D0"] for s in sel if s.get("se_D0") is not None]
                        cnt = [s["obs"] for s in sel if s.get("obs")]
                        if sh and se and len(sh) == len(se):
                            m = float(np.mean(sh))
                            s_ = float(math.sqrt(np.sum(np.square(se))) / len(se))
                            lv[level] = {"kind": "cont", "shift_D0": m, "lb_D0": m - z * s_, "episodes": len(sel)}
                        elif cnt:
                            fo, fe, bo, be = (float(sum(c[i] for c in cnt)) for i in range(4))   # pooled episodes
                            if fe <= 0 or be <= 0:
                                continue
                            rr = (fo / fe) / (bo / be) if bo > 0 else float("inf")
                            lb = float(OC.ratio_lower(fo, fe, bo, be, conf=a["ci_one_sided"]))
                            lv[level] = {"kind": "count", "rate_ratio": rr, "lb": lb, "episodes": len(sel)}
                        else:
                            continue
                        tds = [x for s in sel for x in s.get("td_s", [])]
                        lv[level]["td_km_median_s"] = _km_median(tds, a["censor_s"])
                        lv[level]["td_n"] = len(tds)
                    out[arm][f"{fault}:{p}"] = {"field": fid, "levels": lv,
                                                "status": _fault_status(lv, a, fault, cfg)}
    return out


def _fault_status(lv: dict, a: dict, fault: str | None = None, cfg: dict | None = None) -> str:
    """Go/kill at both 60% and 85% (the main faults); single-level faults (analysis.real_faults.single_level; kill
    test: large CPU and disk delay) at 60% only. With both_loads_required (A10), a main fault type without a
    qualifying result at 60% or at 85% is not evaluable (n/a)."""
    single = cfg is not None and fault in optional(cfg, ("analysis", "real_faults", "single_level"))
    if single:
        both = [x for x in (lv.get(60),) if x is not None]
    else:
        both = [x for x in (lv.get(60), lv.get(85)) if x is not None]
        if cfg is not None and optional(cfg, ("analysis", "real_faults", "both_loads_required")) and len(both) < 2:
            return C.NA
    if not both:
        return C.NA
    if both[0]["kind"] == "cont":
        lbs = [x["lb_D0"] for x in both]
        if all(l >= a["go_lb"] for l in lbs):
            return C.GO
        if all(l < a["kill_lb"] for l in lbs):
            return C.KILL
        return C.BETWEEN
    lbs = [x["lb"] for x in both]
    if all(l >= a["count_go_lb"] for l in lbs):
        return C.GO
    if all(l < a["count_kill_lb"] for l in lbs):
        return C.KILL
    return C.BETWEEN


# ====================================================================== final verdict (healthy days + real faults)
def stage_final(work: str, cfg: dict) -> dict:
    """Each field's final verdict: the healthy-day verdict (after confirmation, if run) combined with its real-fault
    checks. A real-fault kill kills the field; a real-fault result between the columns, or a target fault that could
    not be judged (n/a or missing) once the fault day has been analysed, makes a go conditional."""
    TARGETS = fault_targets(cfg)
    ver = read_json(stage_path(work, "verdict")) if os.path.exists(stage_path(work, "verdict")) else None
    con = read_json(stage_path(work, "confirm")) if os.path.exists(stage_path(work, "confirm")) else None
    flt = read_json(stage_path(work, "faults")) if os.path.exists(stage_path(work, "faults")) else None
    if not ver:
        return {}
    out = {"stage": "final", "time": time.time(), "arms": {}}
    for arm, ar in ver["arms"].items():
        fields = {}
        for fid, r in ar["fields"].items():
            healthy = r["verdict"]
            if con and arm in con["arms"] and fid in con["arms"][arm]["fields"]:
                healthy = con["arms"][arm]["fields"][fid].get("final", healthy)
            rf = {}
            if flt and arm in flt["summary"]:
                rf = {k: v["status"] for k, v in flt["summary"][arm].items() if v.get("field") == fid}
            killed = [k for k, v in rf.items() if v == C.KILL]
            between = [k for k, v in rf.items() if v == C.BETWEEN]
            unjudged = []
            if flt:
                judged = {k.split(":")[0] for k, v in rf.items() if v != C.NA}
                unjudged = [f for f, fids in TARGETS.items() if fid in fids and f not in judged]
            final = healthy
            if not str(healthy).startswith("kill"):
                if killed:
                    final = f"kill (real faults: {', '.join(killed)})"
                elif between and str(healthy).startswith("go"):
                    final = f"conditional (real faults between the columns: {', '.join(between)})"
                elif unjudged and str(healthy).startswith("go"):
                    final = f"conditional (real-fault check not judged: {', '.join(unjudged)})"
            fields[fid] = {"healthy": healthy, "real_faults": rf, "final": final}
        out["arms"][arm] = {"fields": fields,
                            "resources": rollup(fields, key="final", exclude=report_only_fields(cfg))}
        hyp = optional(cfg, ("analysis", "hypotheses"))
        if hyp:              # A10 section 4: confirmed only by a go on the healthy checks and on its real-fault check
            out["arms"][arm]["hypotheses"] = {}
            for name, h in hyp.items():
                fs = {f: fields.get(f, {}).get("final") for f in h["fields"]}
                rf_ok = {f: {k: v for k, v in fields.get(f, {}).get("real_faults", {}).items()
                             if k.split(":")[0] in h["faults"]} for f in h["fields"]}
                go = [f for f in h["fields"] if str(fs[f]).startswith("go") and rf_ok[f]
                      and all(v == C.GO for v in rf_ok[f].values())]
                out["arms"][arm]["hypotheses"][name] = {
                    "status": "confirmed" if go else "not confirmed", "confirmed_by": go, "finals": fs,
                    "real_faults": rf_ok}
    write_stage(work, "final", out)
    return out
