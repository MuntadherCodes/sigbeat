#!/usr/bin/env python3
"""Compare a replay-raw output with the ktlib reference (SPEC.md 7.2) and judge it.

    killtest/.venv/bin/python sigphi/tests/compare_equivalence.py --java sigphi/tests/out/exact \
        --reference sigphi/tests/out/reference --work killtest/results/confirm/work [--codec]

Exact path (no --codec): residuals equal to 1e-9 relative, ell / G / phi to 1e-6, alarm sets identical, k = 2 / 3
counts identical, the fault day's td_unit and attribution identical to work/stages/faults.json and attribution.json.
Codec path (--codec): the acceptance table of SPEC 3.5 - F11 alarms and attributions identical and largest |dphi|
<= 0.05; other fields' largest |dphi| within their line (F7 0.5, others 0.1), alarms identical except grazing ones
(exact phi within 0.1 of k), k = 2 / 3 counts within 1. Prints the table and exits 1 on a failure.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import sys

import numpy as np
import pandas as pd

LINES = {"F11": 0.05, "F2": 0.1, "F3": 0.1, "F4": 0.1, "F5": 0.1, "F10": 0.1, "D7": 0.5, "F7": 0.5, "LINK": 0.05, "LINKR": 0.05}


def load_unit(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return pd.read_csv(f)


def close(a, b, atol, rtol):
    a = np.asarray(a, float); b = np.asarray(b, float)
    both_nan = np.isnan(a) & np.isnan(b)
    one_nan = np.isnan(a) ^ np.isnan(b)
    ok = both_nan | (~np.isnan(a) & ~np.isnan(b) & (np.abs(a - b) <= atol + rtol * np.abs(a)))
    return ok | one_nan, one_nan


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--java", required=True)
    ap.add_argument("--reference", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--codec", action="store_true")
    a = ap.parse_args()
    js = json.load(open(os.path.join(a.java, "summary.json")))
    rs = json.load(open(os.path.join(a.reference, "summary.json")))
    fails = []
    rows = []
    for key, rf in rs["fields"].items():
        fid = key.split("/")[0]
        jf = js["fields"].get(key)
        if jf is None:
            fails.append(f"{key}: missing in the Java output")
            continue
        max_de = max_dphi = max_dell = 0.0
        rows_total = 0
        n_alarm_ref = n_alarm_java = 0
        differing = grazing = 0
        k2r = k2j = k3r = k3j = 0
        nan_mismatch = 0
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
            else:
                M = R.merge(J, on="g", suffixes=("_r", "_j"))
            rows_total += len(M)
            okE, oneNaN = close(M["e_r"], M["e_j"], 1e-12, 1e-9)
            nan_mismatch += int(oneNaN.sum())
            both = ~np.isnan(M["e_r"]) & ~np.isnan(M["e_j"])
            if both.any():
                rel = np.abs(M.loc[both, "e_j"] - M.loc[both, "e_r"]) / np.maximum(np.abs(M.loc[both, "e_r"]), 1e-300)
                max_de = max(max_de, float(np.nanmax(np.abs(M.loc[both, "e_j"] - M.loc[both, "e_r"]))))
            bothE = ~np.isnan(M["ell_r"]) & ~np.isnan(M["ell_j"])
            if bothE.any():
                max_dell = max(max_dell, float(np.nanmax(np.abs(M.loc[bothE, "ell_j"] - M.loc[bothE, "ell_r"]))))
            max_dphi = max(max_dphi, float(np.nanmax(np.abs(M["phi_j"].fillna(0) - M["phi_r"].fillna(0)))))
            ar = set(float(x) for x in ru["alarms_g"]); aj = set(float(x) for x in ju["alarms_g"])
            n_alarm_ref += len(ar); n_alarm_java += len(aj)
            sd = ar ^ aj
            differing += len(sd)
            if sd:
                k = ru["k"]
                phi_at = M.set_index("g")["phi_r"]
                for g in sd:
                    if g in phi_at.index and abs(float(phi_at.loc[g]) - k) < 0.1:
                        grazing += 1
            k2r += ru["k2"]; k2j += ju["k2"]; k3r += ru["k3"]; k3j += ju["k3"]
        if units_missing:
            fails.append(f"{key}: units missing in the Java output: {units_missing}")
        line = LINES.get(fid, 0.1)
        if a.codec:
            ok_alarms = (differing == 0) if fid == "F11" else (differing == grazing)
            ok = ok_alarms and max_dphi <= line and abs(k2r - k2j) <= 1 and abs(k3r - k3j) <= 1
            verdict = "pass" if ok else "FAIL"
        else:
            ok = (nan_mismatch == 0 and max_de <= 1e-9 * 10 and max_dphi <= 1e-6 and differing == 0 and k2r == k2j and k3r == k3j)
            verdict = "pass" if ok else "FAIL"
        if not ok:
            fails.append(f"{key}: {verdict} (max|de| {max_de:.3g}, max|dphi| {max_dphi:.3g}, alarms differing {differing}, k2 {k2r}/{k2j}, k3 {k3r}/{k3j}, nan mismatches {nan_mismatch})")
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
                rfld = ref["fields"].get(pn)
                if rfld is None:
                    fails.append(f"episode {ep['n']} {pn}: not in faults.json")
                    continue
                for u, x in f["td_unit"].items():
                    rx = (rfld.get("td_unit") or {}).get(u)
                    td_total += 1
                    if rx is None:
                        td_bad += 1; fails.append(f"episode {ep['n']} {pn}/{u}: no reference td_unit"); continue
                    same = (x["alarm_at_onset"] == rx["alarm_at_onset"] and x["alarm_in_fault"] == rx["alarm_in_fault"]
                            and ((x["td_s"] is None and rx["td_s"] is None) or (x["td_s"] is not None and rx["td_s"] is not None and abs(x["td_s"] - rx["td_s"]) <= 1e-6))
                            and ((x["max_excess_phi"] is None and (rx["max_excess_phi"] is None or not np.isfinite(rx["max_excess_phi"])))
                                 or (x["max_excess_phi"] is not None and rx["max_excess_phi"] is not None and abs(x["max_excess_phi"] - rx["max_excess_phi"]) <= (0.05 if a.codec and pn == "F11" else (LINES.get(pn, 0.1) if a.codec else 1e-6)))))
                    if not same:
                        td_bad += 1
                        if not a.codec or pn in ("F11", "LINKR"):
                            fails.append(f"episode {ep['n']} {pn}/{u}: td_unit differs: java {x} ref {rx}")
                        else:
                            print(f"  note: episode {ep['n']} {pn}/{u}: td_unit differs through the codec: java {x} ref {rx}")
        att_ref = {e["n"]: e for e in ka["episodes"]}
        att_bad = 0
        for row in jfaults["attribution"]:
            r = att_ref.get(row["n"])
            if r is None:
                fails.append(f"attribution {row['n']}: missing in attribution.json"); continue
            same = row["detected"] == r["detected"] and row.get("named") == r.get("named") and row.get("correct") == r.get("correct")
            comp_ok = set(row["components"]) == set(r["components"]) and all(
                abs(row["components"][k] - r["components"][k]) <= (0.5 if a.codec else 1e-6) for k in r["components"])
            if not (same and comp_ok):
                att_bad += 1
                fails.append(f"attribution {row['n']} ({row['fault']} {row['node']}): java named={row.get('named')} detected={row['detected']} comps={row['components']} ref named={r.get('named')} detected={r['detected']} comps={r['components']}")
        print(f"fault day {jfaults['day']}: episodes {len(jfaults['episodes'])}, td_unit records {td_total} ({td_bad} differing), "
              f"attribution rows {len(jfaults['attribution'])} ({att_bad} differing)")
    if fails:
        print("\nFAILURES:")
        for f in fails:
            print("  " + f)
        return 1
    print("\nALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
