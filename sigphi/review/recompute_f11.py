#!/usr/bin/env python3
"""Independent recomputation for the review of sigphi/ (3 November 2026). No ktlib import: the count CUSUM, the
curve interpolation, the excursion rule, the episode T_D rule and the EXPLORE-11 masks are re-implemented here from
SPEC.md section 4.3, AMENDMENT_A10.md sections 6-8 and killtest/results/confirm/explore/PLAN-11.md, and run on the
registered interval and link tables (work/intervals, work/links) with the frozen model. Read-only.

    killtest/.venv/bin/python sigphi/review/recompute_f11.py [--out DIR]

Prints what reproduces: the 518 / 197,815 (F11) and 579 / 989,029 (LINKR) alarms and exposures of verdict.json,
the per-pair-week rate against the 1/9 budget, k* = 166.3 on days 4-6, the four network faults' T_D at the frozen
threshold and at k*, and the EXPLORE-11 table (V1-V5, V2f, for F11 and LINKR).
"""
import argparse, gzip, json, math, os, sys, time
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CONF = os.path.join(ROOT, "killtest", "results", "confirm")
WORK = os.path.join(CONF, "work")
LN10 = math.log(10.0)
NODES = ["d01", "d02", "d03", "d04", "d05", "d06"]
TRAIN, TEST, FAULT = [4, 5, 6], [7, 8, 9, 10], 11
TARGET_ARL = 60_480 * 9            # intervals per CUSUM-week x n_cusums_per_pair / target_fa_per_pair_week
BUDGET = 1.0 / 9.0                 # alarms per pair-week per CUSUM
MU_MIN, R0 = 0.1, 3.0
CENSOR, MARGIN = 900.0, 1.0


# ---------------------------------------------------------------- the arithmetic, written from the spec
def interp(x, xp, fp):
    """numpy.interp semantics: constant beyond the ends."""
    return np.interp(x, xp, fp)


def count_rate(curve, lnx):
    c = np.asarray(curve["centers"], float); v = np.asarray(curve["values"], float)
    r = np.maximum(interp(lnx, c, v), float(curve.get("floor_rate", 0.0)))
    inr = np.isfinite(lnx) & (lnx >= curve["lo"]) & (lnx <= curve["hi"])
    return np.where(inr, r, np.nan)


