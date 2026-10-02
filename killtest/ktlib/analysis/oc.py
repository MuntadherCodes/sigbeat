"""Operating characteristics of the pre-registered checks (kill-test plan: Decision rule, Sample-size rule).

bias_pass_prob generalises the plan's oc_days.py to the measured noise per load bin, the measured lag-1
autocorrelation and the measured number of 7-minute segments per bin: the probability that a perfectly stable
field passes the bias go line. The curve is centred on the training mean in each load bin, so the curve's own
error is that of a mean over the training segments.

fa_ratio_pass_prob: probability that the excursion-ratio go line passes when the rates are equal (Poisson counts).
count_pass_prob: the same for the count-rate go line, from the bootstrap standard error of ln R.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import stats


def ar_factor(rho: float) -> float:
    rho = float(np.clip(rho, -0.9, 0.95))
    return (1.0 + rho) / (1.0 - rho)


def bias_pass_prob(sig_bins, rho: float, n_train, n_test, nodes: int = 3, ci: float = 0.90,
                   go_pooled: float = 0.10, go_node: float = 0.15, delta0: float = math.log(1 / 0.75),
                   reps: int = 2000, seed: int = 11, bias_bins=None, r_nodes: float = 0.0, peer: bool = False) -> float:
    """P(go) of the bias check for a field whose residuals are AR(1) with the given SD per bin.

    n_train, n_test: usable intervals per node and load bin (training days pooled; test days pooled).
    r_nodes: correlation between nodes of the residual means (shared flushes, compactions, platform);
      the pooled mean averages away only the independent part.
    peer: apply the peer-relative rule (every node's interval inside +-go_node) to peer-differenced errors.
    bias_bins: optional true bias per bin (log units) to compute power against a shift instead.
    """
    sig = np.asarray(sig_bins, float)
    ntr = np.asarray(n_train, float)
    nte = np.asarray(n_test, float)
    keep = np.isfinite(sig) & (sig > 0) & (nte > 0) & (ntr > 0)
    if not keep.any():
        return float("nan")
    sig, ntr, nte = sig[keep], ntr[keep], nte[keep]
    f = ar_factor(rho)
    r = float(np.clip(r_nodes, 0.0, 0.99))
    se_te = sig * np.sqrt(f / nte)
    se_cu = sig * np.sqrt(f / ntr)
    z = stats.norm.ppf(0.5 + ci / 2.0)
    rng = np.random.default_rng(seed)
    B = len(sig)
    def comp(se):
        c = rng.normal(0.0, 1.0, (reps, 1, B))
        e = rng.normal(0.0, 1.0, (reps, nodes, B))
        return se * (math.sqrt(r) * c + math.sqrt(1.0 - r) * e)
    b = comp(se_te) + comp(se_cu)
    if bias_bins is not None:
        b = b + np.asarray(bias_bins, float)[keep]
    var1 = se_te ** 2 + se_cu ** 2
    if peer and nodes > 1:
        tot = b.sum(axis=1, keepdims=True)
        bp = b - (tot - b) / (nodes - 1)
        se_n = np.sqrt(var1 * (1.0 - r) * (1.0 + 1.0 / (nodes - 1)))
        ok = ((np.abs(bp) + z * se_n) < go_node * delta0).all(axis=(1, 2))
        return float(ok.mean())
    se_pool = np.sqrt(var1 * (r + (1.0 - r) / nodes))
    pooled = b.mean(axis=1)
    ok = (np.abs(pooled) + z * se_pool < go_pooled * delta0).all(axis=1) & \
         (np.abs(b) < go_node * delta0).all(axis=(1, 2))
    return float(ok.mean())


def bias_pass_prob_boot(kb: dict, ci: float, go_pooled: float, go_node: float, peer: bool = False,
                        min_cell: float = 0.0, claim=None) -> float:
    """P(go | stable) of the bias check from the run's own bootstrap: replicates re-centred at zero stand for
    point estimates under no bias; the interval half-widths are those the check used. This keeps the real row
    counts, the curve error, cross-node correlation and the rule actually applied (pooled or peer)."""
    reps = np.asarray(kb["reps"], float)
    cnt = np.asarray(kb["count"], float)
    if reps.ndim != 3 or reps.shape[0] < 20:
        return float("nan")
    with np.errstate(invalid="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            Z = reps - np.nanmean(reps, axis=0, keepdims=True)
            lo_q, hi_q = (1 - ci) / 2, (1 + ci) / 2
            pooled = np.nanmean(reps, axis=1)
            hw_pool = (np.nanquantile(pooled, hi_q, axis=0) - np.nanquantile(pooled, lo_q, axis=0)) / 2
            hw_node = (np.nanquantile(reps, hi_q, axis=0) - np.nanquantile(reps, lo_q, axis=0)) / 2
            Zp = np.nanmean(Z, axis=1)
    claim = np.asarray(kb.get("claim", claim if claim is not None else np.ones(cnt.shape[1], bool)), bool)
    cells = (cnt >= max(min_cell, 1e-9)) & claim[None, :] & np.isfinite(hw_node)
    if peer:
        ok = np.all(np.where(cells[None], (np.abs(Z) + hw_node[None]) < go_node, True), axis=(1, 2))
    else:
        cb = claim & np.isfinite(hw_pool)
        ok = np.all(np.where(cb[None], (np.abs(Zp) + hw_pool[None]) < go_pooled, True), axis=1) & \
             np.all(np.where(cells[None], np.abs(Z) <= go_node, True), axis=(1, 2))
    return float(np.mean(ok))


def fa_ratio_pass_prob(e_ref: float, e_test: float, r_go: float, conf: float = 0.90, reps: int = 20000,
                       seed: int = 3) -> float:
    """P(upper bound of the test/reference excursion-rate ratio <= r_go) when both rates are equal.

    e_ref, e_test: expected excursion counts on the reference and test periods (exposure-proportional)."""
    if not (e_ref > 0 and e_test > 0):
        return float("nan")
    rng = np.random.default_rng(seed)
    x3 = rng.poisson(e_ref, reps)
    x4 = rng.poisson(e_test, reps)
    ub = ratio_upper(x4, e_test, x3, e_ref, conf)
    return float(np.mean(ub <= r_go))


def ratio_upper(x_test, t_test, x_ref, t_ref, conf: float = 0.90):
    """Conditional-binomial (Clopper-Pearson) one-sided upper bound of the rate ratio test/ref."""
    x_test = np.asarray(x_test, float)
    x_ref = np.asarray(x_ref, float)
    n = x_test + x_ref
    with np.errstate(divide="ignore", invalid="ignore"):
        pu = np.where(x_test >= n, 1.0, stats.beta.ppf(conf, x_test + 1, np.maximum(n - x_test, 1e-12)))
        r = np.where(pu >= 1.0, np.inf, pu / (1.0 - pu) * (np.asarray(t_ref, float) / np.asarray(t_test, float)))
    return np.where(n > 0, r, np.inf)


def ratio_lower(x_test, t_test, x_ref, t_ref, conf: float = 0.90):
    """Conditional-binomial one-sided lower bound of the rate ratio test/ref."""
    x_test = np.asarray(x_test, float)
    x_ref = np.asarray(x_ref, float)
    n = x_test + x_ref
    with np.errstate(divide="ignore", invalid="ignore"):
        pl = np.where(x_test <= 0, 0.0, stats.beta.ppf(1.0 - conf, np.maximum(x_test, 1e-12), n - x_test + 1))
        r = np.where(pl >= 1.0, np.inf, pl / (1.0 - pl) * (np.asarray(t_ref, float) / np.asarray(t_test, float)))
    return np.where(n > 0, r, 0.0)


def count_pass_prob(se_log_ratio: float, r_go: float, conf: float = 0.90) -> float:
    """P(upper bound of R <= r_go | R = 1) for ln R-hat ~ N(0, se^2)."""
    if not (se_log_ratio > 0 and r_go > 0):
        return float("nan")
    z = stats.norm.ppf(conf)
    return float(stats.norm.cdf((math.log(r_go) - z * se_log_ratio) / se_log_ratio))


def recommend_test_days(probs: dict[int, float], min_prob: float = 0.90, max_extra: int = 2) -> dict:
    """Sample-size rule: one test day if a stable field passes with prob >= min_prob, else two (days 4 and 5),
    else up to max_extra more healthy days. probs: test days -> worst P(go | stable) over primary fields."""
    for k in sorted(probs):
        if probs[k] >= min_prob:
            return {"test_days": k, "extra_days": max(0, k - 2), "reached": True}
    k = max(probs)
    return {"test_days": min(k, 2 + max_extra), "extra_days": max_extra, "reached": False}
