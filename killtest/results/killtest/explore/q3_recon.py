"""EXPLORATORY (Q3 part 2, added check, not in the plan). Dedicated F7 under A: reconcile the bias-check cells of
d01 (up to 4.3 D0) with the plain residual means (< 0.6 D0). Prints the bias-cell point, the bin means of the
unwinsorised and winsorised residuals on days 5-7, and percentiles of the winsorised residuals per bin.
Run from killtest/:  .venv/bin/python results/killtest/explore/q3_recon.py
"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.getcwd()); sys.path.insert(0, "results/killtest/explore")
import q2_lib as L
import q3_alarms as Q
from ktlib import config as KC
from ktlib.analysis import checks as C
cfg = KC.load(None)
mA = json.load(open("results/killtest/explore/tables/q2_model_A_dedicated.json"))
L.STATE["train_override"] = [3, 4]
ad = C.ArmData(Q.W, cfg, "dedicated", days=[3, 4, 5, 6, 7])
v, ps, E, models = Q.build(cfg, ad, mA["F7"], "F7", [5, 6, 7])
Ew = ps.residuals(ps.point)
S, Cn = ps.cells(Ew, None, None)
print("bias-cell point d01 (raw):", np.round(S[0] / np.maximum(Cn[0], 1e-12), 3))
U = ps.units["d01"]
for name, EE in (("unwinsorised", E), ("winsorised", Ew)):
    for sel, m in (("usable", U.usable), ("te_seg>=0", U.usable & (U.te_seg >= 0))):
        mm = m & np.isfinite(EE["d01"]) & (U.bin >= 0)
        means = [EE["d01"][mm & (U.bin == b)].mean() if (mm & (U.bin == b)).any() else np.nan for b in range(11)]
        print(name, sel, int(mm.sum()), np.round(means, 3))
print("share of usable rows with te_seg>=0:", float((U.te_seg[U.usable] >= 0).mean()))
mmw = U.usable & (U.te_seg >= 0) & np.isfinite(Ew["d01"])
for b in (2, 3, 4, 5, 6):
    x = Ew["d01"][mmw & (U.bin == b)]
    print(b, len(x), np.round(np.percentile(x, [1, 25, 50, 75, 99]), 3))
# centring offsets and winsorisation bounds of F7, A vs frozen
for src, path, key in (("A", "results/killtest/explore/tables/q2_model_A_dedicated.json", None),
                       ("frozen", "results/killtest/work/frozen/model.json", "dedicated")):
    m = json.load(open(path))
    m = m["arms"][key] if key else m
    for u in ("d01", "d02", "d03"):
        c = list(m["F7"]["parts"].values())[0]["units"][u]["curve"]
        print(src, u, "off_x", np.round(c["off_x"], 3), "off_v", np.round(c["off_v"], 3))
        print("   win_lo", np.round(c["win_lo"], 2), "win_hi", np.round(c["win_hi"], 2))
