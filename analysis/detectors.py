"""Failure detectors, one class per key, implementing ALGORITHM.md §2-§4 verbatim.

Every detector keeps state for ONE (monitor, target) pair and exposes

    on_arrival(t, sig_str_or_None)   -> list of transition dicts (0 or 1)
    query(t)                          -> (level, extra_dict); updates .state, emits
                                         a transition dict via .last_transition
    threshold                         -> float
    state                             -> "T" | "S"

The replayer (replay.py) drives them per ALGORITHM §0. Side inputs (oob
scrapes, echo probes) are fed with ``on_scrape`` / ``on_probe``; they never
trigger an evaluation by themselves.

Floating-point conventions the Java port must copy (see README "Spec
ambiguities"):

* Window statistics are the two-pass mean / sample variance of §2. Python
  evaluates the two sums with numpy (pairwise summation); Java sums
  sequentially in insertion order. The results differ by ~1e-13 relative,
  far inside the 1e-6 tolerance.
* z = (y - mu) / sigma; Q(z) = 0.5 * erfc(z / sqrt(2)) with z / Math.sqrt(2.0).
* Staleness discount w = exp(-age / (1000.0 * tau)).
* Signature ages (arrival - t_collect, t - t_collect) are clamped at 0 before
  use, so a sender clock slightly ahead of the monitor cannot produce
  ln(1 + negative) or a discount > 1.
* Fisher: components are visited in the fixed order time, cpu, mem, disk,
  net, stale; the series sum_{j<k} (X/2)^j / j! is accumulated iteratively
  (term_j = term_{j-1} * (X/2) / j, starting at term_0 = 1).
"""
from __future__ import annotations

import math
from collections import deque
from typing import Optional

import numpy as np

import sigcodec

LN10 = math.log(10.0)
SQRT2 = math.sqrt(2.0)
PHI_CAP = 50.0
P_FLOOR = 1e-50

# ----------------------------------------------------------------------------
# §2 numerical primitives
# ----------------------------------------------------------------------------

def erfc(z: float) -> float:
    """Numerical Recipes erfcc (Chebyshev), relative error < 1.2e-7."""
    t = 1.0 / (1.0 + 0.5 * abs(z))
    r = t * math.exp(-z * z - 1.26551223 + t * (1.00002368 + t * (0.37409196 + t * (0.09678418
        + t * (-0.18628806 + t * (0.27886807 + t * (-1.13520398 + t * (1.48851587
        + t * (-0.82215223 + t * 0.17087277)))))))))
    return r if z >= 0 else 2.0 - r


def Q(z: float) -> float:
    """Upper tail of the standard normal."""
    return 0.5 * erfc(z / SQRT2)


def phi_from_tail(p: float) -> float:
    return min(PHI_CAP, -math.log10(max(p, P_FLOOR)))


class NormalAccrual:
    """Sliding window of the last N values of y with two-pass mean / variance,
    sigma floor, and n_min gate (ALGORITHM §2)."""

    __slots__ = ("n_max", "sigma_min", "n_min", "_buf", "_dirty", "_mu", "_sigma")

    def __init__(self, n_max: int, sigma_min: float, n_min: int = 20, seed: Optional[list] = None):
        self.n_max = int(n_max)
        self.sigma_min = float(sigma_min)
        self.n_min = int(n_min)
        self._buf: deque = deque(maxlen=self.n_max)
        self._dirty = True
        self._mu = 0.0
        self._sigma = self.sigma_min
        if seed:
            for v in seed:
                self._buf.append(float(v))

    def __len__(self) -> int:
        return len(self._buf)

    @property
    def values(self) -> list:
        return list(self._buf)

    def append(self, y: float) -> None:
        self._buf.append(float(y))
        self._dirty = True

    def stats(self) -> tuple[float, float]:
        """(mu, sigma) of the current window; sigma floored at sigma_min. Requires n >= 2."""
        if self._dirty:
            arr = np.fromiter(self._buf, dtype=np.float64, count=len(self._buf))
            n = arr.shape[0]
            mu = float(arr.sum()) / n
            d = arr - mu
            var = float((d * d).sum()) / (n - 1)
            self._mu = mu
            self._sigma = max(math.sqrt(var), self.sigma_min)
            self._dirty = False
        return self._mu, self._sigma

    def mean(self) -> float:
        return self.stats()[0]

    def phi(self, y_query: float) -> float:
        if len(self._buf) < self.n_min:
            return 0.0
        mu, sigma = self.stats()
        z = (y_query - mu) / sigma
        return phi_from_tail(Q(z))


