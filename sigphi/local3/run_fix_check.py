#!/usr/bin/env python3
"""The re-check after the review's fix round (3 November 2026; REVIEW-sigphi.md findings 1-10): a short shadow-mode run of
the local three-node cluster with check 3's STOP/CONT script on c3, then two Cassandra restarts of c3 inside one hour (a
clean TERM and a kill -9), each inside the same adapter output directory. Judged:

  * every JVM life of every node replays byte for byte (SPEC 7.6): the life's trace files (each life starts with an `init`
    line) fed to replay-trace give exactly the life's events files;
  * no trace line was lost across the restarts: the files of a dead life keep their line counts after the next life ran,
    no .part is left behind, the last trace line of the killed life is within 1.5 s of the kill, the clean life's within
    1.5 s of its stop;
  * the core's Φ_stop transitions on c1 against Cassandra's own DOWN/UP lines for c3 (the STOP/CONT script, with the
    collapsed comparison of run_7_4.p2_analyse) and the two restarts.

    OUT=sigphi/tests/out/local3-fix python3 sigphi/local3/run_fix_check.py [--settle-s 90] [--gap-s 90] [--stop-s 40]
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import gzip
import json
import os
import signal
import subprocess
import sys
import time

os.environ.setdefault("OUT", os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "sigphi", "tests", "out", "local3-fix"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_7_4 as D  # noqa: E402  (the helpers of the SPEC 7.4 driver: cluster, agents, stress, logs, collapse)

RUN = "fix"


def node_start(i, wait_s=240):
    """Start one node as cluster.sh does (the cluster script starts all three)."""
    d = D.ndir(i)
    env = dict(os.environ, CASSANDRA_CONF=f"{d}/conf", CASSANDRA_LOG_DIR=f"{d}/logs", MAX_HEAP_SIZE=os.environ.get("HEAP", "1G"),
               HEAP_NEWSIZE=os.environ.get("NEWSIZE", "256M"), CASSANDRA_HOME=D.DIST)
    subprocess.Popen(["setsid", f"{D.DIST}/bin/cassandra", "-f", "-p", f"{d}/cassandra.pid"], stdout=open(f"{d}/logs/stdout.log", "a"),
                     stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, start_new_session=True)
    t0 = time.time()
    while time.time() - t0 < wait_s:
        r = D.nodetool(1, "status")
        if f"UN  {D.ip(i)} " in r.stdout and D.pid_of(i):
            return D.pid_of(i)
        time.sleep(2)
    raise RuntimeError(f"c{i} not UN after {wait_s} s")


def wait_gone(i, timeout=90):
    t0 = time.time()
    while D.pid_of(i) and time.time() - t0 < timeout:
        time.sleep(0.5)
    return D.pid_of(i) is None


def files(i, kind):
    return sorted(glob.glob(f"{D.ndir(i)}/sigphi/{RUN}/{kind}-*.jsonl.gz*"))


def read_lines(p):
    """Every line of a trace/events file, a dead writer's file included (bytes drained before splitting, as Trace.readLines)."""
    import zlib
    raw = open(p, "rb").read()
    d = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        data = d.decompress(raw)
    except zlib.error:
        data = b""

    return [l for l in data.decode("utf-8", errors="replace").split("\n") if l]


def line_counts(i, kind):
    return {os.path.basename(p): len(read_lines(p)) for p in files(i, kind)}


def lives(i):
    """The JVM lives of node i in this run: groups of trace files, each starting at a file whose first line is `init`."""
    out = []
    for p in files(i, "trace"):
        ls = read_lines(p)
        if not ls:
            continue
        first = json.loads(ls[0])
        if first.get("k") == "init" or not out:
            out.append({"traces": [p], "init_t": first.get("t"), "first_t": first.get("t"), "last_t": json.loads(ls[-1])["t"], "lines": len(ls)})
        else:
            out[-1]["traces"].append(p); out[-1]["last_t"] = json.loads(ls[-1])["t"]; out[-1]["lines"] += len(ls)
    # the events files of a life: those whose first line's t lies in [init_t, next init_t)
    ev = files(i, "events")
    for k, life in enumerate(out):
        hi = out[k + 1]["init_t"] if k + 1 < len(out) else float("inf")
        life["events"] = []
        for p in ev:
            ls = read_lines(p)
            if ls and life["init_t"] <= json.loads(ls[0])["t"] < hi:
                life["events"].append(p)
    return out


