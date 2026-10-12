"""Pre-registered field definitions (kill-test plan, section "Measurements").

Each field has a primary definition (the proposal's) and at most three alternatives, fixed before day 2.
Continuous fields give y = ln P against ln x (optionally a covariate z); count fields give a count n with an
exposure w against ln x. Every CUSUM is one-sided in the fault direction (P or the rate goes up).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

NAN = np.nan


@dataclass
class Part:
    name: str
    kind: str                                   # cont | count
    fn: Callable[[pd.DataFrame, dict], pd.DataFrame]


@dataclass
class Variant:
    fid: str
    name: str
    parts: list[Part]
    scope: str = "node"                         # node | link
    knee: bool = False
    peer: bool = False                          # peer-relative residuals of the primary
    needs_fit: bool = False                     # cost model fitted on training data
    order: int = 0                              # pre-registered order of alternatives

    @property
    def key(self) -> str:
        return f"{self.fid}.{self.name}"

    @property
    def kind(self) -> str:
        return self.parts[0].kind


def _col(iv: pd.DataFrame, c: str) -> pd.Series:
    return iv[c] if c in iv else pd.Series(NAN, index=iv.index)


def _cont(P: pd.Series, x: pd.Series, ok: pd.Series, z: pd.Series | None = None) -> pd.DataFrame:
    P = P.astype(float)
    x = x.astype(float)
    valid = ok & (P > 0) & np.isfinite(P) & (x > 0) & np.isfinite(x)
    out = pd.DataFrame({"y": np.log(P.where(valid)), "lnx": np.log(x.where(valid))}, index=P.index)
    out["z"] = z.astype(float).where(valid) if z is not None else NAN
    if z is not None:
        valid = valid & np.isfinite(out["z"])
    out["valid"] = valid
    return out


def _count(n: pd.Series, w: pd.Series, x: pd.Series, ok: pd.Series) -> pd.DataFrame:
    n = n.astype(float)
    w = w.astype(float)
    x = x.astype(float)
    valid = ok & np.isfinite(n) & (n >= 0) & np.isfinite(w) & (w > 0) & (x > 0) & np.isfinite(x)
    return pd.DataFrame({"n": n.where(valid), "w": w.where(valid), "lnx": np.log(x.where(valid)), "valid": valid},
                        index=n.index)


def _reqok(iv, cfg):
    return iv["ok"].astype(bool) & (iv["req"] >= cfg["analysis"]["min_req_per_interval"])


# ---------------------------------------------------------------- node fields
def f2_primary(iv, cfg):
    cpu = (_col(iv, "d_proc_ut") + _col(iv, "d_proc_st")) / iv["clk_tck"]
    return _cont(cpu / iv["req"], iv["x_req"], _reqok(iv, cfg))


def f2_reqthreads(iv, cfg):
    cpu = (_col(iv, "d_thr_request_ut") + _col(iv, "d_thr_request_st")) / iv["clk_tck"]
    return _cont(cpu / iv["req"], iv["x_req"], _reqok(iv, cfg))


def f2_costmodel(iv, cfg, coef=None):
    cpu = (_col(iv, "d_proc_ut") + _col(iv, "d_proc_st")) / iv["clk_tck"]
    X = costmodel_design(iv)
    if coef is None:
        coef = np.ones(X.shape[1])
    work = X.to_numpy(float) @ np.asarray(coef, float)
    return _cont(cpu / pd.Series(work, index=iv.index), iv["x_req"], _reqok(iv, cfg))


def costmodel_design(iv: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"local_reads": _col(iv, "d_j_tbl_read_count"),
                         "local_writes": _col(iv, "d_j_tbl_write_count"),
                         "coordinated": _col(iv, "d_j_cr_read_count") + _col(iv, "d_j_cr_write_count"),
                         "compacted_mb": _col(iv, "d_j_cp_bytes") / 1e6}, index=iv.index).fillna(0.0)


def fit_costmodel(iv: pd.DataFrame, cfg: dict) -> list[float]:
    """Non-negative least squares: CPU seconds = a*reads + b*writes + c*coordinated + d*MB compacted."""
    from scipy.optimize import nnls
    m = _reqok(iv, cfg) & iv["usable"].astype(bool)
    X = costmodel_design(iv[m]).to_numpy(float)
    y = ((_col(iv, "d_proc_ut") + _col(iv, "d_proc_st")) / iv["clk_tck"])[m].to_numpy(float)
    keep = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    if keep.sum() < 20:
        return [1.0, 1.0, 1.0, 0.0]
    scale = X[keep].std(axis=0) + 1e-12
    coef, _ = nnls(X[keep] / scale, y[keep])
    coef = coef / scale
    if not np.any(coef[:3] > 0):
        coef[:3] = 1.0
    return [float(c) for c in coef]


def f3_primary(iv, cfg):
    return _cont(_col(iv, "d_thr_all_wait") / 1e9 / iv["req"], iv["x_req"], _reqok(iv, cfg))


def f3_reqthreads(iv, cfg):
    return _cont(_col(iv, "d_thr_request_wait") / 1e9 / iv["req"], iv["x_req"], _reqok(iv, cfg))


def f3_cgpsi(iv, cfg):
    return _cont(_col(iv, "d_cg_cpu_some_us") / 1e6 / iv["req"], iv["x_req"], _reqok(iv, cfg))


def f4_primary(iv, cfg):
    w = _col(iv, "d_cpu_user") + _col(iv, "d_cpu_nice") + _col(iv, "d_cpu_sys") + _col(iv, "d_cpu_steal")
    return _count(_col(iv, "d_cpu_steal"), w, iv["x_req"], _reqok(iv, cfg))


def f4_perreq(iv, cfg):
    return _count(_col(iv, "d_cpu_steal"), iv["req"], iv["x_req"], _reqok(iv, cfg))


def f5_primary(iv, cfg):
    return _count(_col(iv, "d_vm_pgmajfault") + _col(iv, "d_vm_pswpin"), iv["req"], iv["x_req"], _reqok(iv, cfg))


def f5_swapanon(iv, cfg):
    return _count(_col(iv, "d_vm_pswpin") + _col(iv, "d_vm_workingset_refault_anon"), iv["req"], iv["x_req"],
                  _reqok(iv, cfg))


def f5_filerefault(iv, cfg):
    return _count(_col(iv, "d_vm_workingset_refault_file"), iv["local_reads"], iv["x_req"], _reqok(iv, cfg))


def f5_cgmajor(iv, cfg):
    return _count(_col(iv, "d_cg_pgmajfault"), iv["local_reads"], iv["x_req"], _reqok(iv, cfg))


def _disk(iv, cfg, pre, which):
    if which == "rw":
        ios = _col(iv, f"d_{pre}_reads") + _col(iv, f"d_{pre}_writes")
        ms = _col(iv, f"d_{pre}_rms") + _col(iv, f"d_{pre}_wms")
        sect = _col(iv, f"d_{pre}_rsect") + _col(iv, f"d_{pre}_wsect")
    elif which == "r":
        ios, ms, sect = _col(iv, f"d_{pre}_reads"), _col(iv, f"d_{pre}_rms"), _col(iv, f"d_{pre}_rsect")
    else:
        ios, ms, sect = _col(iv, f"d_{pre}_writes"), _col(iv, f"d_{pre}_wms"), _col(iv, f"d_{pre}_wsect")
    ok = iv["ok"].astype(bool) & (ios >= cfg["analysis"]["min_ios_per_interval"])
    z = np.log((sect * 512.0 / ios).where(ios > 0))
    # a latency of 0 ms over many I/Os means sub-ms service; floor at 0.01 ms per I/O
    P = (ms / ios).where(ios > 0).clip(lower=0.01)
    return _cont(P, ios / iv["dt"], ok, z)


def f7_primary(iv, cfg):
    return _disk(iv, cfg, "dm", "rw")


def f7_read(iv, cfg):
    return _disk(iv, cfg, "dm", "r")


def f7_write(iv, cfg):
    return _disk(iv, cfg, "dm", "w")


def f7_slave(iv, cfg):
    return _disk(iv, cfg, "sl", "rw")


def d7_primary(iv, cfg):
    """A10 section 3: D7, mean latency per I/O on loop0 (dm-0's only underlying device), as F7's slave alternative."""
    return _disk(iv, cfg, "sl", "rw")


def f10_primary(iv, cfg):
    n = _col(iv, "d_net_rx_drop") + _col(iv, "d_net_tx_drop") + _col(iv, "d_net_rx_errs") + _col(iv, "d_net_tx_errs")
    w = _col(iv, "d_net_rx_pkts") + _col(iv, "d_net_tx_pkts")
    return _count(n, w, iv["x_net"], iv["ok"].astype(bool))


def f11_primary(iv, cfg):
    return _count(_col(iv, "d_tcp_retrans"), _col(iv, "d_tcp_outsegs"), iv["x_net"], iv["ok"].astype(bool))


# ---------------------------------------------------------------- link fields (monitor side)
def link_rtt(lk, cfg):
    """lk: link rows joined with the target's x_net (column x_target) and ok_target."""
    return _cont(lk["rtt_ms"], lk["x_target"], lk["ok_target"].astype(bool))


def link_retrans(lk, cfg):
    return _count(lk["d_retrans"], lk["d_segs"], lk["x_target"], lk["ok_target"].astype(bool))


def registry() -> dict[str, list[Variant]]:
    """Pre-registered fields and the order in which alternatives are tried."""
    return {
        "F2": [Variant("F2", "primary", [Part("F2", "cont", f2_primary)], order=0),
               Variant("F2", "reqthreads", [Part("F2", "cont", f2_reqthreads)], order=1),
               Variant("F2", "costmodel", [Part("F2", "cont", f2_costmodel)], needs_fit=True, order=2),
               Variant("F2", "peer", [Part("F2", "cont", f2_primary)], peer=True, order=3)],
        "F3": [Variant("F3", "primary", [Part("F3", "cont", f3_primary)], knee=True, order=0),
               Variant("F3", "reqthreads", [Part("F3", "cont", f3_reqthreads)], knee=True, order=1),
               Variant("F3", "cgpsi", [Part("F3", "cont", f3_cgpsi)], knee=True, order=2),
               Variant("F3", "peer", [Part("F3", "cont", f3_primary)], knee=True, peer=True, order=3)],
        "F4": [Variant("F4", "primary", [Part("F4", "count", f4_primary)], order=0),
               Variant("F4", "perreq", [Part("F4", "count", f4_perreq)], order=1)],
        "F5": [Variant("F5", "primary", [Part("F5", "count", f5_primary)], order=0),
               Variant("F5", "swapanon", [Part("F5", "count", f5_swapanon)], order=1),
               Variant("F5", "filerefault", [Part("F5", "count", f5_filerefault)], order=2),
               Variant("F5", "cgmajor", [Part("F5", "count", f5_cgmajor)], order=3)],
        "F7": [Variant("F7", "primary", [Part("F7", "cont", f7_primary)], knee=True, order=0),
               Variant("F7", "split", [Part("F7r", "cont", f7_read), Part("F7w", "cont", f7_write)], knee=True, order=1),
               Variant("F7", "slave", [Part("F7", "cont", f7_slave)], knee=True, order=2),
               Variant("F7", "peer", [Part("F7", "cont", f7_primary)], knee=True, peer=True, order=3)],
        # A10 (confirmatory test only; not in the kill test's CUSUM set)
        "D7": [Variant("D7", "primary", [Part("D7", "cont", d7_primary)], knee=True, order=0),
               Variant("D7", "peer", [Part("D7", "cont", d7_primary)], knee=True, peer=True, order=1)],
        "F10": [Variant("F10", "primary", [Part("F10", "count", f10_primary)], order=0)],
        "F11": [Variant("F11", "primary", [Part("F11", "count", f11_primary)], order=0)],
        "LINK": [Variant("LINK", "primary", [Part("LINK", "cont", link_rtt)], scope="link", knee=True, order=0),
                 Variant("LINK", "peer", [Part("LINK", "cont", link_rtt)], scope="link", knee=True, peer=True, order=1)],
        "LINKR": [Variant("LINKR", "primary", [Part("LINKR", "count", link_retrans)], scope="link", order=0)],
    }


CUSUM_FIELDS = ["F2", "F3", "F4", "F5", "F7", "F10", "F11", "LINK", "LINKR"]   # |C| = 9 per pair


def link_frame(links: pd.DataFrame, intervals_by_node: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Join a monitor's link rows with each target's x_net, ok flag, step flags and load bin at the same slot."""
    if links is None or links.empty:
        return pd.DataFrame()
    parts = []
    for target, L in links.groupby("target"):
        T = intervals_by_node.get(target)
        if T is None or T.empty:
            continue
        keep = ["g", "x_net", "ok", "usable", "fa_set", "bin", "day", "seq", "segment", "level_pct", "seg",
                "step_start", "transient", "in_repair", "hot_any", "load_pct", "segkey"]
        J = L.merge(T[[c for c in keep if c in T]].rename(columns={"x_net": "x_target", "ok": "ok_target"}),
                    on="g", how="left")
        parts.append(J)
    if not parts:
        return pd.DataFrame()
    out = pd.concat(parts, ignore_index=True)
    out["ok_target"] = out["ok_target"].fillna(False).astype(bool)
    for c in ("usable", "fa_set"):
        out[c] = out[c].fillna(False).astype(bool) if c in out else False
    for c in ("bin", "segment", "segkey"):
        if c in out:
            out[c] = out[c].fillna(-1).astype("int64")
    return out.sort_values(["target", "g"]).reset_index(drop=True)
