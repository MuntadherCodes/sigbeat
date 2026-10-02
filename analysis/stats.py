"""Pre-registered statistics (PROTOCOL.md §7). Every estimator is seeded and guards n < 3
(returns NaN bounds / p-values and ok=False instead of raising)."""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from typing import Callable, Optional, Sequence

import numpy as np
from scipy import stats as sps

DEFAULT_SEED = 20260915
N_BOOT = 10000
N_PERM = 20000
Z95 = 1.959963984540054


@dataclass
class Interval:
    est: float
    lo: float
    hi: float
    n: int
    ok: bool
    note: str = ""

    def excludes_zero(self) -> Optional[bool]:
        if not self.ok or math.isnan(self.lo) or math.isnan(self.hi):
            return None
        return self.lo > 0 or self.hi < 0


def _clean(values) -> np.ndarray:
    x = np.asarray(values, dtype=float)
    return x[~np.isnan(x)]


def _stratified_indices(n: int, strata, n_boot: int, rng: np.random.Generator) -> np.ndarray:
    if strata is None:
        return rng.integers(0, n, size=(n_boot, n))
    strata = np.asarray(strata)
    parts = []
    for s in np.unique(strata):
        ids = np.flatnonzero(strata == s)
        parts.append(ids[rng.integers(0, len(ids), size=(n_boot, len(ids)))])
    return np.concatenate(parts, axis=1)


def bca_bootstrap(values, stat: Callable = np.median, n_boot: int = N_BOOT, strata=None,
                  alpha: float = 0.05, seed: int = DEFAULT_SEED) -> Interval:
    """BCa bootstrap CI of `stat` (default median), resampling stratified by `strata`
    (e.g. campaign) when given. `stat` must accept an `axis` keyword (np.median, np.mean)."""
    x = np.asarray(values, dtype=float)
    mask = ~np.isnan(x)
    x = x[mask]
    if strata is not None:
        strata = np.asarray(strata)[mask]
    n = len(x)
    if n == 0:
        return Interval(float("nan"), float("nan"), float("nan"), 0, False, "n=0")
    est = float(stat(x))
    if n < 3:
        return Interval(est, float("nan"), float("nan"), n, False, "n<3")
    rng = np.random.default_rng(seed)
    idx = _stratified_indices(n, strata, n_boot, rng)
    boots = np.asarray(stat(x[idx], axis=1), dtype=float)
    if np.all(boots == boots[0]):
        return Interval(est, float(boots[0]), float(boots[0]), n, True, "degenerate")
    prop = float(np.mean(boots < est))
    prop = min(max(prop, 1.0 / (n_boot + 1)), 1.0 - 1.0 / (n_boot + 1))
    z0 = sps.norm.ppf(prop)
    jack = np.array([stat(np.delete(x, i)) for i in range(n)], dtype=float)
    jm = jack.mean()
    num = np.sum((jm - jack) ** 3)
    den = 6.0 * np.sum((jm - jack) ** 2) ** 1.5
    a = num / den if den > 0 else 0.0
    zl, zh = sps.norm.ppf(alpha / 2), sps.norm.ppf(1 - alpha / 2)

    def adj(z):
        d = 1.0 - a * (z0 + z)
        if d <= 0:
            return 1.0 if (z0 + z) > 0 else 0.0
        return float(sps.norm.cdf(z0 + (z0 + z) / d))

    a1, a2 = adj(zl), adj(zh)
    lo = float(np.quantile(boots, min(max(a1, 0.0), 1.0)))
    hi = float(np.quantile(boots, min(max(a2, 0.0), 1.0)))
    return Interval(est, min(lo, hi), max(lo, hi), n, True)


def paired_median_diff(a, b, strata=None, n_boot: int = N_BOOT, seed: int = DEFAULT_SEED) -> Interval:
    """BCa CI of the median of the paired differences a - b."""
    a = np.asarray(a, dtype=float); b = np.asarray(b, dtype=float)
    return bca_bootstrap(a - b, np.median, n_boot=n_boot, strata=strata, seed=seed)


def wilcoxon_signed_rank(d) -> float:
    """Two-sided Wilcoxon signed-rank p-value of paired differences; NaN if n < 3 or all zero."""
    d = _clean(d)
    if len(d) < 3 or np.all(d == 0):
        return float("nan")
    try:
        return float(sps.wilcoxon(d, zero_method="wilcox", alternative="two-sided").pvalue)
    except ValueError:
        return float("nan")


