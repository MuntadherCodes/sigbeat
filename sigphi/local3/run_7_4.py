#!/usr/bin/env python3
"""SPEC.md 7.4: the local three-node Cassandra test, driven end to end. Phases (each writes its section of the report):

  calib   healthy run of the cluster with the adapter and no model (Φ_stop only), a light stress load, then the flat
          model (tools.FlatModel) from the three traces -> $BASE/model.json, config.json
  p1      checks 1-2: X1 in gossip (3 values, 48 chars ending ==, changing every 10 s), sig arrivals within 3 s on every
          node; work at every boundary; req equal to the table's own counters; one dropped work -> req absent, no evidence
  p2      check 3: shadow mode UP/DOWN lines against a stock run under the same STOP/CONT script; Φ_stop transitions
          within a gossip round of Cassandra's
  p3      check 4: convict mode: STOP -> Φ_stop S and DOWN within the stock time, CONT -> UP; a capacity fault (req scaled
          by the stub, then the stop/continue CPU throttle) -> Φ_slow S, no DOWN, status UN; the hook's lateness under
          the throttle over --throttle-s seconds
  p4      check 5: agent stop/start -> φ_stale rises on the peers, no other transition; reconnect within 2 s
  p5      check 6: rebase.enabled with t_rebase_s = 60 (n_min 5, n_bin 5 for the test): a sustained shift is adopted once
  p6      SPEC 7.6: replay-trace of the p1 run equals the live events line for line; the learning setting replays too

    python3 run_7_4.py --phases calib,p1,p2,p3,p4,p5,p6 [--calib-s 600] [--throttle-s 1800] [--out DIR]
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import gzip
import json
import os
import re
import signal
import statistics
import subprocess
import sys
import time
import urllib.request

L3 = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(L3))
BASE = os.environ.get("BASE", "/home/kt/cassandra-local")
DIST = os.environ.get("DIST", f"{BASE}/dist/apache-cassandra-4.1.9")
JAR = f"{REPO}/sigphi/cassandra/target/sigphi-cassandra-0.1.0-all.jar"
CORE_JAR = f"{REPO}/sigphi/core/target/sigphi-core-0.1.0.jar"
NODES = {"c1": 1, "c2": 2, "c3": 3}
OUT = os.environ.get("OUT", f"{REPO}/sigphi/tests/out/local3")
BASELINES = "timeout,phi-cassandra,phi-normal,phi-oob,iaso"
os.makedirs(OUT, exist_ok=True)
LOGF = open(os.path.join(OUT, "driver.log"), "a")
R: dict = {}
STATE = os.path.join(OUT, "state.json")


def ip(i): return f"127.0.0.{i}"
def jmx(i): return 7199 + 100 * (i - 1)
def ndir(i): return f"{BASE}/node{i}"
def now_ms(): return int(time.time() * 1000)
def utc(ms): return dt.datetime.fromtimestamp(ms / 1000.0, dt.UTC).strftime("%H:%M:%S.%f")[:-3]


def log(msg):
    line = f"{dt.datetime.now(dt.UTC).strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    LOGF.write(line + "\n"); LOGF.flush()


def sh(cmd, timeout=600, env=None, check=False):
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, timeout=timeout, env=e)
    if check and r.returncode != 0:
        raise RuntimeError(f"{cmd}: rc {r.returncode}\n{r.stdout}\n{r.stderr}")
    return r


def http(url, timeout=3):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as f:
            return json.loads(f.read().decode())
    except Exception:
        return None


def nodetool(i, args, timeout=60):
    return sh(f"{DIST}/bin/nodetool -h 127.0.0.1 -p {jmx(i)} {args}", timeout=timeout)


def pid_of(i):
    r = sh(f"pgrep -f 'java.*node{i}/conf' | head -1")
    return int(r.stdout.strip()) if r.stdout.strip() else None


def wait_until(pred, timeout_s, step=1.0, what=""):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        v = pred()
        if v:
            return v
        time.sleep(step)
    log(f"timeout waiting for {what}")
    return None


def save():
    json.dump(R, open(os.path.join(OUT, "results.json"), "w"), indent=1, default=str)


def state(**kw):
    s = json.load(open(STATE)) if os.path.exists(STATE) else {}
    s.update(kw)
    json.dump(s, open(STATE, "w"))
    return s


def read_jsonl(paths):
    for p in sorted(paths):
        op = gzip.open if ".gz" in p else open
        try:
            with op(p, "rt") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            yield json.loads(line)
                        except ValueError:
                            continue
        except (EOFError, OSError):
            continue          # a .part still being written


def adapter_files(i, run, kind):
    return glob.glob(f"{ndir(i)}/sigphi/{run}/{kind}-*.jsonl.gz*") + glob.glob(f"{ndir(i)}/sigphi/{run}/{kind}.jsonl")


def agent_records(i, t0_ms, t1_ms):
    out = []
    for rec in read_jsonl(glob.glob(f"{ndir(i)}/agent-raw/*.jsonl*")):
        t = rec.get("t")
        if isinstance(t, (int, float)) and t0_ms / 1000 <= t <= t1_ms / 1000:
            out.append(rec)
    return out


def system_log_updown(i, target_ip, t0_ms, t1_ms):
    """(t_ms, DOWN|UP) lines of node i's system.log about target_ip between t0 and t1 (log times are local; the box runs UTC)."""
    out = []
    pat = re.compile(r"^\w+\s+\[[^\]]*\]\s+(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3}).*?/" + re.escape(target_ip) + r":7000 is now (DOWN|UP)")
    for p in sorted(glob.glob(f"{ndir(i)}/logs/system.log*")):
        try:
            for line in open(p, errors="replace"):
                m = pat.search(line)
                if m:
                    t = dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S,%f").replace(tzinfo=dt.UTC).timestamp() * 1000
                    if t0_ms <= t <= t1_ms:
                        out.append((int(t), m.group(2)))
        except OSError:
            pass
    return sorted(out)


