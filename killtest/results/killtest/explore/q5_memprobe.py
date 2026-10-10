"""Memory probe for q5_candidates (measurement only; writes nothing under results/).
Run from killtest/:  .venv/bin/python <this> <arm> <cid> [<cid> ...]
Wraps cusum._count_table_cached with an identical lru_cache that also records each table's size, then runs the
same steps as q5_candidates.main for each candidate (freeze_like -> judge -> fault_shifts) without writing."""
import os, resource, sys, time
sys.path.insert(0, os.getcwd())
sys.path.insert(0, "results/killtest/explore")
from functools import lru_cache
import q5_candidates as Q
from ktlib.analysis import cusum as K
from ktlib import config as KC

SIZES = {}


@lru_cache(maxsize=4096)
def wrapped(mu0, size, ratio):
    t = K._count_table(mu0, size, ratio)
    SIZES[(mu0, size, ratio)] = t.nbytes
    return t


K._count_table_cached = wrapped


def report(tag, t0):
    ci = wrapped.cache_info()
    live = sum(SIZES.values())          # lru never evicted below 4096 entries in practice; checked via currsize
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6
    with open("/proc/self/status") as f:
        cur = [l.split()[1] for l in f if l.startswith("VmRSS")][0]
    print(f"{tag}: t={time.time()-t0:.0f}s peakRSS={rss:.2f} GB curRSS={int(cur)/1e6:.2f} GB "
          f"cache entries={ci.currsize} (misses {ci.misses}, hits {ci.hits}) tables={live/1e9:.2f} GB "
          f"largest={max(SIZES.values(), default=0)/1e6:.0f} MB distinct ratios={len({k[2] for k in SIZES})}",
          flush=True)


arm, cids = sys.argv[1], sys.argv[2:]
cfg = KC.load(None)
d0 = Q.ST.delta0(cfg)
choice = {"arms": {arm: {c: {"variant": "primary", "knee": None} for c in Q.CANDS}}}
t0 = time.time()
report("start", t0)
for cid in cids:
    Q.ST.CUSUM_FIELDS = [cid]
    am = Q.L.freeze_like(Q.W, cfg, arm, choice, [3, 4], 3, 4, [3, 4]); report(f"{cid} built", t0)
    out = Q.L.judge(Q.W, cfg, arm, am, [3, 4, 5, 6, 7], [3, 4], [5, 6, 7], fields=[cid]); report(f"{cid} judged", t0)
    r = Q.fault_shifts(cfg, arm, am, d0); report(f"{cid} day8", t0)
    v = out["fields"].get(cid, {})
    print(f"{cid} verdict {v.get('verdict')} (probe only, not recorded)", flush=True)
