#!/usr/bin/env python3
"""End-to-end analysis: replay -> metrics -> statistics -> sweeps -> figures -> RESULTS.md.

    run_analysis.py --campaigns <dir1> <dir2> ... --out results/ [--sweeps none|quick|full|factorial]
                    [--jobs N] [--seed S] [--use-online] [--force]

Outputs under --out:
  replay/<campaign_id>/nodes/<monitor>/events.jsonl   replayed events at manifest parameters
  tables/*.csv                                        every table behind RESULTS.md
  figures/*.pdf|png                                   figures
  sweeps/<campaign_id>/points_<mode>.csv              sweep cache
  RESULTS.md                                          filled from results_template.md
Applies the pre-registered decision rules of PROTOCOL §1 (H1-H4) and fills the §10 sentence.

Amendment A1 (PROTOCOL §11): both SIG-φ configurations (`sigphi`, `sigphi-rel`) are evaluated
against H1, H3 and H4; H1 has one 12-cell table per configuration with Holm correction over the
24 cells combined; H3 has one row per (configuration, spike kind); the paper's default
configuration is chosen by comparing the two configurations' sweep curves directly (median
fail-slow T_D vs λ_M over the union of the two spike-control windows, lower envelopes interpolated
on a common grid over [0, 2 h⁻¹] including λ_M = 0; sigphi-rel iff strictly lower everywhere both
are defined, else sigphi — sweeps.default_configuration), and the §10 sentence is filled with the
default's numbers while the other is reported as an ablation.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import shlex
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import metrics as M  # noqa: E402
import plots as P  # noqa: E402
import replay as R  # noqa: E402
import stats as ST  # noqa: E402
import sweeps as SW  # noqa: E402

PHI = "phi-cassandra"
SIG = "sigphi"
SIG_CONFIGS = M.SIG_CONFIGS                   # ("sigphi", "sigphi-rel")
SIG_LABEL = {"sigphi": "SIG-φ", "sigphi-rel": "SIG-φ (peer-relative)"}
SPIKE_KINDS = M.SPIKE_KINDS                   # ("spike", "spike-single")
SPIKE_LABEL = {"spike": "cluster-wide spike", "spike-single": "single-node spike"}
LAM_MAX = 2.0
DELTA = 1.0


def fmt(x, nd=2, unit=""):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    if isinstance(x, bool):
        return "yes" if x else "no"
    return f"{x:.{nd}f}{unit}"


def md_table(df: pd.DataFrame, floatfmt: int = 2) -> str:
    if df is None or len(df) == 0:
        return "_no data_"
    cols = list(df.columns)
    lines = ["| " + " | ".join(str(c) for c in cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if isinstance(v, (float, np.floating)):
                cells.append("n/a" if math.isnan(v) else f"{v:.{floatfmt}f}")
            elif isinstance(v, (bool, np.bool_)):
                cells.append("yes" if v else "no")
            elif v is None:
                cells.append("")
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _tri(v) -> str:
    return "holds" if v is True else ("fails" if v is False else "not evaluable")


def _json_safe(o):
    """numpy scalars -> Python, NaN -> None, recursively (summary.json)."""
    if isinstance(o, dict):
        return {str(k): _json_safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_json_safe(v) for v in o]
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return None if math.isnan(float(o)) else float(o)
    return o


# ----------------------------------------------------------------------------
# per-campaign processing
# ----------------------------------------------------------------------------

def process_campaign(cdir: Path, out: Path, jobs: int, use_online: bool, force: bool) -> dict:
    manifest = M.load_manifest(cdir)
    cid = manifest.get("campaign_id", cdir.name)
    gt = M.load_ground_truth(cdir)
    params = manifest.get("params", {})
    fault_s = float(params.get("fault_s", 120))
    det_params = params.get("detectors", {})
    validity = M.campaign_validity(manifest, gt)
    replay_dir = out / "replay" / cid
    monitors = R.campaign_monitors(cdir)
    print(f"[{cid}] {len(monitors)} monitors, {len(gt)} episodes, valid={validity['valid']}")
    online = None
    if any((cdir / "nodes" / m / "events.jsonl").is_file() for m in monitors):
        frames = [R.load_events(cdir / "nodes" / m / "events.jsonl") for m in monitors
                  if (cdir / "nodes" / m / "events.jsonl").is_file()]
        online = pd.concat(frames, ignore_index=True) if frames else None
    if use_online and online is not None:
        events = online
        print(f"[{cid}] using online events.jsonl ({len(events)} lines)")
    else:
        cached = all((replay_dir / "nodes" / m / "events.jsonl").is_file() for m in monitors) and monitors
        if cached and not force:
            print(f"[{cid}] loading cached replay from {replay_dir}")
            events = pd.concat([R.load_events(replay_dir / "nodes" / m / "events.jsonl") for m in monitors],
                               ignore_index=True)
        else:
            print(f"[{cid}] replaying all detectors at manifest parameters -> {replay_dir}")
            events = R.replay_campaign(cdir, det_params, None, emit_samples=True, jobs=jobs, out_dir=replay_dir)
    agreement = M.sample_agreement(online, events) if (online is not None and not use_online) else {"n": 0, "agree": float("nan")}
    iaso_p = det_params.get("iaso", {})
    maj = M.iaso_majority_events(cdir, iaso_p.get("ratio", 0.5), iaso_p.get("window_s", 10), iaso_p.get("deadline_ms"))
    if len(maj):
        events = pd.concat([events, maj], ignore_index=True)
        for c in ("kind", "monitor", "target", "detector", "from", "to", "attribution"):
            events[c] = events[c].astype(object).astype("category")
    windows = M.Windows(gt)
    td = M.detection_times(events, gt, fault_s, cid)
    ep = M.episode_detection_times(td)
    mk = M.mistakes(events, windows, cid)
    pa = M.query_accuracy(events, windows, cid)
    spk = M.spike_mistakes(events, gt, cid)
    attr_pairs, attr_ep, confusion = [], [], {}
    for sig in SIG_CONFIGS:                     # H4 for both configurations (PROTOCOL §11 A1)
        at = M.attribution(events, gt, fault_s, cid, detector=sig)
        attr_pairs.append(at["pairs"].assign(detector=sig))
        attr_ep.append(at["episodes"].assign(detector=sig))
        confusion[sig] = at["confusion_pairs"]
    return {"cid": cid, "dir": cdir, "manifest": manifest, "gt": gt, "fault_s": fault_s, "validity": validity,
            "td": td, "ep": ep, "mistakes": mk["table"], "durations": mk["durations"], "mistake_list": mk["mistake_list"],
            "pa": pa, "spikes": spk, "attr_pairs": pd.concat(attr_pairs, ignore_index=True),
            "attr_episodes": pd.concat(attr_ep, ignore_index=True), "confusion": confusion, "agreement": agreement}


# ----------------------------------------------------------------------------
# hypotheses
# ----------------------------------------------------------------------------

def h1_cells(ep: pd.DataFrame, fault_s: float, seed: int, sig: str = SIG) -> pd.DataFrame:
    """The 12 (resource, severity) cells of H1 for one SIG-φ configuration vs φ-cassandra.
    Holm correction is NOT applied here: PROTOCOL §11 A1 spans it over both configurations."""
    rows = []
    for r in M.RESOURCES:
        for s in M.SEVERITIES:
            cell = ep[(ep["fault"] == r) & (ep["severity"] == s)]
            a = cell[cell["detector"] == sig].set_index(["campaign", "episode_id"])
            b = cell[cell["detector"] == PHI].set_index(["campaign", "episode_id"])
            idx = a.index.intersection(b.index)
            a, b = a.loc[idx], b.loc[idx]
            n = len(idx)
            strata = [i[0] for i in idx]
            row = {"config": sig, "resource": r, "severity": s, "n": n}
            for key, df in (("sig", a), ("phi", b)):
                vals = df["T_D_median"].to_numpy(float) if n else np.array([])
                cen = df["censored"].to_numpy(bool) if n else np.array([], dtype=bool)
                ci = ST.bca_bootstrap(vals, np.median, strata=strata if n else None, seed=seed)
                km = ST.kaplan_meier_median(vals, cen) if n else ST.kaplan_meier_median([], [])
                row[f"T_D_{key}"] = ci.est
                row[f"T_D_{key}_lo"], row[f"T_D_{key}_hi"] = ci.lo, ci.hi
                row[f"cens_{key}"] = km.censored_fraction
                row[f"km_{key}"] = km.median
                row[f"flag_{key}"] = bool(km.flagged)
                if km.flagged:
                    row[f"T_D_{key}"] = km.median
            if n:
                d = b["T_D_median"].to_numpy(float) - a["T_D_median"].to_numpy(float)
                ci = ST.bca_bootstrap(d, np.median, strata=strata, seed=seed)
                row["diff"], row["diff_lo"], row["diff_hi"] = ci.est, ci.lo, ci.hi
                row["p_wilcoxon"] = ST.wilcoxon_signed_rank(d)
            else:
                row["diff"] = row["diff_lo"] = row["diff_hi"] = row["p_wilcoxon"] = float("nan")
            rows.append(row)
    return pd.DataFrame(rows)


def h1_all(ep: pd.DataFrame, fault_s: float, seed: int) -> pd.DataFrame:
    """Both configurations' cells with Holm correction over the 24 cells combined (PROTOCOL §11 A1)."""
    df = pd.concat([h1_cells(ep, fault_s, seed, sig) for sig in SIG_CONFIGS], ignore_index=True)
    df["p_holm"] = ST.holm(df["p_wilcoxon"].tolist())
    df["ci_excludes_zero"] = (df["diff_lo"] > 0) & df["diff_lo"].notna()
    df["cell_ok"] = df["ci_excludes_zero"] & (df["p_holm"] < 0.05) & (df["n"] >= 3)
    return df