def collapse(seq):
    """Consecutive identical states of a (t, state) sequence collapsed to the first of each run. Cassandra 4.1.9 logs
    `Gossiper.java:1412 ... is now UP` once per ECHO response, and a node resumed after a 40-s pause answers about twenty
    queued ECHO_REQs at once (the first full run: 17-26 UP lines within 50 ms on both arms, a count that varies), so the
    raw line count is not a property of the detector; the state sequence and the time of each change are."""
    out = []
    for t, st_ in seq:
        if not out or out[-1][1] != st_:
            out.append((t, st_))
    return out


def transitions(i, run, target, which, t0_ms, t1_ms):
    out = []
    for e in read_jsonl(adapter_files(i, run, "events")):
        if e.get("kind") == "transition" and e.get("target") == target and (which is None or e.get("which") == which) and t0_ms <= e.get("t", 0) <= t1_ms:
            out.append(e)
    return out


def cluster(cmd, timeout=900):
    r = sh(f"{L3}/cluster.sh {cmd}", timeout=timeout)
    log(f"cluster {cmd}: rc {r.returncode} {r.stdout.strip()[-300:]} {r.stderr.strip()[-200:]}")
    return r


def restart(mode, run, extra="", load=True):
    """Stop, reconfigure and start the cluster. The stress client is stopped first and started again afterwards: its
    driver loses every host at the restart and backs off into "no host was tried" for good (the first dry run)."""
    log(f"restart: mode {mode} run {run} {extra}")
    sh(f"{L3}/stress.sh stop")
    cluster("stop")
    # a fresh output directory per run: the dry runs had reused node<i>/sigphi/p1 and their hour-11 files were read as part
    # of the full run's live events and trace (the first p6); an existing directory is moved aside, never deleted
    stamp = dt.datetime.now(dt.UTC).strftime("%H%M%S")
    for i in NODES.values():
        d = f"{ndir(i)}/sigphi/{run}"
        if os.path.isdir(d) and os.listdir(d):
            os.rename(d, f"{d}.prev-{stamp}")
            log(f"c{i}: moved an earlier {run} output directory to {run}.prev-{stamp}")
    sh(f"RUN={run} {L3}/setup.sh {mode} {extra}", check=True)
    r = cluster("start")
    if r.returncode != 0:
        raise RuntimeError("cluster did not start")
    if load:
        ensure_stress()
        if not wait_until(lambda: table_counts(3)[1] > 0, 120, 5, "stress writes reaching c3"):
            log(f"stress not writing: {sh('tail -n 3 ' + BASE + '/stress.out').stdout[-300:]}")
    if mode != "stock":
        ok = wait_until(lambda: all((http(f"http://{ip(i)}:9115/health") or {}).get("ok") for i in NODES.values()), 120, 2, "adapters healthy")
        if not ok:
            for i in NODES.values():
                log(f"c{i} health: {http(f'http://{ip(i)}:9115/health')}")
    wait_until(lambda: nodetool(1, "status").stdout.count("\nUN ") == 3, 120, 3, "3 UN")
    state(mode=mode, run=run, restarted_ms=now_ms())
    time.sleep(5)


def ensure_agents():
    sh(f"{L3}/agents.sh start")
    wait_until(lambda: all((http(f"http://{ip(i)}:9114/health") or {}).get("ok") is not None for i in NODES.values()), 20, 1, "agents")


def ensure_stress():
    if "cassandra-stress" not in sh("pgrep -af '[c]assandra-stress'").stdout:
        sh(f"{L3}/stress.sh start 8h 300/s")
        log("stress started")


def table_counts(i):
    """(local read count, local write count, now_ms) of keyspace1.standard1 on node i from nodetool tablestats."""
    r = nodetool(i, "tablestats keyspace1.standard1")
    rd = re.search(r"Local read count:\s*(\d+)", r.stdout); wr = re.search(r"Local write count:\s*(\d+)", r.stdout)
    return (int(rd.group(1)) if rd else -1, int(wr.group(1)) if wr else -1, now_ms())


# ============================================================================ phases
def calib(a):
    log("== calib")
    ensure_agents()
    for f in (f"{BASE}/model.json", f"{BASE}/config.json"):
        if os.path.exists(f):
            os.rename(f, f + f".bak-{int(time.time())}")
    restart("shadow", "calib")
    st = http(f"http://{ip(1)}:9115/status") or {}
    R["calib"] = {"model_missing_at_start": st.get("model_missing"), "started": now_ms()}
    ensure_stress()
    t0 = time.time()
    while time.time() - t0 < a.calib_s:
        time.sleep(min(60, max(1, a.calib_s - (time.time() - t0))))
        h = [(http(f"http://{ip(i)}:9115/health") or {}).get("ok") for i in NODES.values()]
        log(f"calib {int(time.time() - t0)} s: adapters ok {h}")
    cluster("stop")
    tr = ",".join(f"c{i}={ndir(i)}/sigphi/calib" for i in NODES.values())
    r = sh(f"java -cp {JAR} io.sigphi.cassandra.tools.FlatModel --trace {tr} --out {BASE}/model.json --config {BASE}/config.json --k 8 --stale-k 3 --iface lo --min-req 50", timeout=300)
    log(f"flat model: rc {r.returncode}\n{r.stderr.strip()}")
    R["calib"].update({"flat_model_rc": r.returncode, "flat_model_report": r.stderr.strip().splitlines(), "ended": now_ms(), "seconds": a.calib_s})
    if r.returncode != 0:
        raise RuntimeError("flat model failed")
    m = json.load(open(f"{BASE}/model.json"))
    R["calib"]["x100"] = m["meta"].get("x100"); R["calib"]["stale"] = m["meta"].get("stale")
    save()


