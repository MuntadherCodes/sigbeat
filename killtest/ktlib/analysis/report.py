"""KILLTEST_REPORT.md and its figures (kill-test plan, Analysis: Output)."""
from __future__ import annotations

import math
import os
import time

import numpy as np
import pandas as pd

from ..config import delta0
from . import checks as C
from .ingest import load_intervals
from .stages import read_json, stage_path

FIELD_NAMES = {"F2": "CPU-seconds per request", "F3": "Run-queue wait per request", "F4": "Steal",
               "F5": "Major faults + swap-ins", "F7": "Mean latency per I/O", "F10": "Drops + errors",
               "F11": "Retransmits", "LINK": "Link RTT (monitor side)", "LINKR": "Link retransmits"}


def _f(x, fmt="{:.2f}", none="–"):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return none
    try:
        return fmt.format(x)
    except (ValueError, TypeError):
        return str(x)


def _load(work, name):
    p = stage_path(work, name)
    return read_json(p) if os.path.exists(p) else None


def write_report(work: str, cfg: dict, out: str | None = None) -> str:
    import matplotlib
    matplotlib.use("Agg")
    out = out or os.path.join(work, "KILLTEST_REPORT.md")
    figdir = os.path.join(os.path.dirname(os.path.abspath(out)), "figs")
    os.makedirs(figdir, exist_ok=True)
    model_p = os.path.join(work, "frozen", "model.json")
    model = read_json(model_p) if os.path.exists(model_p) else None
    if os.path.exists(stage_path(work, "verdict")):
        from .stages import stage_final
        stage_final(work, cfg)                       # never a stale headline
    power, choose, verdict, confirm, faults, final = (_load(work, n) for n in
                                                      ("power", "choose", "verdict", "confirm", "faults", "final"))
    D0 = delta0(cfg)
    L = []
    L.append("# SIG-φ kill test: report\n")
    L.append(f"Generated {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}. "
             + ("**Synthetic dry run, not a result.** " if cfg.get("synthetic_scale") else ""))
    if model:
        g = model["meta"].get("git", {})
        L.append(f"Analysis frozen {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(model['meta']['frozen_at']))} "
                 f"at commit `{g.get('commit') or 'none'}`{' (dirty tree)' if g.get('dirty') else ''}; "
                 f"code hash `{model['meta']['code_sha256'][:16]}`, config hash `{model['meta']['config_sha256'][:16]}`; "
                 f"days seen before the freeze: {model['meta']['days_seen']}.\n")
    devs = [s.get("deviation") for s in (verdict, confirm, faults) if s and s.get("deviation")]
    issues = [i for s in (verdict, confirm, faults) if s for i in s.get("issues", [])]
    if devs or issues:
        L.append("**Declared deviations:** " + "; ".join(sorted(set(devs + issues))) + "\n")
    reruns = [f"{n} ({s['previous_runs']} earlier run(s), kept in stages/history)" for n, s in
              (("power", power), ("choose", choose), ("verdict", verdict), ("confirm", confirm), ("faults", faults))
              if s and s.get("previous_runs")]
    if reruns:
        L.append("**Stages run more than once:** " + "; ".join(reruns) + "\n")
    if model and model["meta"].get("ingest_log"):
        L.append("**Data opened before the freeze:** " + "; ".join(
            f"{time.strftime('%m-%d %H:%M', time.gmtime(e['time']))} UTC days {e['days']}"
            for e in model["meta"]["ingest_log"]) + (" — **forced freeze**" if model["meta"].get("forced") else "")
            + "\n")

    # ------------------------------------------------------------ headline
    L.append("## Verdict\n")
    if final:
        L.append(_final_table(final))
    elif verdict:
        L.append(_headline(verdict, confirm, faults))
    else:
        L.append("No verdict yet.\n")

    # ------------------------------------------------------------ sample size
    if power and power.get("mode") == "reference":
        L.append("## Sample-size rule on the training days' noise (A10 Clarification 3)\n")
        L.append(f"{power['notes'][0]} P(bias go | stable) at {power['train_days']} + {power['test_days']} days:\n")
        L.append("| Arm/part | Variant | Rule | Units | P(go) |\n| --- | --- | --- | --- | --- |")
        for k, x in power["fields"].items():
            L.append(f"| {k}{' (report-only)' if x.get('report_only') else ''} | {x['variant']} | {x['rule']} | "
                     f"{x['units']} | {_f(x['design_pass_prob'], '{:.3f}')} |")
        L.append("")
    elif power:
        r = power["recommendation"]
        L.append("## Sample-size rule (after day 2)\n")
        L.append(f"Worst P(go | stable) over primary continuous fields: "
                 + ", ".join(f"{k} test day(s) {_f(v, '{:.3f}')}" for k, v in power["worst_pass_prob"].items())
                 + f". Rule: **{r['test_days']} test day(s)**"
                 + (f", {r['extra_days']} extra healthy day(s)" if r.get("extra_days") else "")
                 + ("" if r.get("reached") else " (0.9 not reached within the allowed days)") + ".\n")

    # ------------------------------------------------------------ choices
    if choose:
        L.append("## Definitions chosen on day 3\n")
        L.append("| Arm | Field | Definition | Knee s* | Note |\n| --- | --- | --- | --- | --- |")
        for arm, r in choose["arms"].items():
            for fid, c in r.items():
                L.append(f"| {arm} | {fid} {FIELD_NAMES.get(fid, '')} | {c['variant']} | {c['knee'] or '–'} | "
                         f"{c.get('note') or ''} |")
        L.append("")

    # ------------------------------------------------------------ decision tables
    for title, st, key in (("Held-out day verdict", verdict, "verdict"), ("Confirmation, pooled days", confirm, "final")):
        if not st:
            continue
        L.append(f"## {title} (days {st['test_days']}, {int(round(st['ci'] * 100))}% intervals)\n")
        for arm, ar in st["arms"].items():
            L.append(f"### {arm} arm\n")
            L.append("| Field | Bias: max pooled \\|b\\| / Δ₀ | Counts: R (upper) → ×FA | Noise ratio | FA: k=2 ratio UB / line; implied | "
                     "Median T_D 25% / 50% | Coverage | P(go\\|stable) | Verdict |\n"
                     "| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
            for fid, r in ar["fields"].items():
                for pn, p in r["parts"].items():
                    if p.get("status") == "n/a" and "reason" in p:
                        L.append(f"| {pn} | {p['reason']} | | | | | | | {r.get(key, r['verdict'])} |")
                        continue
                    b = p.get("bias", {})
                    c = p.get("counts", {})
                    n = p.get("noise", {})
                    fa = p.get("fa", {})
                    d = p.get("detection", {}).get("median_s", {}) or {}
                    oc = p.get("oc", {})
                    bias = f"{_f(b.get('max_abs_pooled_D0'))} ({b.get('status', '–')})" if b else "–"
                    cnt = (f"{_f(c.get('ratio'))} ({_f(c.get('hi'))}) → ×{_f(c.get('mult_hi'), '{:.1f}')} ({c.get('status')})"
                           if c else "–")
                    noise = f"{_f(n.get('ratio'))} ({n.get('status', '–')})" if n else "–"
                    fas = (f"{_f(fa.get('ratio_k2_ub'))} / {_f(fa.get('ratio_go_line'))}; "
                           f"{_f(fa.get('implied_factor'))}× ({fa.get('status')})") if fa else "–"
                    det = f"{_f(d.get('0.25'), '{:.0f}')} / {_f(d.get('0.5'), '{:.0f}')} s" if d else "–"
                    verdict_txt = str(r.get(key, r["verdict"]))
                    if r.get("reasons"):
                        verdict_txt += " – " + "; ".join(r["reasons"])
                    L.append(f"| {pn} ({r['variant']}{', s*=' + str(r['knee']) if r.get('knee') else ''}) | {bias} | {cnt} | "
                             f"{noise} | {fas} | {det} | {_f(p.get('coverage'), '{:.1%}')} | "
                             f"{_f(oc.get('pass_prob'), '{:.2f}')} | {verdict_txt} |")
            L.append("")
            L.append("Resources: " + "; ".join(f"**{k}** {v['status']} ({', '.join(v['passing']) or 'none'})"
                                               for k, v in ar["resources"].items()) + "\n")

    # ------------------------------------------------------------ real faults
    if faults:
        L.append("## Real faults (day 6)\n")
        L.append("Shift of the target field during fault minutes 2–5 against the baseline, one-sided 90% lower "
                 "bound; 60% pools n02 and n03. T_D: Kaplan–Meier median at the frozen threshold, censored at 300 s.\n")
        L.append("| Arm | Fault : field | 30% | 60% | 85% | Status |\n| --- | --- | --- | --- | --- | --- |")
        for arm, s in faults["summary"].items():
            for k, v in s.items():
                cells = []
                for lvl in ("30", "60", "85"):
                    x = v["levels"].get(lvl) or v["levels"].get(int(lvl))
                    if not x:
                        cells.append("–")
                    elif x["kind"] == "cont":
                        cells.append(f"{_f(x['shift_D0'])} Δ₀ (lb {_f(x['lb_D0'])}), T_D {_f(x.get('td_km_median_s'), '{:.0f}')} s")
                    else:
                        cells.append(f"×{_f(x.get('rate_ratio'), '{:.1f}')} (lb ×{_f(x['lb'], '{:.1f}')}), "
                                     f"T_D {_f(x.get('td_km_median_s'), '{:.0f}')} s")
                L.append(f"| {arm} | {k} | " + " | ".join(cells) + f" | {v['status']} |")
        L.append("")
        side = [(e["arm"], e["n"], e["fault"], e["level_pct"], p, f.get("shift_D0")) for e in faults["episodes"]
                for p, f in e["fields"].items() if e["fault"] == "mem" and p.startswith("F3")]
        if side:
            L.append("Memory hog side check (field 3 must not move): " + "; ".join(
                f"{a} ep{n} {lv}%: {_f(s)} Δ₀" for a, n, fl, lv, p, s in side) + ".\n")

    # ------------------------------------------------------------ A10 sections (present only when their stages ran)
    L += _a10_sections(work, faults, final)

    # ------------------------------------------------------------ figures
    figs = []
    try:
        figs += _fig_bias(verdict, D0, figdir)
        figs += _fig_noise(verdict, figdir)
        figs += _fig_alarms(verdict, model, figdir)
        figs += _fig_td(verdict, faults, figdir)
        figs += _fig_counts(verdict, figdir)
        figs += _fig_occupancy(work, cfg, verdict, figdir)
    except Exception as e:  # pragma: no cover - figures must never block the report
        L.append(f"_Figure generation failed: {e!r}_\n")
    if figs:
        L.append("## Figures\n")
        rel = os.path.relpath(figdir, os.path.dirname(os.path.abspath(out)))
        for name, cap in figs:
            L.append(f"![{cap}]({rel}/{name})\n\n*{cap}*\n")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    return out


def _a10_sections(work, faults, final) -> list[str]:
    """Amendment A10's additions: hypotheses, gated and ungated real faults, per-episode T_D, attribution, and the
    descriptive reports. Empty for the kill test (none of these stages or keys exist there)."""
    L = []
    hyp = {arm: ar["hypotheses"] for arm, ar in (final or {}).get("arms", {}).items() if ar.get("hypotheses")}
    if hyp:
        L.append("## Hypotheses (A10 section 4)\n")
        L.append("| Arm | Hypothesis | Status | Confirmed by | Finals |\n| --- | --- | --- | --- | --- |")
        for arm, h in hyp.items():
            for name, x in h.items():
                L.append(f"| {arm} | {name} | **{x['status']}** | {', '.join(x['confirmed_by']) or '–'} | "
                         + "; ".join(f"{f}: {v}" for f, v in x["finals"].items()) + " |")
        L.append("")
    if faults and faults.get("summary_ungated"):
        L.append("## Real faults without the slowed-node gate (A10 section 4, reported beside)\n")
        L.append("| Arm | Fault : field | 60% | 85% | Status |\n| --- | --- | --- | --- | --- |")
        for arm, s in faults["summary_ungated"].items():
            for k, v in s.items():
                cells = []
                for lvl in ("60", "85"):
                    x = v["levels"].get(lvl) or v["levels"].get(int(lvl))
                    cells.append("–" if not x else (f"lb {_f(x['lb_D0'])} Δ₀ ({x['episodes']} ep.)" if x["kind"] == "cont"
                                                    else f"lb ×{_f(x['lb'], '{:.1f}')} ({x['episodes']} ep.)"))
                L.append(f"| {arm} | {k} | " + " | ".join(cells) + f" | {v['status']} |")
        gated = [(e["arm"], e["n"], e["fault"], e["level_pct"], e["node"], e["slowed"]) for e in faults["episodes"]
                 if "slowed" in e]
        L.append("\nSlowed-node gate (local read latency, fault minutes 2–5 against the baseline, 90% interval): "
                 + "; ".join(f"{a} ep{n} {f} {lv}% {nd}: {_f(s.get('pct'), '{:+.0f}')}% "
                             f"[{_f(s.get('pct_lo'), '{:+.0f}')}, {_f(s.get('pct_hi'), '{:+.0f}')}] → "
                             f"{'counts' if s.get('slowed') else 'not counted'}" for a, n, f, lv, nd, s in gated) + "\n")
    if faults and faults.get("td_summary"):
        L.append("## Real-fault T_D per episode (A10 section 7, descriptive)\n")
        L.append("| Arm | Fault | Judged field: KM median, censored, within line | Any field: KM median, censored, "
                 "within line |\n| --- | --- | --- | --- |")
        for arm, s in faults["td_summary"].items():
            for k, v in s.items():
                cell = (lambda x: f"{_f(x['km_median_s'], '{:.0f}')} s, {x['censored']}/{x['episodes']}, "
                                  f"{x['within_line']}/{x['episodes']} ≤ {x['line_s']:.0f} s")
                L.append(f"| {arm} | {k} | {cell(v['judged'])} | {cell(v['any'])} |")
        L.append("")
    att = _load(work, "attribution")
    if att:
        L.append("## Attribution (A10 section 6, descriptive)\n")
        L.append("| Arm | Fault | Episodes | Undetected | Named | Correct |\n| --- | --- | --- | --- | --- | --- |")
        for arm, c in att["confusion"].items():
            for fault, x in c.items():
                L.append(f"| {arm} | {fault} | {x['episodes']} | {x['undetected']} | "
                         + ", ".join(f"{k} {v}" for k, v in x["named"].items()) + f" | {x['correct']} |")
        L.append(f"\n{att['note']}\n")
    rep = _load(work, "reports")
    if rep:
        L.append("## Reports beside the verdict (A10 section 8)\n")
        ex = rep.get("exploratory_cpu")
        if ex:
            L.append(f"**{ex['label']}.** Load bins up to {ex['max_load_pct']:.0f}%: "
                     + "; ".join(f"{arm} {fid}: {x['verdict']}, bias power "
                                 + ", ".join(f"{_f(p, '{:.3f}')}" for p in (x.get("power") or {}).values())
                                 for arm, fs in ex["arms"].items() for fid, x in fs.items()) + "\n")
        kv = rep.get("knee_variants", {})
        if kv.get("arms"):
            L.append("Knee variants (reported only): " + "; ".join(
                f"{arm} {fid}: s* = {x['s_star']}, {x.get('verdict', x.get('note'))}"
                for arm, fs in kv["arms"].items() for fid, x in fs.items()) + "\n")
        gf = rep.get("gate_flags")
        if gf:
            L.append(f"**Gate flags (A10 Clarification 2).** {len(gf['flagged'])} of {gf['episodes']} episodes started "
                     "flagged" + (": " + "; ".join(
                         f"{x['arm']} ep{x['n']} {x['fault']} {x['level_pct']}% {x['node']}: {x['flag']}, "
                         f"{x['gate_crashes']} gate crash{'' if x['gate_crashes'] == 1 else 'es'}"
                         for x in gf["flagged"]) if gf["flagged"] else "") +
                     f". Gate crashes logged: {gf['crashes_total']} in all, {gf['crashes_unflagged']} in episodes "
                     "that started unflagged.\n")
        L.append("Also in `stages/reports.json`: " + ", ".join(k for k in ("burn_in", "hourly_corr", "contention",
                                                                         "disk_use", "gate_flags") if k in rep) + ".\n")
    return L


def _final_table(final) -> str:
    """Final verdict per field and arm: healthy days (after confirmation) combined with the real faults."""
    arms = list(final["arms"])
    fids = list(next(iter(final["arms"].values()))["fields"]) if arms else []
    L = ["Healthy-day verdict (after confirmation) combined with the real-fault checks.\n",
         "| Field | " + " | ".join(arms) + " |", "| --- | " + " | ".join("---" for _ in arms) + " |"]
    for fid in fids:
        cells = []
        for a in arms:
            r = final["arms"][a]["fields"].get(fid, {})
            rf = ", ".join(f"{k.split(':')[0]} {v}" for k, v in (r.get("real_faults") or {}).items())
            cells.append(f"**{r.get('final', '–')}**" + (f" (faults: {rf})" if rf else ""))
        L.append(f"| {fid} {FIELD_NAMES.get(fid, '')} | " + " | ".join(cells) + " |")
    L.append("")
    for a in arms:
        L.append(f"- **{a}** resources: " + "; ".join(f"{k} {v['status']} ({', '.join(v['passing']) or 'none'})"
                                                     for k, v in final["arms"][a]["resources"].items()))
    return "\n".join(L) + "\n"


def _headline(verdict, confirm, faults) -> str:
    lines = []
    key = "final" if confirm else "verdict"
    src = confirm or verdict
    for arm, ar in src["arms"].items():
        go = [f for f, r in ar["fields"].items() if str(r.get(key, r.get("verdict"))).startswith("go")]
        cond = [f for f, r in ar["fields"].items() if str(r.get(key, r.get("verdict"))).startswith("conditional")]
        kill = [f for f, r in ar["fields"].items() if str(r.get(key, r.get("verdict"))).startswith("kill")]
        und = [f for f, r in ar["fields"].items() if str(r.get(key, r.get("verdict"))).startswith("undecided")]
        fl = ""
        if faults and arm in faults["summary"]:
            bad = [k for k, v in faults["summary"][arm].items() if v["status"] == "kill"]
            okf = [k for k, v in faults["summary"][arm].items() if v["status"] == "go"]
            fl = f" Real faults: {len(okf)} target fields go" + (f", killed: {', '.join(bad)}" if bad else "") + "."
        stop = [k for k, v in ar["resources"].items() if str(v["status"]).startswith("STOP")]
        lines.append(f"- **{arm}**: go {', '.join(go) or '–'}; conditional {', '.join(cond) or '–'}; "
                     f"kill {', '.join(kill) or '–'}; undecided {', '.join(und) or '–'}.{fl}"
                     + (" **CPU stop rule triggered.**" if stop else ""))
    return "\n".join(lines) + "\n"


def _fig_bias(verdict, D0, figdir):
    import matplotlib.pyplot as plt
    if not verdict:
        return []
    arms = list(verdict["arms"])
    rows = sorted({pn for a in arms for r in verdict["arms"][a]["fields"].values() for pn, p in r["parts"].items()
                   if "bias" in p})
    if not rows:
        return []
    fig, axes = plt.subplots(len(rows), len(arms), figsize=(4.2 * len(arms), 2.0 * len(rows)), squeeze=False,
                             sharex=True)
    lv = None
    for j, arm in enumerate(arms):
        for i, pn in enumerate(rows):
            ax = axes[i][j]
            p = next((p for r in verdict["arms"][arm]["fields"].values() for n, p in r["parts"].items() if n == pn), None)
            for y, ls in ((0.1, "--"), (0.2, ":")):
                ax.axhline(y, color="0.5", ls=ls, lw=0.8); ax.axhline(-y, color="0.5", ls=ls, lw=0.8)
            if p and "bias" in p:
                b = p["bias"]
                x = np.arange(len(b["pooled"]))
                pt = np.array([v if v is not None else np.nan for v in b["pooled"]], float) / D0
                lo = np.array([v if v is not None else np.nan for v in b["lo"]], float) / D0
                hi = np.array([v if v is not None else np.nan for v in b["hi"]], float) / D0
                ax.errorbar(x, pt, yerr=[pt - lo, hi - pt], fmt="o", ms=3, capsize=2,
                            color="C3" if b["status"] == "kill" else ("C2" if b["status"] == "go" else "C1"))
                for nd in b.get("node_point", []):
                    ax.plot(x, np.array([v if v is not None else np.nan for v in nd], float) / D0, ".", color="0.6", ms=2)
            ax.set_ylim(-0.4, 0.4)
            if j == 0:
                ax.set_ylabel(f"{pn}\nbias / Δ₀", fontsize=8)
            if i == 0:
                ax.set_title(arm, fontsize=9)
            ax.tick_params(labelsize=7)
    for ax in axes[-1]:
        ax.set_xlabel("load bin (5% … 95%)", fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(figdir, "fig1_bias.png"), dpi=130)
    plt.close(fig)
    return [("fig1_bias.png", "Residual bias per load bin with the ±0.1Δ₀ (go) and ±0.2Δ₀ (kill) lines; pooled "
                              "estimate with its interval, grey dots per node")]


def _fig_noise(verdict, figdir):
    import matplotlib.pyplot as plt
    if not verdict:
        return []
    fig, axes = plt.subplots(1, len(verdict["arms"]), figsize=(5 * len(verdict["arms"]), 3), squeeze=False)
    any_ = False
    for j, (arm, ar) in enumerate(verdict["arms"].items()):
        ax = axes[0][j]
        for fid, r in ar["fields"].items():
            for pn, p in r["parts"].items():
                n = p.get("noise")
                if not n or not n.get("sd_bin"):
                    continue
                xs = sorted(int(k) for k in n["sd_bin"])
                ax.plot(xs, [n["sd_bin"][str(k)] if str(k) in n["sd_bin"] else n["sd_bin"].get(k) for k in xs],
                        marker="o", ms=3, label=pn)
                any_ = True
        ax.set_title(arm, fontsize=9); ax.set_xlabel("load bin"); ax.set_ylabel("residual SD (log units)")
        ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(figdir, "fig2_noise.png"), dpi=130)
    plt.close(fig)
    return [("fig2_noise.png", "Residual noise per load bin on the held-out day")] if any_ else []


