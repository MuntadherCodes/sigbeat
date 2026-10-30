#!/usr/bin/env python3
"""Export small ktlib fixtures for the Java core's unit tests (SPEC.md 7.1): fields, curves, CUSUM paths, peer
transform and link fields, computed by killtest/ktlib on the confirmatory archive with the frozen model.

Run from the repository root with the kill-test venv:
    killtest/.venv/bin/python sigphi/tests/make_fixtures.py
Writes sigphi/core/src/test/resources/fixtures/*.json (read-only use of ktlib and the archive; nothing under
killtest/ is changed).
"""
from __future__ import annotations

import json
import math
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "killtest"))
from ktlib import config as KC  # noqa: E402
from ktlib.analysis import checks as C  # noqa: E402
from ktlib.analysis import cusum as K  # noqa: E402
from ktlib.analysis import fields as FD  # noqa: E402
from ktlib.analysis.curves import Curve  # noqa: E402

WORK = os.path.join(ROOT, "killtest", "results", "confirm", "work")
OUT = os.path.join(ROOT, "sigphi", "core", "src", "test", "resources", "fixtures")
cfg = KC.load(os.path.join(ROOT, "killtest", "config", "confirm.yaml"))
model = json.load(open(os.path.join(WORK, "frozen", "model.json")))
ARM = "dedicated"
DAY = 7
LN10 = math.log(10.0)

NODE_INPUTS = ["g", "dt", "ok", "clk_tck", "req", "x_req", "x_net", "bin", "day", "fa_set", "usable",
               "d_proc_ut", "d_proc_st", "d_thr_all_wait",
               "d_cpu_user", "d_cpu_nice", "d_cpu_sys", "d_cpu_steal", "d_vm_pgmajfault", "d_vm_pswpin",
               "d_dm_reads", "d_dm_writes", "d_dm_rms", "d_dm_wms", "d_dm_rsect", "d_dm_wsect",
               "d_sl_reads", "d_sl_writes", "d_sl_rms", "d_sl_wms", "d_sl_rsect", "d_sl_wsect",
               "d_net_rx_pkts", "d_net_tx_pkts", "d_net_rx_errs", "d_net_tx_errs", "d_net_rx_drop", "d_net_tx_drop",
               "d_tcp_retrans", "d_tcp_outsegs"]
NODE_FIELDS = {"F2": FD.f2_primary, "F3": FD.f3_primary, "F4": FD.f4_primary, "F5": FD.f5_primary,
               "F7": FD.f7_primary, "D7": FD.d7_primary, "F10": FD.f10_primary, "F11": FD.f11_primary}
VARIANTS = {"F2": "peer", "F3": "peer", "F7": "peer", "D7": "peer", "F4": "primary", "F5": "primary",
            "F10": "primary", "F11": "primary", "LINK": "primary", "LINKR": "primary"}