# ----------------------------------------------------------------------------
# base class
# ----------------------------------------------------------------------------

class Detector:
    key: str = "base"
    strict: bool = False        # S iff level > threshold (True) or level >= threshold (False)

    def __init__(self, threshold: float):
        self.threshold = float(threshold)
        self.state = "T"
        self.level = 0.0
        self.t_last: Optional[int] = None
        self._last_extra: dict = {}

    # -- hooks -------------------------------------------------------------
    def _arrive(self, t: int, sig: Optional[str], prev_state: str) -> None:
        raise NotImplementedError

    def _level(self, t: int) -> tuple[float, dict]:
        raise NotImplementedError

    def _suspect(self, level: float, extra: dict) -> bool:
        return level > self.threshold if self.strict else level >= self.threshold

    # -- public --------------------------------------------------------------
    def on_arrival(self, t: int, sig: Optional[str]) -> Optional[dict]:
        prev_state = self.state
        self._arrive(int(t), sig, prev_state)
        return self.evaluate(int(t))

    def evaluate(self, t: int) -> Optional[dict]:
        """Recompute level and state at t; return a transition dict if the state changed."""
        level, extra = self._level(int(t))
        self.level = level
        new_state = "S" if self._suspect(level, extra) else "T"
        tr = None
        if new_state != self.state:
            tr = {"from": self.state, "to": new_state, "level": level, "threshold": self.threshold}
            tr.update(extra)
        self.state = new_state
        self._last_extra = extra
        return tr

    def query(self, t: int) -> tuple[float, dict]:
        """Level and extras at t (also updates the state, per §0)."""
        self.evaluate(int(t))
        return self.level, dict(self._last_extra)

    def on_scrape(self, t: int, ok: bool, metrics: dict) -> None:  # phi-oob only
        pass

    def on_probe(self, t: int, timeout: bool) -> None:  # iaso only
        pass


# ----------------------------------------------------------------------------
# §3 baselines
# ----------------------------------------------------------------------------

class Timeout(Detector):
    key = "timeout"

    def __init__(self, timeout_s: float = 5.0):
        super().__init__(timeout_s)

    def _arrive(self, t, sig, prev_state):
        self.t_last = t

    def _level(self, t):
        if self.t_last is None:
            return 0.0, {}
        return (t - self.t_last) / 1000.0, {}


class PhiCassandra(Detector):
    """org.apache.cassandra.gms.FailureDetector (4.1). No trust gate; MAX_INTERVAL rule instead."""
    key = "phi-cassandra"
    strict = True
    INITIAL_VALUE = 2000
    MAX_INTERVAL = 2000
    WINDOW = 1000

    def __init__(self, threshold: float = 8.0):
        super().__init__(threshold)
        self._win: deque = deque(maxlen=self.WINDOW)
        self._sum = 0          # running integer sum, exact (Cassandra keeps a long sum)
        self._n = 0

    def _append(self, interval: int) -> None:
        if len(self._win) == self._win.maxlen:
            self._sum -= self._win[0]
        self._win.append(interval)
        self._sum += interval

    def _arrive(self, t, sig, prev_state):
        interval = self.INITIAL_VALUE if self.t_last is None else t - self.t_last
        if interval <= self.MAX_INTERVAL:
            self._append(interval)
        self.t_last = t

    def mean(self) -> float:
        return self._sum / len(self._win)

    def _level(self, t):
        if self.t_last is None or not self._win:
            return 0.0, {}
        return ((t - self.t_last) / self.mean()) / LN10, {}