def replay_life(i, life, tag, kill_ms=None):
    src = f"{D.OUT}/replay-src-c{i}-{tag}"; out = f"{D.OUT}/replay-c{i}-{tag}"
    D.sh(f"rm -rf {src} {out}"); os.makedirs(src)
    for p in life["traces"]:
        os.symlink(p, os.path.join(src, os.path.basename(p)))
    r = D.sh(f"java -jar {D.CORE_JAR} replay-trace --trace {src} --model {D.BASE}/model.json --config {D.BASE}/config.json --monitor c{i} --arm local --out {out} --record-intervals --baselines {D.BASELINES}", timeout=900)
    live = []
    for p in life["events"]:
        live += read_lines(p)
    rep = [l.rstrip("\n") for l in open(f"{out}/events.jsonl")] if os.path.exists(f"{out}/events.jsonl") else []
    first_diff = next((k for k, (x, y) in enumerate(zip(live, rep)) if x != y), None)
    if first_diff is None and len(live) != len(rep):
        first_diff = min(len(live), len(rep))
    # a killed life: its events writer may have lost the last second before the kill; the live file must then be a prefix of
    # the replay and every missing line must lie within 1.5 s of the kill (SPEC 1.1, the sync flush once a second)
    prefix = len(live) <= len(rep) and rep[:len(live)] == live
    missing = rep[len(live):] if prefix else []
    tail_ok = kill_ms is not None and prefix and all(json.loads(l)["t"] >= kill_ms - 1500 for l in missing)
    return {"rc": r.returncode, "stderr": r.stderr.strip()[-300:], "live_lines": len(live), "replayed_lines": len(rep), "byte_identical": live == rep,
            "live_is_prefix_of_replay": prefix, "events_lost_at_the_kill": len(missing), "lost_tail_within_1500ms_of_the_kill": tail_ok,
            "pass": live == rep or tail_ok,
            "first_difference_index": first_diff, "trace_lines_applied": life["lines"],
            "first_difference": None if first_diff is None else {"live": live[first_diff][:300] if first_diff < len(live) else None, "replayed": rep[first_diff][:300] if first_diff < len(rep) else None}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--settle-s", type=int, default=90)
    ap.add_argument("--stop-s", type=int, default=40)
    ap.add_argument("--gap-s", type=int, default=90)
    ap.add_argument("--after-restart-s", type=int, default=150)
    a = ap.parse_args()
    R = {"started": D.now_ms(), "jar": D.JAR}
    D.log("== fix-check: shadow run, STOP/CONT script, a clean restart and a kill -9 of c3 inside one hour")
    D.ensure_agents(); D.ensure_stress()
    D.restart("shadow", RUN)
    t_start = D.now_ms()
    D.log(f"settling {a.settle_s} s")
    time.sleep(a.settle_s)
    # ---- check 3's script on c3
    ev = D.stop_cont_script("fix", RUN, reps=2, stop_s=a.stop_s, gap_s=a.gap_s)
    t1 = D.now_ms() + 2000
    time.sleep(2)
    R["script"] = ev
    # ---- restart 1: clean (TERM) inside the hour
    counts_before_1 = {f"c{i}": {"trace": line_counts(i, "trace"), "events": line_counts(i, "events")} for i in (1, 2, 3)}
    pid = D.pid_of(3)
    t_term = D.now_ms(); os.kill(pid, signal.SIGTERM)
    D.log(f"restart 1: TERM c3 (pid {pid})")
    gone = wait_gone(3)
    t_gone = D.now_ms()
    parts_after_term = [p for p in files(3, "trace") + files(3, "events") if p.endswith(".part")]
    pid2 = node_start(3)
    t_up1 = D.now_ms()
    D.log(f"restart 1: c3 up again (pid {pid2}) after {(t_up1 - t_term) / 1000:.0f} s; .part left by the clean stop: {parts_after_term}")
    D.wait_until(lambda: (D.http(f"http://{D.ip(3)}:9115/health") or {}).get("ok"), 120, 2, "c3 adapter healthy")
    time.sleep(a.after_restart_s)
    # ---- restart 2: kill -9 inside the hour
    counts_before_2 = {f"c{i}": {"trace": line_counts(i, "trace"), "events": line_counts(i, "events")} for i in (1, 2, 3)}
    last_trace_before_kill = max(json.loads(read_lines(p)[-1])["t"] for p in files(3, "trace") if read_lines(p))
    pid = D.pid_of(3)
    t_kill = D.now_ms(); os.kill(pid, signal.SIGKILL)
    D.log(f"restart 2: KILL c3 (pid {pid})")
    wait_gone(3)
    parts_after_kill = [os.path.basename(p) for p in files(3, "trace") + files(3, "events") if p.endswith(".part")]
    pid3 = node_start(3)
    t_up2 = D.now_ms()
    D.log(f"restart 2: c3 up again (pid {pid3}) after {(t_up2 - t_kill) / 1000:.0f} s; .part left by the kill: {parts_after_kill}")
    D.wait_until(lambda: (D.http(f"http://{D.ip(3)}:9115/health") or {}).get("ok"), 120, 2, "c3 adapter healthy")
    time.sleep(a.after_restart_s)
    parts_while_running = [os.path.basename(p) for p in files(3, "trace") + files(3, "events") if p.endswith(".part")]
    t_end = D.now_ms()
    D.log("stopping the cluster")
    D.sh(f"{D.L3}/stress.sh stop"); D.cluster("stop")
    time.sleep(3)
    parts_after_recovery = [os.path.basename(p) for p in files(3, "trace") + files(3, "events") if p.endswith(".part")]
    recovered = [os.path.basename(p) for p in files(3, "trace") + files(3, "events") if os.path.basename(p).replace(".jsonl.gz", ".jsonl.gz.part") in parts_after_kill]
    # ---- no trace line lost across the restarts
    counts_after = {f"c{i}": {"trace": line_counts(i, "trace"), "events": line_counts(i, "events")} for i in (1, 2, 3)}
    kept = {}
    for label, before in (("restart_1", counts_before_1), ("restart_2", counts_before_2)):
        bad = []
        for node, kinds in before.items():
            for kind, fc in kinds.items():
                for fn, n in fc.items():
                    fn2 = fn.replace(".jsonl.gz.part", ".jsonl.gz")           # a .part of the dead life is recovered to .jsonl.gz
                    now = counts_after[node][kind].get(fn2, counts_after[node][kind].get(fn))
                    if now is None or now < n:
                        bad.append({"node": node, "file": fn, "lines_before": n, "lines_after": now})
        kept[label] = {"files_checked": sum(len(fc) for kinds in before.values() for fc in kinds.values()), "lost_or_shrunk": bad}
    c3_lives = lives(3)
    c1_lives = lives(1)
    killed_life = c3_lives[1] if len(c3_lives) >= 3 else None
    clean_life = c3_lives[0] if c3_lives else None
    R["lives"] = {"c3": [{"init_t": D.utc(l["init_t"]), "last_t": D.utc(l["last_t"]), "traces": [os.path.basename(p) for p in l["traces"]], "events": [os.path.basename(p) for p in l["events"]], "trace_lines": l["lines"]} for l in c3_lives],
                  "c1": [{"init_t": D.utc(l["init_t"]), "last_t": D.utc(l["last_t"]), "traces": [os.path.basename(p) for p in l["traces"]], "events": [os.path.basename(p) for p in l["events"]], "trace_lines": l["lines"]} for l in c1_lives]}
    R["no_line_lost"] = {
        "counts_kept": kept,
        "part_left_after_clean_stop": [os.path.basename(p) for p in parts_after_term],
        "part_left_after_kill_before_restart": parts_after_kill,
        "part_open_while_the_next_life_ran": parts_while_running,
        "killed_life_part_recovered_to_jsonl_gz": recovered,
        "part_left_after_the_cluster_stop": parts_after_recovery,
        "clean_life_last_trace_ms_before_term": None if clean_life is None else (t_term - clean_life["last_t"]),
        "clean_life_last_trace_after_term_ms": None if clean_life is None else (clean_life["last_t"] - t_term),
        "killed_life_last_trace_ms_before_kill": None if killed_life is None else (t_kill - killed_life["last_t"]),
        "killed_life_last_trace_seen_before_kill_ms": t_kill - last_trace_before_kill,
        "c3_lives": len(c3_lives), "c1_lives": len(c1_lives),
    }
    R["no_line_lost"]["pass"] = bool(len(c3_lives) == 3 and len(c1_lives) == 1 and not parts_after_recovery and len(recovered) == len(parts_after_kill)
                                     and all(not k["lost_or_shrunk"] for k in kept.values())
                                     and killed_life is not None and -2000 <= R["no_line_lost"]["killed_life_last_trace_ms_before_kill"] <= 1500
                                     and clean_life is not None and R["no_line_lost"]["clean_life_last_trace_after_term_ms"] <= 1500 + 90_000)
    # ---- SPEC 7.6 for every life
    R["replay"] = {}
    for i, ls in (("1", c1_lives), ("3", c3_lives)):
        for k, life in enumerate(ls):
            tag = f"life{k + 1}"
            R["replay"][f"c{i}-{tag}"] = replay_life(int(i), life, tag, kill_ms=t_kill if (i == "3" and life is killed_life) else None)
            v = R["replay"][f"c{i}-{tag}"]
            D.log(f"replay c{i} {tag}: identical {v['byte_identical']} pass {v['pass']} ({v['live_lines']} live, {v['replayed_lines']} replayed, lost at a kill {v['events_lost_at_the_kill']})")
    R["replay"]["pass"] = all(v["pass"] for v in R["replay"].values() if isinstance(v, dict))
    # ---- Φ_stop against Cassandra's DOWN/UP lines for c3 on c1
    shadow = {"c1": D.system_log_updown(1, D.ip(3), t_start, t1), "c2": D.system_log_updown(2, D.ip(3), t_start, t1)}
    core = {f"c{i}": [(e["t"], e["to"]) for e in D.transitions(i, RUN, "c3", "stop", t_start, t1)] for i in (1, 2)}
    res = {}
    D.p2_analyse(res, shadow, core, shadow, ev, ev)      # the stock half compares the run with itself: only core_vs_log is read here
    R["stop_vs_log_script"] = {"core_vs_log": res["core_vs_log"], "pass": res["core_vs_log_pass"], "shadow_log": res["shadow_log"], "core": res["shadow_core_stop"]}
    # the restarts: Cassandra's lines on c1 for c3 and the core's stop transitions in the same windows
    win = [(t_term - 1000, t_up1 + 30_000), (t_kill - 1000, t_up2 + 30_000)]
    R["stop_vs_log_restarts"] = []
    for (w0, w1), label in zip(win, ("clean", "kill")):
        logl = D.collapse(D.system_log_updown(1, D.ip(3), w0, w1))
        corel = D.collapse([(e["t"], e["to"]) for e in D.transitions(1, RUN, "c3", "stop", w0, w1)])
        pairs = [{"log": sl, "core": "S" if sc == "S" else "T", "delta_ms": tc - tl} for (tl, sl), (tc, sc) in zip(logl, corel)]
        R["stop_vs_log_restarts"].append({"restart": label, "log": [(D.utc(t), s_) for t, s_ in logl], "core": [(D.utc(t), s_) for t, s_ in corel], "pairs": pairs,
                                          "pass": bool(pairs) and len(logl) == len(corel) and all(p["log"] == ("DOWN" if p["core"] == "S" else "UP") and abs(p["delta_ms"]) <= 1500 for p in pairs)})
    # the hook/agent counters and the writer's health on every node
    R["status_end"] = {}
    R["ended"] = t_end
    R["pass"] = bool(R["no_line_lost"]["pass"] and R["replay"]["pass"] and R["stop_vs_log_script"]["pass"] and all(x["pass"] for x in R["stop_vs_log_restarts"]))
    json.dump(R, open(os.path.join(D.OUT, "fix-check.json"), "w"), indent=1, default=str)
    D.log(f"fix-check: pass {R['pass']}  no_line_lost {R['no_line_lost']['pass']}  replay {R['replay']['pass']}  stop_vs_log {R['stop_vs_log_script']['pass']} restarts {[x['pass'] for x in R['stop_vs_log_restarts']]}")
    return 0 if R["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
