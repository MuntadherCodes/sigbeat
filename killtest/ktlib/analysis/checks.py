"""Pre-registered checks (kill-test plan: Decision rule; Analysis steps 2-9).

The unit of analysis is one field part (a field, or one half of a split field) in one arm. A part has one series
per unit: a node for self-reported fields, a monitor->target pair for link fields. PartSet holds the training
and test data of every unit and refits curves under bootstrap weights; the functions below turn residuals into
the bias, count, noise, false-alarm, detection and coverage checks.

Bootstrap: whole 7-minute segments (time-based: day, step and 42-interval chunk, shared by all nodes of the arm)
are resampled, the training segments to refit the curves and the test segments to recompute the statistic, so the
curve's own error is inside every interval and cross-node correlation is kept.
"""
from __future__ import annotations

import math
import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ..config import delta0 as _delta0
from ..config import optional as _optional
from ..config import target_arl as _target_arl
from . import cusum as K
from . import oc as OC
from .curves import ContFitter, CountFitter, Curve
from .fields import Part, Variant, f2_costmodel, link_frame
from .ingest import load_intervals, load_links

GO, BETWEEN, KILL, NA = "go", "between", "kill", "n/a"


# ====================================================================== data assembly
def add_segkey(df: pd.DataFrame, seg_len: int, skip: int = 0) -> pd.DataFrame:
    """Time-based segment key: (day, step, chunk of seg_len intervals counted from the end of the step's transient),
    so an 8-minute block step is one 42-interval segment rather than a 36-row chunk and a 6-row tail."""
    df = df.copy()
    if df.empty:
        df["segkey"] = pd.Series(dtype="int64")
        return df
    g0 = np.round(pd.to_numeric(df.get("step_start"), errors="coerce") / 10.0) + int(skip)
    chunk = np.floor((df["g"] - g0) / float(seg_len))
    day = pd.to_numeric(df["day"], errors="coerce")
    seq = pd.to_numeric(df["seq"], errors="coerce")
    ok = (day >= 0) & (seq >= 0) & np.isfinite(chunk) & (chunk >= 0)
    key = (day.fillna(-1) * 1_000_000 + seq.fillna(-1) * 1_000 + chunk.fillna(-1)).where(ok, -1)
    df["segkey"] = key.astype("int64")
    return df


# ====================================================================== day-0 amendment switches (PREREG.md §11)
def centre_curves(cfg: dict) -> bool:
    """A4: curves centred on the training mean per load bin (true) or the plan's median curve (false)."""
    v = cfg["analysis"].get("centre_curves", True)
    if not isinstance(v, bool):
        raise ValueError(f"analysis.centre_curves must be true or false, not {v!r}")
    return v


def peer_rule(cfg: dict, peer: bool) -> bool:
    """A5: whether a peer-relative variant is judged by the per-node interval rule. analysis.bias.peer_rule is
    'node_interval' (the amendment) or 'pooled' (the plan: the pooled line, as for every other variant)."""
    mode = cfg["analysis"]["bias"].get("peer_rule", "node_interval")
    if mode not in ("node_interval", "pooled"):
        raise ValueError(f"analysis.bias.peer_rule must be node_interval or pooled, not {mode!r}")
    return bool(peer) and mode == "node_interval"


def exclude_hotspot_coordinator(cfg: dict) -> bool:
    """A7: the hotspot coordinator's own intervals are left out of curve fitting and the bias, noise and count
    checks (true), or kept like any other interval (false, the plan)."""
    v = cfg["analysis"].get("exclude_hotspot_coordinator", True)
    if not isinstance(v, bool):
        raise ValueError(f"analysis.exclude_hotspot_coordinator must be true or false, not {v!r}")
    return v


def count_cost_reference(cfg: dict) -> str:
    """A3: the false-alarm cost of a count misfit is a multiple of the per-CUSUM budget ('budget', the amendment)
    or of the field's own in-control rate at the same threshold ('own_rate', the plan)."""
    ref = cfg["analysis"]["counts"].get("cost_reference", "budget")
    if ref not in ("budget", "own_rate"):
        raise ValueError(f"analysis.counts.cost_reference must be budget or own_rate, not {ref!r}")
    return ref


