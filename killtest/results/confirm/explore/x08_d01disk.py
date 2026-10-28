"""EXPLORE-08 (exploratory, labelled; decides nothing): why d01 drives the disk false alarms (PLAN-07-09.md).

  1  per-node F7-rel and D7-rel residuals and alarms on days 7-10 (the registered verdict's path, reproduced)
  2  raw peer-relative latency per I/O (dm-0 for F7, loop0 for D7) by load bin and day, and by hour, days 4-10
  3  d01's alarm times against its sysstat (sar text reports, 10-min samples), compaction history, collector gaps
  4  F7-rel's and D7-rel's healthy checks with d01's own intervals left out (d01 stays in the peer means)

  .venv/bin/python results/confirm/explore/x08_d01disk.py --sar-dir /home/kt/confirm-explore/hostdata/confirm-archive/final-hostdata
Writes tables/x08_*.json / .csv.
"""
import argparse
import datetime as dt
import glob
import os
import re
import time

import numpy as np
import pandas as pd
from scipy import stats

import x_common as X
from x_common import C, K, ST
from ktlib.analysis import fields as FLD

WORK = X.WORKS["registered"]
NODES = [f"d0{i}" for i in range(1, 7)]
FIELDS = {"F7": FLD.f7_primary, "D7": FLD.d7_primary}
HOUR = 3600.0
SAR_OUT = "/home/kt/confirm-explore/x08_sar"


# ------------------------------------------------------------------ 1 per-node residuals and alarms
def per_node(ad, model, verdict, issues):
    out, alarms = {}, {}
    for fid in FIELDS:
        fm = model["arms"][X.ARM][fid]
        v, part, pm, ps, E, Ew, models = X.test_path(ad, fm, fid)
        exc, starts = X.excursions_restricted(ps, E, fm["knee"], models)
        exp = list(verdict["arms"][X.ARM]["fields"][fid]["parts"].values())[0]["fa"]["per_unit_test"]
        for u in exp:
            for k in ("exposure", "k2", "k3", "frozen_alarms"):
                if exc[u][k] != exp[u][k]:
                    issues.append(f"{fid} {u} {k} {exc[u][k]} != verdict {exp[u][k]}")
        rows = {}
        for u, U in ps.units.items():
            m = U.usable & np.isfinite(Ew[u]) & (U.bin >= 0)
            # mean_resid_D0 averages the winsorised residuals (the bias check's input, Ew); mean_resid_raw_D0 the
            # unwinsorised ones (the CUSUM's input, E), added 2026-10-28 after REVIEW-07-09.md section 2.2
            r = {"k2": exc[u]["k2"], "frozen_alarms": exc[u]["frozen_alarms"], "exposure": exc[u]["exposure"],
                 "mean_resid_D0": X._r(np.mean(Ew[u][m]) / X.D0), "mean_resid_raw_D0": X._r(np.mean(E[u][m]) / X.D0),
                 "by_day": {}, "by_bin_pct": {}, "by_bin_pct_raw": {}}
            for d in X.TEST_DAYS:
                k = m & (U.day == d)
                ix = starts[u]
                r["by_day"][d] = {"mean_resid_D0": X._r(np.mean(Ew[u][k]) / X.D0) if k.any() else None,
                                  "mean_resid_raw_D0": X._r(np.mean(E[u][k]) / X.D0) if k.any() else None,
                                  "alarms": int((U.day[ix] == d).sum()) if len(ix) else 0}
            for b in np.unique(U.bin[m]):
                k = m & (U.bin == b)
                r["by_bin_pct"][X.PCT[int(b)]] = X._r(np.mean(Ew[u][k]) / X.D0)
                r["by_bin_pct_raw"][X.PCT[int(b)]] = X._r(np.mean(E[u][k]) / X.D0)
            rows[u] = r
            alarms[(fid, u)] = (U.g[starts[u]] * 10.0) if len(starts[u]) else np.array([])
        out[fid] = rows
    return out, alarms


