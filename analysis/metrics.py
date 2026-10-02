"""Chen-Toueg style metrics (PROTOCOL.md §6) from events + ground truth.

Time accounting conventions (as implemented):
* ground_truth.jsonl is append-only; per episode_id the last `ok` line wins, else the last line.
* A fault episode is any `ok` line with fault in {cpu, mem, disk, net, crash} and non-null
  t_start/t_end. Fail-slow = {cpu, mem, disk, net}. Spike controls are `spike` (cluster-wide,
  target null) and `spike-single` (PROTOCOL §11 A1: one coordinator = the episode's target,
  healthy, no fault); both are treated identically as healthy time with mistakes counted.
* Every instant is classified per (target) into one of
    BASELINE(0)      healthy, nothing going on
    SPIKE(1)         healthy, inside a cluster-wide load-spike window [t_start, t_end)
    OTHER(2)         healthy, inside another target's fault window [t_start, t_end)
    SPIKE_SINGLE(5)  healthy, inside a spike-single window [t_start, t_end), every target
    CRASH(3)         not healthy: 30 s after a crash restart, for every target [t_end, t_end + 30 s)
    OWN(4)           not healthy: the target's own fault window plus 30 s grace [t_start, t_end + 30 s)
  when windows overlap the code later in CAT_PRIORITY wins (non-healthy beats healthy).
  Healthy = codes 0, 1, 2, 5.
* Detection time: first T->S transition with t_start < t <= t_start + fault_s*1000 at the
  monitor; otherwise right-censored at fault_s. Episode-level T_D = median over monitors
  (censored values enter at fault_s; the episode is flagged censored if > 50 % of its
  monitors are), first-monitor T_D = min.
* Healthy time is measured from the 1 Hz sample lines: one sample = one second.
  lambda_M = mistakes / healthy monitor-hours, mistakes = T->S transitions at healthy instants.
* T_M = mean duration of mistaken S periods (ended by the next S->T; open periods end at
  the last sample of that (monitor, target, detector)); T_MR = mean gap between consecutive
  mistakes of the same (monitor, target, detector).
* P_A = fraction of healthy samples with suspect == false.
* Attribution: per (episode, monitor) at the first T->S in the fault window and at the
  max-level line within the window; episode-level attribution = plurality vote over the
  detecting monitors (tie -> "unattributed"). Computed for each SIG-φ configuration
  (SIG_CONFIGS: sigphi, sigphi-rel) separately.
"""
from __future__ import annotations

import json
import math
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import detectors as det  # noqa: E402
from replay import read_jsonl, EVENT_COLUMNS, _cols_to_df  # noqa: E402

FAIL_SLOW = ("cpu", "mem", "disk", "net")
RESOURCES = FAIL_SLOW
SEVERITIES = ("low", "med", "high")
SPIKE_KINDS = ("spike", "spike-single")
SIG_CONFIGS = ("sigphi", "sigphi-rel")      # the two SIG-φ configurations (PROTOCOL §11 A1)
GRACE_MS = 30000
CAT_NAMES = {0: "baseline", 1: "spike", 2: "other_fault", 3: "crash_grace", 4: "own_fault", 5: "spike_single"}
SPIKE_KIND_CODE = {"spike": 1, "spike-single": 5}
CAT_PRIORITY = (0, 1, 5, 2, 3, 4)           # later wins on overlap; spike_single sits with spike, non-healthy last
HEALTHY_CODES = (0, 1, 5, 2)                # table order: baseline, spike, spike_single, other_fault
MAJORITY_MONITOR = "controller"


# ----------------------------------------------------------------------------
# loading
# ----------------------------------------------------------------------------

def load_manifest(campaign_dir) -> dict:
    with open(Path(campaign_dir) / "manifest.json", encoding="utf-8") as f:
        return json.load(f)