def _fig_alarms(verdict, model, figdir):
    import matplotlib.pyplot as plt
    if not verdict:
        return []
    fig, axes = plt.subplots(1, len(verdict["arms"]), figsize=(5 * len(verdict["arms"]), 3), squeeze=False)
    for j, (arm, ar) in enumerate(verdict["arms"].items()):
        ax = axes[0][j]
        for i, (fid, r) in enumerate(ar["fields"].items()):
            for pn, p in r["parts"].items():
                fa = p.get("fa")
                if not fa or not fa.get("exposure_test"):
                    continue
                per_day_t = 8640.0 / fa["exposure_test"] * max(1, len(fa.get("per_unit_test", {})))
                per_day_r = 8640.0 / max(fa["exposure_ref"], 1) * max(1, len(fa.get("per_unit_test", {})))
                ax.plot([2, 3], [fa["k2_ref"] * per_day_r, fa["k3_ref"] * per_day_r], "o--", ms=3, color=f"C{i}",
                        alpha=0.6)
                ax.plot([2, 3], [fa["k2_test"] * per_day_t, fa["k3_test"] * per_day_t], "s-", ms=3, color=f"C{i}",
                        label=pn)
        ax.set_yscale("log"); ax.set_xticks([2, 3]); ax.set_xlabel("k"); ax.set_ylabel("excursions per CUSUM per day")
        ax.set_title(f"{arm}: test (solid) vs day 3 (dashed)", fontsize=9)
        ax.legend(fontsize=6, ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(figdir, "fig3_alarms.png"), dpi=130)
    plt.close(fig)
    return [("fig3_alarms.png", "Alarm rate against k: held-out day against day 3, per field")]


