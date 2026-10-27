"""(a) of the 24 October 2026 deviation (AMENDMENT_A10): frozen-threshold alarms that start inside a load-generator
stall window. Labelled "load-generator stalls, reported only"; the registered verdict stays the decision.

It reads the registered work folder (results/confirm/work) and writes only --out (and its .txt beside it). It uses the
frozen code (ktlib) and the frozen model, unchanged, and rebuilds the deployed CUSUM of every judged field, part and
unit exactly as the stage that counts its excursions does:

  reference  days.reference (day 6), the freeze's path (stages._freeze_field, stages.py:609): the curve days' curve
             (days 4-5, refitted), day-6 residuals not winsorised, the frozen threshold models. The per-unit counts
             of the frozen excursion_counts must equal the frozen model's ref.excursions, else nothing is reported.
  test       days 7-10, only after the registered verdict, judge_field's path (stages.py:756): the frozen curves,
             test-day residuals not winsorised, the frozen models. The per-unit counts must equal verdict.json's
             fa.per_unit_test, else nothing is reported.

Definitions:
  alarm      the start of a frozen-threshold excursion: cusum.excursions(phi, h / ln 10) on the deployed CUSUM path,
             as excursion_counts has it (its frozen_alarms). Its interval is the test row where phi first reaches h.
  in window  a row whose 10-s interval has t0 < close and t1 > open for some window of the stall_rule.py outputs
             given (--windows): the overlap rule of stall_mask_rerun.py. t0, t1 are the unit's node's interval; for a
             link m>t, the target's, as fields.link_frame takes usable and fa_set from the target.
  exposure   rows with a finite CUSUM increment, as excursion_counts has it; exposure in windows is the same count
             over the rows in a window.

  .venv/bin/python results/confirm/tools/stall_alarms.py reference --windows results/confirm/stalls/stalls-d4-8.json \
        --out results/confirm/stalls/alarms-d6.json
  .venv/bin/python results/confirm/tools/stall_alarms.py test --windows results/confirm/stalls/stalls-d4-8.json \
        results/confirm/stalls/stalls-d8.json results/confirm/stalls/stalls-d9.json \
        results/confirm/stalls/stalls-d10.json --out results/confirm/stalls/alarms-d7-10.json
"""
import argparse
import json
import os
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
from stall_mask_rerun import CONFIG, REG, ROOT, TEST_DAYS, load_windows, sha  # noqa: E402

import numpy as np  # noqa: E402

from ktlib.analysis import checks as C  # noqa: E402
from ktlib.analysis import cusum as K  # noqa: E402
from ktlib.analysis import stages as S  # noqa: E402
from ktlib.analysis.curves import Curve  # noqa: E402
from ktlib.config import days as day_roles, judged_fields, load as load_config  # noqa: E402

LABEL = "load-generator stalls, reported only"
COUNT_KEYS = ("exposure", "k2", "k3", "frozen_alarms")


def utc(t):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t)) if np.isfinite(t) else None


def interval_times(ad):
    """Per node: g -> (t0, t1) of its interval table."""
    return {n: iv.drop_duplicates("g").set_index("g")[["t0", "t1"]] for n, iv in ad.iv.items()}


def in_windows(t0, t1, wins):
    hit = np.zeros(len(t0), bool)
    for o, c in wins:
        hit |= (t0 < c) & (t1 > o)
    return hit


def part_alarms(ps, E, knee, models, times, wins):
    """Per unit: the frozen excursion_counts, then each frozen-threshold alarm with its interval and window flag."""
    exc = C.excursion_counts(ps, E, knee, models)
    out = {}
    for u, rec in exc.items():
        m, U = models[u], ps.units[u]
        ell = C.unit_series(ps, E, u, knee, m)
        phi = K.cusum_path(ell) / K.LN10
        node = u.split(">")[1] if ">" in u else u
        tt = times[node].reindex(U.g)
        t0, t1 = tt["t0"].to_numpy(float), tt["t1"].to_numpy(float)
        inw = in_windows(t0, t1, wins)
        fin = np.isfinite(ell)
        r = {**rec, "exposure_in_windows": int((fin & inw).sum()), "rows_without_time": int(np.isnan(t0).sum())}
        if np.isfinite(m.h):
            al = K.excursions(phi, m.h / K.LN10)
            r["alarms"] = int(len(al))
            r["alarms_in_windows"] = int(inw[al].sum())
            r["alarm_list"] = [{"g": int(U.g[i]), "day": int(U.day[i]), "t0_utc": utc(t0[i]), "in_window": bool(inw[i])}
                               for i in al]
        else:
            r["alarms"] = r["alarms_in_windows"] = None
            r["alarm_list"] = []
        out[u] = r
    return out


def check_counts(got, expect, where):
    issues = []
    if set(got) != set(expect):
        issues.append(f"{where}: units {sorted(got)} != expected {sorted(expect)}")
    for u in sorted(set(got) & set(expect)):
        for k in COUNT_KEYS:
            if got[u].get(k) != expect[u].get(k):
                issues.append(f"{where}/{u}: {k} {got[u].get(k)} != expected {expect[u].get(k)}")
        if got[u]["alarms"] is not None and got[u]["alarms"] != got[u]["frozen_alarms"]:
            issues.append(f"{where}/{u}: alarm list {got[u]['alarms']} != frozen_alarms {got[u]['frozen_alarms']}")
    return issues


def totals(units):
    keys = ("exposure", "exposure_in_windows", "alarms", "alarms_in_windows")
    return {k: int(sum(r[k] for r in units.values() if r[k] is not None)) for k in keys}