def dedupe_ground_truth(lines: list) -> list:
    """Per episode_id: the last `ok` line wins, else the last line. Sorted by episode_id."""
    best: dict = {}
    for r in lines:
        eid = int(r["episode_id"])
        prev = best.get(eid)
        if prev is None or r.get("status") == "ok" or prev.get("status") != "ok":
            best[eid] = r
    return [best[k] for k in sorted(best)]


def load_ground_truth(campaign_dir) -> list:
    return dedupe_ground_truth(list(read_jsonl(Path(campaign_dir) / "ground_truth.jsonl")))


def campaign_validity(manifest: dict, gt: list) -> dict:
    n_planned = len(manifest.get("episodes", [])) or len(gt)
    n_ok = sum(1 for g in gt if g.get("status") == "ok")
    frac = n_ok / n_planned if n_planned else 0.0
    return {"planned": n_planned, "ok": n_ok, "fraction_ok": frac, "valid": frac >= 0.9}


def fault_episodes(gt: list) -> list:
    return [g for g in gt if g.get("status") == "ok" and g.get("fault") in FAIL_SLOW + ("crash",)
            and g.get("t_start") is not None and g.get("t_end") is not None]


def spike_episodes(gt: list, kinds: tuple = SPIKE_KINDS) -> list:
    """Both spike kinds by default (`spike` and `spike-single`); pass kinds=("spike",) etc. to filter."""
    return [g for g in gt if g.get("status") == "ok" and g.get("fault") in kinds
            and g.get("t_start") is not None and g.get("t_end") is not None]


def spike_coordinator(g: dict):
    """The coordinator of a spike-single episode (its healthy target); None for a cluster-wide spike."""
    return g.get("target") if g.get("fault") == "spike-single" else None


# ----------------------------------------------------------------------------
# time classification
# ----------------------------------------------------------------------------

class Windows:
    """Interval table derived from ground truth (see module docstring)."""

    def __init__(self, gt: list):
        self.intervals: list = []   # (a, b, target_or_None, code)
        for g in fault_episodes(gt):
            a, b, tgt = int(g["t_start"]), int(g["t_end"]), g["target"]
            self.intervals.append((a, b + GRACE_MS, tgt, 4))
            self.intervals.append((a, b, "!" + tgt, 2))   # every target except this one
            if g["fault"] == "crash":
                self.intervals.append((b, b + GRACE_MS, None, 3))
        for g in spike_episodes(gt):
            self.intervals.append((int(g["t_start"]), int(g["t_end"]), None, SPIKE_KIND_CODE[g["fault"]]))
        rank = {c: i for i, c in enumerate(CAT_PRIORITY)}
        self.intervals.sort(key=lambda x: rank[x[3]])

    def classify(self, t, target) -> np.ndarray:
        """Vectorised: t (int array), target (array of str) -> int8 codes."""
        t = np.asarray(t, dtype=np.int64)
        target = np.asarray(target).astype(str)
        n = t.shape[0]
        codes = np.zeros(n, dtype=np.int8)
        if n == 0:
            return codes
        order = np.argsort(t, kind="stable")
        ts = t[order]
        tg = target[order]
        cs = codes[order]
        for a, b, tgt, code in self.intervals:
            lo = int(np.searchsorted(ts, a, side="left"))
            hi = int(np.searchsorted(ts, b, side="left"))
            if hi <= lo:
                continue
            if tgt is None:
                mask = np.ones(hi - lo, dtype=bool)
            elif tgt.startswith("!"):
                mask = tg[lo:hi] != tgt[1:]
            else:
                mask = tg[lo:hi] == tgt
            seg = cs[lo:hi]
            seg[mask] = code          # intervals are applied in CAT_PRIORITY order: later wins
            cs[lo:hi] = seg
        codes[order] = cs
        return codes

    def classify_scalar(self, t: int, target: str) -> int:
        return int(self.classify(np.array([t]), np.array([target]))[0])


# ----------------------------------------------------------------------------
# detection time
# ----------------------------------------------------------------------------