def _fig_td(verdict, faults, figdir):
    import matplotlib.pyplot as plt
    if not verdict:
        return []
    fig, ax = plt.subplots(figsize=(7, 3))
    labels, v25, v50 = [], [], []
    for arm, ar in verdict["arms"].items():
        for fid, r in ar["fields"].items():
            for pn, p in r["parts"].items():
                d = (p.get("detection") or {}).get("median_s") or {}
                if d:
                    labels.append(f"{arm[:3]}/{pn}")
                    v25.append(d.get("0.25") or np.nan); v50.append(d.get("0.5") or np.nan)
    if not labels:
        plt.close(fig)
        return []
    x = np.arange(len(labels))
    ax.bar(x - 0.2, v25, 0.4, label="25% loss"); ax.bar(x + 0.2, v50, 0.4, label="50% loss")
    if faults:
        for arm, s in faults["summary"].items():
            for k, v in s.items():
                for lvl, xv in v["levels"].items():
                    t = xv.get("td_km_median_s")
                    lab = f"{arm[:3]}/{k.split(':')[1]}"
                    if lab in labels and t is not None and np.isfinite(t):
                        ax.plot(labels.index(lab), t, "kx", ms=5)
    ax.axhline(120, color="0.4", ls="--", lw=0.8)
    ax.set_xticks(x); ax.set_xticklabels(labels, rotation=60, fontsize=7); ax.set_ylabel("median T_D (s)")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(figdir, "fig5_td.png"), dpi=130)
    plt.close(fig)
    return [("fig5_td.png", "Median detection time: semi-synthetic shifts (bars) and real faults (×, Kaplan–Meier); "
                            "the go line is 2 min")]


