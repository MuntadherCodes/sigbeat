"""EXPLORATORY (Q5 part 3). Memory and disk-contention candidates M1-M7, D1-D8 (defined in explore/LOG.md, 11:42),
each built the A way (q2_lib.freeze_like: curve day 3, models/references day 4, h = 1.27 h0, curves days 3-4) and
judged with the frozen judge_field (training [3, 4], tests [5-7]); then the shift of each in the day-8 mem and disk
episodes with the frozen stages._fault_field on the faulted node. The candidates enter as extra registry entries in
this process only. Needs tables/q5_raw.csv.gz (q5_raw.py).
Run from killtest/:  .venv/bin/python results/killtest/explore/q5_candidates.py <arm>
Resume:              ... q5_candidates.py <arm> <first unsaved candidate>  (keeps the saved rows of the ones before it)
Check:               Q5_OUT=<dir> ... q5_candidates.py <arm> <first> <last>  (writes to <dir>, stops after <last>)
Rerun some:          Q5_ONLY=<cid>,<cid> ... q5_candidates.py <arm>  (replaces their rows, keeps every other candidate's)
"""
from __future__ import annotations

import json
import os
import sys
import time
from functools import lru_cache

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import q2_lib as L                                    # noqa: E402  (patches checks.PartSet / part_frame)
import q2_burnin as B                                 # noqa: E402
from q2_burnin import dump                            # noqa: E402
from ktlib import config as KC                       # noqa: E402
from ktlib.analysis import checks as C               # noqa: E402
from ktlib.analysis import cusum as K                # noqa: E402
from ktlib.analysis import fields as FD              # noqa: E402
from ktlib.analysis import stages as ST              # noqa: E402
from ktlib.analysis.curves import Curve              # noqa: E402

W = "results/killtest/work"
T = "results/killtest/explore/tables"
OUT = os.environ.get("Q5_OUT", T)                     # where results are written (check run: elsewhere)
B.T = OUT                                             # dump() writes to q2_burnin.T
# Memory (LOG.md, 2026-10-10 14:40): the count chains' tables are memoised in a process-wide lru_cache of 4096; for
# M5 they reach 49 MB each and 10.4 GB in all, so two arms, or M5 then M6 in one process, exhaust the container.
# Same function, smaller cache, cleared after each candidate: memoisation only, no number changes.
K._count_table_cached = lru_cache(maxsize=64)(K._count_table)
RAW = pd.read_csv(os.path.join(T, "q5_raw.csv.gz")).set_index(["node", "g"])
DISK = ["reads", "rmerged", "rsect", "rms", "writes", "wmerged", "wsect", "wms", "inflight", "ioms", "wtime"]


def raw(iv, col):
    key = pd.MultiIndex.from_arrays([iv["node"].astype(str), iv["g"].astype(np.int64)])
    return pd.Series(RAW[col].reindex(key).to_numpy(float), index=iv.index)


def per_req(P_us):
    return lambda iv, cfg: FD._cont(P_us / 1e6 / iv["req"], iv["x_req"], FD._reqok(iv, cfg))


def m1(iv, cfg): return per_req(FD._col(iv, "d_psi_mem_some"))(iv, cfg)
def m2(iv, cfg): return per_req(FD._col(iv, "d_psi_mem_full"))(iv, cfg)
def m3(iv, cfg): return per_req(FD._col(iv, "d_cg_mem_some_us"))(iv, cfg)
def m4(iv, cfg): return per_req(raw(iv, "cg_mem_full_us"))(iv, cfg)


def m5(iv, cfg):
    n = FD._col(iv, "d_vm_pgscan_kswapd") + FD._col(iv, "d_vm_pgscan_direct")
    return FD._count(n, iv["req"], iv["x_req"], FD._reqok(iv, cfg))


def m7(iv, cfg):
    return FD._count(FD._col(iv, "d_cg_ws_ref_file"), iv["local_reads"], iv["x_req"], FD._reqok(iv, cfg))


def d1(iv, cfg): return per_req(FD._col(iv, "d_psi_io_some"))(iv, cfg)
def d2(iv, cfg): return per_req(FD._col(iv, "d_psi_io_full"))(iv, cfg)
def d3(iv, cfg): return per_req(raw(iv, "cg_io_some_us"))(iv, cfg)
def d4(iv, cfg): return per_req(raw(iv, "cg_io_full_us"))(iv, cfg)


def _inflight(iv, cfg, pre, get):
    ios = get("reads") + get("writes")
    ok = iv["ok"].astype(bool) & (ios >= cfg["analysis"]["min_ios_per_interval"])
    return FD._cont(get("wtime") / (iv["dt"] * 1000.0), ios / iv["dt"], ok)


def d6(iv, cfg):
    return _inflight(iv, cfg, "sl", lambda c: FD._col(iv, f"d_sl_{c}"))