def _transitions(events: pd.DataFrame, to: str = "S") -> pd.DataFrame:
    tr = events[(events["kind"] == "transition") & (events["to"] == to)]
    return tr


def detection_times(events: pd.DataFrame, gt: list, fault_s: float, campaign_id: str = "",
                    monitors: Optional[list] = None, detectors: Optional[list] = None) -> pd.DataFrame:
    """One row per (episode, monitor, detector): T_D in seconds, censored flag.
    By default the (detector, monitor) pairs are those present in `events`; pass `monitors`
    (and optionally `detectors`) when `events` holds transitions only, so that monitors
    without any transition are still counted as censored."""
    tr = _transitions(events, "S")
    if monitors is None:
        det_mon = events[["detector", "monitor"]].drop_duplicates()
        det_mon = [(str(d), str(m)) for d, m in det_mon.itertuples(index=False)]
    else:
        dets = detectors or sorted(set(events["detector"].astype(str)))
        det_mon = [(str(d), str(m)) for d in dets for m in monitors]
    rows = []
    win_ms = int(round(fault_s * 1000))
    for g in fault_episodes(gt):
        tgt = g["target"]
        t0 = int(g["t_start"])
        sub = tr[(tr["target"] == tgt) & (tr["t"] > t0) & (tr["t"] <= t0 + win_ms)]
        first = sub.groupby(["monitor", "detector"], observed=True)["t"].min()
        first = {(str(m), str(d)): int(v) for (m, d), v in first.items()}
        for d, m in det_mon:
            if m == tgt:
                continue
            tdet = first.get((m, d))
            if tdet is None:
                rows.append((campaign_id, g["episode_id"], g["fault"], g["severity"], tgt, m, d, float(fault_s), True, None))
            else:
                rows.append((campaign_id, g["episode_id"], g["fault"], g["severity"], tgt, m, d,
                             (tdet - t0) / 1000.0, False, tdet))
    return pd.DataFrame(rows, columns=["campaign", "episode_id", "fault", "severity", "target", "monitor",
                                       "detector", "T_D", "censored", "t_detect"])


def episode_detection_times(td: pd.DataFrame) -> pd.DataFrame:
    """Median-over-monitors and first-monitor T_D per (campaign, episode, detector)."""
    if td.empty:
        return pd.DataFrame(columns=["campaign", "episode_id", "fault", "severity", "target", "detector",
                                     "T_D_median", "censored", "T_D_first", "first_censored", "n_monitors", "n_censored"])
    rows = []
    for (c, e, d), g in td.groupby(["campaign", "episode_id", "detector"], observed=True, sort=True):
        vals = g["T_D"].to_numpy(dtype=float)
        cen = g["censored"].to_numpy(dtype=bool)
        med = float(np.median(vals))
        rows.append((c, e, g["fault"].iloc[0], g["severity"].iloc[0], g["target"].iloc[0], d,
                     med, bool(cen.mean() > 0.5), float(vals.min()), bool(cen.all()), int(len(vals)), int(cen.sum())))
    return pd.DataFrame(rows, columns=["campaign", "episode_id", "fault", "severity", "target", "detector",
                                       "T_D_median", "censored", "T_D_first", "first_censored", "n_monitors", "n_censored"])


# ----------------------------------------------------------------------------
# mistakes, healthy time, P_A
# ----------------------------------------------------------------------------

def classify_events(events: pd.DataFrame, windows: Windows) -> np.ndarray:
    return windows.classify(events["t"].to_numpy(), events["target"].astype(str).to_numpy())


def healthy_seconds(samples: pd.DataFrame, windows: Windows, by: tuple = ("detector",)) -> pd.DataFrame:
    """Seconds of healthy time per category from 1 Hz sample lines (one sample = 1 s)."""
    s = samples[samples["kind"] == "sample"]
    if s.empty:
        return pd.DataFrame(columns=list(by) + ["category", "seconds"])
    codes = classify_events(s, windows)
    df = pd.DataFrame({b: s[b].astype(str).to_numpy() for b in by})
    df["category"] = [CAT_NAMES[int(c)] for c in codes]
    out = df.groupby(list(by) + ["category"], observed=True).size().rename("seconds").reset_index()
    return out


