"""EXPLORE-07..09 inventory (read-only): intervals per load bin on days 4-10, contiguous low-load stretches on the
test days, memory counters present, fault-day coverage. Prints only; reads results/confirm/work/intervals."""
import sys, numpy as np, pandas as pd
W = "results/confirm/work/intervals"
PCT = [5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95]
COLS = ["node", "g", "day", "seq", "level_pct", "load_pct", "bin", "usable", "fa_set", "ok", "idle", "mix",
        "phase", "req", "local_reads", "d_psi_mem_some", "d_psi_mem_full", "d_vm_workingset_refault_file",
        "d_vm_workingset_refault_anon", "d_cg_ws_ref_file", "d_cg_mem_some_us", "d_vm_pgmajfault"]
fr = []
for n in range(1, 7):
    d = pd.read_csv(f"{W}/d0{n}.csv.gz", usecols=COLS, low_memory=False)
    fr.append(d)
D = pd.concat(fr, ignore_index=True)
for c in ("usable", "fa_set", "ok"):
    D[c] = D[c].astype(str).str.lower().eq("true")
print("days present per node:", D.groupby("node")["day"].agg(lambda s: sorted(set(s.dropna().astype(int)))).to_dict())
T = D[D["day"].isin([7, 8, 9, 10])]
print("\n== test days 7-10: usable intervals per node and load bin (bin centre %) ==")
tab = T[T["usable"]].pivot_table(index="node", columns="bin", values="g", aggfunc="count", fill_value=0)
tab.columns = [f"{PCT[int(b)]}%" if b >= 0 else "none" for b in tab.columns]
print(tab.to_string())
for mb, lab in ((5, "bins <= 50% (load < ~54.8%)"), (2, "bins <= 20% (load < ~24.5%)")):
    sub = T[T["usable"]]
    print(f"\n{lab}: usable share per node:",
          (sub.groupby("node")["bin"].apply(lambda b: round(float((b <= mb).mean()), 3))).to_dict())
    print(f"strict load_pct < {PCT[mb]}: usable share per node:",
          (sub.groupby("node")["load_pct"].apply(lambda x: round(float((x < PCT[mb]).mean()), 3))).to_dict())
print("\n== step levels (level_pct) on days 7-10: steps and intervals ==")
st = T.drop_duplicates(["day", "seq"])[["day", "seq", "level_pct", "mix", "idle", "phase"]]
print(st.groupby("level_pct", dropna=False).size().to_string())
# contiguous stretches on the 10-s grid in which every interval is fa_set and bin <= mb (restrict-after reading)
print("\n== contiguous low-load stretches on days 7-10 (fa_set rows, consecutive g) ==")
for mb in (5, 2):
    for n, g in T[T["fa_set"]].sort_values("g").groupby("node"):
        low = (g["bin"].to_numpy() <= mb) & (g["bin"].to_numpy() >= 0)
        gg = g["g"].to_numpy()
        runs, start = [], None
        for i in range(len(gg)):
            if low[i] and start is None:
                start = i
            if start is not None and (not low[i] or i == len(gg) - 1 or gg[i + 1] != gg[i] + 1):
                end = i if low[i] else i - 1
                runs.append(end - start + 1); start = None
        runs = np.asarray(runs)
        on = int(np.clip(runs - 120 + 1, 0, None).sum()) if len(runs) else 0
        print(f"max_bin {mb} {n}: stretches {len(runs)}, >=120 long {int((runs >= 120).sum())}, longest {runs.max() if len(runs) else 0},"
              f" onset positions with 120 contiguous after {on}")
print("\n== memory counters, days 4-10: share of finite, share > 0 ==")
M = D[D["day"].between(4, 10)]
for c in ["d_psi_mem_some", "d_psi_mem_full", "d_vm_workingset_refault_file", "d_vm_workingset_refault_anon",
          "d_cg_ws_ref_file", "d_cg_mem_some_us", "d_vm_pgmajfault"]:
    v = pd.to_numeric(M[c], errors="coerce")
    print(f"{c:32s} finite {np.isfinite(v).mean():.4f}  >0 {(v > 0).mean():.4f}  median {np.nanmedian(v):.4g}  p99 {np.nanquantile(v, .99):.4g}")
F11 = D[D["day"] == 11]
print("\nday 11 rows per node:", F11.groupby("node").size().to_dict())
