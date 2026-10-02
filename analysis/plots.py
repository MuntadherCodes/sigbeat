"""Figures (matplotlib, vector PDF + PNG, no baked-in titles; captions live in the paper).

Palette: Okabe-Ito (colour-blind safe), one fixed colour and marker per detector so a
detector keeps its identity across every figure regardless of which others are shown.
The two SIG-φ configurations share the vermillion hue family: sigphi is a solid line with
open circles, sigphi-rel (PROTOCOL §11 A1) a darker dashed line with filled triangles.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

DETECTOR_STYLE = {
    "sigphi":        {"color": "#D55E00", "marker": "o", "label": "SIG-φ", "lw": 2.2, "z": 5},
    "sigphi-rel":    {"color": "#8C3A00", "marker": "^", "label": "SIG-φ (peer-relative)", "lw": 2.0, "z": 5,
                      "ls": "--", "filled": True},
    "phi-cassandra": {"color": "#0072B2", "marker": "s", "label": "φ (Cassandra)", "lw": 1.8, "z": 4},
    "phi-normal":    {"color": "#56B4E9", "marker": "^", "label": "φ (normal / Akka)", "lw": 1.8, "z": 3},
    "phi-oob":       {"color": "#009E73", "marker": "D", "label": "φ + out-of-band", "lw": 1.8, "z": 3},
    "iaso":          {"color": "#CC79A7", "marker": "v", "label": "IASO (local)", "lw": 1.8, "z": 2},
    "iaso-majority": {"color": "#E69F00", "marker": "P", "label": "IASO (majority)", "lw": 1.8, "z": 2},
    "timeout":       {"color": "#7F7F7F", "marker": "x", "label": "timeout", "lw": 1.6, "z": 1},
}
DETECTOR_ORDER = ["timeout", "phi-cassandra", "phi-normal", "phi-oob", "iaso", "iaso-majority", "sigphi", "sigphi-rel"]
SPIKE_KIND_STYLE = {"spike": {"label": "cluster-wide spike", "hatch": "", "alpha": 0.9},
                    "spike-single": {"label": "single-node spike", "hatch": "///", "alpha": 0.45}}
RESOURCES = ("cpu", "mem", "disk", "net")
SEVERITIES = ("low", "med", "high")
VARIANT_COLORS = ["#D55E00", "#0072B2", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#7F7F7F"]

plt.rcParams.update({
    "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#E5E5E5", "grid.linewidth": 0.6,
    "legend.frameon": False, "figure.dpi": 110, "savefig.dpi": 200, "pdf.fonttype": 42,
})


def _style(d: str) -> dict:
    return DETECTOR_STYLE.get(d, {"color": "#333333", "marker": ".", "label": d, "lw": 1.5, "z": 1})


def _line_kw(s: dict, ms: float = 4.5) -> dict:
    """Line/marker keyword arguments from a style entry (dashed + filled marker for sigphi-rel)."""
    return {"color": s["color"], "marker": s["marker"], "ms": ms, "lw": s["lw"], "label": s["label"],
            "zorder": s["z"], "ls": s.get("ls", "-"),
            "markerfacecolor": s["color"] if s.get("filled") else "white", "markeredgewidth": 1.2}


def save(fig, out_dir: Path, name: str) -> list:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for ext in ("pdf", "png"):
        p = out_dir / f"{name}.{ext}"
        fig.savefig(p, bbox_inches="tight")
        paths.append(p)
    plt.close(fig)
    return paths


def _lambda_axis(ax, linthresh: float = 0.1):
    ax.set_xscale("symlog", linthresh=linthresh)
    ax.set_xlabel("mistake rate λ_M (per monitor-hour, symlog)")


def curves_per_resource(curves: pd.DataFrame, out_dir, name: str = "fig_curves",
                        col_prefix: str = "median_T_D_", lam_max: Optional[float] = None) -> list:
    """Mistake-rate-vs-detection-time curves, one panel per resource, all detectors."""
    fig, axes = plt.subplots(2, 2, figsize=(8.5, 6.4), sharex=True, sharey=True)
    for ax, r in zip(axes.ravel(), RESOURCES):
        col = f"{col_prefix}{r}"
        for d in DETECTOR_ORDER:
            c = curves[curves["detector"] == d].dropna(subset=["lambda_M", col]).sort_values(["lambda_M", col])
            if c.empty:
                continue
            ax.plot(c["lambda_M"], c[col], **_line_kw(_style(d)))
        ax.text(0.5, 0.96, r, transform=ax.transAxes, ha="center", va="top", fontsize=10, fontweight="bold")
        _lambda_axis(ax)
        ax.set_ylabel("median T_D (s)")
        if lam_max is not None:
            ax.axvline(lam_max, color="#BBBBBB", lw=0.8, ls="--")
    for ax in axes[0]:
        ax.set_xlabel("")
    for ax in axes[:, 1]:
        ax.set_ylabel("")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    if not handles:
        handles, labels = axes.ravel()[1].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=min(4, max(1, len(handles))), bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout()
    return save(fig, out_dir, name)


def curves_overall(curves: pd.DataFrame, out_dir, name: str = "fig_curves_all", lam_max: Optional[float] = None) -> list:
    fig, ax = plt.subplots(figsize=(5.2, 3.8))
    for d in DETECTOR_ORDER:
        c = curves[curves["detector"] == d].dropna(subset=["lambda_M", "median_T_D"]).sort_values(["lambda_M", "median_T_D"])
        if c.empty:
            continue
        ax.plot(c["lambda_M"], c["median_T_D"], **_line_kw(_style(d)))
    _lambda_axis(ax)
    ax.set_ylabel("median T_D over fault episodes (s)")
    if lam_max is not None:
        ax.axvline(lam_max, color="#BBBBBB", lw=0.8, ls="--")
    ax.legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    return save(fig, out_dir, name)


def td_boxplots(ep: pd.DataFrame, out_dir, name: str = "fig_td_boxplots", detectors: Optional[list] = None,
                value: str = "T_D_median") -> list:
    """Per-cell (resource x severity) boxplots of episode-level T_D, one box per detector."""
    dets = [d for d in DETECTOR_ORDER if d in set(ep["detector"].astype(str))] if detectors is None else detectors
    fig, axes = plt.subplots(1, 4, figsize=(11, 3.4), sharey=True)
    width = 0.8 / max(1, len(dets))
    for ax, r in zip(axes, RESOURCES):
        for j, d in enumerate(dets):
            s = _style(d)
            data, pos = [], []
            for i, sev in enumerate(SEVERITIES):
                v = ep[(ep["fault"] == r) & (ep["severity"] == sev) & (ep["detector"] == d)][value].dropna().to_numpy()
                if len(v):
                    data.append(v); pos.append(i + (j - (len(dets) - 1) / 2) * width)
            if data:
                bp = ax.boxplot(data, positions=pos, widths=width * 0.85, patch_artist=True, showfliers=True,
                                flierprops={"marker": ".", "markersize": 3, "markeredgecolor": s["color"]},
                                medianprops={"color": "black", "lw": 1.2}, whiskerprops={"color": s["color"]},
                                capprops={"color": s["color"]},
                                boxprops={"facecolor": s["color"], "alpha": 0.55, "edgecolor": s["color"],
                                          "hatch": "///" if s.get("ls") == "--" else ""})
                bp["boxes"][0].set_label(s["label"])
        ax.set_xticks(range(len(SEVERITIES)))
        ax.set_xticklabels(SEVERITIES)
        ax.text(0.02, 0.96, r, transform=ax.transAxes, ha="left", va="top", fontsize=10, fontweight="bold")
        ax.set_xlabel("severity")
    axes[0].set_ylabel("episode T_D (s, censored at window)")
    handles, labels = [], []
    for ax in axes:
        h, l = ax.get_legend_handles_labels()
        for hh, ll in zip(h, l):
            if ll not in labels:
                handles.append(hh); labels.append(ll)
    if handles:
        fig.legend(handles, labels, loc="lower center", ncol=min(len(handles), 7), bbox_to_anchor=(0.5, -0.08))
    fig.tight_layout()
    return save(fig, out_dir, name)


def confusion_heatmap(cm: pd.DataFrame, out_dir, name: str = "fig_attribution_confusion") -> list:
    fig, ax = plt.subplots(figsize=(4.6, 3.6))
    vals = cm.to_numpy(dtype=float)
    row_tot = vals.sum(axis=1, keepdims=True)
    frac = np.divide(vals, row_tot, out=np.zeros_like(vals), where=row_tot > 0)
    im = ax.imshow(frac, cmap="Blues", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(cm.shape[1])); ax.set_xticklabels(list(cm.columns), rotation=30, ha="right")
    ax.set_yticks(range(cm.shape[0])); ax.set_yticklabels(list(cm.index))
    ax.set_xlabel("attributed resource (first T→S)")
    ax.set_ylabel("injected resource")
    ax.grid(False)
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            v = int(vals[i, j])
            ax.text(j, i, str(v), ha="center", va="center", fontsize=9,
                    color="white" if frac[i, j] > 0.6 else "black")
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cb.set_label("row fraction")
    fig.tight_layout()
    return save(fig, out_dir, name)


def overhead_bars(oh: dict, out_dir, name: str = "fig_overhead") -> list:
    """Three small panels: signature share of gossip payload, sender CPU, monitor compute per detector."""
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.2))
    ax = axes[0]
    vals = [oh.get("sig_bytes_ratio_median", float("nan")) * 100, oh.get("sig_bytes_ratio_p95", float("nan")) * 100]
    ax.bar(["median", "p95"], vals, color=["#56B4E9", "#0072B2"], width=0.6)
    for i, v in enumerate(vals):
        if not math.isnan(v):
            ax.text(i, v, f"{v:.1f} %", ha="center", va="bottom", fontsize=8)
    ax.set_ylabel("signature / gossip state bytes (%)")
    ax = axes[1]
    vals = [oh.get("sender_cpu_pct_median", float("nan")), oh.get("sender_cpu_pct_p95", float("nan"))]
    ax.bar(["median", "p95"], vals, color=["#56B4E9", "#0072B2"], width=0.6)
    ax.axhline(0.5, color="#D55E00", lw=1, ls="--")
    ax.text(1.35, 0.5, "H2 bound 0.5 %", color="#D55E00", fontsize=7, va="bottom", ha="right")
    ax.set_ylabel("collector CPU (% of one core)")
    ax = axes[2]
    mc = oh.get("monitor_compute")
    if mc is not None and len(mc):
        mc = mc.set_index("detector").reindex([d for d in DETECTOR_ORDER if d in set(mc["detector"])])
        x = np.arange(len(mc))
        ax.bar(x - 0.2, mc["p50_ns"] / 1000.0, width=0.4, color=[_style(d)["color"] for d in mc.index], alpha=0.9, label="p50")
        ax.bar(x + 0.2, mc["p99_ns"] / 1000.0, width=0.4, color=[_style(d)["color"] for d in mc.index], alpha=0.4, label="p99")
        ax.set_xticks(x); ax.set_xticklabels([_style(d)["label"] for d in mc.index], rotation=30, ha="right", fontsize=7)
        ax.legend(fontsize=7)
    ax.set_ylabel("interpret() µs per call")
    fig.tight_layout()
    return save(fig, out_dir, name)


def sensitivity_family(points: pd.DataFrame, out_dir, name: str = "fig_sensitivity",
                       col: str = "median_T_D") -> list:
    """SIG-phi curves varying one factor at a time: fusion, window, tau_s, gamma (from the sigphi
    sweep) and min_peers (from the sigphi-rel sweep, PROTOCOL §11 A1) — one panel per factor."""
    from sweeps import SIG_DEFAULTS
    panels = [("sigphi", "fusion", "fusion"), ("sigphi", "window", "window N"), ("sigphi", "tau_s", "τ (s)"),
              ("sigphi", "gamma", "γ"), ("sigphi-rel", "min_peers", "min_peers (SIG-φ rel.)")]
    panels = [pn for pn in panels if pn[0] in set(points["detector"].astype(str))
              and pn[1] in points.columns and points[points["detector"] == pn[0]][pn[1]].notna().any()]
    if not panels:
        return []
    fig, axes = plt.subplots(1, len(panels), figsize=(3.0 * len(panels), 3.2), sharey=True, squeeze=False)
    axes = axes[0]
    for ax, (key, f, label) in zip(axes, panels):
        p = points[points["detector"] == key]
        defaults = SIG_DEFAULTS[key]
        others = [k for k in ("fusion", "window", "tau_s", "gamma", "min_peers") if k != f and k in defaults and k in p.columns]
        base = p.copy()
        for k in others:
            dv = defaults[k]
            base = base[base[k].astype(str) == str(dv)] if k == "fusion" else base[np.isclose(base[k].astype(float), float(dv))]
        vals = sorted(base[f].dropna().unique(), key=lambda v: (str(type(v)), v))
        for i, v in enumerate(vals):
            g = base[base[f] == v].groupby("threshold").agg(lambda_M=("lambda_M", "mean"), T=(col, "median")).reset_index()
            g = g.dropna().sort_values(["lambda_M", "T"])
            if g.empty:
                continue
            is_def = str(v) == str(defaults[f]) or (f != "fusion" and np.isclose(float(v), float(defaults[f])))
            vs = v if f == "fusion" else (f"{float(v):g}")
            ax.plot(g["lambda_M"], g["T"], marker="o", ms=3.5, lw=2.2 if is_def else 1.4,
                    ls="--" if key == "sigphi-rel" else "-",
                    color=VARIANT_COLORS[i % len(VARIANT_COLORS)], label=f"{label} = {vs}" + (" (default)" if is_def else ""))
        _lambda_axis(ax)
        ax.set_xlabel("")
        ax.legend(fontsize=7, loc="upper right")
    axes[0].set_ylabel("median T_D (s)")
    fig.supxlabel("mistake rate λ_M (per monitor-hour, symlog)", fontsize=9)
    fig.tight_layout()
    return save(fig, out_dir, name)


def spike_kinds_bars(spikes: pd.DataFrame, out_dir, name: str = "fig_spike_kinds",
                     detectors: Optional[list] = None) -> list:
    """Mistakes per monitor-hour per detector during the two spike kinds (PROTOCOL §11 A1), the
    two kinds side by side for every detector (pooled over episodes: Σ mistakes / Σ pair-hours).
    `spikes` is the spike_mistakes table (columns spike_kind, detector, mistakes, pair_seconds)."""
    if spikes is None or len(spikes) == 0 or "spike_kind" not in spikes.columns:
        return []
    kinds = [k for k in SPIKE_KIND_STYLE if k in set(spikes["spike_kind"].astype(str))]
    dets = detectors or [d for d in DETECTOR_ORDER if d in set(spikes["detector"].astype(str))]
    if not kinds or not dets:
        return []
    pooled = spikes.groupby(["detector", "spike_kind"]).agg(mistakes=("mistakes", "sum"),
                                                            pair_seconds=("pair_seconds", "sum")).reset_index()
    pooled["rate"] = pooled["mistakes"] / (pooled["pair_seconds"] / 3600.0).replace(0, np.nan)
    rate = {(r.detector, r.spike_kind): float(r.rate) for r in pooled.itertuples()}
    fig, ax = plt.subplots(figsize=(max(4.5, 1.1 * len(dets) + 1.5), 3.4))
    width = 0.8 / len(kinds)
    x = np.arange(len(dets))
    for j, kind in enumerate(kinds):
        ks = SPIKE_KIND_STYLE[kind]
        vals = [rate.get((d, kind), float("nan")) for d in dets]
        pos = x + (j - (len(kinds) - 1) / 2) * width
        ax.bar(pos, [0 if math.isnan(v) else v for v in vals], width=width * 0.92,
               color=[_style(d)["color"] for d in dets], alpha=ks["alpha"], hatch=ks["hatch"],
               edgecolor=[_style(d)["color"] for d in dets], linewidth=0.8, label=ks["label"])
        for xi, v in zip(pos, vals):
            if not math.isnan(v):
                ax.text(xi, v, f"{v:.2g}", ha="center", va="bottom", fontsize=6.5)
    ax.set_xticks(x)
    ax.set_xticklabels([_style(d)["label"] for d in dets], rotation=30, ha="right", fontsize=7.5)
    ax.set_ylabel("mistakes per monitor-hour during spike")
    handles = [plt.Rectangle((0, 0), 1, 1, facecolor="#7F7F7F", edgecolor="#7F7F7F", alpha=SPIKE_KIND_STYLE[k]["alpha"],
                             hatch=SPIKE_KIND_STYLE[k]["hatch"]) for k in kinds]
    ax.legend(handles, [SPIKE_KIND_STYLE[k]["label"] for k in kinds], fontsize=7, loc="upper left")
    fig.tight_layout()
    return save(fig, out_dir, name)


def km_curves(km_by_detector: dict, out_dir, name: str) -> list:
    """Kaplan-Meier survival (1 - detected fraction) vs time for one cell."""
    fig, ax = plt.subplots(figsize=(4.6, 3.4))
    for d, km in km_by_detector.items():
        if not km.times:
            continue
        s = _style(d)
        ax.step([0] + km.times, [1.0] + km.survival, where="post", color=s["color"], lw=s["lw"], label=s["label"],
                ls=s.get("ls", "-"))
    ax.set_xlabel("time since injection (s)")
    ax.set_ylabel("fraction not yet detected")
    ax.set_ylim(0, 1.02)
    ax.legend(fontsize=7)
    fig.tight_layout()
    return save(fig, out_dir, name)
