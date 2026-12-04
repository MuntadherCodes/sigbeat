#!/usr/bin/env python3
"""EXPLORE-18 (killtest/results/confirm/explore/PLAN-17-18.md §4, with §11 points 6, 8, 11 and 12 and §13): the
criteria H1-H3 of the held-out check, read from the summary.json files that the frozen script (x17_rd.py at the tag
rd-frozen, run with --changes RD --r7) writes. This script runs nothing of the design and imports neither x17_rd.py
nor ktlib: it reads saved summaries and compares them with limits fixed in the plan. Exploratory, decides nothing.

    P=killtest/.venv/bin/python; X=sigphi/tests/x17_heldout.py
    $P $X selftest                      # the development run: §13's values of days 7-10 and the bar D1-D3 come out
    $P $X read --out sigphi/tests/out/explore-18

H1  every network fault within 60 s and the disk-delay fault within 600 s. A detection counts only while the fault
    is present: the run's censor (300 s on the kill-test archive) caps the limit (§11 point 11). A signal in S at the
    fault's start has no time and counts as not met (§11 point 8).
H2  on the judged days (4-7), per signal: lambda_M and the suspected-time share at most the limits §13 states
    (lambda_M 0.25 for F11 and 0.616 for F7-rel per node-day of 8,640 intervals of exposure; shares 0.5 % and
    0.892 %). The unrounded limits (the larger of the floor and twice the development value) are computed beside
    them, and a case where the two would judge differently is flagged, not decided.
H3  I1-I3 hold. I3 applies to a claimed fault whose node suspicion was long; for a short one the k before and after
    is listed and I3 is not applied (§11 point 12).
Verdict: "RD carries over" if H1-H3 hold on the dedicated arm; the shared arm is reported beside it.
"""
from __future__ import annotations

import argparse
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SIGS = ["F11", "F7"]
NAME = {"F11": "F11", "F7": "F7-rel"}
LIMIT_S = {"F11": 60.0, "F7": 600.0}                     # H1 (PLAN §4)
FLOOR = {"lambda_M": 0.25, "share": 0.005}               # H2's floors (PLAN §4)
STATED = {"lambda_M": {"F11": 0.25, "F7": 0.616},        # H2's limits as §13 states them
          "share": {"F11": 0.005, "F7": 0.00892}}
DEV_STATED = {"lambda_M": {"F11": 0.044, "F7": 0.308},   # the development values §13 names (days 7-10)
              "share": {"F11": 0.00003, "F7": 0.00446}}
DEV_RUN = os.path.join(ROOT, "sigphi", "tests", "out", "explore-17", "confirm_dedicated_n6_RD+R7_m1.25", "summary.json")
MS = [1.0, 1.25, 1.5, 2.0]
ARMS = ["dedicated", "shared"]


def md_table(rows):
    if not rows:
        return "(none)"
    cols = list(rows[0])
    out = ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    return "\n".join(out)


def td_txt(t):
    return "none" if t is None else f"{t:.1f}"


def dev_values():
    r = json.load(open(DEV_RUN))
    assert r["archive"] == "confirm" and r["arm"] == "dedicated" and len(r["nodes"]) == 6 and r["r7"] and r["m"] == 1.25 \
        and r["changes"] == ["R1", "R2", "R3", "R4", "R5", "R6"], "the development run is not RD with R7 at m = 1.25"
    return r, {q: {s: float(r["measures"][s]["7–10"][q]) for s in SIGS} for q in ("lambda_M", "share")}


def limits(dev):
    return {q: {s: max(FLOOR[q], 2.0 * dev[q][s]) for s in SIGS} for q in ("lambda_M", "share")}