def p1(a):
    log("== p1 (checks 1-2)")
    ensure_agents(); ensure_stress()
    restart("shadow", "p1")
    time.sleep(70)
    res = {"started": now_ms()}
    # check 1: X1 in gossip
    samples = []
    for k in range(4):
        r = nodetool(1, "gossipinfo")
        vals = {}
        cur = None
        for line in r.stdout.splitlines():
            if line.startswith("/"):
                cur = line.strip()
            elif "X1:" in line and cur:
                vals[cur] = line.split(":", 2)[2].strip()
        samples.append({"t": now_ms(), "x1": vals})
        if k < 3:
            time.sleep(10.5)
    eps = sorted(set().union(*[s["x1"].keys() for s in samples]))
    changes = {ep: len(set(s["x1"].get(ep) for s in samples if ep in s["x1"])) for ep in eps}
    lens = {ep: sorted(set((len(s["x1"][ep]), s["x1"][ep].endswith("==")) for s in samples if ep in s["x1"])) for ep in eps}
    res["x1"] = {"count": len(eps), "endpoints": eps, "distinct_values_in_4_samples_10s_apart": changes, "length_and_padding": {e: str(v) for e, v in lens.items()},
                 "pass": len(eps) == 3 and all(v >= 3 for v in changes.values()) and all(l == [(48, True)] for l in lens.values())}
    # sig arrivals within 3 s of the boundary on every node, both peers
    arr = {}
    t_lo = res["started"] - 70_000
    for i in NODES.values():
        for e in read_jsonl(adapter_files(i, "p1", "trace")):
            if e.get("k") == "sig" and e.get("target") != f"c{i}" and "B" in e and e.get("t", 0) >= t_lo:
                arr.setdefault(f"c{i}<-{e['target']}", []).append(e["t"] - e["B"] * 1000)
    res["sig_arrival_ms"] = {k: {"n": len(v), "median": statistics.median(v), "p99": sorted(v)[int(0.99 * (len(v) - 1))], "max": max(v), "within_3s": sum(1 for x in v if x <= 3000) / len(v)} for k, v in arr.items() if v}
    res["sig_arrival_pass"] = len(arr) == 6 and all(x["within_3s"] >= 0.95 for x in res["sig_arrival_ms"].values())
    # check 2: work at every boundary (c3's trace), req equals the table's counters, one dropped work
    works = [e for e in read_jsonl(adapter_files(3, "p1", "trace")) if e.get("k") == "work" and e.get("t", 0) >= t_lo]
    if works:
        s0, s1 = works[0]["s"], works[-1]["s"]
        res["work"] = {"lines": len(works), "boundaries": int((s1 - s0) / 10) + 1, "late_ms_median": statistics.median(w["late_ms"] for w in works), "late_ms_max": max(w["late_ms"] for w in works)}
        res["work"]["pass"] = res["work"]["lines"] == res["work"]["boundaries"]
    # req against nodetool tablestats read just before and just after a boundary
    tablestats = lambda: table_counts(3)
    before = tablestats()
    s_next = (before[2] // 1000 // 10 + 1) * 10
    time.sleep(max(0, s_next + 1.5 - time.time()))
    after = tablestats()
    time.sleep(3)
    recs = [r for r in (http(f"http://{ip(3)}:9114/recent?seconds=60") or []) if isinstance(r, dict) and r.get("s") == s_next and r.get("jmx")]
    rec = recs[-1] if recs else None
    agent_rd = rec["jmx"].get("tbl_read_count") if rec else None; agent_wr = rec["jmx"].get("tbl_write_count") if rec else None
    # the agent's counters must lie between the two nodetool reads, and the writes must have moved (a stalled load passes nothing)
    ok_req = rec is not None and before[1] >= 0 and after[1] > before[1] and before[0] <= agent_rd <= after[0] and before[1] <= agent_wr <= after[1]
    res["req_vs_tablestats"] = {"boundary_s": s_next, "tablestats_before": before[:2], "agent_jmx": [agent_rd, agent_wr], "tablestats_after": after[:2], "pass": bool(ok_req)}
    # the adapter's own work line for that boundary carries the same counters the agent stored
    wl = [w for w in read_jsonl(adapter_files(3, "p1", "trace")) if w.get("k") == "work" and w.get("s") == s_next]
    if wl and rec:
        c = wl[-1]["counters"]
        res["req_vs_tablestats"]["adapter_work_equals_agent_jmx"] = all(c.get(k) == rec["jmx"].get(k) for k in ("tbl_read_count", "tbl_write_count", "cr_read_count", "cr_write_count"))
    # one dropped work on c3
    st_before = (http(f"http://{ip(3)}:9114/status") or {}).get("agent", {})
    http(f"http://{ip(3)}:9115/control/work/skip")
    s_skip = (now_ms() // 1000 // 10 + 1) * 10
    time.sleep(max(0, s_skip + 6 - time.time()))
    st = http(f"http://{ip(3)}:9114/status") or {}
    last = st.get("agent", {}).get("last_sig") or {}
    skipped = {"boundary_s": s_skip, "agent_last_sig_s": last.get("s"), "req_absent": last.get("req_absent"), "req_field": (last.get("fields") or {}).get("req"),
               "hook": last.get("hook"), "hook_absent_before_after": [st_before.get("hook", {}).get("absent"), st.get("agent", {}).get("hook", {}).get("absent")]}
    time.sleep(15)
    g_skip = s_skip // 10 - 1
    recs_c1 = [e for e in read_jsonl(adapter_files(1, "p1", "events")) if e.get("kind") == "interval" and e.get("target") == "c3" and e.get("g") == g_skip]
    skipped["c1_interval_records_for_c3_at_g"] = {r["field"]: {"valid": r.get("valid"), "ell": r.get("ell"), "n": r.get("n"), "y": r.get("y")} for r in recs_c1}
    skipped["c1_transitions_for_c3_around"] = len(transitions(1, "p1", "c3", None, s_skip * 1000 - 5000, s_skip * 1000 + 25000))
    req_fields = {f: v for f, v in skipped["c1_interval_records_for_c3_at_g"].items() if f in ("F2", "F3", "F5")}
    # SPEC 1.2: without req the interval has no bin, so no field of c3 (LINK/LINKR to it included) gives evidence: every ell is null
    skipped["no_evidence_any_field"] = bool(skipped["c1_interval_records_for_c3_at_g"]) and all(v["ell"] is None for v in skipped["c1_interval_records_for_c3_at_g"].values())
    skipped["pass"] = bool(last.get("s") == s_skip and last.get("req_absent") is True and last.get("fields", {}).get("req") is None
                           and all(not v["valid"] for v in req_fields.values()) and skipped["no_evidence_any_field"] and skipped["c1_transitions_for_c3_around"] == 0)
    res["dropped_work"] = skipped
    res["agent_status_c3"] = {k: st.get("agent", {}).get(k) for k in ("hook", "signatures", "invalid_intervals")}
    res["ended"] = now_ms()
    R["p1"] = res
    save()
    log(f"p1: x1 {res['x1']['pass']} arrivals {res['sig_arrival_pass']} work {res.get('work', {}).get('pass')} req {res['req_vs_tablestats']['pass']} dropped {skipped['pass']}")
    # SPEC 7.6 wants the replayed shadow run to last one hour: hold the p1 run (healthy, under load) before p2's script
    if a.p1_hold_s > 0:
        log(f"p1: holding the run for {a.p1_hold_s} s (SPEC 7.6's one hour of shadow mode)")
        t0 = time.time()
        while time.time() - t0 < a.p1_hold_s:
            time.sleep(min(300, max(1, a.p1_hold_s - (time.time() - t0))))
            h = [(http(f"http://{ip(i)}:9115/health") or {}).get("ok") for i in NODES.values()]
            log(f"p1 hold {int(time.time() - t0)} s: adapters ok {h}")
        res["held_s"] = a.p1_hold_s; save()


def stop_cont_script(label, run, reps=2, stop_s=40, gap_s=90):
    """kill -STOP c3 for stop_s, -CONT, wait gap_s; repeated. Returns the script's instants."""
    pid = pid_of(3)
    events = []
    for r in range(reps):
        t_stop = now_ms(); os.kill(pid, signal.SIGSTOP); events.append(("STOP", t_stop))
        log(f"{label}: STOP c3 (pid {pid}) rep {r + 1}")
        time.sleep(stop_s)
        t_cont = now_ms(); os.kill(pid, signal.SIGCONT); events.append(("CONT", t_cont))
        log(f"{label}: CONT c3")
        time.sleep(gap_s)
    return events


def p2_analyse(res, shadow_raw, core, stock_raw, ev, evs):
    """Check 3 from the raw log sequences (collapsed), the core's Φ_stop transitions and the two scripts' instants."""
    shadow = {k: collapse(v) for k, v in shadow_raw.items()}
    stock = {k: collapse(v) for k, v in stock_raw.items()}
    res["shadow_log_raw_counts"] = {k: len(v) for k, v in shadow_raw.items()}
    res["stock_log_raw_counts"] = {k: len(v) for k, v in stock_raw.items()}
    res["shadow_log"] = {k: [(utc(t), s_) for t, s_ in v] for k, v in shadow.items()}
    res["shadow_core_stop"] = {k: [(utc(t), s_) for t, s_ in v] for k, v in core.items()}
    res["stock_log"] = {k: [(utc(t), s_) for t, s_ in v] for k, v in stock.items()}
    # the core's Φ_stop transitions against Cassandra's own DOWN/UP: pair in order
    diffs = []
    for k in ("c1", "c2"):
        for (tl, sl), (tc, sc) in zip(shadow[k], core[k]):
            diffs.append({"monitor": k, "log": sl, "core": "S" if sc == "S" else "T", "delta_ms": tc - tl})
    res["core_vs_log"] = diffs
    res["core_vs_log_pass"] = bool(diffs) and all(d["log"] == ("DOWN" if d["core"] == "S" else "UP") and abs(d["delta_ms"]) <= 1500 for d in diffs) and all(len(shadow[k]) == len(core[k]) for k in ("c1", "c2"))
    cmp = {}
    for k in ("c1", "c2"):
        seq_sh = [s_ for _, s_ in shadow[k]]; seq_st = [s_ for _, s_ in stock[k]]
        # timing relative to the script's last STOP/CONT instant before each line
        def rel(seq, script):
            out = []
            for t, st_ in seq:
                ref = max((ts for lab, ts in script if ts <= t), default=script[0][1])
                out.append(round((t - ref) / 1000.0, 1))
            return out
        cmp[k] = {"sequence_identical": seq_sh == seq_st, "shadow": seq_sh, "stock": seq_st, "shadow_rel_s": rel(shadow[k], ev), "stock_rel_s": rel(stock[k], evs)}
        cmp[k]["timing_within_3s"] = len(seq_sh) == len(seq_st) and all(abs(x - y) <= 3.0 for x, y in zip(cmp[k]["shadow_rel_s"], cmp[k]["stock_rel_s"]))
    res["shadow_vs_stock"] = cmp
    res["pass"] = all(c["sequence_identical"] and c["timing_within_3s"] for c in cmp.values()) and res["core_vs_log_pass"]
    return res


def p2(a):
    log("== p2 (check 3: shadow against stock under the same STOP/CONT script)")
    ensure_agents(); ensure_stress()
    s = json.load(open(STATE)) if os.path.exists(STATE) else {}
    if s.get("mode") != "shadow":
        restart("shadow", "p2shadow")
    run = json.load(open(STATE))["run"]
    res = {"shadow_run": run}
    t0 = now_ms()
    ev = stop_cont_script("shadow", run)
    t1 = now_ms() + 2000
    time.sleep(2)
    shadow = {f"c{i}": system_log_updown(i, ip(3), t0, t1) for i in (1, 2)}
    core = {f"c{i}": [(e["t"], e["to"]) for e in transitions(i, run, "c3", "stop", t0, t1)] for i in (1, 2)}
    res["script"] = ev; res["window"] = [t0, t1]
    # the stock run
    restart("stock", "p2stock")
    t0s = now_ms()
    evs = stop_cont_script("stock", "p2stock")
    t1s = now_ms() + 2000
    time.sleep(2)
    stock = {f"c{i}": system_log_updown(i, ip(3), t0s, t1s) for i in (1, 2)}
    res["stock_script"] = evs; res["stock_window"] = [t0s, t1s]
    p2_analyse(res, shadow, core, stock, ev, evs)
    R["p2"] = res
    save()
    log(f"p2: {res['pass']} {res['shadow_vs_stock']}")


def p2r(a):
    """Recompute check 3 from the logs on disk with the instants of the recorded p2 (after a change of the comparison rule).
    The first result is kept under p2_first_rule."""
    log("== p2r (check 3 recomputed from the recorded run's logs)")
    old = R.get("p2_first_rule") or R["p2"]
    R.setdefault("p2_first_rule", old)
    run = old["shadow_run"]
    ev = [tuple(x) for x in old["script"]]; evs = [tuple(x) for x in old.get("stock_script") or []]
    if not evs:
        # the first driver did not store the stock script's instants: recover them from the driver log
        evs = []
        for line in open(os.path.join(OUT, "driver.log")):
            m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) stock: (STOP|CONT) c3", line)
            if m:
                evs.append((m.group(2), int(dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.UTC).timestamp() * 1000)))
    t0, t1 = old.get("window") or (ev[0][1] - 1000, ev[-1][1] + 95_000)
    t0s, t1s = old.get("stock_window") or (evs[0][1] - 1000, evs[-1][1] + 95_000)
    shadow = {f"c{i}": system_log_updown(i, ip(3), t0, t1) for i in (1, 2)}
    core = {f"c{i}": [(e["t"], e["to"]) for e in transitions(i, run, "c3", "stop", t0, t1)] for i in (1, 2)}
    stock = {f"c{i}": system_log_updown(i, ip(3), t0s, t1s) for i in (1, 2)}
    res = {"shadow_run": run, "script": ev, "stock_script": evs, "window": [t0, t1], "stock_window": [t0s, t1s], "recomputed_from_logs_at": now_ms()}
    p2_analyse(res, shadow, core, stock, ev, evs)
    R["p2"] = res
    save()
    log(f"p2r: {res['pass']} {res['shadow_vs_stock']}")


