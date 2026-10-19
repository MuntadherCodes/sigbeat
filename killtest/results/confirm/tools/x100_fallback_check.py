"""Does the registered x100 fallback work end to end? (author's condition for option b, 19 Oct 2026)

Uses the frozen code unchanged, the day-2/day-3 burn-in raw files read-only, and a scratch copy of config/confirm.yaml
whose day roles are moved so that day 2 plays the final training day and day 3 (up to --day3-end) the test day.
The capacity file is a copy of capacity-dedicated.json without its x100 block, so ingest must take its fallback
(ktlib/analysis/ingest.py:411-415: the 95% blocks of the final training days, median x_req / 0.95).

Checks:
  1. ingest of the training day derives each node's x100 from its 95% blocks (recomputed independently here);
  2. ingest of training + test days gives the same x100 (test days do not use their own);
     control: ingest of the test day alone gives different values (why every real ingest includes the training days);
  3. the freeze check (stages.check_frozen) raises no x100 issue against the training-derived values;
     control: it does raise one against the test-only ingest;
  4. gate._x100 reads the same values from a copy of ingest.json, as c0 gets it for the fault day (README:187);
  5. with the real day roles (days 2-3 burn-in), days 2-3 still ingest.

usage: .venv/bin/python results/confirm/tools/x100_fallback_check.py --scratch <dir> [--day3-end "2026-10-19 06:00"]
"""
import argparse, copy, datetime as dt, json, os, shutil, sys

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)
from ktlib import config as KC                                          # noqa: E402
from ktlib.analysis import gate, stages                                 # noqa: E402
from ktlib.analysis.ingest import ingest, load_intervals                # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--scratch", required=True)
ap.add_argument("--day3-end", default="2026-10-19 06:00")
a = ap.parse_args()
C = os.path.join(ROOT, "results", "confirm")
S = a.scratch
os.makedirs(S, exist_ok=True)
t_end = dt.datetime.strptime(a.day3_end, "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()

# runner logs: day-2 steps and day-3 steps that ended before the last closed raw hour
run_dir = os.path.join(S, "runner")
os.makedirs(run_dir, exist_ok=True)
with open(os.path.join(C, "runner", "dedicated", "steps.jsonl")) as f, open(os.path.join(run_dir, "steps.jsonl"), "w") as g:
    for line in f:
        s = json.loads(line)
        if s["day"] in (1, 2) or (s["day"] == 3 and s["end"] <= t_end):
            g.write(line)
shutil.copy(os.path.join(C, "runner", "dedicated", "repairs.jsonl"), run_dir)

cap = json.load(open(os.path.join(C, "capacity-dedicated.json")))
cap.pop("x100")
caps = {"dedicated": cap}
hosts = json.load(open(os.path.join(C, "hosts.json")))
raw = os.path.join(C, "raw")

real_cfg_path = os.path.join(ROOT, "config", "confirm.yaml")
y = yaml.safe_load(open(real_cfg_path))
y2 = copy.deepcopy(y)
y2["days"] = {"burn_in": [], "curve": [2], "reference": 1, "final_training": [2], "first_test": 3, "test": [3],
              "fault": 4}
scfg_path = os.path.join(S, "confirm-roles-shifted.yaml")
yaml.safe_dump(y2, open(scfg_path, "w"), sort_keys=False)
cfg = KC.load(scfg_path)
nodes = cfg["arms"]["dedicated"]["nodes"]
out, ok_all = {}, True


def x100_of(work):
    return {n: v["x100"] for n, v in json.load(open(os.path.join(work, "ingest.json"))).items()}


def same(p, q):
    return all(abs(p[n] / q[n] - 1) < 1e-9 for n in nodes)


# 1. training day only
W = os.path.join(S, "work")
ingest(raw, run_dir, hosts, caps, cfg, W, [2])
xa = x100_of(W)
indep = {}
for n in nodes:
    iv = load_intervals(W, n)
    ref = iv[(iv["seg"] == "block") & (iv["level_pct"] == 95) & iv["ok"].astype(bool) & (iv["day"] == 2)]
    indep[n] = float(ref["x_req"].median() / 0.95)
c1 = same(xa, indep)
out["1_training_ingest"] = {"x100": xa, "independent": indep, "pass": c1}

# 2. training + test days, and the control
ingest(raw, run_dir, hosts, caps, cfg, W, [2, 3])
xb = x100_of(W)
W2 = os.path.join(S, "work-testonly")
ingest(raw, run_dir, hosts, caps, cfg, W2, [3])
xc = x100_of(W2)
c2 = same(xa, xb) and not same(xa, xc)
out["2_training_plus_test"] = {"x100": xb, "control_test_only": xc, "pass": c2}

# 3. the freeze check, on the values stage_freeze stores (stages.py:521)
code = stages.code_hash()
model = {"meta": {"code_sha256": code["code_sha256"], "config_sha256": stages.config_hash(cfg), "x100": xa}}
iss = stages.check_frozen(model, cfg, allow_deviation="x100 fallback check (scratch)", work=W)
iss_c = stages.check_frozen(model, cfg, allow_deviation="x100 fallback check (scratch)", work=W2)
c3 = not any("x100" in i for i in iss) and any("x100" in i for i in iss_c)
out["3_freeze_check"] = {"issues": iss, "control_issues": iss_c, "pass": c3,
                         "note": "issues about frozen/model.json's hash or commit are expected: no model was frozen"}

# 4. the gate, from a copy of ingest.json as rsync'ed to c0 for the fault day
G = os.path.join(S, "c0-work")
os.makedirs(G, exist_ok=True)
shutil.copy(os.path.join(W, "ingest.json"), G)
xg = {n: gate._x100(G, n) for n in nodes}
c4 = same(xa, xg)
out["4_gate"] = {"x100": xg, "pass": c4}

# 5. real day roles: days 2-3 are burn-in and still ingest
rcfg = KC.load(real_cfg_path)
W3 = os.path.join(S, "work-burnin")
s5 = ingest(raw, run_dir, hosts, caps, rcfg, W3, [2, 3])
c5 = all(sorted(v["days"]) == [2, 3] and v["intervals"] > 0 for v in s5.values()) and len(s5) == len(nodes)
out["5_burnin_ingest"] = {"summary": s5, "pass": c5}

out["ALL_PASS"] = bool(c1 and c2 and c3 and c4 and c5)
json.dump(out, open(os.path.join(S, "x100_fallback_check.json"), "w"), indent=2, default=str)
for k, v in out.items():
    print(k, v if k == "ALL_PASS" else {kk: vv for kk, vv in v.items() if kk in ("pass", "x100", "control_test_only", "issues", "control_issues")})