def count_field(n, w, x, ok):
    n = np.asarray(n, float); w = np.asarray(w, float); x = np.asarray(x, float); ok = np.asarray(ok, bool)
    valid = ok & np.isfinite(n) & (n >= 0) & np.isfinite(w) & (w > 0) & np.isfinite(x) & (x > 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        lnx = np.where(valid, np.log(np.where(valid, x, 1.0)), np.nan)
    return np.where(valid, n, np.nan), np.where(valid, w, np.nan), lnx, valid


def increments(n, mu0, bins, size):
    """SPEC 4.3 count branch: mu0 floored at mu_min; NB (finite size) or Poisson; NaN = no evidence."""
    mu = np.maximum(mu0, MU_MIN)
    ok = np.isfinite(n) & np.isfinite(mu0) & (bins >= 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        if np.isfinite(size):
            mu1 = R0 * mu
            A = np.log(mu1 * (size + mu) / (mu * (size + mu1)))
            B = size * np.log((size + mu) / (size + mu1))
        else:
            A = np.full_like(mu, math.log(R0)); B = -mu * (R0 - 1.0)
        ell = A * n + B
    return np.where(ok & np.isfinite(ell), ell, np.nan)


def cusum(ell, g0=0.0):
    out = np.empty(len(ell)); g = g0
    for i, x in enumerate(ell):
        if x == x:
            g = max(0.0, g + x)
        out[i] = g
    return out


def excursions(phi, k):
    hits = []; armed = True
    for i, p in enumerate(phi):
        if armed and p >= k:
            hits.append(i); armed = False
        elif not armed and p < k - 1.0:
            armed = True
    return hits


def sizeof(m):
    s = m["size"]
    return float("inf") if isinstance(s, str) else float(s)


# ---------------------------------------------------------------- data
def load_intervals(node):
    with gzip.open(os.path.join(WORK, "intervals", f"{node}.csv.gz"), "rt") as f:
        df = pd.read_csv(f, low_memory=False)
    for c in ("ok", "fa_set", "usable", "in_repair", "transient", "excluded"):
        df[c] = df[c].astype(str).str.lower().isin(["true", "1", "1.0"])
    return df.sort_values("g").reset_index(drop=True)


def load_links(node):
    with gzip.open(os.path.join(WORK, "links", f"{node}.csv.gz"), "rt") as f:
        return pd.read_csv(f)


class Unit:
    """One CUSUM unit: its rows (fa_set rows of the requested days, sorted by g), n, mu0, bin, day, g, t0, and k."""
    def __init__(self, name, g, day, t0, n, mu0, bins, k, size, x_req_mask_keys=None):
        self.name, self.g, self.day, self.t0, self.n, self.mu0, self.bin, self.k, self.size = name, g, day, t0, n, mu0, bins, k, size
        self.h = k * LN10
        self.ell = increments(n, mu0, bins, size)


def node_units(model, iv, days):
    units = {}
    pm = model["arms"]["dedicated"]["F11"]["parts"]["F11"]
    for node in NODES:
        T = iv[node]
        R = T[T["fa_set"] & T["day"].isin(days)].sort_values("g")
        n, w, lnx, valid = count_field(R["d_tcp_retrans"], R["d_tcp_outsegs"], R["x_net"], R["ok"])
        u = pm["units"][node]
        rate = count_rate(u["curve"], lnx)
        mu0 = np.where(valid, rate * w, np.nan)
        units[node] = Unit(node, R["g"].to_numpy(float), R["day"].to_numpy(int), R["t0"].to_numpy(float), n, mu0,
                           R["bin"].to_numpy(int), u["model"]["h"] / LN10, sizeof(u["model"]))
    return units


def link_units(model, iv, lk, days):
    units = {}
    pm = model["arms"]["dedicated"]["LINKR"]["parts"]["LINKR"]
    for m in NODES:
        L = lk[m]
        for t in NODES:
            if t == m:
                continue
            T = iv[t][["g", "x_net", "ok", "fa_set", "bin", "day"]].rename(columns={"x_net": "x_target", "ok": "ok_target"})
            J = L[L["target"] == t].merge(T, on="g", how="left")
            J["ok_target"] = J["ok_target"].fillna(False).astype(bool)
            J["fa_set"] = J["fa_set"].fillna(False).astype(bool)
            J["bin"] = J["bin"].fillna(-1).astype(int)
            R = J[J["fa_set"] & J["day"].isin(days)].sort_values("g")
            n, w, lnx, valid = count_field(R["d_retrans"], R["d_segs"], R["x_target"], R["ok_target"])
            u = pm["units"][f"{m}>{t}"]
            rate = count_rate(u["curve"], lnx)
            mu0 = np.where(valid, rate * w, np.nan)
            units[f"{m}>{t}"] = Unit(f"{m}>{t}", R["g"].to_numpy(float), R["day"].to_numpy(int), R["t0"].to_numpy(float), n, mu0,
                                     R["bin"].to_numpy(int), u["model"]["h"] / LN10, sizeof(u["model"]))
    return units


# ---------------------------------------------------------------- EXPLORE-11 masks (PLAN-11 section 2)
def repair_runs():
    runs = []
    for l in open(os.path.join(CONF, "runner", "dedicated", "repairs.jsonl")):
        r = json.loads(l)
        if r.get("event") == "end" and r.get("start") is not None and r.get("end") is not None:
            runs.append((float(r["start"]), float(r["end"]), r["node"], r["day"]))
    return runs


def repair_mask(g, runs):
    """Interval [10g, 10g+10) overlapping any node's repair run."""
    t0 = g * 10.0; t1 = t0 + 10.0
    m = np.zeros(len(g), bool)
    for s, e, _, _ in runs:
        m |= (t0 < e) & (t1 > s)
    return m


def load_change_mask_by_node(iv):
    """Per node: the set of g masked by the >10 % rule (the change interval and the six after it), on the full table."""
    out = {}
    for node in NODES:
        T = iv[node].sort_values("g")
        g = T["g"].to_numpy(float); x = T["x_req"].to_numpy(float)
        prev_g = np.r_[np.nan, g[:-1]]; prev_x = np.r_[np.nan, x[:-1]]
        with np.errstate(invalid="ignore", divide="ignore"):
            change = (prev_g == g - 1) & np.isfinite(prev_x) & (prev_x > 0) & np.isfinite(x) & (np.abs(x / prev_x - 1.0) > 0.10)
        masked = set()
        for gg in g[change]:
            for d in range(7):
                masked.add(int(gg) + d)
        out[node] = (masked, int(change.sum()))
    return out


def unit_mask(u, variant, runs, lcm):
    m = np.zeros(len(u.g), bool)
    if variant in ("V3", "V5"):
        m |= repair_mask(u.g, runs)
    if variant in ("V4", "V5"):
        nodes = u.name.split(">")
        for nd in nodes:
            s = lcm[nd][0]
            m |= np.fromiter((int(x) in s for x in u.g), bool, len(u.g))
    return m


def series_phi(u, variant, runs, lcm, k=None, clip_h=None):
    ell = u.ell.copy()
    ell[unit_mask(u, variant, runs, lcm)] = np.nan
    if variant in ("V2", "V5") and k is not None:
        ell = np.minimum(ell, k * LN10 / 3.0)
    if clip_h is not None:
        ell = np.minimum(ell, clip_h / 3.0)
    return cusum(ell) / LN10, ell


def threshold(units, variant, runs, lcm, frozen_clip=False):
    """PLAN-11: smallest k from 2.0 in 0.1 steps whose training excursion count <= floor(training exposure / 544,320)."""
    # exposure after the masks (clipping leaves it unchanged)
    exposure = 0
    base_phi = {}
    for u in units.values():
        phi, ell = series_phi(u, variant if variant not in ("V2",) else "V1", runs, lcm)
        exposure += int(np.isfinite(ell).sum())
        base_phi[u.name] = ell
    allowed = int(math.floor(exposure / TARGET_ARL))
    k = 2.0
    while k < 400:
        c = 0
        for u in units.values():
            if variant in ("V2", "V5"):
                phi, _ = series_phi(u, variant, runs, lcm, k=k)
            elif frozen_clip:
                phi, _ = series_phi(u, variant, runs, lcm, clip_h=u.h)
            else:
                phi = cusum(base_phi[u.name]) / LN10
            c += len(excursions(phi, k))
            if c > allowed:
                break
        if c <= allowed:
            return round(k, 1), allowed, exposure, c
        k = round(k + 0.1, 1)
    return float("nan"), allowed, exposure, None


def judge_test(units, variant, runs, lcm, k, frozen_clip=False):
    alarms = 0; exposure = 0; per_unit = {}
    for u in units.values():
        if variant in ("V2", "V5"):
            phi, ell = series_phi(u, variant, runs, lcm, k=k)
        elif frozen_clip:
            phi, ell = series_phi(u, variant, runs, lcm, clip_h=u.h)
        else:
            phi, ell = series_phi(u, variant, runs, lcm)
        a = len(excursions(phi, k)); alarms += a; exposure += int(np.isfinite(ell).sum()); per_unit[u.name] = a
    return alarms, exposure, per_unit


# ---------------------------------------------------------------- the fault day (stages._fault_field's T_D rule, from A10 section 6/7)
def episodes():
    out = []
    for l in open(os.path.join(CONF, "faults", "faults.jsonl")):
        r = json.loads(l)
        if r.get("event") == "episode":
            out.append(r)
    return out


def td_unit(u, ep, k, variant="V1", runs=None, lcm=None, frozen_clip=False):
    """CUSUM from the first row at or after the baseline start; T_D = first crossing after onset; alarm at onset; max excess."""
    h = k * LN10
    t = u.g * 10.0
    idx = np.flatnonzero(t >= float(ep["baseline_start"]))
    if not len(idx):
        return None
    sl = slice(idx[0], None)
    if variant in ("V2", "V5"):
        _, ell = series_phi(u, variant, runs, lcm, k=k)
    elif frozen_clip:
        _, ell = series_phi(u, variant, runs, lcm, clip_h=u.h)
    else:
        _, ell = series_phi(u, variant, runs, lcm)
    ell = ell[sl]; tt = t[sl]
    path = cusum(ell)
    onset, end = float(ep["fault_start"]), float(ep["fault_end"])
    after = np.flatnonzero((tt + 10.0 > onset) & (path >= h))
    td = float(tt[after[0]] + 10.0 - onset) if len(after) else float("inf")
    pre = np.flatnonzero(tt + 10.0 <= onset)
    at_onset = bool(len(pre) and path[pre[-1]] >= h)
    infw = (tt + 10.0 > onset) & (tt < end)
    exc = float((path[infw].max() - h) / LN10) if infw.any() else float("nan")
    alarm = bool(np.isfinite(td) and td <= end - onset)
    censored = (not np.isfinite(td)) or td > CENSOR
    return {"td_s": None if at_onset or censored else td, "alarm_at_onset": at_onset, "alarm_in_fault": alarm and not at_onset, "max_excess_phi": exc}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "sigphi", "review", "out"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    model = json.load(open(os.path.join(WORK, "frozen", "model.json")))
    verdict = json.load(open(os.path.join(WORK, "stages", "verdict.json")))
    faults = json.load(open(os.path.join(WORK, "stages", "faults.json")))
    attribution = json.load(open(os.path.join(WORK, "stages", "attribution.json")))
    iv = {n: load_intervals(n) for n in NODES}
    lk = {n: load_links(n) for n in NODES}
    res = {}
    lines = []
    def say(s=""):
        print(s); lines.append(s)

    # ---- (1) F11 and LINKR on days 7-10 at the frozen threshold against verdict.json
    say("# Independent recomputation (no ktlib): F11 and LINKR\n")
    for fid, units in (("F11", node_units(model, iv, TEST)), ("LINKR", link_units(model, iv, lk, TEST))):
        vj = verdict["arms"]["dedicated"]["fields"][fid]["parts"][fid]["fa"]["per_unit_test"]
        al = ex = k2 = k3 = 0; mism = []
        for u in units.values():
            phi = cusum(u.ell) / LN10
            n_al = len(excursions(phi, u.k)); n_ex = int(np.isfinite(u.ell).sum())
            n2 = len(excursions(phi, 2.0)); n3 = len(excursions(phi, 3.0))
            al += n_al; ex += n_ex; k2 += n2; k3 += n3
            v = vj[u.name]
            if (n_al, n_ex, n2, n3) != (v["frozen_alarms"], v["exposure"], v["k2"], v["k3"]):
                mism.append(f"{u.name}: mine {n_al}/{n_ex}/{n2}/{n3} verdict {v['frozen_alarms']}/{v['exposure']}/{v['k2']}/{v['k3']}")
        rate = al / ex * 60_480
        say(f"{fid}: alarms {al}, exposure {ex:,}, k=2 {k2}, k=3 {k3}; verdict.json sums {sum(x['frozen_alarms'] for x in vj.values())} / "
            f"{sum(x['exposure'] for x in vj.values()):,} / {sum(x['k2'] for x in vj.values())} / {sum(x['k3'] for x in vj.values())}; "
            f"per pair-week {rate:.2f} = {rate / BUDGET:,.0f}x the budget; per-unit mismatches: {mism or 'none'}")
        res[fid] = {"alarms": al, "exposure": ex, "k2": k2, "k3": k3, "per_pair_week": rate, "x_budget": rate / BUDGET, "mismatches": mism}

    # ---- (2) the training-day threshold k* (F11, days 4-6) and the grid
    units46 = node_units(model, iv, TRAIN)
    ex46 = sum(int(np.isfinite(u.ell).sum()) for u in units46.values())
    allowed = int(math.floor(ex46 / TARGET_ARL))
    phis46 = {n: cusum(u.ell) / LN10 for n, u in units46.items()}
    maxphi = max(float(np.nanmax(p)) for p in phis46.values())
    def count46(k):
        return sum(len(excursions(p, k)) for p in phis46.values())
    k_star = next(k for k in np.round(np.arange(2.0, 400.0, 0.1), 1) if count46(k) <= allowed)
    k_one = next(k for k in np.round(np.arange(2.0, 400.0, 0.1), 1) if count46(k) <= 1)
    say(f"\nF11 days 4-6: exposure {ex46:,}, allowed {allowed}, largest training phi {maxphi:.2f}, k* = {k_star} (one allowed: {k_one}); "
        f"excursions at k = 2/3/10/50/100/150/157/167: " + "/".join(str(count46(k)) for k in (2, 3, 10, 50, 100, 150, 157, 167))
        + f"; alarms at the frozen k on days 4-6: {sum(len(excursions(phis46[n], units46[n].k)) for n in NODES)}")
    res["k_star"] = {"exposure_4_6": ex46, "allowed": allowed, "k_star": float(k_star), "k_one": float(k_one), "max_phi": maxphi}
    units710 = node_units(model, iv, TEST)
    at_kstar = sum(len(excursions(cusum(u.ell) / LN10, k_star)) for u in units710.values())
    say(f"F11 days 7-10 at k* = {k_star}: {at_kstar} alarms (budget allows {sum(int(np.isfinite(u.ell).sum()) for u in units710.values()) / TARGET_ARL:.2f})")

    # ---- (3) the fault day: F11 and LINKR td_unit at the frozen k against faults.json; the net faults at k*
    eps = episodes()
    units11 = node_units(model, iv, [FAULT]); links11 = link_units(model, iv, lk, [FAULT])
    mism = []; net_rows = []
    for ep in eps:
        ref = faults["episodes"][[e["n"] for e in faults["episodes"]].index(ep["n"])]
        u = units11[ep["node"]]
        mine = td_unit(u, ep, u.k)
        r = ref["fields"]["F11"]["td_unit"][ep["node"]]
        for key in ("td_s", "alarm_at_onset", "alarm_in_fault", "max_excess_phi"):
            x, y = mine[key], r[key]
            same = (x is None and y is None) or (x is not None and y is not None and (x == y or (isinstance(x, float) and abs(x - y) <= 1e-6 * max(1.0, abs(y)))))
            if not same:
                mism.append(f"ep {ep['n']} F11 {key}: mine {x} ref {y}")
        for m in NODES:
            if m == ep["node"]:
                continue
            lu = links11[f"{m}>{ep['node']}"]
            ml = td_unit(lu, ep, lu.k)
            rl = ref["fields"]["LINKR"]["td_unit"].get(f"{m}>{ep['node']}")
            if rl is None:
                mism.append(f"ep {ep['n']} LINKR {m}>{ep['node']}: no reference"); continue
            for key in ("td_s", "alarm_at_onset", "alarm_in_fault"):
                x, y = ml[key], rl[key]
                if not ((x is None and y is None) or (x is not None and y is not None and (x == y or (isinstance(x, float) and abs(x - y) <= 1e-6)))):
                    mism.append(f"ep {ep['n']} LINKR {m}>{ep['node']} {key}: mine {x} ref {y}")
        if ep["fault"] == "net":
            at = td_unit(u, ep, k_star)
            net_rows.append({"ep": ep["n"], "node": ep["node"], "load": ep["level_pct"], "F11 T_D frozen": mine["td_s"], "F11 T_D at k*": at["td_s"],
                             "excess frozen": round(mine["max_excess_phi"], 1), "excess at k*": round(at["max_excess_phi"], 1)})
    say(f"\nFault day at the frozen thresholds (F11: 22 units; LINKR: 110 links): mismatches against faults.json: {mism or 'none'}")
    say("The four network faults (F11 T_D, s): " + "; ".join(f"ep {r['ep']} {r['node']} {r['load']}%: frozen {r['F11 T_D frozen']}, k* {r['F11 T_D at k*']} (excess {r['excess frozen']} -> {r['excess at k*']})" for r in net_rows))
    res["fault_day"] = {"mismatches": mism, "net": net_rows}

    # ---- (4) EXPLORE-11: the variants
    runs = repair_runs()
    lcm = load_change_mask_by_node(iv)
    say(f"\nRepair runs: {len(runs)} start-end pairs; load changes per node: " + ", ".join(f"{n} {lcm[n][1]:,}" for n in NODES))
    table = []
    for fid, u46, u710, u11 in (("F11", units46, units710, units11), ("LINKR", link_units(model, iv, lk, TRAIN), link_units(model, iv, lk, TEST), links11)):
        for variant in ("V1", "V2", "V3", "V4", "V5", "V2f"):
            vv = "V1" if variant == "V2f" else variant
            fc = variant == "V2f"
            k, allowed_v, ex_tr, c_at_k = threshold(u46, vv, runs, lcm, frozen_clip=fc)
            al, ex_te, per = judge_test(u710, vv, runs, lcm, k, frozen_clip=fc)
            masked_tr = sum(int((unit_mask(u, vv, runs, lcm) & np.isfinite(u.ell)).sum()) for u in u46.values())
            masked_te = sum(int((unit_mask(u, vv, runs, lcm) & np.isfinite(u.ell)).sum()) for u in u710.values())
            row = {"field": fid, "variant": variant, "k": k, "train_exposure": ex_tr, "allowed": allowed_v, "masked_4_6": masked_tr, "masked_7_10": masked_te,
                   "alarms_7_10": al, "exposure_7_10": ex_te, "per_pair_week": al / ex_te * 60_480 if ex_te else float("nan")}
            if fid == "F11":
                tds = []
                for ep in eps:
                    if ep["fault"] != "net":
                        continue
                    x = td_unit(u11[ep["node"]], ep, k, vv, runs, lcm, frozen_clip=fc)
                    tds.append(x["td_s"] if x["td_s"] is not None else ("at onset" if x["alarm_at_onset"] else "none"))
                row["net_td"] = tds
            table.append(row)
            say(f"{fid} {variant}: k {k} (train exposure {ex_tr:,}, allowed {allowed_v}, masked 4-6 {masked_tr:,}, 7-10 {masked_te:,}); days 7-10 alarms {al} over {ex_te:,} "
                f"({row['per_pair_week']:.3f} per pair-week, {row['per_pair_week'] / BUDGET:.1f}x budget)" + (f"; net faults F11 T_D {row['net_td']}" if fid == "F11" else ""))
    res["explore11"] = table
    res["seconds"] = time.time() - t0
    say(f"\ndone in {res['seconds']:.0f} s")
    json.dump(res, open(os.path.join(a.out, "recompute_f11.json"), "w"), indent=1, default=float)
    open(os.path.join(a.out, "recompute_f11.md"), "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
