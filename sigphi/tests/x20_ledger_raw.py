#!/usr/bin/env python3
"""EXPLORE-20 (killtest/results/confirm/explore/PLAN-19-20.md §8, with the readings of its §12, the author's note 1
(§13) and note 2 (§14), and the fifteen readings of killtest/results/confirm/LOG.md, 2026-12-08, "§14: author's note 2
recorded"): the capacity ledger on the raw 1-s records. Exploratory, decides nothing. ktlib, the stage files, the
configs, both archives and the earlier scripts are read only; ktlib and x19_ledger.py are called, never edited.

    P=killtest/.venv/bin/python; X=sigphi/tests/x20_ledger_raw.py; O=sigphi/tests/out/explore-20
    $P $X selftest                                                   # builder, window and measure code on made-up records
    --- part 1, the builder ---
    $P $X build     --archive confirm --arm dedicated --node d01 --out $O   # one node's 1-s table (npz)
    --- part 2, the analysis ---
    $P $X replicate --archive confirm|killtest --arm ... --out $O    # PLAN §8 item 2 (before the script is committed)
    $P $X journal   --dir <extracted host-data> --out $O             # the fault tool's own lines of the fault day (§13 point 11)
    $P $X fault     --archive ... --arm ... --out $O                 # M-F, D-F and the finer windows on the fault day
    $P $X healthy   --archive ... --arm ... --out $O                 # levels, onsets, rates; finer windows on the judged days
    $P $X note2     --out $O                                         # §14 points 2 and 3, from the interval tables only
    $P $X note2-load --out $O                                        # §14 point 3: the request rate by hour (added after the first full run)
    $P $X report    --out $O                                         # the go-on rule, E8-E10, the committed tables

Measures (PLAN §3), per 10-s interval of the interval tables, from the raw boundary records:
  M-F = (AnonPages - anon of Cassandra's cgroup) / MemTotal, at the interval's end record
  D-F = [d(reads + writes) of vda - d(reads + writes) of loop0] / dt / the node's measured IOPS (iops_qd4.iops)
Beside, no rule: D-F in bytes (sectors x 512 / dt, MB/s), the data device's own I/O rate, vda's and loop0's rates.
Primary rules: M-F and D-F at 0.10, m = 2. Finer windows (§8 item 4, §13 point 11, §14 point 4): w = 1, 2, 5 s (and
10 s again from the raw records, as a check), window k covers the records with s in (k w - w, k w]; the CPU forms are
divided by (the window's length x 2 x clk_tck); M-A, M-F at the end record, D-F over the window; rule: the primary
level in 2 consecutive windows.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import json
import math
import os
import re
import resource
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import x19_ledger as X  # noqa: E402  (called, never edited; it puts killtest/ on the path)
from ktlib import config as KC  # noqa: E402
from ktlib.analysis import ingest as ING  # noqa: E402
from ktlib.analysis import stages as S  # noqa: E402

ROOT, KT, EXPL = X.ROOT, X.KT, X.EXPL
ARCHIVES = {k: dict(v) for k, v in X.ARCHIVES.items()}
ARCHIVES["confirm"].update(raw=os.path.join(KT, "results", "confirm", "raw"), fio=os.path.join(KT, "results", "confirm", "fio"))
ARCHIVES["killtest"].update(raw=os.path.join(KT, "results", "killtest", "raw"), fio=os.path.join(KT, "results", "killtest", "fio"))

CPU8 = ["cpu_user", "cpu_nice", "cpu_sys", "cpu_idle", "cpu_iowait", "cpu_irq", "cpu_softirq", "cpu_steal"]
DISK4 = ["reads", "rsect", "writes", "wsect"]              # diskstats fields 0, 2, 4, 6 after the name
DISK_IDX = [0, 2, 4, 6]
DEVS = ["vda", "sl", "dm"]                                 # the root disk, the data device's slave (loop0), the data device
COUNTERS = CPU8 + ["put", "pst", "sut", "sst", "cg_usage"] + [f"{d}_{c}" for d in DEVS for c in DISK4]
GAUGES = ["MemTotal", "MemAvailable", "AnonPages", "Mlocked", "cg_anon", "cg_mem"]
COLS = ["s", "t", "pid", "bnd", "dev"] + COUNTERS + GAUGES
CI = {c: i for i, c in enumerate(COLS)}

RAW_MEAS = ["M-F", "D-F"]
RAW_BESIDE = ["DF_MBps", "dm_rate", "vda_rate", "sl_rate", "other_anon_mb", "mlocked_mb", "cg_anon_mb"]
ALL_MEAS = ["C-S", "C-U", "C-I", "M-A", "M-F", "D-F"]
X.SIGN.update({"M-F": 1, "D-F": 1})                        # at or above the level (PLAN §4); x19's dicts, extended at run time
X.PRIMARY.update({"M-F": (0.10, 2), "D-F": (0.10, 2)})
X.GRID_C.update({"M-F": [0.05, 0.10, 0.15, 0.20], "D-F": [0.05, 0.10, 0.15, 0.20]})
WIDTHS = [1, 2, 5, 10]
CLASS_OF = {"M-F": ["mem"], "D-F": ["disk"], "M-A": ["mem"], "C-S": ["cpu", "cpu_large"], "C-U": ["cpu", "cpu_large"],
            "C-I": ["cpu", "cpu_large"]}
DISK_INJ_TOL = 0.15
MB = 2.0 ** 20
Q6_IOPS = {"n01": 19119, "n02": 23426, "n03": 6193, "d01": 15514, "d02": 21970, "d03": 22751}   # EXPLORE-06's own (DAY1.md:326)
T_START = time.time()


def usage():
    return {"run_s": round(time.time() - T_START, 1), "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)}


def days_used(a: dict) -> list:
    """The fault day, the judged days and, beside, the other healthy days (reading 1)."""
    return sorted(set([a["fault_day"]] + a["judged"] + a["other"]))


# ============================================================================================ part 1: the builder
def flat(r: dict, devices: dict, devkey: dict) -> list:
    """One raw record -> one row of COLS (the keys of PLAN §8 item 1 and nothing else)."""
    nan = float("nan")
    cpu = r.get("cpu") or []
    pr = r.get("proc") or {}
    me = r.get("self") or [nan, nan]
    cg = r.get("cg") or {}
    ms = cg.get("ms") or {}
    mem = r.get("mem") or {}
    disk = r.get("disk") or {}
    data = (devices or {}).get("data")
    slaves = (devices or {}).get("slaves") or []
    key = (data, slaves[0] if slaves else None)
    if key not in devkey:
        devkey[key] = len(devkey)
    row = [r.get("s", nan), r.get("t", nan), r.get("pid") if r.get("pid") is not None else nan,
           1.0 if ("thr" in r or "jmx" in r) else 0.0, float(devkey[key])]
    row += [cpu[i] if i < len(cpu) else nan for i in range(8)]
    row += [pr.get("ut", nan), pr.get("st", nan), me[0] if len(me) > 0 else nan, me[1] if len(me) > 1 else nan,
            cg.get("usage_usec", nan)]
    for name in ("vda", key[1], key[0]):
        v = disk.get(name) if name else None
        row += [v[i] if v and i < len(v) else nan for i in DISK_IDX]
    row += [mem.get("MemTotal", nan), mem.get("MemAvailable", nan), mem.get("AnonPages", nan), mem.get("Mlocked", nan),
            ms.get("anon", nan), cg.get("mem_current", nan)]
    return [nan if v is None else v for v in row]


def build_table(files: list, tlo: float, thi: float) -> tuple[np.ndarray, dict, dict]:
    """The 1-s table of one node from its raw files: records with tlo <= t <= thi, sorted by t, one per s (the last)."""
    parts, devkey, hdr0 = [], {}, {}
    n_files = 0
    for p in sorted(files):
        fs = ING.file_start(p)
        if fs is not None and (fs > thi or fs + 2 * 3600 < tlo):
            continue
        n_files += 1
        devices, rows = None, []
        for r in ING.iter_records(p):
            if "hdr" in r:
                devices = r["hdr"].get("devices")
                if not hdr0:
                    hdr0 = {"clk_tck": r["hdr"].get("clk_tck"), "devices": devices}
                continue
            t = r.get("t")
            if t is None or t < tlo or t > thi:
                continue
            rows.append(flat(r, devices, devkey))
        if rows:
            parts.append(np.asarray(rows, dtype=np.float64))
    A = np.concatenate(parts) if parts else np.zeros((0, len(COLS)))
    A = A[np.argsort(A[:, CI["t"]], kind="stable")]
    s = A[:, CI["s"]]
    keep = np.ones(len(A), bool)
    if len(A):                                                # one record per s, the last (as ingest does for boundaries)
        last = {}
        for i, v in enumerate(s):
            last[v] = i
        keep[:] = False
        keep[list(last.values())] = True
    A = A[keep]
    meta = {"files": n_files, "records": int(len(A)), "dropped_duplicates": int((~keep).sum()),
            "devices": {str(v): list(k) for k, v in devkey.items()}, "clk_tck": hdr0.get("clk_tck"),
            "t_first": float(A[0, CI["t"]]) if len(A) else None, "t_last": float(A[-1, CI["t"]]) if len(A) else None}
    return A, meta, hdr0


def table_path(out: str, archive: str, node: str) -> str:
    return os.path.join(out, "tables1s", archive, f"{node}.npz")


def day_span(a: dict, node: str, days: list) -> tuple[float, float]:
    iv = ING.load_intervals(a["work"], node)
    iv = iv[iv["day"].isin(days)]
    return float(iv["t0"].min()) - 15.0, float(iv["t1"].max()) + 15.0


def cmd_build(args):
    a = ARCHIVES[args.archive]
    cfg = KC.load(a["config"])
    assert args.node in cfg["arms"][args.arm]["nodes"], f"{args.node} is not in arm {args.arm}"
    days = days_used(a) if args.days is None else [int(d) for d in args.days.split(",")]
    tlo, thi = day_span(a, args.node, days)
    files = ING.node_files(a["raw"], args.node)
    A, meta, _ = build_table(files, tlo, thi)
    path = table_path(args.out, args.archive, args.node) if args.days is None else \
        os.path.join(args.out, "tables1s-dry", args.archive, f"{args.node}.npz")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    np.savez_compressed(path, A=A, cols=np.array(COLS))
    meta.update({"archive": args.archive, "arm": args.arm, "node": args.node, "days": days, "tlo": tlo, "thi": thi,
                 "bytes": os.path.getsize(path), **usage()})
    X.wjson(path[:-4] + ".json", meta)
    print(f"build {args.archive}/{args.node}: days {days}, {meta['files']} files, {meta['records']} records, "
          f"{meta['bytes'] / 1e6:.1f} MB, {meta['run_s']} s, peak {meta['peak_rss_mb']} MB -> {path}")


# ============================================================================================ part 2: the analysis
class Table1s:
    """A node's 1-s table, as rows (present records, sorted by t) and laid dense on the second s."""

    def __init__(self, path: str):
        z = np.load(path, allow_pickle=False)
        cols = [str(c) for c in z["cols"]]
        assert cols == COLS, "the 1-s table was built by another version of the builder"
        self.A = z["A"]
        self.meta = json.load(open(path[:-4] + ".json"))
        self.clk = float(self.meta.get("clk_tck") or 100)
        s = self.A[:, CI["s"]].astype(np.int64)
        self.s_lo, self.s_hi = int(s.min()), int(s.max())
        self.n = self.s_hi - self.s_lo + 1
        self.pos = s - self.s_lo
        self._dense = {}

    def col(self, c):
        return self.A[:, CI[c]]

    def dense(self, c):
        if c not in self._dense:
            d = np.full(self.n, np.nan)
            d[self.pos] = self.A[:, CI[c]]
            self._dense[c] = d
        return self._dense[c]


def raw_intervals(T: Table1s) -> pd.DataFrame:
    """Boundary records -> one row per consecutive pair, as ktlib.analysis.ingest.records_to_intervals builds the
    interval tables (reading 2): g = round(s0 / 10), differences of the counters (a counter going back -> NaN), the
    gauges at the end record."""
    b = T.col("bnd") == 1.0
    B = T.A[b]
    out = {"g": np.round(B[:-1, CI["s"]] / 10.0), "r_s0": B[:-1, CI["s"]], "r_s1": B[1:, CI["s"]],
           "r_t0": B[:-1, CI["t"]], "r_t1": B[1:, CI["t"]]}
    out["r_dt"] = out["r_t1"] - out["r_t0"]
    pid0, pid1 = B[:-1, CI["pid"]], B[1:, CI["pid"]]
    out["r_ok"] = (pid0 == pid1) & np.isfinite(pid1) & (B[:-1, CI["dev"]] == B[1:, CI["dev"]]) & (out["r_dt"] >= 5) & (out["r_dt"] <= 15)
    for c in COUNTERS:
        d = B[1:, CI[c]] - B[:-1, CI[c]]
        out[f"r_d_{c}"] = np.where(d >= 0, d, np.nan)
    for c in GAUGES:
        out[f"r_{c}"] = B[1:, CI[c]]
    R = pd.DataFrame(out)
    return R.sort_values("r_t0").drop_duplicates(subset="g", keep="last").reset_index(drop=True)