def judge(r, dev):
    """H1-H3 of one run's summary. Returns the conditions with the numbers behind them."""
    j = r["judged"]
    exact = limits(dev)
    out = {"tag": r["tag"], "judged_days": j, "H1": {}, "H2": {}, "H3": {}}
    for s in SIGS:
        eps = [e for e in r["episodes"] if e["claimed"] == s]
        rows = []
        for e in eps:
            x = e[s]
            lim = min(LIMIT_S[s], float(e["censor_s"]))
            met = (not x["in_s_at_start"]) and x["td"] is not None and x["td"] <= lim
            rows.append({"n": e["n"], "node": e["node"], "load": e["load"], "td": x["td"], "in_s_at_start": bool(x["in_s_at_start"]),
                         "limit_s": lim, "met": bool(met)})
        out["H1"][s] = {"faults": rows, "met": bool(rows) and all(x["met"] for x in rows)}
        m_ = r["measures"][s][j]
        h2 = {"transitions": m_["transitions"], "node_days": m_["node_days"], "suspected_s": m_["suspected_s"]}
        for q in ("lambda_M", "share"):
            v = float(m_[q])
            a_, b_ = v <= STATED[q][s], v <= exact[q][s]
            h2[q] = {"value": v, "limit_stated": STATED[q][s], "limit_unrounded": exact[q][s], "met": bool(a_),
                     "met_unrounded": bool(b_), "the_two_limits_differ_in_outcome": bool(a_ != b_)}
        h2["met"] = h2["lambda_M"]["met"] and h2["share"]["met"]
        out["H2"][s] = h2
    ck = r["checks"]
    out["H3"] = {"I1": {"holds": bool(ck["I1"]["holds"]), "long_suspicions": ck["I1"]["long_suspicions"], "violations": len(ck["I1"]["violations"])},
                 "I2": {"holds": bool(ck["I2"]["holds"]), "onsets_on_a_first_row_after_a_refit": ck["I2"]["onsets_on_a_first_row_after_a_refit"],
                        "violations": len(ck["I2"]["violations"])},
                 "I3": {"holds": bool(ck["I3"]["holds"]), "faults": ck["I3"]["faults"]}}
    out["H3"]["met"] = all(out["H3"][c]["holds"] for c in ("I1", "I2", "I3"))
    out["H1_met"] = all(out["H1"][s]["met"] for s in SIGS)
    out["H2_met"] = all(out["H2"][s]["met"] for s in SIGS)
    out["H3_met"] = out["H3"]["met"]
    out["all_met"] = out["H1_met"] and out["H2_met"] and out["H3_met"]
    out["flag_limits"] = any(out["H2"][s][q]["the_two_limits_differ_in_outcome"] for s in SIGS for q in ("lambda_M", "share"))
    return out


def selftest(a) -> None:
    """The reader on the development run: §13's development values and limits, and EXPLORE-17's bar numbers."""
    r, dev = dev_values()
    ex = limits(dev)
    bad = []
    for q, nd in (("lambda_M", 3), ("share", 5)):
        for s in SIGS:
            if round(dev[q][s], nd) != DEV_STATED[q][s]:
                bad.append(f"development {q} {s}: {dev[q][s]} does not round to §13's {DEV_STATED[q][s]}")
            if abs(ex[q][s] - STATED[q][s]) > (0.001 if q == "lambda_M" else 0.00001):
                bad.append(f"limit {q} {s}: unrounded {ex[q][s]} against §13's {STATED[q][s]}")
    jd = judge(r, dev)
    tds = {s: [round(x["td"], 1) for x in jd["H1"][s]["faults"]] for s in SIGS}
    if tds != {"F11": [18.2, 16.0, 22.7, 16.9], "F7": [21.3, 86.1, 21.8, 89.9]}:
        bad.append(f"the eight detection times differ from EXPLORE-17 R1.1: {tds}")
    if [jd["H2"][s]["transitions"] for s in SIGS] != [1, 7] or not jd["H3"]["met"] or not jd["H1_met"]:
        bad.append("transitions, D1 or D3 differ from EXPLORE-17 R1.1")
    print(json.dumps({"development_values_days_7_10": dev, "limits_unrounded": ex, "limits_stated_in_§13": STATED,
                      "detection_times": tds, "transitions": {s: jd["H2"][s]["transitions"] for s in SIGS},
                      "I1_I2_I3": [jd["H3"][c]["holds"] for c in ("I1", "I2", "I3")], "mismatches": bad}, indent=1, ensure_ascii=False))
    if bad:
        raise SystemExit("selftest failed: stop")
    print("selftest: the reader gives §13's development values and limits and EXPLORE-17's bar numbers")


