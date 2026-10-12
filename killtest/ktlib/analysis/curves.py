"""Healthy curves (proposal section 5.2; kill-test plan, Analysis step 2).

Continuous fields: F(ln x) = binned medians of y = ln P over ln x (bins 0.1 wide), smoothed by weighted isotonic
regression in the direction of the data, plus an optional linear covariate z (log bytes per I/O for disk
latency). The curve is then centred: in each load bin its level is moved to the winsorised mean of the training
residuals (winsorised at +-3 robust SD, as the CUSUM's Huber clip), with the offset interpolated over ln x. The
median keeps the shape robust; the centring makes in-control residuals mean-zero, which is what the CUSUM and the
bias check assume. Outside the learned range plus a 10% margin a curve predicts nothing (no evidence).

Count fields: rate per unit of work per ln-x bin (sum of counts over sum of exposure), isotonic smoothing, a floor
rate, and negative-binomial overdispersion by the method of moments.

Both fitters accept bootstrap weights (one per training interval), so a resampled refit costs about a millisecond.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
from scipy.stats import spearmanr

HUBER_C = 3.0
MAD_K = 1.4826
MIN_HALF = 0.15        # winsorisation half-width floor (log units, about 0.5 D0): a real shift stays measurable


def pava(y: np.ndarray, w: np.ndarray, increasing: bool = True) -> np.ndarray:
    """Weighted isotonic regression (pool adjacent violators)."""
    y = np.asarray(y, float)
    w = np.asarray(w, float)
    if not increasing:
        return -pava(-y, w, True)
    vals, wts, cnt = [], [], []
    for yi, wi in zip(y, w):
        vals.append(yi); wts.append(wi); cnt.append(1)
        while len(vals) > 1 and vals[-2] > vals[-1]:
            v2, w2, c2 = vals.pop(), wts.pop(), cnt.pop()
            v1, w1, c1 = vals.pop(), wts.pop(), cnt.pop()
            ww = w1 + w2
            vals.append((v1 * w1 + v2 * w2) / ww if ww > 0 else 0.5 * (v1 + v2)); wts.append(ww); cnt.append(c1 + c2)
    return np.repeat(vals, cnt)


def _direction(centers, values) -> bool:
    if len(centers) < 2:
        return True
    if len(centers) < 3:
        return bool(values[-1] >= values[0])
    r = spearmanr(centers, values).statistic
    return bool(r >= 0) if np.isfinite(r) else True


def _wmedian_sorted(vals_sorted: np.ndarray, w_sorted: np.ndarray, starts: np.ndarray, ends: np.ndarray):
    """Weighted medians of consecutive groups of an array sorted by (group, value)."""
    cw = np.concatenate(([0.0], np.cumsum(w_sorted)))
    tot = cw[ends] - cw[starts]
    target = cw[starts] + tot / 2.0
    idx = np.searchsorted(cw, target, side="left") - 1
    idx = np.clip(idx, starts, np.maximum(ends - 1, starts))
    return vals_sorted[idx], tot


@dataclass
class Curve:
    kind: str                                         # cont | count
    centers: list = field(default_factory=list)       # ln x of the smoothed points
    values: list = field(default_factory=list)        # ln P (cont) or rate per unit of work (count)
    counts: list = field(default_factory=list)
    lo: float = float("nan")
    hi: float = float("nan")
    beta: float = 0.0                                 # covariate slope (cont)
    zref: float = 0.0
    increasing: bool = True
    nb_size: float = float("inf")                     # count overdispersion (inf = Poisson)
    floor_rate: float = 0.0
    off_x: list = field(default_factory=list)         # centring offsets per load bin (cont), at mean ln x
    off_v: list = field(default_factory=list)
    win_bins: list = field(default_factory=list)      # winsorisation bounds per load bin (cont)
    win_lo: list = field(default_factory=list)
    win_hi: list = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        for k, v in d.items():
            if isinstance(v, float) and not np.isfinite(v):
                d[k] = str(v)
        return d

    @staticmethod
    def from_dict(d: dict) -> "Curve":
        d = dict(d)
        for k in ("lo", "hi", "nb_size", "beta", "zref", "floor_rate"):
            if isinstance(d.get(k), str):
                d[k] = float(d[k])
        return Curve(**d)

    @property
    def ok(self) -> bool:
        return len(self.centers) >= 1

    def in_range(self, lnx) -> np.ndarray:
        lnx = np.asarray(lnx, float)
        if not self.ok:
            return np.zeros(lnx.shape, bool)
        return np.isfinite(lnx) & (lnx >= self.lo) & (lnx <= self.hi)

    def base(self, lnx) -> np.ndarray:
        c = np.asarray(self.centers, float)
        v = np.asarray(self.values, float)
        lnx = np.asarray(lnx, float)
        if len(c) == 0:
            return np.full(lnx.shape, np.nan)
        return np.interp(lnx, c, v) if len(c) > 1 else np.full(lnx.shape, v[0])

    def offset(self, lnx) -> np.ndarray:
        lnx = np.asarray(lnx, float)
        if not self.off_x:
            return np.zeros(lnx.shape)
        ox = np.asarray(self.off_x, float)
        ov = np.asarray(self.off_v, float)
        return np.interp(lnx, ox, ov) if len(ox) > 1 else np.full(lnx.shape, ov[0])

    def predict(self, lnx, z=None) -> np.ndarray:
        lnx = np.asarray(lnx, float)
        out = self.base(lnx)
        if self.kind == "cont":
            if z is not None and self.beta != 0.0:
                out = out + self.beta * (np.asarray(z, float) - self.zref)
            out = out + self.offset(lnx)
        else:
            out = np.maximum(out, self.floor_rate)
        return np.where(self.in_range(lnx), out, np.nan)

    def slope(self, lnx) -> np.ndarray:
        """d F / d ln x of the base curve; 0 outside the outermost centres."""
        c = np.asarray(self.centers, float)
        v = np.asarray(self.values, float)
        lnx = np.asarray(lnx, float)
        if len(c) < 2:
            return np.zeros_like(lnx)
        sl = np.diff(v) / np.maximum(np.diff(c), 1e-12)
        k = np.clip(np.searchsorted(c, lnx) - 1, 0, len(sl) - 1)
        return np.where((lnx < c[0]) | (lnx > c[-1]) | ~np.isfinite(lnx), 0.0, sl[k])

    def winsorise(self, e, bins) -> np.ndarray:
        """Clip residuals to the training bounds of their load bin (bins without bounds pass through)."""
        e = np.asarray(e, float)
        if self.kind != "cont" or not self.win_bins:
            return e
        bins = np.asarray(bins, int)
        nb = max(int(np.max(self.win_bins)) + 1, int(bins.max()) + 1 if bins.size else 1)
        lo = np.full(nb, -np.inf)
        hi = np.full(nb, np.inf)
        wb = np.asarray(self.win_bins, int)
        lo[wb] = self.win_lo
        hi[wb] = self.win_hi
        b = np.clip(bins, 0, nb - 1)
        return np.where(bins >= 0, np.clip(e, lo[b], hi[b]), e)


# analysis.centring (A10 section 8; optional, default "solve" = the kill test): how the knot offsets are found.
CENTRING_MODES = ("solve", "bin_means", "ridge", "per_unit")
# per_unit (A10, Clarification 12 October 2026 (WP1)): keep the solve unless the largest jump between neighbouring
# knot offsets exceeds PER_UNIT_JUMP; then the weakest ridge on PER_UNIT_RIDGE_GRID that brings it to the limit or
# below; if none does, the bin means, flagged. Chosen once per unit on the point fit.
PER_UNIT_JUMP = 0.5
PER_UNIT_RIDGE_GRID = tuple(float(x) for x in 10.0 ** np.arange(-4.0, 4.01, 0.25))


def _max_jump(o) -> float:
    o = np.asarray(o, float)
    return float(np.max(np.abs(np.diff(o)))) if len(o) > 1 else 0.0


def _centre_offsets(lnx, lbi, w, kept, knots, means, mode="solve", ridge=None):
    """Offsets at the knots such that the interpolated offset averages, in each load bin, to that bin's winsorised
    training mean (so in-sample bias is zero in every bin while the curve stays continuous).
    mode "solve" (the kill test) solves that system and falls back to the bin means when the solution is not finite
    or too large; "bin_means" uses the bin means for every unit (A10's centring fix); "ridge" minimises the system's
    squared error plus ridge * |offsets - bin means|^2."""
    K = len(knots)
    if K == 1 or mode == "bin_means":
        return np.asarray(means, float)
    row = {b: i for i, b in enumerate(kept)}
    sel = np.isin(lbi, kept)
    x, bb, ww = lnx[sel], lbi[sel], w[sel]
    idx = np.clip(np.searchsorted(knots, x), 1, K - 1)
    left, right = idx - 1, idx
    span = knots[right] - knots[left]
    frac = np.clip(np.where(span > 0, (x - knots[left]) / np.where(span > 0, span, 1.0), 0.0), 0.0, 1.0)
    rows = np.array([row[b] for b in bb], int)
    A = np.zeros((K, K))
    np.add.at(A, (rows, left), ww * (1.0 - frac))
    np.add.at(A, (rows, right), ww * frac)
    tot = A.sum(axis=1, keepdims=True)
    A = A / np.where(tot > 0, tot, 1.0)
    if mode == "ridge":
        lam = float(ridge)
        m = np.asarray(means, float)
        return np.linalg.solve(A.T @ A + lam * np.eye(K), A.T @ m + lam * m)
    try:
        o = np.linalg.solve(A, means)
        if not np.all(np.isfinite(o)) or np.max(np.abs(o)) > 10 * (np.max(np.abs(means)) + 1e-3):
            raise np.linalg.LinAlgError
        return o
    except np.linalg.LinAlgError:
        return np.asarray(means, float)


class ContFitter:
    """Binned-median curve for one unit's training data; refit with bootstrap weights via fit(w)."""

    def __init__(self, lnx, y, z=None, load_bin=None, width=0.1, min_n=6, margin_frac=0.10, center=True,
                 centring="solve", centring_ridge=None):
        lnx = np.asarray(lnx, float)
        y = np.asarray(y, float)
        m = np.isfinite(lnx) & np.isfinite(y)
        self.has_z = z is not None and np.isfinite(np.asarray(z, float)).any()
        zz = np.asarray(z, float) if self.has_z else np.zeros_like(y)
        if self.has_z:
            m &= np.isfinite(zz)
        lb = np.asarray(load_bin, int) if load_bin is not None else np.zeros(len(y), int)
        self.mask = m
        self.lnx, self.y, self.z, self.lb = lnx[m], y[m], zz[m], lb[m]
        self.width, self.min_n, self.margin = float(width), float(min_n), float(np.log(1.0 + margin_frac))
        self.center = center
        self.centring, self.centring_ridge = centring, centring_ridge
        self.centring_choice = None              # per_unit: {"mode", "ridge", "flagged", "solve_jump"}
        self.n = len(self.y)
        self.fb = np.floor(self.lnx / self.width).astype(np.int64) if self.n else np.zeros(0, np.int64)
        self.beta, self.zref, self.increasing = 0.0, 0.0, True
        self.win = None
        self.point = Curve(kind="cont")
        if self.n < self.min_n:
            return
        if self.has_z:
            self.zref = float(np.median(self.z))
        # direction and covariate from the unweighted fit (fixed for bootstrap refits)
        self._prep(0.0)
        c, v, n = self._medians(np.ones(self.n))
        if len(c) == 0:
            return
        self.increasing = _direction(c, v)
        if self.has_z:
            for _ in range(2):
                v = pava(v, n, self.increasing)
                r = self.y - np.interp(self.lnx, c, v)
                dz = self.z - self.zref
                den = float(np.sum(dz * dz))
                self.beta = float(np.sum(dz * (r - np.median(r))) / den) if den > 0 else 0.0
                self._prep(self.beta)
                c, v, n = self._medians(np.ones(self.n))
        self.point = self.fit(None, _set_win=True)

    def _prep(self, beta: float) -> None:
        self.yadj = self.y - beta * (self.z - self.zref)
        self.order = np.lexsort((self.yadj, self.fb))
        fb_s = self.fb[self.order]
        brk = np.flatnonzero(np.diff(fb_s)) + 1
        self.starts = np.concatenate(([0], brk))
        self.ends = np.concatenate((brk, [self.n]))
        self.y_sorted = self.yadj[self.order]

    def _medians(self, w: np.ndarray):
        ws = w[self.order]
        med, tot = _wmedian_sorted(self.y_sorted, ws, self.starts, self.ends)
        lx = self.lnx[self.order] * ws
        cl = np.concatenate(([0.0], np.cumsum(lx)))
        with np.errstate(invalid="ignore", divide="ignore"):
            cen = (cl[self.ends] - cl[self.starts]) / tot
        keep = tot >= self.min_n
        return cen[keep], med[keep], tot[keep]

    def fit(self, w: np.ndarray | None = None, _set_win: bool = False) -> Curve:
        if self.n < self.min_n:
            return Curve(kind="cont")
        w = np.ones(self.n) if w is None else (np.asarray(w, float)[self.mask] if len(w) != self.n
                                               else np.asarray(w, float))
        c, v, n = self._medians(w)
        if len(c) == 0:
            return Curve(kind="cont")
        v = pava(v, n, self.increasing)
        cur = Curve(kind="cont", centers=c.tolist(), values=v.tolist(), counts=[float(x) for x in n],
                    lo=float(c.min() - self.margin), hi=float(c.max() + self.margin), beta=self.beta,
                    zref=self.zref, increasing=self.increasing)
        if not self.center:
            return cur
        e0 = self.yadj - (np.interp(self.lnx, c, v) if len(c) > 1 else v[0])
        nlb = int(self.lb.max()) + 2 if self.n else 1
        lbi = np.where(self.lb >= 0, self.lb, nlb - 1)            # last slot collects intervals without a bin
        if _set_win or self.win is None:
            wb, wlo, whi = [], [], []
            for b in np.unique(self.lb[self.lb >= 0]):
                k = self.lb == b
                if k.sum() < self.min_n:
                    continue
                med = float(np.median(e0[k]))
                sd = MAD_K * float(np.median(np.abs(e0[k] - med)))
                sd = sd if sd > 0 else (float(np.std(e0[k])) or 1e-6)
                half = max(HUBER_C * sd, MIN_HALF)
                wb.append(int(b)); wlo.append(med - half); whi.append(med + half)
            lo = np.full(nlb, -np.inf); hi = np.full(nlb, np.inf)
            if wb:
                lo[wb] = wlo; hi[wb] = whi
            self.win = (wb, wlo, whi)
            self.lo_pt, self.hi_pt = lo[lbi], hi[lbi]
            self.xbar = {b: float(np.mean(self.lnx[self.lb == b])) for b in wb}
        wb, wlo, whi = self.win
        ew = np.clip(e0, self.lo_pt, self.hi_pt)
        sw = np.bincount(lbi, weights=w, minlength=nlb)
        sx = np.bincount(lbi, weights=w * self.lnx, minlength=nlb)
        se = np.bincount(lbi, weights=w * ew, minlength=nlb)
        kept = [b for b in wb if sw[b] >= self.min_n]
        ox, ov = [], []
        if kept:
            xb = np.array([sx[b] / sw[b] for b in kept])
            mb = np.array([se[b] / sw[b] for b in kept])
            order = np.argsort(xb)
            xb, mb, kept = xb[order], mb[order], [kept[i] for i in order]
            if self.centring == "per_unit":
                if _set_win or self.centring_choice is None:
                    self.centring_choice = self._choose_centring(lbi, w, kept, xb, mb)
                ch = self.centring_choice
                ov_arr = _centre_offsets(self.lnx, lbi, w, kept, xb, mb, ch["mode"], ch["ridge"])
            else:
                ov_arr = _centre_offsets(self.lnx, lbi, w, kept, xb, mb, self.centring, self.centring_ridge)
            ox, ov = xb.tolist(), ov_arr.tolist()
        cur.off_x, cur.off_v = ox, ov
        cur.win_bins, cur.win_lo, cur.win_hi = list(wb), list(wlo), list(whi)
        if ox:
            # move the winsorisation bounds with the centring so test residuals are clipped around the curve
            offs = np.interp([self.xbar[b] for b in wb], ox, ov)
            cur.win_lo = [float(l - o_) for l, o_ in zip(wlo, offs)]
            cur.win_hi = [float(h - o_) for h, o_ in zip(whi, offs)]
        return cur


    def _choose_centring(self, lbi, w, kept, xb, mb) -> dict:
        """The per_unit rule on this (point) fit; xb is sorted, so neighbouring offsets are neighbouring knots."""
        j = _max_jump(_centre_offsets(self.lnx, lbi, w, kept, xb, mb, "solve"))
        if j <= PER_UNIT_JUMP:
            return {"mode": "solve", "ridge": None, "flagged": False, "solve_jump": j}
        for lam in PER_UNIT_RIDGE_GRID:
            if _max_jump(_centre_offsets(self.lnx, lbi, w, kept, xb, mb, "ridge", lam)) <= PER_UNIT_JUMP:
                return {"mode": "ridge", "ridge": lam, "flagged": False, "solve_jump": j}
        return {"mode": "bin_means", "ridge": None, "flagged": True, "solve_jump": j}


class CountFitter:
    """Rate per unit of work per ln-x bin for one unit's training data; refit with bootstrap weights."""

    def __init__(self, lnx, n, w, width=0.1, min_n=6, margin_frac=0.10, floor_rate=0.0):
        lnx = np.asarray(lnx, float)
        n = np.asarray(n, float)
        w = np.asarray(w, float)
        m = np.isfinite(lnx) & np.isfinite(n) & np.isfinite(w) & (w > 0) & (n >= 0)
        self.mask = m
        self.lnx, self.cnt, self.exp = lnx[m], n[m], w[m]
        self.width, self.min_n, self.margin = float(width), float(min_n), float(np.log(1.0 + margin_frac))
        self.floor = float(floor_rate)
        self.n = len(self.cnt)
        self.fb = np.floor(self.lnx / self.width).astype(np.int64) if self.n else np.zeros(0, np.int64)
        self.increasing, self.size = True, float("inf")
        self.point = Curve(kind="count", floor_rate=self.floor)
        if self.n < self.min_n:
            return
        self.ub, self.inv = np.unique(self.fb, return_inverse=True)
        c, r, wt, k = self._rates(np.ones(self.n))
        if len(c) == 0:
            return
        self.increasing = _direction(c, r)
        cur = self.fit(None)
        mu = np.maximum(np.interp(self.lnx, cur.centers, cur.values) if len(cur.centers) > 1
                        else np.full(self.n, cur.values[0]), self.floor) * self.exp
        den = float(np.sum(mu * mu))
        inv = float(np.sum((self.cnt - mu) ** 2 - self.cnt) / den) if den > 0 else 0.0
        self.size = 1.0 / inv if inv > 1e-9 else float("inf")
        cur.nb_size = self.size
        self.point = cur

    def _rates(self, w):
        nb = len(self.ub)
        sw = np.bincount(self.inv, weights=w, minlength=nb)
        sn = np.bincount(self.inv, weights=w * self.cnt, minlength=nb)
        se = np.bincount(self.inv, weights=w * self.exp, minlength=nb)
        sx = np.bincount(self.inv, weights=w * self.lnx, minlength=nb)
        keep = (sw >= self.min_n) & (se > 0)
        with np.errstate(invalid="ignore", divide="ignore"):
            return (sx / sw)[keep], (sn / se)[keep], se[keep], sw[keep]

    def fit(self, w: np.ndarray | None = None) -> Curve:
        if self.n < self.min_n:
            return Curve(kind="count", floor_rate=self.floor)
        w = np.ones(self.n) if w is None else (np.asarray(w, float)[self.mask] if len(w) != self.n else np.asarray(w, float))
        c, r, se, sw = self._rates(w)
        if len(c) == 0:
            return Curve(kind="count", floor_rate=self.floor)
        r = np.maximum(pava(r, se, self.increasing), self.floor)
        return Curve(kind="count", centers=c.tolist(), values=r.tolist(), counts=[float(x) for x in sw],
                     lo=float(c.min() - self.margin), hi=float(c.max() + self.margin), increasing=self.increasing,
                     nb_size=self.size, floor_rate=self.floor)


def fit_cont(lnx, y, z=None, load_bin=None, width=0.1, min_n=6, margin_frac=0.10, center=True, centring="solve",
             centring_ridge=None) -> Curve:
    return ContFitter(lnx, y, z, load_bin, width, min_n, margin_frac, center=center, centring=centring,
                      centring_ridge=centring_ridge).point


def fit_count(lnx, n, w, width=0.1, min_n=6, margin_frac=0.10, floor_rate=0.0) -> Curve:
    return CountFitter(lnx, n, w, width, min_n, margin_frac, floor_rate).point