def h3_spikes(spk: pd.DataFrame, seed: int, sig: str = SIG, kind: str = "spike") -> dict:
    """One H3 row: configuration `sig` vs φ-cassandra on spike episodes of kind `kind`."""
    sub = spk[spk["spike_kind"] == kind] if "spike_kind" in spk.columns else spk
    a = sub[sub["detector"] == sig].set_index(["campaign", "episode_id"])["mistakes_per_monitor_hour"]
    b = sub[sub["detector"] == PHI].set_index(["campaign", "episode_id"])["mistakes_per_monitor_hour"]
    idx = a.index.intersection(b.index)
    d = (a.loc[idx] - b.loc[idx]).to_numpy(float)
    strata = [i[0] for i in idx]
    ni = ST.noninferiority_upper_bound(d, DELTA, seed=seed, strata=strata if len(d) else None)
    perm = ST.permutation_test_paired(d, seed=seed)
    return {"config": sig, "spike_kind": kind, "n": int(len(d)), "D": ni.mean_diff, "U": ni.upper_bound,
            "passes": ni.passes, "perm_p": perm["p"], "perm_exact": perm["exact"],
            "rate_sig": float(a.loc[idx].mean()) if len(idx) else float("nan"),
            "rate_phi": float(b.loc[idx].mean()) if len(idx) else float("nan")}