def apply_hotspot_rule(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """A7 on an interval table: usable &= not hot when the switch is on. The false-alarm set (fa_set) keeps them."""
    if exclude_hotspot_coordinator(cfg) and "hot" in df and "usable" in df and len(df):
        hot = df["hot"]
        if hot.dtype != bool:
            hot = hot.astype(str).str.lower().isin(["true", "1", "1.0"])
        df["usable"] = df["usable"].astype(bool) & ~hot
    return df


class ArmData:
    """One arm's interval tables (per node) and link table, restricted to the given days."""

    def __init__(self, work: str, cfg: dict, arm: str, days: list[int] | None = None):
        self.arm, self.cfg = arm, cfg
        self.nodes = list(cfg["arms"][arm]["nodes"])
        self.n_bins = len(cfg["analysis"]["load_bins_pct"])
        seg_len = int(cfg["analysis"]["segment_intervals"])
        skip = int(round(float(cfg["schedule"]["transient_s"]) / 10.0))
        self.iv: dict[str, pd.DataFrame] = {}
        for n in self.nodes:
            df = load_intervals(work, n)
            if df.empty:
                continue
            if days is not None:
                df = df[df["day"].isin(days)]
            for c in ("ok", "usable", "fa_set", "excluded", "transient", "in_repair", "hot", "hot_any", "idle"):
                if c in df:
                    df[c] = df[c].astype(str).str.lower().isin(["true", "1", "1.0"])
            df = apply_hotspot_rule(df, cfg)
            self.iv[n] = add_segkey(df.sort_values("g").reset_index(drop=True), seg_len, skip)
        L = [load_links(work, n) for n in self.nodes]
        L = [x for x in L if not x.empty]
        lk = pd.concat(L, ignore_index=True) if L else pd.DataFrame()
        if not lk.empty:
            lk = lk[lk["target"].isin(self.nodes) & lk["monitor"].isin(self.nodes)]
        self.lk = link_frame(lk, self.iv) if not lk.empty else pd.DataFrame()
        if not self.lk.empty and days is not None:
            self.lk = self.lk[self.lk["day"].isin(days)].reset_index(drop=True)

    def days(self) -> list[int]:
        d = set()
        for df in self.iv.values():
            d |= set(int(x) for x in df["day"].unique() if x >= 0)
        return sorted(d)

    @classmethod
    def from_frames(cls, cfg: dict, arm: str, iv: dict, links: pd.DataFrame | None) -> "ArmData":
        """Build from in-memory interval tables (the online gate)."""
        self = cls.__new__(cls)
        self.arm, self.cfg = arm, cfg
        self.nodes = list(cfg["arms"][arm]["nodes"])
        self.n_bins = len(cfg["analysis"]["load_bins_pct"])
        seg_len = int(cfg["analysis"]["segment_intervals"])
        skip = int(round(float(cfg["schedule"]["transient_s"]) / 10.0))
        self.iv = {n: add_segkey(apply_hotspot_rule(df.copy(), cfg).sort_values("g").reset_index(drop=True), seg_len, skip)
                   for n, df in iv.items()}
        lk = links if links is not None else pd.DataFrame()
        if not lk.empty:
            lk = lk[lk["target"].isin(self.nodes) & lk["monitor"].isin(self.nodes)]
        self.lk = link_frame(lk, self.iv) if not lk.empty else pd.DataFrame()
        return self


def part_frame(ad: ArmData, variant: Variant, part: Part, coef=None) -> pd.DataFrame:
    """Long table of one field part: unit, g, day, segkey, bin, flags and the field's values."""
    cfg = ad.cfg
    rows = []
    base_cols = ["g", "day", "seq", "segkey", "bin", "usable", "fa_set"]
    if variant.scope == "node":
        for n, iv in ad.iv.items():
            if iv.empty:
                continue
            if variant.needs_fit:
                c = coef.get(n) if isinstance(coef, dict) else coef
                P = part.fn(iv, cfg, c)
            else:
                P = part.fn(iv, cfg)
            df = iv[base_cols].copy()
            df["unit"], df["target"], df["monitor"] = n, n, n
            for c in P.columns:
                df[c] = P[c].to_numpy()
            rows.append(df)
    else:
        lk = ad.lk
        if lk is None or lk.empty:
            return pd.DataFrame()
        P = part.fn(lk, cfg)
        df = lk[[c for c in base_cols if c in lk]].copy()
        df["unit"] = lk["monitor"].astype(str) + ">" + lk["target"].astype(str)
        df["target"], df["monitor"] = lk["target"].to_numpy(), lk["monitor"].to_numpy()
        for c in P.columns:
            df[c] = P[c].to_numpy()
        rows.append(df)
    if not rows:
        return pd.DataFrame()
    F = pd.concat(rows, ignore_index=True)
    F["valid"] = F["valid"].fillna(False).astype(bool)
    F["usable"] = F["usable"].fillna(False).astype(bool)
    F["fa_set"] = F["fa_set"].fillna(False).astype(bool)
    F["bin"] = pd.to_numeric(F["bin"], errors="coerce").fillna(-1).astype(int)
    F["segkey"] = pd.to_numeric(F["segkey"], errors="coerce").fillna(-1).astype("int64")
    return F.sort_values(["unit", "g"]).reset_index(drop=True)


def peer_groups(units: list[str], scope: str) -> dict[str, list[str]]:
    """Peers whose mean is subtracted (amendment A1): the arm's other nodes; for a link m>t, m's other links."""
    out = {}
    for u in units:
        if scope == "node":
            out[u] = [v for v in units if v != u]
        else:
            m, t = u.split(">")
            out[u] = [v for v in units if v.split(">")[0] == m and v != u]
    return out


# ====================================================================== PartSet
@dataclass
class Unit:
    name: str
    fitter: object
    tr_seg: np.ndarray                    # training segment index per training row (all rows, before masking)
    g: np.ndarray                         # test rows (fa_set), sorted by g
    day: np.ndarray
    bin: np.ndarray
    usable: np.ndarray
    valid: np.ndarray
    lnx: np.ndarray
    y: np.ndarray | None = None
    z: np.ndarray | None = None
    n: np.ndarray | None = None
    w: np.ndarray | None = None
    te_seg: np.ndarray | None = None      # test segment index (-1 = not in a usable test segment)
    peers: list = field(default_factory=list)   # [(peer unit, index into its test rows or -1)]


class PartSet:
    def __init__(self, F: pd.DataFrame, kind: str, cfg: dict, train_days, test_days, peer: bool = False,
                 scope: str = "node", floor_rate: float = 0.0):
        a = cfg["analysis"]
        self.kind, self.cfg, self.peer, self.scope = kind, cfg, peer, scope
        # A10: an interval with fewer valid peers than analysis.peer_min gives no evidence (default 1, the kill test)
        self.peer_min = max(1, int(_optional(cfg, ("analysis", "peer_min"))))
        self.n_bins = len(a["load_bins_pct"])
        self.train_days, self.test_days = list(train_days), list(test_days)
        tr_mask = F["day"].isin(self.train_days) & F["usable"] & F["valid"]
        te_mask = F["day"].isin(self.test_days) & F["fa_set"]
        self.tr_segs = np.unique(F.loc[tr_mask & (F["segkey"] >= 0), "segkey"].to_numpy())
        self.te_segs = np.unique(F.loc[te_mask & F["usable"] & (F["segkey"] >= 0), "segkey"].to_numpy())
        self.units: dict[str, Unit] = {}
        width, min_n, margin = a["bin_width_lnx"], a["min_intervals_per_curve_bin"], a["range_margin_frac"]
        for u, Fu in F.groupby("unit", sort=True):
            tr = Fu[tr_mask.loc[Fu.index]]
            te = Fu[te_mask.loc[Fu.index]].sort_values("g")
            if kind == "cont":
                z = tr["z"] if "z" in tr and np.isfinite(tr["z"]).any() else None
                fit = ContFitter(tr["lnx"], tr["y"], z, tr["bin"], width, min_n, margin, center=centre_curves(cfg),
                                 centring=_optional(cfg, ("analysis", "centring")),
                                 centring_ridge=_optional(cfg, ("analysis", "centring_ridge")))
            else:
                fit = CountFitter(tr["lnx"], tr["n"], tr["w"], width, min_n, margin, floor_rate)
            trs = np.searchsorted(self.tr_segs, tr["segkey"].to_numpy())
            trs = np.where((tr["segkey"].to_numpy() >= 0) & (trs < len(self.tr_segs)), trs, -1)
            tes = np.searchsorted(self.te_segs, te["segkey"].to_numpy())
            ok_te = (te["segkey"].to_numpy() >= 0) & (tes < len(self.te_segs)) & te["usable"].to_numpy()
            if len(self.te_segs):
                ok_te &= self.te_segs[np.clip(tes, 0, len(self.te_segs) - 1)] == te["segkey"].to_numpy()
            tes = np.where(ok_te, tes, -1)
            unit = Unit(name=u, fitter=fit, tr_seg=trs, g=te["g"].to_numpy(float), day=te["day"].to_numpy(int),
                        bin=te["bin"].to_numpy(int), usable=te["usable"].to_numpy(bool),
                        valid=te["valid"].to_numpy(bool), lnx=te["lnx"].to_numpy(float), te_seg=tes)
            if kind == "cont":
                unit.y = te["y"].to_numpy(float)
                unit.z = te["z"].to_numpy(float) if "z" in te else None
            else:
                unit.n = te["n"].to_numpy(float)
                unit.w = te["w"].to_numpy(float)
            self.units[u] = unit
        if peer and kind == "cont":
            groups = peer_groups(list(self.units), scope)
            for u, U in self.units.items():
                for v in groups[u]:
                    V = self.units[v]
                    pos = np.searchsorted(V.g, U.g)
                    pos = np.clip(pos, 0, max(len(V.g) - 1, 0))
                    hit = (len(V.g) > 0) & (V.g[pos] == U.g) if len(V.g) else np.zeros(len(U.g), bool)
                    U.peers.append((v, np.where(hit, pos, -1)))
        self.point = self.curves(None)

    # ------------------------------------------------------------ curves and residuals
    def curves(self, wseg_tr: np.ndarray | None) -> dict[str, Curve]:
        out = {}
        for u, U in self.units.items():
            if wseg_tr is None:
                out[u] = U.fitter.point
            else:
                w = np.where(U.tr_seg >= 0, wseg_tr[np.clip(U.tr_seg, 0, len(wseg_tr) - 1)], 0.0)
                out[u] = U.fitter.fit(w)
        return out

    def residuals(self, curves: dict[str, Curve], winsorise: bool = True) -> dict[str, np.ndarray]:
        """Continuous: e = y - F (NaN where invalid or out of range), winsorised, peer-differenced if peer.
        Count: expected count mu = rate x exposure (NaN where invalid or out of range)."""
        out = {}
        for u, U in self.units.items():
            c = curves[u]
            if self.kind == "cont":
                pred = c.predict(U.lnx, U.z) if c.ok else np.full(len(U.lnx), np.nan)
                e = np.where(U.valid, U.y - pred, np.nan)
                out[u] = c.winsorise(e, U.bin) if winsorise else e
            else:
                pred = c.predict(U.lnx) if c.ok else np.full(len(U.lnx), np.nan)
                out[u] = np.where(U.valid, pred * U.w, np.nan)
        if self.peer and self.kind == "cont":
            out = self.peer_transform(out)
        return out

    def peer_transform(self, E: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        res = {}
        for u, U in self.units.items():
            if not U.peers:
                res[u] = np.full(len(U.g), np.nan)
                continue
            acc = np.zeros(len(U.g))
            cnt = np.zeros(len(U.g))
            for v, idx in U.peers:
                ev = np.where(idx >= 0, E[v][np.clip(idx, 0, max(len(E[v]) - 1, 0))] if len(E[v]) else np.nan, np.nan)
                f = np.isfinite(ev)
                acc[f] += ev[f]
                cnt[f] += 1
            with np.errstate(invalid="ignore", divide="ignore"):
                res[u] = np.where(cnt >= self.peer_min, E[u] - acc / np.maximum(cnt, 1), np.nan)
        return res

    def knee_ok(self, u: str, knee: float | None) -> np.ndarray:
        U = self.units[u]
        if knee is None:
            return np.ones(len(U.g), bool)
        return self.point[u].slope(U.lnx) <= float(knee)

    def in_range(self, u: str) -> np.ndarray:
        U = self.units[u]
        c = self.point[u]
        return c.in_range(U.lnx) if c.ok else np.zeros(len(U.g), bool)

    # ------------------------------------------------------------ aggregation
    def cells(self, E: dict[str, np.ndarray], wseg_te: np.ndarray | None, knee: float | None):
        """Per unit and load bin: weighted sum of residuals and weight, over usable test rows with evidence."""
        units = list(self.units)
        B = self.n_bins
        S = np.zeros((len(units), B))
        C = np.zeros((len(units), B))
        for i, u in enumerate(units):
            U = self.units[u]
            e = E[u]
            m = U.usable & np.isfinite(e) & self.knee_ok(u, knee) & (U.bin >= 0)
            if wseg_te is None:
                wt = np.where(U.te_seg >= 0, 1.0, 0.0)
            else:
                wt = np.where(U.te_seg >= 0, wseg_te[np.clip(U.te_seg, 0, len(wseg_te) - 1)], 0.0)
            m &= wt > 0
            S[i] = np.bincount(U.bin[m], weights=wt[m] * e[m], minlength=B)[:B]
            C[i] = np.bincount(U.bin[m], weights=wt[m], minlength=B)[:B]
        return S, C

    def coverage(self, E: dict[str, np.ndarray], knee: float | None):
        """Share of usable test intervals that carry evidence (valid, in range, knee-ok), per bin and overall."""
        B = self.n_bins
        num = np.zeros(B)
        den = np.zeros(B)
        for u, U in self.units.items():
            base = U.usable & (U.bin >= 0)
            ev = base & np.isfinite(E[u]) & self.knee_ok(u, knee)
            den += np.bincount(U.bin[base], minlength=B)[:B]
            num += np.bincount(U.bin[ev], minlength=B)[:B]
        with np.errstate(invalid="ignore", divide="ignore"):
            per_bin = np.where(den > 0, num / np.maximum(den, 1), np.nan)
        overall = float(num.sum() / den.sum()) if den.sum() > 0 else float("nan")
        return per_bin, overall, den

    def row_counts(self, which: str = "test", E: dict | None = None) -> np.ndarray:
        """Usable intervals per load bin, averaged over units: the test rows that carry evidence, or the training
        rows the curves were fitted on."""
        B = self.n_bins
        out = np.zeros(B)
        nu = 0
        for u, U in self.units.items():
            if which == "test":
                k = U.usable & (U.bin >= 0) & (U.te_seg >= 0)
                if E is not None:
                    k &= np.isfinite(E[u])
                out += np.bincount(U.bin[k], minlength=B)[:B]
            else:
                lb = getattr(U.fitter, "lb", None)
                if lb is None:
                    continue
                out += np.bincount(lb[lb >= 0], minlength=B)[:B]
            nu += 1
        return out / max(nu, 1)

    def node_correlation(self, E: dict[str, np.ndarray]) -> float:
        """Mean pairwise correlation between units of their segment means (the scale the bias check pools at;
        slow shared drifts weigh more there than in single intervals). Falls back to interval-level residuals when
        fewer than 20 segments are shared."""
        names = list(self.units)
        seg_means = {}
        for u in names:
            U = self.units[u]
            k = (U.te_seg >= 0) & np.isfinite(E[u]) & U.usable
            if k.any():
                s = pd.Series(E[u][k]).groupby(U.te_seg[k]).mean()
                seg_means[u] = s
        vals = []
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = seg_means.get(names[i]), seg_means.get(names[j])
                if a is not None and b is not None:
                    common = a.index.intersection(b.index)
                    if len(common) >= 20:
                        vals.append(float(np.corrcoef(a[common], b[common])[0, 1]))
                        continue
                A, Bu = self.units[names[i]], self.units[names[j]]
                if not len(Bu.g):
                    continue
                pos = np.clip(np.searchsorted(Bu.g, A.g), 0, len(Bu.g) - 1)
                hit = Bu.g[pos] == A.g
                x, y = E[names[i]][hit], E[names[j]][pos[hit]]
                m = np.isfinite(x) & np.isfinite(y)
                if m.sum() > 50:
                    vals.append(float(np.corrcoef(x[m], y[m])[0, 1]))
        vals = [v for v in vals if np.isfinite(v)]
        return float(np.clip(np.mean(vals), 0.0, 0.95)) if vals else 0.0


# ====================================================================== bootstrap
def _multinomial(rng, n):
    return rng.multinomial(n, np.full(n, 1.0 / n)).astype(float) if n > 0 else np.zeros(0)


def boot_bias(ps: PartSet, reps: int, rng, knees=(None,)) -> dict:
    """Point and bootstrap replicates of the bias per unit and load bin, for each knee candidate."""
    E0 = ps.residuals(ps.point)
    out = {"units": list(ps.units), "knees": {}}
    for kn in knees:
        S, C = ps.cells(E0, None, kn)
        with np.errstate(invalid="ignore", divide="ignore"):
            point = np.where(C > 0, S / np.maximum(C, 1e-12), np.nan)
        cov_bin, cov_all, den = ps.coverage(E0, kn)
        out["knees"][kn] = {"point": point, "count": C, "reps": np.full((reps,) + point.shape, np.nan),
                            "coverage_bin": cov_bin, "coverage": cov_all, "den": den}
    ntr, nte = len(ps.tr_segs), len(ps.te_segs)
    for r in range(reps):
        wtr = _multinomial(rng, ntr)
        wte = _multinomial(rng, nte)
        cur = ps.curves(wtr)
        E = ps.residuals(cur)
        for kn in knees:
            S, C = ps.cells(E, wte, kn)
            with np.errstate(invalid="ignore", divide="ignore"):
                out["knees"][kn]["reps"][r] = np.where(C > 0, S / np.maximum(C, 1e-12), np.nan)
    return out


def boot_counts(ps: PartSet, reps: int, rng) -> dict:
    """Pooled observed/expected count ratio on the test rows, point and bootstrap replicates."""
    def ratio(E, wte):
        num = den = 0.0
        per = {}
        for u, U in ps.units.items():
            mu = E[u]
            m = U.usable & np.isfinite(mu) & np.isfinite(U.n) & (U.te_seg >= 0)
            wt = np.ones(len(mu)) if wte is None else wte[np.clip(U.te_seg, 0, max(len(wte) - 1, 0))]
            a, b = float(np.sum(wt[m] * U.n[m])), float(np.sum(wt[m] * mu[m]))
            num += a
            den += b
            per[u] = (a, b)
        return (num / den if den > 0 else float("nan")), per
    E0 = ps.residuals(ps.point)
    r0, per = ratio(E0, None)
    rr = np.full(reps, np.nan)
    ntr, nte = len(ps.tr_segs), len(ps.te_segs)
    for r in range(reps):
        wtr = _multinomial(rng, ntr)
        wte = _multinomial(rng, nte)
        rr[r] = ratio(ps.residuals(ps.curves(wtr)), wte)[0]
    cov_bin, cov_all, den = ps.coverage(E0, None)
    by_bin = {}
    for u, U in ps.units.items():
        m = U.usable & np.isfinite(E0[u]) & np.isfinite(U.n) & (U.bin >= 0)
        for b in np.unique(U.bin[m]):
            k = m & (U.bin == b)
            o, e = by_bin.get(int(b), (0.0, 0.0))
            by_bin[int(b)] = (o + float(U.n[k].sum()), e + float(E0[u][k].sum()))
    return {"ratio": r0, "reps": rr, "per_unit": {u: (a / b if b > 0 else float("nan")) for u, (a, b) in per.items()},
            "obs_exp": per, "by_bin": by_bin, "coverage_bin": cov_bin, "coverage": cov_all}


# ====================================================================== judges
def holm_reject(pvals: np.ndarray, alpha: float) -> np.ndarray:
    p = np.asarray(pvals, float)
    rej = np.zeros(len(p), bool)
    order = np.argsort(p)
    m = len(p)
    for i, j in enumerate(order):
        if p[j] <= alpha / (m - i):
            rej[j] = True
        else:
            break
    return rej


def judge_bias(kb: dict, cfg: dict, ci: float, claim_min_cov: float | None = None, peer: bool = False) -> dict:
    """Go: pooled interval inside +-go_pooled D0 in every claimable bin and every node estimate inside +-go_node D0.
    Kill: some node's bias significantly beyond +-kill D0 (z-test with the bootstrap SE, Holm over node-bin cells).

    Peer-relative residuals average to zero over the arm's nodes by construction, so for a peer variant the
    pooled line is replaced by: every node's interval inside +-go_node D0 (A5; analysis.bias.peer_rule: pooled
    keeps the pooled line)."""
    from scipy import stats
    peer = peer_rule(cfg, peer)
    a = cfg["analysis"]
    D0 = _delta0(cfg)
    b = a["bias"]
    point, reps, cnt = kb["point"], kb["reps"], kb["count"]
    cov_bin = kb["coverage_bin"]
    min_cov = a["coverage"]["no_claim_below"] if claim_min_cov is None else claim_min_cov
    claim = np.isfinite(cov_bin) & (cov_bin >= min_cov) & (np.nansum(cnt, axis=0) > 0)
    lo_q, hi_q = (1 - ci) / 2, (1 + ci) / 2
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        pooled_pt = np.nanmean(np.where(cnt > 0, point, np.nan), axis=0)
        pooled_rep = np.nanmean(np.where(np.isfinite(reps), reps, np.nan), axis=1)      # reps x bins
        lo = np.nanquantile(pooled_rep, lo_q, axis=0) if len(pooled_rep) else np.full(len(claim), np.nan)
        hi = np.nanquantile(pooled_rep, hi_q, axis=0) if len(pooled_rep) else np.full(len(claim), np.nan)
        node_lo = np.nanquantile(reps, lo_q, axis=0) if len(reps) else np.full(point.shape, np.nan)
        node_hi = np.nanquantile(reps, hi_q, axis=0) if len(reps) else np.full(point.shape, np.nan)
        node_se = np.nanstd(reps, axis=0) if len(reps) > 2 else np.full(point.shape, np.nan)
    gp, gn, kl = b["go_pooled"] * D0, b["go_node"] * D0, b["kill"] * D0
    node_cells = (cnt >= float(b.get("min_cell_intervals", 1))) & claim[None, :]
    if peer:
        inside = node_cells & np.isfinite(node_lo) & (node_lo > -gn) & (node_hi < gn)
        go_pooled = bool(node_cells.any() and np.all(inside[node_cells]))
    else:
        bins_ok = claim & np.isfinite(lo) & (lo > -gp) & (hi < gp)
        go_pooled = bool(claim.any() and bins_ok[claim].all())
    node_ok = bool(np.all(np.abs(point[node_cells]) <= gn)) if node_cells.any() else False
    pv, cells = [], []
    for i in range(point.shape[0]):
        for j in range(point.shape[1]):
            if not node_cells[i, j] or not np.isfinite(point[i, j]):
                continue
            se = node_se[i, j]
            excess = abs(point[i, j]) - kl
            if excess <= 0 or not np.isfinite(se) or se <= 0:
                p = 1.0
            else:
                p = float(stats.norm.sf(excess / se))
            pv.append(p)
            cells.append((i, j))
    rej = holm_reject(np.array(pv), b["kill_family_alpha"]) if pv else np.zeros(0, bool)
    killed = [cells[k] for k in np.flatnonzero(rej)]
    status = KILL if killed else (GO if (go_pooled and node_ok) else BETWEEN)
    return {"status": status, "pooled": pooled_pt.tolist(), "lo": lo.tolist(), "hi": hi.tolist(),
            "claim_bins": claim.tolist(), "go_pooled": go_pooled, "node_ok": node_ok, "peer_rule": peer,
            "node_point": point.tolist(), "node_lo": node_lo.tolist(), "node_hi": node_hi.tolist(),
            "killed_cells": killed, "coverage_bin": cov_bin.tolist(), "coverage": kb["coverage"],
            "max_abs_pooled_D0": float(np.nanmax(np.abs(pooled_pt[claim])) / D0) if claim.any() else float("nan"),
            "max_abs_node_D0": float(np.nanmax(np.abs(point[node_cells])) / D0) if node_cells.any() else float("nan")}


def judge_noise(sd_test: float, sd_ref: float, cfg: dict) -> dict:
    r = sd_test / sd_ref if sd_ref and sd_ref > 0 else float("nan")
    st = GO if (np.isfinite(r) and r <= cfg["analysis"]["noise"]["go_ratio_max"]) else BETWEEN
    return {"status": st, "ratio": r, "sd_test": sd_test, "sd_ref": sd_ref}


def pooled_sd(E: dict[str, np.ndarray], ps: PartSet, mask_fn=None) -> tuple[float, dict]:
    """Time-weighted pooled within-bin SD of residuals (bias per bin removed), over units."""
    B = ps.n_bins
    ss = np.zeros(B)
    nn = np.zeros(B)
    per_bin = {}
    for u, U in ps.units.items():
        e = E[u]
        m = U.usable & np.isfinite(e) & (U.bin >= 0)
        if mask_fn is not None:
            m &= mask_fn(u)
        for b in np.unique(U.bin[m]):
            x = e[m & (U.bin == b)]
            if len(x) < 2:
                continue
            ss[b] += float(np.sum((x - x.mean()) ** 2))
            nn[b] += len(x) - 1
    for b in range(B):
        if nn[b] > 0:
            per_bin[b] = math.sqrt(ss[b] / nn[b])
    tot = float(nn.sum())
    return (math.sqrt(float(ss.sum()) / tot) if tot > 0 else float("nan")), per_bin


def count_multiplier(model: K.CountModel, ratio: float, target: float, h: float | None = None,
                     reference: str = "budget") -> float:
    """False alarms at the operating threshold h0 under a count misfit `ratio`.

    reference 'budget' (A3): a multiple of the per-CUSUM budget 1/target. For dense counts this equals
    rate(ratio)/rate(1); for sparse counts, whose discrete chain sits below the budget at h0, it stays meaningful
    when rate(1) is negligible.
    reference 'own_rate' (the plan): rate(ratio)/rate(1) at the same threshold; NaN when rate(1) is 0."""
    h = model.h0 if h is None else h
    if not np.isfinite(h):
        return float("nan")
    if reference == "own_rate":
        r1 = model.rate(h, 1.0)
        return model.rate(h, ratio) / r1 if r1 > 0 else float("nan")
    if reference != "budget":
        raise ValueError(f"unknown count cost reference {reference!r}")
    return model.rate(h, ratio) * target


def judge_counts(kc: dict, models: list[K.CountModel], cfg: dict, ci: float, target: float) -> dict:
    a = cfg["analysis"]["counts"]
    reps = kc["reps"][np.isfinite(kc["reps"])]
    hi = float(np.quantile(reps, ci)) if len(reps) else float("nan")
    lo = float(np.quantile(reps, 1 - ci)) if len(reps) else float("nan")
    ref = count_cost_reference(cfg)
    mu_hi = [count_multiplier(m, hi, target, reference=ref) for m in models if np.isfinite(hi)]
    mu_lo = [count_multiplier(m, lo, target, reference=ref) for m in models if np.isfinite(lo)]
    m_hi = float(np.median(mu_hi)) if mu_hi else float("nan")
    m_lo = float(np.median(mu_lo)) if mu_lo else float("nan")
    if np.isfinite(m_lo) and m_lo >= a["kill_mult_min"]:
        st = KILL
    elif np.isfinite(m_hi) and m_hi <= a["go_mult_max"]:
        st = GO
    else:
        st = BETWEEN
    se = float(np.std(np.log(reps[reps > 0]))) if len(reps[reps > 0]) > 2 else float("nan")
    return {"status": st, "ratio": kc["ratio"], "lo": lo, "hi": hi, "mult_hi": m_hi, "mult_lo": m_lo,
            "se_log_ratio": se, "coverage": kc["coverage"], "per_unit": kc["per_unit"]}


# ====================================================================== deployed CUSUMs
def unit_series(ps: PartSet, E: dict[str, np.ndarray], u: str, knee: float | None, model):
    """Increments of the deployed CUSUM over the unit's test rows (fa_set, sorted by g)."""
    U = ps.units[u]
    ok = np.isfinite(E[u]) & ps.knee_ok(u, knee) & (U.bin >= 0)
    if ps.kind == "cont":
        return K.cont_increments(E[u], U.bin, ok, U.g, model, ps.n_bins)
    return K.count_increments(U.n, E[u], ok, model)


def fit_cont_model(ps: PartSet, E: dict[str, np.ndarray], u: str, knee, cfg: dict, target: float) -> K.ContModel:
    """AR(1) + Student-t innovations fitted to the given residuals (day 3 against the day-2 curve)."""
    a = cfg["analysis"]
    U = ps.units[u]
    ok = np.isfinite(E[u]) & ps.knee_ok(u, knee) & (U.bin >= 0)
    rho = K.fit_ar1(E[u], ok, U.g)
    uu = K.innovations(E[u], ok, U.g, rho)
    sig, df, n = K.fit_scale_df(uu, U.bin)
    m = K.ContModel(rho=rho, sigma_u=sig, weights=K.bin_weights(U.bin, ok), df=df, clip=float(a["huber_c"]),
                    delta0=_delta0(cfg), knee=knee, n_innov=n)
    if sig and m.weights:
        ns = int(a["chain_states"])
        m.h0 = K.solve_threshold(lambda h: m.rate(h, n_states=ns), target)
        m.h = m.h0 * (1.0 + float(a["threshold_allowance"]))
    return m


def fit_count_model(ps: PartSet, E: dict[str, np.ndarray], u: str, cfg: dict, target: float,
                    curve: Curve) -> K.CountModel:
    a = cfg["analysis"]
    U = ps.units[u]
    ok = np.isfinite(E[u]) & (U.bin >= 0)
    mu0 = {}
    for b in np.unique(U.bin[ok]):
        mu0[int(b)] = float(np.median(E[u][ok & (U.bin == b)]))
    m = K.CountModel(r0=float(a["count_design_ratio"]), size=float(curve.nb_size), mu0=mu0,
                     weights=K.bin_weights(U.bin, ok), mu_min=float(a.get("count_llr_min_mu", 0.1)))
    if mu0 and m.weights:
        ns = int(a["chain_states"])
        m.h0 = K.solve_threshold(lambda h: m.rate(h, n_states=ns), target)
        m.h = m.h0 * (1.0 + float(a["threshold_allowance"]))
    return m


def excursion_counts(ps: PartSet, E, knee, models: dict, ks=(2, 3)) -> dict:
    """Excursions at phi >= k (re-armed below k - 1) per unit, with the CUSUM exposure in intervals."""
    out = {}
    for u in ps.units:
        m = models.get(u)
        if m is None:
            continue
        ell = unit_series(ps, E, u, knee, m)
        phi = K.cusum_path(ell) / K.LN10
        out[u] = {"exposure": int(np.isfinite(ell).sum()), **{f"k{k}": int(len(K.excursions(phi, k))) for k in ks},
                  "frozen_alarms": int(len(K.excursions(phi, m.h / K.LN10))) if np.isfinite(m.h) else None}
    return out


def bias_equivalent_ratio(model, cfg: dict, k: float = 2.0) -> float:
    """Excursion-rate multiplier at phi >= k that a residual bias of go_pooled x D0 would cause."""
    b = cfg["analysis"]["bias"]["go_pooled"]
    h = k * K.LN10
    if isinstance(model, K.ContModel):
        if not model.sigma_u:
            return float("nan")
        sig = model.sigma_vec(max(max(model.sigma_u), max(model.weights or {0: 0})) + 1)
        mus = {bb: (1 - model.rho) * b * model.delta0 / sig[bb] for bb in model.weights}
        r0 = model.rate(h)
        return model.rate(h, mus=mus) / r0 if r0 > 0 else float("nan")
    # counts: excursions at k under the misfit ratio whose cost at h0 equals the count go line
    r0 = model.rate(h, 1.0)
    rg = count_go_ratio(model, cfg)
    rr = model.rate(h, rg) if np.isfinite(rg) else float("nan")
    return rr / r0 if r0 > 0 else float("nan")


def count_go_ratio(model: K.CountModel, cfg: dict) -> float:
    """The count misfit ratio whose false-alarm cost at h0 reaches the count go line (11.4x the budget, or the
    field's own rate when analysis.counts.cost_reference is own_rate)."""
    from ..config import target_arl
    target = target_arl(cfg)
    line = cfg["analysis"]["counts"]["go_mult_max"]
    if not np.isfinite(model.h0):
        return float("nan")
    lo, hi = 1.0, 1.5
    ref = count_cost_reference(cfg)
    if not np.isfinite(count_multiplier(model, 1.0, target, reference=ref)):
        return float("nan")
    while count_multiplier(model, hi, target, reference=ref) < line and hi < 64:
        lo, hi = hi, hi * 1.5
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        if count_multiplier(model, mid, target, reference=ref) < line:
            lo = mid
        else:
            hi = mid
    return lo


def implied_factor(ps: PartSet, E, knee, models: dict, cfg: dict, target: float, h_factor: float = 1.0,
                   count_ratio: float | None = None) -> dict:
    """False-alarm rate at the frozen threshold implied by the measured bias, noise and tails, as a multiple
    of the per-CUSUM budget (1 = on target). Time-weighted mean over units."""
    rates, wts, per = [], [], {}
    for u, U in ps.units.items():
        m = models.get(u)
        if m is None or not np.isfinite(m.h):
            continue
        h = m.h * h_factor
        if ps.kind == "cont":
            ok = np.isfinite(E[u]) & ps.knee_ok(u, knee) & (U.bin >= 0)
            zz = K.std_innovations(E[u], U.bin, ok, U.g, m, ps.n_bins)
            fin = np.isfinite(zz)
            mus, taus = {}, {}
            for b in np.unique(U.bin[fin]):
                x = np.clip(zz[fin & (U.bin == b)], -10.0, 10.0)
                if len(x) >= 10:
                    mus[int(b)] = float(np.mean(x))
                    taus[int(b)] = float(np.std(x))
            # tails measured on the test residuals (pooled, standardised by the frozen scale)
            _, df_t, _ = K.fit_scale_df(np.where(fin, zz, np.nan), np.where(fin, 0, -1), min_n=50)
            df_use = df_t if np.isfinite(df_t) else m.df
            r = m.rate(h, mus=mus, taus={b: max(t, 1e-3) for b, t in taus.items()}, df=df_use)
            per[u] = {"rate_factor": r * target, "df_test": df_t, "mu": mus, "tau": taus}
            n = int(fin.sum())
        else:
            ratio = count_ratio if count_ratio is not None else 1.0
            r = m.rate(h, ratio)
            per[u] = {"rate_factor": r * target}
            n = int(np.isfinite(E[u]).sum())
        rates.append(r)
        wts.append(max(n, 1))
    pooled = float(np.average(rates, weights=wts)) * target if rates else float("nan")
    return {"factor": pooled, "per_unit": per}


def judge_fa(exc_test: dict, exc_ref: dict, implied: dict, implied_kill: dict, r_go: float, cfg: dict,
             conf: float) -> dict:
    fa = cfg["analysis"]["fa_check"]
    x4 = sum(v["k2"] for v in exc_test.values())
    t4 = sum(v["exposure"] for v in exc_test.values())
    x3 = sum(v["k2"] for v in exc_ref.values())
    t3 = sum(v["exposure"] for v in exc_ref.values())
    ub = float(OC.ratio_upper(x4, t4, x3, t3, conf)) if t4 > 0 and t3 > 0 else float("nan")
    pt = (x4 / t4) / (x3 / t3) if (t4 > 0 and t3 > 0 and x3 > 0) else float("nan")
    x4k3 = sum(v["k3"] for v in exc_test.values())
    x3k3 = sum(v["k3"] for v in exc_ref.values())
    sparse = x3 < int(fa.get("min_ref_excursions", 10))
    go_ratio = True if sparse else bool(np.isfinite(ub) and ub <= r_go)
    go_impl = bool(np.isfinite(implied["factor"]) and implied["factor"] <= fa["implied_max_factor"])
    kill = bool(np.isfinite(implied_kill["factor"]) and implied_kill["factor"] > 1.0)
    st = KILL if kill else (GO if (go_ratio and go_impl) else BETWEEN)
    return {"status": st, "k2_test": x4, "k2_ref": x3, "exposure_test": t4, "exposure_ref": t3,
            "ratio_k2": pt, "ratio_k2_ub": ub, "ratio_go_line": r_go, "k3_test": x4k3, "k3_ref": x3k3,
            "implied_factor": implied["factor"], "implied_factor_at_kill_threshold": implied_kill["factor"],
            "go_ratio": go_ratio, "go_implied": go_impl,
            "ratio_note": "n/a: fewer than min_ref_excursions on the reference day" if sparse else ""}


def detection(ps: PartSet, E, knee, models: dict, cfg: dict, rng, losses=None) -> dict:
    """Semi-synthetic detection: a shift ln(1/(1-s)) added to held-out residuals at random onsets."""
    a = cfg["analysis"]["detection"]
    losses = list(losses or a["losses"])
    # synthetic window (kill test: 600 s = 60 intervals; A10: analysis.detection.window_s = 1,200 s); T_D beyond it
    # is censored, and an onset must be followed by W contiguous intervals
    W = int(_optional(cfg, ("analysis", "detection", "window_s"))) // int(cfg["interval_s"])
    n_on = int(a["onsets_per_node"])
    res = {}
    for s in losses:
        dlt = math.log(1.0 / (1.0 - s))
        tds = []
        for u, U in ps.units.items():
            m = models.get(u)
            if m is None or not np.isfinite(m.h) or ps.kind != "cont":
                continue
            ok = np.isfinite(E[u]) & ps.knee_ok(u, knee) & (U.bin >= 0)
            ell = K.cont_increments(E[u], U.bin, ok, U.g, m, ps.n_bins)
            path = K.cusum_path(ell)
            n = len(U.g)
            if n < W + 2:
                continue
            cand = np.arange(1, n - W)
            contig = (U.g[cand + W - 1] - U.g[cand]) == (W - 1)
            cand = cand[contig & ok[cand]]
            if len(cand) == 0:
                continue
            st = rng.choice(cand, size=min(n_on, len(cand)), replace=False)
            rows = []
            for s0 in st:
                sl = slice(s0 - 1, s0 + W)
                e_w = E[u][sl].copy()
                e_w[1:] = e_w[1:] + dlt
                rows.append(K.cont_increments(e_w, U.bin[sl], ok[sl], U.g[sl], m, ps.n_bins)[1:])
            hit = K.run_windows(None, st, path[st - 1], W, m.h, shift_ell=np.stack(rows))
            tds += [((hh + 1) * 10.0 if hh >= 0 else np.inf) for hh in hit]
        tds = np.asarray(tds, float)
        q = (lambda qq: float(np.quantile(tds, qq, method="inverted_cdf")) if len(tds) else float("nan"))
        res[s] = {"n": int(len(tds)), "median_s": q(0.5), "censored": float(np.mean(~np.isfinite(tds)))
                  if len(tds) else float("nan"), "q25_s": q(0.25), "q75_s": q(0.75)}
    return res


def judge_detection(det: dict, cfg: dict) -> dict:
    """Go: median T_D of a 25% loss <= go_median_s. Kill: median T_D of a 50% loss above the kill line
    (a median beyond the 600-s window counts as above it)."""
    a = cfg["analysis"]["detection"]
    if not det or all(v.get("n", 0) == 0 for v in det.values()):
        return {"status": NA, "median_s": {}, "detail": det}
    m25 = det.get(0.25, {}).get("median_s", float("nan"))
    m50 = det.get(0.5, {}).get("median_s", float("nan"))
    if det.get(0.5, {}).get("n", 0) > 0 and m50 > a["kill_median_s_at_50"]:
        st = KILL
    elif det.get(0.25, {}).get("n", 0) > 0 and m25 <= a["go_median_s"]:
        st = GO
    else:
        st = BETWEEN
    out = {"status": st, "median_s": {str(k): v.get("median_s") for k, v in det.items()}, "detail": det}
    lines = _optional(cfg, ("analysis", "detection", "report_lines_s"))
    if lines:                     # A10 section 5: the same medians against other lines, labelled, deciding nothing
        n25, n50 = det.get(0.25, {}).get("n", 0), det.get(0.5, {}).get("n", 0)
        out["other_lines"] = {str(L): (KILL if n50 > 0 and m50 > L else GO if n25 > 0 and m25 <= L else BETWEEN)
                              for L in lines}
    return out


# ====================================================================== roll-up
def combine(statuses: list[str]) -> str:
    s = [x for x in statuses if x != NA]
    if not s:
        return NA
    if KILL in s:
        return KILL
    if all(x == GO for x in s):
        return GO
    return BETWEEN