def measured_iops(a: dict, node: str) -> float:
    return float(json.load(open(os.path.join(a["fio"], f"{node}-fio-baseline.json")))["iops_qd4"]["iops"])


def add_raw_measures(iv: pd.DataFrame, iops: float) -> pd.DataFrame:
    """M-F, D-F and the quantities beside them on a frame that holds the table's row and its raw pair (PLAN §3)."""
    iv = iv.copy()
    ok = iv["ok"].astype(bool).to_numpy()
    dtv = pd.to_numeric(iv["dt"], errors="coerce").to_numpy(float)
    g = lambda c: iv[c].to_numpy(float)  # noqa: E731
    with np.errstate(divide="ignore", invalid="ignore"):
        dtp = np.where(dtv > 0, dtv, np.nan)
        iv["M-F"] = (g("r_AnonPages") - g("r_cg_anon")) / g("r_MemTotal")
        vda = g("r_d_vda_reads") + g("r_d_vda_writes")
        sl = g("r_d_sl_reads") + g("r_d_sl_writes")
        iv["D-F"] = (vda - sl) / dtp / iops
        iv["DF_MBps"] = ((g("r_d_vda_rsect") + g("r_d_vda_wsect")) - (g("r_d_sl_rsect") + g("r_d_sl_wsect"))) * 512.0 / dtp / MB
        iv["dm_rate"] = (g("r_d_dm_reads") + g("r_d_dm_writes")) / dtp
        iv["vda_rate"] = vda / dtp
        iv["sl_rate"] = sl / dtp
        iv["other_anon_mb"] = (g("r_AnonPages") - g("r_cg_anon")) / MB
        iv["mlocked_mb"] = g("r_Mlocked") / MB
        iv["cg_anon_mb"] = g("r_cg_anon") / MB
    for m in RAW_MEAS + RAW_BESIDE:                           # valid: the table's ok and every input finite (reading 4)
        iv[f"v_{m}"] = ok & np.isfinite(iv[m].to_numpy(float))
    return iv


def load_node(a: dict, out: str, archive: str, node: str, days, tdir="tables1s") -> tuple[pd.DataFrame, Table1s]:
    """The node's interval table with x19's measures (C-S, C-U, C-I, M-A and the shares), joined by g to the raw
    boundary pairs, with M-F and D-F."""
    iv = X.load_node(a["work"], node, days)
    T = Table1s(os.path.join(out, tdir, archive, f"{node}.npz"))
    R = raw_intervals(T)
    iv = iv.merge(R, on="g", how="left")
    iv = add_raw_measures(iv, measured_iops(a, node))
    return iv, T


