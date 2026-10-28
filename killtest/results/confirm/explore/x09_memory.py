"""EXPLORE-09 (exploratory, labelled; decides nothing): a memory signal (PLAN-07-09.md).

Candidates, entered as extra registry entries inside this process only (ktlib unchanged):
  MPSI  cont, peer-relative: d_psi_mem_some / 1e6 / req (s of memory-pressure stall per request), x = x_req
  MREF  count: n = d_vm_workingset_refault_file, w = req, x = x_req
A10's fixed procedure: stages._freeze_field (curve days 4-5, thresholds from day 6 x 1.27, curves refitted on days
4-6), stages.judge_field on days 7-10, then stage_faults' per-episode path (_fault_field) on day 11 for every episode,
pooled and graded by _fault_summary (slowed-node gate from the registered faults.json; ungated beside).

  .venv/bin/python results/confirm/explore/x09_memory.py
Writes tables/x09_<id>.json (each candidate when done) and tables/x09_summary.json.
"""
import json
import time

import numpy as np
from scipy import stats

import x_common as X
from x_common import C, K, ST
from ktlib.analysis import fields as FLD
from ktlib.analysis.curves import Curve

WORK = X.WORKS["registered"]
FAULT_DAY = int(X.DR["fault"])
FAULT_LOG = "results/confirm/faults/faults.jsonl"


def mpsi(iv, cfg):
    return FLD._cont(FLD._col(iv, "d_psi_mem_some") / 1e6 / iv["req"], iv["x_req"], FLD._reqok(iv, cfg))


def mref(iv, cfg):
    return FLD._count(FLD._col(iv, "d_vm_workingset_refault_file"), iv["req"], iv["x_req"], FLD._reqok(iv, cfg))


CANDS = {"MPSI": FLD.Variant("MPSI", "peer", [FLD.Part("MPSI", "cont", mpsi)], peer=True),
         "MREF": FLD.Variant("MREF", "primary", [FLD.Part("MREF", "count", mref)])}
_REG = ST.registry


def _registry():
    r = dict(_REG())
    for cid, v in CANDS.items():
        r[cid] = [v]
    return r


ST.registry = _registry


def fault_records(ad, cid, fm, eps, slowed):
    v = ST._variant(cid, fm["variant"])
    part = v.parts[0]
    pm = fm["parts"][part.name]
    F = C.part_frame(ad, v, part, fm.get("coef"))
    ps = C.PartSet(F, v.kind, X.cfg, X.FD, [FAULT_DAY], peer=v.peer, scope=v.scope,
                   floor_rate=pm.get("floor_rate", 0.0))
    for u, d in pm["units"].items():
        if u in ps.units:
            ps.point[u] = Curve.from_dict(d["curve"])
    E = ps.residuals(ps.point, winsorise=False)
    models = {u: K.model_from_dict(d["model"]) for u, d in pm["units"].items()}
    z = float(stats.norm.ppf(X.A["real_faults"]["ci_one_sided"]))
    recs = []
    for ep in eps:
        win = ST._episode_windows(ep, X.cfg)
        rec = {"arm": X.ARM, "n": ep["n"], "fault": ep["fault"], "level_pct": ep["level_pct"], "node": ep["node"],
               "fields": {cid: ST._fault_field(ps, E, models, [ep["node"]], fm["knee"], win, v.kind, X.cfg, z, X.D0)}}
        if ep["n"] in slowed:
            rec["slowed"] = slowed[ep["n"]]
        recs.append(rec)
    return recs


def check_windows(ad, model, eps, reg_faults, issues):
    """The per-episode path reproduces the registered F7 and F11 shifts (so the windows and residuals are right)."""
    for fid in ("F7", "F11"):
        fm = model["arms"][X.ARM][fid]
        recs = fault_records(ad, fid, fm, eps, {})
        for r in recs:
            got = r["fields"][fid]
            exp = next(e for e in reg_faults["episodes"] if e["n"] == r["n"])["fields"][fid]
            for k in ("shift_D0", "lb_D0", "rate_ratio", "rate_ratio_lb"):
                a, b = got.get(k), exp.get(k)
                if (a is None) != (b is None) or (a is not None and not np.isclose(a, b, rtol=1e-9)):
                    issues.append(f"window check {fid} ep{r['n']} {k} {a} != registered {b}")


