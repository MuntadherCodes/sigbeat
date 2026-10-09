"""EXPLORATORY (Q1, step 1 of the redesign plan). Build the tables for "does healthy-day drift track compaction state?".

Reads the frozen model and the ingested intervals through ktlib (read only; nothing in ktlib, bin, config, frozen or
the stage files is modified). Writes to results/killtest/explore/tables/:
  residuals.csv.gz         frozen-model residuals on days 2-7, F2 F3 F7 (e) and F5 (n, mu), usable & valid rows
  state.csv.gz             per node and 10-s interval: compaction state, steal fraction, load, data-disk use
  inventory.csv            which compaction-state measures exist and how complete they are
  events.csv               keyspace1.standard1 merges with bytes_in >= 2e9 (history + debug.log durations)
Run from killtest/:  .venv/bin/python results/killtest/explore/q1_build.py
"""
from __future__ import annotations

import glob
import gzip
import io
import json
import os
import re
import sys
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
from ktlib import config as KC                      # noqa: E402
from ktlib.analysis import checks as C              # noqa: E402
from ktlib.analysis.curves import Curve             # noqa: E402
from ktlib.analysis.ingest import load_intervals    # noqa: E402
from ktlib.analysis.stages import _variant, delta0, load_model   # noqa: E402

W = "results/killtest/work"
RK = "results/killtest"
OUT = os.path.join(RK, "explore", "tables")
DAYS = [2, 3, 4, 5, 6, 7]
FIELDS = ["F2", "F3", "F5", "F7"]
RUN_START = pd.Timestamp("2026-10-02 21:00", tz="UTC").timestamp()
RUN_END = pd.Timestamp("2026-10-08 21:00", tz="UTC").timestamp()
BIG = 2.0e9
CPU = ["user", "nice", "sys", "idle", "iowait", "irq", "softirq", "steal"]
STATE_COLS = ["j_tbl_live_sstables", "j_tbl_live_disk_bytes", "j_tbl_pending_compactions", "j_cp_pending",
              "j_storage_load", "d_j_cp_bytes", "d_thr_compaction_ut", "d_thr_compaction_st", "d_thr_compaction_run",
              "d_thr_compaction_wait", "disk_util"]


def residuals(cfg, model):
    rows = []
    for arm in cfg["arms"]:
        ad = C.ArmData(W, cfg, arm, days=DAYS)
        for fid in FIELDS:
            fm = model["arms"][arm][fid]
            v = _variant(fid, fm["variant"])
            for part in v.parts:
                pm = fm["parts"][part.name]
                F = C.part_frame(ad, v, part, fm.get("coef"))
                ps = C.PartSet(F, v.kind, cfg, [2, 3], DAYS, peer=v.peer, scope=v.scope,
                               floor_rate=pm.get("floor_rate", 0.0))
                for u in list(ps.units):
                    if u in pm["units"]:
                        ps.point[u] = Curve.from_dict(pm["units"][u]["curve"])
                E = ps.residuals(ps.point, winsorise=False)
                for u, U in ps.units.items():
                    keep = U.usable & U.valid & np.isfinite(E[u])
                    d = pd.DataFrame({"arm": arm, "node": u, "field": fid, "g": U.g[keep], "day": U.day[keep],
                                      "bin": U.bin[keep]})
                    if v.kind == "cont":
                        d["e"] = E[u][keep]
                    else:
                        d["n"], d["mu"] = U.n[keep], E[u][keep]
                    rows.append(d)
    R = pd.concat(rows, ignore_index=True)
    R["t"] = R["g"] * 10.0
    return R


def state(cfg):
    out = []
    for arm, spec in cfg["arms"].items():
        for n in spec["nodes"]:
            iv = load_intervals(W, n)
            iv = iv[iv["day"].isin(DAYS)]
            d = iv[["t0", "day", "bin", "load_pct"] + [c for c in STATE_COLS if c in iv]].copy()
            tot = sum(iv[f"d_cpu_{c}"].fillna(0) for c in CPU)
            d["steal_frac"] = (iv["d_cpu_steal"] / tot.where(tot > 0)).to_numpy()
            d["node"], d["arm"] = n, arm
            out.append(d)
    return pd.concat(out, ignore_index=True)