def _fig_counts(verdict, figdir):
    import matplotlib.pyplot as plt
    if not verdict:
        return []
    fig, axes = plt.subplots(1, len(verdict["arms"]), figsize=(5 * len(verdict["arms"]), 3), squeeze=False)
    any_ = False
    for j, (arm, ar) in enumerate(verdict["arms"].items()):
        ax = axes[0][j]
        for fid, r in ar["fields"].items():
            for pn, p in r["parts"].items():
                c = p.get("counts")
                if not c or not c.get("by_bin"):
                    continue
                bb = sorted((int(k), v) for k, v in c["by_bin"].items())
                xs = [k for k, (o, e) in bb if e and e > 0]
                ys = [o / e for k, (o, e) in bb if e and e > 0]
                ax.plot(xs, ys, marker="o", ms=3, label=pn)
                any_ = True
        ax.axhline(1.0, color="0.5", lw=0.8)
        ax.set_title(arm, fontsize=9); ax.set_xlabel("load bin"); ax.set_ylabel("observed / expected count")
        ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(figdir, "fig6_counts.png"), dpi=130)
    plt.close(fig)
    return [("fig6_counts.png", "Count fields: observed over expected rate per load bin on the held-out day")] if any_ else []


def _fig_occupancy(work, cfg, verdict, figdir):
    """H2b preview: occupancy signals against demand, and false alarms of a static day-2 99.9th-percentile
    threshold per load bin on the held-out days."""
    import matplotlib.pyplot as plt
    if not verdict:
        return []
    test_days = verdict["test_days"]
    sigs = ["psi_cpu_frac", "psi_io_frac", "psi_mem_frac", "cpu_busy_frac", "disk_util"]
    fig, axes = plt.subplots(2, len(cfg["arms"]), figsize=(5 * len(cfg["arms"]), 5.5), squeeze=False)
    rows = []
    for j, (arm, spec) in enumerate(cfg["arms"].items()):
        frames = [load_intervals(work, n) for n in spec["nodes"]]
        frames = [f for f in frames if not f.empty]
        if not frames:
            continue
        df = pd.concat(frames, ignore_index=True)
        df["usable"] = df["usable"].astype(str).str.lower().isin(["true", "1"])
        df = C.apply_hotspot_rule(df, cfg)
        tr = df[(df["day"] == 2) & df["usable"]]
        te = df[df["day"].isin(test_days) & df["usable"]]
        for s in sigs:
            if s not in df:
                continue
            med = te.groupby("bin")[s].median()
            axes[0][j].plot(med.index, med.values, marker="o", ms=3, label=s)
            thr = tr[s].quantile(0.999) if len(tr) else np.nan
            fa = te.groupby("bin")[s].apply(lambda x: float(np.mean(x > thr)) if np.isfinite(thr) else np.nan)
            axes[1][j].plot(fa.index, fa.values, marker="o", ms=3, label=s)
            rows.append((arm, s, thr, float(np.nanmean(te[s] > thr)) if np.isfinite(thr) else np.nan))
        axes[0][j].set_title(arm, fontsize=9); axes[0][j].set_ylabel("median (fraction)"); axes[0][j].legend(fontsize=6)
        axes[1][j].set_ylabel("share above day-2 p99.9"); axes[1][j].set_xlabel("load bin"); axes[1][j].set_yscale("symlog", linthresh=1e-3)
    fig.tight_layout()
    fig.savefig(os.path.join(figdir, "fig4_occupancy.png"), dpi=130)
    plt.close(fig)
    pd.DataFrame(rows, columns=["arm", "signal", "day2_p999", "test_share_above"]).to_csv(
        os.path.join(figdir, "h2b_static_thresholds.csv"), index=False)
    return [("fig4_occupancy.png", "H2b preview: occupancy signals against demand (top) and the alarm share of a "
                                   "static day-2 99.9th-percentile threshold per load bin (bottom)")]