# ------------------------------------------------------------------ 2 raw peer-relative latency
def raw_relative(ad):
    res, hourly_all = {}, {}
    for fid, fn in FIELDS.items():
        Y, B, Dd = {}, {}, {}
        for n in NODES:
            iv = ad.iv[n]
            f = fn(iv, X.cfg)
            ok = f["valid"].to_numpy(bool) & (iv["bin"].to_numpy() >= 0)
            Y[n] = pd.Series(np.where(ok, f["y"].to_numpy(float), np.nan), index=iv["g"].to_numpy())
            B[n] = pd.Series(iv["bin"].to_numpy(), index=iv["g"].to_numpy())
            Dd[n] = pd.Series(iv["day"].to_numpy(), index=iv["g"].to_numpy())
        Ym = pd.DataFrame(Y)
        Ym = Ym[~Ym.index.duplicated()]
        tab, hourly = {}, {}
        for n in NODES:
            peers = [p for p in NODES if p != n]
            cnt = Ym[peers].notna().sum(axis=1)
            r = (Ym[n] - Ym[peers].mean(axis=1)).where(cnt >= 3)
            b = B[n][~B[n].index.duplicated()].reindex(r.index)
            d = Dd[n][~Dd[n].index.duplicated()].reindex(r.index)
            F = pd.DataFrame({"r": r, "bin": b, "day": d}).dropna()
            F = F[F["day"].between(4, 10)]
            tab[n] = {int(dd): {X.PCT[int(bb)]: X._r(x["r"].median()) for bb, x in g.groupby("bin")}
                      for dd, g in F.groupby("day")}
            off = F[F["day"].between(4, 6)].groupby("bin")["r"].median()
            F["adj"] = F["r"] - F["bin"].map(off)
            F["hour"] = np.floor(F.index.to_numpy(float) * 10.0 / HOUR).astype(np.int64)
            H = F.dropna(subset=["adj"]).groupby("hour").agg(adj=("adj", "median"), n=("adj", "size"),
                                                            day=("day", "first"))
            H = H[H["n"] >= 60]
            T = H[H["day"].between(7, 10)]
            v = T["adj"]
            prev = v.reindex(v.index - 1)
            pair = np.isfinite(prev.to_numpy()) & np.isfinite(v.to_numpy())
            ac = float(np.corrcoef(prev.to_numpy()[pair], v.to_numpy()[pair])[0, 1]) if pair.sum() > 3 else np.nan
            spread = float(v.quantile(0.9) - v.quantile(0.1)) if len(v) else np.nan
            hourly[n] = {"hours": int(len(v)), "lag1_autocorr": X._r(ac), "spread_10_90": X._r(spread),
                         "spread_10_90_D0": X._r(spread / X.D0), "median": X._r(v.median()),
                         "drift_held": bool(np.isfinite(ac) and ac >= 0.5 and spread >= 0.5 * X.D0)}
            hourly_all[(fid, n)] = H
        res[fid] = {"by_day_bin_median_r": tab, "hourly_days7_10": hourly}
    return res, hourly_all