def h4_attribution(attr_ep: pd.DataFrame, attr_pairs: pd.DataFrame, sig: str = SIG) -> dict:
    if "detector" in attr_ep.columns:
        attr_ep = attr_ep[attr_ep["detector"] == sig]
        attr_pairs = attr_pairs[attr_pairs["detector"] == sig]
    det = attr_ep[attr_ep["detected"] == True]  # noqa: E712
    n = int(len(det))
    k = int(det["correct_first"].fillna(False).astype(bool).sum())
    k_max = int(det["correct_max"].fillna(False).astype(bool).sum())
    p, lo, hi = ST.wilson(k, n)
    pairs = attr_pairs[attr_pairs["detected"] == True]  # noqa: E712
    pn = int(len(pairs)); pk = int(pairs["correct_first"].fillna(False).astype(bool).sum())
    return {"config": sig, "n": n, "k": k, "p": p, "lo": lo, "hi": hi, "p_max": (k_max / n) if n else float("nan"),
            "pairs_n": pn, "pairs_p": (pk / pn) if pn else float("nan"),
            "passes": (p >= 0.80 and lo >= 0.70) if n else None}


def h1_show_table(h1: pd.DataFrame, sig: str) -> pd.DataFrame:
    t = h1[h1["config"] == sig][["resource", "severity", "n", "T_D_sig", "T_D_sig_lo", "T_D_sig_hi", "T_D_phi",
                                 "T_D_phi_lo", "T_D_phi_hi", "diff", "diff_lo", "diff_hi", "p_wilcoxon", "p_holm",
                                 "cens_sig", "cens_phi", "cell_ok"]].copy()
    lab = SIG_LABEL[sig]
    t.columns = ["resource", "severity", "n", f"T_D {lab}", "lo", "hi", "T_D φ", "lo ", "hi ", f"φ − {lab}", "lo  ", "hi  ",
                 "p Wilcoxon", "p Holm (24)", f"cens. {lab}", "cens. φ", "cell ok"]
    return t


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--campaigns", nargs="+", required=True)
    ap.add_argument("--out", default="results")
    ap.add_argument("--sweeps", choices=["none", "quick", "full", "factorial"], default="full")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--seed", type=int, default=ST.DEFAULT_SEED)
    ap.add_argument("--use-online", action="store_true", help="analyse the nodes' online events.jsonl instead of replaying")
    ap.add_argument("--force", action="store_true", help="ignore cached replays and sweeps")
    args = ap.parse_args(argv)
    out = Path(args.out)
    (out / "tables").mkdir(parents=True, exist_ok=True)
    (out / "figures").mkdir(parents=True, exist_ok=True)
    cdirs = [Path(c) for c in args.campaigns]
    for c in cdirs:
        if not (c / "manifest.json").is_file():
            print(f"{c}: no manifest.json", file=sys.stderr)
            return 2
    camps = [process_campaign(c, out, args.jobs, args.use_online, args.force) for c in cdirs]
    fault_s = camps[0]["fault_s"]
    flags: list = []

    # ---- pooled tables ----
    td = pd.concat([c["td"] for c in camps], ignore_index=True)
    ep = pd.concat([c["ep"] for c in camps], ignore_index=True)
    mistakes = pd.concat([c["mistakes"] for c in camps], ignore_index=True)
    durations = pd.concat([c["durations"] for c in camps], ignore_index=True)
    pa = pd.concat([c["pa"] for c in camps], ignore_index=True)
    spikes = pd.concat([c["spikes"] for c in camps], ignore_index=True)
    attr_pairs = pd.concat([c["attr_pairs"] for c in camps], ignore_index=True)
    attr_ep = pd.concat([c["attr_episodes"] for c in camps], ignore_index=True)
    confusion = {sig: sum((c["confusion"][sig] for c in camps[1:]), camps[0]["confusion"][sig].copy()) for sig in SIG_CONFIGS}
    validity = pd.DataFrame([{"campaign": c["cid"], "planned": c["validity"]["planned"], "ok": c["validity"]["ok"],
                              "fraction_ok": c["validity"]["fraction_ok"], "valid": c["validity"]["valid"]} for c in camps])
    agreement = pd.DataFrame([{"campaign": c["cid"], "n_samples_compared": c["agreement"]["n"],
                               "agreement": c["agreement"]["agree"]} for c in camps])
    for name, df in (("td_pairs", td), ("td_episodes", ep), ("mistakes", mistakes), ("durations", durations),
                     ("query_accuracy", pa), ("spike_mistakes", spikes), ("attribution_pairs", attr_pairs),
                     ("attribution_episodes", attr_ep), ("validity", validity), ("agreement", agreement)):
        df.to_csv(out / "tables" / f"{name}.csv", index=False)
    for sig in SIG_CONFIGS:
        confusion[sig].to_csv(out / "tables" / f"confusion_{sig}.csv")
    confusion[SIG].to_csv(out / "tables" / "confusion.csv")     # kept for backwards compatibility (= sigphi)
    for c in camps:
        if not c["validity"]["valid"]:
            flags.append(f"campaign {c['cid']} is INVALID ({c['validity']['ok']}/{c['validity']['planned']} episodes ok)")
    if len(camps) < 3:
        flags.append(f"only {len(camps)} campaign(s): PROTOCOL §9 requires three valid campaigns before hypotheses are examined")
    for c in camps:
        ag = c["agreement"]
        if ag["n"] > 0 and not (ag["agree"] >= 0.99):
            flags.append(f"campaign {c['cid']}: online/replay agreement {ag['agree']:.4f} < 0.99 on {ag['n']} samples (PROTOCOL §8: fix before use)")
    n_spike = {k: int(len(M.spike_episodes(sum((c["gt"] for c in camps), []), (k,)))) for k in SPIKE_KINDS}
    if n_spike["spike-single"] == 0:
        flags.append("no spike-single episode in the campaign(s): the single-node H3 rows are empty (PROTOCOL §11 A1 change 2)")

    # ---- H1 (both configurations, Holm over 24 cells) ----
    h1 = h1_all(ep, fault_s, args.seed)
    h1.to_csv(out / "tables" / "h1_cells.csv", index=False)
    n_cells_cfg = {sig: int((h1["config"] == sig).sum()) for sig in SIG_CONFIGS}
    n_ok_cfg = {sig: int(h1[h1["config"] == sig]["cell_ok"].sum()) for sig in SIG_CONFIGS}
    for r in h1.itertuples():
        lab = SIG_LABEL[r.config]
        if r.n < 3:
            flags.append(f"H1 cell {r.resource}/{r.severity} ({lab}): n = {r.n} < 3, no interval estimate")
        if r.flag_sig:
            flags.append(f"H1 cell {r.resource}/{r.severity}: {lab} {r.cens_sig:.0%} censored → Kaplan–Meier median")
        if r.flag_phi and r.config == SIG:
            flags.append(f"H1 cell {r.resource}/{r.severity}: φ {r.cens_phi:.0%} censored → Kaplan–Meier median")
    X_cfg = {}
    for sig in SIG_CONFIGS:
        x_cells = h1[h1["config"] == sig]["diff"].dropna()
        X_cfg[sig] = (float(x_cells.median()) if len(x_cells) else float("nan"),
                      float(x_cells.min()) if len(x_cells) else float("nan"),
                      float(x_cells.max()) if len(x_cells) else float("nan"))

    # ---- sweeps / curves ----
    curves = pd.DataFrame(); points = pd.DataFrame()
    curve_ok = {sig: None for sig in SIG_CONFIGS}
    if args.sweeps != "none":
        pts = []
        for c in camps:
            print(f"[{c['cid']}] sweeps ({args.sweeps})")
            pts.append(SW.sweep_campaign(c["dir"], out, args.sweeps, args.jobs, force=args.force))
        points = pd.concat(pts, ignore_index=True) if pts else pd.DataFrame()
        if len(points):
            points.to_csv(out / "tables" / "sweep_points.csv", index=False)
            curves = SW.main_curves(points)
            curves.to_csv(out / "tables" / "curves.csv", index=False)
            for sig in SIG_CONFIGS:
                curve_ok[sig] = SW.curve_dominates(curves, sig, PHI, LAM_MAX)
    for sig in SIG_CONFIGS:
        if curve_ok[sig] is None:
            flags.append(f"curve condition of H1 for {SIG_LABEL[sig]} not evaluable (no sweeps, or no φ point with λ_M ≤ 2 h⁻¹ inside its λ_M range)")
    h1_pass = {sig: (n_ok_cfg[sig] >= 10) and (curve_ok[sig] is True) for sig in SIG_CONFIGS}
    h1_detail = {sig: f"{n_ok_cfg[sig]}/{n_cells_cfg[sig]} cells meet the paired rule (Holm over 24 cells); curve condition: {_tri(curve_ok[sig]) if curve_ok[sig] is not None else 'not evaluated'}"
                 for sig in SIG_CONFIGS}

    # ---- default configuration (PROTOCOL §11 A1) ----
    dc = SW.default_configuration(curves, LAM_MAX) if len(curves) else SW.default_configuration(pd.DataFrame())
    DEF, ABL = dc["default"], dc["ablation"]
    if dc["evaluable"]:
        default_detail = (f"the two configurations' lower-envelope curves (median fail-slow T_D against λ_M over the union of both "
                          f"spike-kind windows) were interpolated on the common grid {{0}} ∪ 20 log-spaced points in [0.01, {LAM_MAX:g}] h⁻¹; "
                          f"at the {dc['n_points']} grid point(s) where both are defined SIG-φ (peer-relative) is lower at "
                          f"{dc['n_rel_lower']}, SIG-φ lower at {dc['n_sig_lower']}, ties {dc['n_ties']} (sigphi-rel needs all; ties → sigphi). "
                          f"Default: **{DEF}**; {ABL} is reported as an ablation.")
    else:
        default_detail = (f"the rule could not be evaluated (no sweeps, or no grid point in [0, {LAM_MAX:g}] h⁻¹ where both configurations' "
                          f"curves over the spike-window union are defined); the pre-registered fallback is sigphi. "
                          f"Default: **{DEF}**; {ABL} is reported as an ablation.")
        flags.append("default-configuration rule (PROTOCOL §11 A1) not evaluable: sigphi taken as default by the tie rule")
    pd.DataFrame(dc["points"]).to_csv(out / "tables" / "default_rule_points.csv", index=False)
    X, X_min, X_max = X_cfg[DEF]

    # ---- H2 ----
    oh = M.overhead_summary([c["dir"] for c in camps])
    Y = oh["sig_bytes_ratio_p95"] * 100.0 if not math.isnan(oh["sig_bytes_ratio_p95"]) else float("nan")
    cpu_ok = (oh["sender_cpu_pct_median"] < 0.5) if not math.isnan(oh["sender_cpu_pct_median"]) else None
    h2_pass = (not math.isnan(Y)) and (cpu_ok is True)
    h2_detail = f"Y = {fmt(Y)} % (p95 of signature/gossip bytes, n = {oh['n_sig_bytes']}); collector CPU median {fmt(oh['sender_cpu_pct_median'], 3)} % (p95 {fmt(oh['sender_cpu_pct_p95'], 3)} %); port-7000 bytes/s with vs without signature: {fmt(oh['port7000_extra_pct'])} % extra"
    if oh["n_sig_bytes"] == 0:
        flags.append("H2: no sig_bytes records in overhead.jsonl")
    h2_table = pd.DataFrame([
        {"quantity": "signature bytes per gossip round (median)", "value": oh["sig_bytes_median"], "unit": "B"},
        {"quantity": "signature / gossip state bytes, median", "value": oh["sig_bytes_ratio_median"] * 100, "unit": "%"},
        {"quantity": "signature / gossip state bytes, p95 (= Y)", "value": Y, "unit": "%"},
        {"quantity": "collector CPU, median", "value": oh["sender_cpu_pct_median"], "unit": "% of one core"},
        {"quantity": "collector CPU, p95", "value": oh["sender_cpu_pct_p95"], "unit": "% of one core"},
        {"quantity": "port 7000 bytes/s, signature off", "value": oh["port7000_off_bytes_per_s"], "unit": "B/s"},
        {"quantity": "port 7000 bytes/s, signature on", "value": oh["port7000_on_bytes_per_s"], "unit": "B/s"},
        {"quantity": "port 7000 extra with signature", "value": oh["port7000_extra_pct"], "unit": "%"},
    ])
    h2_table.to_csv(out / "tables" / "overhead.csv", index=False)
    oh["monitor_compute"].to_csv(out / "tables" / "monitor_compute.csv", index=False)

    # ---- H3 (four rows: configuration × spike kind) ----
    h3_rows = [h3_spikes(spikes, args.seed, sig, kind) for sig in SIG_CONFIGS for kind in SPIKE_KINDS]
    h3 = {(r["config"], r["spike_kind"]): r for r in h3_rows}
    for r in h3_rows:
        if r["n"] < 3:
            flags.append(f"H3 {r['config']}/{r['spike_kind']}: only {r['n']} paired episode(s), no bound computed")
    h3_pass_cfg = {sig: all(h3[(sig, k)]["passes"] is True for k in SPIKE_KINDS) for sig in SIG_CONFIGS}
    h3_pass = h3_pass_cfg[DEF]
    h3_row_detail = "; ".join(f"{SIG_LABEL[r['config']]} / {SPIKE_LABEL[r['spike_kind']]}: {_tri(r['passes'])} "
                              f"(n = {r['n']}, D = {fmt(r['D'], 2)}, U = {fmt(r['U'], 2)})" for r in h3_rows)
    h3_detail = f"decided on the default configuration ({DEF}) over both spike kinds — {h3_row_detail}"
    h3_table = pd.DataFrame([{
        "configuration": r["config"], "spike kind": r["spike_kind"], "n episodes (paired)": r["n"],
        "λ_M SIG-φ (mean /monitor-h)": r["rate_sig"], "λ_M φ-cassandra": r["rate_phi"],
        "D (SIG-φ − φ)": r["D"], "U (one-sided 95 %)": r["U"], "Δ": DELTA,
        "U < Δ": "n/a" if r["passes"] is None else ("yes" if r["passes"] else "no"),
        "permutation p": r["perm_p"], "exact": r["perm_exact"]} for r in h3_rows])
    h3_table.to_csv(out / "tables" / "h3.csv", index=False)
    # coordinator split of spike-single mistakes (appendix bookkeeping, PROTOCOL §11 A1 change 3)
    ss = spikes[spikes["spike_kind"] == "spike-single"] if len(spikes) else spikes
    if len(ss):
        coord = ss.groupby("detector").agg(episodes=("episode_id", "size"), mistakes_coord=("mistakes_coord", "sum"),
                                           mistakes_other=("mistakes_other", "sum"), sec_coord=("pair_seconds_coord", "sum"),
                                           sec_other=("pair_seconds_other", "sum")).reset_index()
        for c in ("mistakes_coord", "mistakes_other"):
            coord[c] = coord[c].fillna(0).astype(int)
        coord["λ_M on coordinator (/monitor-h)"] = coord["mistakes_coord"] / (coord["sec_coord"] / 3600.0).replace(0, np.nan)
        coord["λ_M on other nodes (/monitor-h)"] = coord["mistakes_other"] / (coord["sec_other"] / 3600.0).replace(0, np.nan)
        order = {d: i for i, d in enumerate(P.DETECTOR_ORDER)}
        coord = coord.sort_values("detector", key=lambda s: s.map(lambda d: order.get(d, 99))).reset_index(drop=True)
        coord = coord[["detector", "episodes", "mistakes_coord", "mistakes_other", "λ_M on coordinator (/monitor-h)",
                       "λ_M on other nodes (/monitor-h)"]]
    else:
        coord = pd.DataFrame(columns=["detector", "episodes", "mistakes_coord", "mistakes_other"])
    coord.to_csv(out / "tables" / "h3_coordinator_split.csv", index=False)
    pa_spike = pa[pa["category"].isin(["spike", "spike_single"])].groupby(["detector", "category"]).agg(
        n_samples=("n_samples", "sum"), n_trust=("n_trust", "sum")).reset_index()
    pa_spike["P_A"] = pa_spike["n_trust"] / pa_spike["n_samples"].replace(0, np.nan)
    pa_spike = pa_spike.rename(columns={"category": "spike kind"})
    pa_spike["spike kind"] = pa_spike["spike kind"].map({"spike": "spike", "spike_single": "spike-single"})

    # ---- H4 (both configurations) ----
    h4 = {sig: h4_attribution(attr_ep, attr_pairs, sig) for sig in SIG_CONFIGS}
    for sig in SIG_CONFIGS:
        if h4[sig]["n"] < 3:
            flags.append(f"H4 ({SIG_LABEL[sig]}): only {h4[sig]['n']} detected fail-slow episode(s)")
    h4_pass_cfg = {sig: h4[sig]["passes"] is True for sig in SIG_CONFIGS}
    h4_pass = h4_pass_cfg[DEF]
    h4_detail = {sig: f"{h4[sig]['k']}/{h4[sig]['n']} episodes correct ({fmt(h4[sig]['p'] * 100, 1)} %, Wilson [{fmt(h4[sig]['lo'], 3)}, {fmt(h4[sig]['hi'], 3)}])"
                 for sig in SIG_CONFIGS}
    h4_table = pd.DataFrame([{
        "configuration": sig, "detected episodes": h4[sig]["n"], "correct (first T→S)": h4[sig]["k"],
        "Z (%)": h4[sig]["p"] * 100, "Wilson lo": h4[sig]["lo"], "Wilson hi": h4[sig]["hi"],
        "Z at max Φ (%)": h4[sig]["p_max"] * 100, "pairs n": h4[sig]["pairs_n"], "Z pairs (%)": h4[sig]["pairs_p"] * 100,
        "H4 rule": h4[sig]["passes"]} for sig in SIG_CONFIGS])
    h4_table.to_csv(out / "tables" / "h4.csv", index=False)

    # ---- other pooled tables ----
    cat_order = [M.CAT_NAMES[c] for c in M.HEALTHY_CODES]
    mist_pool = mistakes.groupby(["detector", "category"]).agg(mistakes=("mistakes", "sum"), healthy_hours=("healthy_hours", "sum")).reset_index()
    mist_pool["lambda_M"] = mist_pool["mistakes"] / mist_pool["healthy_hours"].replace(0, np.nan)
    mist_wide = mist_pool.pivot(index="detector", columns="category", values="lambda_M").reset_index()
    mist_wide = mist_wide[["detector"] + [c for c in ["all_healthy"] + cat_order if c in mist_wide.columns]]
    mist_wide.columns = ["detector"] + [f"λ_M {c}" for c in mist_wide.columns[1:]]
    hours = mist_pool[mist_pool["category"] == "all_healthy"].set_index("detector")["healthy_hours"]
    mist_wide["healthy monitor-hours"] = mist_wide["detector"].map(hours)
    pa_pool = pa.groupby(["detector", "category"]).agg(n=("n_samples", "sum"), k=("n_trust", "sum")).reset_index()
    pa_pool["P_A"] = pa_pool["k"] / pa_pool["n"].replace(0, np.nan)
    pa_wide = pa_pool.pivot(index="detector", columns="category", values="P_A").reset_index()
    pa_wide = pa_wide[["detector"] + [c for c in ["all_healthy"] + cat_order if c in pa_wide.columns]]
    pa_wide.columns = ["detector"] + [f"P_A {c}" for c in pa_wide.columns[1:]]
    dur_pool = durations.groupby("detector").agg(n_mistakes=("n_mistakes", "sum"), T_M=("T_M", "mean"), T_MR=("T_MR", "mean")).reset_index()
    crash = ep[ep["fault"] == "crash"].groupby("detector").agg(n=("T_D_median", "size"), median_T_D=("T_D_median", "median"),
                                                              censored=("censored", "mean")).reset_index()
    first = ep[ep["fault"].isin(M.FAIL_SLOW)].pivot_table(index="detector", columns="fault", values="T_D_first", aggfunc="median").reset_index()
    for name, df in (("mistakes_pooled", mist_wide), ("query_accuracy_pooled", pa_wide), ("durations_pooled", dur_pool),
                     ("crash_td", crash), ("first_monitor_td", first), ("pa_spike", pa_spike)):
        df.to_csv(out / "tables" / f"{name}.csv", index=False)

    # ---- figures ----
    figs: list = []
    if len(curves):
        figs += P.curves_per_resource(curves, out / "figures", lam_max=LAM_MAX)
        figs += P.curves_overall(curves, out / "figures", lam_max=LAM_MAX)
    if len(ep):
        figs += P.td_boxplots(ep[ep["fault"].isin(M.FAIL_SLOW)], out / "figures")
    figs += P.confusion_heatmap(confusion[DEF], out / "figures")
    figs += P.confusion_heatmap(confusion[ABL], out / "figures", name=f"fig_attribution_confusion_{ABL}")
    figs += P.overhead_bars(oh, out / "figures")
    if len(spikes):
        figs += P.spike_kinds_bars(spikes, out / "figures")
    if len(points):
        figs += P.sensitivity_family(points, out / "figures")
    for sig in SIG_CONFIGS:
        for r in M.RESOURCES:
            for s in M.SEVERITIES:
                cell = ep[(ep["fault"] == r) & (ep["severity"] == s)]
                row = h1[(h1["config"] == sig) & (h1["resource"] == r) & (h1["severity"] == s)].iloc[0]
                if row["n"] >= 3 and (row["flag_sig"] or row["flag_phi"]):
                    kms = {}
                    for d in (sig, PHI):
                        cd = cell[cell["detector"] == d]
                        kms[d] = ST.kaplan_meier_median(cd["T_D_median"], cd["censored"])
                    figs += P.km_curves(kms, out / "figures", f"fig_km_{r}_{s}" + ("" if sig == SIG else f"_{sig}"))

    # ---- RESULTS.md ----
    reframe = ""
    if h1_pass[DEF] and not h3_pass:
        reframe = f"**H1 holds but H3 fails for the default configuration ({DEF}): per PROTOCOL §1 the claim is reframed as a trade-off and the curve is the primary result.**"
    h3d = {k: h3[(DEF, k)] for k in SPIKE_KINDS}
    fill = {
        "generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "seed": args.seed, "n_campaigns": len(camps), "campaign_ids": ", ".join(c["cid"] for c in camps),
        "sweeps_mode": args.sweeps, "validity_table": md_table(validity, 3),
        "validity_note": "All campaigns valid." if all(c["validity"]["valid"] for c in camps) else "**At least one campaign is invalid; its data are included here for pipeline checks only.**",
        "default_config": DEF, "ablation_config": ABL, "default_label": SIG_LABEL[DEF], "ablation_label": SIG_LABEL[ABL],
        "default_rule_detail": default_detail,
        "X": fmt(X, 1), "X_min": fmt(X_min, 1), "X_max": fmt(X_max, 1), "Y": fmt(Y, 1),
        "D": fmt(h3d["spike"]["D"], 2), "U": fmt(h3d["spike"]["U"], 2), "U_ok": _tri(h3d["spike"]["passes"]),
        "D_single": fmt(h3d["spike-single"]["D"], 2), "U_single": fmt(h3d["spike-single"]["U"], 2),
        "U_single_ok": _tri(h3d["spike-single"]["passes"]),
        "Z": fmt(h4[DEF]["p"] * 100, 1), "Z_lo": fmt(h4[DEF]["lo"], 3), "Z_hi": fmt(h4[DEF]["hi"], 3),
        "Z_max": fmt(h4[DEF]["p_max"] * 100, 1), "Z_pairs": fmt(h4[DEF]["pairs_p"] * 100, 1),
        "h4_n": h4[DEF]["n"], "h4_pairs_n": h4[DEF]["pairs_n"],
        "H1": "SUPPORTED" if h1_pass[DEF] else "NOT SUPPORTED", "H1_detail": f"{SIG_LABEL[DEF]}: {h1_detail[DEF]}",
        "H1_ablation": "SUPPORTED" if h1_pass[ABL] else "NOT SUPPORTED", "H1_ablation_detail": h1_detail[ABL],
        "H2": "SUPPORTED" if h2_pass else "NOT SUPPORTED", "H2_detail": h2_detail,
        "H3": "SUPPORTED" if h3_pass else "NOT SUPPORTED", "H3_detail": h3_detail,
        "H3_ablation": "SUPPORTED" if h3_pass_cfg[ABL] else "NOT SUPPORTED",
        "H4": "SUPPORTED" if h4_pass else "NOT SUPPORTED", "H4_detail": f"{SIG_LABEL[DEF]}: {h4_detail[DEF]}",
        "H4_ablation": "SUPPORTED" if h4_pass_cfg[ABL] else "NOT SUPPORTED", "H4_ablation_detail": h4_detail[ABL],
        "reframe_note": reframe, "fault_s": fmt(fault_s, 0),
        "h1_table_sigphi": md_table(h1_show_table(h1, "sigphi"), 2),
        "h1_table_sigphi_rel": md_table(h1_show_table(h1, "sigphi-rel"), 2),
        "h1_cells_ok_sigphi": n_ok_cfg["sigphi"], "h1_cells_total_sigphi": n_cells_cfg["sigphi"],
        "h1_cells_ok_sigphi_rel": n_ok_cfg["sigphi-rel"], "h1_cells_total_sigphi_rel": n_cells_cfg["sigphi-rel"],
        "curve_condition_sigphi": _tri(curve_ok["sigphi"]) if curve_ok["sigphi"] is not None else "not evaluated",
        "curve_condition_sigphi_rel": _tri(curve_ok["sigphi-rel"]) if curve_ok["sigphi-rel"] is not None else "not evaluated",
        "crash_table": md_table(crash, 2), "first_monitor_table": md_table(first, 2),
        "h2_table": md_table(h2_table, 3), "monitor_compute_table": md_table(oh["monitor_compute"], 0),
        "h3_n_spike": n_spike["spike"], "h3_n_single": n_spike["spike-single"],
        "h3_table": md_table(h3_table, 3), "h3_coord_table": md_table(coord, 3), "h3_pa_table": md_table(pa_spike, 4),
        "h4_table": md_table(h4_table, 3),
        "confusion_table_default": md_table(confusion[DEF].reset_index().rename(columns={"index": "injected \\ attributed"}), 0),
        "confusion_table_ablation": md_table(confusion[ABL].reset_index().rename(columns={"index": "injected \\ attributed"}), 0),
        "mistakes_table": md_table(mist_wide, 3), "pa_table": md_table(pa_wide, 4), "durations_table": md_table(dur_pool, 2),
        "agreement_table": md_table(agreement, 4) if agreement["n_samples_compared"].sum() > 0 else "_no online events.jsonl found; agreement not computed_",
        "figures_list": "\n".join(f"- `{p.relative_to(out)}`" for p in figs if p.suffix == ".pdf") or "_none_",
        "flags_list": "\n".join(f"- {f}" for f in flags) or "- none",
        "command": "python3 " + " ".join(shlex.quote(a) for a in ([os.path.relpath(os.path.abspath(__file__))] + (argv if argv is not None else sys.argv[1:]))),
    }
    with open(Path(HERE) / "results_template.md", encoding="utf-8") as f:
        text = f.read()
    for k, v in fill.items():
        text = text.replace("{{" + k + "}}", str(v))
    with open(out / "RESULTS.md", "w", encoding="utf-8") as f:
        f.write(text)
    summary = {
        "H1": h1_pass[DEF], "H2": h2_pass, "H3": h3_pass, "H4": h4_pass,
        "X": X, "X_min": X_min, "X_max": X_max, "Y": Y,
        "D": h3d["spike"]["D"], "U": h3d["spike"]["U"], "D_single": h3d["spike-single"]["D"], "U_single": h3d["spike-single"]["U"],
        "Z": h4[DEF]["p"], "Z_lo": h4[DEF]["lo"], "Z_hi": h4[DEF]["hi"],
        "h1_cells_ok": n_ok_cfg[DEF], "curve_ok": curve_ok[DEF],
        "default_configuration": DEF, "ablation_configuration": ABL,
        "default_rule": {**{k: dc[k] for k in ("default", "evaluable", "n_points", "n_rel_lower", "n_sig_lower", "n_ties", "lam_col", "grid", "points")},
                         "description": "PROTOCOL §11 A1: sigphi vs sigphi-rel directly (no baseline); lower envelopes of median fail-slow T_D "
                                        "vs lambda_M over the union of both spike-kind windows, interpolated on the grid {0} + 20 log-spaced "
                                        "points in [0.01, 2] /h; sigphi-rel is default iff strictly lower at every grid point where both are "
                                        "defined (>= 1 point); ties / no overlap / not evaluable -> sigphi"},
        "H1_by_config": {sig: {"pass": h1_pass[sig], "cells_ok": n_ok_cfg[sig], "cells_total": n_cells_cfg[sig], "curve_ok": curve_ok[sig],
                               "X": X_cfg[sig][0], "X_min": X_cfg[sig][1], "X_max": X_cfg[sig][2]} for sig in SIG_CONFIGS},
        "H3_rows": [{k: r[k] for k in ("config", "spike_kind", "n", "D", "U", "passes", "perm_p", "perm_exact", "rate_sig", "rate_phi")}
                    for r in h3_rows],
        "H3_by_config": h3_pass_cfg,
        "H4_by_config": {sig: {"pass": h4_pass_cfg[sig], "n": h4[sig]["n"], "k": h4[sig]["k"], "Z": h4[sig]["p"],
                               "Z_lo": h4[sig]["lo"], "Z_hi": h4[sig]["hi"]} for sig in SIG_CONFIGS},
        "n_spike_episodes": n_spike, "flags": flags}
    with open(out / "summary.json", "w", encoding="utf-8") as f:
        json.dump(_json_safe(summary), f, indent=1)
    print(f"wrote {out / 'RESULTS.md'}; default={DEF}; H1={h1_pass[DEF]} H2={h2_pass} H3={h3_pass} H4={h4_pass}; {len(flags)} flag(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
