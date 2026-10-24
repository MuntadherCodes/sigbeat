"""(b) of the 24 October 2026 deviation (AMENDMENT_A10): the freeze and the verdict re-run with stall intervals left out.
Reported only; the registered verdict (results/confirm/work) stays the decision.

Every analysis step is the frozen `kt` (bin/kt with config/confirm.yaml, run through .venv/bin/python), unchanged. This
script only edits the interval tables of its own work folder (default results/confirm/work-stall), never ktlib/, bin/
or results/confirm/work/:

  mask      every 10-s interval of days 4-10 with t0 < window close and t1 > window open, for any window in the
            stall_rule.py outputs given (--windows), gets usable = False and fa_set = False, and a column stall = True.
            The segment column is then recomputed with the frozen ingest.assign_segments. Link rows take usable and
            fa_set from their target node's interval (fields.link_frame), so they are masked with them. Nothing else
            changes: ok, bins and x100 (ingest.json) stay as the ingest wrote them. The counts go to stall_mask.json.

Steps (run each as a detached job: nohup setsid, single-threaded BLAS, ulimit -v, a log file):

  freeze   kt ingest days 2-6 into the work folder; mask days 4-6; kt power, kt choose, kt freeze.
           Needs only days 2-6. Afterwards commit <work>/frozen, <work>/stages, <work>/ingest.json,
           <work>/ingest_log.jsonl, <work>/config.json and <work>/stall_mask.json: the frozen code's ingest refuses a
           test day (and its verdict refuses to judge) with an uncommitted model.
  verdict  only after the registered verdict (results/confirm/work/stages/verdict.json) is written, and with
           windows for every day 4-10. kt ingest days 2-10 into the work folder (it rewrites the tables); mask days
           4-10; kt verdict --days 7 8 9 10.
  compare  side by side with the registered result: per field and unit the frozen h, per part the false-alarm ratio
           go line, per field the verdict word and reasons, and the resource roll-up. Written to --out.

  .venv/bin/python results/confirm/tools/stall_mask_rerun.py freeze  --windows results/confirm/stalls/stalls-d4-8.json
  .venv/bin/python results/confirm/tools/stall_mask_rerun.py verdict --windows results/confirm/stalls/stalls-d4-8.json \
        results/confirm/stalls/stalls-d9.json results/confirm/stalls/stalls-d10.json
  .venv/bin/python results/confirm/tools/stall_mask_rerun.py compare --out results/confirm/stalls/compare.json
"""
import argparse
import glob
import hashlib
import json
import os
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))   # killtest/
sys.path.insert(0, ROOT)
from ktlib.analysis.ingest import assign_segments  # noqa: E402

import pandas as pd  # noqa: E402

CONFIG = "config/confirm.yaml"
REG = "results/confirm/work"
INGEST_ARGS = ["--raw", "results/confirm/raw", "--runner", "results/confirm/runner",
               "--hosts", "results/confirm/hosts.json", "--capacity-dir", "results/confirm"]
MASK_DAYS = (4, 5, 6, 7, 8, 9, 10)
TEST_DAYS = (7, 8, 9, 10)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def kt(*args):
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    cmd = [os.path.join(ROOT, ".venv", "bin", "python"), "bin/kt", "--config", CONFIG, *args]
    print(f"[{time.strftime('%H:%M:%S', time.gmtime())}] {' '.join(cmd[1:])}", flush=True)
    r = subprocess.run(cmd, cwd=ROOT, env=env)
    if r.returncode != 0:
        raise SystemExit(f"kt {args[0]} failed with rc {r.returncode}")


def load_windows(paths, need_days):
    wins, files, days = [], {}, set()
    for p in paths:
        d = json.load(open(p))
        files[p] = sha(p)
        days |= set(d["days"])
        wins += [(w["open"], w["close"]) for w in d["windows"]]
    missing = sorted(set(need_days) - days)
    if missing:
        raise SystemExit(f"no stall_rule.py output covers days {missing}")
    return sorted(wins), files