def mistakes(events: pd.DataFrame, windows: Windows, campaign_id: str = "") -> dict:
    """Mistake counts, healthy hours, lambda_M, T_M, T_MR per detector and category."""
    tr = events[events["kind"] == "transition"].copy()
    tr["code"] = classify_events(tr, windows) if len(tr) else np.zeros(0, dtype=np.int8)
    ts = tr[tr["to"] == "S"]
    healthy_ts = ts[ts["code"].isin(HEALTHY_CODES)]
    # per-detector, per-category mistake counts
    cnt = healthy_ts.groupby([healthy_ts["detector"].astype(str), healthy_ts["code"]], observed=True).size()
    hs = healthy_seconds(events, windows)
    detectors_all = sorted(set(events["detector"].astype(str)))
    rows = []
    for d in detectors_all:
        sec = {r.category: int(r.seconds) for r in hs[hs["detector"] == d].itertuples()}
        for code in HEALTHY_CODES:
            name = CAT_NAMES[code]
            m = int(cnt.get((d, code), 0))
            hours = sec.get(name, 0) / 3600.0
            rows.append((campaign_id, d, name, m, hours, (m / hours) if hours > 0 else float("nan")))
        m_all = sum(int(cnt.get((d, c), 0)) for c in HEALTHY_CODES)
        h_all = sum(sec.get(CAT_NAMES[c], 0) for c in HEALTHY_CODES) / 3600.0
        rows.append((campaign_id, d, "all_healthy", m_all, h_all, (m_all / h_all) if h_all > 0 else float("nan")))
    table = pd.DataFrame(rows, columns=["campaign", "detector", "category", "mistakes", "healthy_hours", "lambda_M"])
    # T_M and T_MR
    tm_rows = []
    trs = tr.sort_values(["monitor", "target", "detector", "t"], kind="stable")
    last_sample = events[events["kind"] == "sample"].groupby(["monitor", "target", "detector"], observed=True)["t"].max()
    for (m, tg, d), g in trs.groupby(["monitor", "target", "detector"], observed=True):
        tt = g["t"].to_numpy(); to = g["to"].astype(str).to_numpy(); code = g["code"].to_numpy()
        end_t = int(last_sample.get((m, tg, d), tt[-1])) if len(tt) else None
        prev_mistake_t = None
        for i in range(len(tt)):
            if to[i] != "S" or code[i] not in HEALTHY_CODES:
                continue
            t_end = None
            for j in range(i + 1, len(tt)):
                if to[j] == "T":
                    t_end = int(tt[j]); break
            dur = ((t_end if t_end is not None else end_t) - int(tt[i])) / 1000.0
            gap = (int(tt[i]) - prev_mistake_t) / 1000.0 if prev_mistake_t is not None else float("nan")
            tm_rows.append((campaign_id, str(d), str(m), str(tg), int(tt[i]), dur, t_end is None, gap))
            prev_mistake_t = int(tt[i])
    tm = pd.DataFrame(tm_rows, columns=["campaign", "detector", "monitor", "target", "t", "T_M", "open", "T_MR"])
    summary = []
    for d in detectors_all:
        g = tm[tm["detector"] == d]
        summary.append((campaign_id, d, int(len(g)), float(g["T_M"].mean()) if len(g) else float("nan"),
                        float(g["T_MR"].dropna().mean()) if g["T_MR"].notna().any() else float("nan")))
    return {"table": table, "mistake_list": tm,
            "durations": pd.DataFrame(summary, columns=["campaign", "detector", "n_mistakes", "T_M", "T_MR"])}


