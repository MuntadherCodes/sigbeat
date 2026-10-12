"""EXPLORATORY design calculation (A10 section 13 item 3). Power of the bias go line for a perfectly stable
peer-relative field on six nodes, from the kill test's dedicated-arm noise under model A. Uses noise estimates
only; no verdict, threshold or fault number is computed.

Inputs, per field (F3, F7), from model A's final curves (q2_model_A_dedicated.json, days 3-4) and test days 5-7,
computed the way the frozen judge_field computes them (winsorised residuals of the primary):
  sig_bin  pooled within-bin residual SD (checks.pooled_sd); checked equal to q2_result_A_dedicated.json noise.sd_bin
  rho      mean of the per-unit lag-1 AR coefficients (cusum.fit_ar1), as stages.stage_power does
  rows     usable rows per node and bin per test day (checks.row_counts('test') / 3)
  r_nodes  mean pairwise correlation of 7-minute segment means (checks.node_correlation)
For F3 the same is also computed on the peer-relative residuals (variant 'peer', mean of 2 peers).

The simulation is the pre-registered sample-size rule's oc.bias_pass_prob, called as stages.stage_power calls
it (n_train = 2 training days of rows, n_test = k days of rows, ci 0.90, go lines 0.10/0.15 D0, oc_reps), with
nodes = 6 and peer = True (A5's per-node interval rule on peer-differenced errors).
  A (main):        the primary's sig, rho and r_nodes; the function does the peer differencing itself.
  B (sensitivity): F3 only, the measured peer-relative SD with 2 peers converted to an independent per-node SD,
                   sig_ind = sd_peer / sqrt(1 + 1/2), r_nodes = 0, rho of the peer residuals.
  C (cross-check): A with nodes = 3, k = 3, the configuration of EXPLORE-04's oc.bias_pass_prob = 0.0.
Run from killtest/:  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python results/killtest/explore/q6_power.py
"""
from __future__ import annotations

import os

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import json  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, os.getcwd())
from ktlib import config as KC                       # noqa: E402
from ktlib.analysis import checks as C               # noqa: E402
from ktlib.analysis import cusum as K                # noqa: E402
from ktlib.analysis import oc as OC                  # noqa: E402
from ktlib.analysis import stages as ST              # noqa: E402
from ktlib.analysis.curves import Curve              # noqa: E402

W = "results/killtest/work"
T = "results/killtest/explore/tables"
ARM = "dedicated"
TRAIN, TEST = [3, 4], [5, 6, 7]
KS = list(range(1, 9))


def inputs(ad, cfg, model, fid, peer):
    v = ST._variant(fid, "peer" if peer else "primary")
    part = v.parts[0]
    F = C.part_frame(ad, v, part, None)
    ps = C.PartSet(F, "cont", cfg, TRAIN, TEST, peer=peer, scope=v.scope)
    units = model[fid]["parts"][part.name]["units"]
    for u in list(ps.units):
        ps.point[u] = Curve.from_dict(units[u]["curve"])
    E = ps.residuals(ps.point)
    sd_all, sd_bin = C.pooled_sd(E, ps)
    rhos = [K.fit_ar1(E[u], np.isfinite(E[u]), ps.units[u].g) for u in ps.units]
    rows = ps.row_counts("test", E) / len(TEST)
    rx = ps.node_correlation(E)
    sig = np.array([sd_bin.get(b, np.nan) for b in range(ps.n_bins)])
    return {"sd": sd_all, "sig_bin": sig.tolist(), "rho_units": rhos, "rho": float(np.nanmean(rhos)),
            "rows_per_day": rows.tolist(), "r_nodes": rx}


def probs(cfg, sig, rho, rows, r_nodes, nodes, ks):
    a, D0 = cfg["analysis"], ST.delta0(cfg)
    rows = np.asarray(rows, float)
    return {k: OC.bias_pass_prob(sig, rho, 2 * rows, k * rows, nodes=nodes, ci=a["bias"]["ci"],
                                 go_pooled=a["bias"]["go_pooled"], go_node=a["bias"]["go_node"], delta0=D0,
                                 reps=int(a["power"]["oc_reps"]), r_nodes=r_nodes, peer=True) for k in ks}


def main():
    t0 = time.time()
    cfg = KC.load(None)
    model = json.load(open(os.path.join(T, "q2_model_A_dedicated.json")))
    resA = json.load(open(os.path.join(T, "q2_result_A_dedicated.json")))["fields"]
    ad = C.ArmData(W, cfg, ARM, days=TRAIN + TEST)
    out, rows = {"arm": ARM, "train": TRAIN, "test": TEST, "nodes": 6, "peer_rule": "node_interval (A5)"}, []
    for fid in ("F3", "F7"):
        x = inputs(ad, cfg, model, fid, peer=False)
        ref = resA[fid]["parts"][fid]["noise"]["sd_bin"]
        x["sd_bin_matches_q2"] = bool(np.allclose([ref[str(b)] for b in range(len(x["sig_bin"]))], x["sig_bin"],
                                                  rtol=1e-9, equal_nan=True))
        x["A"] = probs(cfg, x["sig_bin"], x["rho"], x["rows_per_day"], x["r_nodes"], 6, KS)
        x["C_nodes3_k3"] = probs(cfg, x["sig_bin"], x["rho"], x["rows_per_day"], x["r_nodes"], 3, [3])[3]
        out[fid] = x
        for k, p in x["A"].items():
            rows.append({"field": fid, "case": "A: primary noise, 6 nodes, peer rule", "k": k, "pass_prob": p})
        print(f"{fid}: sd {x['sd']:.4f} rho {x['rho']:.3f} r_nodes {x['r_nodes']:.3f} "
              f"sd_bin matches q2: {x['sd_bin_matches_q2']} A {x['A']} C {x['C_nodes3_k3']}", flush=True)
    xp = inputs(ad, cfg, {"F3": json.load(open(os.path.join(T, "q4_peer_dedicated.json")))["model"]["F3"]},
                "F3", peer=True)
    sig_ind = (np.asarray(xp["sig_bin"]) / math.sqrt(1.0 + 1.0 / 2.0)).tolist()
    xp["B"] = probs(cfg, sig_ind, xp["rho"], xp["rows_per_day"], 0.0, 6, KS)
    out["F3_peer_measured"] = xp
    for k, p in xp["B"].items():
        rows.append({"field": "F3", "case": "B: measured F3-rel noise, 6 nodes, peer rule", "k": k, "pass_prob": p})
    print(f"F3-rel: sd {xp['sd']:.4f} rho {xp['rho']:.3f} B {xp['B']}", flush=True)
    with open(os.path.join(T, "q6_power.json"), "w") as f:
        json.dump(out, f, indent=1, default=float)
    pd.DataFrame(rows).to_csv(os.path.join(T, "q6_power.csv"), index=False)
    print(f"done in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
