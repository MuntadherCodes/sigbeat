"""EXPLORATORY (Q1). Hourly residuals vs compaction state, and the event study around large merges.

Reads explore/tables/{residuals,state,events}.csv.gz|csv (from q1_build.py). Writes figures to explore/figs/ and
tables to explore/tables/. The analysis plan is fixed in explore/LOG.md (2026-10-09 23:25) before any residual
was looked at. Run from killtest/:  .venv/bin/python results/killtest/explore/q1_analyze.py
"""
from __future__ import annotations

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402
import numpy as np                # noqa: E402
import pandas as pd               # noqa: E402

EX = "results/killtest/explore"
T = os.path.join(EX, "tables")
FG = os.path.join(EX, "figs")
D0 = 0.28768207245178085
FIELDS = ["F2", "F3", "F5", "F7"]
CONT = {"F2", "F3", "F7"}
WIN = 2 * 3600.0
MIN_BIN = 20
MIN_HOUR = 60
ARMS = {"shared": ["n01", "n02", "n03"], "dedicated": ["d01", "d02", "d03"]}
TAG = "EXPLORATORY - not a pre-registered result"


def load():
    R = pd.read_csv(os.path.join(T, "residuals.csv.gz"))
    S = pd.read_csv(os.path.join(T, "state.csv.gz"))
    E = pd.read_csv(os.path.join(T, "events.csv"))
    R["hour"] = np.floor(R["t"] / 3600.0) * 3600.0
    S["hour"] = np.floor(S["t"] / 3600.0) * 3600.0
    return R, S, E


def hourly(R, S):
    rows = []
    for (node, field, hour), g in R.groupby(["node", "field", "hour"]):
        if len(g) < MIN_HOUR:
            continue
        if field in CONT:
            v = float(g["e"].mean() / D0)
        else:
            v = float(np.log(g["n"].sum() / g["mu"].sum())) if g["mu"].sum() > 0 and g["n"].sum() > 0 else np.nan
        rows.append({"node": node, "field": field, "hour": hour, "day": int(g["day"].iloc[0]), "resid": v,
                     "n": len(g)})
    H = pd.DataFrame(rows)
    st = S.groupby(["node", "hour"]).agg(used_frac=("used_frac", "mean"), sstables=("j_tbl_live_sstables", "mean"),
                                         steal=("steal_frac", "mean"), load=("load_pct", "mean")).reset_index()
    return H.merge(st, on=["node", "hour"], how="left")


def spearman(x, y):
    m = np.isfinite(x) & np.isfinite(y)
    if m.sum() < 10:
        return np.nan
    return float(pd.Series(x[m]).rank().corr(pd.Series(y[m]).rank()))


def fig_hourly(H, measure, label):
    out = []
    for arm, nodes in ARMS.items():
        fig, axes = plt.subplots(len(FIELDS), len(nodes), figsize=(11, 10), squeeze=False, sharex="col")
        for i, f in enumerate(FIELDS):
            for j, n in enumerate(nodes):
                ax = axes[i][j]
                g = H[(H.node == n) & (H.field == f)]
                sc = ax.scatter(g[measure], g["resid"], c=g["day"], cmap="viridis", vmin=2, vmax=7, s=8)
                rho = spearman(g[measure].to_numpy(float), g["resid"].to_numpy(float))
                gw = g.copy()
                gw["rw"] = gw["resid"] - gw.groupby("day")["resid"].transform("mean")
                gw["mw"] = gw[measure] - gw.groupby("day")[measure].transform("mean")
                rho_w = spearman(gw["mw"].to_numpy(float), gw["rw"].to_numpy(float))
                out.append({"arm": arm, "node": n, "field": f, "measure": measure, "rho": rho, "rho_within_day": rho_w,
                            "hours": int(g["resid"].notna().sum())})
                ax.set_title(f"{n} {f}  ρ={rho:.2f} (within-day {rho_w:.2f})", fontsize=8)
                ax.axhline(0, color="0.6", lw=0.6)
                if j == 0:
                    ax.set_ylabel("log(O/E)" if f not in CONT else "mean e / Δ₀", fontsize=8)
                if i == len(FIELDS) - 1:
                    ax.set_xlabel(label, fontsize=8)
                ax.tick_params(labelsize=7)
        fig.colorbar(sc, ax=axes, shrink=0.5, label="day")
        fig.suptitle(f"{TAG}\n{arm} arm: hourly mean frozen-model residual vs {label}, days 2-7", fontsize=9)
        p = os.path.join(FG, f"q1a_{arm}_{measure}.png")
        fig.savefig(p, dpi=110)
        plt.close(fig)
    return out


