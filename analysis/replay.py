#!/usr/bin/env python3
"""Offline replay of every detector from trace.jsonl (ALGORITHM.md §0).

CLI:
  replay.py --campaign <dir> [--out <dir>] [--detectors k1 k2 ...]
            [--sigphi window=200,fusion=max,tau_s=3,gamma=0.5,threshold=8] [--sigphi-rel ...,min_peers=3]
            [--phi-threshold 8] [--timeout-s 5] [--oob-scale 1] [--iaso ratio=0.5]
            [--jobs N] [--no-samples]

Writes <out>/nodes/<monitor>/events.jsonl (default <out> = <campaign>/replay).

Library:
  replay_campaign(campaign_dir, params, detectors=None, emit_samples=True, jobs=1)
      -> pandas.DataFrame of event lines (columns below)
  replay_monitor(...) -> columnar dict for one monitor

Schedule (§0), as implemented and to be copied by the Java replayer:
  * trace lines are stably sorted by t (file order breaks ties);
  * ticks are every multiple of 1000 ms with first_t <= tick <= last_t, where
    first_t/last_t are the first/last hb line of this monitor's trace.jsonl;
  * inputs (oob scrapes, echo probes, hb arrivals) with t <= tick are processed
    before the tick; among inputs with equal t the order is oob, echo, hb, then
    file order; scrapes and probes never trigger an evaluation;
  * a target is sampled at a tick once it has had >= 1 hb arrival at this monitor;
  * output lines are sorted by (t, target, detector, kind) with transition before
    sample; the sort is stable w.r.t. generation order beyond that.
Levels are written unrounded; sigphi components with 3 decimals (spec).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import detectors as det  # noqa: E402

TICK_MS = 1000
KIND_ORDER = {"transition": 0, "sample": 1, "eval": 2}
DETECTOR_SORT = {k: i for i, k in enumerate(det.DETECTOR_KEYS)}

EVENT_COLUMNS = ["kind", "t", "monitor", "target", "detector", "from", "to", "level",
                 "threshold", "suspect", "attribution", "sig_age_ms", "oob_flag", "components"]


# ----------------------------------------------------------------------------
# input loading
# ----------------------------------------------------------------------------

def read_jsonl(path: Path) -> Iterable[dict]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def load_trace(path: Path) -> list:
    rows = []
    for i, r in enumerate(read_jsonl(path)):
        if r.get("kind", "hb") != "hb":
            continue
        rows.append((int(r["t"]), i, r["target"], r.get("sig")))
    rows.sort(key=lambda x: (x[0], x[1]))
    return rows


def load_oob(path: Path) -> list:
    rows = []
    for i, r in enumerate(read_jsonl(path)):
        rows.append((int(r["t"]), i, r["target"], bool(r.get("ok", False)), r.get("metrics") or {}))
    rows.sort(key=lambda x: (x[0], x[1]))
    return rows


def load_echo(path: Path, monitor: str, deadline_ms: Optional[float]) -> list:
    """Probes sent by this monitor. A probe times out if its logged `timeout` is true,
    or if rtt_ms > deadline_ms (for deadline sweeps; a logged timeout stays a timeout)."""
    rows = []
    for i, r in enumerate(read_jsonl(path)):
        if r.get("src", monitor) != monitor:
            continue
        to = bool(r.get("timeout", False))
        rtt = r.get("rtt_ms")
        if deadline_ms is not None and rtt is not None and float(rtt) > float(deadline_ms):
            to = True
        rows.append((int(r["t"]), i, r["dst"], to))
    rows.sort(key=lambda x: (x[0], x[1]))
    return rows


def campaign_monitors(campaign_dir: Path) -> list:
    nodes_dir = campaign_dir / "nodes"
    if not nodes_dir.is_dir():
        return []
    return sorted(p.name for p in nodes_dir.iterdir() if (p / "trace.jsonl").is_file())


def merge_params(params: Optional[dict]) -> dict:
    p = {k: dict(v) for k, v in det.DEFAULT_PARAMS.items()}
    for k, v in (params or {}).items():
        if k in p and isinstance(v, dict):
            p[k].update(v)
        else:
            p[k] = v
    return p


# ----------------------------------------------------------------------------
# core replay for one monitor
# ----------------------------------------------------------------------------

class _Sink:
    """Collects lines per timestamp, sorts within a timestamp, flushes to columns / file."""

    def __init__(self, monitor: str, fh=None, keep: bool = True):
        self.monitor = monitor
        self.fh = fh
        self.keep = keep
        self.cols = {c: [] for c in EVENT_COLUMNS}
        self._buf: list = []
        self._t: Optional[int] = None
        self._seq = 0

    def add(self, kind: str, t: int, target: str, key: str, payload: dict) -> None:
        if self._t is not None and t != self._t:
            self.flush()
        self._t = t
        self._seq += 1
        self._buf.append((target, DETECTOR_SORT.get(key, 99), KIND_ORDER[kind], self._seq, kind, key, payload))

    def flush(self) -> None:
        if not self._buf:
            return
        self._buf.sort(key=lambda x: x[:4])
        t = self._t
        for target, _, _, _, kind, key, payload in self._buf:
            if self.fh is not None:
                line = {"kind": kind, "t": t, "monitor": self.monitor, "target": target, "detector": key}
                line.update(payload)
                self.fh.write(json.dumps(line) + "\n")
            if self.keep:
                c = self.cols
                c["kind"].append(kind); c["t"].append(t); c["monitor"].append(self.monitor)
                c["target"].append(target); c["detector"].append(key)
                c["from"].append(payload.get("from")); c["to"].append(payload.get("to"))
                c["level"].append(payload["level"]); c["threshold"].append(payload.get("threshold"))
                c["suspect"].append(payload.get("suspect", payload.get("to") == "S"))
                c["attribution"].append(payload.get("attribution"))
                c["sig_age_ms"].append(payload.get("sig_age_ms"))
                c["oob_flag"].append(payload.get("oob_flag"))
                c["components"].append(payload.get("components"))
        self._buf.clear()


def _payload_transition(tr: dict) -> dict:
    return tr


def _payload_sample(d: det.Detector, level: float, extra: dict) -> dict:
    p = {"level": level, "suspect": d.state == "S"}
    p.update(extra)
    return p


def replay_monitor(monitor: str, trace: list, oob: list, echo: list, keys: list, params: dict,
                   emit_samples: bool = True, fh=None, keep: bool = True, emit_evals: bool = False) -> dict:
    """Replay one monitor. Returns the columnar dict of event lines (empty if keep=False).
    emit_evals=True adds a kind="eval" line at every evaluation (arrival and tick) carrying the
    level and extras; sweeps use it to derive transitions for gate-free detectors."""
    sink = _Sink(monitor, fh=fh, keep=keep)
    if not trace:
        return sink.cols
    have_oob = bool(oob)
    have_echo = bool(echo)
    keys = [k for k in keys if not ((k == "phi-oob" and not have_oob) or (k == "iaso" and not have_echo))]
    # merged input stream: (t, order, idx, kind, payload)
    inputs = []
    for t, i, target, ok, metrics in oob:
        inputs.append((t, 0, i, "oob", target, (ok, metrics)))
    for t, i, dst, to in echo:
        inputs.append((t, 1, i, "echo", dst, to))
    for t, i, target, sig in trace:
        inputs.append((t, 2, i, "hb", target, sig))
    inputs.sort(key=lambda x: x[:3])
    t_first = trace[0][0]
    t_last = trace[-1][0]
    tick = int(math.ceil(t_first / TICK_MS)) * TICK_MS
    dets: dict = {}          # target -> {key: detector}
    registry = det.PeerRegistry()   # shared by this monitor's sigphi-rel instances (ALGORITHM §4.5)
    sampled: list = []       # targets with >= 1 hb arrival, sorted
    sampled_set: set = set()

    def get_dets(target: str) -> dict:
        d = dets.get(target)
        if d is None:
            d = {k: det.make_detector(k, params.get(k), registry, target) for k in keys}
            dets[target] = d
        return d

    n_in = len(inputs)
    j = 0
    while j < n_in or tick <= t_last:
        if j < n_in and (tick > t_last or inputs[j][0] <= tick):
            t, _, _, kind, target, payload = inputs[j]
            j += 1
            d = get_dets(target)
            if kind == "hb":
                if target not in sampled_set:
                    sampled_set.add(target)
                    sampled.append(target)
                    sampled.sort()
                for k in keys:
                    dd = d[k]
                    tr = dd.on_arrival(t, payload)
                    if tr is not None:
                        sink.add("transition", t, target, k, tr)
                    if emit_evals:
                        sink.add("eval", t, target, k, _payload_sample(dd, dd.level, dd._last_extra))
            elif kind == "oob":
                if "phi-oob" in d:
                    d["phi-oob"].on_scrape(t, payload[0], payload[1])
            else:  # echo
                if "iaso" in d:
                    d["iaso"].on_probe(t, payload)
        else:
            t = tick
            for target in sampled:
                d = dets[target]
                for k in keys:
                    dd = d[k]
                    tr = dd.evaluate(t)
                    if tr is not None:
                        sink.add("transition", t, target, k, tr)
                    if emit_samples:
                        sink.add("sample", t, target, k, _payload_sample(dd, dd.level, dd._last_extra))
                    if emit_evals:
                        sink.add("eval", t, target, k, _payload_sample(dd, dd.level, dd._last_extra))
            tick += TICK_MS
    sink.flush()
    return sink.cols


def _cols_to_df(cols: dict) -> pd.DataFrame:
    df = pd.DataFrame(cols, columns=EVENT_COLUMNS)
    if len(df):
        for c in ("kind", "monitor", "target", "detector", "from", "to", "attribution"):
            df[c] = df[c].astype("category")
        df["t"] = df["t"].astype("int64")
        df["level"] = df["level"].astype("float64")
        df["suspect"] = df["suspect"].astype(bool)
    return df


def _worker(args) -> dict:
    campaign_dir, monitor, keys, params, out_dir, emit_samples, keep, emit_evals = args
    campaign_dir = Path(campaign_dir)
    mdir = campaign_dir / "nodes" / monitor
    trace = load_trace(mdir / "trace.jsonl")
    oob = load_oob(mdir / "oob.jsonl") if (mdir / "oob.jsonl").is_file() and "phi-oob" in keys else []
    echo = []
    if (mdir / "echo.jsonl").is_file() and "iaso" in keys:
        echo = load_echo(mdir / "echo.jsonl", monitor, params.get("iaso", {}).get("deadline_ms"))
    fh = None
    if out_dir is not None:
        odir = Path(out_dir) / "nodes" / monitor
        odir.mkdir(parents=True, exist_ok=True)
        fh = open(odir / "events.jsonl", "w", encoding="utf-8")
    try:
        cols = replay_monitor(monitor, trace, oob, echo, keys, params, emit_samples, fh, keep, emit_evals)
    finally:
        if fh is not None:
            fh.close()
    return cols


def replay_campaign(campaign_dir, params: Optional[dict] = None, detectors: Optional[list] = None,
                    emit_samples: bool = True, jobs: int = 1, out_dir=None, keep: bool = True,
                    monitors: Optional[list] = None, emit_evals: bool = False) -> pd.DataFrame:
    """Replay every monitor of a campaign; return one DataFrame of event lines
    (kind, t, monitor, target, detector, from, to, level, threshold, suspect,
    attribution, sig_age_ms, oob_flag, components). Deterministic."""
    campaign_dir = Path(campaign_dir)
    params = merge_params(params)
    keys = list(detectors or params.get("detectors") or det.DETECTOR_KEYS)
    for k in keys:
        if k not in det.DETECTOR_KEYS:
            raise KeyError(f"unknown detector {k}")
    mons = monitors or campaign_monitors(campaign_dir)
    tasks = [(str(campaign_dir), m, keys, params, None if out_dir is None else str(out_dir),
              emit_samples, keep, emit_evals) for m in mons]
    if jobs and jobs > 1 and len(tasks) > 1:
        import multiprocessing as mp
        ctx = mp.get_context("fork") if hasattr(os, "fork") else mp.get_context()
        with ctx.Pool(min(jobs, len(tasks))) as pool:
            results = pool.map(_worker, tasks)
    else:
        results = [_worker(t) for t in tasks]
    frames = [_cols_to_df(c) for c in results if c and c["t"]]
    if not frames:
        return _cols_to_df({c: [] for c in EVENT_COLUMNS})
    df = pd.concat(frames, ignore_index=True)
    for c in ("kind", "monitor", "target", "detector", "from", "to", "attribution"):
        df[c] = df[c].astype(object).astype("category")
    return df


def load_events(path: Path) -> pd.DataFrame:
    """Read an events.jsonl (online or replayed) into the same DataFrame layout."""
    cols = {c: [] for c in EVENT_COLUMNS}
    for r in read_jsonl(path):
        cols["kind"].append(r["kind"]); cols["t"].append(int(r["t"])); cols["monitor"].append(r["monitor"])
        cols["target"].append(r["target"]); cols["detector"].append(r["detector"])
        cols["from"].append(r.get("from")); cols["to"].append(r.get("to"))
        cols["level"].append(float(r["level"])); cols["threshold"].append(r.get("threshold"))
        cols["suspect"].append(bool(r.get("suspect", r.get("to") == "S")))
        cols["attribution"].append(r.get("attribution")); cols["sig_age_ms"].append(r.get("sig_age_ms"))
        cols["oob_flag"].append(r.get("oob_flag")); cols["components"].append(r.get("components"))
    return _cols_to_df(cols)


# ----------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------

def parse_kv(s: Optional[str]) -> dict:
    out: dict = {}
    if not s:
        return out
    for item in s.split(","):
        if not item.strip():
            continue
        k, v = item.split("=", 1)
        k = k.strip(); v = v.strip()
        try:
            out[k] = int(v)
        except ValueError:
            try:
                out[k] = float(v)
            except ValueError:
                out[k] = v
    return out


def params_from_args(args) -> dict:
    params = merge_params(None)
    params["sigphi"].update(parse_kv(args.sigphi))
    params["sigphi-rel"].update(parse_kv(args.sigphi_rel))
    if args.phi_threshold is not None:
        params["phi-cassandra"]["threshold"] = args.phi_threshold
        params["phi-normal"]["threshold"] = args.phi_threshold
        params["phi-oob"]["threshold"] = args.phi_threshold
    if args.timeout_s is not None:
        params["timeout"]["timeout_s"] = args.timeout_s
    if args.oob_scale is not None:
        params["phi-oob"]["scale"] = args.oob_scale
    params["iaso"].update(parse_kv(args.iaso))
    return params


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--campaign", required=True)
    ap.add_argument("--out", default=None, help="output dir (default <campaign>/replay)")
    ap.add_argument("--detectors", nargs="*", default=None, choices=list(det.DETECTOR_KEYS))
    ap.add_argument("--sigphi", default=None, help="window=200,fusion=max,tau_s=3,gamma=0.5,threshold=8")
    ap.add_argument("--sigphi-rel", dest="sigphi_rel", default=None, help="same keys plus min_peers=3")
    ap.add_argument("--phi-threshold", type=float, default=None)
    ap.add_argument("--timeout-s", type=float, default=None)
    ap.add_argument("--oob-scale", type=float, default=None)
    ap.add_argument("--iaso", default=None, help="ratio=0.5,window_s=10,deadline_ms=100")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--no-samples", action="store_true")
    args = ap.parse_args(argv)
    campaign = Path(args.campaign)
    out = Path(args.out) if args.out else campaign / "replay"
    params = params_from_args(args)
    keys = args.detectors or list(det.DETECTOR_KEYS)
    mons = campaign_monitors(campaign)
    if not mons:
        print(f"no nodes/*/trace.jsonl under {campaign}", file=sys.stderr)
        return 2
    replay_campaign(campaign, params, keys, emit_samples=not args.no_samples, jobs=args.jobs,
                    out_dir=out, keep=False)
    print(f"replayed {len(mons)} monitors -> {out}/nodes/<monitor>/events.jsonl")
    return 0


if __name__ == "__main__":
    sys.exit(main())