def holm(pvals: Sequence[float]) -> list:
    """Holm step-down adjusted p-values (NaN entries are ignored and stay NaN)."""
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.flatnonzero(~np.isnan(p))
    m = len(ok)
    if m == 0:
        return out.tolist()
    order = ok[np.argsort(p[ok])]
    running = 0.0
    for rank, i in enumerate(order):
        adj = min(1.0, (m - rank) * p[i])
        running = max(running, adj)
        out[i] = running
    return out.tolist()


@dataclass
class KM:
    median: float
    censored_fraction: float
    flagged: bool
    n: int
    times: list = field(default_factory=list)
    survival: list = field(default_factory=list)


def kaplan_meier_median(times, censored, flag_threshold: float = 0.2) -> KM:
    """Kaplan-Meier estimate; median = smallest t with S(t) <= 0.5 (NaN if never reached).
    flagged = censored fraction > flag_threshold (PROTOCOL §7: cell replaces its median)."""
    t = np.asarray(times, dtype=float); c = np.asarray(censored, dtype=bool)
    n = len(t)
    if n == 0:
        return KM(float("nan"), float("nan"), False, 0)
    frac = float(c.mean())
    order = np.argsort(t, kind="stable")
    t, c = t[order], c[order]
    at_risk = n
    s = 1.0
    median = float("nan")
    ts, ss = [], []
    i = 0
    while i < n:
        ti = t[i]
        j = i
        d = 0
        while j < n and t[j] == ti:
            if not c[j]:
                d += 1
            j += 1
        if d > 0 and at_risk > 0:
            s *= 1.0 - d / at_risk
        ts.append(float(ti)); ss.append(float(s))
        if math.isnan(median) and s <= 0.5:
            median = float(ti)
        at_risk -= (j - i)
        i = j
    return KM(median, frac, frac > flag_threshold, n, ts, ss)


@dataclass
class NonInferiority:
    mean_diff: float
    upper_bound: float
    delta: float
    n: int
    ok: bool
    passes: Optional[bool]


def noninferiority_upper_bound(d, delta: float = 1.0, n_boot: int = N_BOOT, seed: int = DEFAULT_SEED,
                               strata=None) -> NonInferiority:
    """One-sided 95 % upper bootstrap bound of the mean paired difference d (e.g.
    lambda_M(SIG-phi) - lambda_M(phi)); passes iff bound < delta."""
    x = np.asarray(d, dtype=float)
    mask = ~np.isnan(x)
    x = x[mask]
    if strata is not None:
        strata = np.asarray(strata)[mask]
    n = len(x)
    if n < 3:
        return NonInferiority(float(x.mean()) if n else float("nan"), float("nan"), delta, n, False, None)
    rng = np.random.default_rng(seed)
    idx = _stratified_indices(n, strata, n_boot, rng)
    boots = x[idx].mean(axis=1)
    ub = float(np.quantile(boots, 0.95))
    return NonInferiority(float(x.mean()), ub, delta, n, True, ub < delta)


def permutation_test_paired(d, n_perm: int = N_PERM, seed: int = DEFAULT_SEED) -> dict:
    """Two-sided paired permutation (sign-flip) test on the mean difference. Exact
    enumeration when 2^n <= n_perm, else Monte-Carlo with n_perm draws."""
    x = _clean(d)
    n = len(x)
    if n < 3:
        return {"p": float("nan"), "stat": float(x.mean()) if n else float("nan"), "n": n, "exact": False, "ok": False}
    obs = abs(x.mean())
    if 2 ** n <= n_perm:
        signs = np.array(list(itertools.product([-1.0, 1.0], repeat=n)))
        exact = True
    else:
        rng = np.random.default_rng(seed)
        signs = rng.choice([-1.0, 1.0], size=(n_perm, n))
        exact = False
    stats_ = np.abs((signs * x).mean(axis=1))
    if exact:
        p = float(np.mean(stats_ >= obs - 1e-12))
    else:
        p = float((np.sum(stats_ >= obs - 1e-12) + 1) / (len(stats_) + 1))
    return {"p": p, "stat": float(x.mean()), "n": n, "exact": exact, "ok": True}


def wilson(k: int, n: int, z: float = Z95) -> tuple:
    """Wilson score interval (p_hat, lo, hi); NaN if n == 0."""
    if n <= 0:
        return float("nan"), float("nan"), float("nan")
    p = k / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return p, max(0.0, centre - half), min(1.0, centre + half)