def query_accuracy(events: pd.DataFrame, windows: Windows, campaign_id: str = "") -> pd.DataFrame:
    """P_A per detector and healthy category (+ all_healthy) from samples."""
    s = events[events["kind"] == "sample"]
    if s.empty:
        return pd.DataFrame(columns=["campaign", "detector", "category", "n_samples", "n_trust", "P_A"])
    codes = classify_events(s, windows)
    df = pd.DataFrame({"detector": s["detector"].astype(str).to_numpy(), "code": codes,
                       "trust": ~s["suspect"].to_numpy(dtype=bool)})
    df = df[df["code"].isin(HEALTHY_CODES)]
    rows = []
    for d, g in df.groupby("detector"):
        for code in HEALTHY_CODES:
            gg = g[g["code"] == code]
            rows.append((campaign_id, d, CAT_NAMES[code], int(len(gg)), int(gg["trust"].sum()),
                         float(gg["trust"].mean()) if len(gg) else float("nan")))
        rows.append((campaign_id, d, "all_healthy", int(len(g)), int(g["trust"].sum()),
                     float(g["trust"].mean()) if len(g) else float("nan")))
    return pd.DataFrame(rows, columns=["campaign", "detector", "category", "n_samples", "n_trust", "P_A"])


SPIKE_COLUMNS = ["campaign", "episode_id", "spike_kind", "coordinator", "detector", "mistakes", "n_pairs",
                 "pair_seconds", "mistakes_per_monitor_hour", "mistakes_coord", "mistakes_other",
                 "pair_seconds_coord", "pair_seconds_other"]


def spike_mistakes(events: pd.DataFrame, gt: list, campaign_id: str = "") -> pd.DataFrame:
    """H3 observations: per spike episode (both kinds) and detector, mistakes summed over
    monitor-target pairs inside the spike window, with the pair-seconds observed (from samples)
    so that the count converts to mistakes per monitor-hour. `spike_kind` is "spike" or
    "spike-single"; for spike-single, `coordinator` is the episode's target and the mistakes /
    pair-seconds are split into those on the coordinator (target == coordinator) and on the
    other nodes (PROTOCOL §11 A1, change 3). For cluster-wide spikes the split columns are NaN."""
    tr = _transitions(events, "S")
    s = events[events["kind"] == "sample"]
    rows = []
    for g in spike_episodes(gt):
        a, b = int(g["t_start"]), int(g["t_end"])
        kind = str(g["fault"])
        coord = spike_coordinator(g)
        sub = tr[(tr["t"] >= a) & (tr["t"] < b)]
        ssub = s[(s["t"] >= a) & (s["t"] < b)]
        for d in sorted(set(events["detector"].astype(str))):
            sd = sub[sub["detector"] == d]
            ss = ssub[ssub["detector"] == d]
            m = int(len(sd))
            sec = int(len(ss))
            n_pairs = int(ss[["monitor", "target"]].drop_duplicates().shape[0])
            hours = sec / 3600.0
            if coord is not None:
                on_c = (sd["target"].astype(str) == coord).to_numpy()
                s_on_c = (ss["target"].astype(str) == coord).to_numpy()
                m_c, m_o = int(on_c.sum()), int((~on_c).sum())
                sec_c, sec_o = int(s_on_c.sum()), int((~s_on_c).sum())
            else:
                m_c = m_o = sec_c = sec_o = float("nan")
            rows.append((campaign_id, g["episode_id"], kind, coord, d, m, n_pairs, sec,
                         (m / hours) if hours > 0 else float("nan"), m_c, m_o, sec_c, sec_o))
    return pd.DataFrame(rows, columns=SPIKE_COLUMNS)


# ----------------------------------------------------------------------------
# attribution (sigphi)
# ----------------------------------------------------------------------------

