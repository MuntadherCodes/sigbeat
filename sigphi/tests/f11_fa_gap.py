#!/usr/bin/env python3
"""F11's frozen-threshold alarms against the registered implied false-alarm rate (sigphi/LOG.md, plan of 31 October
2026). Reported only, deciding nothing. Read-only use of ktlib, the frozen model and the confirmatory archive.

    killtest/.venv/bin/python sigphi/tests/f11_fa_gap.py --out sigphi/tests/out/f11-fa-gap

Sub-questions (a)-(e) of the plan; every table is written to <out>/report.md, the per-alarm rows to <out>/alarms.csv
and the numbers to <out>/summary.json. Nothing under killtest/ is written.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import math
import os
import sys
import time

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "killtest"))
from ktlib import config as KC  # noqa: E402
from ktlib.analysis import checks as C  # noqa: E402
from ktlib.analysis import cusum as K  # noqa: E402
from ktlib.analysis import fields as FD  # noqa: E402
from ktlib.analysis import stages as S  # noqa: E402
from ktlib.analysis.curves import Curve  # noqa: E402
from ktlib.analysis.ingest import load_intervals  # noqa: E402
from scipy import stats  # noqa: E402

LN10 = math.log(10.0)
CONF = os.path.join(ROOT, "killtest", "results", "confirm")
WORK = os.path.join(CONF, "work")
TRAIN, TEST, FAULT = [4, 5, 6], [7, 8, 9, 10], 11
STALL_FILES = ["stalls-d4-8.json", "stalls-d8.json", "stalls-d9.json", "stalls-d10.json"]


def utc(t):
    return "" if not np.isfinite(t) else dt.datetime.fromtimestamp(float(t), dt.UTC).strftime("%Y-%m-%d %H:%M:%S")


def md_table(rows, cols):
    out = ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    return "\n".join(out)


def f(x, nd=3):
    if x is None:
        return ""
    if isinstance(x, (bool, np.bool_)):
        return "yes" if x else "no"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    if not np.isfinite(x):
        return "inf" if x > 0 else "-inf"
    return f"{x:,.{nd}f}"


def td_txt(x):
    return "none" if x is None or not np.isfinite(x) else f"{x:,.1f}"


def excursion_spans(phi, k):
    """Onsets (armed and phi >= k), with the row index of the first phi < k after the onset and of the re-arm
    (first phi < k - 1); None when the series ends first."""
    hits = []
    armed = True
    onset = None
    below_k = None
    for i, p in enumerate(np.asarray(phi, float).tolist()):
        if armed and p >= k:
            onset, below_k = i, None
            armed = False
        elif not armed:
            if below_k is None and p < k:
                below_k = i
            if p < k - 1.0:
                hits.append((onset, below_k if below_k is not None else i, i))
                armed = True
                onset = None
    if onset is not None:
        hits.append((onset, below_k, None))
    return hits


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "sigphi", "tests", "out", "f11-fa-gap"))
    ap.add_argument("--config", default=os.path.join(ROOT, "killtest", "config", "confirm.yaml"))
    a = ap.parse_args()
    t_start = time.time()
    os.makedirs(a.out, exist_ok=True)
    cfg = KC.load(a.config)
    model = json.load(open(os.path.join(WORK, "frozen", "model.json")))
    verdict = json.load(open(os.path.join(WORK, "stages", "verdict.json")))
    faults = json.load(open(os.path.join(WORK, "stages", "faults.json")))
    attribution = json.load(open(os.path.join(WORK, "stages", "attribution.json")))
    episodes = [json.loads(l) for l in open(os.path.join(CONF, "faults", "faults.jsonl")) if l.strip()]
    episodes = [e for e in episodes if e.get("event") == "episode"]
    an = cfg["analysis"]
    TARGET = KC.target_arl(cfg)                       # 544,320 intervals per CUSUM
    IPW = KC.intervals_per_week(cfg)                  # 60,480
    BUDGET = float(an["target_fa_per_pair_week"]) / float(an["n_cusums_per_pair"])   # 1/9 per pair-week per CUSUM
    arm = "dedicated"
    summary: dict = {"target_arl": TARGET, "intervals_per_week": IPW, "budget_per_pair_week_per_cusum": BUDGET,
                     "model_sha256": open(os.path.join(WORK, "frozen", "model.sha256")).read().split()[0]}
    rep: list[str] = []
    rep.append("# F11's frozen-threshold alarms against the registered implied false-alarm rate\n")
    rep.append(f"Generated {utc(time.time())} UTC by `sigphi/tests/f11_fa_gap.py`. Reported only, deciding nothing. "
               f"Frozen model SHA-256 `{summary['model_sha256'][:8]}…`; ktlib read only.\n")
    rep.append(f"Budget per CUSUM: `target_arl` = {TARGET:,.0f} intervals = {IPW:,} × {an['n_cusums_per_pair']} / "
               f"{an['target_fa_per_pair_week']} → {BUDGET:.4f} alarms per monitor–target pair per week per CUSUM "
               f"(one per {1 / BUDGET:.0f} pair-weeks).\n")

    # ------------------------------------------------------------------ data
    ad = C.ArmData(WORK, cfg, arm, days=sorted(set(TRAIN) | set(TEST) | {FAULT}))
    fm = model["arms"][arm]["F11"]
    v = next(x for x in FD.registry()["F11"] if x.name == fm["variant"])
    part = v.parts[0]
    pm = fm["parts"][part.name]
    F = C.part_frame(ad, v, part, fm.get("coef"))
    ps = C.PartSet(F, v.kind, cfg, TRAIN, sorted(set(TRAIN) | set(TEST) | {FAULT}), peer=v.peer, scope=v.scope,
                   floor_rate=pm.get("floor_rate", 0.0))
    for u in list(ps.units):
        ps.point[u] = Curve.from_dict(pm["units"][u]["curve"])
    E = ps.residuals(ps.point, winsorise=False)       # expected counts mu0 per row
    models = {u: K.model_from_dict(d["model"]) for u, d in pm["units"].items()}
    nodes = sorted(ps.units)
    iv = {n: load_intervals(WORK, n).set_index("g") for n in nodes}
    for n in nodes:
        for c in ("in_repair", "hot_any", "transient", "excluded", "idle"):
            iv[n][c] = iv[n][c].astype(str).str.lower().isin(["true", "1", "1.0"])

    def series(u, days):
        """Rows of unit u on the given days (sorted by g) and the deployed CUSUM from G = 0 at the first row."""
        U = ps.units[u]
        m = models[u]
        sel = np.isin(U.day, days)
        ok = np.isfinite(E[u]) & (U.bin >= 0)
        ell = K.count_increments(U.n[sel], E[u][sel], ok[sel], m)
        path = K.cusum_path(ell)
        return dict(g=U.g[sel], day=U.day[sel], bin=U.bin[sel], n=U.n[sel], w=U.w[sel], mu0=E[u][sel], ell=ell,
                    path=path, phi=path / LN10, k=m.h / LN10, h=m.h, h0=m.h0, exposure=int(np.isfinite(ell).sum()))

    # stall windows (the 24 October deviation's rule: an interval overlapping a window)
    wins = []
    for fn in STALL_FILES:
        d = json.load(open(os.path.join(CONF, "stalls", fn)))
        wins += [(w["open"], w["close"]) for w in d["windows"]]
    wins = sorted(set(wins))

    def in_windows(t0, t1):
        hit = np.zeros(len(t0), bool)
        for o, c in wins:
            hit |= (t0 < c) & (t1 > o)
        return hit

    # ------------------------------------------------------------------ (a) what the 518 are
    rep.append("## (a) What the 518 count, over which intervals, per node\n")
    rep.append("An alarm is an **onset**: `cusum.excursions(phi, k)` fires when φ ≥ k while armed and re-arms once φ < k − 1 "
               "(`cusum.py:394`). Exposure: rows of the verdict's false-alarm set (`fa_set = ok ∧ ¬excluded`, days 7–10; "
               "the transient and repair intervals stay in it) with a finite increment (valid field, load bin ≥ 0). "
               "The CUSUM runs from G = 0 at the first row of day 7 through day 10, as `judge_field` runs it.\n")
    test = {u: series(u, TEST) for u in nodes}
    rows = []
    tot = dict(alarms=0, exposure=0, in_S=0, ge_k=0, verdict=0)
    per_day = {d: dict(alarms=0, exposure=0) for d in TEST}
    alarm_rows = []
    for u in nodes:
        s = test[u]
        spans = excursion_spans(s["phi"], s["k"])
        al = [sp[0] for sp in spans]
        n_rows = len(s["phi"])
        in_S = sum(((sp[2] if sp[2] is not None else n_rows) - sp[0]) for sp in spans)
        ge_k = int((s["phi"] >= s["k"]).sum())
        vj = verdict["arms"][arm]["fields"]["F11"]["parts"]["F11"]["fa"]["per_unit_test"][u]
        rows.append({"node": u, "k": f(s["k"], 2), "alarms (onsets)": len(al), "verdict.json frozen_alarms": vj["frozen_alarms"],
                     "exposure": f(s["exposure"]), "verdict.json exposure": f(vj["exposure"]),
                     "rows in state S": f(in_S), "rows with φ ≥ k": f(ge_k),
                     "per day": " / ".join(str(int(np.isin(s["day"][al], [d]).sum())) for d in TEST)})
        tot["alarms"] += len(al); tot["exposure"] += s["exposure"]; tot["in_S"] += in_S; tot["ge_k"] += ge_k
        tot["verdict"] += vj["frozen_alarms"]
        for d in TEST:
            per_day[d]["alarms"] += int(np.isin(s["day"][al], [d]).sum())
            per_day[d]["exposure"] += int((np.isfinite(s["ell"]) & (s["day"] == d)).sum())
        tt = iv[u].reindex(s["g"])
        t0, t1 = tt["t0"].to_numpy(float), tt["t1"].to_numpy(float)
        stall = in_windows(t0, t1)
        for (i, j_k, j_re) in spans:
            g0 = int(s["g"][i])
            r = tt.iloc[i]
            # compaction inside the excursion (onset to re-arm, or to the end)
            jj = j_re if j_re is not None else n_rows
            cp_in_exc = bool((tt["d_j_cp_bytes"].iloc[i:max(jj, i + 1)].fillna(0) > 0).any())
            alarm_rows.append({
                "node": u, "g": g0, "day": int(s["day"][i]), "t0_utc": utc(t0[i]), "hour_utc": int(utc(t0[i])[11:13]) if np.isfinite(t0[i]) else -1,
                "seq": int(r["seq"]) if pd.notna(r["seq"]) else -1, "seg": r["seg"], "phase": r["phase"] if pd.notna(r["phase"]) else "",
                "level_pct": float(r["level_pct"]) if pd.notna(r["level_pct"]) else np.nan, "mix": r["mix"],
                "bin": int(s["bin"][i]), "in_repair": bool(r["in_repair"]), "hot_any": bool(r["hot_any"]),
                "transient": bool(r["transient"]), "stall_window": bool(stall[i]),
                "s_since_step": float(t0[i] - float(r["step_start"])) if pd.notna(r["step_start"]) else np.nan,
                "cp_bytes_onset": float(r["d_j_cp_bytes"]) if pd.notna(r["d_j_cp_bytes"]) else 0.0,
                "cp_completed_onset": float(r["d_j_cp_completed"]) if pd.notna(r["d_j_cp_completed"]) else 0.0,
                "cp_pending_onset": float(r["j_cp_pending"]) if pd.notna(r["j_cp_pending"]) else 0.0,
                "cp_active_in_excursion": cp_in_exc,
                "n": float(s["n"][i]), "w": float(s["w"][i]), "mu0": float(s["mu0"][i]), "ell": float(s["ell"][i]),
                "phi_onset": float(s["phi"][i]), "phi_before": float(s["phi"][i - 1]) if i > 0 else 0.0,
                "k": float(s["k"]),
                "rows_to_below_k": (j_k - i) if j_k is not None else None,
                "rows_to_rearm": (j_re - i) if j_re is not None else None,
                "s_to_rearm": float((s["g"][j_re] - s["g"][i]) * 10.0) if j_re is not None else None,
                "s_to_below_k": float((s["g"][j_k] - s["g"][i]) * 10.0) if j_k is not None else None,
                "single_interval": bool(s["ell"][i] >= s["h"]),       # one interval's increment alone crossed h
                "peak_phi": float(np.nanmax(s["phi"][i:max(jj, i + 1)])),
            })
    rep.append(md_table(rows, ["node", "k", "alarms (onsets)", "verdict.json frozen_alarms", "exposure", "verdict.json exposure",
                               "rows in state S", "rows with φ ≥ k", "per day"]))
    rep.append(f"\nTotal: **{tot['alarms']} onsets** (verdict.json: {tot['verdict']}) over **{tot['exposure']:,} exposure "
               f"intervals**; {tot['in_S']:,} rows in state S ({100 * tot['in_S'] / tot['exposure']:.2f} % of the exposure), "
               f"{tot['ge_k']:,} rows with φ ≥ k ({100 * tot['ge_k'] / tot['exposure']:.2f} %). Per day (7/8/9/10): "
               + ", ".join(f"day {d}: {per_day[d]['alarms']} alarms in {per_day[d]['exposure']:,} intervals" for d in TEST) + ".\n")
    summary["a"] = {"alarms": tot["alarms"], "verdict_alarms": tot["verdict"], "exposure": tot["exposure"],
                    "rows_in_S": tot["in_S"], "rows_ge_k": tot["ge_k"], "per_node": rows, "per_day": per_day}
    A = pd.DataFrame(alarm_rows)
    A.to_csv(os.path.join(a.out, "alarms.csv"), index=False)
    assert tot["alarms"] == tot["verdict"], "the recomputation does not reproduce verdict.json"

    # ------------------------------------------------------------------ (b) empirical rate vs budget vs implied
    rep.append("## (b) Empirical false-alarm rate at the frozen threshold, against the budget and the implied rate\n")
    rep.append("F11 is one CUSUM per node; every monitor computes it from the same signature, so the rate per monitor–target "
               "pair equals the rate per node. LINKR is one CUSUM per link (30 pairs). Rate per pair-week = alarms / exposure "
               f"× {IPW:,}.\n")
    brows = []
    for fid, label in (("F11", "F11 (node, 6 CUSUMs)"), ("LINKR", "LINKR (link, 30 CUSUMs)")):
        fa = verdict["arms"][arm]["fields"][fid]["parts"][fid]["fa"]
        al = sum(x["frozen_alarms"] for x in fa["per_unit_test"].values())
        ex = sum(x["exposure"] for x in fa["per_unit_test"].values())
        rate_wk = al / ex * IPW
        implied = fa["implied_factor"]
        brows.append({"field": label, "alarms": al, "exposure": f(ex),
                      "empirical per pair-week": f(rate_wk, 2), "budget per pair-week": f(BUDGET, 4),
                      "empirical / budget": f(rate_wk / BUDGET, 0), "implied factor (verdict)": f(implied, 3),
                      "implied per pair-week": f(implied * BUDGET, 5),
                      "alarms the implied rate predicts over this exposure": f(implied * ex / TARGET, 3),
                      "empirical / implied": f((rate_wk / BUDGET) / implied, 0),
                      "k = 2 ratio test/ref (ub, line)": f"{fa['ratio_k2']:.3f} ({fa['ratio_k2_ub']:.3f}, {fa['ratio_go_line']:.3f})",
                      "status": fa["status"]})
        summary.setdefault("b", {})[fid] = {"alarms": al, "exposure": ex, "per_pair_week": rate_wk,
                                             "factor_vs_budget": rate_wk / BUDGET, "implied_factor": implied,
                                             "implied_alarms": implied * ex / TARGET}
    rep.append(md_table(brows, ["field", "alarms", "exposure", "empirical per pair-week", "budget per pair-week", "empirical / budget",
                                "implied factor (verdict)", "implied per pair-week", "alarms the implied rate predicts over this exposure",
                                "empirical / implied", "k = 2 ratio test/ref (ub, line)", "status"]))
    rep.append("")

    # ------------------------------------------------------------------ (c) how the implied rate was computed
    rep.append("## (c) How the implied rate was computed, and why it differs from the empirical rate\n")
    jc = verdict["arms"][arm]["fields"]["F11"]["parts"]["F11"]["counts"]
    r_hi, r_lo, r_pt = jc.get("hi"), jc.get("lo"), jc.get("ratio", jc.get("point"))
    rep.append("`stages.judge_field` (`stages.py:757`) calls `checks.implied_factor(ps, E, knee, models, cfg, target, 1.0, r_go_c)` "
               "with `r_go_c = jc['hi']`, the **upper bound of the count check's rate ratio R**. For a count field the function "
               "(`checks.py:752–755`) is `m.rate(h, ratio) × target` per unit, time-weighted: the false-alarm rate of the "
               "negative-binomial CUSUM **Markov chain** (`arl_count`) at the frozen `h`, with the frozen `mu0` per load bin, "
               "the frozen `size`, counts drawn as NB(mean = ratio × mu0, size) independently interval by interval. No observed "
               "excursion, no observed count enters it except through R (the ratio of observed to expected counts summed over "
               "the test days).\n")
    crow = []
    wts, rates, rates1, rates0 = [], [], [], []
    for u in nodes:
        m = models[u]
        n_fin = int(np.isfinite(E[u][np.isin(ps.units[u].day, TEST)]).sum())
        r_h = m.rate(m.h, r_hi) * TARGET
        r_1 = m.rate(m.h, 1.0) * TARGET
        r_h0 = m.rate(m.h0, 1.0) * TARGET
        rates.append(r_h); rates1.append(r_1); rates0.append(r_h0); wts.append(n_fin)
        imp_v = verdict["arms"][arm]["fields"]["F11"]["parts"]["F11"]["fa"]["implied_per_unit"][u]
        crow.append({"node": u, "size": f(m.size, 2), "h0": f(m.h0, 3), "h = 1.27 h0": f(m.h, 3), "k = h/ln10": f(m.h / LN10, 3),
                     f"rate(h, R = {r_hi:.3f}) × T": f(r_h, 4), "verdict implied_per_unit": f(imp_v, 4),
                     "rate(h, 1) × T": f(r_1, 4), "rate(h0, 1) × T": f(r_h0, 4)})
    pooled = float(np.average(rates, weights=wts))
    rep.append(md_table(crow, ["node", "size", "h0", "h = 1.27 h0", "k = h/ln10", f"rate(h, R = {r_hi:.3f}) × T", "verdict implied_per_unit",
                               "rate(h, 1) × T", "rate(h0, 1) × T"]))
    rep.append(f"\nTime-weighted mean: **{pooled:.4f}** (verdict.json `implied_factor` "
               f"{verdict['arms'][arm]['fields']['F11']['parts']['F11']['fa']['implied_factor']:.4f}); at R = 1 it is "
               f"{np.average(rates1, weights=wts):.4f}, and at `h0` (solved for exactly 1.0 by construction) {np.average(rates0, weights=wts):.4f}. "
               f"The count check's R: point {r_pt}, bounds [{r_lo}, {r_hi}].\n")
    summary["c"] = {"implied_reproduced": pooled, "R_hi": r_hi, "R_lo": r_lo, "per_unit": crow}

    # the model's own cross-check written at the freeze (reference day 6)
    rep.append("### The model's own cross-check at the freeze (reference day 6, written into the model as `ref`)\n")
    xr = []
    for u in nodes:
        ex = pm["ref"]["excursions"][u]
        pr = pm["ref"]["predicted_excursions"][u]
        xr.append({"node": u, "exposure day 6": f(ex["exposure"]), "k = 2 observed": ex["k2"], "k = 2 predicted": f(pr["k2"], 1),
                   "k = 3 observed": ex["k3"], "k = 3 predicted": f(pr["k3"], 2), "frozen alarms observed": ex["frozen_alarms"],
                   "frozen alarms predicted": f(models[u].rate(models[u].h, 1.0) * ex["exposure"], 4)})
    rep.append(md_table(xr, ["node", "exposure day 6", "k = 2 observed", "k = 2 predicted", "k = 3 observed", "k = 3 predicted",
                             "frozen alarms observed", "frozen alarms predicted"]))
    k2o = sum(pm["ref"]["excursions"][u]["k2"] for u in nodes); k2p = sum(pm["ref"]["predicted_excursions"][u]["k2"] for u in nodes)
    k3o = sum(pm["ref"]["excursions"][u]["k3"] for u in nodes); k3p = sum(pm["ref"]["predicted_excursions"][u]["k3"] for u in nodes)
    fro = sum(pm["ref"]["excursions"][u]["frozen_alarms"] for u in nodes)
    frp = sum(models[u].rate(models[u].h, 1.0) * pm["ref"]["excursions"][u]["exposure"] for u in nodes)
    rep.append(f"\nSummed: k = 2 observed {k2o} vs predicted {k2p:.1f} ({k2o / k2p:.1f}×); k = 3 observed {k3o} vs predicted {k3p:.1f} "
               f"({k3o / k3p:.0f}×); frozen-threshold alarms observed {fro} vs predicted {frp:.4f} ({fro / frp:,.0f}×). The model "
               f"under-predicted the reference day's own excursions before any test day was opened; the implied-rate check "
               f"does not read this cross-check.\n")
    summary["c"]["ref_crosscheck"] = {"k2_obs": k2o, "k2_pred": k2p, "k3_obs": k3o, "k3_pred": k3p, "frozen_obs": fro, "frozen_pred": frp}

    # dispersion and tails on the test days
    rep.append("### What the test days' counts look like against the frozen negative binomial\n")
    drow = []
    for u in nodes:
        s = test[u]
        m = models[u]
        okr = np.isfinite(s["ell"])
        n, mu = s["n"][okr], np.maximum(s["mu0"][okr], m.mu_min)      # the LLR's floor, as count_increments applies it
        var_nb = mu + mu * mu / m.size
        pearson = float(np.mean((n - mu) ** 2 / var_nb))
        inv = float(np.sum((n - mu) ** 2 - n) / np.sum(mu * mu))
        size_hat = 1.0 / inv if inv > 1e-9 else float("inf")
        p_nb = m.size / (m.size + mu)
        # exceedance of n >= r0 mu0 and n >= 10 mu0 on rows with mu0 >= 2 (where a multiple means something): observed vs NB
        big = mu >= 2.0
        thr3 = np.ceil(3.0 * mu[big]); thr10 = np.ceil(10.0 * mu[big])
        obs3 = float(np.mean(n[big] >= thr3)); obs10 = float(np.mean(n[big] >= thr10))
        pred3 = float(np.mean(stats.nbinom.sf(thr3 - 1, m.size, p_nb[big]))); pred10 = float(np.mean(stats.nbinom.sf(thr10 - 1, m.size, p_nb[big])))
        # the model's predicted number of intervals whose single increment reaches h, against the observed number
        from ktlib.analysis.chains import count_increment
        Acoef, Bcoef = count_increment(mu, m.r0, m.size)
        n_h = np.ceil((m.h - Bcoef) / Acoef)
        pred_single = float(np.sum(stats.nbinom.sf(n_h - 1, m.size, p_nb)))
        # lag-1 autocorrelation of the Pearson residual (the chain assumes independence)
        z = (n - mu) / np.sqrt(var_nb)
        ac1 = float(np.corrcoef(z[:-1], z[1:])[0, 1]) if len(z) > 2 else float("nan")
        single = int((s["ell"][okr] >= m.h).sum())
        drow.append({"node": u, "frozen size": f(m.size, 1), "moment size, days 7–10": f(size_hat, 1), "Pearson dispersion": f(pearson, 2),
                     "mean n": f(float(n.mean()), 2), "mean μ0": f(float(mu.mean()), 2), "max n": int(n.max()),
                     "rows μ0 ≥ 2": f(int(big.sum())), "share n ≥ 3 μ0: observed": f"{100 * obs3:.2f} %", "NB predicts": f"{100 * pred3:.3f} %",
                     "share n ≥ 10 μ0: observed": f"{100 * obs10:.3f} %", "NB predicts ": f"{100 * pred10:.5f} %",
                     "lag-1 autocorrelation": f(ac1, 3), "intervals whose single increment ≥ h": single,
                     "NB predicts such intervals": f(pred_single, 3),
                     "largest single increment / h": f(float(np.nanmax(s["ell"]) / m.h), 2)})
    rep.append(md_table(drow, ["node", "frozen size", "moment size, days 7–10", "Pearson dispersion", "mean n", "mean μ0", "max n", "rows μ0 ≥ 2",
                               "share n ≥ 3 μ0: observed", "NB predicts", "share n ≥ 10 μ0: observed", "NB predicts ",
                               "lag-1 autocorrelation", "intervals whose single increment ≥ h", "NB predicts such intervals", "largest single increment / h"]))
    rep.append("\n`size` is the NB dispersion the freeze fitted by moments on days 4–5 (`CountFitter`, `curves.py:375–377`): variance = μ + μ²/size. "
               "The moment estimate on days 7–10 and the Pearson dispersion say how much more the test days' counts spread than "
               "the model; the exceedance shares (rows with μ0 ≥ 2) say how often a 10-s interval carries three or ten times its expected "
               "retransmits, against what the model gives such bursts. The 'single increment ≥ h' column counts intervals whose "
               "own log-likelihood ratio exceeds the frozen threshold, so the alarm needs no accumulation at all.\n")
    summary["c"]["dispersion"] = drow

    # ------------------------------------------------------------------ (d) when the alarms happen
    rep.append("## (d) When the alarms happen\n")
    # exposure frames for rates per category
    EX = []
    for u in nodes:
        s = test[u]
        tt = iv[u].reindex(s["g"])
        okr = np.isfinite(s["ell"])
        d = pd.DataFrame({"node": u, "g": s["g"], "day": s["day"], "level_pct": tt["level_pct"].to_numpy(float),
                          "seg": tt["seg"].to_numpy(), "in_repair": tt["in_repair"].to_numpy(bool), "hot_any": tt["hot_any"].to_numpy(bool),
                          "transient": tt["transient"].to_numpy(bool),
                          "s_since_step": tt["t0"].to_numpy(float) - tt["step_start"].to_numpy(float),
                          "usable": tt["usable"].astype(str).str.lower().isin(["true", "1", "1.0"]).to_numpy(bool),
                          "cp_active": (tt["d_j_cp_bytes"].fillna(0).to_numpy(float) > 0),
                          "cp_pending": (tt["j_cp_pending"].fillna(0).to_numpy(float) > 0),
                          "stall": in_windows(tt["t0"].to_numpy(float), tt["t1"].to_numpy(float)),
                          "hour": pd.to_datetime(tt["t0"].to_numpy(float), unit="s").hour,
                          "bin": s["bin"]})[okr]
        EX.append(d)
    EX = pd.concat(EX, ignore_index=True)
    A["stall"] = A["stall_window"]
    A["hour"] = A["hour_utc"]
    A["cp_active"] = A["cp_bytes_onset"] > 0
    A["cp_pending"] = A["cp_pending_onset"] > 0

    def by(col, label, order=None):
        ex = EX.groupby(col).size()
        al = A.groupby(col).size()
        keys = order if order is not None else sorted(set(ex.index) | set(al.index), key=lambda x: (str(type(x)), x))
        out = []
        for kx in keys:
            e, n_al = int(ex.get(kx, 0)), int(al.get(kx, 0))
            out.append({label: kx, "alarms": n_al, "exposure": f(e), "alarms per 1,000 intervals": f(1000 * n_al / e, 2) if e else "",
                        "share of alarms": f"{100 * n_al / len(A):.1f} %", "share of exposure": f"{100 * e / len(EX):.1f} %"})
        return out
    overall = 1000 * len(A) / len(EX)
    rep.append(f"Overall: {len(A)} alarms per {len(EX):,} exposure intervals = **{overall:.2f} per 1,000 intervals**.\n")
    rep.append("### By load level of the step (`level_pct`)\n")
    lv = by("level_pct", "level_pct", order=sorted(EX["level_pct"].dropna().unique()))
    rep.append(md_table(lv, ["level_pct", "alarms", "exposure", "alarms per 1,000 intervals", "share of alarms", "share of exposure"]))
    rep.append("\n### By load bin of the interval (the model's bins, 0 = 5 % … 10 = 95 %)\n")
    rep.append(md_table(by("bin", "bin", order=sorted(EX["bin"].unique())), ["bin", "alarms", "exposure", "alarms per 1,000 intervals", "share of alarms", "share of exposure"]))
    rep.append("\n### By schedule segment\n")
    rep.append(md_table(by("seg", "seg"), ["seg", "alarms", "exposure", "alarms per 1,000 intervals", "share of alarms", "share of exposure"]))
    rep.append("\n### Flags at the onset interval\n")
    frow = []
    for col, label in (("stall", "inside a load-generator stall window"), ("cp_active", "compaction active (bytes compacted > 0 in the interval)"),
                       ("cp_pending", "compactions pending (`j_cp_pending` > 0)"), ("in_repair", "inside the repair step"),
                       ("hot_any", "hotspot interval"), ("transient", "step transient (first 60 s)")):
        e_in, e_out = int(EX[col].sum()), int((~EX[col]).sum())
        a_in, a_out = int(A[col].sum()), int((~A[col]).sum())
        frow.append({"flag": label, "alarms in / out": f"{a_in} / {a_out}", "exposure in / out": f"{e_in:,} / {e_out:,}",
                     "rate in (per 1,000)": f(1000 * a_in / e_in, 2) if e_in else "", "rate out (per 1,000)": f(1000 * a_out / e_out, 2) if e_out else "",
                     "relative rate": f((a_in / e_in) / (a_out / e_out), 1) if e_in and a_out else ""})
    cp_exc = int(A["cp_active_in_excursion"].sum())
    rep.append(md_table(frow, ["flag", "alarms in / out", "exposure in / out", "rate in (per 1,000)", "rate out (per 1,000)", "relative rate"]))
    rep.append(f"\nCompaction active at some interval between the onset and the re-arm: {cp_exc} of {len(A)} alarms "
               f"(the excursion window itself makes this likelier; the onset-interval row above is the fair comparison). "
               f"The stall analysis of 24 October counted {int(A['stall_window'].sum())} alarms in windows against its 53 "
               f"(`stalls/alarms-d7-10.txt`).\n")
    rep.append("### By seconds since the start of the load step (the step transient is the first 60 s; `usable` excludes it, `fa_set` keeps it)\n")
    edges = [0, 10, 20, 30, 40, 50, 60, 120, 300, 1e9]
    labels = ["0–10 s", "10–20 s", "20–30 s", "30–40 s", "40–50 s", "50–60 s", "60–120 s", "120–300 s", "> 300 s"]
    EX["since"] = pd.cut(EX["s_since_step"], edges, right=False, labels=labels)
    A["since"] = pd.cut(A["s_since_step"], edges, right=False, labels=labels)
    rep.append(md_table(by("since", "seconds since step start", order=labels), ["seconds since step start", "alarms", "exposure", "alarms per 1,000 intervals", "share of alarms", "share of exposure"]))
    # the same CUSUM run on the usable rows only (transients out), days 7-10
    us_alarms, us_exposure = 0, 0
    for u in nodes:
        s = test[u]
        tt = iv[u].reindex(s["g"])
        usable = tt["usable"].astype(str).str.lower().isin(["true", "1", "1.0"]).to_numpy(bool)
        ell_u = np.where(usable, s["ell"], np.nan)
        phi_u = K.cusum_path(ell_u) / LN10
        us_alarms += len(K.excursions(phi_u, s["k"])); us_exposure += int(np.isfinite(ell_u).sum())
    tr_on = int(A["transient"].sum())
    rep.append(f"\n{tr_on} of {len(A)} onsets ({100 * tr_on / len(A):.0f} %) fall in the first 60 s after a load step, which hold "
               f"{100 * EX['transient'].mean():.1f} % of the exposure. The frozen curves and the NB `size` were fitted on `usable` "
               f"rows only (`PartSet`: `tr_mask = day ∈ train ∧ usable ∧ valid`), which exclude these transients, while the "
               f"false-alarm set (`fa_set = ok ∧ ¬excluded`) keeps them. The same frozen CUSUM run on the usable rows alone over "
               f"days 7–10 gives **{us_alarms} alarms over {us_exposure:,} intervals** ({us_alarms / us_exposure * IPW:.1f} per CUSUM-week, "
               f"{us_alarms / us_exposure * IPW / BUDGET:,.0f}× the budget) — still far above the budget, so the transients are the "
               f"largest single cluster but not the whole gap.\n")
    extra_d = {"transient_onsets": tr_on, "usable_only_alarms_7_10": us_alarms, "usable_only_exposure_7_10": us_exposure}
    rep.append("\n### How long the alarms last\n")
    dur = A["rows_to_rearm"].dropna().to_numpy(float)
    durk = A["rows_to_below_k"].dropna().to_numpy(float)
    secs = A["s_to_rearm"].dropna().to_numpy(float)
    rep.append(md_table([
        {"measure": "rows from onset to re-arm (φ < k − 1)", "n": len(dur), "median": f(np.median(dur), 0), "p90": f(np.percentile(dur, 90), 0), "max": f(dur.max(), 0),
         "share = 1 row": f"{100 * np.mean(dur <= 1):.1f} %", "share ≤ 3 rows": f"{100 * np.mean(dur <= 3):.1f} %", "share > 60 rows (10 min)": f"{100 * np.mean(dur > 60):.1f} %"},
        {"measure": "rows from onset to the first φ < k", "n": len(durk), "median": f(np.median(durk), 0), "p90": f(np.percentile(durk, 90), 0), "max": f(durk.max(), 0),
         "share = 1 row": f"{100 * np.mean(durk <= 1):.1f} %", "share ≤ 3 rows": f"{100 * np.mean(durk <= 3):.1f} %", "share > 60 rows (10 min)": f"{100 * np.mean(durk > 60):.1f} %"},
        {"measure": "wall seconds from onset to re-arm (g difference × 10)", "n": len(secs), "median": f(np.median(secs), 0), "p90": f(np.percentile(secs, 90), 0), "max": f(secs.max(), 0),
         "share = 1 row": "", "share ≤ 3 rows": "", "share > 60 rows (10 min)": ""},
    ], ["measure", "n", "median", "p90", "max", "share = 1 row", "share ≤ 3 rows", "share > 60 rows (10 min)"]))
    unres = int(A["rows_to_rearm"].isna().sum())
    single = int(A["single_interval"].sum())
    rep.append(f"\n{unres} excursion(s) had not re-armed when the series ended. **{single} of {len(A)} alarms ({100 * single / len(A):.0f} %) "
               f"were crossed by a single interval's increment** (ℓ ≥ h on the onset interval): the onset interval alone carried "
               f"a burst of retransmits large enough to clear the threshold from any starting level. Median n at onset "
               f"{A['n'].median():.0f} against median μ0 {A['mu0'].median():.1f} (ratio of medians {A['n'].median() / A['mu0'].median():.0f}×); "
               f"median φ at onset {A['phi_onset'].median():.1f} against k ≈ 6.1; median φ one row before {A['phi_before'].median():.2f}.\n")
    summary["d"] = {"overall_per_1000": overall, "by_level": lv, "flags": frow, "duration_rows_median": float(np.median(dur)),
                    "duration_rows_p90": float(np.percentile(dur, 90)), "single_interval_alarms": single, "stall_alarms": int(A["stall_window"].sum()),
                    "cp_active_onset": int(A["cp_active"].sum()), "cp_active_in_excursion": cp_exc, **extra_d}

    # ------------------------------------------------------------------ (e) a threshold meeting the budget on days 4-6
    rep.append("## (e) For information only: the threshold that meets the budget empirically on the training days\n")
    train = {u: series(u, TRAIN) for u in nodes}
    ex46 = sum(train[u]["exposure"] for u in nodes)
    allowed = math.floor(ex46 / TARGET)
    rep.append(f"Procedure of SPEC §3.4 for `stale.k`, applied to F11: exposure on days 4–6 over the six nodes {ex46:,} intervals; "
               f"budget × exposure = {ex46 / TARGET:.3f} → floored, **{allowed} excursion(s) allowed**. The smallest k in steps of 0.1 "
               f"whose excursion count (hysteresis k − 1) over the six nodes does not exceed that:\n")
    def count_at(k):
        return int(sum(len(K.excursions(train[u]["phi"], float(k))) for u in nodes))
    maxphi_all = max(float(np.nanmax(train[u]["phi"])) for u in nodes)
    ks = np.arange(2.0, math.ceil(maxphi_all) + 2.0, 1.0)
    counts = np.array([count_at(k) for k in ks])
    # zero excursions iff k > the largest training phi: the smallest multiple of 0.1 above it
    k_star = round(math.floor(maxphi_all * 10.0 + 1e-9) / 10.0 + 0.1, 1)
    assert count_at(k_star) <= allowed and count_at(k_star - 0.1) > allowed
    # one excursion allowed: coarse bracket, then steps of 0.1
    kc = float(ks[np.argmax(counts <= 1)]) if (counts <= 1).any() else k_star
    fine = np.round(np.arange(max(2.0, kc - 1.0), kc + 0.0001, 0.1), 1)
    k_one = next((float(k) for k in fine if count_at(k) <= 1), kc)
    maxphi = {u: float(np.nanmax(train[u]["phi"])) for u in nodes}
    frozen_k = {u: train[u]["k"] for u in nodes}
    tr_alarms = {u: len(K.excursions(train[u]["phi"], train[u]["k"])) for u in nodes}
    erow = [{"node": u, "frozen k": f(frozen_k[u], 2), "alarms at frozen k, days 4–6": tr_alarms[u], "largest φ on days 4–6": f(maxphi[u], 2),
             "exposure days 4–6": f(train[u]["exposure"])} for u in nodes]
    rep.append(md_table(erow, ["node", "frozen k", "alarms at frozen k, days 4–6", "largest φ on days 4–6", "exposure days 4–6"]))
    rep.append(f"\n**k\\* = {k_star:.1f}** (zero excursions on days 4–6; the largest training φ over the six nodes is "
               f"{max(maxphi.values()):.2f}). With one excursion allowed the threshold would be {k_one:.1f}. At the frozen k (≈ 6.1) the "
               f"training days themselves show {sum(tr_alarms.values())} alarms over {ex46:,} intervals "
               f"({sum(tr_alarms.values()) / ex46 * IPW:.0f} per CUSUM-week, {sum(tr_alarms.values()) / ex46 * IPW / BUDGET:,.0f}× the budget).\n")
    top = []
    for u in nodes:
        s = train[u]
        tt = iv[u].reindex(s["g"])
        st = in_windows(tt["t0"].to_numpy(float), tt["t1"].to_numpy(float))
        for (i, j_k, j_re) in excursion_spans(s["phi"], s["k"]):
            jj = j_re if j_re is not None else len(s["phi"])
            pk = int(i + np.nanargmax(s["phi"][i:max(jj, i + 1)]))
            top.append({"node": u, "day": int(s["day"][i]), "onset (UTC)": utc(float(tt["t0"].iloc[i])), "peak φ": float(s["phi"][pk]),
                        "rows to re-arm": (j_re - i) if j_re is not None else None, "seg": tt["seg"].iloc[i],
                        "s since step": f(float(tt["t0"].iloc[i] - tt["step_start"].iloc[i]), 0), "level_pct": tt["level_pct"].iloc[i],
                        "stall window": bool(st[i]), "n at onset": int(s["n"][i]), "μ0 at onset": f(float(s["mu0"][i]), 1), "largest n in excursion": int(np.nanmax(s["n"][i:max(jj, i + 1)]))})
    top = sorted(top, key=lambda r: -r["peak φ"])[:8]
    for r in top:
        r["peak φ"] = f(r["peak φ"], 1)
    rep.append("The eight largest training-day excursions at the frozen k (they set k\*):\n")
    rep.append(md_table(top, ["node", "day", "onset (UTC)", "peak φ", "rows to re-arm", "seg", "s since step", "level_pct", "stall window", "n at onset", "μ0 at onset", "largest n in excursion"]))
    top_train = top
    rep.append("\nExcursions on days 4–6 by k (summed over the six nodes):\n")
    grid = [{"k": f"{k:.0f}", "excursions days 4–6": int(c)} for k, c in zip(ks, counts) if k <= 20 or k % 10 == 0 or c <= 1]
    rep.append(md_table(grid, ["k", "excursions days 4–6"]))
    # alarms on days 7-10 at k*
    rows_e = []
    tot_e = 0
    stall_e = 0
    for u in nodes:
        s = test[u]
        al = K.excursions(s["phi"], k_star)
        tt = iv[u].reindex(s["g"])
        st = in_windows(tt["t0"].to_numpy(float), tt["t1"].to_numpy(float))
        n_al = len(al); tot_e += n_al; stall_e += int(st[al].sum())
        rows_e.append({"node": u, "alarms at frozen k (days 7–10)": len(K.excursions(s["phi"], s["k"])), f"alarms at k* = {k_star:.1f}": n_al,
                       "of which in stall windows": int(st[al].sum()), "exposure": f(s["exposure"])})
    rep.append(f"\n### Alarms on days 7–10 at k\\* = {k_star:.1f}\n")
    rep.append(md_table(rows_e, ["node", "alarms at frozen k (days 7–10)", f"alarms at k* = {k_star:.1f}", "of which in stall windows", "exposure"]))
    rep.append(f"\nTotal {tot_e} alarms ({tot_e / tot['exposure'] * IPW:.2f} per CUSUM-week, {tot_e / tot['exposure'] * IPW / BUDGET:,.0f}× the budget; "
               f"{stall_e} in stall windows). The budget over this exposure allows {tot['exposure'] / TARGET:.2f} alarms.\n")
    summary["e"] = {"exposure_4_6": ex46, "allowed": allowed, "k_star": k_star, "k_one_excursion": k_one, "max_phi_train": maxphi, "largest_training_excursions": top_train,
                    "train_alarms_frozen_k": tr_alarms, "test_alarms_at_k_star": tot_e, "test_alarms_at_k_star_in_stall": stall_e}

    # fault day at the frozen threshold and at k*
    rep.append(f"\n### The 22 fault episodes: F11's detection time and the resource named, frozen k against k\\* = {k_star:.1f}\n")
    rep.append("F11's `td_unit` recomputed exactly as `stages._fault_field` does (CUSUM from G = 0 at the episode's baseline start, "
               "T_D = first crossing after onset by a CUSUM below threshold at onset, censored at 900 s; `max_excess_phi` over the "
               "fault window), first at the frozen `h` (checked against `faults.json`), then at `h = k* ln 10`. The episode's T_D "
               "(judged fields; any field) and the named resource follow `_episode_td` and `stage_attribution` with F11's record "
               "replaced and every other field's as frozen.\n")
    at = an["attribution"]
    res_of = {fx: r for r, fs in at["resources"].items() for fx in fs}
    margin = float(at["margin"])
    day11 = {u: series(u, [FAULT]) for u in nodes}

    def fault_field_f11(u, win, h):
        s = day11[u]
        t = s["g"] * 10.0
        idx = np.flatnonzero(t >= win["base"][0])
        sl = slice(idx[0], None)
        ell = s["ell"][sl]
        path = K.cusum_path(ell)
        tt = t[sl]
        after = np.flatnonzero((tt + 10.0 > win["onset"]) & (path >= h))
        td = float(tt[after[0]] + 10.0 - win["onset"]) if len(after) else float("inf")
        pre = np.flatnonzero(tt + 10.0 <= win["onset"])
        at_onset = bool(len(pre) and path[pre[-1]] >= h)
        infw = (tt + 10.0 > win["onset"]) & (tt < win["end"])
        exc = float((path[infw].max() - h) / LN10) if infw.any() else float("nan")
        alarm = bool(np.isfinite(td) and td <= win["end"] - win["onset"])
        censored = not np.isfinite(td) or td > win["censor"]
        return {"td_s": None if at_onset or censored else td, "alarm_at_onset": at_onset, "alarm_in_fault": alarm and not at_onset,
                "max_excess_phi": exc}

    def attribute(rec):
        comp, alarm = {}, False
        for pn, fx in rec["fields"].items():
            r = res_of.get(fx.get("field", pn))
            if r is None:
                continue
            for u, x in (fx.get("td_unit") or {}).items():
                if x["alarm_at_onset"]:
                    continue
                alarm |= bool(x["alarm_in_fault"])
                e = x["max_excess_phi"]
                if e is not None and np.isfinite(e):
                    comp[r] = max(comp.get(r, -np.inf), e)
        named = None
        if alarm:
            order = sorted(comp.items(), key=lambda kv: -kv[1])
            top = order[0] if order else (None, -np.inf)
            second = order[1][1] if len(order) > 1 else -np.inf
            named = top[0] if top[0] is not None and top[1] - second >= margin else "unattributed"
        return alarm, comp, named

    frows = []
    mism = []
    changed_named, changed_det = 0, 0
    for ep in episodes:
        rec = next(r for r in faults["episodes"] if r["n"] == ep["n"])
        arow = next(r for r in attribution["episodes"] if r["n"] == ep["n"])
        win = S._episode_windows(ep, cfg)
        u = ep["node"]
        h_frozen = models[u].h
        fro = fault_field_f11(u, win, h_frozen)
        ref = rec["fields"]["F11"]["td_unit"][u]
        for key in ("td_s", "alarm_at_onset", "alarm_in_fault", "max_excess_phi"):
            x, y = fro[key], ref[key]
            if (x is None) != (y is None) or (x is not None and not (x == y or (isinstance(x, float) and abs(x - y) <= 1e-6 * max(1, abs(y))))):
                mism.append(f"ep {ep['n']} F11 {key}: recomputed {x} vs faults.json {y}")
        new = fault_field_f11(u, win, k_star * LN10)
        rec2 = copy.deepcopy(rec)
        rec2["fields"]["F11"]["td_unit"][u] = new
        td_fro = rec["td"]
        td_new = S._episode_td(rec2, cfg)
        det_f, comp_f, named_f = attribute(rec)
        det_n, comp_n, named_n = attribute(rec2)
        if (arow.get("named") != named_f) or (arow["detected"] != det_f):
            mism.append(f"ep {ep['n']}: attribution replay {det_f}/{named_f} vs attribution.json {arow['detected']}/{arow.get('named')}")
        changed_named += int(named_n != named_f)
        changed_det += int(det_n != det_f)
        frows.append({"ep": ep["n"], "fault": ep["fault"], "load": ep["level_pct"], "node": u, "injected": arow["injected"],
                      "F11 T_D frozen": f(fro["td_s"], 1) if fro["td_s"] is not None else ("at onset" if fro["alarm_at_onset"] else "none"),
                      "F11 excess frozen": f(fro["max_excess_phi"], 1),
                      f"F11 T_D at k* {k_star:.1f}": f(new["td_s"], 1) if new["td_s"] is not None else ("at onset" if new["alarm_at_onset"] else "none"),
                      "F11 excess at k*": f(new["max_excess_phi"], 1),
                      "episode T_D judged / any (field): frozen": f"{td_txt(td_fro['judged_s'])} / {td_txt(td_fro['any_s'])} ({td_fro['any_field'] or '—'})",
                      "at k*": f"{td_txt(td_new['judged_s'])} / {td_txt(td_new['any_s'])} ({td_new['any_field'] or '—'})",
                      "named: frozen": f"{arow.get('named', '—')}{' ✓' if arow.get('correct') else (' ✗' if arow.get('detected') else '')}",
                      "named: at k*": f"{named_n if det_n else '—'}{' ✓' if det_n and named_n == arow['injected'] else (' ✗' if det_n else '')}",
                      "network component frozen → k*": f"{f(comp_f.get('network'), 1)} → {f(comp_n.get('network'), 1)}"})
    rep.append(md_table(frows, ["ep", "fault", "load", "node", "injected", "F11 T_D frozen", "F11 excess frozen", f"F11 T_D at k* {k_star:.1f}", "F11 excess at k*",
                                "episode T_D judged / any (field): frozen", "at k*", "named: frozen", "named: at k*", "network component frozen → k*"]))
    rep.append(f"\nReplication check against `faults.json` and `attribution.json` at the frozen threshold: "
               f"{'identical' if not mism else 'MISMATCHES: ' + '; '.join(mism)}. At k\\*: {changed_det} episode(s) change detected/undetected, "
               f"{changed_named} change the named resource.\n")
    summary["e"]["episodes"] = frows
    summary["e"]["replication_mismatches"] = mism
    summary["e"]["changed_detected"] = changed_det
    summary["e"]["changed_named"] = changed_named

    summary["seconds"] = time.time() - t_start
    open(os.path.join(a.out, "report.md"), "w").write("\n".join(rep) + "\n")
    json.dump(summary, open(os.path.join(a.out, "summary.json"), "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("\n".join(rep))
    print(f"\ndone in {time.time() - t_start:.0f} s -> {a.out}")


if __name__ == "__main__":
    main()