# ------------------------------------------------------------------ 3 sysstat, compaction, gaps
def parse_sar(path):
    """Text sar report -> (CPU 'all' rows, DEV rows) with UTC timestamps of sample ends.

    Every record of a daily report carries the header's date. The report lists each block (CPU, then DEV, ...) for the
    whole day in turn, so a block that starts again at 00:10 after the previous block's 23:50 is not a day change.
    Until 2026-10-28 a midnight rule here (t < previous t - 1 h: add a day) fired on exactly that and stamped the whole
    DEV block one day late; found by the independent review (REVIEW-07-09.md, commit 4f34f3b). A time that goes
    backwards inside one block now stops the run instead of being re-dated."""
    cpu, dev = [], []
    lines = open(path, errors="replace").read().splitlines()
    m = re.search(r"\s(\d{4}-\d{2}-\d{2})\s", lines[0])
    day0 = dt.datetime.strptime(m.group(1), "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
    hdr, prev_t = None, -1
    for ln in lines[1:]:
        p = ln.split()
        if not p or p[0].startswith("Average") or "RESTART" in ln or not re.match(r"\d\d:\d\d:\d\d$", p[0]):
            hdr = None if not p else hdr
            continue
        if not re.match(r"[\d.]+$", p[-1].replace(",", "")):
            hdr, prev_t = p[1:], -1      # a new block (or a repeated header): its records run from its own first time
            continue
        hh, mm, ss = map(int, p[0].split(":"))
        t = (day0 + dt.timedelta(hours=hh, minutes=mm, seconds=ss)).timestamp()
        if t < prev_t:
            raise SystemExit(f"{path}: time goes backwards inside a block at {p[0]}; not a one-day report")
        prev_t = t
        if hdr and hdr[0] == "CPU" and p[1] == "all" and len(hdr) >= 10 and hdr[1] == "%usr":
            cpu.append({"t": t, **{hdr[i]: float(p[i + 1]) for i in range(1, len(hdr))}})
        elif hdr and hdr[0] == "DEV" and "await" in hdr:
            dev.append({"t": t, "dev": p[1], **{hdr[i]: float(p[i + 1]) for i in range(1, len(hdr))}})
    return pd.DataFrame(cpu), pd.DataFrame(dev)


def sysstat(sar_dir, node, t_lo, t_hi):
    cp, dv = [], []
    for f in sorted(glob.glob(f"{sar_dir}/{node}/sysstat/sar*")):
        a, b = parse_sar(f)
        cp.append(a)
        dv.append(b)
    cpu = pd.concat(cp, ignore_index=True).drop_duplicates("t")
    dev = pd.concat(dv, ignore_index=True).drop_duplicates(["t", "dev"])
    cpu = cpu[(cpu["t"] > t_lo) & (cpu["t"] <= t_hi + 600)]
    dev = dev[(dev["t"] > t_lo) & (dev["t"] <= t_hi + 600)]
    W = cpu.set_index("t")[["%usr", "%sys", "%iowait", "%steal"]]
    for d in ("dm-0", "loop0", "vda"):
        x = dev[dev["dev"] == d].set_index("t")
        W[f"{d}_await"] = x["await"]
        W[f"{d}_util"] = x["%util"]
        W[f"{d}_tps"] = x["tps"]
    return W.sort_index()


def clock_check(W, iv):
    """Correlation of sar %usr+%sys with the intervals' CPU busy fraction per 10-min window, at lags -2..+2."""
    s = (W["%usr"] + W["%sys"])
    t = iv["t1"].to_numpy(float)
    busy = pd.Series(iv["cpu_busy_frac"].to_numpy(float), index=t)
    out = {}
    for lag in range(-2, 3):
        vals = []
        for T in s.index.to_numpy():
            Tl = T + lag * 600
            k = (t > Tl - 600) & (t <= Tl)
            vals.append(float(np.nanmean(busy.to_numpy()[k])) if k.sum() >= 30 else np.nan)
        v = np.asarray(vals)
        ok = np.isfinite(v) & np.isfinite(s.to_numpy())
        out[lag] = X._r(np.corrcoef(v[ok], s.to_numpy()[ok])[0, 1]) if ok.sum() > 10 else None
    best = max((k for k in out if out[k] is not None), key=lambda k: out[k])
    return {"corr_by_lag": out, "best_lag": best}


def sample_flags(W, times):
    T = W.index.to_numpy(float)
    hit = np.zeros(len(T), bool)
    for a in times:
        hit |= (a > T - 600) & (a <= T)
    return hit


def compactions(node):
    rows = []
    for f in sorted(glob.glob(f"results/confirm/captures/compaction_history-{node}-*.csv")):
        rows.append(pd.read_csv(f))
    D = pd.concat(rows, ignore_index=True).drop_duplicates("id")
    D["t"] = pd.to_datetime(D["compacted_at"], utc=True, format="mixed").map(lambda x: x.timestamp())
    return D


def near_share(times, events, before, after, t_lo, t_hi):
    """Share of the given times with an event in [t - before, t + after], and the same share over all 10-s grid
    times in [t_lo, t_hi) (the base rate)."""
    ev = np.sort(np.asarray(events, float))

    def has(t):
        i = np.searchsorted(ev, t - before)
        return i < len(ev) and ev[i] <= t + after
    a = [has(t) for t in times]
    grid = np.arange(t_lo, t_hi, 10.0)
    i0 = np.searchsorted(ev, grid - before)
    base = (i0 < len(ev)) & (ev[np.clip(i0, 0, max(len(ev) - 1, 0))] <= grid + after) if len(ev) else np.zeros(len(grid), bool)
    return {"n": len(times), "with_event": int(sum(a)), "share": X._r(np.mean(a)) if len(a) else None,
            "base_share": X._r(float(np.mean(base)))}


def gaps(iv, times, t_lo, t_hi):
    g = np.round(iv["t0"].to_numpy(float) / 10.0).astype(np.int64)
    okk = iv["ok"].astype(str).str.lower().eq("true").to_numpy()
    grid = np.arange(int(t_lo // 10), int(t_hi // 10))
    present = np.isin(grid, g[okk])
    bad_t = grid[~present] * 10.0
    return {"missing_or_not_ok_intervals": int((~present).sum()), "grid": int(len(grid)),
            **near_share(times, bad_t, 600.0, 0.0, t_lo, t_hi)}


def hourly_vmr(times, t_lo, t_hi):
    h = np.floor((np.asarray(times) - t_lo) / HOUR).astype(int)
    nh = int(round((t_hi - t_lo) / HOUR))
    c = np.bincount(h[(h >= 0) & (h < nh)], minlength=nh)
    return {"hours": nh, "alarms": int(c.sum()), "vmr": X._r(c.var() / c.mean()) if c.mean() > 0 else None,
            "max_per_hour": int(c.max()), "hours_with_alarm": int((c > 0).sum())}


# ------------------------------------------------------------------ 4 without d01
def without_d01(ad, ad_ref, model, verdict, issues):
    out = {}
    drop = ("d01",)
    for fid in FIELDS:
        fm = model["arms"][X.ARM][fid]
        vpart = list(verdict["arms"][X.ARM]["fields"][fid]["parts"].values())[0]
        v, part, pm, ps, E, Ew, models = X.test_path(ad, fm, fid)
        knee = fm["knee"]
        target = ST._part_target(X.cfg, len(v.parts))
        units = list(ps.units)
        rps, rE, rEw, rmodels = X.ref_path(ad_ref, fm, fid)
        X.log(f"x08 {fid}: bootstrap")
        kb = C.boot_bias(ps, X.REPS, ST._rng(X.cfg, f"verdict/{X.ARM}/{fid}"), knees=(knee,))["knees"][knee]
        jfull = C.judge_bias(kb, X.cfg, X.CI, peer=v.peer)
        if jfull["status"] != vpart["bias"]["status"] or \
                not np.isclose(jfull["max_abs_pooled_D0"], vpart["bias"]["max_abs_pooled_D0"]):
            issues.append(f"{fid}: bias does not reproduce the verdict")
        kbr, uu = X.restrict_kb(kb, units, drop_units=drop)
        jb = C.judge_bias(kbr, X.cfg, X.CI, peer=v.peer)
        km = (lambda u: ps.knee_ok(u, knee) & (u not in drop))
        rkm = (lambda u: rps.knee_ok(u, knee) & (u not in drop))
        sd_t, _ = C.pooled_sd(Ew, ps, km)
        sd_r, _ = C.pooled_sd(rEw, rps, rkm)
        jn = C.judge_noise(sd_t, sd_r, X.cfg)
        ex, _ = X.excursions_restricted(ps, E, knee, models, drop_units=drop)
        rex = {u: e for u, e in pm["ref"]["excursions"].items() if u not in drop}
        imp = X.implied_restricted(ps, E, knee, models, target, 1.0, drop_units=drop)
        impk = X.implied_restricted(ps, E, knee, models, target, float(X.A["fa_check"]["kill_threshold_factor"]),
                                    drop_units=drop)
        jf = C.judge_fa(ex, rex, imp, impk, pm["ref"]["ratio_go_line"], X.cfg, X.CI)
        det = X.detection_restricted(ps, E, knee, models, ST._rng(X.cfg, f"explore08/{fid}"), drop_units=drop)
        jd = C.judge_detection(det, X.cfg)
        out[fid] = {"bias": X.bias_summary(jb, uu),
                    "noise": {"status": jn["status"], "ratio": jn["ratio"], "sd_test": sd_t, "sd_ref_d02_d06": sd_r},
                    "fa": X.fa_summary(jf) | {"implied_per_unit": imp["per_unit"]},
                    "detection": X.det_summary(jd),
                    "combined": C.combine([jb["status"], jn["status"], jf["status"], jd["status"]])}
        X.log(f"x08 {fid} without d01: bias {jb['status']} noise {jn['status']} fa {jf['status']} det {jd['status']}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sar-dir", required=True)
    a = ap.parse_args()
    X.env_check()
    t_start = time.time()
    issues = []
    model = X.model_of(WORK)
    verdict = X.read_json(ST.stage_path(WORK, "verdict"))
    ad = X.arm_data(WORK, set(X.FD) | set(X.TEST_DAYS))
    ad_ref = X.arm_data(WORK, set(X.CD) | {X.RD} | set(X.FD))
    X.log("x08 data loaded")
    res = {"label": X.LABEL, "issues": issues}
    res["per_node"], alarms = per_node(ad, model, verdict, issues)
    X.log("x08 part 1 done")
    res["raw_relative"], hourly = raw_relative(ad)
    for (fid, n), H in hourly.items():
        H.assign(field=fid, node=n).to_csv(f"{X.OUT}/x08_hourly_{fid}_{n}.csv")
    X.log("x08 part 2 done")
    # test-day window from the data: first and last interval of days 7-10 on d01
    iv1 = ad.iv["d01"]
    tt = iv1[iv1["day"].isin(X.TEST_DAYS)]
    t_lo, t_hi = float(tt["t0"].min()), float(tt["t1"].max())
    res["test_window_utc"] = [time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(x)) for x in (t_lo, t_hi)]
    sy = {}
    for n in NODES:
        W = sysstat(a.sar_dir, n, t_lo, t_hi)
        ivn = ad.iv[n][ad.iv[n]["day"].isin(X.TEST_DAYS)]
        ck = clock_check(W, ivn)
        node = {"samples": int(len(W)), "clock": ck}
        comp = compactions(n)
        ks = comp[comp["keyspace_name"] == "keyspace1"]
        big = ks[ks["bytes_in"] >= 100e6]
        for fid in FIELDS:
            times = alarms[(fid, n)]
            hit = sample_flags(W, times)
            r = {"bunching": hourly_vmr(times, t_lo, t_hi), "alarm_samples": int(hit.sum())}
            for col in W.columns:
                x, y = W[col].to_numpy(float)[hit], W[col].to_numpy(float)[~hit]
                x, y = x[np.isfinite(x)], y[np.isfinite(y)]
                p = float(stats.mannwhitneyu(x, y, alternative="greater").pvalue) if len(x) and len(y) else None
                r[col] = {"median_alarm": X._r(np.median(x)) if len(x) else None,
                          "median_other": X._r(np.median(y)) if len(y) else None, "mw_p_greater": X._r(p, 6)}
            aw = r["dm-0_await"]
            r["await_held"] = bool(ck["best_lag"] == 0 and aw["median_alarm"] is not None and
                                   aw["median_alarm"] > aw["median_other"] and aw["mw_p_greater"] is not None
                                   and aw["mw_p_greater"] < 0.05)
            r["compaction_keyspace1_pm10min"] = near_share(times, ks["t"], 600.0, 600.0, t_lo, t_hi)
            r["compaction_keyspace1_ge100MB_pm10min"] = near_share(times, big["t"], 600.0, 600.0, t_lo, t_hi)
            r["collector_gaps_10min_before"] = gaps(ad.iv[n], times, t_lo, t_hi)
            node[fid] = r
        sy[n] = node
        os.makedirs(SAR_OUT, exist_ok=True)
        W.to_csv(f"{SAR_OUT}/x08_sar_{n}.csv")             # host data: outside the repository
    res["sysstat"] = sy
    X.log("x08 part 3 done")
    res["without_d01"] = without_d01(ad, ad_ref, model, verdict, issues)
    res["seconds"] = time.time() - t_start
    res["peak_mb"] = X.peak_mb()
    X.jdump(res, f"{X.OUT}/x08_d01disk.json")
    X.log(f"x08 done in {res['seconds']:.0f} s; issues {issues}")


if __name__ == "__main__":
    main()