def p3(a):
    log("== p3 (check 4: convict mode)")
    ensure_agents(); ensure_stress()
    restart("convict", "p3")
    time.sleep(40)
    res = {"started": now_ms()}
    # crash-like: STOP c3
    pid = pid_of(3)
    t_stop = now_ms(); os.kill(pid, signal.SIGSTOP)
    log("p3: STOP c3")
    det = wait_until(lambda: transitions(1, "p3", "c3", "stop", t_stop, now_ms()) or None, 60, 1, "Φ_stop S on c1")
    t_s = det[0]["t"] if det else None
    down = wait_until(lambda: [x for x in system_log_updown(1, ip(3), t_stop, now_ms()) if x[1] == "DOWN"] or None, 30, 1, "DOWN in c1's log")
    t_cont = now_ms(); os.kill(pid, signal.SIGCONT)
    log("p3: CONT c3")
    up = wait_until(lambda: [x for x in system_log_updown(1, ip(3), t_cont, now_ms()) if x[1] == "UP"] or None, 60, 1, "UP in c1's log")
    st_status = nodetool(1, "status").stdout
    res["stop_cont"] = {"stop_s_after_stop_s": (t_s - t_stop) / 1000.0 if t_s else None, "down_after_stop_s": (down[0][0] - t_stop) / 1000.0 if down else None,
                        "up_after_cont_s": (up[0][0] - t_cont) / 1000.0 if up else None, "stock_detection_time_s": "about 8 ln10 x 1 s mean interval = 18.4 s plus the gossip round",
                        "convictions_c1": (http(f"http://{ip(1)}:9115/status") or {}).get("core", {}).get("convictions"),
                        "pass": bool(t_s and down and up and (down[0][0] - t_stop) / 1000.0 < 40)}
    time.sleep(30)
    # capacity fault A: req scaled by the stub on c3 (CPU per request doubles)
    t_a = now_ms()
    http(f"http://{ip(3)}:9115/control/req_factor/0.5")
    log("p3: req_factor 0.5 on c3")
    first_s = None; resource = None
    t0 = time.time()
    while time.time() - t0 < a.capacity_s:
        st = http(f"http://{ip(1)}:9115/status") or {}
        c3 = (st.get("targets") or {}).get("c3") or {}
        if c3.get("slow_suspect") and first_s is None:
            first_s = now_ms(); resource = c3.get("resource")
            log(f"p3: Φ_slow S on c3 after {(first_s - t_a) / 1000:.0f} s, resource {resource}")
        time.sleep(5)
    downs = [x for x in system_log_updown(1, ip(3), t_a, now_ms()) if x[1] == "DOWN"]
    status_line = [l for l in nodetool(1, "status").stdout.splitlines() if ip(3) in l]
    c3fields = ((http(f"http://{ip(1)}:9115/status") or {}).get("targets") or {}).get("c3") or {}
    res["capacity_req_factor"] = {"t_d_s": (first_s - t_a) / 1000.0 if first_s else None, "resource": resource, "downs_during": len(downs), "status_line": status_line,
                                  "fields_at_end": {f: v for f, v in (c3fields.get("fields") or {}).items()},
                                  "pass": bool(first_s and resource == "cpu" and not downs and status_line and status_line[0].startswith("UN"))}
    http(f"http://{ip(3)}:9115/control/req_factor/1.0")
    time.sleep(60)
    # capacity fault B: the stop/continue throttle on c3's JVM; the hook's lateness over the window
    pid = pid_of(3)
    ag_before = (http(f"http://{ip(3)}:9114/status") or {}).get("agent", {}).get("hook", {})
    t_b = now_ms()
    thr = subprocess.Popen([sys.executable, f"{L3}/throttle.py", str(pid), str(a.duty), "100", str(a.throttle_s)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    log(f"p3: throttle c3 pid {pid} duty {a.duty} for {a.throttle_s} s")
    polls = []
    while thr.poll() is None:
        time.sleep(min(60, a.throttle_s))
        st = http(f"http://{ip(1)}:9115/status") or {}
        c3 = (st.get("targets") or {}).get("c3") or {}
        ag = http(f"http://{ip(3)}:9114/health") or {}
        polls.append({"t": utc(now_ms()), "slow_suspect": c3.get("slow_suspect"), "resource": c3.get("resource"), "stop_suspect": c3.get("stop_suspect"), "phi_stop": c3.get("phi_stop"),
                      "hook_late": ag.get("hook_late"), "hook_absent": ag.get("hook_absent")})
        log(f"p3 throttle: {polls[-1]}")
    t_b1 = now_ms()
    time.sleep(15)
    ag_after = (http(f"http://{ip(3)}:9114/status") or {}).get("agent", {}).get("hook", {})
    late = [r["hook"]["late_ms"] for r in agent_records(3, t_b, t_b1) if r.get("hook") and r["hook"].get("late_ms") is not None]
    absent = sum(1 for r in agent_records(3, t_b, t_b1) if r.get("hook") and r["hook"].get("absent"))
    lat = {}
    if late:
        sl = sorted(late)
        lat = {"n": len(late), "median_ms": statistics.median(late), "p99_ms": sl[int(0.99 * (len(sl) - 1))], "max_ms": max(late), "share_above_3000": sum(1 for x in late if x > 3000) / len(late), "absent_boundaries": absent}
    downs_b = system_log_updown(1, ip(3), t_b, t_b1)
    res["throttle"] = {"pid": pid, "duty": a.duty, "period_ms": 100, "seconds": a.throttle_s, "lateness": lat, "hook_counts_before": ag_before, "hook_counts_after": ag_after,
                       "polls": polls, "c1_log_updown_during": [(utc(t), s_) for t, s_ in downs_b], "throttle_stdout": thr.stdout.read().strip()}
    res["ended"] = now_ms()
    R["p3"] = res
    save()
    log(f"p3: stop/cont {res['stop_cont']['pass']} capacity {res['capacity_req_factor']['pass']} lateness {lat}")


def p3c(a):
    """Check 4's capacity fault repeated from a trusted state. In the first full run the restart into convict mode itself
    produced retransmissions (F11 and LINKR to c3 in S, resource network) two minutes before the fault, so the verdict at
    the fault already carried a resource; here the fault is applied only once c3 has been trusted for --settle-s seconds."""
    log("== p3c (check 4: capacity fault from a trusted state)")
    ensure_agents(); ensure_stress()
    restart("convict", "p3c")
    res = {"started": now_ms()}
    def c3_view():
        return ((http(f"http://{ip(1)}:9115/status") or {}).get("targets") or {}).get("c3") or {}
    trusted_since = None; t0 = time.time()
    while time.time() - t0 < a.settle_max_s:
        v = c3_view()
        if v and not v.get("slow_suspect") and not v.get("stop_suspect"):
            trusted_since = trusted_since or now_ms()
            if now_ms() - trusted_since >= a.settle_s * 1000:
                break
        else:
            trusted_since = None
        time.sleep(5)
    v = c3_view()
    res["settle"] = {"waited_s": round(time.time() - t0), "trusted_for_s": (now_ms() - trusted_since) / 1000.0 if trusted_since else 0,
                     "c3_at_fault": {k: v.get(k) for k in ("phi_slow", "slow_suspect", "resource", "phi_stale", "stale_suspect", "phi_stop")}}
    if not trusted_since or now_ms() - trusted_since < a.settle_s * 1000:
        log(f"p3c: c3 not trusted after {a.settle_max_s} s: {res['settle']}")
    t_a = now_ms()
    http(f"http://{ip(3)}:9115/control/req_factor/0.5")
    log("p3c: req_factor 0.5 on c3")
    first_s = None; resource = None; polls = []
    t0 = time.time()
    while time.time() - t0 < a.capacity_s:
        c3 = c3_view()
        polls.append({"t": utc(now_ms()), "phi_slow": c3.get("phi_slow"), "slow_suspect": c3.get("slow_suspect"), "resource": c3.get("resource")})
        if c3.get("slow_suspect") and first_s is None:
            first_s = now_ms(); resource = c3.get("resource")
            log(f"p3c: Φ_slow S on c3 after {(first_s - t_a) / 1000:.0f} s, resource {resource}")
        time.sleep(5)
    downs = [x for x in system_log_updown(1, ip(3), t_a, now_ms()) if x[1] == "DOWN"]
    status_line = [l for l in nodetool(1, "status").stdout.splitlines() if ip(3) in l]
    trs = transitions(1, "p3c", "c3", None, t_a - 1000, now_ms())
    res["capacity_req_factor"] = {"t_d_s": (first_s - t_a) / 1000.0 if first_s else None, "resource": resource, "downs_during": len(downs), "status_line": status_line,
                                  "transitions_c1_for_c3": [(utc(e["t"]), e["which"], e["from"], e["to"], round(e.get("level") or 0, 2), e.get("resource")) for e in trs],
                                  "polls_every_5s": polls[::6],
                                  "pass": bool(first_s and resource == "cpu" and not downs and status_line and status_line[0].startswith("UN"))}
    http(f"http://{ip(3)}:9115/control/req_factor/1.0")
    res["ended"] = now_ms()
    R["p3c"] = res
    save()
    log(f"p3c: capacity {res['capacity_req_factor']['pass']} t_d {res['capacity_req_factor']['t_d_s']} resource {resource}")


def p4(a):
    log("== p4 (check 5: agent stop/start)")
    ensure_agents(); ensure_stress()
    s = json.load(open(STATE)) if os.path.exists(STATE) else {}
    if s.get("mode") == "stock" or a.p4_fresh or not (http(f"http://{ip(1)}:9115/health") or {}).get("ok"):
        restart("shadow", "p4")
    run = json.load(open(STATE))["run"]
    time.sleep(20)
    res = {"run": run}
    # in the first full run p4 followed p3's throttle on the convict run and c3's φ_stale was already 9.1 (S) when the agent
    # stopped; with --p4-fresh the agent is stopped only once c3 has been free of every suspicion for --settle-s seconds
    if a.p4_fresh:
        def c3_view():
            return ((http(f"http://{ip(1)}:9115/status") or {}).get("targets") or {}).get("c3") or {}
        trusted_since = None; t0 = time.time()
        while time.time() - t0 < a.settle_max_s:
            v = c3_view()
            if v and not v.get("slow_suspect") and not v.get("stop_suspect") and not v.get("stale_suspect"):
                trusted_since = trusted_since or now_ms()
                if now_ms() - trusted_since >= a.settle_s * 1000:
                    break
            else:
                trusted_since = None
            time.sleep(5)
        v = c3_view()
        res["settle"] = {"waited_s": round(time.time() - t0), "trusted_for_s": (now_ms() - trusted_since) / 1000.0 if trusted_since else 0,
                         "c3_before_stop": {k: v.get(k) for k in ("phi_slow", "slow_suspect", "resource", "phi_stale", "stale_suspect", "phi_stop")}}
    t0 = now_ms()
    sh(f"{L3}/agents.sh stop c3")
    log("p4: agent c3 stopped")
    series = []
    t_start = time.time()
    while time.time() - t_start < a.agent_stop_s:
        st = http(f"http://{ip(1)}:9115/status") or {}
        c3 = (st.get("targets") or {}).get("c3") or {}
        series.append({"t": round(time.time() - t_start), "phi_stale": c3.get("phi_stale"), "stale_suspect": c3.get("stale_suspect"), "slow_suspect": c3.get("slow_suspect"), "stop_suspect": c3.get("stop_suspect")})
        time.sleep(5)
    sh(f"{L3}/agents.sh start c3")
    t_restart = now_ms()
    conn = wait_until(lambda: ((http(f"http://{ip(3)}:9115/status") or {}).get("agent") or {}).get("connected") or None, 10, 0.2, "agent reconnect")
    t_conn = now_ms()
    time.sleep(30)
    tr = transitions(1, run, "c3", None, t0, now_ms())
    res["phi_stale_series"] = series
    res["transitions_c1_for_c3"] = [(utc(e["t"]), e["which"], e["from"], e["to"], e.get("level")) for e in tr]
    res["reconnect_s"] = (t_conn - t_restart) / 1000.0 if conn else None
    stale_rose = any(x["stale_suspect"] for x in series) or any(e["which"] == "stale" and e["to"] == "S" for e in tr)
    others = [e for e in tr if e["which"] not in ("stale",)]
    res["pass"] = bool(stale_rose and not others and conn and res["reconnect_s"] <= 2.0)
    res["other_transitions"] = len(others)
    R["p4"] = res
    save()
    log(f"p4: stale rose {stale_rose}, other transitions {len(others)}, reconnect {res['reconnect_s']} s -> {res['pass']}")


def p5(a):
    log("== p5 (check 6: re-baselining)")
    ensure_agents(); ensure_stress()
    extra = "-Dsigphi.rebase=true -Dsigphi.t_rebase_s=60 -Dsigphi.n_min=5 -Dsigphi.n_bin=5"
    if a.p5_stale_k is not None:
        extra += f" -Dsigphi.stale_k={a.p5_stale_k}"
    restart("shadow", "p5", extra)
    res = {"started": now_ms(), "settings": extra}
    def c3_view():
        return ((http(f"http://{ip(1)}:9115/status") or {}).get("targets") or {}).get("c3") or {}
    # the fault is applied once c3 has been trusted (no Φ_slow, Φ_stop or φ_stale suspicion) for --settle-s seconds
    trusted_since = None; t0 = time.time()
    while time.time() - t0 < a.settle_max_s:
        v = c3_view()
        if v and not v.get("slow_suspect") and not v.get("stop_suspect") and not v.get("stale_suspect"):
            trusted_since = trusted_since or now_ms()
            if now_ms() - trusted_since >= a.settle_s * 1000:
                break
        else:
            trusted_since = None
        time.sleep(5)
    v = c3_view()
    res["settle"] = {"waited_s": round(time.time() - t0), "trusted_for_s": (now_ms() - trusted_since) / 1000.0 if trusted_since else 0,
                     "c3_at_fault": {k: v.get(k) for k in ("phi_slow", "slow_suspect", "resource", "phi_stale", "stale_suspect", "phi_stop")}}
    t_a = now_ms()
    http(f"http://{ip(3)}:9115/control/req_factor/0.5")
    log("p5: req_factor 0.5 on c3 (sustained)")
    first_s = None; rebase = None; back_t = None
    t0 = time.time()
    while time.time() - t0 < a.rebase_s:
        c3 = c3_view()
        if c3.get("slow_suspect") and first_s is None:
            first_s = now_ms(); log(f"p5: Φ_slow S on c3 after {(first_s - t_a) / 1000:.0f} s ({c3.get('resource')})")
        rbs_now = [e for e in read_jsonl(adapter_files(1, "p5", "events")) if e.get("kind") == "rebaseline" and e.get("target") == "c3" and e.get("t", 0) >= t_a]
        if rbs_now and rebase is None:
            rebase = rbs_now[0]; log(f"p5: rebaseline record at {utc(rebase['t'])}: adopted {list((rebase.get('adopted') or {}).keys())}")
        if rebase and not c3.get("slow_suspect") and back_t is None:
            back_t = now_ms(); log("p5: c3 trusted again")
        if back_t and now_ms() - back_t > 90_000:
            break          # 90 s of trust after the (last) adoption: a further field's adoption would have shown by now
        time.sleep(5)
    rbs = [e for e in read_jsonl(adapter_files(1, "p5", "events")) if e.get("kind") == "rebaseline" and e.get("target") == "c3" and e.get("t", 0) >= t_a]
    adopted_fields = [f for r_ in rbs for f in (r_.get("adopted") or {}).keys()]
    trs = transitions(1, "p5", "c3", None, t_a - 1000, now_ms())
    res.update({"t_d_s": (first_s - t_a) / 1000.0 if first_s else None, "rebaseline_records": len(rbs),
                "records": [{k: r_.get(k) for k in ("t", "g", "suspicion_s", "attribution_before", "adopted", "cleared")} for r_ in rbs],
                "adopted_fields": adopted_fields,
                "transitions_c1_for_c3": [(utc(e["t"]), e["which"], e["from"], e["to"], round(e.get("level") or 0, 2), e.get("resource")) for e in trs],
                "trusted_again_after_s": (back_t - (rebase["t"] if rebase else t_a)) / 1000.0 if back_t else None,
                "c3_at_end": {k: c3_view().get(k) for k in ("phi_slow", "slow_suspect", "resource", "phi_stale", "stale_suspect")}})
    # the stub halves req, so every per-request field shifts at once and each may be adopted when it alarms: a shift is
    # adopted once per field, the records are written, and the node returns to trusted
    res["pass"] = bool(first_s and rbs and len(adopted_fields) == len(set(adopted_fields)) and back_t)
    http(f"http://{ip(3)}:9115/control/req_factor/1.0")
    R["p5"] = res
    save()
    log(f"p5: {res['pass']} records {len(rbs)} adopted {adopted_fields} trusted again {res['trusted_again_after_s']}")


def hour_files(i, run, kind, since):
    """The rotated files of one kind whose hour stamp is >= since (e.g. 20261031T120000); all of them when since is None."""
    out = []
    for p in adapter_files(i, run, kind):
        m = re.search(r"-(\d{8}T\d{6})\.jsonl", os.path.basename(p))
        if since is None or (m and m.group(1) >= since):
            out.append(p)
    return sorted(out)


def p6(a):
    log("== p6 (SPEC 7.6: live events equal replayed events)")
    run = a.replay_run
    since = a.replay_from
    tfiles = hour_files(1, run, "trace", since); efiles = hour_files(1, run, "events", since)
    live = [json.dumps(e, separators=(", ", ": ")) for e in read_jsonl(efiles)]
    out = f"{OUT}/replay-{run}" + (f"-from{since}" if since else "")
    src = f"{OUT}/replay-src-{run}" + (f"-from{since}" if since else "")
    sh(f"rm -rf {out} {out}-learn {src}"); os.makedirs(src)
    for p in tfiles:
        os.symlink(p, os.path.join(src, os.path.basename(p)))
    r = sh(f"java -jar {CORE_JAR} replay-trace --trace {src} --model {BASE}/model.json --config {BASE}/config.json --monitor c1 --arm local --out {out} --record-intervals --baselines {BASELINES}", timeout=600)
    rep = [l.strip() for l in open(f"{out}/events.jsonl") if l.strip()] if os.path.exists(f"{out}/events.jsonl") else []
    live_norm = [json.dumps(json.loads(l), sort_keys=True) for l in live]
    rep_norm = [json.dumps(json.loads(l), sort_keys=True) for l in rep]
    first_diff = next((i for i, (x, y) in enumerate(zip(live_norm, rep_norm)) if x != y), None)
    if first_diff is None and len(live_norm) != len(rep_norm):
        first_diff = min(len(live_norm), len(rep_norm))
    kinds = {}
    for l in live_norm:
        k = json.loads(l)["kind"]; kinds[k] = kinds.get(k, 0) + 1
    res = {"run": run, "replay_from": since, "trace_files": [os.path.basename(p) for p in tfiles], "events_files": [os.path.basename(p) for p in efiles],
           "live_lines": len(live), "live_lines_by_kind": kinds, "replayed_lines": len(rep), "replay_rc": r.returncode, "replay_stderr": r.stderr.strip()[-500:],
           "identical": live_norm == rep_norm, "first_difference_index": first_diff,
           "first_difference": None if first_diff is None else {"live": live_norm[first_diff][:400] if first_diff < len(live_norm) else None,
                                                                 "replayed": rep_norm[first_diff][:400] if first_diff < len(rep_norm) else None}}
    r2 = sh(f"java -jar {CORE_JAR} replay-trace --trace {src} --model {BASE}/model.json --config {BASE}/config.json --monitor c1 --arm local --out {out}-learn --record-intervals --baselines {BASELINES} --learn --tau-s 600 --drift-rate 0.1 --rebase --t-rebase-s 600", timeout=600)
    rep2 = [l for l in open(f"{out}-learn/events.jsonl") if l.strip()] if os.path.exists(f"{out}-learn/events.jsonl") else []
    kinds2 = {}
    for l in rep2:
        k = json.loads(l)["kind"]; kinds2[k] = kinds2.get(k, 0) + 1
    res["learning_setting_replay"] = {"rc": r2.returncode, "lines": len(rep2), "lines_by_kind": kinds2, "differs_from_frozen_replay": [l.strip() for l in rep2] != rep, "stderr": r2.stderr.strip()[-300:]}
    R["p6"] = res
    save()
    log(f"p6: identical {res['identical']} ({len(live)} live, {len(rep)} replayed); first diff {first_diff}")


def report():
    lines = [f"# SPEC 7.4 local three-node test — results ({dt.datetime.now(dt.UTC).strftime('%Y-%m-%d %H:%M UTC')})\n",
             "Generated by `sigphi/local3/run_7_4.py`; raw results in `results.json`, the driver's log in `driver.log`.\n"]
    for k, v in R.items():
        lines.append(f"## {k}\n")
        lines.append("```json\n" + json.dumps(v, indent=1, default=str)[:20000] + "\n```\n")
    open(os.path.join(OUT, "report.md"), "w").write("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phases", default="calib,p1,p2,p3,p4,p5,p6")
    ap.add_argument("--calib-s", type=int, default=600)
    ap.add_argument("--capacity-s", type=int, default=300)
    ap.add_argument("--settle-s", type=int, default=120)
    ap.add_argument("--settle-max-s", type=int, default=900)
    ap.add_argument("--throttle-s", type=int, default=1800)
    ap.add_argument("--duty", type=float, default=0.2)
    ap.add_argument("--agent-stop-s", type=int, default=120)
    ap.add_argument("--p4-fresh", action="store_true", help="restart into shadow mode and wait for a trusted c3 before stopping its agent")
    ap.add_argument("--rebase-s", type=int, default=420)
    ap.add_argument("--p5-stale-k", type=float, default=None, help="-Dsigphi.stale_k for the p5 run (the flat model's k=3 stale baseline blocked adoption in the first full run)")
    ap.add_argument("--replay-run", default="p1")
    ap.add_argument("--replay-from", default=None, help="only rotated files with an hour stamp >= this (e.g. 20261031T120000)")
    ap.add_argument("--p1-hold-s", type=int, default=0, help="keep the p1 shadow run alive this long after its checks (SPEC 7.6: one hour)")
    ap.add_argument("--stop-all", action="store_true")
    a = ap.parse_args()
    global R
    if os.path.exists(os.path.join(OUT, "results.json")):
        R = json.load(open(os.path.join(OUT, "results.json")))
    phases = {"calib": calib, "p1": p1, "p2": p2, "p2r": p2r, "p3": p3, "p3c": p3c, "p4": p4, "p5": p5, "p6": p6}
    for ph in a.phases.split(","):
        try:
            phases[ph](a)
        except Exception as e:
            log(f"{ph} FAILED: {e!r}")
            R[ph] = {"error": repr(e)}
            save()
            raise
        finally:
            report()
    if a.stop_all:
        sh(f"{L3}/stress.sh stop"); cluster("stop"); sh(f"{L3}/agents.sh stop")
    log("done")


if __name__ == "__main__":
    main()