def main():
    X.env_check()
    X.bound_count_cache()
    t_start = time.time()
    model = X.model_of(WORK)
    reg_faults = X.read_json(ST.stage_path(WORK, "faults"))
    slowed = {e["n"]: e["slowed"] for e in reg_faults["episodes"] if "slowed" in e}
    eps = [json.loads(l) for l in open(FAULT_LOG) if l.strip()]
    eps = [e for e in eps if e.get("event") == "episode" and e.get("fault_start") and e.get("fault_end")
           and int(e.get("day", FAULT_DAY)) == FAULT_DAY and e.get("arm", X.ARM) == X.ARM]
    issues = []
    if sorted(e["n"] for e in eps) != sorted(e["n"] for e in reg_faults["episodes"]):
        issues.append("episode list differs from the registered faults.json")
    ad_ref = X.arm_data(WORK, set(X.CD) | {X.RD} | set(X.FD))
    ad_test = X.arm_data(WORK, set(X.FD) | set(X.TEST_DAYS))
    ad_fault = X.arm_data(WORK, set(X.FD) | {FAULT_DAY})
    X.log("x09 data loaded")
    check_windows(ad_fault, model, eps, reg_faults, issues)
    X.log(f"x09 window check: issues {issues}")
    summary = {"label": X.LABEL, "issues": issues, "candidates": {}}
    targets = {f: None for f in ("net", "ddelay", "disk", "cpu", "cpu_large", "mem")}
    for cid, v in CANDS.items():
        t0 = time.time()
        fm = ST._freeze_field(ad_ref, X.cfg, cid, {"variant": v.name, "knee": None, "fixed": True})
        pm = fm["parts"][cid]
        X.log(f"x09 {cid} frozen: {len(pm['units'])} units")
        r = ST.judge_field(ad_test, X.cfg, fm, cid, X.TEST_DAYS, X.CI, X.REPS, ST._rng(X.cfg, f"explore09/{X.ARM}/{cid}"))
        p = r["parts"].get(cid, {})
        healthy = {"verdict": r["verdict"], "reasons": r["reasons"], "coverage": p.get("coverage"),
                   "status": p.get("status")}
        if "bias" in p:
            healthy["bias"] = X.bias_summary(p["bias"], p["units"])
            healthy["noise"] = {k: p["noise"].get(k) for k in ("status", "ratio", "sd_test", "sd_ref")}
        if "counts" in p:
            healthy["counts"] = {k: p["counts"].get(k) for k in ("status", "ratio", "lo", "hi", "mult_hi", "mult_lo",
                                                                  "per_unit", "coverage")}
            healthy["counts"]["by_bin_obs_exp"] = {X.PCT[b]: (o / e if e else None)
                                                  for b, (o, e) in sorted(p["counts"]["by_bin"].items())}
        if "fa" in p:
            healthy["fa"] = X.fa_summary(p["fa"]) | {"per_unit_test": p["fa"]["per_unit_test"],
                                                     "implied_per_unit": p["fa"]["implied_per_unit"]}
        if "detection" in p:
            healthy["detection"] = X.det_summary(p["detection"]) if "detail" in p["detection"] else p["detection"]
        X.log(f"x09 {cid} healthy: {r['verdict']} "
              f"{ {k: (p.get(k) or {}).get('status') for k in ('bias', 'counts', 'noise', 'fa', 'detection')} }")
        recs = fault_records(ad_fault, cid, fm, eps, slowed)
        orig = ST.fault_targets
        ST.fault_targets = lambda cfg, _c=cid: {f: [_c] for f in targets}
        try:
            gated = ST._fault_summary(recs, X.cfg, X.D0)[X.ARM]
            ungated = ST._fault_summary(recs, X.cfg, X.D0, gate=False)[X.ARM]
        finally:
            ST.fault_targets = orig
        per_ep = []
        for rec in recs:
            f = rec["fields"][cid]
            per_ep.append({"n": rec["n"], "fault": rec["fault"], "level_pct": rec["level_pct"], "node": rec["node"],
                           "slowed": (rec.get("slowed") or {}).get("slowed"),
                           "shift_D0": f.get("shift_D0"), "lb_D0": f.get("lb_D0"), "rate_ratio": f.get("rate_ratio"),
                           "rate_ratio_lb": f.get("rate_ratio_lb"), "td_unit": f.get("td_unit"), "obs": f.get("obs")})
        frozen = {"units": {u: {"h": d["model"].get("h"), "h0": d["model"].get("h0")} for u, d in pm["units"].items()},
                  "ref": {k: pm["ref"].get(k) for k in ("excursions", "noise_sd", "ratio_go_line")},
                  "floor_rate": pm.get("floor_rate")}
        out = {"label": X.LABEL, "id": cid, "variant": v.name, "kind": v.kind, "frozen": frozen, "healthy": healthy,
               "faults_gated": gated, "faults_ungated": ungated, "episodes": per_ep,
               "seconds": time.time() - t0, "peak_mb": X.peak_mb()}
        X.jdump(out, f"{X.OUT}/x09_{cid}.json")
        summary["candidates"][cid] = {"healthy": r["verdict"],
                                      "faults_gated": {k: g["status"] for k, g in gated.items()},
                                      "faults_ungated": {k: g["status"] for k, g in ungated.items()},
                                      "seconds": out["seconds"]}
        X.log(f"x09 {cid} done: healthy {r['verdict']}, gated {summary['candidates'][cid]['faults_gated']}")
        K._count_table_cached.cache_clear()
    summary["seconds"] = time.time() - t_start
    summary["peak_mb"] = X.peak_mb()
    X.jdump(summary, f"{X.OUT}/x09_summary.json")
    X.log(f"x09 done in {summary['seconds']:.0f} s; issues {issues}")


if __name__ == "__main__":
    main()
