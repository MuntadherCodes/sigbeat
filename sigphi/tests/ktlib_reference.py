#!/usr/bin/env python3
"""The equivalence test's reference (SPEC.md 7.2): ktlib's own deployed CUSUMs over the test days, written per unit.

Calls ktlib exactly as stages.judge_field does: ArmData, part_frame, PartSet with the frozen curves installed,
residuals(point, winsorise=False), unit_series, cusum_path, excursions. Writes <out>/units/<FID>__<part>__<unit>.csv.gz
with g, day, bin, valid, (y, lnx, z | n, w, lnx), e_raw, e, ell, G, phi, alarm and <out>/summary.json with the alarms
(g), k = 2 / 3 excursion counts, h and k per unit. The fault day's reference is work/stages/faults.json and
attribution.json themselves (compare_equivalence.py reads them).

    killtest/.venv/bin/python sigphi/tests/ktlib_reference.py --work killtest/results/confirm/work \
        --config killtest/config/confirm.yaml --days 7,8,9,10 --out sigphi/tests/out/reference
Read-only use of ktlib and the archive.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "killtest"))
from ktlib import config as KC  # noqa: E402
from ktlib.analysis import checks as C  # noqa: E402
from ktlib.analysis import cusum as K  # noqa: E402
from ktlib.analysis import fields as FD  # noqa: E402
from ktlib.analysis.curves import Curve  # noqa: E402

LN10 = math.log(10.0)


def fmt(x) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return ""
    if isinstance(x, (bool, np.bool_)):
        return "1" if x else "0"
    if float(x) == math.floor(float(x)) and abs(float(x)) < 1e15:
        return str(int(x))
    return repr(float(x))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--days", default="7,8,9,10")
    ap.add_argument("--arm", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t0 = time.time()
    cfg = KC.load(a.config)
    model = json.load(open(os.path.join(a.work, "frozen", "model.json")))
    arm = a.arm or list(model["arms"])[0]
    days = [int(d) for d in a.days.split(",") if d.strip()]
    fd = KC.days(cfg)["final_training"]
    os.makedirs(os.path.join(a.out, "units"), exist_ok=True)
    ad = C.ArmData(a.work, cfg, arm, days=sorted(set(fd) | set(days)))
    summary = {"arm": arm, "days": days, "fields": {}}
    for fid in KC.judged_fields(cfg):
        fm = model["arms"][arm].get(fid)
        if not fm or fm["variant"] is None:
            continue
        v = next(x for x in FD.registry()[fid] if x.name == fm["variant"])
        for part in v.parts:
            pm = fm["parts"].get(part.name)
            if not pm:
                continue
            F = C.part_frame(ad, v, part, fm.get("coef"))
            ps = C.PartSet(F, v.kind, cfg, fd, days, peer=v.peer, scope=v.scope, floor_rate=pm.get("floor_rate", 0.0))
            for u in list(ps.units):
                if u in pm["units"]:
                    ps.point[u] = Curve.from_dict(pm["units"][u]["curve"])
            E_raw = {}
            for u, U in ps.units.items():
                c = ps.point[u]
                if v.kind == "cont":
                    pred = c.predict(U.lnx, U.z) if c.ok else np.full(len(U.lnx), np.nan)
                    E_raw[u] = np.where(U.valid, U.y - pred, np.nan)
                else:
                    pred = c.predict(U.lnx) if c.ok else np.full(len(U.lnx), np.nan)
                    E_raw[u] = np.where(U.valid, pred * U.w, np.nan)
            E = ps.residuals(ps.point, winsorise=False)
            models = {u: K.model_from_dict(d["model"]) for u, d in pm["units"].items()}
            fo = {"variant": v.name, "kind": v.kind, "scope": v.scope, "peer": bool(v.peer), "units": {}}
            for u, U in ps.units.items():
                m = models.get(u)
                if m is None:
                    continue
                ell = C.unit_series(ps, E, u, fm["knee"], m)
                path = K.cusum_path(ell)
                phi = path / LN10
                k = m.h / LN10
                alarms = K.excursions(phi, k)
                fo["units"][u] = {"rows": int(len(U.g)), "h": float(m.h), "k": float(k),
                                  "alarms_g": [float(U.g[i]) for i in alarms], "alarms": int(len(alarms)),
                                  "k2": int(len(K.excursions(phi, 2.0))), "k3": int(len(K.excursions(phi, 3.0))),
                                  "exposure": int(np.isfinite(ell).sum())}
                path_out = os.path.join(a.out, "units", f"{fid}__{part.name}__{u.replace('>', '-')}.csv.gz")
                with gzip.open(path_out, "wt", encoding="utf-8") as f:
                    if v.kind == "cont":
                        f.write("g,day,bin,valid,y,lnx,z,e_raw,e,ell,G,phi,alarm\n")
                        z = U.z if U.z is not None else np.full(len(U.g), np.nan)
                        cols = [U.g, U.day, U.bin, U.valid, U.y, U.lnx, z, E_raw[u], E[u], ell, path, phi]
                    else:
                        f.write("g,day,bin,valid,n,w,lnx,e_raw,e,ell,G,phi,alarm\n")
                        cols = [U.g, U.day, U.bin, U.valid, U.n, U.w, U.lnx, E_raw[u], E[u], ell, path, phi]
                    al = np.zeros(len(U.g), bool)
                    al[alarms] = True
                    for i in range(len(U.g)):
                        f.write(",".join(fmt(c[i]) for c in cols) + "," + ("1" if al[i] else "0") + "\n")
            summary["fields"][f"{fid}/{part.name}"] = fo
            print(f"{fid}/{part.name}: units={len(fo['units'])}", flush=True)
    summary["seconds"] = time.time() - t0
    json.dump(summary, open(os.path.join(a.out, "summary.json"), "w"), indent=1)
    print(f"done in {time.time() - t0:.1f} s -> {a.out}")


if __name__ == "__main__":
    main()
