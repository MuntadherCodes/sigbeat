"""DAY2.md step 4: the tables of sections A-D from the outputs of day2_load/steps/cost.

usage (from results/confirm): python3 tools/day2_tables.py <W>     (needs <W>/day2, <W>/cal, <W>/pre,
                                                                      <W>/steps_day2.pkl, <W>/cost_day2.txt)
Top-tier merges (bytes_in > 7 GB) come from captures/compaction_history-d0x-20261019T060904.csv.
"""
import csv, datetime as dt, glob, os, pickle, statistics as st, sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from day2_metrics import NODES, load, metrics, win      # noqa: E402

W = sys.argv[1]
T0, T1 = 1792270800, 1792357200                          # day 2: 17 Oct 21:00 - 18 Oct 21:00 UTC
f = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%d %H:%M")
ts = lambda s: dt.datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp()
O = [o for o in pickle.load(open(f"{W}/steps_day2.pkl", "rb")) if o["achieved_ratio"] is not None]
cost = {}
for line in open(f"{W}/cost_day2.txt"):
    p = line.split()
    cost[int(p[0])] = (p[p.index("cpu_ms/op") + 1], p[-1].replace("KB", ""))

print("== A. guard steps, per node")
K = ["busy", "psi_cpu", "thr_wait", "wait_share", "steal", "iow", "vda_ms", "dm-0_ms", "cp_pending_max",
     "tbl_pending_compactions_max", "cp_MBs", "compaction_cpu", "gc_ms_per_s", "gc_max10s_ms", "gc_old_n",
     "tp_read_pending_max", "tp_mutation_pending_max", "drop_mutation", "drop_read", "cr_read_timeouts",
     "cr_write_timeouts", "tbl_live_sstables_max", "missing"]
G = [o for o in O if o["achieved_ratio"] < 0.98]
for o in G:
    print(f"-- seq {o['seq']} {o['seg']} {o['level_pct']}% ratio {o['achieved_ratio']:.3f}")
    print("node " + " ".join(f"{k[:7]:>7s}" for k in K))
    for n, m in o["nodes"].items():
        print(f"{n}  " + " ".join(f"{(m.get(k) if m.get(k) is not None else float('nan')):7.2f}" for k in K))
print("-- passing normal-mix steps: node median per step, mean [min-max] over steps")
for lv in sorted({o["level_pct"] for o in G}):
    P = [o for o in O if o["level_pct"] == lv and o["achieved_ratio"] >= 0.98 and o["mix"] == "normal"]
    for k in K:
        v = [st.median([m.get(k) or 0 for m in o["nodes"].values()]) for o in P]
        if v:
            print(f"   {lv:3.0f}% n={len(P):2d} {k:28s} {st.mean(v):9.3f} [{min(v):8.3f}-{max(v):8.3f}]")

big = {}
for fn in glob.glob("captures/compaction_history-d0*-20261019T060904.csv"):
    n = os.path.basename(fn).split("-")[1]
    rows = list(csv.reader(open(fn, newline="")))
    h = rows[0]
    big[n] = sorted(ts(r[h.index("compacted_at")]) for r in rows[1:]
                    if r[h.index("keyspace_name")] == "keyspace1" and int(r[h.index("bytes_in")]) > 7e9)
print("== top-tier merges on day 2:", {n: [f(t) for t in v if T0 <= t < T1] for n, v in sorted(big.items())})

print("== B. all 80-95% steps")
print("| Seq | Start | Segment | Level % | achieved/offered | p99 ms | Guard | Disk read KB/op | CPU ms/op | "
      "Min since last top merge (node median) | Min to next (node median) |")