class PhiNormal(Detector):
    """akka.remote.PhiAccrualFailureDetector with Akka cluster defaults (logistic approximation)."""
    key = "phi-normal"
    SIGMA_MIN = 100.0
    ACCEPTABLE_PAUSE = 3000.0
    WINDOW = 1000

    def __init__(self, threshold: float = 8.0):
        super().__init__(threshold)
        # seeded with firstHeartbeatEstimate 1000 ms as mean +- sigma (1000/4): {750, 1250}; no n_min
        self.acc = NormalAccrual(self.WINDOW, self.SIGMA_MIN, n_min=0, seed=[750.0, 1250.0])

    def _arrive(self, t, sig, prev_state):
        if self.t_last is not None and prev_state == "T":
            self.acc.append(t - self.t_last)
        self.t_last = t

    @staticmethod
    def phi_logistic(t_diff: float, mu: float, sigma: float, acceptable_pause: float) -> float:
        mean_ms = mu + acceptable_pause
        y = (t_diff - mean_ms) / sigma
        try:
            e = math.exp(-y * (1.5976 + 0.070566 * y * y))
        except OverflowError:      # Java's Math.exp returns +Infinity here
            e = math.inf
        if t_diff > mean_ms:
            p = e / (1.0 + e)
            # Akka returns +Infinity when e underflows to 0; clamp at the common 50 cap
            return PHI_CAP if p <= 0.0 else min(PHI_CAP, -math.log10(p))
        return -math.log10(1.0 - 1.0 / (1.0 + e))

    def _level(self, t):
        if self.t_last is None:
            return 0.0, {}
        mu, sigma = self.acc.stats()
        return self.phi_logistic(float(t - self.t_last), mu, sigma, self.ACCEPTABLE_PAUSE), {}


class PhiOob(Detector):
    """phi-cassandra level OR out-of-band static metric threshold from oob.jsonl scrapes."""
    key = "phi-oob"
    strict = True
    MAX_SCRAPE_AGE_MS = 15000

    def __init__(self, threshold: float = 8.0, scale: float = 1.0):
        super().__init__(threshold)
        self.scale = float(scale)
        self.inner = PhiCassandra(threshold)
        self._scrape_t: Optional[int] = None
        self._scrape_ok = False
        self._scrape_metrics: dict = {}

    def _arrive(self, t, sig, prev_state):
        self.inner._arrive(t, sig, prev_state)
        self.t_last = self.inner.t_last

    def on_scrape(self, t, ok, metrics):
        self._scrape_t = int(t)
        self._scrape_ok = bool(ok)
        self._scrape_metrics = metrics or {}

    def oob_flag(self, t: int) -> bool:
        if self._scrape_t is None or not self._scrape_ok:
            return False
        if t - self._scrape_t >= self.MAX_SCRAPE_AGE_MS:
            return False
        m = self._scrape_metrics
        s = self.scale

        def ge(name, thr):
            v = m.get(name)
            return v is not None and float(v) >= thr * s

        return ge("cpu_psi", 50.0) or ge("mem_psi", 30.0) or ge("disk_lat", 100.0) or ge("net_rtx", 5.0)

    def _level(self, t):
        level, _ = self.inner._level(t)
        return level, {"oob_flag": self.oob_flag(t)}

    def _suspect(self, level, extra):
        return level > self.threshold or bool(extra.get("oob_flag"))


class Iaso(Detector):
    """IASO-style peer-timeout ratio over the last window_s seconds of ECHO probes to the target."""
    key = "iaso"
    MIN_PROBES = 5

    def __init__(self, ratio: float = 0.5, window_s: float = 10.0):
        super().__init__(ratio)
        self.window_ms = int(round(window_s * 1000))
        self._probes: deque = deque()   # (t, timeout)
        self._timeouts = 0

    def _arrive(self, t, sig, prev_state):
        self.t_last = t

    def on_probe(self, t, timeout):
        self._probes.append((int(t), bool(timeout)))
        if timeout:
            self._timeouts += 1

    def _level(self, t):
        lo = t - self.window_ms
        while self._probes and self._probes[0][0] <= lo:
            _, to = self._probes.popleft()
            if to:
                self._timeouts -= 1
        # probes in (t - window, t]; probes with t' > t have not happened yet
        n = 0
        k = 0
        for pt, to in reversed(self._probes):
            if pt > t:
                continue
            n += 1
            if to:
                k += 1
        if n < self.MIN_PROBES:
            return 0.0, {}
        return k / n, {}