def _vda(iv):
    v = iv.copy()
    for c in DISK:
        v[f"d_vda_{c}"] = raw(iv, f"vda_{c}")
    return v


def d7(iv, cfg): return FD._disk(_vda(iv), cfg, "vda", "rw")


def d8(iv, cfg):
    return _inflight(iv, cfg, "vda", lambda c: raw(iv, f"vda_{c}"))


CANDS = {"M1": ("cont", m1), "M2": ("cont", m2), "M3": ("cont", m3), "M4": ("cont", m4), "M5": ("count", m5),
         "M6": ("count", FD.f5_filerefault), "M7": ("count", m7),
         "D1": ("cont", d1), "D2": ("cont", d2), "D3": ("cont", d3), "D4": ("cont", d4),
         "D5": ("cont", FD.f7_slave), "D6": ("cont", d6), "D7": ("cont", d7), "D8": ("cont", d8)}
_ORIG_REG = ST.registry


def _registry():
    r = dict(_ORIG_REG())
    for cid, (kind, fn) in CANDS.items():
        r[cid] = [FD.Variant(cid, "primary", [FD.Part(cid, kind, fn)], order=0)]
    return r


ST.registry = _registry
ST.CUSUM_FIELDS = list(CANDS)


def summary(arm, cid, r):
    p = list(r["parts"].values())[0] if r.get("parts") else {}
    b, cn, n, f, d = (p.get(k, {}) for k in ("bias", "counts", "noise", "fa", "detection"))
    med = d.get("median_s") or {}
    return {"arm": arm, "cand": cid, "kind": CANDS[cid][0], "verdict": r["verdict"], "reasons": "; ".join(r.get("reasons", [])),
            "coverage": p.get("coverage"), "bias": b.get("status"), "bias_pooled_max_D0": b.get("max_abs_pooled_D0"),
            "bias_node_max_D0": b.get("max_abs_node_D0"), "bias_killed_cells": len(b.get("killed_cells", [])) if b else None,
            "counts": cn.get("status"), "counts_R": cn.get("ratio"), "counts_lo": cn.get("lo"), "counts_hi": cn.get("hi"),
            "noise": n.get("status"), "noise_ratio": n.get("ratio"), "fa": f.get("status"), "fa_ratio_k2": f.get("ratio_k2"),
            "fa_implied_at_kill": f.get("implied_factor_at_kill_threshold"), "detection": d.get("status"),
            "det_median_25": med.get(0.25, med.get("0.25")), "det_median_50": med.get(0.5, med.get("0.5"))}


def fault_shifts(cfg, arm, am, d0):
    a = cfg["analysis"]["real_faults"]
    z = float(stats.norm.ppf(a["ci_one_sided"]))
    eps = [json.loads(x) for x in open("results/killtest/faults/faults.jsonl", encoding="utf-8") if x.strip()]
    eps = [e for e in eps if e.get("event") == "episode" and e.get("fault_start") and e.get("fault_end")
           and int(e.get("day", 8)) == 8 and e.get("arm") == arm and e.get("fault") in ("mem", "disk")]
    L.STATE["train_override"] = [3, 4]
    ad = C.ArmData(W, cfg, arm, days=[3, 4, 8])
    rows = []
    for cid in CANDS:
        fm = am.get(cid)
        if not fm or fm["variant"] is None:
            continue
        v = ST._variant(cid, fm["variant"])
        part = v.parts[0]
        pm = fm["parts"].get(part.name)
        if not pm or not pm["units"]:
            continue
        F = C.part_frame(ad, v, part, fm.get("coef"))
        ps = C.PartSet(F, v.kind, cfg, [2, 3], [8], peer=False, scope="node", floor_rate=pm.get("floor_rate", 0.0))
        for u in list(ps.units):
            if u in pm["units"]:
                ps.point[u] = Curve.from_dict(pm["units"][u]["curve"])
        E = ps.residuals(ps.point, winsorise=False)
        models = {u: K.model_from_dict(d["model"]) for u, d in pm["units"].items()}
        for ep in eps:
            if ep["node"] not in ps.units:
                continue
            win = ST._episode_windows(ep, cfg)
            r = ST._fault_field(ps, E, models, [ep["node"]], fm["knee"], win, v.kind, cfg, z, d0)
            rows.append({"arm": arm, "cand": cid, "kind": v.kind, "n": ep["n"], "fault": ep["fault"],
                         "level_pct": ep["level_pct"], "node": ep["node"], "gate_flagged": ep.get("gate_flagged"),
                         "shift_D0": r.get("shift_D0"), "lb_D0": r.get("lb_D0"), "rate_ratio": r.get("rate_ratio"),
                         "rate_ratio_lb": r.get("rate_ratio_lb"),
                         "n_base": (r.get("per_unit", {}).get(ep["node"], {}) or {}).get("n_base"),
                         "n_fault": (r.get("per_unit", {}).get(ep["node"], {}) or {}).get("n_fault"),
                         "td_s": r["td_s"][0] if r.get("td_s") else None})
    L.STATE["train_override"] = None
    return rows