def clean(o):
    """JSON with NaN -> null, numpy scalars -> python."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, np.ndarray)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return None if not np.isfinite(o) else float(o)
    return o


def col(df, c):
    return df[c].to_numpy(float) if c in df else np.full(len(df), np.nan)


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    ad = C.ArmData(WORK, cfg, ARM, days=[DAY])

    # ---------------------------------------------------------------- fields (node): 100 FA rows per node
    fields = {"cfg": {"min_req_per_interval": cfg["analysis"]["min_req_per_interval"],
                      "min_ios_per_interval": cfg["analysis"]["min_ios_per_interval"]}, "nodes": {}}
    for node, iv in ad.iv.items():
        rows = iv[iv["fa_set"]].sort_values("g").head(100)
        entry = {"inputs": {c: clean(col(rows, c)) for c in NODE_INPUTS if c in rows}, "fields": {}}
        for fid, fn in NODE_FIELDS.items():
            P = fn(rows, cfg)
            entry["fields"][fid] = {c: clean(P[c].to_numpy(float) if c != "valid" else P[c].to_numpy(bool))
                                    for c in P.columns}
        fields["nodes"][node] = entry
    json.dump(fields, open(os.path.join(OUT, "fields.json"), "w"), separators=(",", ":"))

    # ---------------------------------------------------------------- link fields: 100 rows of three links
    lk = ad.lk
    links = {"units": {}}
    for unit in ["d01>d02", "d03>d05", "d06>d01"]:
        m, t = unit.split(">")
        rows = lk[(lk["monitor"] == m) & (lk["target"] == t) & lk["fa_set"].astype(bool)].sort_values("g").head(100)
        e = {"inputs": {c: clean(col(rows, c)) for c in ["g", "rtt_ms", "d_retrans", "d_segs", "x_target", "bin", "day"]}}
        e["inputs"]["ok_target"] = clean(rows["ok_target"].to_numpy(bool))
        for fid, fn in (("LINK", FD.link_rtt), ("LINKR", FD.link_retrans)):
            P = fn(rows, cfg)
            e[fid] = {c: clean(P[c].to_numpy(float) if c != "valid" else P[c].to_numpy(bool)) for c in P.columns}
        links["units"][unit] = e
    json.dump(links, open(os.path.join(OUT, "links.json"), "w"), separators=(",", ":"))

    # ---------------------------------------------------------------- curves: predictions of the frozen curves
    curves = {"fields": {}}
    rng = np.random.default_rng(20261031)
    for fid, vname in VARIANTS.items():
        pm = model["arms"][ARM][fid]["parts"][fid]
        units = list(pm["units"])[:6]
        curves["fields"][fid] = {"kind": pm["kind"], "units": {}}
        for u in units:
            cd = pm["units"][u]["curve"]
            c = Curve.from_dict(cd)
            lnx = np.concatenate([np.linspace(c.lo - 0.3, c.hi + 0.3, 40), rng.uniform(c.lo, c.hi, 20)])
            z = rng.normal(c.zref, 0.5, len(lnx)) if pm["kind"] == "cont" else None
            out = {"curve": cd, "lnx": clean(lnx), "in_range": clean(c.in_range(lnx)), "base": clean(c.base(lnx)),
                   "offset": clean(c.offset(lnx)), "slope": clean(c.slope(lnx))}
            if pm["kind"] == "cont":
                out["z"] = clean(z)
                out["predict"] = clean(c.predict(lnx, z))
                out["predict_noz"] = clean(c.predict(lnx, None))
                e = rng.normal(0, 0.3, len(lnx))
                bins = rng.integers(-1, 11, len(lnx))
                out["wins_e"], out["wins_bins"], out["winsorise"] = clean(e), clean(bins), clean(c.winsorise(e, bins))
            else:
                out["predict"] = clean(c.predict(lnx))
            curves["fields"][fid]["units"][u] = out
    json.dump(curves, open(os.path.join(OUT, "curves.json"), "w"), separators=(",", ":"))

    # ---------------------------------------------------------------- cusum paths and peer transform, day 7
    cus = {"units": {}}
    peer = {}
    for fid in ["F2", "F7", "F11", "F4"]:
        vname = VARIANTS[fid]
        v = next(x for x in FD.registry()[fid] if x.name == vname)
        part = v.parts[0]
        pm = model["arms"][ARM][fid]["parts"][part.name]
        F = C.part_frame(ad, v, part)
        ps = C.PartSet(F, v.kind, cfg, [], [DAY], peer=v.peer, scope=v.scope, floor_rate=pm["floor_rate"])
        for u in ps.units:
            ps.point[u] = Curve.from_dict(pm["units"][u]["curve"])
        E_raw = {}
        for u, U in ps.units.items():
            c = ps.point[u]
            if v.kind == "cont":
                pred = c.predict(U.lnx, U.z)
                E_raw[u] = np.where(U.valid, U.y - pred, np.nan)
            else:
                E_raw[u] = np.where(U.valid, c.predict(U.lnx) * U.w, np.nan)
        E = ps.residuals(ps.point, winsorise=False)
        for u in list(ps.units)[:2]:
            U = ps.units[u]
            m = K.model_from_dict(pm["units"][u]["model"])
            n = 600
            ell = C.unit_series(ps, E, u, None, m)[:n]
            path = K.cusum_path(ell)
            phi = path / LN10
            k = m.h / LN10
            entry = {"field": fid, "kind": v.kind, "peer": bool(v.peer), "model": pm["units"][u]["model"],
                     "g": clean(U.g[:n]), "bin": clean(U.bin[:n]), "valid": clean(U.valid[:n]), "lnx": clean(U.lnx[:n]),
                     "e": clean(E[u][:n]), "ell": clean(ell), "G": clean(path), "phi": clean(phi), "k": k,
                     "alarms_k": clean(K.excursions(phi, k)), "exc2": clean(K.excursions(phi, 2.0)),
                     "exc3": clean(K.excursions(phi, 3.0))}
            if v.kind == "cont":
                entry["y"], entry["z"] = clean(U.y[:n]), clean(U.z[:n]) if U.z is not None else None
            else:
                entry["n"], entry["w"] = clean(U.n[:n]), clean(U.w[:n])
            cus["units"][f"{fid}/{u}"] = entry
        if v.peer:
            n = 400
            peer[fid] = {"peer_min": ps.peer_min,
                         "units": {u: {"g": clean(ps.units[u].g[:n]), "e": clean(E_raw[u][:n]), "e_rel": clean(E[u][:n])}
                                   for u in ps.units}}
    json.dump(cus, open(os.path.join(OUT, "cusum.json"), "w"), separators=(",", ":"))
    json.dump(peer, open(os.path.join(OUT, "peer.json"), "w"), separators=(",", ":"))

    # ---------------------------------------------------------------- count increments table (A, B) for the NB branch
    ci = []
    for mu0, r0, size in [(6.4, 3.0, 9.04), (0.1, 3.0, float("inf")), (8600.0, 3.0, 7.17), (0.28, 3.0, float("inf"))]:
        A, B = K.count_increment(np.array([mu0]), r0, size)
        ci.append({"mu0": mu0, "r0": r0, "size": None if not np.isfinite(size) else size, "A": float(A[0]), "B": float(B[0])})
    json.dump({"cases": ci}, open(os.path.join(OUT, "count_increment.json"), "w"), separators=(",", ":"))

    for f in sorted(os.listdir(OUT)):
        print(f, os.path.getsize(os.path.join(OUT, f)), "bytes")


if __name__ == "__main__":
    main()
