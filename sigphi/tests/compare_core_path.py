#!/usr/bin/env python3
"""Compare the live core's archive replay (replay-raw --core, frozen setting) with the batch path (replay-raw) unit by unit:
same rows (g), same bin / valid / e / ell / G / phi / alarm / peers_used on the given days. Exact equality is expected: both
paths run the same Java arithmetic on the same rows; the core path only orders the work as the live schedule does."""
import argparse, csv, gzip, json, math, os, sys

def load(p):
    with gzip.open(p, "rt") as f:
        r = csv.DictReader(f)
        return list(r)

def num(x):
    return float("nan") if x == "" else float(x)

def same(a, b, tol):
    if a == "" and b == "": return True
    if a == "" or b == "": return False
    fa, fb = float(a), float(b)
    return abs(fa - fb) <= tol

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--core", required=True); ap.add_argument("--batch", required=True)
    ap.add_argument("--days", default="7,8,9,10"); ap.add_argument("--tol", type=float, default=0.0)
    a = ap.parse_args()
    days = set(a.days.split(","))
    cu, bu = os.path.join(a.core, "units"), os.path.join(a.batch, "units")
    names = sorted(set(os.listdir(cu)) & set(os.listdir(bu)))
    only_core = sorted(set(os.listdir(cu)) - set(os.listdir(bu))); only_batch = sorted(set(os.listdir(bu)) - set(os.listdir(cu)))
    cols = ["bin", "valid", "e_raw", "e", "ell", "G", "phi", "alarm", "peers_used"]
    total_rows = 0; bad_units = []; report = {}
    for n in names:
        c = {r["g"]: r for r in load(os.path.join(cu, n)) if r["day"] in days}
        b = {r["g"]: r for r in load(os.path.join(bu, n)) if r["day"] in days}
        missing = sorted(set(b) - set(c), key=int); extra = sorted(set(c) - set(b), key=int)
        diffs = {k: 0 for k in cols}; maxd = {k: 0.0 for k in ("e", "ell", "G", "phi")}
        for g in sorted(set(c) & set(b), key=int):
            rc, rb = c[g], b[g]
            for k in cols:
                if k in ("bin", "valid", "alarm", "peers_used"):
                    if (rc.get(k, "") or "") != (rb.get(k, "") or ""): diffs[k] += 1
                else:
                    if not same(rc.get(k, ""), rb.get(k, ""), a.tol): diffs[k] += 1
                    if k in maxd and rc.get(k, "") != "" and rb.get(k, "") != "": maxd[k] = max(maxd[k], abs(float(rc[k]) - float(rb[k])))
        alarms_c = sum(1 for g in c if c[g]["alarm"] == "1"); alarms_b = sum(1 for g in b if b[g]["alarm"] == "1")
        ok = not missing and not extra and all(v == 0 for v in diffs.values())
        total_rows += len(c)
        report[n] = {"rows": len(c), "missing": len(missing), "extra": len(extra), "diffs": diffs, "max_abs": maxd, "alarms_core": alarms_c, "alarms_batch": alarms_b, "ok": ok}
        if not ok: bad_units.append(n)
    print(f"units compared: {len(names)}  rows: {total_rows}  only in core: {len(only_core)}  only in batch: {len(only_batch)}")
    if only_core: print("  only core:", only_core[:10])
    if only_batch: print("  only batch:", only_batch[:10])
    worst = {k: max(r["max_abs"][k] for r in report.values()) for k in ("e", "ell", "G", "phi")} if report else {}
    print("largest |difference| over all units:", {k: f"{v:.3g}" for k, v in worst.items()})
    print(f"alarms: core {sum(r['alarms_core'] for r in report.values())}  batch {sum(r['alarms_batch'] for r in report.values())}")
    for n in bad_units:
        r = report[n]; print(f"  MISMATCH {n}: missing {r['missing']} extra {r['extra']} diffs {r['diffs']} max {r['max_abs']} alarms {r['alarms_core']}/{r['alarms_batch']}")
    verdict = "IDENTICAL" if not bad_units and not only_batch else "DIFFERENT"
    print("verdict:", verdict)
    with open(os.path.join(a.core, "compare_core_path.json"), "w") as f: json.dump({"verdict": verdict, "units": report, "only_core": only_core, "only_batch": only_batch}, f, indent=1)
    return 0 if verdict == "IDENTICAL" else 1

if __name__ == "__main__":
    sys.exit(main())