def attribution(events: pd.DataFrame, gt: list, fault_s: float, campaign_id: str = "",
                detector: str = "sigphi") -> dict:
    """H4 tables for one SIG-φ configuration (`detector` in SIG_CONFIGS)."""
    ev = events[events["detector"] == detector]
    tr = ev[(ev["kind"] == "transition") & (ev["to"] == "S")]
    win_ms = int(round(fault_s * 1000))
    pair_rows = []
    for g in fault_episodes(gt):
        if g["fault"] not in FAIL_SLOW:
            continue
        tgt, t0 = g["target"], int(g["t_start"])
        w = ev[(ev["target"] == tgt) & (ev["t"] > t0) & (ev["t"] <= t0 + win_ms)]
        wtr = tr[(tr["target"] == tgt) & (tr["t"] > t0) & (tr["t"] <= t0 + win_ms)]
        for m in sorted(set(ev["monitor"].astype(str))):
            if m == tgt:
                continue
            f = wtr[wtr["monitor"] == m].sort_values("t", kind="stable")
            detected = len(f) > 0
            a_first = str(f["attribution"].iloc[0]) if detected else None
            wm = w[w["monitor"] == m]
            if len(wm):
                i = int(np.argmax(wm["level"].to_numpy()))
                a_max = str(wm["attribution"].iloc[i]); lvl_max = float(wm["level"].iloc[i])
            else:
                a_max, lvl_max = None, float("nan")
            pair_rows.append((campaign_id, g["episode_id"], g["fault"], g["severity"], tgt, m, detected,
                              a_first, a_first == g["fault"] if detected else None,
                              a_max, a_max == g["fault"] if detected else None, lvl_max))
    pairs = pd.DataFrame(pair_rows, columns=["campaign", "episode_id", "fault", "severity", "target", "monitor",
                                             "detected", "attr_first", "correct_first", "attr_max", "correct_max", "level_max"])
    ep_rows = []
    if len(pairs):
        for (c, e), g in pairs.groupby(["campaign", "episode_id"], sort=True):
            gd = g[g["detected"]]
            fault = g["fault"].iloc[0]
            if len(gd) == 0:
                ep_rows.append((c, e, fault, g["severity"].iloc[0], False, "undetected", None, "undetected", None))
                continue
            vf = _plurality(gd["attr_first"].tolist())
            vm = _plurality(gd["attr_max"].tolist())
            ep_rows.append((c, e, fault, g["severity"].iloc[0], True, vf, vf == fault, vm, vm == fault))
    episodes = pd.DataFrame(ep_rows, columns=["campaign", "episode_id", "fault", "severity", "detected",
                                              "attr_first", "correct_first", "attr_max", "correct_max"])
    labels = list(FAIL_SLOW) + ["unattributed"]
    cm = pd.DataFrame(0, index=list(FAIL_SLOW), columns=labels, dtype=int)
    for r in pairs[pairs["detected"]].itertuples():
        col = r.attr_first if r.attr_first in labels else "unattributed"
        cm.loc[r.fault, col] += 1
    cm_ep = pd.DataFrame(0, index=list(FAIL_SLOW), columns=labels, dtype=int)
    for r in episodes[episodes["detected"]].itertuples():
        col = r.attr_first if r.attr_first in labels else "unattributed"
        cm_ep.loc[r.fault, col] += 1
    return {"pairs": pairs, "episodes": episodes, "confusion_pairs": cm, "confusion_episodes": cm_ep}


def _plurality(items: list) -> str:
    c = Counter(items)
    if not c:
        return "unattributed"
    best = c.most_common()
    if len(best) > 1 and best[0][1] == best[1][1]:
        return "unattributed"
    return best[0][0]


# ----------------------------------------------------------------------------
# iaso-majority (cluster-level culprit rule from all echo logs)
# ----------------------------------------------------------------------------

