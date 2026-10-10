"""EXPLORATORY (Q2 part 1). Size of the data-disk-use effect on frozen-model residuals, days 3-7, within load bins.
Plan: explore/LOG.md, 2026-10-09 23:39. Run from killtest/:  .venv/bin/python results/killtest/explore/q2_size.py
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd
from scipy.optimize import brentq

T = "results/killtest/explore/tables"
D0 = 0.28768207245178085
KILL = 0.20
REPS, SEED = 500, 4242
DAYS = [3, 4, 5, 6, 7]


def data():
    R = pd.read_csv(os.path.join(T, "residuals.csv.gz"))
    R = R[R.field.isin(["F2", "F3", "F5"]) & R.day.isin(DAYS)].copy()
    S = pd.read_csv(os.path.join(T, "state.csv.gz"), usecols=["node", "t", "used_frac"])
    R["tk"] = np.round(R["t"]).astype(np.int64)
    S["tk"] = np.round(S["t"]).astype(np.int64)
    R = R.merge(S[["node", "tk", "used_frac"]], on=["node", "tk"], how="left")
    R = R[np.isfinite(R.used_frac)]
    R["hour"] = (R["t"] // 3600).astype(np.int64)
    return R


def ols_b(y, z, bins):
    """b in y ~ bin FE + b z (within-bin demeaning)."""
    df = pd.DataFrame({"y": y, "z": z, "b": bins})
    yd = df.y - df.groupby("b").y.transform("mean")
    zd = df.z - df.groupby("b").z.transform("mean")
    den = float((zd * zd).sum())
    b = float((zd * yd).sum() / den) if den > 0 else np.nan
    ssr0 = float((yd * yd).sum())
    ssr1 = float(((yd - b * zd) ** 2).sum())
    return b, (ssr0 - ssr1) / ssr0 if ssr0 > 0 else np.nan, yd


def pois_b(n, mu, z, bins):
    """b in n ~ Poisson(mu * exp(a_bin + b z)); bin intercepts profiled out."""
    df = pd.DataFrame({"n": n, "mu": mu, "z": z, "b": bins})
    N = df.groupby("b").n.transform("sum")

    def score(b):
        e = df.mu * np.exp(b * df.z)
        se = e.groupby(df.b).transform("sum")
        sez = (e * df.z).groupby(df.b).transform("sum")
        return float((df.n * df.z).sum() - (df.n * (sez / se)).sum())   # profiled score: sum_k N_k E_k[z]

    try:
        b = brentq(score, -30, 30, xtol=1e-8)
    except ValueError:
        return np.nan, np.nan

    def dev(bb):
        e = df.mu * np.exp(bb * df.z)
        fit = e * (N / e.groupby(df.b).transform("sum"))
        with np.errstate(divide="ignore", invalid="ignore"):
            t = np.where(df.n > 0, df.n * np.log(df.n / fit), 0.0) - (df.n - fit)
        return 2.0 * float(np.sum(t))
    d0, d1 = dev(0.0), dev(b)
    return b, (d0 - d1) / d0 if d0 > 0 else np.nan


def main():
    R = data()
    rng = np.random.default_rng(SEED)
    rows = []
    for (arm, node, field), g in R.groupby(["arm", "node", "field"]):
        g = g.reset_index(drop=True)
        p5, p95 = np.percentile(g.used_frac, [5, 95])
        rng_u = p95 - p5
        hours = g.hour.unique()
        idx = {h: np.flatnonzero(g.hour.to_numpy() == h) for h in hours}
        if field == "F5":
            b, expl = pois_b(g.n, g.mu, g.used_frac, g.bin)
            boots = []
            for _ in range(REPS):
                ii = np.concatenate([idx[h] for h in rng.choice(hours, len(hours))])
                bb, _ = pois_b(g.n.iloc[ii], g.mu.iloc[ii], g.used_frac.iloc[ii], g.bin.iloc[ii])
                boots.append(bb)
            lo, hi = np.nanpercentile(boots, [5, 95])
            rows.append({"arm": arm, "node": node, "field": field, "n_intervals": len(g), "hours": len(hours),
                         "used_p5": p5, "used_p95": p95, "b": b, "effect": float(np.exp(b * rng_u)),
                         "effect_lo": float(np.exp(lo * rng_u)), "effect_hi": float(np.exp(hi * rng_u)),
                         "unit": "rate ratio P5->P95", "explained_interval": expl, "explained_hourly": np.nan})
        else:
            y = g.e / D0
            b, r2, yd = ols_b(y, g.used_frac, g.bin)
            hm = pd.DataFrame({"yd": yd, "u": g.used_frac, "h": g.hour}).groupby("h").mean()
            r2h = float(np.corrcoef(hm.yd, hm.u)[0, 1] ** 2) if len(hm) > 2 else np.nan
            boots = []
            for _ in range(REPS):
                ii = np.concatenate([idx[h] for h in rng.choice(hours, len(hours))])
                boots.append(ols_b(y.iloc[ii].to_numpy(), g.used_frac.iloc[ii].to_numpy(), g.bin.iloc[ii].to_numpy())[0])
            lo, hi = np.nanpercentile(boots, [5, 95])
            rows.append({"arm": arm, "node": node, "field": field, "n_intervals": len(g), "hours": len(hours),
                         "used_p5": p5, "used_p95": p95, "b": b, "effect": b * rng_u, "effect_lo": lo * rng_u,
                         "effect_hi": hi * rng_u, "unit": "Δ₀ P5->P95", "explained_interval": r2,
                         "explained_hourly": r2h})
    out = pd.DataFrame(rows)
    out["vs_kill_line"] = np.where(out.field == "F5", np.nan, out.effect / KILL)
    out["half_effect_D0"] = np.where(out.field == "F5", np.nan, out.effect / 2)
    out.to_csv(os.path.join(T, "q2_size.csv"), index=False)
    pd.set_option("display.width", 220)
    print(out.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
