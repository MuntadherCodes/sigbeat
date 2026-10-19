"""DAY2.md step 3: cluster CPU ms and vda KB read per client op, per step.
usage (from results/confirm): python3 tools/day2_cost.py <W>/steps_day2.pkl <W>/day2 > <W>/cost_day2.txt"""
import os, sys, pickle, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from day2_metrics import *
O = [o for o in pickle.load(open(sys.argv[1], "rb"))]
R, I = load(sys.argv[2])
f = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%d %H:%M")
def cl(a, b):
    busy = ops = sysf = rmb = 0
    for n in NODES:
        w = win(R, I, n, a, b)
        J = [r for r in w if r.get("jmx")]
        if len(J) < 2: return None
        j0, j1 = J[0]["jmx"], J[-1]["jmx"]; T = J[-1]["t"] - J[0]["t"]
        ops += (j1["cr_read_count"] - j0["cr_read_count"] + j1["cr_write_count"] - j0["cr_write_count"]) / T
        d = [y - x for x, y in zip(J[0]["cpu"], J[-1]["cpu"])]; tot = sum(d[:8])
        busy += 2 * (d[0] + d[1] + d[2] + d[5] + d[6]) / tot; sysf += 2 * (d[2] + d[6]) / tot
        rmb += (J[-1]["disk"]["vda"][2] - J[0]["disk"]["vda"][2]) * 512 / T / 1e6
    return ops, busy, sysf, rmb
for o in O:
    if o.get("achieved_ratio") is None or o["mix"] != "normal": continue
    r = cl(o["start"] + 60, o["end"])
    if not r: continue
    ops, busy, sysf, rmb = r
    print(f"{o['seq']:3d} {f(o['start'])} {o['seg'][:6]:6s} {o['level_pct']:4.0f} off {o['offered_rate']:7.0f} ratio {o['achieved_ratio']:.3f} p99 {o['p99_ms']:8.0f} | ops {ops:7.0f} cores {busy:5.2f}/12 sys {sysf:4.2f} cpu_ms/op {1000*busy/ops:5.3f} vdaR {rmb:6.0f}MB/s MB/op {rmb/ops*1000:5.1f}KB")
