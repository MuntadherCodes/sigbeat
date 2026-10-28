"""EXPLORE-07 (exploratory, labelled; decides nothing): F3-rel (and F2-rel, information only) at low load.

Version R (registered, decides): A10 section 8's code, stages.judge_field(..., max_bin=mb) as a10.exploratory_cpu
calls it, with its design power. Version A (sensitivity, proposed after R's result was known; decides nothing):
residuals, peer means and the CUSUM on all intervals, only intervals in bins <= mb entering the check statistics
(PLAN-07-09.md). Plus the alarm split of the frozen-threshold alarms by the step's scheduled level.

  .venv/bin/python results/confirm/explore/x07_lowload.py [--works registered stall_masked] [--fields F3 F2]
Writes tables/x07_<work>_<field>.json (one per work and field, when done) and tables/x07_summary.json.
"""
import argparse
import os
import time

import numpy as np

import x_common as X
from x_common import C, K, ST

MBS = (5, 2)


def power_for(pw, fid, mb):
    if not pw or pw.get("mode") != "reference":
        return None
    x = pw["fields"].get(f"{X.ARM}/{fid}")
    if not x:
        return None
    sd = {int(k): v for k, v in x["sd_bin"].items()}
    sig = [sd.get(b, np.nan) if b <= mb else np.nan for b in range(len(x["rows_per_bin"]))]
    return ST.design_pass_prob(X.cfg, sig, x["rho"], x["rows_per_bin"], x["r_nodes"], x["units"],
                               x["rule"].startswith("node_interval"), pw["train_days"], pw["test_days"])


def version_r(ad, fm, fid, mb):
    r = ST.judge_field(ad, X.cfg, fm, fid, X.TEST_DAYS, X.CI, X.REPS, ST._rng(X.cfg, f"explore_cpu/{X.ARM}/{fid}"),
                       max_bin=mb)
    p = list(r["parts"].values())[0]
    out = {"verdict": r["verdict"], "reasons": r["reasons"], "coverage": p.get("coverage")}
    if "bias" in p:
        out["bias"] = X.bias_summary(p["bias"], p["units"])
        out["noise"] = {k: p["noise"].get(k) for k in ("status", "ratio", "sd_test", "sd_ref")} | \
            {"raw": {k: v for k, v in p["noise"].items() if k != "sd_bin"}}
    out["fa"] = X.fa_summary(p["fa"]) | {"per_unit_test": p["fa"]["per_unit_test"],
                                          "implied_per_unit": p["fa"]["implied_per_unit"]}
    out["detection"] = X.det_summary(p["detection"])
    out["support"] = X.support(p.get("bias", {}).get("status"), p.get("noise", {}).get("status"), p["fa"]["status"],
                               p["detection"].get("detail") or {})
    return out


def alarm_split(ad, ps, E, knee, models, starts):
    """Each frozen-threshold alarm start on days 7-10 with its step's scheduled level and the node's own bin."""
    lvl = {n: iv.drop_duplicates("g").set_index("g")[["level_pct", "day", "seq"]] for n, iv in ad.iv.items()}
    rows, per = [], {}
    for u, ix in starts.items():
        U = ps.units[u]
        L = lvl[u].reindex(U.g[ix])
        for j, i in enumerate(ix):
            lp = L["level_pct"].iloc[j]
            rows.append({"unit": u, "g": int(U.g[i]), "day": int(U.day[i]),
                         "seq": None if not np.isfinite(L["seq"].iloc[j]) else int(L["seq"].iloc[j]),
                         "level_pct": None if not np.isfinite(lp) else float(lp),
                         "node_bin_pct": X.PCT[int(U.bin[i])] if U.bin[i] >= 0 else None})
        lp = L["level_pct"].to_numpy(float)
        per[u] = {"alarms": int(len(ix)), "above_50": int((lp > 50).sum()), "at_or_below_50": int((lp <= 50).sum()),
                  "no_step": int((~np.isfinite(lp)).sum())}
    tot = {k: int(sum(v[k] for v in per.values())) for k in ("alarms", "above_50", "at_or_below_50", "no_step")}
    tot["share_above_50"] = tot["above_50"] / tot["alarms"] if tot["alarms"] else None
    bins = {}
    for r in rows:
        bins.setdefault(str(r["node_bin_pct"]), 0)
        bins[str(r["node_bin_pct"])] += 1
    return {"total": tot, "per_unit": per, "by_node_bin_pct": bins, "alarms": rows}


