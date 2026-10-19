"""DAY2.md step 1: load collector records for a UTC window into per-node pickles (read-only on raw/).
usage (from results/confirm): python3 tools/day2_load.py raw <out dir> <t0 epoch> <t1 epoch>
DAY2.md used: <W>/day2 = 17 Oct 21:00-18 Oct 21:00, <W>/cal = 16 Oct 13:00-15:00, <W>/pre = 17 Oct 12:00-21:00."""
# load raw collector records for a window into per-node pickles (read-only on results/)
import sys, json, gzip, glob, os, pickle, datetime as dt
raw, out, t0, t1 = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
os.makedirs(out, exist_ok=True)
for node in sorted(os.listdir(raw)):
    recs = []
    for f in sorted(glob.glob(f"{raw}/{node}/{node}-*.jsonl.gz")):
        st = dt.datetime.strptime(os.path.basename(f)[4:19], "%Y%m%dT%H%M%S").replace(tzinfo=dt.timezone.utc).timestamp()
        if st < t0 - 3600 or st >= t1:
            continue
        with gzip.open(f, "rt") as fh:
            for l in fh:
                r = json.loads(l)
                if "hdr" in r or not (t0 - 60 <= r["s"] < t1 + 60):
                    continue
                k = {"s": r["s"], "t": r["t"], "dt": r.get("dt"), "cpu": r.get("cpu"), "run": r.get("run"),
                     "blk": r.get("blk"), "psi": (r.get("psi") or {}).get("cpu"),
                     "disk": {d: r["disk"].get(d) for d in ("vda", "dm-0", "loop0")} if r.get("disk") else None}
                for x in ("thr", "jmx", "dsk"):
                    if x in r: k[x] = r[x]
                if "plat" in r:
                    k["err"] = r["plat"].get("err"); k["model"] = r["plat"].get("model")
                recs.append(k)
    recs.sort(key=lambda k: k["s"])
    pickle.dump(recs, open(f"{out}/{node}.pkl", "wb"))
    print(node, len(recs))