# ----------------------------------------------------------------------------
# §4 SIG-phi
# ----------------------------------------------------------------------------

FUSIONS = ("max", "wsum", "fisher")
WSUM_WEIGHTS = {"time": 0.4, "cpu": 0.125, "mem": 0.125, "disk": 0.125, "net": 0.125, "stale": 0.1}
COMPONENT_ORDER = ("time", "cpu", "mem", "disk", "net", "stale")


class SigPhi(Detector):
    key = "sigphi"
    TIME_WINDOW = 1000
    TIME_SIGMA_MIN = 100.0
    AGE_MAX_MS = 10000
    ATTR_MARGIN = 1.0
    CONTRADICTION_PHI_TIME = 3.0
    CONTRADICTION_RES_MAX = 1.0

    def __init__(self, window: int = 200, fusion: str = "max", tau_s: float = 3.0,
                 gamma: float = 0.5, threshold: float = 8.0):
        super().__init__(threshold)
        if fusion not in FUSIONS:
            raise ValueError(f"unknown fusion {fusion!r}")
        self.window = int(window)
        self.fusion = fusion
        self.tau_s = float(tau_s)
        self.gamma = float(gamma)
        self.acc_time = NormalAccrual(self.TIME_WINDOW, self.TIME_SIGMA_MIN, seed=[750.0, 1250.0])
        self.acc_f = [NormalAccrual(self.window, sigcodec.SIGMA_MIN[i]) for i in range(9)]
        self.acc_stale = NormalAccrual(self.window, 0.1)
        self.sig: Optional[sigcodec.Signature] = None
        self.t_collect: list = [None] * 9
        self.phi_arr: list = [None] * 9
        self.t_collect_min: Optional[int] = None
        self._decode_cache: dict = {}

    # -- arrival (§4 steps 1-4, post-state gating) ---------------------------
    def on_arrival(self, t: int, sig: Optional[str]) -> Optional[dict]:
        """Evaluate with the new observation first; learn it only if still trusted afterwards."""
        t = int(t)
        pending = self._arrive(t, sig, self.state)
        tr = self.evaluate(t)
        if self.state == "T":
            self._learn(pending)
        return tr

    def _arrive(self, t, s, prev_state):
        interval = None
        if self.t_last is not None:
            interval = t - self.t_last
        self.t_last = t
        pending = {"interval": interval, "fields": [], "stale": None}
        if s is None:
            return pending
        sig = self._decode_cache.get(s)
        if sig is None:
            sig = sigcodec.decode(s)
            if sig is None:
                return pending
            if len(self._decode_cache) > 4096:
                self._decode_cache.clear()
            self._decode_cache[s] = sig
        t_collect = [None] * 9
        phi_arr = [None] * 9
        tmin = None
        for i in range(9):
            if not sig.present(i):
                continue
            y = sig.y[i]
            tc = sig.t_collect(i)
            phi_arr[i] = self.acc_f[i].phi(y)
            t_collect[i] = tc
            if (t - tc) <= self.AGE_MAX_MS:
                pending["fields"].append((i, y))
            if tmin is None or tc < tmin:
                tmin = tc
        if tmin is None:
            tmin = sig.ts_ms
        age_arr = t - tmin
        if age_arr < 0:
            age_arr = 0
        pending["stale"] = math.log(1.0 + age_arr)
        self.sig = sig
        self.t_collect = t_collect
        self.phi_arr = phi_arr
        self.t_collect_min = tmin
        return pending

    def _learn(self, pending: dict) -> None:
        if pending["interval"] is not None:
            self.acc_time.append(pending["interval"])
        for i, y in pending["fields"]:
            self.acc_f[i].append(y)
        if pending["stale"] is not None:
            self.acc_stale.append(pending["stale"])

    # -- query (§4) --------------------------------------------------------
    def components(self, t: int) -> dict:
        comp: dict = {}
        comp["time"] = self.acc_time.phi(float(t - self.t_last)) if self.t_last is not None else 0.0
        if self.sig is not None:
            k = 1000.0 * self.tau_s
            res_phi = {}
            for r in sigcodec.RESOURCES:
                best = None
                for i in sigcodec.GROUPS[r]:
                    tc = self.t_collect[i]
                    if tc is None:
                        continue
                    age = t - tc
                    if age > self.AGE_MAX_MS:
                        continue
                    if age < 0:
                        age = 0
                    w = math.exp(-age / k)
                    phi_f = w * self.phi_arr[i]
                    if best is None or phi_f > best:
                        best = phi_f
                if best is not None:
                    res_phi[r] = best
            for r in sigcodec.RESOURCES:
                if r in res_phi:
                    comp[r] = res_phi[r]
            age_s = t - self.t_collect_min
            if age_s < 0:
                age_s = 0
            comp["stale"] = self.acc_stale.phi(math.log(1.0 + age_s))
        return comp

    @staticmethod
    def fuse(comp: dict, fusion: str) -> float:
        if fusion == "max":
            return max(comp.values())
        if fusion == "wsum":
            num = 0.0
            den = 0.0
            for name in COMPONENT_ORDER:
                if name in comp:
                    w = WSUM_WEIGHTS[name]
                    num += w * comp[name]
                    den += w
            return num / den
        if fusion == "fisher":
            k = 0
            x = 0.0
            for name in COMPONENT_ORDER:
                if name in comp:
                    k += 1
                    x += math.log(max(math.pow(10.0, -comp[name]), P_FLOOR))
            x = -2.0 * x
            half = x / 2.0
            term = 1.0
            ssum = 1.0
            for j in range(1, k):
                term = term * half / j
                ssum += term
            q = math.exp(-half) * ssum
            return phi_from_tail(q)
        raise ValueError(fusion)

    @staticmethod
    def attribute(comp: dict, suspect: bool, margin: float = ATTR_MARGIN) -> str:
        r1 = None
        v1 = None
        v2 = -math.inf
        for r in sigcodec.RESOURCES:
            if r not in comp:
                continue
            v = comp[r]
            if v1 is None or v > v1:
                if v1 is not None:
                    v2 = v1
                r1, v1 = r, v
            elif v > v2:
                v2 = v
        if r1 is None or not suspect:
            return "unattributed"
        return r1 if (v1 - v2) >= margin else "unattributed"

    def _finish(self, t, comp: dict, extra_more: Optional[dict] = None):
        """Fusion, contradiction rule, cap, state and attribution on a component dict (§4)."""
        phi = self.fuse(comp, self.fusion)
        phi_time = comp["time"]
        res = [comp[r] for r in sigcodec.RESOURCES if r in comp]
        if phi_time >= self.CONTRADICTION_PHI_TIME and res and all(v < self.CONTRADICTION_RES_MAX for v in res):
            phi = phi + self.gamma * phi_time
        phi = min(phi, PHI_CAP)
        suspect = phi >= self.threshold
        extra = {
            "components": {k: round(v, 3) for k, v in comp.items()},
            "attribution": self.attribute(comp, suspect),
            "sig_age_ms": (t - self.sig.ts_ms) if self.sig is not None else None,
        }
        if extra_more:
            extra.update(extra_more)
        return phi, extra

    def _level(self, t):
        return self._finish(t, self.components(t))


