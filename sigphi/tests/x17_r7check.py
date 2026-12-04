#!/usr/bin/env python3
"""EXPLORE-17: the two checks before the freeze tag (PLAN-17-18 §13). x17_rd.py is not imported, edited or copied
from; nothing is read from the kill-test tables.

  increments <run dir> [grid.pkl]
      R7's arithmetic on a whole saved run. F7-rel's increments are recomputed row by row from the grid and the
      run's saved refits (refits.pkl: per refit and node the curve, the bin edges, rho and sigma_u per bin):
        own residual   y - curve(ln x, z)                      (ktlib's Curve.predict, the registered library)
        residual e     own - mean of the other nodes' own residuals, where at least peer_min others have one
        innovation u   e_t - rho e_(t-1), where both exist and the two intervals are adjacent
        sigma          sigma_u of the row's load bin (eleven equal bins over the refit's edges; a bin without an
                       estimate takes the nearest one that has one, the lower on a tie)
        d              (1 - rho) * 2 Delta0 / sigma,  Delta0 = ln(1 / 0.75)
        clip c         3 where d <= 3, d/2 + 4.5/d above; two-sided
        increment      d * (max(-c, min(c, u / sigma)) - d/2)
      The rule (PLAN §12) is written here from its text in scalar Python. Pass: the rows with an increment are the
      same rows as saved, and the largest absolute difference is at most 1e-9 nats (set before the run).

  crash3
      The three-node path with R7. A copy of the confirmatory grid cut to its first two days (days 2 and 3) is
      written to a folder of its own, and `x17_rd.py run --archive confirm --arm dedicated --nodes 3 --peer-min 2
      --changes RD --r7 --m 1.25` is started on it as a separate process. Reported: the exit code and whether
      summary.json was written. The output is not read.

  crash3-full
      The same on the whole confirmatory grid, days 2-11 (PLAN §13's dated line: the two-day cut stops in x17_rd.py's
      measures code, which asks for every day group of the archive).

    killtest/.venv/bin/python sigphi/tests/x17_r7check.py increments sigphi/tests/out/explore-17/confirm_dedicated_n6_RD+R7_m1.25
    killtest/.venv/bin/python sigphi/tests/x17_r7check.py crash3
"""
import json
import math
import os
import pickle
import resource
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, "out", "explore-17")
TOL = 1e-9
DELTA0 = math.log(1.0 / 0.75)
NB = 11


