"""CUSUMs as deployed, replayed offline (proposal section 4; kill-test plan, Analysis step 6).

Continuous fields: residual e_t = ln P - F(ln x); AR(1) prewhitening u_t = e_t - rho e_{t-1}; the design shift is
rescaled to the innovations, d_b = (1 - rho) Delta0 / sigma_u(b), with sigma_u estimated per load bin; the
standardised innovation is Huber-clipped at 3; increment l_t = d_b (clip(u_t / sigma_u(b)) - d_b / 2).
Count fields: negative-binomial (or Poisson) log-likelihood ratio for a rate ratio r0, l_t = A(mu0) n_t + B(mu0),
with mu0 the healthy expected count of the interval.

An interval outside the learned range (or beyond the knee) adds no evidence: the CUSUM holds. phi = g / ln 10.
An alarm fires when phi >= k and re-arms when phi falls below k - 1.

Thresholds: for each load bin b a Brook-Evans chain gives ARL_b(h) under the fitted in-control model (unit-variance
Student t innovations with the fitted tails, clipped as deployed); the false-alarm rate is the time-weighted mean
sum_b w_b / ARL_b(h). Alarms come from short excursions inside one 8-minute step, so a rate average over bins is
closer to the truth than a mixture of increments. h0 solves rate(h0) = 1 / target ARL; the frozen threshold is
h = (1 + allowance) h0.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from functools import lru_cache

import numpy as np
from scipy import stats
from scipy.optimize import brentq

from .chains import ARL_MAX, count_increment

LN10 = math.log(10.0)


# ---------------------------------------------------------------- unit-variance t CDF (cached table)
@lru_cache(maxsize=64)
def _t_table(df_key: float):
    x = np.linspace(-60.0, 60.0, 120001)
    if not np.isfinite(df_key) or df_key > 200:
        return x, stats.norm.cdf(x)
    df = max(df_key, 2.05)
    return x, stats.t.cdf(x / math.sqrt((df - 2.0) / df), df)


def t_cdf(v, df):
    x, F = _t_table(round(float(df), 2) if df is not None and np.isfinite(df) else float("inf"))
    return np.interp(v, x, F, left=0.0, right=1.0)


# ---------------------------------------------------------------- Brook-Evans
def _arl_from_rows(R: np.ndarray) -> float:
    n = R.shape[0]
    A = np.eye(n) - R
    try:
        L = np.linalg.solve(A, np.ones(n))
    except np.linalg.LinAlgError:
        return float("inf")
    v = float(L[0])
    if not np.isfinite(v) or v <= 0 or v > ARL_MAX or not np.all(np.isfinite(L)) or L.min() < 0:
        return float("inf")
    return v


def _grid(h: float, n_states: int):
    w = h / n_states
    g = np.arange(n_states) * w + w / 2
    g[0] = 0.0
    edges = np.concatenate(([-np.inf], np.arange(1, n_states + 1) * w))
    return edges[None, :] - g[:, None]


def arl_cont(h: float, d: float, mu: float = 0.0, tau: float = 1.0, df: float = float("inf"),
             clip: float = 3.0, n_states: int = 600) -> float:
    """ARL from g = 0 of a CUSUM with l = d (clip(mu + tau T) - d/2), T unit-variance t(df)."""
    if d <= 0 or not np.isfinite(d):
        return float("inf")
    V = _grid(h, n_states)
    q = V / d + d / 2.0
    C = np.where(q >= clip, 1.0, np.where(q < -clip, 0.0, t_cdf((q - mu) / tau, df)))
    return _arl_from_rows(np.diff(C, axis=1))


COUNT_STATES = 400            # count chains: lattice increments, 400 states are as accurate as 600


@lru_cache(maxsize=4096)
def _count_table_cached(mu0: float, size: float, ratio: float):
    return _count_table(mu0, size, ratio)


def _count_table(mu0: float, size: float, ratio: float):
    mean = max(ratio * mu0, 1e-12)
    dist = stats.nbinom(size, size / (size + mean)) if np.isfinite(size) else stats.poisson(mean)
    nmax = int(dist.ppf(1 - 1e-13)) + 5
    return np.cumsum(dist.pmf(np.arange(nmax + 1)))


def arl_count(h: float, mu0: float, r0: float, size: float, ratio: float = 1.0,
              n_states: int = COUNT_STATES, mu_min: float = 0.0) -> float:
    """ARL of the count CUSUM. The LLR uses max(mu0, mu_min); counts are drawn at ratio x mu0."""
    mu0 = float(f"{max(float(mu0), 1e-9):.6g}")
    mu_llr = max(mu0, float(mu_min))
    A, B = count_increment(np.array([mu_llr]), r0, size)
    a, b = float(A[0]), float(B[0])
    tab = _count_table_cached(mu0, float(size), float(f"{ratio:.6g}"))
    V = _grid(h, n_states)
    k = np.floor((V - b) / a)
    kk = np.clip(k, -1, len(tab) - 1).astype(np.int64)
    C = np.where(kk < 0, 0.0, tab[np.maximum(kk, 0)])
    C = np.where(k >= len(tab) - 1, 1.0, C)
    return _arl_from_rows(np.diff(C, axis=1))


def solve_threshold(rate_fn, target_arl: float, lo: float = 0.25, h_max: float = 200.0, tol: float = 2e-3) -> float:
    """Smallest h (to within tol) with rate_fn(h) <= 1/target.

    rate_fn is non-increasing in h (a step function for count chains); 0 means beyond double precision. The bracket
    grows from lo by a factor 1.5, then bisection keeps f(a) > 0 >= f(b) and returns b, so the returned threshold
    always meets the target (never the high side of a jump)."""
    goal = -math.log(target_arl)

    def f(h):
        r = rate_fn(h)
        return -math.inf if r <= 0 else math.log(r) - goal       # > 0: too many alarms

    a = lo
    if f(a) <= 0:
        return lo
    b = a * 1.5
    while f(b) > 0:
        a = b
        b *= 1.5
        if b > h_max:
            return float("inf")
    while b - a > tol * max(1.0, a):
        m = 0.5 * (a + b)
        if f(m) > 0:
            a = m
        else:
            b = m
    return float(b)


# ---------------------------------------------------------------- models
@dataclass
class ContModel:
    rho: float = 0.0
    sigma_u: dict = field(default_factory=dict)       # load bin -> innovation SD
    weights: dict = field(default_factory=dict)       # load bin -> share of CUSUM time (day 3)
    df: float = float("inf")
    clip: float = 3.0
    delta0: float = math.log(1 / 0.75)
    h0: float = float("nan")
    h: float = float("nan")
    knee: float | None = None
    n_innov: int = 0

    kind = "cont"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["kind"] = "cont"
        d["sigma_u"] = {str(k): v for k, v in self.sigma_u.items()}
        d["weights"] = {str(k): v for k, v in self.weights.items()}
        for k in ("df", "h0", "h"):
            if not np.isfinite(d[k]):
                d[k] = str(d[k])
        return d

    @staticmethod
    def from_dict(d: dict) -> "ContModel":
        d = {k: v for k, v in d.items() if k != "kind"}
        d["sigma_u"] = {int(k): float(v) for k, v in d.get("sigma_u", {}).items()}
        d["weights"] = {int(k): float(v) for k, v in d.get("weights", {}).items()}
        for k in ("df", "h0", "h"):
            if isinstance(d.get(k), str):
                d[k] = float(d[k])
        return ContModel(**d)

    def sigma_vec(self, n_bins: int) -> np.ndarray:
        """sigma_u per bin index; bins without an estimate take the nearest estimated bin."""
        out = np.full(n_bins, np.nan)
        known = sorted(self.sigma_u)
        if not known:
            return out
        for b in range(n_bins):
            j = min(known, key=lambda k: (abs(k - b), k))
            out[b] = self.sigma_u[j]
        return out

    def d_vec(self, n_bins: int) -> np.ndarray:
        return (1.0 - self.rho) * self.delta0 / self.sigma_vec(n_bins)

    def rate(self, h: float, mus=None, taus=None, df=None, n_states: int = 600) -> float:
        """Time-weighted alarm rate per interval at threshold h (natural-log units)."""
        tot, acc = 0.0, 0.0
        if not self.sigma_u or not self.weights:
            return 0.0
        sig = self.sigma_vec(max(max(self.weights), max(self.sigma_u)) + 1)
        for b, w in self.weights.items():
            if w <= 0 or not np.isfinite(sig[b]) or sig[b] <= 0:
                continue
            d = (1.0 - self.rho) * self.delta0 / sig[b]
            mu = 0.0 if mus is None else float(mus.get(b, 0.0))
            tau = 1.0 if taus is None else float(taus.get(b, 1.0))
            a = arl_cont(h, d, mu, tau, self.df if df is None else df, self.clip, n_states)
            acc += w * (0.0 if not np.isfinite(a) else 1.0 / a)
            tot += w
        return acc / tot if tot > 0 else 0.0


@dataclass
class CountModel:
    r0: float = 3.0
    size: float = float("inf")
    mu0: dict = field(default_factory=dict)           # load bin -> median healthy expected count per interval
    weights: dict = field(default_factory=dict)
    h0: float = float("nan")
    h: float = float("nan")
    mu_min: float = 0.1                               # LLR floor: sparse counts alarm on bursts, not single events

    kind = "count"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["kind"] = "count"
        d["mu0"] = {str(k): v for k, v in self.mu0.items()}
        d["weights"] = {str(k): v for k, v in self.weights.items()}
        for k in ("size", "h0", "h"):
            if not np.isfinite(d[k]):
                d[k] = str(d[k])
        return d

    @staticmethod
    def from_dict(d: dict) -> "CountModel":
        d = {k: v for k, v in d.items() if k != "kind"}
        d["mu0"] = {int(k): float(v) for k, v in d.get("mu0", {}).items()}
        d["weights"] = {int(k): float(v) for k, v in d.get("weights", {}).items()}
        for k in ("size", "h0", "h"):
            if isinstance(d.get(k), str):
                d[k] = float(d[k])
        return CountModel(**d)

    def rate(self, h: float, ratio: float = 1.0, n_states: int = COUNT_STATES) -> float:
        tot, acc = 0.0, 0.0
        memo: dict = {}
        for b, w in self.weights.items():
            if w <= 0 or b not in self.mu0:
                continue
            key = f"{self.mu0[b]:.3g}"            # bins with nearly equal healthy counts share one chain
            if key not in memo:
                a = arl_count(h, float(key), self.r0, self.size, ratio, min(n_states, COUNT_STATES), self.mu_min)
                memo[key] = 0.0 if not np.isfinite(a) else 1.0 / a
            acc += w * memo[key]
            tot += w
        return acc / tot if tot > 0 else 0.0


def model_from_dict(d: dict):
    return ContModel.from_dict(d) if d.get("kind") == "cont" else CountModel.from_dict(d)


# ---------------------------------------------------------------- estimation (day-3 residuals of the day-2 curve)
def consecutive(g: np.ndarray, ok: np.ndarray) -> np.ndarray:
    """True where interval t and t-1 are both ok and adjacent in time (same unit, sorted by g)."""
    g = np.asarray(g, float)
    ok = np.asarray(ok, bool)
    prev = np.zeros(len(g), bool)
    if len(g) > 1:
        prev[1:] = ok[1:] & ok[:-1] & (np.diff(g) == 1)
    return prev


def fit_ar1(e: np.ndarray, ok: np.ndarray, g: np.ndarray) -> float:
    e = np.asarray(e, float)
    ok = np.asarray(ok, bool) & np.isfinite(e)
    pr = consecutive(g, ok)
    if pr.sum() < 20:
        return 0.0
    m = float(np.mean(e[ok]))
    x1 = e[1:][pr[1:]] - m
    x0 = e[:-1][pr[1:]] - m
    den = float(np.sqrt(np.sum(x1 * x1) * np.sum(x0 * x0)))
    rho = float(np.sum(x1 * x0) / den) if den > 0 else 0.0
    return float(np.clip(rho, -0.5, 0.95))


def innovations(e: np.ndarray, ok: np.ndarray, g: np.ndarray, rho: float) -> np.ndarray:
    e = np.asarray(e, float)
    ok = np.asarray(ok, bool) & np.isfinite(e)
    pr = consecutive(g, ok)
    u = np.full(len(e), np.nan)
    if len(e) > 1:
        u[1:] = np.where(pr[1:], e[1:] - rho * e[:-1], np.nan)
    return u


def fit_scale_df(u: np.ndarray, bins: np.ndarray, min_n: int = 30) -> tuple[dict, float, int]:
    """Innovation SD per load bin and Student-t tails shared across bins.

    Robust scale per bin (MAD around the bin median), a t fit of the pooled standardised innovations for the
    tails and the scale correction, then SD = robust scale x fitted scale x sqrt(df / (df - 2)).
    """
    u = np.asarray(u, float)
    bins = np.asarray(bins, int)
    k = np.isfinite(u) & (bins >= 0)
    rs, cen = {}, {}
    for b in np.unique(bins[k]):
        ub = u[k & (bins == b)]
        if len(ub) < min_n:
            continue
        med = float(np.median(ub))
        s = 1.4826 * float(np.median(np.abs(ub - med)))
        if s <= 0:
            s = float(np.std(ub)) or 1e-9
        rs[int(b)], cen[int(b)] = s, med
    if not rs:
        return {}, float("inf"), 0
    zs = np.concatenate([(u[k & (bins == b)] - cen[b]) / rs[b] for b in rs])
    zs = zs[np.isfinite(zs)]
    df = float("inf")
    scale = 1.0
    if len(zs) >= 200:
        try:
            dfh, _, sc = stats.t.fit(zs, floc=0.0)
            if np.isfinite(dfh) and dfh < 200:
                df = float(max(dfh, 2.5))
                scale = float(sc) * math.sqrt(df / (df - 2.0))
            else:
                scale = float(np.std(zs))
        except Exception:  # pragma: no cover - scipy fit failure
            scale = float(np.std(zs))
    sig = {b: rs[b] * scale for b in rs}
    return sig, df, int(len(zs))


def bin_weights(bins: np.ndarray, valid: np.ndarray) -> dict:
    b = np.asarray(bins, int)[np.asarray(valid, bool)]
    b = b[b >= 0]
    if len(b) == 0:
        return {}
    u, c = np.unique(b, return_counts=True)
    return {int(x): float(n) / float(len(b)) for x, n in zip(u, c)}


# ---------------------------------------------------------------- increments and paths
def cont_increments(e, bins, ok, g, model: ContModel, n_bins: int = 11) -> np.ndarray:
    """Per-interval CUSUM increments; NaN = no evidence (the CUSUM holds)."""
    e = np.asarray(e, float)
    bins = np.asarray(bins, int)
    ok = np.asarray(ok, bool) & np.isfinite(e) & (bins >= 0)
    u = innovations(e, ok, g, model.rho)
    sig = model.sigma_vec(max(n_bins, int(bins.max()) + 1 if bins.size else 1))
    bb = np.clip(bins, 0, len(sig) - 1)
    s = sig[bb]
    with np.errstate(invalid="ignore", divide="ignore"):
        z = np.clip(u / s, -model.clip, model.clip)
        d = (1.0 - model.rho) * model.delta0 / s
        ell = d * (z - d / 2.0)
    return np.where(ok & np.isfinite(ell), ell, np.nan)


def std_innovations(e, bins, ok, g, model: ContModel, n_bins: int = 11) -> np.ndarray:
    """u / sigma_u(bin) (not clipped), NaN where undefined."""
    e = np.asarray(e, float)
    bins = np.asarray(bins, int)
    ok = np.asarray(ok, bool) & np.isfinite(e) & (bins >= 0)
    u = innovations(e, ok, g, model.rho)
    sig = model.sigma_vec(max(n_bins, int(bins.max()) + 1 if bins.size else 1))
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(ok, u / sig[np.clip(bins, 0, len(sig) - 1)], np.nan)


def count_increments(n, mu0, ok, model: CountModel) -> np.ndarray:
    n = np.asarray(n, float)
    mu0 = np.maximum(np.asarray(mu0, float), max(1e-9, float(getattr(model, "mu_min", 0.0))))
    ok = np.asarray(ok, bool) & np.isfinite(n) & np.isfinite(mu0)
    A, B = count_increment(mu0, model.r0, model.size)
    ell = A * n + B
    return np.where(ok & np.isfinite(ell), ell, np.nan)


def cusum_path(ell: np.ndarray, g0: float = 0.0) -> np.ndarray:
    """g_t = max(0, g_{t-1} + l_t); a NaN increment holds g."""
    out = np.empty(len(ell))
    g = float(g0)
    for i, x in enumerate(np.asarray(ell, float).tolist()):
        if x == x:                                  # not NaN
            g = g + x
            if g < 0.0:
                g = 0.0
        out[i] = g
    return out


def excursions(phi: np.ndarray, k: float) -> np.ndarray:
    """Indices where an alarm fires at level k (re-armed once phi falls below k - 1)."""
    hits = []
    armed = True
    for i, p in enumerate(np.asarray(phi, float).tolist()):
        if armed and p >= k:
            hits.append(i)
            armed = False
        elif not armed and p < k - 1.0:
            armed = True
    return np.asarray(hits, int)


def run_windows(ell: np.ndarray, starts: np.ndarray, g_start: np.ndarray, length: int, h: float,
                shift_ell: np.ndarray | None = None) -> np.ndarray:
    """Vectorised CUSUM over many windows: first index (0-based, from each start) with g >= h, or -1.

    ell_w[i, j] = increments of window i at step j (already including any injected shift)."""
    n = len(starts)
    g = np.asarray(g_start, float).copy()
    hit = np.full(n, -1, int)
    E = shift_ell if shift_ell is not None else np.stack([ell[s:s + length] for s in starts])
    for j in range(E.shape[1]):
        x = E[:, j]
        g = np.where(np.isnan(x), g, np.maximum(0.0, g + np.nan_to_num(x)))
        new = (hit < 0) & (g >= h)
        hit[new] = j
    return hit