def mask(work, windows, files, days):
    import yaml
    cfg = yaml.safe_load(open(os.path.join(ROOT, CONFIG)))
    seg_len = int(cfg["analysis"]["segment_intervals"])
    out = {"days": list(days), "windows_files": files, "windows": len(windows), "nodes": {}}
    for p in sorted(glob.glob(os.path.join(ROOT, work, "intervals", "*.csv.gz"))):
        node = os.path.basename(p).split(".")[0]
        iv = pd.read_csv(p, low_memory=False)
        for c in ("usable", "fa_set"):
            iv[c] = iv[c].astype(str).str.lower().isin(["true", "1", "1.0"])
        hit = pd.Series(False, index=iv.index)
        for o, c in windows:
            hit |= (iv["t0"] < c) & (iv["t1"] > o)
        hit &= iv["day"].isin(days)
        rec = {}
        for d in days:
            k = hit & (iv["day"] == d)
            rec[str(d)] = {"intervals": int(k.sum()), "usable_removed": int((k & iv["usable"]).sum()),
                           "fa_set_removed": int((k & iv["fa_set"]).sum())}
        iv = iv.copy()
        iv["stall"] = hit
        iv.loc[hit, ["usable", "fa_set"]] = False
        iv = assign_segments(iv, seg_len)
        iv.to_csv(p, index=False)
        out["nodes"][node] = rec
        print(f"masked {node}: " + ", ".join(f"day {d} {v['intervals']}" for d, v in rec.items()), flush=True)
    with open(os.path.join(ROOT, work, "stall_mask.json"), "w") as f:
        json.dump(out, f, indent=1)


def cmd_freeze(a):
    wins, files = load_windows(a.windows, (4, 5, 6))
    if os.path.exists(os.path.join(ROOT, a.work, "frozen", "model.json")):
        raise SystemExit(f"{a.work} already has a frozen model")
    kt("ingest", "--work", a.work, *INGEST_ARGS, "--days", "2", "3", "4", "5", "6")
    mask(a.work, wins, files, (4, 5, 6))
    kt("power", "--work", a.work)
    kt("choose", "--work", a.work)
    kt("freeze", "--work", a.work)
    print("done: commit the masked model before `verdict` (see the docstring)", flush=True)


def cmd_verdict(a):
    if not os.path.exists(os.path.join(ROOT, REG, "stages", "verdict.json")):
        raise SystemExit("the registered verdict comes first: results/confirm/work/stages/verdict.json is missing")
    wins, files = load_windows(a.windows, MASK_DAYS)
    kt("ingest", "--work", a.work, *INGEST_ARGS, "--days", *[str(d) for d in range(2, 11)])
    mask(a.work, wins, files, MASK_DAYS)
    kt("verdict", "--work", a.work, "--days", *[str(d) for d in TEST_DAYS])


def summary(work):
    w = os.path.join(ROOT, work)
    m = json.load(open(os.path.join(w, "frozen", "model.json")))
    s = {"model_sha256": sha(os.path.join(w, "frozen", "model.json")), "fields": {}}
    for arm, fields in m["arms"].items():
        for fid, fm in fields.items():
            e = {"variant": fm.get("variant"), "h": {}, "ratio_go_line": {}}
            for pn, part in (fm.get("parts") or {}).items():
                e["ratio_go_line"][pn] = (part.get("ref") or {}).get("ratio_go_line")
                e["h"][pn] = {u: (v.get("model") or {}).get("h") for u, v in part["units"].items()}
            s["fields"][f"{arm}/{fid}"] = e
    vp = os.path.join(w, "stages", "verdict.json")
    if os.path.exists(vp):
        v = json.load(open(vp))
        s["verdict"] = {f"{arm}/{fid}": {"verdict": r.get("verdict"), "reasons": r.get("reasons")}
                        for arm, av in v["arms"].items() for fid, r in av["fields"].items()}
        s["resources"] = {arm: av.get("resources") for arm, av in v["arms"].items()}
    return s


def cmd_compare(a):
    reg, st = summary(REG), summary(a.work)
    out = {"label": "load-generator stalls, reported only", "registered": REG, "masked": a.work,
           "stall_mask": json.load(open(os.path.join(ROOT, a.work, "stall_mask.json"))), "fields": {}}
    for k in sorted(set(reg["fields"]) | set(st["fields"])):
        out["fields"][k] = {"registered": {**reg["fields"].get(k, {}), **(reg.get("verdict", {}).get(k) or {})},
                            "masked": {**st["fields"].get(k, {}), **(st.get("verdict", {}).get(k) or {})}}
    out["resources"] = {"registered": reg.get("resources"), "masked": st.get("resources")}
    out["model_sha256"] = {"registered": reg["model_sha256"], "masked": st["model_sha256"]}
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
    for k, v in out["fields"].items():
        print(f"{k:22s} registered {v['registered'].get('verdict')!s:12s} masked {v['masked'].get('verdict')!s:12s}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("freeze", cmd_freeze), ("verdict", cmd_verdict), ("compare", cmd_compare)):
        p = sp.add_parser(name)
        p.set_defaults(fn=fn)
        p.add_argument("--work", default="results/confirm/work-stall")
        if name != "compare":
            p.add_argument("--windows", nargs="+", required=True, help="stall_rule.py outputs")
        else:
            p.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    a.windows = [os.path.abspath(p) for p in getattr(a, "windows", [])]
    a.fn(a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