def run(mode, work, cfg, model, test_days, wins, verdict=None):
    dr = day_roles(cfg)
    cd, rd, fd = dr["curve"], dr["reference"], dr["final_training"]
    res, issues = {}, []
    for arm, fields in model["arms"].items():
        days = sorted(set(cd) | {rd} | set(fd)) if mode == "reference" else sorted(set(fd) | set(test_days))
        ad = C.ArmData(work, cfg, arm, days=days)
        times = interval_times(ad)
        for fid in judged_fields(cfg):
            fm = fields.get(fid)
            if fm is None:
                continue
            key = f"{arm}/{fid}"
            if fm["variant"] is None:
                res[key] = {"variant": None, "note": "no frozen definition", "parts": {}}
                continue
            v = S._variant(fid, fm["variant"])
            knee = fm["knee"]
            if mode == "reference":
                coefs = S._costmodel_coefs(ad, cfg, cd) if v.needs_fit else None
            else:
                coefs = fm.get("coef")
            parts = {}
            for part in v.parts:
                pm = fm["parts"].get(part.name)
                if not pm or not pm["units"]:
                    parts[part.name] = {"note": "no frozen model"}
                    continue
                F = C.part_frame(ad, v, part, coefs)
                models = {u: K.model_from_dict(d["model"]) for u, d in pm["units"].items()}
                if mode == "reference":
                    ps = C.PartSet(F, v.kind, cfg, cd, [rd], peer=v.peer, scope=v.scope,
                                   floor_rate=pm.get("floor_rate", 0.0))
                    expect = pm["ref"]["excursions"]
                else:
                    if F.empty or not F["day"].isin(test_days).any():
                        parts[part.name] = {"note": "no test data"}
                        continue
                    ps = C.PartSet(F, v.kind, cfg, fd, test_days, peer=v.peer, scope=v.scope,
                                   floor_rate=pm.get("floor_rate", 0.0))
                    for u, d in pm["units"].items():
                        if u in ps.units:
                            ps.point[u] = Curve.from_dict(d["curve"])
                    expect = verdict["arms"][arm]["fields"][fid]["parts"][part.name]["fa"]["per_unit_test"]
                E = ps.residuals(ps.point, winsorise=False)
                units = part_alarms(ps, E, knee, models, times, wins)
                issues += check_counts(units, expect, f"{key}/{part.name}")
                parts[part.name] = {"kind": v.kind, "totals": totals(units), "units": units}
            res[key] = {"variant": fm["variant"], "knee": knee, "parts": parts}
            print(f"[{time.strftime('%H:%M:%S', time.gmtime())}] {key} done", flush=True)
    return res, issues


def text(out):
    lines = [f"{LABEL}: frozen-threshold alarms in stall windows, {out['mode']} (days {out['days']})",
             f"windows {out['windows']} from {', '.join(os.path.basename(p) for p in out['windows_files'])}; "
             f"issues {len(out['issues'])}",
             f"{'field':18s} {'alarms in windows':>18s} {'exposure in windows':>24s}"]
    for key, f in out["fields"].items():
        for pn, p in f["parts"].items():
            if "totals" not in p:
                lines.append(f"{key:18s} {p.get('note', '')}")
                continue
            t = p["totals"]
            name = key if pn == key.split("/")[1] else f"{key}/{pn}"
            lines.append(f"{name:18s} {t['alarms_in_windows']:>8d} of {t['alarms']:<7d} "
                         f"{t['exposure_in_windows']:>10d} of {t['exposure']:<10d}")
            if key.split("/")[1] in ("LINK", "LINKR"):
                for u, r in p["units"].items():
                    a = "-" if r["alarms"] is None else f"{r['alarms_in_windows']} of {r['alarms']}"
                    lines.append(f"  {u:16s} {a:>18s} {r['exposure_in_windows']:>10d} of {r['exposure']:<10d}")
    for i in out["issues"]:
        lines.append(f"ISSUE {i}")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", choices=("reference", "test"))
    ap.add_argument("--windows", nargs="+", required=True, help="stall_rule.py outputs")
    ap.add_argument("--work", default=REG)
    ap.add_argument("--days", nargs="+", type=int, default=list(TEST_DAYS), help="test mode only")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    a.windows, a.out = [os.path.abspath(p) for p in a.windows], os.path.abspath(a.out)
    os.chdir(ROOT)
    cfg = load_config(CONFIG)
    work = a.work
    mp = os.path.join(work, "frozen", "model.json")
    model = S.load_model(work)
    verdict = None
    if a.mode == "reference":
        days = [day_roles(cfg)["reference"]]
    else:
        vp = os.path.join(work, "stages", "verdict.json")
        if not os.path.exists(vp):
            raise SystemExit("the registered verdict comes first: " + vp + " is missing")
        verdict = json.load(open(vp))
        days = sorted(a.days)
        if days != sorted(verdict["test_days"]):
            raise SystemExit(f"--days {days} != the verdict's test days {verdict['test_days']}")
        if verdict.get("model_sha256") != sha(mp):
            raise SystemExit("verdict.json was judged with another model")
    wins, files = load_windows(a.windows, days)
    res, issues = run(a.mode, work, cfg, model, days, wins, verdict)
    out = {"label": LABEL, "mode": a.mode, "days": days, "work": work, "model_sha256": sha(mp),
           "verdict_sha256": sha(os.path.join(work, "stages", "verdict.json")) if verdict else None,
           "git": S.git_state(), "config_sha256": S.config_hash(cfg), "windows_files": files,
           "windows": len(wins), "issues": issues, "fields": res}
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
    txt = text(out)
    with open(os.path.splitext(a.out)[0] + ".txt", "w") as f:
        f.write(txt)
    print(txt, end="", flush=True)
    return 2 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
