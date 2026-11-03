#!/usr/bin/env python3
"""Review check of the equivalence results (SPEC 7.2) from a fresh run of replay-raw, exact and through the codec.

    killtest/.venv/bin/python sigphi/review/check_replay.py --exact DIR --codec DIR

Independent of sigphi/tests/compare_equivalence.py: the exact path's per-field alarm, k = 2 and k = 3 counts are compared
with the registered verdict.json (per unit), and the codec path with the exact path unit by unit (largest |dphi|, differing
alarm onsets, k = 2 / k = 3 counts), with the grazing rule written out here: a differing onset is grazing when the exact
path's phi lies within 0.1 of k, or of k - 1, at any row within three of it.
"""
import argparse, gzip, json, os, sys
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VERDICT = os.path.join(ROOT, "killtest", "results", "confirm", "work", "stages", "verdict.json")
LINES = {"F11": 0.05, "F2": 0.1, "F3": 0.1, "F4": 0.1, "F5": 0.1, "F10": 0.1, "F7": 0.5, "LINK": 0.05, "LINKR": 0.05}


def load(path):
    with gzip.open(path, "rt") as f:
        return pd.read_csv(f)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--exact", required=True); ap.add_argument("--codec", required=True)
    a = ap.parse_args()
    v = json.load(open(VERDICT))["arms"]["dedicated"]["fields"]
    je = json.load(open(os.path.join(a.exact, "summary.json")))["fields"]
    jc = json.load(open(os.path.join(a.codec, "summary.json")))["fields"]
    print("EXACT path vs verdict.json (registered), per unit: alarms / k2 / k3 / exposure")
    bad = 0
    for key, f in je.items():
        fid = key.split("/")[0]
        vu = v[fid]["parts"][fid]["fa"]["per_unit_test"]
        for u, x in f["units"].items():
            r = vu.get(u)
            if r is None:
                print(f"  {key}/{u}: not in verdict.json"); bad += 1; continue
            mine = (x["alarms"], x["k2"], x["k3"], x["exposure"]); ref = (r["frozen_alarms"], r["k2"], r["k3"], r["exposure"])
            if mine != ref:
                print(f"  {key}/{u}: java {mine} verdict {ref}"); bad += 1
        print(f"  {key}: units {len(f['units'])}, alarms {sum(x['alarms'] for x in f['units'].values())} "
              f"(verdict {sum(r['frozen_alarms'] for r in vu.values())}), k2 {sum(x['k2'] for x in f['units'].values())} (verdict {sum(r['k2'] for r in vu.values())}), "
              f"k3 {sum(x['k3'] for x in f['units'].values())} (verdict {sum(r['k3'] for r in vu.values())})")
    print("  per-unit mismatches:", bad)
    print("\nCODEC path vs EXACT path, per field (my own comparison)")
    for key, f in je.items():
        fid = key.split("/")[0]
        if key not in jc:
            print(f"  {key}: absent through the codec"); continue
        maxd = 0.0; diff = 0; graz = 0; k2e = k2c = k3e = k3c = 0; ae = ac = 0; rows = 0
        for u in f["units"]:
            fn = f"{fid}__{key.split('/')[1]}__{u.replace('>', '-')}.csv.gz"
            E = load(os.path.join(a.exact, "units", fn)); C = load(os.path.join(a.codec, "units", fn))
            assert len(E) == len(C) and (E["g"].to_numpy() == C["g"].to_numpy()).all(), fn
            pe = E["phi"].fillna(0).to_numpy(float); pc = C["phi"].fillna(0).to_numpy(float)
            maxd = max(maxd, float(np.max(np.abs(pe - pc)))); rows += len(E)
            k = f["units"][u]["k"]
            oe = set(np.flatnonzero(E["alarm"].to_numpy() == 1)); oc = set(np.flatnonzero(C["alarm"].to_numpy() == 1))
            ae += len(oe); ac += len(oc)
            for i in oe ^ oc:
                diff += 1
                seg = pe[max(0, i - 3): i + 4]
                if np.min(np.abs(seg - k)) < 0.1 or np.min(np.abs(seg - (k - 1.0))) < 0.1:
                    graz += 1
            k2e += f["units"][u]["k2"]; k2c += jc[key]["units"][u]["k2"]; k3e += f["units"][u]["k3"]; k3c += jc[key]["units"][u]["k3"]
        line = LINES.get(fid, 0.1)
        ok = maxd <= line and (diff == 0 if fid == "F11" else diff == graz) and abs(k2e - k2c) <= 1 and abs(k3e - k3c) <= 1
        print(f"  {key}: rows {rows:,}, max|dphi| {maxd:.4f} (line {line}), alarms exact/codec {ae}/{ac}, differing {diff} (grazing {graz}), "
              f"k2 {k2e}/{k2c}, k3 {k3e}/{k3c} -> {'pass' if ok else 'MISS'}")
    for key in jc:
        if key not in je:
            print(f"  {key}: only in the codec output")


if __name__ == "__main__":
    main()