def disk_use(nodes):
    """Raw dsk records (every 60 s): data-file-system used fraction, data bytes, largest SSTable."""
    out = []
    for n in nodes:
        for p in sorted(glob.glob(os.path.join(RK, "raw", n, f"{n}-*.jsonl.gz"))):
            with gzip.open(p, "rt", encoding="utf-8") as f:
                for line in f:
                    if '"dsk"' not in line:
                        continue
                    try:
                        r = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    t = r.get("t")
                    if t is None or t < RUN_START - 3 * 3600 or t > RUN_END + 3 * 3600:
                        continue
                    k = r["dsk"]
                    out.append((n, float(t), k.get("used_frac"), k.get("data_bytes"), k.get("largest_sstable_bytes")))
    return pd.DataFrame(out, columns=["node", "t", "used_frac", "data_bytes", "largest_sstable_bytes"])


RX = re.compile(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3}) CompactionTask\.java:\d+ - Compacted \(([0-9a-f-]+)\) "
                r"(\d+) sstables to .*? in ([\d,]+)ms")


def events(nodes):
    ev, dur = [], {}
    for n in nodes:
        for p in sorted(glob.glob(os.path.join(RK, "cassandra", n, "logs", "debug.log*"))):
            if p.endswith(".zip"):
                with zipfile.ZipFile(p) as z:
                    lines = [ln for nm in z.namelist() for ln in io.TextIOWrapper(z.open(nm), encoding="utf-8",
                                                                                  errors="replace")]
            else:
                with open(p, encoding="utf-8", errors="replace") as f:
                    lines = f.readlines()
            if True:
                for line in lines:
                    if "Compacted (" not in line:
                        continue
                    m = RX.search(line)
                    if m:
                        dur[(n, m.group(2))] = (int(m.group(4).replace(",", "")) / 1000.0, int(m.group(3)))
        H = pd.read_fwf(os.path.join(RK, "cassandra", n, "compactionhistory.txt"), skiprows=1)
        H = H[(H["keyspace_name"] == "keyspace1") & (H["columnfamily_name"] == "standard1")]
        for _, h in H.iterrows():
            end = pd.Timestamp(h["compacted_at"], tz="UTC").timestamp()
            d, nss = dur.get((n, h["id"]), (np.nan, np.nan))
            ev.append({"node": n, "id": h["id"], "end": end, "dur_s": d, "start": end - d if np.isfinite(d) else np.nan,
                       "bytes_in": int(h["bytes_in"]), "bytes_out": int(h["bytes_out"]), "n_sstables": nss})
    E = pd.DataFrame(ev)
    E["in_run"] = (E["end"] >= RUN_START) & (E["end"] < RUN_END)
    E["big"] = E["bytes_in"] >= BIG
    return E.sort_values(["node", "end"]).reset_index(drop=True)


def main():
    cfg = KC.load(None)
    model = load_model(W)
    os.makedirs(OUT, exist_ok=True)
    nodes = [n for s in cfg["arms"].values() for n in s["nodes"]]
    S = state(cfg)
    D = disk_use(nodes)
    # nearest preceding dsk sample (<= 120 s old) onto each interval
    S = S.sort_values("t0")
    D = D.sort_values("t")
    S = pd.merge_asof(S, D, left_on="t0", right_on="t", by="node", direction="backward", tolerance=120.0)
    S = S.drop(columns=["t"]).rename(columns={"t0": "t"})
    S.to_csv(os.path.join(OUT, "state.csv.gz"), index=False)
    inv = []
    for c in STATE_COLS + ["steal_frac", "used_frac", "data_bytes", "largest_sstable_bytes"]:
        for n, g in S.groupby("node"):
            x = g[c] if c in g else pd.Series(dtype=float)
            inv.append({"measure": c, "node": n, "non_null_frac": float(x.notna().mean()) if len(x) else 0.0,
                        "min": x.min(), "median": x.median(), "max": x.max()})
    pd.DataFrame(inv).to_csv(os.path.join(OUT, "inventory.csv"), index=False)
    E = events(nodes)
    E.to_csv(os.path.join(OUT, "events.csv"), index=False)
    R = residuals(cfg, model)
    R.to_csv(os.path.join(OUT, "residuals.csv.gz"), index=False)
    print("state rows", len(S), "dsk samples", len(D), "residual rows", len(R))
    print(R.groupby(["arm", "field"]).size().to_string())
    print("events", len(E), "in run", int(E.in_run.sum()), "big in run", int((E.in_run & E.big).sum()),
          "big in run without duration", int((E.in_run & E.big & E.dur_s.isna()).sum()))
    print("D0", delta0(cfg))


if __name__ == "__main__":
    main()
