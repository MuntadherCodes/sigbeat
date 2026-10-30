#!/usr/bin/env python3
"""Compare the Java interval builder's tables (replay-raw --write-intervals) with ktlib's work/intervals and
work/links tables (SPEC.md 2.6, 7.2): the deltas the fields read, dt, ok, req, x_req, x_net, bins, day and the flags.

    killtest/.venv/bin/python sigphi/tests/compare_intervals.py --java sigphi/tests/out/exact \
        --work killtest/results/confirm/work --days 7,8,9,10,11
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

NUM_COLS = ["dt", "req", "x_req", "x_net", "load_pct", "level_pct", "step_start", "clk_tck",
            "d_proc_ut", "d_proc_st", "d_thr_all_wait", "d_cpu_user", "d_cpu_nice", "d_cpu_sys", "d_cpu_steal", "d_cpu_idle",
            "d_vm_pgmajfault", "d_vm_pswpin", "d_dm_reads", "d_dm_writes", "d_dm_rms", "d_dm_wms", "d_dm_rsect", "d_dm_wsect",
            "d_sl_reads", "d_sl_writes", "d_sl_rms", "d_sl_wms", "d_sl_rsect", "d_sl_wsect",
            "d_net_rx_pkts", "d_net_tx_pkts", "d_net_rx_errs", "d_net_tx_errs", "d_net_rx_drop", "d_net_tx_drop",
            "d_tcp_retrans", "d_tcp_outsegs", "d_j_tbl_read_count", "d_j_tbl_write_count", "d_j_cr_read_count", "d_j_cr_write_count",
            "d_j_cp_bytes", "d_psi_cpu_some", "d_cg_usage_us", "mem_avail", "la1", "d_thr_request_wait", "d_self_ut"]
INT_COLS = ["bin", "day", "seq"]
FLAG_COLS = ["ok", "hot", "hot_any", "transient", "excluded", "in_repair", "usable", "fa_set", "idle"]
STR_COLS = ["seg", "mix"]


def flags(s):
    return s.astype(str).str.lower().isin(["true", "1", "1.0"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--java", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--days", default="7,8,9,10,11")
    ap.add_argument("--nodes", default="d01,d02,d03,d04,d05,d06")
    a = ap.parse_args()
    days = [int(d) for d in a.days.split(",")]
    fails = []
    rows = []
    jl = pd.read_csv(f"{a.java}/links.csv.gz")
    for node in a.nodes.split(","):
        K = pd.read_csv(f"{a.work}/intervals/{node}.csv.gz", low_memory=False)
        J = pd.read_csv(f"{a.java}/intervals-{node}.csv.gz", low_memory=False)
        K = K[K["day"].isin(days)]
        J = J[J["day"].isin(days)]
        gk, gj = set(K["g"]), set(J["g"])
        if gk != gj:
            fails.append(f"{node}: row sets differ: only ktlib {len(gk - gj)}, only java {len(gj - gk)}")
        M = K.merge(J, on="g", suffixes=("_k", "_j"))
        bad = {}
        for c in NUM_COLS:
            if f"{c}_k" not in M or f"{c}_j" not in M:
                bad[c] = "missing"; continue
            x, y = M[f"{c}_k"].to_numpy(float), M[f"{c}_j"].to_numpy(float)
            nan_mis = int((np.isnan(x) ^ np.isnan(y)).sum())
            both = ~np.isnan(x) & ~np.isnan(y)
            diff = np.abs(x[both] - y[both])
            tol = 1e-12 * np.maximum(np.abs(x[both]), 1.0)
            nbad = int((diff > tol).sum()) + nan_mis
            if nbad:
                bad[c] = f"{nbad} (max {float(diff.max()) if both.any() else 0:.3g}, nan mismatches {nan_mis})"
        for c in INT_COLS:
            x, y = M[f"{c}_k"].fillna(-1).astype(int), M[f"{c}_j"].fillna(-1).astype(int)
            nbad = int((x != y).sum())
            if nbad:
                bad[c] = f"{nbad}"
        for c in FLAG_COLS:
            if f"{c}_k" not in M or f"{c}_j" not in M:
                bad[c] = "missing"; continue
            x, y = flags(M[f"{c}_k"]), flags(M[f"{c}_j"])
            nbad = int((x != y).sum())
            if nbad:
                bad[c] = f"{nbad}"
        for c in STR_COLS:
            if f"{c}_k" not in M or f"{c}_j" not in M:
                bad[c] = "missing"; continue
            x, y = M[f"{c}_k"].fillna("none").astype(str), M[f"{c}_j"].fillna("none").astype(str)
            nbad = int((x != y).sum())
            if nbad:
                bad[c] = f"{nbad}"
        # links of this monitor
        KL = pd.read_csv(f"{a.work}/links/{node}.csv.gz") if True else None
        KL = KL[KL["g"].isin(set(K["g"]))]
        JL = jl[jl["monitor"] == node]
        JL = JL[JL["g"].isin(set(J["g"]))]
        ML = KL.merge(JL, on=["monitor", "target", "g"], suffixes=("_k", "_j"), how="outer", indicator=True)
        only = int((ML["_merge"] != "both").sum())
        lbad = {}
        for c in ["rtt_ms", "d_retrans", "d_segs"]:
            B = ML[ML["_merge"] == "both"]
            x, y = B[f"{c}_k"].to_numpy(float), B[f"{c}_j"].to_numpy(float)
            nan_mis = int((np.isnan(x) ^ np.isnan(y)).sum())
            both = ~np.isnan(x) & ~np.isnan(y)
            nbad = int((np.abs(x[both] - y[both]) > 1e-9 * np.maximum(np.abs(x[both]), 1.0)).sum()) + nan_mis
            if nbad:
                lbad[c] = nbad
        if only:
            lbad["rows_only_one_side"] = only
        rows.append(dict(node=node, rows_ktlib=len(K), rows_java=len(J), common=len(M), bad_columns=(bad or "none"), link_rows=f"{len(KL)}/{len(JL)}", link_bad=(lbad or "none")))
        if bad or lbad or gk != gj:
            fails.append(f"{node}: {bad} links {lbad}")
    pd.set_option("display.max_colwidth", 200)
    print(pd.DataFrame(rows).to_string(index=False))
    if fails:
        print("\nDIFFERENCES:")
        for f in fails:
            print("  " + f)
        return 1
    print("\nALL COLUMNS EQUAL")
    return 0


if __name__ == "__main__":
    sys.exit(main())
