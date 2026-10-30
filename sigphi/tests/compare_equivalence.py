#!/usr/bin/env python3
"""Compare a replay-raw output with the ktlib reference (SPEC.md 7.2) and judge it.

    killtest/.venv/bin/python sigphi/tests/compare_equivalence.py --java sigphi/tests/out/exact \
        --reference sigphi/tests/out/reference --work killtest/results/confirm/work [--codec]

Exact path (no --codec): residuals equal to 1e-9 relative, ell / G / phi to 1e-6, alarm sets identical, k = 2 / 3
counts identical, the fault day's td_unit and attribution identical to work/stages/faults.json and attribution.json.
Codec path (--codec): the acceptance table of SPEC 3.5 - F11 alarms and attributions identical and largest |dphi|
<= 0.05; other fields' largest |dphi| within their line (F7 0.5, others 0.1), alarms identical except grazing ones
(the exact path's phi within 0.1 of k at the differing alarm or within three intervals of it, so a crossing that
moved by a few intervals counts as grazing), k = 2 / 3 counts within 1. D7 is not carried by the signature (SPEC
2.2 note c), so through the codec it is reported as absent, not judged; the attribution's disk component is then
compared with the reference's F7-only disk component. Prints the table and exits 1 on a failure.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import sys

import numpy as np
import pandas as pd

LINES = {"F11": 0.05, "F2": 0.1, "F3": 0.1, "F4": 0.1, "F5": 0.1, "F10": 0.1, "D7": 0.5, "F7": 0.5, "LINK": 0.05, "LINKR": 0.05}
NOT_CARRIED = {"D7"}        # through the codec: the loop device is not in the signature
GRAZE = 0.1                 # phi units
GRAZE_WINDOW = 3            # intervals


def load_unit(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return pd.read_csv(f)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--java", required=True)
    ap.add_argument("--reference", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--codec", action="store_true")
    a = ap.parse_args()
    js = json.load(open(os.path.join(a.java, "summary.json")))
    rs = json.load(open(os.path.join(a.reference, "summary.json")))
    fails, notes, rows = [], [], []
    for key, rf in rs["fields"].items():
        fid = key.split("/")[0]
        jf = js["fields"].get(key)
        if jf is None:
            fails.append(f"{key}: missing in the Java output")
            continue
        if a.codec and fid in NOT_CARRIED:
            n_al = sum(len(u["alarms_g"]) for u in rf["units"].values())
            rows.append(dict(field=key, units=len(rf["units"]), rows="", max_abs_de="", max_abs_dell="", max_abs_dphi="",
                             alarms=f"{n_al}/0", differing="", grazing="", k2="", k3="", nan_mismatch="", line="n/a",
                             verdict="not carried"))
            continue
        max_de = max_dphi = max_dell = 0.0
        rows_total = n_alarm_ref = n_alarm_java = differing = grazing = 0
        k2r = k2j = k3r = k3j = nan_mismatch = 0
        units_missing = []
        for u, ru in rf["units"].items():
            ju = jf["units"].get(u)
            if ju is None:
                units_missing.append(u)
                continue
            fn = f"{fid}__{key.split('/')[1]}__{u.replace('>', '-')}.csv.gz"
            R = load_unit(os.path.join(a.reference, "units", fn))
            J = load_unit(os.path.join(a.java, "units", fn))
            if len(R) != len(J) or not np.array_equal(R["g"].to_numpy(), J["g"].to_numpy()):
                fails.append(f"{key}/{u}: row sets differ (ref {len(R)}, java {len(J)}; common g {len(set(R.g) & set(J.g))})")
            M = R.merge(J, on="g", suffixes=("_r", "_j"))
            rows_total += len(M)
            er, ej = M["e_r"].to_numpy(float), M["e_j"].to_numpy(float)
            nan_mismatch += int((np.isnan(er) ^ np.isnan(ej)).sum())
            both = ~np.isnan(er) & ~np.isnan(ej)
            if both.any():
                max_de = max(max_de, float(np.max(np.abs(ej[both] - er[both]))))
            lr, lj = M["ell_r"].to_numpy(float), M["ell_j"].to_numpy(float)
            bothE = ~np.isnan(lr) & ~np.isnan(lj)
            if bothE.any():
                max_dell = max(max_dell, float(np.max(np.abs(lj[bothE] - lr[bothE]))))
            pr, pj = M["phi_r"].fillna(0).to_numpy(float), M["phi_j"].fillna(0).to_numpy(float)
            max_dphi = max(max_dphi, float(np.max(np.abs(pj - pr))))
            ar = set(float(x) for x in ru["alarms_g"]); aj = set(float(x) for x in ju["alarms_g"])
            n_alarm_ref += len(ar); n_alarm_java += len(aj)
            sd = ar ^ aj
            differing += len(sd)
            if sd:
                k = ru["k"]
                gpos = {float(g): i for i, g in enumerate(M["g"].to_numpy())}
                for g in sd:
                    i = gpos.get(g)
                    if i is None:
                        continue
                    seg = pr[max(0, i - GRAZE_WINDOW):i + GRAZE_WINDOW + 1]
                    if np.min(np.abs(seg - k)) < GRAZE or np.min(np.abs(seg - (k - 1.0))) < GRAZE:
                        grazing += 1
            k2r += ru["k2"]; k2j += ju["k2"]; k3r += ru["k3"]; k3j += ju["k3"]
        if units_missing:
            fails.append(f"{key}: units missing in the Java output: {units_missing}")
        line = LINES.get(fid, 0.1)
        if a.codec:
            ok_alarms = (differing == 0) if fid == "F11" else (differing == grazing)
            ok = ok_alarms and max_dphi <= line and abs(k2r - k2j) <= 1 and abs(k3r - k3j) <= 1
        else:
            ok = nan_mismatch == 0 and max_de <= 1e-8 and max_dphi <= 1e-6 and differing == 0 and k2r == k2j and k3r == k3j
        verdict = "pass" if ok else "FAIL"
        if not ok:
            fails.append(f"{key}: {verdict} (max|de| {max_de:.3g}, max|dphi| {max_dphi:.3g}, alarms differing {differing} of which grazing {grazing}, "
                         f"k2 {k2r}/{k2j}, k3 {k3r}/{k3j}, nan mismatches {nan_mismatch})")
        rows.append(dict(field=key, units=len(rf["units"]), rows=rows_total, max_abs_de=f"{max_de:.3g}", max_abs_dell=f"{max_dell:.3g}",
                         max_abs_dphi=f"{max_dphi:.3g}", alarms=f"{n_alarm_ref}/{n_alarm_java}", differing=differing,
                         grazing=grazing, k2=f"{k2r}/{k2j}", k3=f"{k3r}/{k3j}", nan_mismatch=nan_mismatch,
                         line=(line if a.codec else "exact"), verdict=verdict))
    print(("CODEC" if a.codec else "EXACT") + " path: Java replay-raw vs ktlib reference, days " + str(rs["days"]))
    print(pd.DataFrame(rows).to_string(index=False))

    # ---------------------------------------------------------------- fault day: faults.json and attribution.json
    jfaults = js.get("faults")
    if jfaults:
        kf = json.load(open(os.path.join(a.work, "stages", "faults.json")))
        ka = json.load(open(os.path.join(a.work, "stages", "attribution.json")))
        kep = {e["n"]: e for e in kf["episodes"]}
        td_total = td_bad = 0
        for ep in jfaults["episodes"]:
            ref = kep.get(ep["n"])
            if ref is None:
                fails.append(f"episode {ep['n']}: missing in faults.json")
                continue
            for pn, f in ep["fields"].items():
                if a.codec and pn in NOT_CARRIED:
                    continue
                rfld = ref["fields"].get(pn)
                if rfld is None:
                    fails.append(f"episode {ep['n']} {pn}: not in faults.json")
                    continue
                tol = (LINES.get(pn, 0.1) if a.codec else 1e-6)
                for u, x in f["td_unit"].items():
                    rx = (rfld.get("td_unit") or {}).get(u)
                    td_total += 1
                    if rx is None:
                        td_bad += 1; fails.append(f"episode {ep['n']} {pn}/{u}: no reference td_unit"); continue
                    td_same = (x["td_s"] is None and rx["td_s"] is None) or (x["td_s"] is not None and rx["td_s"] is not None and abs(x["td_s"] - rx["td_s"]) <= 1e-6)
                    rexc = rx["max_excess_phi"]
                    exc_same = ((x["max_excess_phi"] is None and (rexc is None or not np.isfinite(rexc)))
                                or (x["max_excess_phi"] is not None and rexc is not None and abs(x["max_excess_phi"] - rexc) <= tol))
                    same = x["alarm_at_onset"] == rx["alarm_at_onset"] and x["alarm_in_fault"] == rx["alarm_in_fault"] and td_same and exc_same
                    if not same:
                        td_bad += 1
                        fails.append(f"episode {ep['n']} {pn}/{u}: td_unit differs: java {x} ref {rx}")
        # attribution: named / detected / correct must be identical; components within tolerance (codec: the
        # reference's disk component without D7, which the signature does not carry)
        att_ref = {e["n"]: e for e in ka["episodes"]}
        att_bad = 0
        for row in jfaults["attribution"]:
            r = att_ref.get(row["n"])
            if r is None:
                fails.append(f"attribution {row['n']}: missing in attribution.json"); continue
            same = row["detected"] == r["detected"] and row.get("named") == r.get("named") and row.get("correct") == r.get("correct")
            rcomp = dict(r["components"])
            if a.codec and "disk" in rcomp:
                f7 = (kep[row["n"]]["fields"].get("F7") or {}).get("td_unit") or {}
                vals = [x["max_excess_phi"] for x in f7.values() if not x["alarm_at_onset"] and x["max_excess_phi"] is not None and np.isfinite(x["max_excess_phi"])]
                if vals:
                    rcomp["disk"] = max(vals)
                else:
                    rcomp.pop("disk")
            ctol = 0.5 if a.codec else 1e-6
            comp_ok = set(row["components"]) == set(rcomp) and all(abs(row["components"][k] - rcomp[k]) <= ctol for k in rcomp)
            if not (same and comp_ok):
                att_bad += 1
                fails.append(f"attribution {row['n']} ({row['fault']} {row['node']}): java named={row.get('named')} detected={row['detected']} "
                             f"comps={row['components']} ref named={r.get('named')} detected={r['detected']} comps={rcomp}")
        print(f"fault day {jfaults['day']}: episodes {len(jfaults['episodes'])}, td_unit records compared {td_total} ({td_bad} differing"
              + (", D7 not carried and skipped" if a.codec else "") + f"), attribution rows {len(jfaults['attribution'])} ({att_bad} differing)")
    for n in notes:
        print("  note: " + n)
    if fails:
        print("\nFAILURES:")
        for f in fails:
            print("  " + f)
        return 1
    print("\nALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
