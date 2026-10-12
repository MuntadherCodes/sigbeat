"""Online gate for the day-6 fault episodes: phi of every frozen CUSUM over the last minutes, from the collectors'
/recent buffers (kill-test plan, Fault checks: "It starts once every phi is below 1").

The CUSUMs restart from 0 at the start of the window (900 s by default), so phi measures recent evidence only.
Runs on c0 with the frozen model; without one, the caller falls back to the settle time alone.
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

from .. import collector_client as CC
from ..config import report_only_fields
from . import checks as C
from . import cusum as K
from .curves import Curve
from .fields import registry
from .ingest import assign_bins, derive_basic, link_intervals, records_to_intervals
from .stages import load_model, read_json


def _x100(work: str, node: str) -> float | None:
    p = os.path.join(work, "ingest.json")
    if os.path.exists(p):
        v = read_json(p).get(node, {})
        return v.get("x100")
    return None


def frames_from_recent(cfg: dict, arm: str, hosts: dict, work: str, seconds: int):
    nodes = cfg["arms"][arm]["nodes"]
    port = int(cfg["collector"]["port"])
    ip_to_node = {ip: n for n, ip in hosts.items()}
    iv, links = {}, []
    for n in nodes:
        st = CC.status(hosts[n], port)
        recs = CC.boundary_records(CC.recent(hosts[n], port, seconds))
        hdr = {"clk_tck": 100, "devices": st.get("devices") or {}}
        df = records_to_intervals(recs, hdr, n, cfg["collector"]["iface"])
        if df.empty:
            continue
        df = derive_basic(df)
        df = assign_bins(df, _x100(work, n) or float(df["x_req"].quantile(0.99)), cfg["analysis"]["load_bins_pct"])
        df["day"], df["seq"], df["step_start"] = 6, 0, float(df["t0"].min())
        df["usable"] = df["ok"] & (df["bin"] >= 0)
        df["fa_set"] = df["ok"]
        iv[n] = df
        lk = link_intervals(recs, n, ip_to_node)
        if not lk.empty:
            links.append(lk)
    return iv, (pd.concat(links, ignore_index=True) if links else pd.DataFrame())


def gate_phi(work: str, cfg: dict, arm: str, hosts: dict, seconds: int = 900, target: str | None = None) -> dict:
    model = load_model(work)
    iv, lk = frames_from_recent(cfg, arm, hosts, work, seconds)
    return phi_from_frames(model, cfg, arm, iv, lk, target=target)


def _is_target_unit(u: str, scope: str, target: str) -> bool:
    """A10 section 7: the target node's own CUSUMs, and for link fields the monitors' CUSUMs of links to it."""
    return u == target if scope == "node" else u.endswith(">" + target)


def phi_from_frames(model: dict, cfg: dict, arm: str, iv: dict, lk: pd.DataFrame, target: str | None = None) -> dict:
    """phi of every frozen CUSUM of the arm, or with target only of that node's CUSUMs and the links to it (peer
    fields still use every node's frames)."""
    ad = C.ArmData.from_frames(cfg, arm, iv, lk)
    out = {"arm": arm, "phi": {}, "max_phi": 0.0}
    if target is not None:
        out["target"] = target
    report_only = set(report_only_fields(cfg))
    for fid, fm in model["arms"][arm].items():
        if fm["variant"] is None or fid in report_only:   # undecided at the choice: no CUSUM; report-only: no gate
            continue
        v = next(x for x in registry()[fid] if x.name == fm["variant"])
        for part in v.parts:
            pm = fm["parts"].get(part.name)
            if not pm:
                continue
            F = C.part_frame(ad, v, part, fm.get("coef"))
            if F.empty:
                continue
            ps = C.PartSet(F, v.kind, cfg, [], [6], peer=v.peer, scope=v.scope, floor_rate=pm.get("floor_rate", 0.0))
            for u in list(ps.units):
                if u in pm["units"]:
                    ps.point[u] = Curve.from_dict(pm["units"][u]["curve"])
            E = ps.residuals(ps.point, winsorise=False)
            for u in ps.units:
                if u not in pm["units"] or (target is not None and not _is_target_unit(u, v.scope, target)):
                    continue
                m = K.model_from_dict(pm["units"][u]["model"])
                ell = C.unit_series(ps, E, u, fm["knee"], m)
                path = K.cusum_path(ell)
                phi = float(path[-1] / K.LN10) if len(path) else 0.0
                out["phi"][f"{part.name}/{u}"] = round(phi, 3)
                out["max_phi"] = max(out["max_phi"], phi)
    out["pass"] = out["max_phi"] < float(cfg["faults"]["gate_phi_max"])
    return out