def _peak_reset():
    # VmHWM (peak resident memory) restarts from the current RSS, so each candidate reports its own peak
    try:
        with open("/proc/self/clear_refs", "w") as f:
            f.write("5")
    except OSError:
        pass


def _peak_gb():
    with open("/proc/self/status") as f:
        return [int(x.split()[1]) / 1e6 for x in f if x.startswith(("VmHWM", "VmRSS"))]


def _ordered(rows):
    # candidates in CANDS order; a candidate's own rows keep their order (stable sort)
    return sorted(rows, key=lambda x: list(CANDS).index(x["cand"]))


def main(arm, start=None, last=None):
    # One candidate at a time (rerun after run 20, LOG.md 13:35): each candidate's model, checks and day-8 shifts
    # are written as soon as it is done. freeze_like builds each field on its own and judge seeds its rng per field,
    # so the results are those of the all-at-once version.
    # start (resume after the run-24 stop, LOG.md 14:04): skip the candidates before it and keep their saved rows.
    # last (check run, LOG.md 14:40): stop after this candidate. Results go to OUT (default: tables/).
    # Q5_ONLY (rerun after the q5_raw.py reader correction, LOG.md 16:00): only these candidates; the saved rows of
    # all others are kept. Rows are written in CANDS order, as a full run writes them.
    cfg = KC.load(None)
    d0 = ST.delta0(cfg)
    choice = {"arms": {arm: {cid: {"variant": "primary", "knee": None} for cid in CANDS}}}
    t0 = time.time()
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 300)
    S, R = [], []
    todo = list(CANDS)
    only = [c for c in os.environ.get("Q5_ONLY", "").split(",") if c]
    assert all(c in CANDS for c in only), only
    if start or only:
        done = [c for c in todo if c not in only] if only else todo[:todo.index(start)]
        # round_trip: the default parser can change a float's last digit, and these rows are written back out.
        # Only blank cells are missing: by default pandas also reads the text "n/a" (a count candidate's detection
        # status) as missing and writes it back blank (LOG.md 14:40).
        def saved(k):
            d = pd.read_csv(os.path.join(T, f"q5_cand_{k}_{arm}.csv"), float_precision="round_trip",
                            keep_default_na=False, na_values=[""])
            return [r for r in d.to_dict("records") if r["cand"] in done]
        S, R = saved("checks"), saved("day8")
        todo = only if only else todo[len(done):]
        what = f"rerunning {only}" if only else f"resuming at {start}"
        print(f"{arm}: {what}; kept {len(S)} check rows and {len(R)} day-8 rows of {done}", flush=True)
    if last:
        todo = todo[:todo.index(last) + 1]
    for cid in todo:
        _peak_reset()
        ST.CUSUM_FIELDS = [cid]
        am = L.freeze_like(W, cfg, arm, choice, [3, 4], 3, 4, [3, 4])
        print(f"{arm} {cid}: built ({bool(am[cid]['parts'])}) at {time.time() - t0:.0f}s", flush=True)
        out = L.judge(W, cfg, arm, am, [3, 4, 5, 6, 7], [3, 4], [5, 6, 7], fields=[cid])
        dump(f"q5_cand_{arm}_{cid}.json", {"model": am, "result": out["fields"]})
        if cid in out["fields"]:
            S.append(summary(arm, cid, out["fields"][cid]))
            S = _ordered(S)
            pd.DataFrame(S).to_csv(os.path.join(OUT, f"q5_cand_checks_{arm}.csv"), index=False)
        r = fault_shifts(cfg, arm, am, d0)
        R = _ordered(R + r)
        pd.DataFrame(R).to_csv(os.path.join(OUT, f"q5_cand_day8_{arm}.csv"), index=False)
        mine = [x for x in S if x["cand"] == cid]
        if mine:
            print(pd.DataFrame(mine).round(3).to_string(index=False))
        print(pd.DataFrame(r).round(3).to_string(index=False))
        ci = K._count_table_cached.cache_info()
        hwm, rss = _peak_gb()
        print(f"{arm} {cid}: done at {time.time() - t0:.0f}s; peak memory {hwm:.2f} GB (VmHWM), now {rss:.2f} GB; "
              f"count tables {ci.misses} built, {ci.hits} reused", flush=True)
        K._count_table_cached.cache_clear()
    ST.CUSUM_FIELDS = list(CANDS)
    print(f"{arm} done in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None, sys.argv[3] if len(sys.argv) > 3 else None)
