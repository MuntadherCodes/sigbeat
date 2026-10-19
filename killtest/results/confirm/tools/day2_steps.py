"""DAY2.md step 2: metrics per day-2 step and node (window from step start + 60 s).
usage (from results/confirm): python3 tools/day2_steps.py <W>   -> <W>/steps_day2.pkl"""
import os, sys, json, datetime as dt, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from day2_metrics import *
R, I = load(f"{sys.argv[1]}/day2")
S = [json.loads(l) for l in open("runner/dedicated/steps.jsonl")]
S = [s for s in S if s["day"] == 2]
out = []
for s in S:
    a, b = s["start"] + 60, s["end"]          # skip the transient first minute (PREREG's transient flag)
    row = {k: s.get(k) for k in ("seq", "seg", "level_pct", "mix", "hotspot_node", "achieved_ratio", "p99_ms", "loadgen_cpu", "offered_rate", "start", "end")}
    row["nodes"] = {n: metrics(win(R, I, n, a, b), a, b) for n in NODES}
    row["nodes_full"] = {n: {"missing": metrics(win(R, I, n, s["start"], b), s["start"], b)["missing"]} for n in NODES}
    out.append(row)
pickle.dump(out, open(f"{sys.argv[1]}/steps_day2.pkl", "wb")); print(len(out))