def read(a) -> None:
    _, dev = dev_values()
    ex = limits(dev)
    res: dict = {"development_values_days_7_10": dev, "limits_stated_in_§13": STATED, "limits_unrounded": ex, "arms": {}}
    rep = ["# EXPLORE-18: the held-out check — the criteria H1–H3 (kill-test archive, three nodes, peer minimum 2)\n",
           "Written by `sigphi/tests/x17_heldout.py read` from the `summary.json` of each run of the frozen script "
           "(`x17_rd.py` at the tag `rd-frozen`, `--changes RD --r7`). Exploratory, decides nothing.\n",
           "H2's limits (PLAN §13): λ_M at most 0.25 (F11) and 0.616 (F7-rel) per node-day; suspected-time share at most 0.5 % and 0.892 %. "
           f"Unrounded (the larger of the floor and twice the development value): λ_M {ex['lambda_M']['F11']:.4f} and {ex['lambda_M']['F7']:.4f}; "
           f"shares {100 * ex['share']['F11']:.4f} % and {100 * ex['share']['F7']:.4f} %.\n"]
    for arm in ARMS:
        runs = {}
        for m in MS:
            p = os.path.join(a.out, f"killtest_{arm}_n3_RD+R7_m{m:g}", "summary.json")
            if os.path.exists(p):
                r = json.load(open(p))
                assert r["archive"] == "killtest" and r["arm"] == arm and len(r["nodes"]) == 3 and r["peer_min"] == 2 and r["r7"] \
                    and r["m"] == m and r["changes"] == ["R1", "R2", "R3", "R4", "R5", "R6"] and r["judged"] == "4–7", p
                runs[m] = (r, judge(r, dev))
        if 1.25 not in runs:
            continue
        r, jd = runs[1.25]
        res["arms"][arm] = {"m1.25": jd, "tradeoff": {f"{m:g}": {"H1_met": x[1]["H1_met"], "H2_met": x[1]["H2_met"], "H3_met": x[1]["H3_met"]} for m, x in runs.items()}}
        decides = " (decides the verdict)" if arm == "dedicated" else " (reported beside it; does not decide)"
        rep.append(f"## Arm `{arm}`{decides}: nodes {', '.join(r['nodes'])}; frozen RD at m = 1.25\n")
        rows = []
        for s in SIGS:
            h1, h2 = jd["H1"][s], jd["H2"][s]
            lim = sorted({x["limit_s"] for x in h1["faults"]})
            rows.append({"signal": NAME[s],
                         "H1: claimed faults within the limit": " / ".join(("in S at onset" if x["in_s_at_start"] else td_txt(x["td"])) for x in h1["faults"])
                         + f" s (episodes {', '.join(str(x['n']) for x in h1['faults'])}) against {' / '.join(f'{v:.0f}' for v in lim)} s: " + ("met" if h1["met"] else "NOT met"),
                         "H2: λ_M on days 4–7": f"{h2['lambda_M']['value']:.3f} ({h2['transitions']} transitions over {h2['node_days']:.2f} node-days) against {h2['lambda_M']['limit_stated']:.3f}: "
                         + ("met" if h2["lambda_M"]["met"] else "NOT met"),
                         "H2: suspected-time share": f"{100 * h2['share']['value']:.3f} % ({h2['suspected_s']:,.0f} s) against {100 * h2['share']['limit_stated']:.3f} %: "
                         + ("met" if h2["share"]["met"] else "NOT met")})
        rep.append(md_table(rows))
        h3 = jd["H3"]
        rep.append(f"\n- **H3.** I1 {'holds' if h3['I1']['holds'] else 'FAILS'} ({h3['I1']['long_suspicions']} long node suspicions, {h3['I1']['violations']} violations); "
                   f"I2 {'holds' if h3['I2']['holds'] else 'FAILS'} ({h3['I2']['onsets_on_a_first_row_after_a_refit']} onsets on a first row after a refit, {h3['I2']['violations']} violations); "
                   f"I3 {'holds' if h3['I3']['holds'] else 'FAILS'}.")
        rows = []
        for x in h3["I3"]["faults"]:
            if not x["detected"]:
                rows.append({"ep": x["n"], "signal": NAME[x["signal"]], "node": x["node"], "node suspicion": "not detected", "k at onset": "—",
                             "k at the first refit after the re-arm": "—", "ratio": "—", "I3": "not applied"})
                continue
            rows.append({"ep": x["n"], "signal": NAME[x["signal"]], "node": x["node"], "node suspicion": "long" if x["long"] else "short (at most 300 s)",
                         "k at onset": f"{x['k_at_onset']:.1f}", "k at the first refit after the re-arm": "—" if x["k_after"] is None else f"{x['k_after']:.1f}",
                         "ratio": "—" if x["ratio"] is None else f"{x['ratio']:.3f}",
                         "I3": ("holds" if x["holds"] else "FAILS") if x["applies"] else "not applied (§11 point 12)"})
        rep.append("\n" + md_table(rows))
        if jd["flag_limits"]:
            rep.append("\n**Flag:** a value lies between §13's stated limit and the unrounded one; the stated limit is used above and the case is for the author.")
        rep.append(f"\n**H1 {'met' if jd['H1_met'] else 'NOT met'}; H2 {'met' if jd['H2_met'] else 'NOT met'}; H3 {'met' if jd['H3_met'] else 'NOT met'}.**\n")
        rows = []
        for m, (rm, jm) in sorted(runs.items()):
            row = {"m": f"{m:g}"}
            for s in SIGS:
                row[f"{NAME[s]}: T_D (s)"] = " / ".join(("in S at onset" if x["in_s_at_start"] else td_txt(x["td"])) for x in jm["H1"][s]["faults"])
                row[f"{NAME[s]}: transitions days 4–7"] = jm["H2"][s]["transitions"]
                row[f"{NAME[s]}: λ_M"] = f"{jm['H2'][s]['lambda_M']['value']:.3f}"
                row[f"{NAME[s]}: share"] = f"{100 * jm['H2'][s]['share']['value']:.3f} %"
            row["H1 / H2 / H3 (stated at m = 1.25; for information elsewhere)"] = " / ".join("met" if jm[c] else "not met" for c in ("H1_met", "H2_met", "H3_met"))
            rows.append(row)
        rep.append("Over m (for information; the criteria are stated at m = 1.25):\n\n" + md_table(rows) + "\n")
        p = os.path.join(a.out, f"replication_frozen_killtest_{arm}.json")
        if os.path.exists(p):
            x = json.load(open(p))
            rep.append("Registered by the kill test at its frozen thresholds (quoted from the stage files through the replication record, " +
                       ("which reproduced them" if not x["mismatches"] else "REPLICATION MISMATCH") + "): " +
                       "; ".join(f"{s} `{x['frozen'][s]['variant']}` alarms on days 4–7 " + " / ".join(str(v) for v in x["alarms"][s]["registered_per_unit"].values())
                                 + f" over {sum(x['alarms'][s]['registered_exposure'].values()):,} intervals" for s in SIGS) + "; `td_s` " +
                       "; ".join(f"ep {d['n']} {d['fault']} {d['signal']} {td_txt(d['registered_td_s'])}" for d in x["detection_records"]) + ".\n")
            res["arms"][arm]["registered"] = {"alarms": x["alarms"], "detection_records": x["detection_records"], "replication_mismatches": x["mismatches"]}
    ded = res["arms"].get("dedicated", {}).get("m1.25")
    if ded:
        res["verdict"] = "RD carries over" if ded["all_met"] else "RD does not carry over: " + ", ".join(c for c in ("H1", "H2", "H3") if not ded[c + "_met"]) + " not met on the dedicated arm"
        rep.insert(3, f"**Verdict (PLAN §4; the dedicated arm decides): {res['verdict']}.**\n")
    sh = res["arms"].get("shared", {}).get("m1.25")
    if ded and sh:
        res["expectation_9"] = {"dedicated: H1 to H3 hold": bool(ded["all_met"]), "shared: H1 holds": bool(sh["H1_met"]),
                                "shared: H2 (named at risk)": "met" if sh["H2_met"] else "not met", "shared: H3": "met" if sh["H3_met"] else "not met"}
    open(os.path.join(a.out, "heldout.md"), "w").write("\n".join(rep) + "\n")
    json.dump(res, open(os.path.join(a.out, "heldout.json"), "w"), indent=1, ensure_ascii=False)
    print(f"read: {', '.join(res['arms'])} → heldout.md, heldout.json")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["selftest", "read"])
    ap.add_argument("--out", default=os.path.join(ROOT, "sigphi", "tests", "out", "explore-18"))
    a = ap.parse_args()
    {"selftest": selftest, "read": read}[a.stage](a)


if __name__ == "__main__":
    main()
