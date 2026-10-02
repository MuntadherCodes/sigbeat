"""Brook–Evans Markov-chain run lengths for one-sided CUSUMs, used to set thresholds and implied false-alarm rates.

Continuous fields: increments ell = d * (clip(z, -c, c) - d/2), z = mu + tau * T with T a unit-variance Student t
(df = inf gives a Gaussian), as a mixture over load bins (d, mu, tau and the weight differ per bin).
Count fields: ell = A*n + B, the negative-binomial (or Poisson) log-likelihood ratio for a rate ratio r0, with n
drawn at a possibly misfitted rate R * mu0, as a mixture over the exposure quantiles mu0.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import stats
from scipy.optimize import brentq


ARL_MAX = 1e13      # beyond this the linear system is too ill-conditioned for double precision


def arl_from_cdf(h: float, cdf, n_states: int = 600) -> float:
    """Average run length from g = 0 to the first g >= h.

    Returns inf when the run length is beyond what double precision can resolve (about 1e13 intervals,
    or 3 million years at 10 s); callers treat that as "above any target".
    """
    w = h / n_states
    g = np.arange(n_states) * w + w / 2
    g[0] = 0.0
    edges = np.concatenate(([-np.inf], np.arange(1, n_states + 1) * w))     # cell 0 = (-inf, w); last edge = h
    V = edges[None, :] - g[:, None]
    C = cdf(V)
    R = np.diff(C, axis=1)
    A = np.eye(n_states) - R
    try:
        L = np.linalg.solve(A, np.ones(n_states))
    except np.linalg.LinAlgError:
        return float("inf")
    v = float(L[0])
    if not np.isfinite(v) or v <= 0 or v > ARL_MAX or not np.all(np.isfinite(L)) or L.min() < 0:
        return float("inf")
    return v


def _t_cdf(x, df):
    if df is None or not np.isfinite(df) or df > 200:
        return stats.norm.cdf(x)
    df = max(df, 2.05)
    return stats.t.cdf(x / math.sqrt((df - 2.0) / df), df)


def cont_cdf(ds, mus=None, taus=None, weights=None, df=None, clip=3.0):
    ds = np.atleast_1d(np.asarray(ds, float))
    k = len(ds)
    mus = np.zeros(k) if mus is None else np.atleast_1d(np.asarray(mus, float))
    taus = np.ones(k) if taus is None else np.atleast_1d(np.asarray(taus, float))
    wts = np.ones(k) / k if weights is None else np.atleast_1d(np.asarray(weights, float))
    wts = wts / wts.sum()

    def cdf(V):
        out = np.zeros_like(V, dtype=float)
        for d, mu, tau, wt in zip(ds, mus, taus, wts):
            q = V / d + d / 2.0
            p = _t_cdf((q - mu) / tau, df)
            p = np.where(q >= clip, 1.0, np.where(q < -clip, 0.0, p))
            out += wt * p
        return out
    return cdf


def count_increment(mu0, r0: float, size: float):
    mu0 = np.asarray(mu0, float)
    mu1 = r0 * mu0
    if not np.isfinite(size):
        return np.full_like(mu0, math.log(r0)), -mu0 * (r0 - 1.0)
    A = np.log(mu1 * (size + mu0) / (mu0 * (size + mu1)))
    B = size * np.log((size + mu0) / (size + mu1))
    return A, B


def count_cdf(mu0s, r0: float, size: float, ratio: float = 1.0, weights=None):
    mu0s = np.atleast_1d(np.asarray(mu0s, float))
    mu0s = np.maximum(mu0s, 1e-9)
    wts = np.ones(len(mu0s)) / len(mu0s) if weights is None else np.asarray(weights, float) / np.sum(weights)
    A, B = count_increment(mu0s, r0, size)
    tables = []
    for m in mu0s:
        mean = ratio * m
        if np.isfinite(size):
            dist = stats.nbinom(size, size / (size + mean))
        else:
            dist = stats.poisson(mean)
        nmax = int(dist.ppf(1 - 1e-13)) + 5
        tables.append(np.cumsum(dist.pmf(np.arange(nmax + 1))))

    def cdf(V):
        out = np.zeros_like(V, dtype=float)
        for a, b, tab, wt in zip(A, B, tables, wts):
            k = np.floor((V - b) / a)
            kk = np.clip(k, -1, len(tab) - 1).astype(np.int64)
            val = np.where(kk < 0, 0.0, tab[np.maximum(kk, 0)])
            val = np.where(k >= len(tab) - 1, 1.0, val)
            out += wt * val
        return out
    return cdf


def threshold_for_arl(target: float, cdf, n_states: int = 600, lo: float = 0.25, h_max: float = 200.0) -> float:
    """Smallest h whose in-control ARL reaches the target.

    The bracket grows from lo by a factor 1.5 until the ARL passes the target, so the chain is never solved
    far beyond the target (where it is numerically meaningless). Returns inf if no h up to h_max reaches it,
    which happens only when the increments have a positive drift (an out-of-control chain).
    """
    logt = math.log(target)

    def f(h):
        a = arl_from_cdf(h, cdf, n_states)
        return math.inf if not np.isfinite(a) else math.log(a) - logt

    a, fa = lo, f(lo)
    if fa >= 0:
        return lo
    b = a * 1.5
    while True:
        fb = f(b)
        if fb >= 0:
            break
        a, fa = b, fb
        b *= 1.5
        if b > h_max:
            return float("inf")
    if not np.isfinite(fb):
        # the ARL jumped from below the target to beyond double precision: bisect on finiteness first
        for _ in range(60):
            m = 0.5 * (a + b)
            fm = f(m)
            if fm >= 0:
                b, fb = m, fm
                if np.isfinite(fb):
                    break
            else:
                a, fa = m, fm
            if b - a < 1e-4:
                return b
        if not np.isfinite(fb):
            return b
    return float(brentq(f, a, b, xtol=1e-4))


def arl(h: float, cdf, n_states: int = 600) -> float:
    return arl_from_cdf(h, cdf, n_states)


def mixture_from_quantiles(values, n: int = 20):
    v = np.asarray(values, float)
    v = v[np.isfinite(v) & (v > 0)]
    if len(v) == 0:
        return np.array([1e-6]), np.array([1.0])
    qs = np.quantile(v, (np.arange(n) + 0.5) / n)
    return qs, np.ones(n) / n