# ---------------------------------------------------------------------------------------------- finer windows
def window_frame(T: Table1s, w: int, day_of_g: dict, days: list, iops: float) -> pd.DataFrame:
    """Windows of width w s (§8 item 4; reading 11). Window k ends at the record with s = k w and begins at the record
    with s = k w - w. Kept: the windows whose end second lies in a table row of the wanted days."""
    k = np.arange(-(-(T.s_lo + w) // w), T.s_hi // w + 1, dtype=np.int64)
    e = k * w - T.s_lo
    b = e - w
    gk = (k * w - 1) // 10
    lo, hi = min(day_of_g), max(day_of_g)
    lut = np.full(hi - lo + 1, np.nan)
    lut[np.fromiter(day_of_g.keys(), np.int64) - lo] = np.fromiter(day_of_g.values(), float)
    day = np.where((gk >= lo) & (gk <= hi), lut[np.clip(gk - lo, 0, hi - lo)], np.nan)
    keep = np.isin(day, days)
    k, e, b, day = k[keep], e[keep], b[keep], day[keep]
    D = lambda c: T.dense(c)  # noqa: E731
    t1, t0 = D("t")[e], D("t")[b]
    length = t1 - t0
    with np.errstate(invalid="ignore", divide="ignore"):
        base = np.isfinite(t1) & np.isfinite(t0) & (D("pid")[e] == D("pid")[b]) & (D("dev")[e] == D("dev")[b]) \
            & (length >= 0.5 * w) & (length <= 1.5 * w)

        def d(c):
            x = D(c)[e] - D(c)[b]
            return np.where(x >= 0, x, np.nan)
        K = np.where(length > 0, length * 2.0 * T.clk, np.nan)
        own = d("put") + d("pst")
        f = {"g": k, "t0": t0, "t1": t1, "day": day, "len": length}
        f["C-S"] = (d("cpu_user") + d("cpu_nice") + d("cpu_sys") - own) / K
        f["C-U"] = (d("cpu_user") + d("cpu_nice") - d("put")) / K
        f["C-I"] = (K - d("cpu_idle") - d("cpu_iowait") - d("cpu_irq") - d("cpu_softirq") - d("cpu_steal") - own) / K
        f["M-A"] = D("MemAvailable")[e] / MB
        f["M-F"] = (D("AnonPages")[e] - D("cg_anon")[e]) / D("MemTotal")[e]
        f["D-F"] = ((d("vda_reads") + d("vda_writes")) - (d("sl_reads") + d("sl_writes"))) / np.where(length > 0, length, np.nan) / iops
    F = pd.DataFrame(f)
    for m in ALL_MEAS:
        F[f"v_{m}"] = base & np.isfinite(F[m].to_numpy(float))
    return F.reset_index(drop=True)


def day_map(iv: pd.DataFrame) -> dict:
    return {int(g): float(d) for g, d in zip(iv["g"].to_numpy(float), iv["day"].to_numpy(float))}


def onsets_w(G: X.Grid, m: str, w: int):
    c, mm = X.PRIMARY[m]
    os_ = X.onsets(G, m, c, mm)
    for o in os_:
        o["length_s"] = int(o["length_s"] * w / 10)           # x19 counts 10 s per interval
    return os_


# ---------------------------------------------------------------------------------------------- replication
def cmd_replicate(args):
    """PLAN §8 item 2 (reading 3). Compares raw counters and MemAvailable with the interval tables on every table row
    of the days used; computes no ledger measure."""
    a = ARCHIVES[args.archive]
    cfg = KC.load(a["config"])
    nodes = cfg["arms"][args.arm]["nodes"]
    days = days_used(a) if not args.dry else a["train"]
    tdir = "tables1s-dry" if args.dry else "tables1s"
    pairs = [("d_cpu_user", "r_d_cpu_user"), ("d_cpu_sys", "r_d_cpu_sys"), ("d_proc_ut", "r_d_put"), ("d_proc_st", "r_d_pst"),
             ("mem_avail", "r_MemAvailable")]
    extra = [("d_cpu_idle", "r_d_cpu_idle"), ("d_cpu_iowait", "r_d_cpu_iowait"), ("d_cpu_nice", "r_d_cpu_nice"),
             ("d_cpu_irq", "r_d_cpu_irq"), ("d_cpu_softirq", "r_d_cpu_softirq"), ("d_cpu_steal", "r_d_cpu_steal"),
             ("d_self_ut", "r_d_sut"), ("d_self_st", "r_d_sst"), ("d_cg_usage_us", "r_d_cg_usage"), ("t0", "r_t0"), ("t1", "r_t1")]
    res = {"archive": args.archive, "arm": args.arm, "days": days, "nodes": {}, "ok": True}
    for n in nodes:
        full = ING.load_intervals(a["work"], n)
        full = full[full["day"].isin(days)].sort_values("t0").drop_duplicates(subset="g", keep="last").reset_index(drop=True)
        T = Table1s(os.path.join(args.out, tdir, args.archive, f"{n}.npz"))
        R = raw_intervals(T)
        M = full.merge(R, on="g", how="left")
        r = {"rows": int(len(M)), "rows_ok": int(M["ok"].astype(bool).sum()), "no_raw_pair": int(M["r_t1"].isna().sum()),
             "by_day": {str(int(d)): int(c) for d, c in M.groupby("day").size().items()}, "columns": {}}
        good = r["no_raw_pair"] == 0
        for tc, rc in pairs + extra:
            x, y = pd.to_numeric(M[tc], errors="coerce").to_numpy(float), M[rc].to_numpy(float)
            both = np.isfinite(x) & np.isfinite(y)
            diff = int((x[both] != y[both]).sum())
            only_t, only_r = int((np.isfinite(x) & ~np.isfinite(y)).sum()), int((~np.isfinite(x) & np.isfinite(y)).sum())
            r["columns"][tc] = {"compared": int(both.sum()), "different": diff, "table_only": only_t, "raw_only": only_r,
                                "max_abs_diff": float(np.abs(x[both] - y[both]).max()) if both.any() else 0.0,
                                "required": (tc, rc) in pairs}
            if (tc, rc) in pairs:
                good = good and diff == 0 and only_t == 0 and only_r == 0
        # x_disk of the tables against the raw data device's rate (beside)
        xd = pd.to_numeric(M["x_disk"], errors="coerce").to_numpy(float)
        rd = (M["r_d_dm_reads"].to_numpy(float) + M["r_d_dm_writes"].to_numpy(float)) / pd.to_numeric(M["dt"], errors="coerce").to_numpy(float)
        both = np.isfinite(xd) & np.isfinite(rd)
        r["x_disk_max_rel_diff"] = float(np.max(np.abs(xd[both] - rd[both]) / np.maximum(1.0, np.abs(xd[both])))) if both.any() else None
        # the 1-s differences summed inside each ok interval equal the boundary difference; the seconds present
        s_all = T.col("s").astype(np.int64)
        okm = M["ok"].astype(bool).to_numpy() & np.isfinite(M["r_s0"].to_numpy(float))
        s0 = M["r_s0"].to_numpy(float)[okm].astype(np.int64)
        s1 = M["r_s1"].to_numpy(float)[okm].astype(np.int64)
        i0, i1 = np.searchsorted(s_all, s0), np.searchsorted(s_all, s1)
        r["ok_rows_with_10_seconds"] = int(((i1 - i0) == 10).sum())
        r["ok_rows_with_fewer_seconds"] = int(((i1 - i0) < 10).sum())
        sums_ok = True
        for tc, c in (("d_cpu_user", "cpu_user"), ("d_cpu_sys", "cpu_sys"), ("d_proc_ut", "put"), ("d_proc_st", "pst")):
            v = T.col(c)
            step = np.concatenate(([0.0], np.diff(v)))        # the 1-s differences, record to record
            cs = np.cumsum(np.where(np.isfinite(step), step, 0.0))
            tot = cs[i1] - cs[i0]
            want = pd.to_numeric(M[tc], errors="coerce").to_numpy(float)[okm]
            k = np.isfinite(want)
            bad = int((tot[k] != want[k]).sum())
            r["columns"][tc]["sum_of_1s_different"] = bad
            sums_ok = sums_ok and bad == 0
        r["ok"] = bool(good and sums_ok)
        res["nodes"][n] = r
        res["ok"] = res["ok"] and r["ok"]
        print(f"  {n}: rows {r['rows']} (ok {r['rows_ok']}), no raw pair {r['no_raw_pair']}, "
              + ", ".join(f"{c} {v['different']}/{v['compared']}" for c, v in r["columns"].items() if v["required"])
              + f"; 1-s sums differ {sum(v.get('sum_of_1s_different', 0) for v in r['columns'].values())}; "
              f"ok rows with 10 seconds {r['ok_rows_with_10_seconds']}, fewer {r['ok_rows_with_fewer_seconds']} -> {r['ok']}")
        del T, R, M, full
    # EXPLORE-06's ratios (kill-test archive, its eight contention episodes), by its own method on the 1-s tables
    if args.archive == "killtest" and not args.dry:
        q6 = pd.read_csv(os.path.join(KT, "results", "killtest", "explore", "tables", "q6_contention.csv"))
        eps = [e for e in X.read_episodes(a, args.arm) if e["fault"] == "disk"]
        rows, ok6 = [], True
        for e in eps:
            w = S._episode_windows(e, cfg)
            T = Table1s(table_path(args.out, args.archive, e["node"]))
            have = np.isfinite(T.col("vda_reads")) & np.isfinite(T.col("sl_reads"))
            t = T.col("t")[have]
            V = np.stack([T.col("vda_reads")[have] + T.col("vda_writes")[have], T.col("sl_reads")[have] + T.col("sl_writes")[have]], axis=1)

            def rate(win):
                j0 = np.searchsorted(t, win[0], side="right") - 1
                j1 = np.searchsorted(t, win[1], side="right") - 1
                return (V[j1] - V[j0]) / (t[j1] - t[j0])
            bq, fq = rate(w["base"]), rate(w["fault"])
            conf = max(int(Q6_IOPS[e["node"]] * float(e["params"][0])), 1)
            ratio = float(((fq[0] - bq[0]) - (fq[1] - bq[1])) / conf)
            rep = float(q6[(q6["arm"] == args.arm) & (q6["n"] == e["n"])]["excess_over_configured"].iloc[0])
            same = abs(ratio - rep) < 5e-7
            ok6 = ok6 and same
            rows.append({"n": e["n"], "node": e["node"], "level_pct": e["level_pct"], "ratio": ratio, "reported": rep, "same": bool(same)})
            print(f"  EXPLORE-06 episode {e['n']} ({e['node']}): {ratio:.6f} against {rep:.6f} -> {same}")
        res["explore06"] = {"ok": bool(ok6), "episodes": rows}
        res["ok"] = res["ok"] and ok6
    res.update(usage())
    X.wjson(os.path.join(args.out, f"replication{'-dry' if args.dry else ''}-{args.archive}-{args.arm}.json"), res)
    print("REPLICATION", "PASSED" if res["ok"] else "FAILED", f"({args.archive}/{args.arm}, days {days})")
    return 0 if res["ok"] else 1


# ---------------------------------------------------------------------------------------------- the journals
TS = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?)([+-]\d\d:\d\d)\s+(\S+)\s+([^:\[]+)(?:\[\d+\])?:\s(.*)$")


def consumed_s(txt: str):
    m = re.search(r"Consumed (.*?) CPU time", txt)
    if not m:
        return None
    tot = 0.0
    for v, u in re.findall(r"([\d.]+)\s*(h|min|ms|s)\b", m.group(1)):
        tot += float(v) * {"h": 3600.0, "min": 60.0, "s": 1.0, "ms": 0.001}[u]
    return tot


def cmd_journal(args):
    """The fault tool's own lines on the fault day of the confirmatory archive (§13 point 11; reading 15): the tool's
    sudo call and the lines of its units kt-fault-*. Nothing else of the journals is kept."""
    a = ARCHIVES["confirm"]
    eps = X.read_episodes(a, "dedicated")
    lo, hi = min(e["baseline_start"] for e in eps) - 600, max(e["recovery_end"] for e in eps) + 600
    rows, lines_out = [], []
    by_node = {}
    for n in sorted({e["node"] for e in eps}):
        p = os.path.join(args.dir, n, "journal-full.txt")
        L = []
        with open(p, encoding="utf-8", errors="replace") as f:
            for line in f:
                if "kt-fault" not in line:
                    continue
                m = TS.match(line.rstrip("\n"))
                if not m:
                    continue
                t = dt.datetime.fromisoformat(m.group(1) + m.group(2)).timestamp()
                if lo <= t <= hi:
                    L.append((t, m.group(4).strip(), m.group(5)))
                    lines_out.append(f"{n} {line.rstrip()}"[:400])
        by_node[n] = L
    for e in eps:
        unit = {"cpu_large": "cpu"}.get(e["fault"], e["fault"])
        L = by_node[e["node"]]
        fs, fe = float(e["fault_start"]), float(e["fault_end"])

        def find(pred, t_lo, t_hi):
            c = [(t, txt) for t, who, txt in L if t_lo <= t <= t_hi and pred(who, txt)]
            return c[0] if c else (None, None)
        st, stx = find(lambda who, x: who == "sudo" and re.search(rf"kt-fault\.sh {e['fault']} start", x), fs - 30, fs + 5)
        us, usx = find(lambda who, x: x.startswith(f"Started kt-fault-{unit}.service"), fs - 30, fs + 5)
        sp, _ = find(lambda who, x: who == "sudo" and re.search(rf"kt-fault\.sh {e['fault']} stop", x), fe - 30, fe + 5)
        ue, _ = find(lambda who, x: x.startswith(f"Stopped kt-fault-{unit}.service") or x.startswith(f"kt-fault-{unit}.service: Deactivated"), fe - 30, fe + 30)
        _, cx = find(lambda who, x: x.startswith(f"kt-fault-{unit}.service: Consumed"), fe - 30, fe + 30)
        vm = re.search(r"--vm-bytes (\d+)m", usx or "")
        ri = re.search(r"--rate_iops=(\d+)", usx or "")
        q = re.search(r"CPUQuota=(\d+)%", stx or "")
        rows.append({"n": e["n"], "fault": e["fault"], "level_pct": e["level_pct"], "node": e["node"],
                     "fault_start_utc": X.utc(fs), "sudo_start_before_fault_start_s": None if st is None else round(fs - st, 3),
                     "unit_started_before_fault_start_s": None if us is None else round(fs - us, 3),
                     "sudo_stop_before_fault_end_s": None if sp is None else round(fe - sp, 3),
                     "unit_stopped_before_fault_end_s": None if ue is None else round(fe - ue, 3),
                     "unit_run_s": None if (us is None or ue is None) else round(ue - us, 3),
                     "vm_bytes_mb": int(vm.group(1)) if vm else None, "rate_iops": int(ri.group(1)) if ri else None,
                     "unit_consumed_cpu_s": consumed_s(cx) if cx else None,
                     "start_command": (re.search(r"kt-fault\.sh .*$", stx).group(0) if stx and re.search(r"kt-fault\.sh .*$", stx) else None)})
    os.makedirs(args.out, exist_ok=True)
    pd.DataFrame(rows).to_csv(os.path.join(args.out, "journal_fault_lines.csv"), index=False)
    with open(os.path.join(args.out, "journal_fault_lines.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines_out) + "\n")
    print(pd.DataFrame(rows).to_string(index=False))
    print(f"journal: {len(lines_out)} kt-fault lines kept -> {args.out}")


def journal_table(out: str) -> dict:
    p = os.path.join(out, "journal_fault_lines.csv")
    if not os.path.exists(p):
        return {}
    J = pd.read_csv(p)
    return {int(r["n"]): r for _, r in J.iterrows()}


# ---------------------------------------------------------------------------------------------- the fault day
def stat_rows(iv: pd.DataFrame, ep: dict, W: dict, key: dict, measures: list) -> dict:
    """Per measure: baseline mean, onset interval, first full interval, mean over fault minutes 2-5, rise, the first
    interval after fault_end (PLAN §4, §12 point 1) - the same computation as x19_ledger.episode_rows."""
    t0, t1 = iv["t0"].to_numpy(float), iv["t1"].to_numpy(float)
    per = {}
    for m in measures:
        x = iv[m].to_numpy(float)
        v = iv[f"v_{m}"].to_numpy(bool) if f"v_{m}" in iv else (iv["ok"].astype(bool).to_numpy() & np.isfinite(x))

        def mean(w):
            k = X.inwin(t0, w) & v
            return (float(x[k].mean()) if k.any() else float("nan")), int(k.sum())
        base, nb = mean(W["base"])
        shift, ns = mean(W["shift"])
        whole, nw = mean(W["fault"])
        rec, nr = mean(W["recovery"])
        on = np.flatnonzero((t0 <= W["fs"]) & (W["fs"] < t1))
        onset = float(x[on[0]]) if len(on) and v[on[0]] else float("nan")
        ff = np.flatnonzero((t0 >= W["fs"]) & v)
        first_full = float(x[ff[0]]) if len(ff) else float("nan")
        af = np.flatnonzero((t0 >= W["fe"]) & v)
        after = float(x[af[0]]) if len(af) else float("nan")
        per[m] = {**key, "measure": m, "baseline": base, "onset_interval": onset, "first_full": first_full,
                  "first_full_rise": first_full - base, "mean_min2_5": shift, "rise": shift - base, "whole_fault": whole,
                  "first_after_end": after, "recovery": rec, "n_base": nb, "n_min2_5": ns, "n_fault": nw, "n_recovery": nr}
    return per


def shift_episodes(a: dict, eps: list, dry: int) -> list:
    assert a["fault_day"] - dry in a["train"], "the dry run must land on a training day"
    return [dict(e, **{k: e[k] - 86400.0 * dry for k in ("baseline_start", "fault_start", "fault_end", "recovery_end")}) for e in eps]


def cmd_fault(args):
    a = ARCHIVES[args.archive]
    cfg = KC.load(a["config"])
    nodes = cfg["arms"][args.arm]["nodes"]
    dry = int(args.dry_shift_days or 0)
    out = os.path.join(args.out, f"{args.archive}-{args.arm}", "dry-fault" if dry else "fault")
    os.makedirs(out, exist_ok=True)
    eps = X.read_episodes(a, args.arm)
    day = a["fault_day"]
    tdir = "tables1s"
    if dry:
        eps, day, tdir = shift_episodes(a, eps, dry), a["fault_day"] - dry, "tables1s-dry"
    J = journal_table(args.out) if (args.archive == "confirm" and not dry) else {}
    data, tabs, grids, wgrids = {}, {}, {}, {}
    for n in nodes:
        data[n], tabs[n] = load_node(a, args.out, args.archive, n, [day], tdir)
        grids[n] = X.Grid(data[n])
        dm = day_map(data[n])
        wgrids[n] = {w: X.Grid(window_frame(tabs[n], w, dm, [day], measured_iops(a, n))) for w in WIDTHS}
    matrix, det, trade, naming, hrows, fine, series = [], [], [], [], [], [], []
    for ep in eps:
        node = ep["node"]
        iv, G, T = data[node], grids[node], tabs[node]
        W = X.windows(ep, cfg)
        key = {"archive": args.archive, "arm": args.arm, "n": ep["n"], "fault": ep["fault"], "level_pct": ep["level_pct"], "node": node}
        per = stat_rows(iv, ep, W, key, RAW_MEAS + RAW_BESIDE + ["M-A", "C-S", "C-U", "C-I", "steal", "x_disk", "x_req"])
        matrix += list(per.values())
        fired = []
        for m in ALL_MEAS:
            c, mm = X.PRIMARY[m]
            d = X.detect(G, m, c, mm, W["fs"], W["fe"])
            d1 = X.detect(G, m, c, 1, W["fs"], W["fe"])
            det.append({**key, "measure": m, "c": c, "m": mm, **d, "first_interval_at_level_s": d1["td_restart_s"]})
            if d["td_s"] is not None or d["alarm_at_onset"]:
                fired.append(m + (" (at onset)" if d["alarm_at_onset"] else ""))
            if m in RAW_MEAS:
                for cc in X.GRID_C[m]:
                    for m2 in X.GRID_M:
                        trade.append({**key, "measure": m, "c": cc, "m": m2, **X.detect(G, m, cc, m2, W["fs"], W["fe"])})
            for w in WIDTHS:
                dw = X.detect(wgrids[node][w], m, c, mm, W["fs"], W["fe"])
                fine.append({**key, "measure": m, "w": w, "c": c, "m": mm, **dw})
        naming.append({**key, "injected_resource": X.RESOURCE[ep["fault"]], "primary_rules_fired": ", ".join(fired) or "none"})
        # H (PLAN §5; reading 6): MemAvailable at the last record with t < fault_start, less 300 MB; N of the journal beside
        if ep["fault"] == "mem":
            t = T.col("t")
            j = int(np.searchsorted(t, W["fs"], side="left")) - 1
            ma, mt = float(T.col("MemAvailable")[j]), float(T.col("MemTotal")[j])
            leave = float(ep["params"][0]) if ep.get("params") else 300.0
            h_plan = ma - leave * MB
            jr = J.get(ep["n"])
            n_mb = None if jr is None or pd.isna(jr["vm_bytes_mb"]) else float(jr["vm_bytes_mb"])
            h_used = n_mb * MB if n_mb is not None else h_plan
            hrows.append({**key, "last_record_before_fault_start_s": float(W["fs"] - t[j]), "mem_avail_mb": ma / MB,
                          "mem_total_mb": mt / MB, "H_plan_mb": h_plan / MB, "H_plan_share": h_plan / mt,
                          "N_journal_mb": n_mb, "N_journal_share": None if n_mb is None else n_mb * MB / mt,
                          "H_used": "journal" if n_mb is not None else "plan", "H_used_mb": h_used / MB, "H_used_share": h_used / mt,
                          "mf_baseline": per["M-F"]["baseline"], "mf_min2_5": per["M-F"]["mean_min2_5"], "mf_rise": per["M-F"]["rise"],
                          "mf_rise_over_H_used": per["M-F"]["rise"] / (h_used / mt), "mf_rise_over_H_plan": per["M-F"]["rise"] / (h_plan / mt),
                          "other_anon_rise_mb": per["other_anon_mb"]["rise"], "mlocked_rise_mb": per["mlocked_mb"]["rise"]})
        t0 = iv["t0"].to_numpy(float)
        k = (t0 >= W["fs"] - 330) & (t0 <= W["fe"] + 630)
        s = iv.loc[k, ["t0", "t1", "g", "ok", *ALL_MEAS, *RAW_BESIDE, "x_disk", "level_pct"]].copy()
        s.insert(0, "n", ep["n"]); s.insert(1, "node", node); s.insert(2, "fault", ep["fault"])
        s["rel_s"] = s["t0"] - W["fs"]
        series.append(s)
    day_onsets, fine_day = [], []
    for n in nodes:                                           # every onset of a primary rule on the fault day (§12 point 14)
        for m in RAW_MEAS:
            c, mm = X.PRIMARY[m]
            for o in X.onsets(grids[n], m, c, mm):
                inside = [e["n"] for e in eps if e["node"] == n and e["fault_start"] < o["t_onset"] <= e["fault_end"]]
                near = [e["n"] for e in eps if e["node"] == n and e["fault_start"] - 30 < o["t_start"] and o["t_onset"] <= e["recovery_end"]]
                day_onsets.append({"archive": args.archive, "arm": args.arm, "node": n, "measure": m, "utc": X.utc(o["t_onset"]),
                                   "run_start_utc": X.utc(o["t_start"]), "length_s": o["length_s"], "peak": o["peak"],
                                   "inside_fault_of_episode": inside[0] if inside else None,
                                   "in_episode_window": near[0] if near else None})
        for w in WIDTHS:
            for m in ALL_MEAS:
                os_ = onsets_w(wgrids[n][w], m, w)
                ins = sum(1 for o in os_ if any(e["node"] == n and e["fault_start"] < o["t_onset"] <= e["fault_end"] for e in eps))
                fine_day.append({"archive": args.archive, "arm": args.arm, "node": n, "measure": m, "w": w, "onsets": len(os_),
                                 "inside_a_fault": ins, "outside": len(os_) - ins, "valid": int(wgrids[n][w].valid(m).sum())})
    pd.DataFrame(matrix).to_csv(os.path.join(out, "ledger_matrix.csv"), index=False)
    pd.DataFrame(det).to_csv(os.path.join(out, "detection.csv"), index=False)
    pd.DataFrame(trade).to_csv(os.path.join(out, "tradeoff_detection.csv"), index=False)
    pd.DataFrame(naming).to_csv(os.path.join(out, "naming.csv"), index=False)
    pd.DataFrame(hrows).to_csv(os.path.join(out, "mem_H.csv"), index=False)
    pd.DataFrame(fine).to_csv(os.path.join(out, "finer_detection.csv"), index=False)
    pd.DataFrame(fine_day).to_csv(os.path.join(out, "finer_fault_day_onsets.csv"), index=False)
    pd.DataFrame(day_onsets, columns=["archive", "arm", "node", "measure", "utc", "run_start_utc", "length_s", "peak",
                                      "inside_fault_of_episode", "in_episode_window"]).to_csv(os.path.join(out, "fault_day_onsets.csv"), index=False)
    pd.concat(series).to_csv(os.path.join(out, "episode_series.csv"), index=False)
    X.wjson(os.path.join(out, "run.json"), {"archive": args.archive, "arm": args.arm, "episodes": len(eps), "day": day,
                                             "iops": {n: measured_iops(a, n) for n in nodes}, **usage()})
    print(f"fault {args.archive}/{args.arm}: {len(eps)} episodes on day {day} -> {out}  {usage()}")


# ---------------------------------------------------------------------------------------------- healthy days
def cmd_healthy(args):
    a = ARCHIVES[args.archive]
    cfg = KC.load(a["config"])
    nodes = cfg["arms"][args.arm]["nodes"]
    dry = bool(args.dry)
    groups = {"judged": a["judged"], "other": a["other"]} if not dry else {"selftest": a["train"]}
    fine_days = a["judged"] if not dry else a["train"]
    alld = sorted(set(sum(groups.values(), [])))
    tdir = "tables1s-dry" if dry else "tables1s"
    out = os.path.join(args.out, f"{args.archive}-{args.arm}", "dry-healthy" if dry else "healthy")
    os.makedirs(out, exist_ok=True)
    counts, levels, olist, share, fine, fine_list = [], [], [], [], [], []
    for n in nodes:
        iv, T = load_node(a, args.out, args.archive, n, alld, tdir)
        G = X.Grid(iv)
        for m in RAW_MEAS + RAW_BESIDE:
            if m in RAW_MEAS:
                valid = G.valid(m)
                for gname, gd in groups.items():
                    dmask = np.isin(G.day, gd)
                    expo = int((valid & dmask).sum())
                    for c in X.GRID_C[m]:
                        f = G.flag(m, c)
                        share.append({"archive": args.archive, "arm": args.arm, "group": gname, "node": n, "measure": m, "c": c,
                                      "valid": expo, "at_or_beyond": int((f & dmask).sum())})
                        for mm in X.GRID_M:
                            os_ = [o for o in X.onsets(G, m, c, mm) if o["day"] in gd]
                            counts.append({"archive": args.archive, "arm": args.arm, "group": gname, "node": n, "measure": m,
                                           "c": c, "m": mm, "onsets": len(os_), "valid": expo, "node_days": expo / 8640.0,
                                           "by_day": json.dumps({str(d): sum(1 for o in os_ if o["day"] == d) for d in gd})})
                            if (c, mm) == X.PRIMARY[m]:
                                for o in os_:
                                    r = iv.iloc[int(G.row[o["k"]])]
                                    olist.append({"archive": args.archive, "arm": args.arm, "group": gname, "node": n, "measure": m,
                                                  "day": o["day"], "utc": X.utc(o["t_onset"]), "run_start_utc": X.utc(o["t_start"]),
                                                  "length_s": o["length_s"], "peak": o["peak"], "level_pct": r["level_pct"],
                                                  "idle": bool(r["idle"]), "in_repair": bool(r["in_repair"]),
                                                  "transient": bool(r["transient"]), "seg": r["seg"], "phase": r["phase"],
                                                  "seq": r["seq"], "step_start_utc": X.utc(r["step_start"])})
            x = iv[m].to_numpy(float)
            v = iv[f"v_{m}"].to_numpy(bool)
            idle = iv["idle"].astype(bool).to_numpy()
            lv = iv["level_pct"].to_numpy(float)
            dd = iv["day"].to_numpy(float)
            for gname, gd in groups.items():
                dm = np.isin(dd, gd) & v
                cells = [("idle", dm & idle)] + [(f"{int(L)}", dm & ~idle & (lv == L)) for L in sorted(set(lv[dm & ~idle & np.isfinite(lv)]))]
                cells += [("no level", dm & ~idle & ~np.isfinite(lv)), ("all", dm)]
                for name, k in cells:
                    if not k.any():
                        continue
                    q = x[k]
                    levels.append({"archive": args.archive, "arm": args.arm, "group": gname, "node": n, "measure": m,
                                   "level": name, "n": int(k.sum()), "median": float(np.median(q)),
                                   "p01": float(np.percentile(q, 1)), "p99": float(np.percentile(q, 99)),
                                   "p99_9": float(np.percentile(q, 99.9)), "min": float(q.min()), "max": float(q.max()),
                                   "mean": float(q.mean())})
        # the finer windows on the judged days (§8 item 4; §14 point 4)
        dmap = day_map(iv)
        for w in WIDTHS:
            F = window_frame(T, w, dmap, fine_days, measured_iops(a, n))
            Gw = X.Grid(F)
            for m in ALL_MEAS:
                c, mm = X.PRIMARY[m]
                os_ = onsets_w(Gw, m, w)
                nv = int(Gw.valid(m).sum())
                fine.append({"archive": args.archive, "arm": args.arm, "node": n, "measure": m, "w": w, "c": c, "m": mm,
                             "onsets": len(os_), "valid": nv, "node_days": nv * w / 86400.0,
                             "at_or_beyond": int(Gw.flag(m, c).sum()),
                             "by_day": json.dumps({str(d): sum(1 for o in os_ if o["day"] == d) for d in fine_days}),
                             "median_length_s": float(np.median([o["length_s"] for o in os_])) if os_ else None,
                             "max_length_s": max([o["length_s"] for o in os_]) if os_ else None})
                for o in os_:
                    fine_list.append((n, m, w, o["day"], X.utc(o["t_onset"]), o["length_s"], round(o["peak"], 5)))
            del F, Gw
        del iv, G, T
    pd.DataFrame(counts).to_csv(os.path.join(out, "onset_counts.csv"), index=False)
    pd.DataFrame(levels).to_csv(os.path.join(out, "levels.csv"), index=False)
    pd.DataFrame(share).to_csv(os.path.join(out, "share_beyond.csv"), index=False)
    pd.DataFrame(olist, columns=["archive", "arm", "group", "node", "measure", "day", "utc", "run_start_utc", "length_s", "peak",
                                 "level_pct", "idle", "in_repair", "transient", "seg", "phase", "seq", "step_start_utc"]
                 ).to_csv(os.path.join(out, "onsets.csv"), index=False)
    pd.DataFrame(fine).to_csv(os.path.join(out, "finer_onset_counts.csv"), index=False)
    with gzip.open(os.path.join(out, "finer_onsets.csv.gz"), "wt", encoding="utf-8", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["node", "measure", "w", "day", "utc", "length_s", "peak"])
        wr.writerows(fine_list)
    X.wjson(os.path.join(out, "run.json"), {"archive": args.archive, "arm": args.arm, "groups": groups, "fine_days": fine_days, **usage()})
    print(f"healthy {args.archive}/{args.arm}: days {alld}; finer windows on {fine_days} -> {out}  {usage()}")


# ---------------------------------------------------------------------------------------------- §14 points 2 and 3
def table_measures(a: dict, node: str, days) -> pd.DataFrame:
    """x19's measures on the interval table, with the system-time part C-S - C-U and the parts of the shares (÷ K)."""
    iv = ING.load_intervals(a["work"], node)
    if days is not None:
        iv = iv[iv["day"].isin(days)]
    iv = iv.sort_values("t0").drop_duplicates(subset="g", keep="last").reset_index(drop=True)
    iv = X.add_measures(iv)
    K = iv["K"].to_numpy(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        Kp = np.where(K > 0, K, np.nan)
        n_ = lambda c: pd.to_numeric(iv[c], errors="coerce").to_numpy(float)  # noqa: E731
        iv["sys_part"] = (n_("d_cpu_sys") - n_("d_proc_st")) / Kp           # = C-S - C-U
        iv["sys_all"] = n_("d_cpu_sys") / Kp
        iv["user_all"] = (n_("d_cpu_user") + n_("d_cpu_nice")) / Kp
        iv["cass_user"] = n_("d_proc_ut") / Kp
        iv["cass_sys"] = n_("d_proc_st") / Kp
        iv["idle_share"] = n_("d_cpu_idle") / Kp
    return iv


P2 = ["C-S", "C-U", "C-I", "sys_part", "shortfall", "sys_all", "cass_sys", "user_all", "cass_user", "iowait", "irqsoft",
      "idle_share", "x_disk", "x_req"]
P3_NAMED = ["C-S", "C-U", "C-I", "sys_part", "shortfall", "cass", "cass_sys", "cass_user", "sys_all", "user_all", "iowait",
            "irqsoft", "x_disk", "x_req", "d_j_cp_bytes", "j_tbl_pending_compactions"]
P3_SKIP = {"node", "arm", "t0", "t1", "s0", "g", "ok", "day", "seq", "seg", "phase", "mix", "idle", "hot", "hot_any",
           "step_start", "transient", "excluded", "in_repair", "bin", "usable", "fa_set", "segment", "level_pct", "clk_tck",
           "T", "K", "dt"}


def cmd_note2(args):
    """§14 point 2 (C-S's rises in the ddelay and disk episodes) and point 3 (days 2 and 3), from the interval tables
    only; no rule, no gate (readings 13 and 14)."""
    dry = bool(getattr(args, "dry", False))                   # a crash test: the episodes moved onto a training day, days 4-6 only
    out = os.path.join(args.out, "note2-dry" if dry else "note2")
    os.makedirs(out, exist_ok=True)
    # ---- point 2
    rows = []
    for archive, a in ARCHIVES.items():
        cfg = KC.load(a["config"])
        for arm in a["arms"]:
            eps = [e for e in X.read_episodes(a, arm) if e["fault"] in ("ddelay", "disk")]
            p2day = a["fault_day"]
            if dry:
                eps, p2day = shift_episodes(a, eps, 5), a["fault_day"] - 5
            cache = {}
            for ep in eps:
                if ep["node"] not in cache:
                    cache[ep["node"]] = table_measures(a, ep["node"], [p2day])
                iv = cache[ep["node"]]
                W = X.windows(ep, cfg)
                key = {"archive": archive, "arm": arm, "n": ep["n"], "fault": ep["fault"], "level_pct": ep["level_pct"], "node": ep["node"]}
                per = stat_rows(iv, ep, W, key, P2)
                rows += list(per.values())
    pd.DataFrame(rows).to_csv(os.path.join(out, "point2_forms.csv"), index=False)
    # ---- point 3: the onsets of C-S on days 2-6, regrouped (x19's own list)
    a = ARCHIVES["confirm"]
    O = pd.read_csv(os.path.join(EXPL, "tables", "x19_confirm_dedicated_onsets.csv"))
    O = O[(O["measure"] == "C-S") & (O["group"] == "other")].copy()
    O["hour_utc"] = O["utc"].str.slice(11, 13)
    O.groupby(["day", "node"]).size().unstack(fill_value=0).to_csv(os.path.join(out, "point3_onsets_day_node.csv"))
    O.groupby(["day", "level_pct"]).size().unstack(fill_value=0).to_csv(os.path.join(out, "point3_onsets_day_level.csv"))
    st = O.groupby(["day", "seq", "seg", "phase", "level_pct", "step_start_utc"], dropna=False).agg(
        onsets=("node", "size"), nodes=("node", lambda s: ", ".join(f"{k} {v}" for k, v in s.value_counts().sort_index().items())),
        in_repair=("in_repair", "sum"), transient=("transient", "sum"), median_length_s=("length_s", "median"),
        max_length_s=("length_s", "max"), max_peak=("peak", "max")).reset_index().sort_values(["day", "step_start_utc"])
    st.to_csv(os.path.join(out, "point3_onsets_by_step.csv"), index=False)
    O.to_csv(os.path.join(out, "point3_onsets_CS_days2_6.csv"), index=False)
    # ---- point 3: what differs. Daily medians per node and load level of every numeric column (counters per second)
    cfg = KC.load(a["config"])
    nodes = cfg["arms"]["dedicated"]["nodes"]
    early, late_days = ([2, 3], [4, 5, 6, 7, 8, 9, 10]) if not dry else ([4], [5, 6])
    days = early + late_days
    cells, sched = [], []
    for n in nodes:
        iv = table_measures(a, n, days)
        ok = iv["ok"].astype(bool).to_numpy() & ~iv["idle"].astype(bool).to_numpy() & np.isfinite(iv["level_pct"].to_numpy(float))
        dtv = iv["dt"].to_numpy(float)
        num = {}
        for c in iv.columns:
            if c in P3_SKIP or c.startswith("v_") or iv[c].dtype == object or iv[c].dtype == bool:
                continue
            x = pd.to_numeric(iv[c], errors="coerce").to_numpy(float)
            num[c] = x / dtv if c.startswith("d_") else x      # a counter's difference as a rate per second
        Q = pd.DataFrame(num)
        Q["day"], Q["level"] = iv["day"].to_numpy(float), iv["level_pct"].to_numpy(float)
        Q = Q[ok]
        med = Q.groupby(["day", "level"]).median(numeric_only=True)
        cnt = Q.groupby(["day", "level"]).size()
        for (d, L), r in med.iterrows():
            for c, v in r.items():
                cells.append((n, int(d), int(L), c, v, int(cnt[(d, L)])))
        if n == nodes[0]:
            sc = iv.groupby(["day", "seg", "phase", "mix"], dropna=False).agg(rows=("g", "size"), levels=("level_pct", lambda s: " ".join(str(int(v)) for v in sorted(set(s.dropna())))),
                                                                                in_repair=("in_repair", "sum"), idle=("idle", "sum")).reset_index()
            sc.insert(0, "node", n)
            sched.append(sc)
        del iv, Q
    C = pd.DataFrame(cells, columns=["node", "day", "level", "column", "median", "n"])
    C.to_csv(os.path.join(out, "point3_daily_medians.csv.gz"), index=False)
    pd.concat(sched).to_csv(os.path.join(out, "point3_schedule_by_day.csv"), index=False)
    # the screen: days 2-3 against days 4-10 at the same node and load level, in units of the spread of days 4-10
    scr = []
    for c, Cc in C.groupby("column"):
        zs, out_same, ncell, d2, d3, late = [], 0, 0, [], [], []
        for (n, L), q in Cc.groupby(["node", "level"]):
            e = q[q["day"].isin(early)]["median"].to_numpy(float)
            l_ = q[q["day"].isin(late_days)]["median"].to_numpy(float)
            e, l_ = e[np.isfinite(e)], l_[np.isfinite(l_)]
            if len(e) < len(early) or len(l_) < min(4, len(late_days)):
                continue
            ncell += 1
            spread = float(l_.max() - l_.min())
            cen = float(np.median(l_))
            scale = spread if spread > 0 else (abs(cen) * 1e-6 + 1e-12)
            zs.append((float(e.mean()) - cen) / scale)
            out_same += int((e > l_.max()).all() or (e < l_.min()).all())
            d2.append(float(q[q["day"] == early[0]]["median"].iloc[0])); d3.append(float(q[q["day"] == early[-1]]["median"].iloc[0])); late.append(cen)
        if ncell:
            scr.append({"column": c, "per_second": c.startswith("d_"), "cells": ncell,
                        "cells_days2_3_both_outside_the_range_of_days4_10": out_same,
                        "share_outside": out_same / ncell, "median_z": float(np.median(zs)),
                        "day2_median_over_cells": float(np.median(d2)), "day3_median_over_cells": float(np.median(d3)),
                        "days4_10_median_over_cells": float(np.median(late)), "named_in_the_note": c in P3_NAMED})
    Sc = pd.DataFrame(scr)
    Sc["abs_z"] = Sc["median_z"].abs()
    Sc = Sc.sort_values(["share_outside", "abs_z"], ascending=False).drop(columns="abs_z")
    Sc.to_csv(os.path.join(out, "point3_screen.csv"), index=False)
    # the named quantities by day and load level: the lowest and the highest node's median
    N = C[C["column"].isin(P3_NAMED)]
    byd = N.groupby(["column", "level", "day"])["median"].agg(lo="min", hi="max", mid="median").reset_index()
    byd.to_csv(os.path.join(out, "point3_named_by_day_level.csv"), index=False)
    X.wjson(os.path.join(out, "run.json"), usage())
    print(Sc.head(40).to_string(index=False))
    print(f"note2 -> {out}  {usage()}")


# ADDED AFTER THE FIRST FULL RUN (8 December 2026, disclosed in EXPLORE-20.md §2): the screen of cmd_note2 showed that on
# day 2 and part of day 3 each nominal load level carried about twice the request rate of days 4-10. This table follows
# it by hour and by the actual request rate. Descriptive, from the interval tables only; no rule, no gate.
RUNNER_REARMED = dt.datetime(2026, 10, 19, 7, 36, 9, tzinfo=dt.timezone.utc).timestamp()   # killtest/results/confirm/DAY3.md


def cmd_note2_load(args):
    out = os.path.join(args.out, "note2")
    a = ARCHIVES["confirm"]
    cfg = KC.load(a["config"])
    O = pd.read_csv(os.path.join(EXPL, "tables", "x19_confirm_dedicated_onsets.csv"))
    O = O[(O["measure"] == "C-S") & (O["group"] == "other")]
    ot = O["utc"].map(lambda u: dt.datetime.strptime(u, "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp())
    hours, bins, summ = [], [], []
    summ.append({"what": "C-S onsets on days 2-6, run completed before the runner was re-armed (19 Oct 07:36:09 UTC)", "value": int((ot < RUNNER_REARMED).sum())})
    summ.append({"what": "C-S onsets on days 2-6, after it", "value": int((ot >= RUNNER_REARMED).sum())})
    for n in cfg["arms"]["dedicated"]["nodes"]:
        iv = table_measures(a, n, [2, 3, 4, 5, 6, 7, 8, 9, 10])
        iv = iv[iv["ok"].astype(bool) & ~iv["idle"].astype(bool) & np.isfinite(iv["level_pct"].to_numpy(float)) & np.isfinite(iv["C-S"].to_numpy(float))].copy()
        iv["hour_utc"] = pd.to_datetime(iv["t0"], unit="s", utc=True).dt.strftime("%Y-%m-%d %H")
        iv["req_per_pct"] = iv["x_req"] / iv["level_pct"]
        on = O[O["node"] == n]["utc"].str.slice(0, 13).value_counts()
        early = iv[iv["day"].isin([2, 3])]
        for (d, h), q in early.groupby(["day", "hour_utc"]):
            hours.append({"node": n, "day": int(d), "hour_utc": h, "intervals": len(q), "x_req_per_nominal_pct": float(q["req_per_pct"].median()),
                          "load_pct_median": float(q["load_pct"].median()), "level_pct_median": float(q["level_pct"].median()),
                          "CS_median": float(q["C-S"].median()), "CU_median": float(q["C-U"].median()),
                          "sys_part_median": float(q["sys_part"].median()), "CS_onsets_completed": int(on.get(h, 0))})
        iv["period"] = np.where(iv["t0"] < RUNNER_REARMED, "before the runner was re-armed (day 2, day 3 to 07:36)", "after (day 3 from 07:36, days 4-10)")
        iv["x_req_bin"] = (np.floor(iv["x_req"] / 500.0) * 500).astype(int)
        for (per, b), q in iv.groupby(["period", "x_req_bin"]):
            bins.append({"node": n, "period": per, "x_req_from": int(b), "x_req_to": int(b) + 500, "intervals": len(q),
                         "CS_median": float(q["C-S"].median()), "CS_p99": float(np.percentile(q["C-S"], 99)),
                         "CS_share_at_or_above_0.10": float((q["C-S"] >= 0.10).mean()), "CU_median": float(q["C-U"].median()),
                         "CU_share_at_or_above_0.10": float((q["C-U"] >= 0.10).mean()), "sys_part_median": float(q["sys_part"].median()),
                         "cass_median": float(q["cass"].median()), "level_pct_median": float(q["level_pct"].median())})
        for per, q in iv.groupby("period"):
            summ.append({"what": f"{n}: median of x_req / level_pct, {per}", "value": float(q["req_per_pct"].median())})
            summ.append({"what": f"{n}: largest x_req (99.9th percentile), {per}", "value": float(np.percentile(q["x_req"], 99.9))})
    pd.DataFrame(hours).to_csv(os.path.join(out, "point3_load_by_hour.csv"), index=False)
    pd.DataFrame(bins).to_csv(os.path.join(out, "point3_CS_by_request_rate.csv"), index=False)
    pd.DataFrame(summ).to_csv(os.path.join(out, "point3_load_summary.csv"), index=False)
    tab = os.path.join(EXPL, "tables")
    for name in ("point3_load_by_hour", "point3_CS_by_request_rate", "point3_load_summary"):
        pd.read_csv(os.path.join(out, name + ".csv")).to_csv(os.path.join(tab, f"x20_note2_{name}.csv"), index=False)
    print(pd.DataFrame(summ).to_string(index=False))
    B = pd.DataFrame(bins)
    print(B.groupby(["period", "x_req_from"]).agg(nodes=("node", "size"), intervals=("intervals", "sum"), CS_lo=("CS_median", "min"), CS_hi=("CS_median", "max"),
                                                    CU_lo=("CU_median", "min"), CU_hi=("CU_median", "max"), sys_lo=("sys_part_median", "min"), sys_hi=("sys_part_median", "max"),
                                                    share_hi=("CS_share_at_or_above_0.10", "max")).round(4).to_string())


# ---------------------------------------------------------------------------------------------- self-test
def cmd_selftest(args):
    """The builder, the boundary pairs, the window code and the two measures on made-up records. Reads no archive."""
    import tempfile
    tmp = tempfile.mkdtemp(prefix="x20-selftest-")
    node, s0 = "zz", 1_000_000_000
    path = os.path.join(tmp, f"{node}-20010909T014640.jsonl.gz")
    recs = [{"hdr": {"clk_tck": 100, "devices": {"data": "dm-0", "slaves": ["loop0"], "disks": ["vda", "vdb"]}}}]
    for i in range(0, 121):
        s = s0 + i
        fault = i > 60                                         # from second 61: a co-tenant of 0.25 of two vCPUs, 1000 MB, 500 I/O/s
        cpu_user = 40 * i + (50 * (i - 60) if fault else 0)    # Cassandra 40 ticks/s user; the co-tenant 50 ticks/s
        r = {"s": s, "t": float(s) + (0.002 if i % 10 == 0 else 0.0), "pid": 77,
             "cpu": [cpu_user, 0, 20 * i, 200 * i - cpu_user - 20 * i, 0, 0, 0, 0, 0, 0],
             "proc": {"ut": 40 * i, "st": 20 * i}, "self": [i, i], "cg": {"usage_usec": 600000 * i, "mem_current": 3 * 10 ** 9,
                                                                         "ms": {"anon": 1500 * 2 ** 20}},
             "mem": {"MemTotal": 4000 * 2 ** 20, "MemAvailable": (1800 - (1400 if fault else 0)) * 2 ** 20,
                     "AnonPages": (1600 + (1000 if fault else 0)) * 2 ** 20, "Mlocked": 0},
             "disk": {"vda": [1000 * i + (500 * (i - 60) if fault else 0), 0, 8000 * i, 0, 10 * i, 0, 80 * i, 0] + [0] * 9,
                      "loop0": [1000 * i, 0, 8000 * i, 0, 5 * i, 0, 40 * i, 0] + [0] * 9,
                      "dm-0": [1000 * i, 0, 8000 * i, 0, 5 * i, 0, 40 * i, 0] + [0] * 9}}
        if i % 10 == 0:
            r["thr"] = {}
            r["jmx"] = {}
        if i == 95:
            continue                                           # a missing second
        recs.append(r)
    recs.insert(30, dict(recs[29]))                            # a duplicated record: one per s is kept
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
    A, meta, _ = build_table([path], s0 - 1, s0 + 200)
    assert meta["records"] == 120 and meta["dropped_duplicates"] == 1, meta
    npz = os.path.join(tmp, "zz.npz")
    np.savez_compressed(npz, A=A, cols=np.array(COLS))
    X.wjson(npz[:-4] + ".json", meta)
    T = Table1s(npz)
    R = raw_intervals(T)
    assert len(R) == 12 and R["r_ok"].all() and (R["r_d_cpu_user"].iloc[:6] == 400).all(), R
    assert R["r_d_cpu_user"].iloc[7] == 900 and R["r_d_put"].iloc[7] == 400
    iv = pd.DataFrame({"g": R["g"], "ok": True, "dt": R["r_dt"]}).merge(R, on="g")
    iv = add_raw_measures(iv, 2000.0)
    assert abs(iv["M-F"].iloc[3] - 100 / 4000) < 1e-12 and abs(iv["M-F"].iloc[8] - 1100 / 4000) < 1e-12
    assert abs(iv["D-F"].iloc[3] - 5 / 2000) < 1e-9 and abs(iv["D-F"].iloc[8] - 505 / 2000) < 1e-9, iv["D-F"].tolist()
    assert abs(iv["dm_rate"].iloc[3] - 1005) < 1e-9 and abs(iv["DF_MBps"].iloc[3] - 40 * 512 / MB) < 1e-9
    dmap = {int(g): 5.0 for g in R["g"]}
    for w, n_expect in ((1, 120), (2, 60), (5, 24), (10, 12)):
        F = window_frame(T, w, dmap, [5.0], 2000.0)
        assert len(F) == n_expect, (w, len(F))
        v = F["v_C-S"].to_numpy(bool)
        assert int((~v).sum()) == ({1: 2, 2: 0, 5: 2, 10: 0}[w]), (w, int((~v).sum()))   # the missing second 95
        late = F[(F["t0"] >= s0 + 70) & v]
        assert np.allclose(late["C-S"], 0.25, atol=2e-3) and np.allclose(late["C-U"], 0.25, atol=2e-3), (w, late["C-S"].tolist()[:3])
        assert np.allclose(late["C-I"], 0.25, atol=2e-3) and np.allclose(late["D-F"], 0.2525, atol=2e-3)
        assert np.allclose(late["M-F"], 0.275) and np.allclose(late["M-A"], 400.0)
        early = F[(F["t1"] <= s0 + 60) & v]
        assert np.allclose(early["C-S"], 0.0, atol=2e-3) and np.allclose(early["M-F"], 0.025)
        G = X.Grid(F)
        fs, fe = s0 + 60.5, s0 + 119.0
        for m in ("C-S", "C-U", "C-I", "M-F", "D-F", "M-A"):
            d = X.detect(G, m, *X.PRIMARY[m], fs, fe)
            want = (math.floor(60.5 / w) + 2) * w - 60.5 + (0.002 if ((math.floor(60.5 / w) + 2) * w) % 10 == 0 else 0.0)
            if w == 10:                                        # the onset window (60, 70] is 0.95 fault: it already counts
                want = 80.002 - 60.5
            assert d["td_s"] is not None and abs(d["td_s"] - want) < 1e-6, (w, m, d, want)
        assert len(onsets_w(G, "M-F", w)) == (2 if w in (1, 5) else 1)   # w = 1, 5: the missing second ends the run
    j = consumed_s("kt-fault-disk.service: Consumed 3min 37.872s CPU time.")
    assert abs(j - 217.872) < 1e-9 and abs(consumed_s("x: Consumed 1.546s CPU time.") - 1.546) < 1e-9
    assert TS.match("2026-10-27T20:06:13.492002+00:00 d02 systemd[1]: Started kt-fault-mem.service - x").group(4) == "systemd"
    print("selftest: ok")
    return 0


# ---------------------------------------------------------------------------------------------- report
def load_out(base, archive, arm, dry=False):
    d = os.path.join(base, f"{archive}-{arm}")
    f, h = os.path.join(d, "dry-fault" if dry else "fault"), os.path.join(d, "dry-healthy" if dry else "healthy")
    o = {}
    if os.path.exists(os.path.join(f, "ledger_matrix.csv")):
        for k, name in (("matrix", "ledger_matrix"), ("det", "detection"), ("trade", "tradeoff_detection"), ("naming", "naming"),
                        ("H", "mem_H"), ("fine", "finer_detection"), ("fine_day", "finer_fault_day_onsets"),
                        ("day_onsets", "fault_day_onsets")):
            try:
                o[k] = pd.read_csv(os.path.join(f, name + ".csv"))
            except pd.errors.EmptyDataError:
                o[k] = pd.DataFrame()
        o["run_fault"] = json.load(open(os.path.join(f, "run.json")))
    if os.path.exists(os.path.join(h, "onset_counts.csv")):
        for k, name in (("counts", "onset_counts"), ("levels", "levels"), ("onsets", "onsets"), ("share", "share_beyond"),
                        ("fine_counts", "finer_onset_counts")):
            o[k] = pd.read_csv(os.path.join(h, name + ".csv"))
        o["run_healthy"] = json.load(open(os.path.join(h, "run.json")))
    return o


def judged_group(o):
    return "judged" if (o["counts"]["group"] == "judged").any() else "selftest"


def quiet_of(o, m, a):
    C = o["counts"]
    c, mm = X.PRIMARY[m]
    k = C[(C["measure"] == m) & (C["group"] == judged_group(o)) & (C["c"] == c) & (C["m"] == mm)]
    n, nd = int(k["onsets"].sum()), float(k["node_days"].sum())
    return {"onsets": n, "node_days": nd, "rate": n / nd if nd else None, "quiet": n <= a["quiet_max"], "quiet_max": a["quiet_max"],
            "per_node": ", ".join(f"{r['node']} {int(r['onsets'])}" for _, r in k.iterrows())}


def conditions20(o: dict, archive: str, arm: str, eps: list) -> dict:
    """PLAN §5 for memory (M-F) and disk (D-F); readings 6, 7 and 8."""
    a = ARCHIVES[archive]
    M, D = o["matrix"], o["det"]
    byn = {e["n"]: e for e in eps}
    cell = lambda n, m: M[(M["n"] == n) & (M["measure"] == m)].iloc[0]  # noqa: E731
    res = {}
    # ---- memory, M-F
    me = []
    for _, h in (o["H"].iterrows() if len(o["H"]) else []):
        n = int(h["n"])
        d = D[(D["measure"] == "M-F") & (D["n"] == n)].iloc[0]
        td = X.tdv(d["td_s"])
        steal = float(cell(n, "steal")["whole_fault"])
        ratio = float(h["mf_rise_over_H_used"])
        e = {"n": n, "fault": h["fault"], "level_pct": int(h["level_pct"]), "node": h["node"], "H_used": h["H_used"],
             "H_used_mb": float(h["H_used_mb"]), "H_used_share": float(h["H_used_share"]), "H_plan_mb": float(h["H_plan_mb"]),
             "H_plan_share": float(h["H_plan_share"]), "N_journal_mb": X.tdv(h["N_journal_mb"]),
             "baseline": float(h["mf_baseline"]), "mean_min2_5": float(h["mf_min2_5"]), "rise": float(h["mf_rise"]),
             "first_full": float(cell(n, "M-F")["first_full"]), "first_after_end": float(cell(n, "M-F")["first_after_end"]),
             "ratio": ratio, "ratio_plan": float(h["mf_rise_over_H_plan"]), "td_s": td, "alarm_at_onset": bool(d["alarm_at_onset"]),
             "uses_baseline": bool(d["uses_baseline"]), "first_interval_at_level_s": X.tdv(d["first_interval_at_level_s"]),
             "steal_fault": steal, "other_anon_rise_mb": float(h["other_anon_rise_mb"]), "mlocked_rise_mb": float(h["mlocked_rise_mb"])}
        e["speed_ok"] = td is not None and td <= X.SPEED_S
        e["size_ok"] = bool(abs(ratio - 1) <= X.SIZE_TOL)
        e["size_ok_plan"] = bool(abs(e["ratio_plan"] - 1) <= X.SIZE_TOL)
        e["size_e8"] = bool(abs(ratio - 1) <= 0.10)
        e["size_read"] = not (arm == "shared" and not steal < X.STEAL_MAX)
        me.append(e)
    c = {"episodes": me, "speed": all(e["speed_ok"] for e in me), "size": all(e["size_ok"] for e in me if e["size_read"]),
         "size_plan_H": all(e["size_ok_plan"] for e in me if e["size_read"])}
    if "counts" in o:
        c.update(quiet_of(o, "M-F", a))
        c["status"] = "met" if (c["speed"] and c["size"] and c["quiet"]) else "not met"
    res["M-F"] = c
    # ---- disk, D-F
    de = []
    for e0 in [e for e in eps if e["fault"] == "disk"]:
        n = e0["n"]
        r = cell(n, "D-F")
        d = D[(D["measure"] == "D-F") & (D["n"] == n)].iloc[0]
        td = X.tdv(d["td_s"])
        inj = float(e0["params"][0])
        steal = float(cell(n, "steal")["whole_fault"])
        ratio = float(r["rise"]) / inj
        e = {"n": n, "fault": "disk", "level_pct": int(e0["level_pct"]), "node": e0["node"], "injected": inj,
             "iops": o["run_fault"]["iops"][e0["node"]], "baseline": float(r["baseline"]), "first_full": float(r["first_full"]),
             "mean_min2_5": float(r["mean_min2_5"]), "rise": float(r["rise"]), "ratio": ratio,
             "first_after_end": float(r["first_after_end"]), "td_s": td, "alarm_at_onset": bool(d["alarm_at_onset"]),
             "uses_baseline": bool(d["uses_baseline"]), "first_interval_at_level_s": X.tdv(d["first_interval_at_level_s"]),
             "steal_fault": steal, "mbps_base": float(cell(n, "DF_MBps")["baseline"]), "mbps_rise": float(cell(n, "DF_MBps")["rise"]),
             "dm_base": float(cell(n, "dm_rate")["baseline"]), "dm_min2_5": float(cell(n, "dm_rate")["mean_min2_5"]),
             "dm_rise": float(cell(n, "dm_rate")["rise"]), "vda_rise": float(cell(n, "vda_rate")["rise"]),
             "sl_rise": float(cell(n, "sl_rate")["rise"])}
        e["cap_reads_s"] = int(int(e["iops"]) * inj)
        e["rise_reads_s"] = e["rise"] * e["iops"]
        e["speed_ok"] = td is not None and td <= X.SPEED_S
        e["size"] = "not decidable" if ratio < 1 - DISK_INJ_TOL else ("not met" if ratio > 1 + DISK_INJ_TOL else "met")
        e["size_read"] = not (arm == "shared" and not steal < X.STEAL_MAX)
        de.append(e)
    sizes = [e["size"] for e in de if e["size_read"]]
    c = {"episodes": de, "speed": all(e["speed_ok"] for e in de),
         "size": "not met" if "not met" in sizes else ("not decidable" if "not decidable" in sizes else "met")}
    if "counts" in o:
        c.update(quiet_of(o, "D-F", a))
        if not (c["speed"] and c["quiet"]) or c["size"] == "not met":
            c["status"] = "not met"
        else:
            c["status"] = "met" if c["size"] == "met" else "not decidable on size"
    res["D-F"] = c
    return res


def expectations20(o: dict, cond: dict, archive: str) -> dict:
    E = {}
    mf, df = cond["M-F"], cond["D-F"]
    E["E8"] = {"size": all(e["size_e8"] for e in mf["episodes"]), "speed": mf["speed"], "onsets": mf.get("onsets"),
               "quiet0": mf.get("onsets") == 0}
    E["E8"]["held"] = bool(E["E8"]["size"] and E["E8"]["speed"] and E["E8"]["quiet0"])
    small = [e for e in df["episodes"] if abs(e["injected"] - 0.25) < 1e-9] if archive != "confirm" else \
        [e for e in df["episodes"] if e["node"] == "d04"]
    E["E9"] = {"size_025": all(0.2375 <= e["rise"] <= 0.2625 for e in small), "n_025": len(small), "speed": df["speed"],
               "dm_not_up": all(e["dm_rise"] <= 0 for e in df["episodes"]), "onsets": df.get("onsets"),
               "quiet3": (df.get("onsets") is not None and df["onsets"] <= 3)}
    E["E9"]["held"] = bool(E["E9"]["size_025"] and E["E9"]["speed"] and E["E9"]["dm_not_up"] and E["E9"]["quiet3"])
    F = o["fine"]
    e10 = {}
    for m in ("C-S", "C-U", "C-I"):
        f1 = F[(F["measure"] == m) & (F["w"] == 1) & F["fault"].isin(["cpu", "cpu_large"])]
        tds = [X.tdv(v) for v in f1["td_s"]]
        r = {"td_1s": tds, "at_onset_1s": int(f1["alarm_at_onset"].sum()),
             "within_5s": all(t is not None and t <= 5.0 for t in tds)}
        if "fine_counts" in o:
            Cc = o["fine_counts"]
            for w in WIDTHS:
                k = Cc[(Cc["measure"] == m) & (Cc["w"] == w)]
                r[f"onsets_{w}s"] = int(k["onsets"].sum())
                r[f"rate_{w}s"] = float(k["onsets"].sum() / k["node_days"].sum()) if k["node_days"].sum() else None
            r["rate_higher"] = bool(r["rate_1s"] is not None and r["rate_10s"] is not None and r["rate_1s"] > r["rate_10s"])
            r["held"] = bool(r["within_5s"] and r["rate_higher"])
        e10[m] = r
    E["E10"] = e10
    return E


def rng(vals, nd=4):
    v = [x for x in vals if x is not None and np.isfinite(x)]
    if not v:
        return "–"
    return f"{min(v):.{nd}f}" if len(v) == 1 or min(v) == max(v) else f"{min(v):.{nd}f} to {max(v):.{nd}f}"


def tdtxt(td, at_onset=False, nd=1):
    return "at onset" if at_onset else ("none" if td is None else f"{td:.{nd}f}")


def section(o: dict, archive: str, arm: str, eps: list, x19: dict) -> tuple[str, dict]:
    a = ARCHIVES[archive]
    cond = conditions20(o, archive, arm, eps)
    E = expectations20(o, cond, archive)
    M, D = o["matrix"], o["det"]
    L = [f"## {archive} archive, {arm} arm\n"]
    jg = judged_group(o) if "counts" in o else None
    # the go-on rule
    cpu = (x19 or {}).get("go_on_cpu") or {}
    mf, df = cond["M-F"], cond["D-F"]
    L.append("### The go-on rule (PLAN §5), memory and disk\n")
    rows = []
    for m, c in (("M-F", mf), ("D-F", df)):
        ep = c["episodes"]
        speed = f"{'met' if c['speed'] else 'not met'}: " + ", ".join(tdtxt(e["td_s"], e["alarm_at_onset"]) for e in ep) + " s"
        if m == "M-F":
            size = f"{'met' if c['size'] else 'not met'}: rise ÷ (H ÷ MemTotal) " + ", ".join(f"{e['ratio']:.4f}" for e in ep)
        else:
            size = f"{c['size']}: rise ÷ injected " + ", ".join(f"{e['ratio']:.4f} ({e['size']})" for e in ep)
        quiet = (f"{'met' if c['quiet'] else 'not met'}: {c['onsets']} onsets in {c['node_days']:.2f} node-days "
                 f"({c['rate']:.3f} per node-day; at most {c['quiet_max']})") if "onsets" in c else "not computed"
        rows.append({"class": "memory (M-F)" if m == "M-F" else "disk (D-F)", "speed": speed, "size": size, "quiet": quiet,
                     "class is": c.get("status", "–")})
    L.append(X.md(rows, [(k, k) for k in ("class", "speed", "size", "quiet", "class is")]))
    outcome = None
    if "status" in mf and "status" in df and cpu:
        classes = {"CPU": "met" if cpu.get("met") else "not met", "memory": mf["status"], "disk": df["status"]}
        go = bool(cpu.get("met")) and "not met" not in classes.values()
        strict = bool(cpu.get("met")) and all(v == "met" for v in classes.values())
        outcome = {"classes": classes, "cpu_form": cpu.get("form"), "go_on": go, "go_on_if_not_decidable_counts_as_not_met": strict}
        L.append(f"\n**Outcome by the rule ({'decides' if archive == 'confirm' else 'beside; does not decide'}): "
                 f"{'go on' if go else 'not met'}** — CPU {classes['CPU']}" + (f" with {cpu.get('form')}" if cpu.get("met") else "")
                 + f" (EXPLORE-19), memory {classes['memory']} (M-F), disk {classes['disk']} (D-F)."
                 + (f" If a size that is not decidable were counted as not met: {'go on' if strict else 'not met'}." if go != strict else ""))
    # memory episodes
    L.append("\n### The memory episodes: H and M-F\n")
    L.append(X.md(mf["episodes"], [("ep", "n"), ("load %", "level_pct"), ("node", "node"),
                                   ("H, plan (MB)", lambda e: f"{e['H_plan_mb']:.1f}"), ("N, journal (MB)", lambda e: X.fmt(e["N_journal_mb"], 0)),
                                   ("H used ÷ MemTotal", lambda e: f"{e['H_used_share']:.4f} ({e['H_used']})"),
                                   ("M-F baseline", lambda e: f"{e['baseline']:.4f}"), ("first full", lambda e: f"{e['first_full']:.4f}"),
                                   ("mean min 2–5", lambda e: f"{e['mean_min2_5']:.4f}"), ("rise", lambda e: f"{e['rise']:.4f}"),
                                   ("rise ÷ H used", lambda e: f"{e['ratio']:.4f}"), ("rise ÷ H plan", lambda e: f"{e['ratio_plan']:.4f}"),
                                   ("Mlocked rise (MB)", lambda e: f"{e['mlocked_rise_mb']:.0f}"),
                                   ("detection s", lambda e: tdtxt(e["td_s"], e["alarm_at_onset"])),
                                   ("first interval at level s", lambda e: X.fmt(e["first_interval_at_level_s"], 1)),
                                   ("after end", lambda e: f"{e['first_after_end']:.4f}")]))
    L.append("\n### The disk episodes: D-F\n")
    L.append(X.md(df["episodes"], [("ep", "n"), ("load %", "level_pct"), ("node", "node"), ("injected", lambda e: f"{e['injected']:.2f}"),
                                   ("cap reads/s", "cap_reads_s"), ("measured IOPS", lambda e: f"{e['iops']:.1f}"),
                                   ("D-F baseline", lambda e: f"{e['baseline']:.4f}"), ("first full", lambda e: f"{e['first_full']:.4f}"),
                                   ("mean min 2–5", lambda e: f"{e['mean_min2_5']:.4f}"), ("rise", lambda e: f"{e['rise']:.4f}"),
                                   ("rise in I/O per s", lambda e: f"{e['rise_reads_s']:.0f}"), ("rise ÷ injected", lambda e: f"{e['ratio']:.4f}"),
                                   ("size", "size"), ("bytes form: baseline, rise (MB/s)", lambda e: f"{e['mbps_base']:.2f}, {e['mbps_rise']:+.2f}"),
                                   ("data device I/O per s: baseline → min 2–5", lambda e: f"{e['dm_base']:.0f} → {e['dm_min2_5']:.0f}"),
                                   ("detection s", lambda e: tdtxt(e["td_s"], e["alarm_at_onset"])), ("after end", lambda e: f"{e['first_after_end']:.4f}")]))
    # all episodes
    L.append("\n### All episodes: M-F and D-F, and the primary rules that fired\n")
    rows = []
    for e0 in eps:
        n = e0["n"]
        r = {"ep": n, "fault": e0["fault"], "load %": e0["level_pct"], "node": e0["node"]}
        for m in RAW_MEAS:
            c = M[(M["n"] == n) & (M["measure"] == m)].iloc[0]
            d = D[(D["n"] == n) & (D["measure"] == m)].iloc[0]
            r[f"{m}: baseline; rise; detection s"] = f"{c['baseline']:.4f}; {c['rise']:+.4f}; {tdtxt(X.tdv(d['td_s']), bool(d['alarm_at_onset']))}"
        c = M[(M["n"] == n) & (M["measure"] == "dm_rate")].iloc[0]
        r["data device I/O per s: baseline → min 2–5"] = f"{c['baseline']:.0f} → {c['mean_min2_5']:.0f}"
        r["primary rules fired"] = o["naming"][o["naming"]["n"] == n]["primary_rules_fired"].iloc[0]
        rows.append(r)
    L.append(X.md(rows, [(k, k) for k in rows[0]]))
    if len(o.get("day_onsets", [])):
        Do = o["day_onsets"]
        outside = Do[Do["inside_fault_of_episode"].isna()]
        L.append(f"\nOnsets of the primary rules on the fault day, on any node: " + "; ".join(
            f"{m} {int((Do['measure'] == m).sum())} ({int((outside['measure'] == m).sum())} outside any fault)" for m in RAW_MEAS) + ".")
        if len(outside):
            L.append("\n" + X.md(outside.to_dict("records"), [(k, k) for k in ("node", "measure", "utc", "length_s", "peak", "in_episode_window")]))
    else:
        L.append("\nNo onset of M-F or D-F on the fault day outside the list above (none at all).")
    summ = {"conditions": cond, "expectations": E, "outcome": outcome}
    if "counts" in o:
        Lv, C, Sh = o["levels"], o["counts"], o["share"]
        L.append(f"\n### The healthy days ({jg} days {a['judged'] if jg == 'judged' else a['train']})\n")
        lv_rows = []
        lvls = [x for x in ["idle"] + [str(v) for v in sorted({int(x) for x in Lv["level"] if str(x).isdigit()})] + ["all"]]
        for name in lvls:
            r = {"load %": "all intervals" if name == "all" else name}
            for m in RAW_MEAS + ["other_anon_mb", "dm_rate"]:
                k = Lv[(Lv["group"] == jg) & (Lv["measure"] == m) & (Lv["level"].astype(str) == name)]
                r[f"{m}: median, lowest to highest node"] = rng(k["median"], 4 if m in RAW_MEAS else 0)
            lv_rows.append(r)
        L.append(X.md(lv_rows, [(k, k) for k in lv_rows[0]]))
        pr = []
        for m in RAW_MEAS:
            k = Lv[(Lv["group"] == jg) & (Lv["measure"] == m) & (Lv["level"] == "all")]
            pr.append({"measure": m, "median": rng(k["median"]), "99th percentile": rng(k["p99"]), "99.9th percentile": rng(k["p99_9"]),
                       "largest interval": rng(k["max"]), "smallest": rng(k["min"])})
        L.append("\nOver all intervals, per node (lowest to highest node):\n\n" + X.md(pr, [(k, k) for k in pr[0]]))
        hr = []
        for m in RAW_MEAS:
            c, mm = X.PRIMARY[m]
            r = {"measure": m}
            for gname in sorted(set(C["group"])):
                k = C[(C["measure"] == m) & (C["group"] == gname) & (C["c"] == c) & (C["m"] == mm)]
                nd = float(k["node_days"].sum())
                bd = {}
                for s_ in k["by_day"]:
                    for d_, v_ in json.loads(s_).items():
                        bd[d_] = bd.get(d_, 0) + v_
                sh = Sh[(Sh["measure"] == m) & (Sh["group"] == gname) & (Sh["c"] == c)]
                r[f"{gname}: onsets"] = int(k["onsets"].sum())
                r[f"{gname}: node-days"] = f"{nd:.2f}"
                r[f"{gname}: per node-day"] = f"{k['onsets'].sum() / nd:.3f}" if nd else "–"
                r[f"{gname}: by day"] = ", ".join(f"day {d_}: {v_}" for d_, v_ in bd.items())
                r[f"{gname}: by node"] = ", ".join(f"{q['node']} {int(q['onsets'])}" for _, q in k.iterrows())
                r[f"{gname}: share of valid intervals at or above"] = f"{100 * sh['at_or_beyond'].sum() / max(1, sh['valid'].sum()):.3f}%"
            hr.append(r)
        L.append("\nOnsets of the primary rules:\n\n" + X.md(hr, [(k, k) for k in hr[0]]))
        Ol = o["onsets"]
        if len(Ol):
            L.append(f"\nEvery onset ({len(Ol)}):\n\n" + X.md(Ol.to_dict("records"), [(k, k) for k in (
                "group", "measure", "node", "day", "utc", "length_s", "peak", "level_pct", "in_repair", "transient", "seg", "phase")]))
        else:
            L.append("\nNo onset of M-F or D-F on any healthy day.")
        # trade-off
        tr = []
        Tr = o["trade"]
        for m in RAW_MEAS:
            for c in X.GRID_C[m]:
                for mm in X.GRID_M:
                    k = C[(C["measure"] == m) & (C["group"] == jg) & (C["c"] == c) & (C["m"] == mm)]
                    t = Tr[(Tr["measure"] == m) & (Tr["c"] == c) & (Tr["m"] == mm) & Tr["fault"].isin(CLASS_OF[m])]
                    tr.append({"measure": m, "level": c, "m": mm, "onsets": int(k["onsets"].sum()),
                               "per node-day": f"{k['onsets'].sum() / k['node_days'].sum():.3f}",
                               "detection s, the class's episodes in order": ", ".join(
                                   tdtxt(X.tdv(v), bool(ao), 0) for v, ao in zip(t["td_s"], t["alarm_at_onset"]))})
        L.append("\n### Trade-off\n\n" + X.md(tr, [(k, k) for k in tr[0]]))
        summ["tradeoff"] = tr
    # finer windows
    F = o["fine"]
    L.append("\n### Finer windows (§8 item 4, §13 point 11, §14 point 4): detection times, R(primary level, 2)\n")
    fr = []
    for m in ALL_MEAS:
        for w in WIDTHS:
            k = F[(F["measure"] == m) & (F["w"] == w) & F["fault"].isin(CLASS_OF[m])]
            r = {"measure": m, "window s": w if w != 10 else "10 (from the raw records)",
                 "detection s, the class's episodes in order": ", ".join(tdtxt(X.tdv(v), bool(ao)) for v, ao in zip(k["td_s"], k["alarm_at_onset"])),
                 "run begun in the baseline": int(k["uses_baseline"].sum())}
            if "fine_counts" in o:
                q = o["fine_counts"][(o["fine_counts"]["measure"] == m) & (o["fine_counts"]["w"] == w)]
                nd = float(q["node_days"].sum())
                r["judged-day onsets"] = int(q["onsets"].sum())
                r["node-days"] = f"{nd:.2f}"
                r["per node-day"] = f"{q['onsets'].sum() / nd:.3f}" if nd else "–"
                r["by node"] = ", ".join(f"{z['node']} {int(z['onsets'])}" for _, z in q.iterrows())
                r["share of valid windows at or beyond"] = f"{100 * q['at_or_beyond'].sum() / max(1, q['valid'].sum()):.3f}%"
            fr.append(r)
    L.append(X.md(fr, [(k, k) for k in fr[0]]))
    summ["finer"] = fr
    oth = F[~F.apply(lambda r: r["fault"] in CLASS_OF[r["measure"]], axis=1) & (F["td_s"].notna() | F["alarm_at_onset"])]
    if len(oth):
        g = oth.groupby(["measure", "w"]).apply(lambda q: ", ".join(f"{int(r['n'])} ({r['fault']}: {tdtxt(X.tdv(r['td_s']), bool(r['alarm_at_onset']))})" for _, r in q.iterrows()))
        L.append("\nDetections outside the measure's class, by measure and window:\n\n" + X.md(
            [{"measure": m, "window s": w, "episodes (fault: detection s)": v} for (m, w), v in g.items()],
            [(k, k) for k in ("measure", "window s", "episodes (fault: detection s)")]))
    if len(o.get("fine_day", [])):
        fd = o["fine_day"].groupby(["measure", "w"])[["onsets", "inside_a_fault", "outside"]].sum().reset_index()
        L.append("\nFault day, all nodes, onsets by window (inside a fault; outside any fault):\n\n" + X.md(
            fd.to_dict("records"), [("measure", "measure"), ("window s", "w"), ("onsets", "onsets"), ("inside a fault", "inside_a_fault"), ("outside", "outside")]))
    # expectations
    L.append("\n### Expectations E8–E10" + ("" if archive == "confirm" else " (read on this archive beside; the plan asks them of the confirmatory archive)") + "\n")
    e8, e9 = E["E8"], E["E9"]
    er = [{"": "E8", "outcome": "held" if e8["held"] else "not held",
           "numbers": f"rise ÷ H: {', '.join(f'{e['ratio']:.4f}' for e in mf['episodes'])} (within ±10%: {e8['size']}); detection "
                      f"{', '.join(tdtxt(e['td_s'], e['alarm_at_onset']) for e in mf['episodes'])} s (within 30 s: {e8['speed']}); judged-day onsets {e8['onsets']}"},
          {"": "E9", "outcome": "held" if e9["held"] else "not held",
           "numbers": f"rise in the {e9['n_025']} episodes at 0.25: {', '.join(f'{e['rise']:.4f}' for e in df['episodes'] if abs(e['injected'] - 0.25) < 1e-9)} "
                      f"(within 0.2375–0.2625: {e9['size_025']}); detection {', '.join(tdtxt(e['td_s'], e['alarm_at_onset']) for e in df['episodes'])} s "
                      f"(within 30 s: {e9['speed']}); data device's rate, rise: {', '.join(f'{e['dm_rise']:+.0f}' for e in df['episodes'])} I/O per s "
                      f"(does not rise: {e9['dm_not_up']}); judged-day onsets {e9['onsets']}"}]
    for m, r in E["E10"].items():
        er.append({"": f"E10, {m}", "outcome": ("held" if r.get("held") else "not held") if "held" in r else "–",
                   "numbers": f"1-s windows: detection {', '.join(tdtxt(t) for t in r['td_1s'])} s"
                              + (f" ({r['at_onset_1s']} at onset)" if r["at_onset_1s"] else "") + f" (all within 5 s: {r['within_5s']})"
                              + (f"; judged-day onsets per node-day {r['rate_1s']:.2f} (1 s), {r['rate_2s']:.2f} (2 s), {r['rate_5s']:.2f} (5 s), "
                                 f"{r['rate_10s']:.3f} (10 s); higher with 1 s: {r['rate_higher']}" if "rate_1s" in r else "")})
    L.append(X.md(er, [(k, k) for k in ("", "outcome", "numbers")]))
    return "\n".join(L) + "\n", summ


def cmd_report(args):
    dry = bool(args.dry)
    tab = os.path.join(args.out, "dry-tables") if dry else os.path.join(EXPL, "tables")
    os.makedirs(tab, exist_ok=True)
    x19 = json.load(open(os.path.join(EXPL, "tables", "x19_summary.json")))
    parts = ["# EXPLORE-20: the capacity ledger on the raw 1-s records — tables as generated (exploratory; decides nothing)\n",
             f"Generated by `sigphi/tests/x20_ledger_raw.py report`{' --dry (TRAINING DAYS ONLY, a crash test)' if dry else ''}. "
             "Plan: `PLAN-19-20.md` with §13 and §14. Rise = mean over fault minutes 2–5 less the baseline mean; detection times "
             "from `fault_start`.\n"]
    summary = {}
    for archive, a in ARCHIVES.items():
        for arm in a["arms"]:
            o = load_out(args.out, archive, arm, dry)
            if "matrix" not in o:
                continue
            eps = X.read_episodes(a, arm)
            txt, summ = section(o, archive, arm, eps, x19.get(f"{archive}_{arm}"))
            parts.append(txt)
            rp = os.path.join(args.out, f"replication{'-dry' if dry else ''}-{archive}-{arm}.json")
            if os.path.exists(rp):
                summ["replication"] = json.load(open(rp))
            summary[f"{archive}_{arm}"] = summ
            pre = f"x20_{archive}_{arm}_"
            for k, name in (("matrix", "ledger_matrix"), ("det", "detection"), ("naming", "naming"), ("H", "mem_H"),
                            ("fine", "finer_detection"), ("fine_day", "finer_fault_day_onsets"), ("day_onsets", "fault_day_onsets"),
                            ("counts", "onset_counts"), ("levels", "levels"), ("onsets", "onsets"), ("share", "share_beyond"),
                            ("fine_counts", "finer_onset_counts")):
                if k in o:
                    o[k].to_csv(os.path.join(tab, pre + name + ".csv"), index=False)
    # the builder's record
    b = []
    for archive in ARCHIVES:
        d = os.path.join(args.out, "tables1s-dry" if dry else "tables1s", archive)
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if f.endswith(".json"):
                j = json.load(open(os.path.join(d, f)))
                b.append({"archive": archive, "node": j["node"], "days": " ".join(str(x) for x in j["days"]), "files": j["files"],
                          "records": j["records"], "duplicates dropped": j["dropped_duplicates"], "table MB": round(j["bytes"] / 1e6, 1),
                          "run s": j["run_s"], "peak memory MB": j["peak_rss_mb"]})
    if b:
        parts.append("## The builder: the per-node 1-s tables\n\n" + X.md(b, [(k, k) for k in b[0]]) + "\n")
        summary["builder"] = b
    jp = os.path.join(args.out, "journal_fault_lines.csv")
    if os.path.exists(jp) and not dry:
        J = pd.read_csv(jp)
        J.to_csv(os.path.join(tab, "x20_journal_fault_lines.csv"), index=False)
        parts.append("## The fault tool's own lines in the node journals, 27 October (confirmatory archive)\n\n" + X.md(
            J.to_dict("records"), [("ep", "n"), ("fault", "fault"), ("load %", "level_pct"), ("node", "node"),
                                   ("sudo call before fault_start s", "sudo_start_before_fault_start_s"),
                                   ("unit started before fault_start s", "unit_started_before_fault_start_s"),
                                   ("unit stopped before fault_end s", "unit_stopped_before_fault_end_s"),
                                   ("unit ran s", "unit_run_s"), ("--vm-bytes MB", lambda r: X.fmt(X.tdv(r["vm_bytes_mb"]), 0)),
                                   ("--rate_iops", lambda r: X.fmt(X.tdv(r["rate_iops"]), 0)),
                                   ("unit consumed CPU s", lambda r: X.fmt(X.tdv(r["unit_consumed_cpu_s"]), 3))]) + "\n")
        summary["journal"] = J.to_dict("records")
    nd = os.path.join(args.out, "note2")
    if os.path.exists(os.path.join(nd, "point2_forms.csv")) and not dry:
        P = pd.read_csv(os.path.join(nd, "point2_forms.csv"))
        P.to_csv(os.path.join(tab, "x20_note2_point2_forms.csv"), index=False)
        for name in ("point3_onsets_day_node", "point3_onsets_day_level", "point3_onsets_by_step", "point3_screen",
                     "point3_named_by_day_level", "point3_schedule_by_day"):
            pd.read_csv(os.path.join(nd, name + ".csv")).to_csv(os.path.join(tab, f"x20_note2_{name}.csv"), index=False)
        parts.append("## §14 point 2: the three forms in the `ddelay` and `disk` episodes (interval tables only)\n")
        for (archive, arm), Q in P.groupby(["archive", "arm"], sort=False):
            rows = []
            for (n, fault, lvl, node), q in Q.groupby(["n", "fault", "level_pct", "node"], sort=False):
                v = {r["measure"]: r for _, r in q.iterrows()}
                rows.append({"ep": n, "fault": fault, "load %": lvl, "node": node,
                             **{f"{m}: baseline → min 2–5 (rise)": f"{v[m]['baseline']:.4f} → {v[m]['mean_min2_5']:.4f} ({v[m]['rise']:+.4f})"
                                for m in ("C-S", "C-U", "sys_part", "C-I", "shortfall")},
                             "system's sys share, rise": f"{v['sys_all']['rise']:+.4f}", "Cassandra's sys share, rise": f"{v['cass_sys']['rise']:+.4f}",
                             "system's user share, rise": f"{v['user_all']['rise']:+.4f}", "Cassandra's user share, rise": f"{v['cass_user']['rise']:+.4f}",
                             "iowait, rise": f"{v['iowait']['rise']:+.4f}", "irq + softirq, rise": f"{v['irqsoft']['rise']:+.4f}",
                             "C-I rise − C-S rise": f"{v['C-I']['rise'] - v['C-S']['rise']:+.4f}"})
            parts.append(f"{archive} archive, {arm} arm (sys_part = C-S − C-U):\n\n" + X.md(rows, [(k, k) for k in rows[0]]) + "\n")
        summary["note2_point2"] = P.to_dict("records")
        parts.append("## §14 point 3: C-S's onsets on days 2–6 (interval tables only)\n")
        for name, title in (("point3_onsets_day_node", "by day and node"), ("point3_onsets_day_level", "by day and load level"),
                            ("point3_onsets_by_step", "by step")):
            Q = pd.read_csv(os.path.join(nd, name + ".csv"))
            parts.append(f"{title}:\n\n" + X.md(Q.to_dict("records"), [(k, k) for k in Q.columns]) + "\n")
        Q = pd.read_csv(os.path.join(nd, "point3_screen.csv"))
        parts.append("The screen: every numeric column, days 2–3 against days 4–10 at the same node and load level (the first 40 rows, "
                     "and every quantity the note names):\n\n" + X.md(
                         pd.concat([Q.head(40), Q[Q["named_in_the_note"]]]).drop_duplicates(subset="column").to_dict("records"),
                         [("column", "column"), ("per s", "per_second"), ("cells", "cells"),
                          ("cells where days 2 and 3 are both outside days 4–10", "cells_days2_3_both_outside_the_range_of_days4_10"),
                          ("median z", lambda r: f"{r['median_z']:+.2f}"), ("day 2", lambda r: f"{r['day2_median_over_cells']:.5g}"),
                          ("day 3", lambda r: f"{r['day3_median_over_cells']:.5g}"), ("days 4–10", lambda r: f"{r['days4_10_median_over_cells']:.5g}"),
                          ("named", "named_in_the_note")]) + "\n")
        Q = pd.read_csv(os.path.join(nd, "point3_named_by_day_level.csv"))
        for col in ("C-S", "C-U", "sys_part", "shortfall", "x_disk", "d_j_cp_bytes", "j_tbl_pending_compactions"):
            q = Q[Q["column"] == col]
            piv = {}
            for _, r in q.iterrows():
                piv.setdefault(int(r["level"]), {})[int(r["day"])] = f"{r['lo']:.4g} to {r['hi']:.4g}"
            days = sorted({int(d) for d in q["day"]})
            rows = [{"load %": L_, **{f"day {d}": piv[L_].get(d, "–") for d in days}} for L_ in sorted(piv)]
            parts.append(f"`{col}`, median per node and load level, lowest to highest node, by day:\n\n" + X.md(rows, [(k, k) for k in rows[0]]) + "\n")
    with open(os.path.join(tab, "x20_report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    X.wjson(os.path.join(tab, "x20_summary.json"), summary)
    for k, v in summary.items():
        if isinstance(v, dict) and v.get("outcome"):
            print(k, json.dumps(X.clean(v["outcome"])))
    print("report ->", os.path.join(tab, "x20_report.md"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("build", "replicate", "fault", "healthy"):
        p = sub.add_parser(name)
        p.add_argument("--archive", choices=list(ARCHIVES), required=True)
        p.add_argument("--arm", required=True)
        p.add_argument("--out", required=True)
        if name == "build":
            p.add_argument("--node", required=True)
            p.add_argument("--days", default=None, help="crash test: build these days only, into tables1s-dry (training days)")
        if name == "fault":
            p.add_argument("--dry-shift-days", type=int, default=0,
                           help="crash test: move the episodes back this many days, onto a training day")
        if name in ("replicate", "healthy"):
            p.add_argument("--dry", action="store_true", help="crash test on the training days (tables1s-dry)")
    sub.add_parser("selftest")
    p = sub.add_parser("journal")
    p.add_argument("--dir", required=True)
    p.add_argument("--out", required=True)
    for name in ("note2", "note2-load", "report"):
        p = sub.add_parser(name)
        p.add_argument("--out", required=True)
        p.add_argument("--dry", action="store_true", help="a crash test on training days only (report: into <out>/dry-tables)")
    args = ap.parse_args()
    if args.cmd == "selftest":
        return cmd_selftest(args)
    if args.cmd == "journal":
        return cmd_journal(args)
    if args.cmd == "note2":
        return cmd_note2(args)
    if args.cmd == "note2-load":                              # added after the first full run (see cmd_note2_load)
        return cmd_note2_load(args)
    if args.cmd == "report":
        return cmd_report(args)
    if args.arm not in ARCHIVES[args.archive]["arms"]:
        raise SystemExit(f"arm {args.arm} is not in the {args.archive} archive")
    return {"build": cmd_build, "replicate": cmd_replicate, "fault": cmd_fault, "healthy": cmd_healthy}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main() or 0)