# ----------------------------------------------------------------------------
# §4.5 SIG-phi, peer-relative variant
# ----------------------------------------------------------------------------

def median(values: list) -> float:
    """Middle value for odd n, mean of the two middle values for even n (sorted ascending)."""
    v = sorted(values)
    n = len(v)
    if n % 2 == 1:
        return v[n // 2]
    return (v[n // 2 - 1] + v[n // 2]) / 2.0


class PeerRegistry:
    """Per-monitor store of every target's last *base* resource components (ALGORITHM §4.5)."""

    def __init__(self):
        self._entries: dict = {}   # target -> (t, {resource: phi})

    def put(self, target: str, t: int, res: dict) -> None:
        self._entries[target] = (int(t), dict(res))

    def peers(self, target: str, t: int, max_age_ms: int) -> dict:
        """resource -> list of peer values (present, fresh) excluding `target`."""
        out: dict = {r: [] for r in sigcodec.RESOURCES}
        for q, (tq, res) in self._entries.items():
            if q == target or t - tq > max_age_ms:
                continue
            for r, v in res.items():
                out[r].append(v)
        return out


class SigPhiRel(SigPhi):
    """SIG-phi with the peer median of each resource component subtracted (ALGORITHM §4.5)."""
    key = "sigphi-rel"
    PEER_MAX_AGE_MS = 5000

    def __init__(self, window: int = 200, fusion: str = "max", tau_s: float = 3.0, gamma: float = 0.5,
                 threshold: float = 8.0, min_peers: int = 3, registry: Optional[PeerRegistry] = None,
                 target: Optional[str] = None):
        super().__init__(window, fusion, tau_s, gamma, threshold)
        self.min_peers = int(min_peers)
        self.registry = registry if registry is not None else PeerRegistry()
        self.target = target if target is not None else ""

    def _level(self, t):
        base = self.components(t)
        res_base = {r: base[r] for r in sigcodec.RESOURCES if r in base}
        peers = self.registry.peers(self.target, t, self.PEER_MAX_AGE_MS)
        comp = dict(base)
        peer_median: dict = {}
        for r, v in res_base.items():
            vals = peers[r]
            if len(vals) >= self.min_peers:
                m = median(vals)
                peer_median[r] = round(m, 3)
                comp[r] = max(0.0, v - m)
        self.registry.put(self.target, t, res_base)
        return self._finish(t, comp, {"peer_median": peer_median})


# ----------------------------------------------------------------------------
# factory
# ----------------------------------------------------------------------------

DETECTOR_KEYS = ("timeout", "phi-cassandra", "phi-normal", "phi-oob", "iaso", "sigphi", "sigphi-rel")

DEFAULT_PARAMS = {
    "sigphi": {"window": 200, "fusion": "max", "tau_s": 3.0, "gamma": 0.5, "threshold": 8.0},
    "sigphi-rel": {"window": 200, "fusion": "max", "tau_s": 3.0, "gamma": 0.5, "threshold": 8.0, "min_peers": 3},
    "phi-cassandra": {"threshold": 8.0},
    "phi-normal": {"threshold": 8.0},
    "timeout": {"timeout_s": 5.0},
    "phi-oob": {"threshold": 8.0, "scale": 1.0},
    "iaso": {"ratio": 0.5, "deadline_ms": 100, "window_s": 10},
}


def make_detector(key: str, params: Optional[dict] = None, registry: Optional[PeerRegistry] = None,
                  target: Optional[str] = None) -> Detector:
    """`registry` (one per monitor) and `target` are needed only by sigphi-rel; the replayer passes both."""
    p = dict(DEFAULT_PARAMS[key])
    p.update(params or {})
    if key == "timeout":
        return Timeout(p["timeout_s"])
    if key == "phi-cassandra":
        return PhiCassandra(p["threshold"])
    if key == "phi-normal":
        return PhiNormal(p["threshold"])
    if key == "phi-oob":
        return PhiOob(p["threshold"], p["scale"])
    if key == "iaso":
        return Iaso(p["ratio"], p["window_s"])
    if key == "sigphi":
        return SigPhi(int(p["window"]), p["fusion"], p["tau_s"], p["gamma"], p["threshold"])
    if key == "sigphi-rel":
        return SigPhiRel(int(p["window"]), p["fusion"], p["tau_s"], p["gamma"], p["threshold"],
                         int(p["min_peers"]), registry, target)
    raise KeyError(key)