def fig_timeline(H):
    fig, axes = plt.subplots(len(FIELDS) + 2, 2, figsize=(13, 12), squeeze=False, sharex=True)
    for j, (arm, nodes) in enumerate(ARMS.items()):
        for n in nodes:
            g = H[(H.node == n) & (H.field == "F2")].sort_values("hour")
            x = pd.to_datetime(g["hour"], unit="s")
            axes[0][j].plot(x, g["used_frac"], lw=0.8, label=n)
            axes[1][j].plot(x, g["sstables"], lw=0.8, label=n)
            for i, f in enumerate(FIELDS):
                gf = H[(H.node == n) & (H.field == f)].sort_values("hour")
                axes[i + 2][j].plot(pd.to_datetime(gf["hour"], unit="s"), gf["resid"], lw=0.7, label=n)
        axes[0][j].set_title(f"{arm}", fontsize=9)
        axes[0][j].set_ylabel("data-disk used", fontsize=8)
        axes[1][j].set_ylabel("live SSTables", fontsize=8)
        for i, f in enumerate(FIELDS):
            axes[i + 2][j].set_ylabel(f + (" e/Δ₀" if f in CONT else " log O/E"), fontsize=8)
            axes[i + 2][j].axhline(0, color="0.6", lw=0.6)
        axes[0][j].legend(fontsize=7)
    for ax in axes.ravel():
        ax.tick_params(labelsize=7)
    fig.suptitle(f"{TAG}\nhourly compaction state and hourly residuals over days 2-7", fontsize=9)
    fig.savefig(os.path.join(FG, "q1a_timeline.png"), dpi=110)
    plt.close(fig)


def window_stat(Rn, field, lo_a, hi_a, lo_b, hi_b):
    """Bin-matched after - before; weights min(n_before, n_after) over bins with >= MIN_BIN on both sides."""
    A = Rn[(Rn.t >= lo_a) & (Rn.t < hi_a)]
    B = Rn[(Rn.t >= lo_b) & (Rn.t < hi_b)]
    num, den = 0.0, 0.0
    for b in sorted(set(A["bin"]) & set(B["bin"])):
        a, bb = A[A["bin"] == b], B[B["bin"] == b]
        if len(a) < MIN_BIN or len(bb) < MIN_BIN:
            continue
        if field in CONT:
            d = (bb["e"].mean() - a["e"].mean()) / D0
        else:
            if a["n"].sum() <= 0 or bb["n"].sum() <= 0:
                continue
            d = np.log(bb["n"].sum() / bb["mu"].sum()) - np.log(a["n"].sum() / a["mu"].sum())
        w = min(len(a), len(bb))
        num, den = num + w * d, den + w
    return (num / den if den > 0 else np.nan), den


def conf_stat(Sn, col, lo_a, hi_a, lo_b, hi_b):
    a = Sn[(Sn.t >= lo_a) & (Sn.t < hi_a)][col]
    b = Sn[(Sn.t >= lo_b) & (Sn.t < hi_b)][col]
    return float(b.mean() - a.mean()) if len(a) and len(b) else np.nan


def event_study(R, S, E):
    big = E[E.in_run & E.big & E.dur_s.notna()].copy()
    allbig = E[E.big & E.dur_s.notna()]
    rows = []
    Rg = {k: g for k, g in R.groupby(["node", "field"])}
    Sg = {k: g for k, g in S.groupby("node")}
    for _, ev in big.iterrows():
        n, arm = ev["node"], ("shared" if ev["node"].startswith("n") else "dedicated")
        lo_b, hi_a = ev["start"] - WIN, ev["end"] + WIN
        others = allbig[(allbig.node == n) & (allbig.id != ev["id"])]
        overlap = bool(((others.end > lo_b) & (others.start < hi_a)).any())
        ctrl = [c for c in ARMS[arm] if c != n]
        cbig = allbig[allbig.node.isin(ctrl)]
        ctrl_merge = bool(((cbig.end > lo_b) & (cbig.start < hi_a)).any())
        rec = {"node": n, "arm": arm, "id": ev["id"], "start": ev["start"], "end": ev["end"],
               "gb_in": ev["bytes_in"] / 1e9, "dur_s": ev["dur_s"], "overlap": overlap,
               "control_merges_in_window": ctrl_merge}
        for f in FIELDS:
            d, w = window_stat(Rg.get((n, f), R.iloc[:0]), f, lo_b, ev["start"], ev["end"], hi_a)
            dc = [window_stat(Rg.get((c, f), R.iloc[:0]), f, lo_b, ev["start"], ev["end"], hi_a)[0] for c in ctrl]
            dc = [x for x in dc if np.isfinite(x)]
            rec[f"{f}_d"], rec[f"{f}_w"] = d, w
            rec[f"{f}_ctrl"] = float(np.mean(dc)) if dc else np.nan
            rec[f"{f}_did"] = d - rec[f"{f}_ctrl"] if np.isfinite(d) and dc else np.nan
            # during-merge window vs before (reported separately)
            rec[f"{f}_during"] = window_stat(Rg.get((n, f), R.iloc[:0]), f, lo_b, ev["start"], ev["start"],
                                             ev["end"])[0]
        Sn = Sg[n]
        for col in ("steal_frac", "load_pct", "used_frac", "j_tbl_live_sstables"):
            rec[f"{col}_d"] = conf_stat(Sn, col, lo_b, ev["start"], ev["end"], hi_a)
        rows.append(rec)
    return pd.DataFrame(rows)


