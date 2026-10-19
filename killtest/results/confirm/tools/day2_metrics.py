"""DAY2.md: per-node metrics over a window (CPU busy/steal/iowait, PSI, run-queue wait, disk latency per I/O,
compactions, GC, thread-pool backlog, drops). Imported by the other day2_*.py scripts."""
import pickle, bisect
NODES = ["d01", "d02", "d03", "d04", "d05", "d06"]
def load(d):
    R = {n: pickle.load(open(f"{d}/{n}.pkl", "rb")) for n in NODES}
    return R, {n: [r["s"] for r in R[n]] for n in NODES}
def win(R, I, n, a, b):
    i, j = bisect.bisect_left(I[n], a), bisect.bisect_right(I[n], b)
    return R[n][i:j]
def first_last(w, key):
    xs = [r for r in w if key in r and r[key]]
    return (xs[0], xs[-1]) if len(xs) >= 2 else (None, None)
def metrics(w, a, b):
    m = {"n": len(w), "missing": int(round(b - a)) + 1 - len(w)}
    if len(w) < 2: return m
    r0, r1 = w[0], w[-1]; T = r1["t"] - r0["t"]
    c0, c1 = r0["cpu"], r1["cpu"]; d = [y - x for x, y in zip(c0, c1)]; tot = sum(d[:8]) or 1
    m["busy"] = (d[0] + d[1] + d[2] + d[5] + d[6]) / tot; m["iow"] = d[4] / tot; m["steal"] = d[7] / tot
    if r0["psi"] and r1["psi"]: m["psi_cpu"] = (r1["psi"][0] - r0["psi"][0]) / (T * 1e6)
    m["runq_max"] = max(r["run"] or 0 for r in w)
    for dev in ("vda", "dm-0"):
        x, y = r0["disk"][dev], r1["disk"][dev]; dd = [q - p for p, q in zip(x, y)]
        ios = dd[0] + dd[4]
        m[f"{dev}_ms"] = (dd[3] + dd[7]) / ios if ios else 0.0
        m[f"{dev}_iops"] = ios / T; m[f"{dev}_util"] = dd[9] / (T * 1000)
        m[f"{dev}_rMBs"] = dd[2] * 512 / T / 1e6; m[f"{dev}_wMBs"] = dd[6] * 512 / T / 1e6
    t0, t1 = first_last(w, "thr")
    if t0:
        TT = t1["t"] - t0["t"]
        a_, b_ = t0["thr"]["all"], t1["thr"]["all"]
        m["thr_wait"] = (b_[3] - a_[3]) / (TT * 1e9)          # mean Cassandra threads waiting for a CPU
        m["thr_run"] = (b_[2] - a_[2]) / (TT * 1e9)
        m["wait_share"] = m["thr_wait"] / ((m["thr_wait"] + m["thr_run"]) or 1)
        for c in ("compaction", "gc", "request"):
            if c in t0["thr"] and c in t1["thr"]:
                m[f"{c}_cpu"] = (t1["thr"][c][2] - t0["thr"][c][2]) / (TT * 1e9)
    J = [r for r in w if r.get("jmx")]
    if len(J) >= 2:
        j0, j1 = J[0]["jmx"], J[-1]["jmx"]; TJ = J[-1]["t"] - J[0]["t"]
        g = lambda k: [r["jmx"].get(k) for r in J if r["jmx"].get(k) is not None]
        dl = lambda k: (j1.get(k) - j0.get(k)) if j1.get(k) is not None and j0.get(k) is not None else None
        for k in ("cp_pending", "tbl_pending_compactions", "tbl_live_sstables", "tp_read_pending", "tp_mutation_pending"):
            v = g(k); m[k + "_max"] = max(v) if v else None; m[k + "_mean"] = sum(v) / len(v) if v else None
        m["cp_MBs"] = (dl("cp_bytes") or 0) / TJ / 1e6; m["cp_done"] = dl("cp_completed")
        for k in ("drop_mutation", "drop_read", "cr_read_timeouts", "cr_write_timeouts"): m[k] = dl(k)
        gm = [r["jmx"].get("gc_g1_young_generation_ms") for r in J]; gc = [r["jmx"].get("gc_g1_young_generation_count") for r in J]
        m["gc_ms_per_s"] = (gm[-1] - gm[0]) / TJ; m["gc_n"] = gc[-1] - gc[0]
        m["gc_avg_ms"] = (gm[-1] - gm[0]) / (gc[-1] - gc[0]) if gc[-1] - gc[0] else 0
        m["gc_max10s_ms"] = max(gm[i + 1] - gm[i] for i in range(len(gm) - 1))
        m["gc_old_n"] = (j1.get("gc_g1_old_generation_count") or 0) - (j0.get("gc_g1_old_generation_count") or 0)
        m["cr_read_ms"] = dl("cr_read_total_us") / dl("cr_read_count") / 1e3 if dl("cr_read_count") else None
        m["cr_write_ms"] = dl("cr_write_total_us") / dl("cr_write_count") / 1e3 if dl("cr_write_count") else None
        m["heap_max_MB"] = max(g("heap_used")) / 1e6
    D = [r for r in w if r.get("dsk")]
    if D:
        m["data_used"] = D[-1]["dsk"]["used_frac"]; m["data_GB"] = D[-1]["dsk"]["data_bytes"] / 1e9
        m["largest_GB"] = D[-1]["dsk"]["largest_sstable_bytes"] / 1e9
    m["dt_max"] = max(r["dt"] or 0 for r in w)
    return m