def version_a(ad, ad_ref, fm, fid, verdict_part, issues):
    v, part, pm, ps, E, Ew, models = X.test_path(ad, fm, fid)
    knee = fm["knee"]
    target = ST._part_target(X.cfg, len(v.parts))
    units = list(ps.units)
    rps, rE, rEw, rmodels = X.ref_path(ad_ref, fm, fid)
    # reproduction checks against the registered verdict and the frozen references
    ex_full, starts_full = X.excursions_restricted(ps, E, knee, models)
    exp = verdict_part["fa"]["per_unit_test"]
    for u in exp:
        for k in ("exposure", "k2", "k3", "frozen_alarms"):
            if ex_full.get(u, {}).get(k) != exp[u].get(k):
                issues.append(f"{fid}: test {u} {k} {ex_full.get(u, {}).get(k)} != verdict {exp[u].get(k)}")
    rex_full, _ = X.excursions_restricted(rps, rE, knee, rmodels)
    for u, e in pm["ref"]["excursions"].items():
        for k in ("exposure", "k2", "k3"):
            if rex_full.get(u, {}).get(k) != e.get(k):
                issues.append(f"{fid}: ref {u} {k} {rex_full.get(u, {}).get(k)} != frozen {e.get(k)}")
    km = (lambda uu: ps.knee_ok(uu, knee))
    rkm = (lambda uu: rps.knee_ok(uu, knee))
    sd_ref_full, _ = C.pooled_sd(rEw, rps, rkm)
    if not np.isclose(sd_ref_full, pm["ref"]["noise_sd"], rtol=1e-9):
        issues.append(f"{fid}: ref noise sd {sd_ref_full} != frozen {pm['ref']['noise_sd']}")
    imp_full = X.implied_restricted(ps, E, knee, models, target)
    if not np.isclose(imp_full["factor"], verdict_part["fa"]["implied_factor"], rtol=1e-9):
        issues.append(f"{fid}: implied {imp_full['factor']} != verdict {verdict_part['fa']['implied_factor']}")
    rng_v = ST._rng(X.cfg, f"verdict/{X.ARM}/{fid}")
    X.log(f"{fid}: bootstrap ({X.REPS} reps)")
    kb = C.boot_bias(ps, X.REPS, rng_v, knees=(knee,))["knees"][knee]
    jb_full = C.judge_bias(kb, X.cfg, X.CI, peer=v.peer)
    if not np.isclose(jb_full["max_abs_pooled_D0"], verdict_part["bias"]["max_abs_pooled_D0"], rtol=1e-9) or \
            jb_full["status"] != verdict_part["bias"]["status"]:
        issues.append(f"{fid}: bias {jb_full['status']} {jb_full['max_abs_pooled_D0']} != verdict "
                      f"{verdict_part['bias']['status']} {verdict_part['bias']['max_abs_pooled_D0']}")
    det_full = X.detection_restricted(ps, E, knee, models, rng_v)
    for s, d in det_full.items():
        vd = (verdict_part["detection"].get("detail") or {}).get(str(s)) or \
            (verdict_part["detection"].get("detail") or {}).get(s) or {}
        if vd and (d["n"] != vd.get("n") or not (d["median_s"] == vd.get("median_s") or
                                                  (not np.isfinite(d["median_s"]) and vd.get("median_s") is None))):
            issues.append(f"{fid}: detection {s} n {d['n']} median {d['median_s']} != verdict {vd}")
    out = {"checks_of_reproduction": "see issues", "by_mb": {}}
    for mb in MBS:
        kbr, uu = X.restrict_kb(kb, units, max_bin=mb)
        jb = C.judge_bias(kbr, X.cfg, X.CI, peer=v.peer)
        sd_t, sdb_t = C.pooled_sd(Ew, ps, lambda u: km(u) & X.keep_rows(ps, u, mb))
        sd_r, sdb_r = C.pooled_sd(rEw, rps, lambda u: rkm(u) & X.keep_rows(rps, u, mb))
        jn = C.judge_noise(sd_t, sd_r, X.cfg)
        ex, _ = X.excursions_restricted(ps, E, knee, models, max_bin=mb)
        rex, _ = X.excursions_restricted(rps, rE, knee, rmodels, max_bin=mb)
        imp = X.implied_restricted(ps, E, knee, models, target, 1.0, max_bin=mb)
        impk = X.implied_restricted(ps, E, knee, models, target, float(X.A["fa_check"]["kill_threshold_factor"]),
                                    max_bin=mb)
        jf = C.judge_fa(ex, rex, imp, impk, pm["ref"]["ratio_go_line"], X.cfg, X.CI)
        det = X.detection_restricted(ps, E, knee, models, ST._rng(X.cfg, f"explore07A/{fid}/{mb}"), max_bin=mb)
        jd = C.judge_detection(det, X.cfg)
        out["by_mb"][mb] = {
            "bias": X.bias_summary(jb, uu),
            "noise": {"status": jn["status"], "sd_test": sd_t, "sd_ref_day6_same_bins": sd_r,
                      "ratio": sd_t / sd_r if sd_r else None},
            "fa": X.fa_summary(jf) | {"per_unit_test": ex, "per_unit_ref": rex,
                                      "implied_per_unit": imp["per_unit"]},
            "detection": X.det_summary(jd),
            "support": X.support(jb["status"], jn["status"], jf["status"], det)}
        X.log(f"{fid} A mb {mb}: bias {jb['status']} noise {jn['status']} fa {jf['status']} det {jd['status']}")
    return out, (ps, E, knee, models, starts_full)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--works", nargs="+", default=list(X.WORKS))
    ap.add_argument("--fields", nargs="+", default=["F3", "F2"])
    a = ap.parse_args()
    X.env_check()
    t0 = time.time()
    summary = {"label": X.LABEL, "runs": {}}
    for wname in a.works:
        work = X.WORKS[wname]
        model = X.model_of(work)
        verdict = X.read_json(ST.stage_path(work, "verdict"))
        pw_p = ST.stage_path(work, "power")
        pw = X.read_json(pw_p) if os.path.exists(pw_p) else None
        ad = X.arm_data(work, set(X.FD) | set(X.TEST_DAYS))
        ad_ref = X.arm_data(work, set(X.CD) | {X.RD} | set(X.FD))
        X.log(f"{wname}: data loaded, model {model['meta'].get('frozen_at')}")
        for fid in a.fields:
            fm = model["arms"][X.ARM][fid]
            vpart = list(verdict["arms"][X.ARM]["fields"][fid]["parts"].values())[0]
            issues = []
            res = {"label": X.LABEL, "work": work, "field": fid, "variant": fm["variant"], "R": {}, "power": {}}
            for mb in MBS:
                res["R"][mb] = version_r(ad, fm, fid, mb)
                res["power"][mb] = power_for(pw, fid, mb)
                X.log(f"{wname} {fid} R mb {mb}: {res['R'][mb]['verdict']} "
                      f"{ {k: res['R'][mb].get(k, {}).get('status') for k in ('bias', 'noise', 'fa', 'detection')} }")
            if wname == "registered":
                rep = X.read_json(ST.stage_path(work, "reports"))["exploratory_cpu"]["arms"][X.ARM].get(fid)
                if rep:
                    got = res["R"][5]
                    if got["verdict"] != rep["verdict"] or \
                            not np.isclose(got["bias"]["max_abs_pooled_D0"], rep["bias_max_abs_pooled_D0"][fid]) or \
                            any(got[k]["status"] != rep["checks"][fid][k] for k in ("bias", "noise", "fa", "detection")) \
                            or not np.isclose(res["power"][5], rep["power"][fid]):
                        issues.append(f"{fid}: R mb 5 does not reproduce reports.json {rep}")
            res["A"], (ps, E, knee, models, starts) = version_a(ad, ad_ref, fm, fid, vpart, issues)
            res["alarm_split"] = alarm_split(ad, ps, E, knee, models, starts)
            res["issues"] = issues
            X.jdump(res, f"{X.OUT}/x07_{wname}_{fid}.json")
            summary["runs"][f"{wname}/{fid}"] = {
                "issues": issues,
                "R": {mb: {"verdict": r["verdict"], "support": r["support"], "power": res["power"][mb]}
                      for mb, r in res["R"].items()},
                "A": {mb: {"support": r["support"]} for mb, r in res["A"]["by_mb"].items()},
                "alarm_split": res["alarm_split"]["total"]}
            X.log(f"{wname} {fid} written; issues {len(issues)}: {issues}")
    summary["seconds"] = time.time() - t0
    summary["peak_mb"] = X.peak_mb()
    X.jdump(summary, f"{X.OUT}/x07_summary.json")
    X.log(f"done in {summary['seconds']:.0f} s")


if __name__ == "__main__":
    main()