def iaso_majority_events(campaign_dir, ratio: float = 0.5, window_s: float = 10.0,
                         deadline_ms: Optional[float] = None, emit_samples: bool = True,
                         monitor_name: str = MAJORITY_MONITOR) -> pd.DataFrame:
    """A target is S at t if more than half of the other nodes' local iaso states are S.
    Evaluated at 1 Hz ticks over the span of all echo logs; the `level` is the fraction
    of peers voting S and `peer_votes` their number (recorded in `components`)."""
    from replay import load_echo
    campaign_dir = Path(campaign_dir)
    nodes_dir = campaign_dir / "nodes"
    probes: dict = defaultdict(list)      # (src, dst) -> [(t, timeout)]
    t_min, t_max = None, None
    for mdir in sorted(p for p in nodes_dir.iterdir() if p.is_dir()) if nodes_dir.is_dir() else []:
        ep = mdir / "echo.jsonl"
        if not ep.is_file():
            continue
        for t, _, dst, to in load_echo(ep, mdir.name, deadline_ms):
            probes[(mdir.name, dst)].append((t, to))
            t_min = t if t_min is None else min(t_min, t)
            t_max = t if t_max is None else max(t_max, t)
    cols = {c: [] for c in EVENT_COLUMNS}
    if t_min is None:
        return _cols_to_df(cols)
    targets = sorted({dst for (_, dst) in probes})
    dets = {(src, dst): det.Iaso(ratio, window_s) for (src, dst) in probes}
    idx = {k: 0 for k in probes}
    state = {tg: "T" for tg in targets}
    tick = int(math.ceil(t_min / 1000)) * 1000
    while tick <= t_max:
        for key, lst in probes.items():
            i = idx[key]
            d = dets[key]
            while i < len(lst) and lst[i][0] <= tick:
                d.on_probe(lst[i][0], lst[i][1]); i += 1
            idx[key] = i
            d.evaluate(tick)
        for tg in targets:
            peers = [dets[(s, dd)] for (s, dd) in dets if dd == tg]
            n = len(peers)
            votes = sum(1 for p in peers if p.state == "S")
            level = votes / n if n else 0.0
            new = "S" if votes > n / 2.0 else "T"
            if new != state[tg]:
                _append_row(cols, "transition", tick, monitor_name, tg, "iaso-majority", state[tg], new, level, 0.5, votes)
                state[tg] = new
            if emit_samples:
                _append_row(cols, "sample", tick, monitor_name, tg, "iaso-majority", None, None, level, None, votes, new == "S")
        tick += 1000
    return _cols_to_df(cols)


def _append_row(cols, kind, t, monitor, target, detector, frm, to, level, threshold, votes, suspect=None):
    cols["kind"].append(kind); cols["t"].append(t); cols["monitor"].append(monitor); cols["target"].append(target)
    cols["detector"].append(detector); cols["from"].append(frm); cols["to"].append(to); cols["level"].append(level)
    cols["threshold"].append(threshold); cols["suspect"].append(suspect if suspect is not None else (to == "S"))
    cols["attribution"].append(None); cols["sig_age_ms"].append(None); cols["oob_flag"].append(None)
    cols["components"].append({"peer_votes": votes})


# ----------------------------------------------------------------------------
# overhead (H2)
# ----------------------------------------------------------------------------

def overhead_records(campaign_dir) -> dict:
    """Raw overhead.jsonl records of one campaign, grouped by kind."""
    path = Path(campaign_dir) / "overhead.jsonl"
    rec = {"ratios": [], "bytes": [], "cpu_pct": [], "mc": [], "p7": []}
    if not path.is_file():
        return rec
    for r in read_jsonl(path):
        k = r.get("kind")
        if k == "sig_bytes":
            b = r.get("bytes"); g = r.get("gossip_state_bytes")
            if b is not None:
                rec["bytes"].append(float(b))
            if b is not None and g:
                rec["ratios"].append(float(b) / float(g))
        elif k == "sender_cpu":
            v = r.get("collector_cpu_us_per_s")
            if v is not None:
                rec["cpu_pct"].append(float(v) / 1e6 * 100.0)
        elif k == "monitor_compute":
            rec["mc"].append((r.get("detector"), r.get("interpret_ns_p50"), r.get("interpret_ns_p99")))
        elif k == "port7000":
            w = float(r.get("window_s") or 60)
            rec["p7"].append((bool(r.get("signature_enabled")),
                              (float(r.get("bytes_in") or 0) + float(r.get("bytes_out") or 0)) / w))
    return rec