def summarise(ES):
    out = []
    for sub, m in (("all", np.ones(len(ES), bool)), ("no_overlap", ~ES.overlap.to_numpy())):
        X = ES[m]
        for arm in ARMS:
            Y = X[X.arm == arm]
            for f in FIELDS:
                for kind in ("d", "did", "during"):
                    v = Y[f"{f}_{kind}"].dropna()
                    out.append({"subset": sub, "arm": arm, "field": f, "stat": kind, "events": len(v),
                                "mean": v.mean(), "median": v.median(), "positive": int((v > 0).sum())})
            for c in ("steal_frac", "load_pct", "used_frac", "j_tbl_live_sstables"):
                v = Y[f"{c}_d"].dropna()
                out.append({"subset": sub, "arm": arm, "field": c, "stat": "after-before", "events": len(v),
                            "mean": v.mean(), "median": v.median(), "positive": int((v > 0).sum())})
    return pd.DataFrame(out)


def fig_events(ES):
    fig, axes = plt.subplots(2, 4, figsize=(13, 6), squeeze=False)
    for i, arm in enumerate(ARMS):
        for j, f in enumerate(FIELDS):
            ax = axes[i][j]
            Y = ES[ES.arm == arm]
            for k, (col, lab) in enumerate(((f"{f}_d", "merging node"), (f"{f}_ctrl", "controls"),
                                           (f"{f}_did", "difference"))):
                v = Y[col].dropna().to_numpy()
                vo = Y[~Y.overlap][col].dropna().to_numpy()
                ax.boxplot([v], positions=[k], widths=0.5, showfliers=False)
                ax.scatter(k + (np.random.default_rng(1).random(len(v)) - 0.5) * 0.3, v, s=4, color="0.6")
                ax.scatter([k + 0.3], [np.median(vo)] if len(vo) else [np.nan], marker="D", color="C3", s=18)
            ax.axhline(0, color="0.5", lw=0.6)
            ax.set_xticks([0, 1, 2], ["merging", "controls", "diff"], fontsize=7)
            ax.set_title(f"{arm} {f}", fontsize=8)
            ax.set_ylabel("after − before" + (" (Δ₀)" if f in CONT else " (log O/E)"), fontsize=7)
            ax.tick_params(labelsize=7)
    fig.suptitle(f"{TAG}\nlarge merges (≥2 GB in), bin-matched residual change, 2 h after vs 2 h before; "
                 "red diamond = median of non-overlapping events", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(FG, "q1b_events.png"), dpi=110)
    plt.close(fig)


def main():
    R, S, E = load()
    H = hourly(R, S)
    H.to_csv(os.path.join(T, "hourly.csv"), index=False)
    rho = fig_hourly(H, "used_frac", "data-disk used (fraction)") + fig_hourly(H, "sstables", "live SSTables")
    rho += fig_hourly(H, "steal", "steal fraction")
    pd.DataFrame(rho).to_csv(os.path.join(T, "q1a_spearman.csv"), index=False)
    fig_timeline(H)
    ES = event_study(R, S, E)
    ES.to_csv(os.path.join(T, "q1b_events.csv"), index=False)
    SM = summarise(ES)
    SM.to_csv(os.path.join(T, "q1b_summary.csv"), index=False)
    fig_events(ES)
    pd.set_option("display.width", 200)
    print(pd.DataFrame(rho).pivot_table(index=["arm", "field"], columns=["measure", "node"], values="rho").round(2))
    print(pd.DataFrame(rho).pivot_table(index=["arm", "field"], columns=["measure", "node"],
                                        values="rho_within_day").round(2))
    print("events", len(ES), "overlap", int(ES.overlap.sum()), "control merges in window",
          int(ES.control_merges_in_window.sum()))
    print(SM.round(3).to_string())


if __name__ == "__main__":
    main()
