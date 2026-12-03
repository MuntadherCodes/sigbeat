#!/usr/bin/env python3
"""EXPLORE-16, Part C3 (killtest/results/confirm/explore/PLAN-14-16.md §5 C3, with the author's notes §12-§15): slow
ramps on days 7-10. A synthetic drift is added to one node at a time, from 8 seeded onsets, and each design is replayed
from the onset until it detects the ramp or 12 hours have passed. Exploratory, decides nothing. ktlib, the frozen
model, the stage files and the archive are read only; x16_walkforward.py is imported and not changed.

    P=killtest/.venv/bin/python; O=sigphi/tests/out/explore-16
    $P sigphi/tests/x16_ramps.py run    --out $O --workers 10     # base walks, replication, the ramps (c3/results.jsonl)
    $P sigphi/tests/x16_ramps.py run    --out $O --designs frozen,C1_W8640 --name recount     # see report()
    $P sigphi/tests/x16_ramps.py report --out $O                  # c3/report.md, c3/summary.json

The ramps (PLAN §5 C3), s = 0.02, 0.05, 0.1, 0.2 and 0.5 design shifts (delta0) an hour, t in hours from the onset:

  F7    y + s delta0 t                                on the ramped node's ln latency per I/O
  F11   n + Poisson((exp(s delta0 t) - 1) mu0)        on its retransmit count, mu0 the frozen curve's expected count

The designs, each given the same ramped data:

  frozen    the frozen curves at the comparators' thresholds (EXPLORE-14: A0 for F7-rel at the pooled k 183.3, A1 for
            F11 at k 24.6), one continuous capped run from the first row of day 7, as the gate's comparator ran
  C1        the walk-forward design at m = 1.25 and W = 8,640 (the gate's setting), and at W = 25,920 (the plan's
            second window); the state at the ramp's onset is the unramped run's

How a ramp is replayed: the unramped (base) run of a design is done once, and its state is saved at the start of the
hourly chunk that holds each onset. A ramp run restores that state, replaces the ramped node's y or n from the onset
on, and continues chunk by chunk (hourly refits in C1, of both signals and all six units) to the end of the chunk in
which the ramped unit's signal has an onset, or to 12 hours.

Replication first (PLAN §2), before any ramp is read: (a) the base C1 runs reproduce the saved runs of EXPLORE-16
(phi, state, threshold and increments of every row of days 2-10, exactly) and their onsets on days 7-10 (3 and 9 at
W = 8,640); (b) the base frozen run reproduces the comparators' onsets and suspected time (replication.json: A1 0,
A0 1); (c) a ramp of rate 0 from each of the 8 onsets, run through the restore-and-continue path for 12 hours,
reproduces the base run exactly, for every design.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import multiprocessing as mp
import os
import resource
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import x16_walkforward as X  # noqa: E402

LN10 = math.log(10.0)
RATES = [0.02, 0.05, 0.1, 0.2, 0.5]                   # delta0 an hour
N_ONSETS = 8
SEED = 1603                                           # the onsets, and (with node, onset, rate) the Poisson draws
HORIZON_S = 12 * 3600.0
DESIGNS = {"frozen": dict(dynamic=False), "C1_W8640": dict(dynamic=True, W=8640, m=1.25),
           "C1_W25920": dict(dynamic=True, W=25920, m=1.25)}
DESIGN_TXT = {"frozen": "frozen (A0 k 183.3 / A1 k 24.6)", "C1_W8640": "C1, W 8,640", "C1_W25920": "C1, W 25,920"}
ST_KEYS = ("curves", "models", "edges", "k", "cal", "g", "inS")

_G: dict = {}                                         # shared with the workers by fork


# ====================================================================== the resumable loop
def snapshot(w) -> dict:
    return {"st": {s: {k: (list(w.st[s][k]) if isinstance(w.st[s][k], list) else w.st[s][k].copy()) for k in ST_KEYS}
                   for s in w.sigs},
            "trusted": w.trusted.copy(), "open_on": list(w.open_on)}


def restore(w, snap) -> None:
    for s in w.sigs:
        for k in ST_KEYS:
            v = snap["st"][s][k]
            w.st[s][k] = list(v) if isinstance(v, list) else v.copy()
    w.trusted = snap["trusted"].copy()
    w.open_on = list(snap["open_on"])


def drive(w, r_from=0, snap_at=(), stop=None) -> dict:
    """Walk.run's loop (x16_walkforward.py), resumable: starts at chunk r_from, saves the state at the start of the
    chunks in snap_at (before the chunk's refit), and stops after a chunk for which stop(a, b) is true. Returns the
    snapshots; w.last_b is the row after the last one processed."""
    g0 = w.G[w.start]
    r = r_from
    snaps = {}
    w.last_b = None
    while True:
        a = int(np.searchsorted(w.G, g0 + X.REFIT_G * r))
        b = min(int(np.searchsorted(w.G, g0 + X.REFIT_G * (r + 1))), w.end)
        if a >= w.end:
            break
        if b > a:
            if r in snap_at:
                snaps[r] = snapshot(w)
            if w.dynamic and r > 0:
                w.refit(a)
            w.refit_row[a:b] = len(w.refits) - 1
            w.advance(a, b)
            w.last_a, w.last_b = a, b
            if stop is not None and stop(a, b):
                break
        r += 1
    return snaps


def new_walk(D, cfg, design, end):
    p = DESIGNS[design]
    if p["dynamic"]:
        return X.Walk(D, cfg, 0, end, dynamic=True, W=p["W"], m=p["m"], cap=True, a1=True)
    kfix = {"F11": [X.K_A1] * 6, "F7": [X.K_A0] * 6}
    return X.Walk(D, cfg, _G["s7"], end, dynamic=False, cap=True, a1=True, k_fixed=kfix)


def chunk_of(w_start_g, g):
    return int((g - w_start_g) // X.REFIT_G)


def onset_rows(S, pres, lo, hi, prev):
    """Rows in [lo, hi) at which the state turns to S, given the state before lo."""
    out = []
    for j in np.flatnonzero(pres[lo:hi]).tolist():
        s = bool(S[lo + j])
        if s and not prev:
            out.append(lo + j)
        prev = s
    return out


def prev_state(S, pres, row):
    pr = np.flatnonzero(pres[:row])
    return bool(S[pr[-1]]) if len(pr) else False


# ====================================================================== the ramped data
def ramped(D, sig, i, o, h_end, rate, q, j):
    """A shallow copy of the grid with node i's y (F7) or n (F11) ramped on rows [o, h_end). rate is in delta0 an
    hour; rate 0 leaves the data as they are."""
    D2 = dict(D)
    t_h = (D["G"][o:h_end] - D["G"][o]) * 10.0 / 3600.0
    lam = rate * _G["delta0"] * t_h
    if sig == "F7":
        y = D["y7"].copy()
        y[i, o:h_end] = y[i, o:h_end] + lam
        D2["y7"] = y
        added = None
    else:
        mu = _G["mu_inj"][i, o:h_end]
        rng = np.random.default_rng([SEED, i, j, q])
        add = rng.poisson(np.nan_to_num(np.expm1(lam) * mu, nan=0.0)).astype(float)
        n = D["n11"].copy()
        n[i, o:h_end] = n[i, o:h_end] + add
        D2["n11"] = n
        added = float(add.sum())
    return D2, added


def one_ramp(task) -> dict:
    design, sig, i, j, q = task
    t0 = time.time()
    D, cfg = _G["D"], _G["cfg"]
    base = _G["base"][design]
    bw = base["walk"]
    o = _G["onsets"][j]
    h_end = _G["h_end"][j]
    rate = RATES[q] if q >= 0 else 0.0
    D2, added = ramped(D, sig, i, o, h_end, rate, max(q, 0), j)
    w = new_walk(D2, cfg, design, h_end)
    r0 = chunk_of(bw.G[bw.start], bw.G[o])
    restore(w, base["snaps"][r0])
    pres = D["present"]
    at_onset = prev_state(bw.st[sig]["S"][i], pres[i], o)

    def stop(a, b):
        if q < 0 or at_onset:
            return False
        lo = max(a, o)
        return bool((w.st[sig]["S"][i, lo:b] & pres[i, lo:b]).any())
    drive(w, r_from=r0, stop=stop)
    a0 = int(np.searchsorted(bw.G, bw.G[bw.start] + X.REFIT_G * r0))
    e = w.last_b
    T = bw.T
    out = {"design": design, "signal": sig, "unit": D["nodes"][i], "node": i, "onset": j, "rate": rate, "q": q,
           "onset_utc": X.utc(T[o]), "at_onset": at_onset, "rows_run": int(e - o), "added": added}
    if q < 0:                                          # the null ramp: the restored run against the base run
        same = True
        for s in X.SIGS:
            for key in ("ell", "phi", "krow"):
                x, y = w.st[s][key][:, a0:e], bw.st[s][key][:, a0:e]
                same &= bool(np.array_equal(x, y, equal_nan=True))
            same &= bool(np.array_equal(w.st[s]["S"][:, a0:e], bw.st[s]["S"][:, a0:e]))
        out.update(null_identical=same, null_rows=int(e - a0), reached_horizon=bool(e == h_end))
        return out
    S = w.st[sig]["S"][i]
    det = onset_rows(S, pres[i], o, e, at_onset)
    bdet = onset_rows(bw.st[sig]["S"][i], pres[i], o, h_end, at_onset)
    td = float(T[det[0]] + 10.0 - T[o]) if det and not at_onset else None
    out["td_s"] = td
    out["base_td_s"] = float(T[bdet[0]] + 10.0 - T[o]) if bdet else None
    last = int(np.flatnonzero(pres[i, :e])[-1])
    out["k_end"] = float(w.st[sig]["krow"][i, last])
    out["k_base_end"] = float(bw.st[sig]["krow"][i, last])
    out["k_onset"] = float(bw.st[sig]["krow"][i, o])
    seg = slice(o, e)
    out["max_phi_over_k"] = float(np.nanmax(w.st[sig]["phi"][i, seg] / w.st[sig]["krow"][i, seg]))
    # other units: onsets of the signal during the ramp run that the base run does not have
    extra = n_mine = n_theirs = 0
    for u in range(6):
        if u == i:
            continue
        p0 = prev_state(bw.st[sig]["S"][u], pres[u], o)
        mine = set(onset_rows(w.st[sig]["S"][u], pres[u], o, e, p0))
        theirs = set(onset_rows(bw.st[sig]["S"][u], pres[u], o, e, p0))
        extra += len(mine - theirs)
        n_mine += len(mine); n_theirs += len(theirs)
    out["other_units_extra_onsets"] = extra          # onset rows the base run does not have (a shifted onset counts)
    out["other_units_onsets"], out["other_units_onsets_base"] = n_mine, n_theirs
    # how far the ramped unit's curve followed the ramp: over the last chunk's rows, the curve in force in the ramp
    # run less the curve in force in the base run, against the injected log shift at those rows
    if w.dynamic:
        la = max(w.last_a, o)
        vkey, xkey = ("v7", "lnx7") if sig == "F7" else ("v11", "lnx11")
        rows = la + np.flatnonzero(D[vkey][i, la:e] & pres[i, la:e])
        cr = w.st[sig]["curves"][i]
        rb = bw.refit_at(w.last_a)
        cb = rb["sig"][sig]["curves"][i] if rb and sig in rb["sig"] else None
        if len(rows) and cr is not None and cb is not None:
            if sig == "F7":
                d = cr.predict(D["lnx7"][i, rows], D["z7"][i, rows]) - cb.predict(D["lnx7"][i, rows], D["z7"][i, rows])
            else:
                with np.errstate(divide="ignore", invalid="ignore"):
                    d = np.log(cr.predict(D["lnx11"][i, rows])) - np.log(cb.predict(D["lnx11"][i, rows]))
            inj = rate * _G["delta0"] * (bw.G[rows] - bw.G[o]) * 10.0 / 3600.0
            f = np.isfinite(d)
            if f.any():
                out["curve_moved"] = float(np.median(d[f]))
                out["injected"] = float(np.median(inj[f]))
    out["seconds"] = time.time() - t0
    return out


# ====================================================================== run
def run(a) -> None:
    t_start = time.time()
    cfg, D, _ = X.load_common(a)
    rp = os.path.join(a.out, "replication.json")
    if not os.path.exists(rp) or json.load(open(rp))["mismatches"]:
        raise SystemExit("x16_walkforward.py's replication has not passed: run its `replicate` first (PLAN §2)")
    repl = json.load(open(rp))
    od = os.path.join(a.out, "c3")
    os.makedirs(od, exist_ok=True)
    G, T, day, pres = D["G"], D["G"] * 10.0, D["day"], D["present"]
    s7, e10 = X.first_row(D, 7), X.end_row(D, 10)
    _G.update(D=D, cfg=cfg, s7=s7, delta0=X.KC.delta0(cfg))

    # ---- the 8 seeded onsets: uniform over days 7-10 less the last 12 hours, the same for every node, rate, signal
    #      and design; each is moved to the next grid row at which all six nodes have a row
    rng = np.random.default_rng(SEED)
    t_lo, t_hi = T[s7], T[e10 - 1] + 10.0 - HORIZON_S
    draws = np.sort(rng.uniform(t_lo, t_hi, N_ONSETS))
    allp = pres.all(axis=0)
    onsets = [int(np.flatnonzero((T >= t) & allp)[0]) for t in draws]
    h_end = [min(int(np.searchsorted(T, T[o] + HORIZON_S)), e10) for o in onsets]
    _G.update(onsets=onsets, h_end=h_end)
    print("onsets (UTC): " + ", ".join(f"{X.utc(T[o])} (day {day[o]})" for o in onsets), flush=True)

    # ---- the expected count the F11 ramp multiplies: the frozen curve's rate x sent segments, the rate taken at the
    #      nearest end of the curve's range where ln x lies outside it; 0 where the row is not valid for F11
    mu_inj = np.zeros((6, len(G)))
    for i in range(6):
        c = X.Curve.from_dict(D["frozen"]["F11"]["curves"][i])
        lnx = np.clip(D["lnx11"][i], c.lo, c.hi)
        mu_inj[i] = np.where(D["v11"][i], c.predict(lnx) * D["w11"][i], 0.0)
    _G["mu_inj"] = np.nan_to_num(mu_inj, nan=0.0)

    # ---- the base (unramped) runs, with the state saved at the start of each onset's chunk
    mism: list[str] = []
    _G["base"] = {}
    info = {"seed": SEED, "rates": RATES, "horizon_s": HORIZON_S,
            "onsets": [{"row": o, "utc": X.utc(T[o]), "day": int(day[o]), "draw_utc": X.utc(t), "rows_12h": h - o,
                        "seg": {D["nodes"][i]: f"{D['seg'][i, o]} {D['level'][i, o]:.0f} %" for i in range(6)}}
                       for o, h, t in zip(onsets, h_end, draws)], "base": {}}
    designs = [d_ for d_ in DESIGNS if d_ in a.designs.split(",")]
    for design in designs:
        t0 = time.time()
        w = new_walk(D, cfg, design, e10)
        g0 = w.G[w.start]
        w_snaps = drive(w, snap_at={chunk_of(g0, G[o]) for o in onsets})
        _G["base"][design] = {"walk": w, "snaps": w_snaps}
        ons = {s: sum(len(v) for v in w.onsets(s, X.TEST).values()) for s in X.SIGS}
        info["base"][design] = {"onsets_days_7_10": ons, "seconds": time.time() - t0, "refits": len(w.refits)}
        print(f"base {design}: onsets days 7–10 {ons}, {time.time() - t0:.0f} s", flush=True)
        if DESIGNS[design]["dynamic"]:
            # (a) against the saved run of EXPLORE-16
            tag = f"W{DESIGNS[design]['W']}_m{DESIGNS[design]['m']:g}"
            Z = np.load(os.path.join(a.out, tag, "rows.npz"))
            for s in X.SIGS:
                for key in ("ell", "phi", "krow", "S", "calrow"):
                    if not np.array_equal(w.st[s][key][:, :e10], Z[f"{s}_{key}"][:, :e10], equal_nan=(key != "S" and key != "calrow")):
                        mism.append(f"{design} {s} {key}: the base run differs from the saved run {tag}")
            if not np.array_equal(w.trusted[:, :e10], Z["trusted"][:, :e10]):
                # the saved array is as of the end of day 11; a suspicion open at the end of day 10 can differ
                d = int((w.trusted[:, :e10] != Z["trusted"][:, :e10]).sum())
                info["base"][design]["trusted_rows_differing_from_saved"] = d
            sm = json.load(open(os.path.join(a.out, tag, "summary.json")))
            for s in X.SIGS:
                if ons[s] != sm["alarms"][s]["days_7_10"]["onsets"]:
                    mism.append(f"{design} {s}: {ons[s]} onsets on days 7–10 vs the saved run's {sm['alarms'][s]['days_7_10']['onsets']}")
        else:
            # (b) against the comparators of replication.json (capped)
            for s in X.SIGS:
                ref = repl["comparators"][s]["healthy"]["cap"]
                susp = 0.0
                for i in range(6):
                    for on, off in w.spans(s, i):
                        pr_last = np.flatnonzero(pres[i, :e10])[-1]
                        end = pr_last if off is None or off > pr_last else off
                        susp += (G[end] - G[on]) * 10.0
                if ons[s] != ref["onsets"] or abs(susp - ref["suspected_s"]) > 1e-6:
                    mism.append(f"frozen {s}: onsets {ons[s]}, suspected {susp} vs replication.json {ref['onsets']}, {ref['suspected_s']}")
    if (info["base"].get("C1_W8640", {}).get("onsets_days_7_10", {"F11": 3, "F7": 9}) != {"F11": 3, "F7": 9}
            or info["base"].get("frozen", {}).get("onsets_days_7_10", {"F11": 0, "F7": 1}) != {"F11": 0, "F7": 1}):
        mism.append(f"base onsets {info['base']}, expected 3, 9 (C1, W 8,640) and 0, 1 (frozen)")

    # ---- (c) the null ramp through the restore-and-continue path, every design and onset, both signals' data paths
    ctx = mp.get_context("fork")
    nulls = [(design, sig, 0, j, -1) for design in designs for sig in X.SIGS for j in range(N_ONSETS)]
    with ctx.Pool(a.workers) as pool:
        nres = pool.map(one_ramp, nulls, chunksize=1)
    for r in nres:
        if not (r["null_identical"] and r["reached_horizon"]):
            mism.append(f"null ramp {r['design']} {r['signal']} onset {r['onset']}: differs from the base run")
    info["null_runs"] = len(nres)
    info["null_rows_compared"] = int(sum(r["null_rows"] for r in nres))
    info["mismatches"] = mism
    info["replication_seconds"] = time.time() - t_start
    json.dump(info, open(os.path.join(od, a.name + "_info.json"), "w"), indent=1, default=X.jdefault)
    if mism:
        print("MISMATCHES:\n" + "\n".join(mism), flush=True)
        raise SystemExit("replication failed: stop (PLAN §2)")
    print(f"replication identical ({len(nres)} null runs, {info['null_rows_compared']:,} unit-chunk rows); {time.time() - t_start:.0f} s", flush=True)

    # ---- the ramps
    tasks = [(design, sig, i, j, q) for design in designs for sig in X.SIGS for i in range(6) for j in range(N_ONSETS)
             for q in range(len(RATES))]
    tasks.sort(key=lambda t_: (t_[0] != "C1_W25920", t_[0] != "C1_W8640"))      # the longest first
    n_done = 0
    with open(os.path.join(od, a.name + ".jsonl"), "w") as fh, ctx.Pool(a.workers) as pool:
        for r in pool.imap_unordered(one_ramp, tasks, chunksize=1):
            fh.write(json.dumps(r, default=X.jdefault) + "\n")
            fh.flush()
            n_done += 1
            if n_done % 60 == 0:
                print(f"  {n_done} of {len(tasks)} ramps, {time.time() - t_start:.0f} s", flush=True)
    info["ramps"] = len(tasks)
    info["seconds"] = time.time() - t_start
    info["peak_rss_mb_parent"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    info["peak_rss_mb_worker"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024.0
    info["workers"] = a.workers
    json.dump(info, open(os.path.join(od, a.name + "_info.json"), "w"), indent=1, default=X.jdefault)
    print(f"done: {len(tasks)} ramps, {info['seconds']:.0f} s, peak resident memory {info['peak_rss_mb_parent'] / 1024:.2f} GB "
          f"(parent), {info['peak_rss_mb_worker'] / 1024:.2f} GB (largest worker)", flush=True)


# ====================================================================== report
def hours(x):
    return "—" if x is None else f"{x / 3600.0:.2f}"


def summarise(rows, rate):
    """One cell: the ramps of one design, signal and rate (6 nodes x 8 onsets)."""
    n = len(rows)
    armed = [r for r in rows if not r["at_onset"]]
    det = [r for r in armed if r["td_s"] is not None]
    net = [r for r in det if r["base_td_s"] is None]
    base_al = [r for r in armed if r["base_td_s"] is not None]
    tds = sorted(r["td_s"] for r in det)
    # the median over the armed ramps, an undetected one counted as beyond 12 hours
    allt = sorted([r["td_s"] if r["td_s"] is not None else float("inf") for r in armed])
    m = len(allt)
    med_all = None
    if m:
        med_all = allt[m // 2] if m % 2 else 0.5 * (allt[m // 2 - 1] + allt[m // 2])
        med_all = med_all if np.isfinite(med_all) else None
    und = [r for r in armed if r["td_s"] is None]
    out = {"ramps": n, "suspected_at_onset": n - len(armed), "armed": len(armed), "detected": len(det),
           "share": len(det) / len(armed) if armed else None, "detected_no_base_alarm": len(net),
           "base_run_alarms_in_window": len(base_al),
           "median_td_s_detected": float(np.median(tds)) if tds else None,
           "q1_td_s_detected": float(np.quantile(tds, 0.25)) if tds else None,
           "q3_td_s_detected": float(np.quantile(tds, 0.75)) if tds else None,
           "min_td_s": tds[0] if tds else None, "max_td_s": tds[-1] if tds else None,
           "median_td_s_all_armed": med_all,
           "median_size_at_detection_delta0": float(np.median([rate * t / 3600.0 for t in tds])) if tds else None,
           "other_units_onsets": (int(sum(r["other_units_onsets"] for r in rows)) if all("other_units_onsets" in r for r in rows) else None),
           "other_units_onsets_base": (int(sum(r["other_units_onsets_base"] for r in rows)) if all("other_units_onsets" in r for r in rows) else None),
           "per_unit_detected": {u: sum(1 for r in det if r["unit"] == u) for u in sorted({r["unit"] for r in rows})},
           "per_unit_armed": {u: sum(1 for r in armed if r["unit"] == u) for u in sorted({r["unit"] for r in rows})},
           "per_onset_detected": {int(j): sum(1 for r in det if r["onset"] == j) for j in sorted({r["onset"] for r in rows})}}
    fol = [r["curve_moved"] / r["injected"] for r in und if r.get("injected")]
    out["undetected"] = len(und)
    out["undetected_curve_followed_median"] = float(np.median(fol)) if fol else None
    out["undetected_curve_followed_min_max"] = [float(np.min(fol)), float(np.max(fol))] if fol else None
    out["undetected_max_phi_over_k_median"] = float(np.median([r["max_phi_over_k"] for r in und])) if und else None
    kr = [r["k_end"] / r["k_base_end"] for r in und if r["k_base_end"] > 0]
    out["undetected_k_end_over_base_median"] = float(np.median(kr)) if kr else None
    out["undetected_k_end_over_base_max"] = float(np.max(kr)) if kr else None
    return out


def report(a) -> None:
    od = os.path.join(a.out, "c3")
    info = json.load(open(os.path.join(od, "results_info.json")))
    res = [json.loads(l) for l in open(os.path.join(od, "results.jsonl")) if l.strip()]
    # the second run (stage run --name recount, frozen and C1 at W 8,640): the other units' onset counts, added after
    # the first run; every other field must equal the first run's
    rc_p = os.path.join(od, "recount.jsonl")
    info["recount"] = None
    if os.path.exists(rc_p):
        key = lambda r: (r["design"], r["signal"], r["node"], r["onset"], r["q"])      # noqa: E731
        rc = {key(r): r for r in (json.loads(l) for l in open(rc_p) if l.strip())}
        diff = 0
        for r in res:
            x = rc.get(key(r))
            if x is None:
                continue
            diff += any(r.get(k) != x.get(k) for k in r if k != "seconds")
            r["other_units_onsets"], r["other_units_onsets_base"] = x["other_units_onsets"], x["other_units_onsets_base"]
        if diff:
            raise SystemExit(f"the second run differs from the first in {diff} ramps")
        ri = json.load(open(os.path.join(od, "recount_info.json")))
        info["recount"] = {"ramps": len(rc), "identical_to_first_run": True, "seconds": ri["seconds"], "mismatches": ri["mismatches"]}
    cfg = X.KC.load(a.config)
    d0 = X.KC.delta0(cfg)
    cells = {}
    for design in DESIGNS:
        for sig in X.SIGS:
            for rate in RATES:
                rows = [r for r in res if r["design"] == design and r["signal"] == sig and r["rate"] == rate]
                cells[(design, sig, rate)] = summarise(rows, rate)
    nodes = sorted({r["unit"] for r in res})
    signame = {"F7": "F7-rel", "F11": "F11"}
    rep = ["# EXPLORE-16, Part C3: slow ramps on days 7–10 — tables\n",
           f"Generated {X.utc(time.time())} UTC by `sigphi/tests/x16_ramps.py report` from {len(res)} ramp runs "
           f"({len(DESIGNS)} designs × 2 signals × 6 nodes × {N_ONSETS} onsets × {len(RATES)} rates). Exploratory, decides nothing. "
           f"Replication: {'identical' if not info['mismatches'] else 'MISMATCHES'} ({info['null_runs']} null-ramp runs). "
           f"Δ0 = {d0:.4f} log units. Seed {info['seed']}.\n",
           "## The onsets\n",
           X.md_table([{"onset": j + 1, "UTC": o["utc"], "day": o["day"], "rows in the 12 hours": o["rows_12h"],
                        "step at the onset (d01)": o["seg"]["d01"]} for j, o in enumerate(info["onsets"])]),
           "\n## Detection share and time, per design, signal and rate\n",
           "Each cell is 48 ramps (6 nodes × 8 onsets). A ramp whose unit is already suspected at the onset is not timed. "
           "\"No alarm unramped\" counts the detections of units that have no alarm in the same 12 hours without the ramp. "
           "The other units' onsets are those of the same signal on the five other nodes from the ramp's onset to the end of its run, "
           "summed over the 48 ramps, beside the unramped run's over the same rows (not counted for W = 25,920). "
           "Times in hours; the size at detection is rate × time.\n"]
    rows = []
    for sig in X.SIGS:
        for rate in RATES:
            for design in DESIGNS:
                c = cells[(design, sig, rate)]
                rows.append({"signal": signame[sig], "rate (Δ0/h)": f"{rate:g}", "design": DESIGN_TXT[design],
                             "suspected at onset": c["suspected_at_onset"],
                             "detected within 12 h": f"{c['detected']} of {c['armed']}" + (f" ({100 * c['share']:.0f} %)" if c["armed"] else ""),
                             "no alarm unramped": c["detected_no_base_alarm"],
                             "unramped run alarms in the 12 h": c["base_run_alarms_in_window"],
                             "T_D median, detected (h)": hours(c["median_td_s_detected"]),
                             "quartiles (h)": "—" if c["q1_td_s_detected"] is None else f"{hours(c['q1_td_s_detected'])}–{hours(c['q3_td_s_detected'])}",
                             "range (h)": "—" if c["min_td_s"] is None else f"{hours(c['min_td_s'])}–{hours(c['max_td_s'])}",
                             "T_D median, all (h)": "> 12" if c["median_td_s_all_armed"] is None else hours(c["median_td_s_all_armed"]),
                             "size at detection, median (Δ0)": "—" if c["median_size_at_detection_delta0"] is None else f"{c['median_size_at_detection_delta0']:.2f}",
                             "other units' onsets, ramp / unramped": "—" if c["other_units_onsets"] is None else f"{c['other_units_onsets']} / {c['other_units_onsets_base']}"})
    rep.append(X.md_table(rows))
    rep.append("\n## The ramps not detected in 12 hours\n")
    rep.append("How far the ramped unit's curve followed the ramp: over the last hour's rows, the curve in force in the ramp run less "
               "the curve in force in the unramped run (F11: of the log rate), as a share of the injected log shift at those rows "
               "(median over the undetected ramps). The frozen curves do not move. φ/k is the largest over the 12 hours; k is the "
               "signal's threshold at the end against the unramped run's at the same row.\n")
    rows = []
    for sig in X.SIGS:
        for rate in RATES:
            for design in DESIGNS:
                c = cells[(design, sig, rate)]
                if not c["undetected"]:
                    continue
                mm = c["undetected_curve_followed_min_max"]
                rows.append({"signal": signame[sig], "rate (Δ0/h)": f"{rate:g}", "design": DESIGN_TXT[design], "not detected": c["undetected"],
                             "injected at 12 h (Δ0)": f"{rate * 12:.2f}",
                             "curve followed, median (range)": "—" if c["undetected_curve_followed_median"] is None
                             else f"{100 * c['undetected_curve_followed_median']:.0f} % ({100 * mm[0]:.0f}–{100 * mm[1]:.0f} %)",
                             "largest φ/k, median": f"{c['undetected_max_phi_over_k_median']:.2f}",
                             "k at the end / unramped, median (max)": "—" if c["undetected_k_end_over_base_median"] is None
                             else f"{c['undetected_k_end_over_base_median']:.2f} ({c['undetected_k_end_over_base_max']:.2f})"})
    rep.append(X.md_table(rows))
    rep.append("\n## Detected per node (of the armed ramps of the node, 8 onsets)\n")
    rows = []
    for sig in X.SIGS:
        for rate in RATES:
            for design in DESIGNS:
                c = cells[(design, sig, rate)]
                rows.append({"signal": signame[sig], "rate (Δ0/h)": f"{rate:g}", "design": DESIGN_TXT[design],
                             **{u: f"{c['per_unit_detected'][u]} of {c['per_unit_armed'][u]}" for u in nodes}})
    rep.append(X.md_table(rows))
    rep.append("\n## Detected per onset (of 6 nodes)\n")
    rows = []
    for sig in X.SIGS:
        for rate in RATES:
            for design in DESIGNS:
                c = cells[(design, sig, rate)]
                rows.append({"signal": signame[sig], "rate (Δ0/h)": f"{rate:g}", "design": DESIGN_TXT[design],
                             **{f"onset {j + 1}": c["per_onset_detected"][str(j)] if str(j) in c["per_onset_detected"] else c["per_onset_detected"][j]
                                for j in range(N_ONSETS)}})
    rep.append(X.md_table(rows))
    add = [r["added"] for r in res if r["signal"] == "F11" and r["design"] == "frozen" and r["added"] is not None]
    rep.append(f"\nRun: {info['ramps']} ramps on {info['workers']} processes in {info['seconds']:.0f} s (replication {info['replication_seconds']:.0f} s of it); "
               f"peak resident memory {info['peak_rss_mb_parent'] / 1024:.2f} GB in the parent and {info['peak_rss_mb_worker'] / 1024:.2f} GB in the largest worker. "
               + (f"A second run of the frozen design and C1 at W = 8,640 ({info['recount']['ramps']} ramps, {info['recount']['seconds']:.0f} s) added the other "
                  f"units' onset counts and reproduced the first run's ramps exactly. " if info["recount"] else "") + f"Base runs: " + "; ".join(f"{d_} {v['seconds']:.0f} s" for d_, v in info["base"].items()) + ".\n")
    open(os.path.join(od, "report.md"), "w").write("\n".join(rep) + "\n")
    summ = {"info": info, "delta0": d0,
            "cells": [{"design": d_, "signal": s_, "rate": r_, **c} for (d_, s_, r_), c in cells.items()],
            "ramps": [{k: r[k] for k in ("design", "signal", "unit", "onset", "rate", "at_onset", "td_s", "base_td_s", "k_onset", "k_end",
                                         "k_base_end", "max_phi_over_k", "other_units_onsets", "other_units_onsets_base", "added", "curve_moved", "injected") if k in r}
                      for r in sorted(res, key=lambda r: (r["design"], r["signal"], r["rate"], r["unit"], r["onset"]))]}
    json.dump(summ, open(os.path.join(od, "summary.json"), "w"), indent=1, default=X.jdefault)
    print("\n".join(rep))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["run", "report"])
    ap.add_argument("--out", default=os.path.join(X.ROOT, "sigphi", "tests", "out", "explore-16"))
    ap.add_argument("--config", default=os.path.join(X.ROOT, "killtest", "config", "confirm.yaml"))
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--designs", default=",".join(DESIGNS))
    ap.add_argument("--name", default="results", help="results (the full run) or recount (a second run of some designs)")
    a = ap.parse_args()
    {"run": run, "report": report}[a.stage](a)


if __name__ == "__main__":
    main()