def check_increments(od, grid):
    sys.path.insert(0, os.path.join(ROOT, "killtest"))
    from ktlib.analysis.curves import Curve
    t0 = time.time()
    R = json.load(open(os.path.join(od, "summary.json")))
    assert R["r7"] is True, "the run was not made with R7"
    Z = np.load(os.path.join(od, "rows.npz"))
    saved, rrow, G = Z["F7_ell"], Z["refit_row"], Z["G"]
    dsaved = Z["F7_drow"]
    D = pickle.load(open(grid, "rb"))
    RF = pickle.load(open(os.path.join(od, "refits.pkl"), "rb"))["refits"]
    n, N = saved.shape
    assert D["nodes"][:n] == R["nodes"] and np.array_equal(D["G"], G)
    pmin = int(R["peer_min"])
    y, lnx, zc, v = D["y7"][:n], D["lnx7"][:n], D["z7"][:n], D["v7"][:n]
    mine = np.full((n, N), np.nan)
    dmine = np.full((n, N), np.nan)
    zraw = np.full((n, N), np.nan)
    for q in range(len(RF)):
        rows = np.flatnonzero(rrow == q)
        if not len(rows):
            continue
        a, b = int(rows[0]), int(rows[-1]) + 1
        assert len(rows) == b - a
        lo = a - 1 if a > 0 else a
        x = RF[q]["sig"]["F7"]
        own = np.full((n, b - lo), np.nan)
        for i in range(n):
            c = x["curves"][i]
            if c is None:
                continue
            c = Curve.from_dict(c) if isinstance(c, dict) else c
            if len(c.centers) < 1:
                continue
            p = c.predict(lnx[i, lo:b], zc[i, lo:b])
            own[i] = np.where(v[i, lo:b], y[i, lo:b] - p, np.nan)
        for i in range(n):
            mdl = x["models"][i]
            if mdl is None:
                continue
            if not isinstance(mdl, dict):
                mdl = {"rho": mdl.rho, "sigma_u": mdl.sigma_u}
            rho = float(mdl["rho"])
            sig = {int(k_): float(s_) for k_, s_ in mdl["sigma_u"].items()}
            known = sorted(sig)
            e_lo, e_hi = (float(t) for t in x["edges"][i])
            edges_ok = math.isfinite(e_lo) and math.isfinite(e_hi) and e_hi > e_lo
            e = [math.nan] * (b - lo)
            for j in range(b - lo):
                o = own[i, j]
                if not math.isfinite(o):
                    continue
                oth = [own[h, j] for h in range(n) if h != i and math.isfinite(own[h, j])]
                if len(oth) >= pmin:
                    e[j] = o - sum(oth) / len(oth)
            for j in range(1, b - lo):
                r = lo + j
                if not (math.isfinite(e[j]) and math.isfinite(e[j - 1]) and G[r] - G[r - 1] == 1):
                    continue
                if not known:
                    continue
                if edges_ok:
                    lx = lnx[i, r]
                    lx = e_lo if not math.isfinite(lx) else lx
                    bn = min(NB - 1, max(0, int(math.floor((lx - e_lo) / (e_hi - e_lo) * NB))))
                else:
                    bn = 0
                kb = min(known, key=lambda k_: (abs(k_ - bn), k_))
                s_ = sig[kb]
                u = e[j] - rho * e[j - 1]
                d = (1.0 - rho) * 2.0 * DELTA0 / s_
                c_ = 3.0 if d <= 3.0 else d / 2.0 + 4.5 / d
                zz = u / s_
                val = d * (max(-c_, min(c_, zz)) - d / 2.0)
                if math.isfinite(val):
                    mine[i, r], dmine[i, r], zraw[i, r] = val, d, zz
    fs, fm = np.isfinite(saved), np.isfinite(mine)
    both = fs & fm
    diff = np.abs(saved - mine)[both]
    hi3 = both & (dmine > 3.0)
    out = {
        "run": os.path.basename(od), "tolerance_nats": TOL,
        "rows_with_an_increment_saved": int(fs.sum()), "rows_with_an_increment_recomputed": int(fm.sum()),
        "rows_saved_only": int((fs & ~fm).sum()), "rows_recomputed_only": int((fm & ~fs).sum()),
        "largest_abs_difference_nats": float(diff.max()) if len(diff) else None,
        "rows_differing_by_more_than_tolerance": int((diff > TOL).sum()),
        "rows_with_d_above_3": int(hi3.sum()),
        "largest_abs_difference_nats_rows_with_d_above_3": float(np.abs(saved - mine)[hi3].max()) if hi3.any() else None,
        "rows_with_d_above_3_where_the_innovation_is_beyond_3": int((hi3 & (np.abs(zraw) > 3.0)).sum()),
        "rows_with_d_above_3_at_the_upper_clip": int((hi3 & (zraw >= np.where(dmine > 3.0, dmine / 2.0 + 4.5 / dmine, 3.0))).sum()),
        "rows_with_d_from_6": int((both & (dmine >= 6.0)).sum()),
        "largest_recomputed_increment_nats": float(np.nanmax(mine)),
        "d_recomputed_range": [float(np.nanmin(dmine)), float(np.nanmax(dmine))],
        "largest_abs_difference_of_d_against_saved_F7_drow": float(np.nanmax(np.abs(dmine - dsaved)[both & np.isfinite(dsaved)])),
        "per_node_rows_with_d_above_3": {R["nodes"][i]: int(hi3[i].sum()) for i in range(n)},
        "seconds": time.time() - t0, "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0,
    }
    out["pass"] = bool(out["rows_saved_only"] == 0 and out["rows_recomputed_only"] == 0 and len(diff) > 0
                       and out["rows_differing_by_more_than_tolerance"] == 0)
    json.dump(out, open(os.path.join(od, "r7check.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))
    return out["pass"]


def crash3(full=False):
    t0 = time.time()
    od = os.path.join(OUT, "crash3-full" if full else "crash3")
    os.makedirs(od, exist_ok=True)
    D = pickle.load(open(os.path.join(OUT, "grid_confirm_dedicated.pkl"), "rb"))
    N = len(D["G"])
    days = sorted(set(int(d) for d in D["day"]))
    days = days if full else days[:2]
    keep = np.isin(D["day"], days)
    T = {}
    for k_, v in D.items():
        if isinstance(v, np.ndarray) and v.ndim == 1 and len(v) == N:
            T[k_] = v[keep]
        elif isinstance(v, np.ndarray) and v.ndim == 2 and v.shape[1] == N:
            T[k_] = v[:, keep]
        else:
            T[k_] = v
    pickle.dump(T, open(os.path.join(od, "grid_confirm_dedicated.pkl"), "wb"), protocol=4)
    cmd = [sys.executable, os.path.join(HERE, "x17_rd.py"), "run", "--archive", "confirm", "--arm", "dedicated", "--nodes", "3",
           "--peer-min", "2", "--changes", "RD", "--r7", "--m", "1.25", "--out", od, "--label", "17"]
    with open(os.path.join(od, "run.log"), "w") as fh:
        rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, cwd=ROOT).returncode
    summ = os.path.exists(os.path.join(od, "confirm_dedicated_n3_RD+R7_m1.25", "summary.json"))
    out = {"days": days, "rows": int(keep.sum()), "arguments": " ".join(cmd[2:]), "exit_code": rc, "summary_json_written": summ,
           "pass": bool(rc == 0 and summ), "seconds": time.time() - t0}
    json.dump(out, open(os.path.join(od, "crash3.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))
    return out["pass"]


if __name__ == "__main__":
    if sys.argv[1] == "increments":
        od_ = sys.argv[2].rstrip("/")
        ok = check_increments(od_, sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(od_), "grid_confirm_dedicated.pkl"))
    elif sys.argv[1] in ("crash3", "crash3-full"):
        ok = crash3(full=sys.argv[1] == "crash3-full")
    else:
        raise SystemExit(__doc__)
    raise SystemExit(0 if ok else 1)