for o in O:
    if o["level_pct"] < 80:
        continue
    since = [(o["start"] - max([t for t in big[n] if t <= o["start"]], default=float("nan"))) / 60 for n in sorted(big)]
    nxt = [(min([t for t in big[n] if t >= o["end"]], default=float("nan")) - o["end"]) / 60 for n in sorted(big)]
    sn = [x for x in since if x == x]
    nn = [x for x in nxt if x == x]
    c = cost.get(o["seq"], ("–", "–"))
    normal = o["mix"] == "normal"
    print(f"| {o['seq']} | {f(o['start'])} | {o['seg']}{'' if normal else ' (burst mix)'} | {o['level_pct']:.0f} | "
          f"{o['achieved_ratio']:.4f} | {o['p99_ms']:,.1f} | {'**yes**' if o['achieved_ratio'] < 0.98 else ''} | "
          f"{c[1]} | {c[0]} | {f'{st.median(sn):.0f}' if sn and normal else '–'} | "
          f"{f'{st.median(nn):.0f}' if nn and normal else '–'} |")

print("== C. hourly: sstables | cp pending | table pending | data used | data GB | largest GB | root used")
for name, t0, hrs in (("pre", 1792238400, 9), ("day2", T0, 24)):
    R, I = load(f"{W}/{name}")
    for h in range(hrs):
        a = t0 + 3600 * h
        ss, cp, tp, uf, gb, lg, ru = [], [], [], [], [], [], []
        for n in NODES:
            w = win(R, I, n, a, a + 3599)
            J = [r["jmx"] for r in w if r.get("jmx")]
            D = [r["dsk"] for r in w if r.get("dsk")]
            ss.append(max(j.get("tbl_live_sstables") or 0 for j in J))
            cp.append(max(j.get("cp_pending") or 0 for j in J))
            tp.append(max(j.get("tbl_pending_compactions") or 0 for j in J))
            uf.append(D[-1]["used_frac"]); gb.append(D[-1]["data_bytes"] / 1e9)
            lg.append(D[-1]["largest_sstable_bytes"] / 1e9); ru.append(D[-1]["root"]["used_frac"])
        print(f"{name} {f(a)} | {min(ss)}-{max(ss)} | {max(cp)} | {max(tp)} | {min(uf):.3f}-{max(uf):.3f} | "
              f"{min(gb):.2f}-{max(gb):.2f} | {min(lg):.2f}-{max(lg):.2f} | {min(ru):.3f}-{max(ru):.3f}")
Rc, Ic = load(f"{W}/cal")
a, b = ts("2026-10-16 13:58:05"), ts("2026-10-16 14:00:45")
busy = ops = rmb = 0
for n in NODES:
    J = [r for r in win(Rc, Ic, n, a, b) if r.get("jmx")]
    j0, j1 = J[0]["jmx"], J[-1]["jmx"]
    T = J[-1]["t"] - J[0]["t"]
    ops += (j1["cr_read_count"] - j0["cr_read_count"] + j1["cr_write_count"] - j0["cr_write_count"]) / T
    d = [y - x for x, y in zip(J[0]["cpu"], J[-1]["cpu"])]
    busy += 2 * (d[0] + d[1] + d[2] + d[5] + d[6]) / sum(d[:8])
    rmb += (J[-1]["disk"]["vda"][2] - J[0]["disk"]["vda"][2]) * 512 / T / 1e6
print(f"calibration 95% step: ops {ops:.0f} cores {busy:.2f} cpu_ms/op {1000 * busy / ops:.3f} KB/op {rmb / ops * 1000:.1f}")

print("== D. collector gaps")
R, I = load(f"{W}/day2")
for n in NODES:
    s = [x for x in I[n] if T0 <= x < T1]
    gaps = [(s[i], s[i + 1]) for i in range(len(s) - 1) if s[i + 1] - s[i] > 1]
    dts = [r["dt"] for r in R[n] if T0 <= r["s"] < T1 and r["dt"]]
    print(n, "records", len(s), "gaps", len(gaps), "missing s", sum(q - p - 1 for p, q in gaps),
          "dt>1s", sum(x > 1 for x in dts), "max dt", max(dts))
    if n == "d01":
        print("   gap start s mod 10:", Counter(p % 10 for p, q in gaps).most_common(3))
        per = Counter()
        for p, q in gaps:
            o = next((o for o in O if o["start"] <= p < o["end"]), None)
            per[o["seq"] if o else None] += q - p - 1
        print("   missing s per step:", dict(sorted(per.items(), key=lambda kv: (kv[0] is None, kv[0] or 0))))