def overhead_summary(campaign_dirs) -> dict:
    """H2 summary pooled over one or several campaign directories."""
    if isinstance(campaign_dirs, (str, Path)):
        campaign_dirs = [campaign_dirs]
    out = {"sig_bytes_ratio_p95": float("nan"), "sig_bytes_ratio_median": float("nan"), "sig_bytes_median": float("nan"),
           "sender_cpu_pct_median": float("nan"), "sender_cpu_pct_p95": float("nan"), "sender_cpu_pct_mean": float("nan"),
           "monitor_compute": pd.DataFrame(columns=["detector", "p50_ns", "p99_ns", "n"]),
           "port7000_on_bytes_per_s": float("nan"), "port7000_off_bytes_per_s": float("nan"),
           "port7000_extra_pct": float("nan"), "port7000_n_on": 0, "port7000_n_off": 0,
           "n_sig_bytes": 0, "n_sender_cpu": 0}
    ratios, bytes_, cpu, mc, p7 = [], [], [], [], []
    for d in campaign_dirs:
        rec = overhead_records(d)
        ratios += rec["ratios"]; bytes_ += rec["bytes"]; cpu += rec["cpu_pct"]; mc += rec["mc"]; p7 += rec["p7"]
    out["n_sig_bytes"], out["n_sender_cpu"] = len(ratios), len(cpu)
    if ratios:
        out["sig_bytes_ratio_p95"] = float(np.percentile(ratios, 95))
        out["sig_bytes_ratio_median"] = float(np.median(ratios))
    if bytes_:
        out["sig_bytes_median"] = float(np.median(bytes_))
    if cpu:
        out["sender_cpu_pct_median"] = float(np.median(cpu))
        out["sender_cpu_pct_p95"] = float(np.percentile(cpu, 95))
        out["sender_cpu_pct_mean"] = float(np.mean(cpu))
    if mc:
        df = pd.DataFrame(mc, columns=["detector", "p50", "p99"]).dropna()
        out["monitor_compute"] = df.groupby("detector").agg(p50_ns=("p50", "median"), p99_ns=("p99", "median"),
                                                            n=("p50", "size")).reset_index()
    if p7:
        on = [v for e, v in p7 if e]; off = [v for e, v in p7 if not e]
        out["port7000_n_on"], out["port7000_n_off"] = len(on), len(off)
        if on:
            out["port7000_on_bytes_per_s"] = float(np.mean(on))
        if off:
            out["port7000_off_bytes_per_s"] = float(np.mean(off))
        if on and off and np.mean(off) > 0:
            out["port7000_extra_pct"] = float((np.mean(on) - np.mean(off)) / np.mean(off) * 100.0)
    return out


# ----------------------------------------------------------------------------
# online vs replay agreement (PROTOCOL §8)
# ----------------------------------------------------------------------------

def sample_agreement(online: pd.DataFrame, replayed: pd.DataFrame) -> dict:
    a = online[online["kind"] == "sample"][["t", "monitor", "target", "detector", "suspect"]]
    b = replayed[replayed["kind"] == "sample"][["t", "monitor", "target", "detector", "suspect"]]
    if a.empty or b.empty:
        return {"n": 0, "agree": float("nan")}
    for df in (a, b):
        for c in ("monitor", "target", "detector"):
            df[c] = df[c].astype(str)
    m = a.merge(b, on=["t", "monitor", "target", "detector"], suffixes=("_on", "_re"))
    if m.empty:
        return {"n": 0, "agree": float("nan")}
    return {"n": int(len(m)), "agree": float((m["suspect_on"] == m["suspect_re"]).mean())}
