"""WP9 (IMPLEMENT_A10.md): the end-to-end synthetic dry run of the confirmatory test with config/confirm.yaml.

A synthetic dry run is never a result: it checks that every stage runs in A10's order with A10's settings, that the
sealing rules refuse what they must, and that the fault runner drives the episode table. Values are not judged.

Part A, the analysis (bin/kt, as on the laptop after the test):
  synth (confirm.yaml, schedule scaled by --scale; healthy days 2-10, fault day 11, Jolokia read latency)
  -> ingest 2-6 -> [refused: day 7 before the freeze] -> power (reference mode) -> choose (fixed) -> freeze
  -> [refused: day 11 before the verdict] -> ingest 2-10 -> verdict 7-10 -> ingest 2-11 -> faults (day 11)
  -> attribution -> reports -> report
Part B, the fault runner and day-1 probe (bin/kt-faults, bin/kt-probe, --dry-run: ssh commands are only echoed):
  B0 kt-probe contention --dry-run (writes the chosen fractions the runner reads)
  B1 code manifest: a manifest of this tree is accepted; one with a changed hash is refused (exit 2)
  B2 the 22 episodes with a gate that passes (KT_GATE_CMD=true): order, nodes, sizes, dead-man, per-episode output
  B3 the real `kt gate` against unreachable collectors: every crash logged with its exit code and reason, 3 in a row
     start the episode flagged gate_crashed (never gate_flagged)
  B4 a gate that never passes (exit 3): the episode starts after gate_timeout_s, flagged gate_flagged

The only settings changed from confirm.yaml: Part A's synthetic copy scales the schedule (kt synth) and names the
synthetic disks for the contention report (dm-0 and its slave vdb, the only disks the synthetic data writes; real: vda,
loop0, both present in the kill-test archive);
Part B's copy points paths.results, paths.data and faults.code_manifest into --out.

Run from killtest/ (detached, single-threaded):  .venv/bin/python results/confirm/tools/dryrun_a10.py --out DIR
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]                 # killtest/
sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402

from ktlib import config as KC  # noqa: E402
from ktlib.analysis.a10 import gate_flags  # noqa: E402

PY = sys.executable
KT = [PY, str(ROOT / "bin" / "kt")]
RES = {}


def record(name, ok, **kw):
    RES[name] = {"pass": bool(ok), **kw}
    print(f"{name}: {'PASS' if ok else 'FAIL'} {json.dumps(kw, default=str)[:900]}", flush=True)


def run(cmd, log, env=None, expect_fail=False):
    t = time.time()
    print("$ " + " ".join(shlex.quote(str(c)) for c in cmd), flush=True)
    with open(log, "a") as f:
        f.write("$ " + " ".join(shlex.quote(str(c)) for c in cmd) + "\n")
        f.flush()
        r = subprocess.run([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                           env=dict(os.environ, **(env or {})), cwd=ROOT)
        f.write(r.stdout + f"[rc {r.returncode}, {time.time() - t:.0f} s]\n")
    if r.returncode != 0 and not expect_fail:
        print(r.stdout[-3000:], flush=True)
        raise SystemExit(f"step failed (rc {r.returncode}): {' '.join(map(str, cmd))}")
    print(f"  rc {r.returncode}, {time.time() - t:.0f} s", flush=True)
    return r


def read(p):
    return json.load(open(p, encoding="utf-8"))


def jsonl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()] if os.path.exists(p) else []


# ============================================================================================== part A: analysis
def part_a(out, args, log):
    from ktlib.synth import generate
    cfg = KC.load(ROOT / "config" / "confirm.yaml")
    dr = KC.days(cfg)
    healthy = sorted(set(dr["burn_in"]) | set(dr["curve"]) | {dr["reference"]} | set(dr["test"]))
    fday = int(dr["fault"])
    t = time.time()
    generate(out, cfg, scale=args.scale, seed=args.seed, noise=args.noise, faults=True, days=tuple(healthy),
             fault_day=fday, jolokia_latency=True)
    print(f"synth: {time.time() - t:.0f} s", flush=True)
    cpath = os.path.join(out, "config-synth.json")
    cs = read(cpath)
    cs["analysis"]["reports"]["contention"]["devices"] = ["dm-0", "vdb"]      # the synthetic data has no vda
    json.dump(cs, open(cpath, "w"), indent=1)
    c = ["--config", cpath]
    work = os.path.join(out, "work")
    common = ["--raw", os.path.join(out, "raw"), "--runner", os.path.join(out, "runner"),
              "--hosts", os.path.join(out, "hosts.json"), "--capacity-dir", out, "--work", work]
    reps = ["--reps", str(args.reps)]
    ds = lambda xs: [str(d) for d in xs]                                   # noqa: E731
    train = sorted(set(dr["burn_in"]) | set(dr["curve"]) | {dr["reference"]})
    test = sorted(dr["test"])

    run(KT + ["ingest", *c, *common, "--days", *ds(train)], log)
    r = run(KT + ["ingest", *c, *common, "--days", *ds(train + [test[0]])], log, expect_fail=True)
    record("A1 sealed: a test day before the freeze", r.returncode != 0 and "before `kt freeze`" in r.stdout,
           rc=r.returncode, said=r.stdout.strip().splitlines()[-1:])
    run(KT + ["power", *c, "--work", work], log)
    run(KT + ["choose", *c, "--work", work, *reps], log)
    run(KT + ["freeze", *c, "--work", work, *reps], log)
    r = run(KT + ["ingest", *c, *common, "--days", *ds(train + test + [fday])], log, expect_fail=True)
    record("A2 sealed: the fault day before the verdict", r.returncode != 0 and "stay sealed until `kt verdict`" in r.stdout,
           rc=r.returncode, said=r.stdout.strip().splitlines()[-1:])
    run(KT + ["ingest", *c, *common, "--days", *ds(train + test)], log)
    run(KT + ["verdict", *c, "--work", work, "--days", *ds(test), *reps], log)
    run(KT + ["ingest", *c, *common, "--days", *ds(train + test + [fday])], log)
    fl = os.path.join(out, "faults", "faults.jsonl")
    run(KT + ["faults", *c, "--work", work, "--faults-log", fl], log)
    run(KT + ["attribution", *c, "--work", work], log)
    run(KT + ["reports", *c, "--work", work, "--raw", os.path.join(out, "raw"), "--faults-log", fl, *reps], log)
    run(KT + ["report", *c, "--work", work, "--out", os.path.join(out, "REPORT.md")], log)
    check_a(out, work, cs, dr)


def check_a(out, work, cs, dr):
    st = lambda n: read(os.path.join(work, "stages", f"{n}.json"))       # noqa: E731
    a = cs["analysis"]
    pw = st("power")
    record("A3 power: reference mode, 3 training + 4 test days, a design probability per field",
           pw.get("mode") == "reference" and pw.get("train_days") == 3 and pw.get("test_days") == 4
           and all("design_pass_prob" in v for v in pw["fields"].values()) and pw["fields"],
           fields=len(pw["fields"]), train=pw.get("train_days"), test=pw.get("test_days"))
    model = read(os.path.join(work, "frozen", "model.json"))
    fm = model["arms"]["dedicated"]
    want_fields = set(a["cusum_fields"]) | set(a["report_only_fields"])
    variants = {f: fm[f]["variant"] for f in fm}
    knees = {f: fm[f].get("knee") for f in fm}
    record("A4 freeze: the nine CUSUM fields and LINK, fixed variants (peer for F2 F3 F7 D7), no knee",
           set(fm) == want_fields and all(variants[f] == "peer" for f in ("F2", "F3", "F7", "D7"))
           and all(variants[f] not in (None, "peer") for f in want_fields - {"F2", "F3", "F7", "D7"})
           and not any(knees.values()),
           variants=variants, knees={k: v for k, v in knees.items() if v})
    v = st("verdict")
    ar = v["arms"]["dedicated"]
    det_ok, lines = True, set()
    for fid, r in ar["fields"].items():
        for p in r["parts"].values():
            d = p.get("detection") or {}
            if d.get("status") not in (None, "n/a"):
                lines |= set(d.get("other_lines", {}))
                det_ok &= set(d.get("other_lines", {})) == {"120"}
    record("A5 verdict: test days 7-10, every field judged, detection with the 2-minute line beside",
           v["test_days"] == sorted(dr["test"]) and set(ar["fields"]) == want_fields and det_ok and lines == {"120"},
           test_days=v["test_days"], verdicts={f: r["verdict"] for f, r in ar["fields"].items()},
           resources=ar.get("resources"))
    f = st("faults")
    eps = f["episodes"]
    tab = [(e["fault"], e["level_pct"], e["node"]) for e in cs["faults"]["episodes"]]
    got = [(e["fault"], e["level_pct"], e["node"]) for e in eps if e["arm"] == "dedicated"]
    slowed = {e["fault"] for e in eps if "slowed" in e}
    slowed_true = all(e["slowed"].get("slowed") is True for e in eps if "slowed" in e)   # synthetic latency rises
    s = f["summary"]["dedicated"]
    record("A6 faults: the 22-episode table on day 11, slowed-node gate on disk delay and memory, both loads judged",
           got == tab and slowed == {"ddelay", "mem"} and slowed_true and "summary_ungated" in f and "td_summary" in f
           and {"net:F11", "net:LINKR", "ddelay:F7", "cpu:F3", "cpu_large:F3"} <= set(s)
           and not any(k.startswith(("mem:", "disk:")) for k in s)
           and set(map(str, s["cpu_large:F3"]["levels"])) == {"60"}
           and all(set(map(str, s[k]["levels"])) == {"60", "85"} for k in ("net:F11", "net:LINKR", "ddelay:F7", "cpu:F3")),
           episodes=len(got), slowed_all_true=slowed_true, summary={k: x["status"] for k, x in s.items()})
    fin = st("final")
    h = fin["arms"]["dedicated"]["hypotheses"]
    record("A7 final: H-NET and H-DISK decided (synthetic values are not results)",
           set(h) == {"H-NET", "H-DISK"} and all(x["status"] in ("confirmed", "not confirmed") for x in h.values()),
           hypotheses={k: x["status"] for k, x in h.items()})
    att = st("attribution")
    cm = att["confusion"]["dedicated"]
    record("A8 attribution: every fault type scored, LINK not a component",
           set(cm) == {"net", "ddelay", "disk", "cpu", "cpu_large", "mem"}
           and "LINK" not in sum(att["resources"].values(), []),
           confusion={k: {kk: x[kk] for kk in ("episodes", "undetected", "correct")} for k, x in cm.items()})
    rp = st("reports")
    record("A9 reports: exploratory CPU (labelled), knee variants, burn-in days 2-3, hourly F3 correlation, contention split",
           rp["exploratory_cpu"]["label"].startswith("EXPLORATORY") and rp["exploratory_cpu"]["max_bin"] == 5
           and set(rp["knee_variants"]["arms"]["dedicated"]) == {"F3", "F7"}
           and rp["burn_in"].get("days") == sorted(dr["burn_in"])
           and len(rp["contention"]["episodes"]) == 4 and all(e["base"] and e["fault"] for e in rp["contention"]["episodes"]),
           burn_in=rp["burn_in"].get("days"), contention=len(rp["contention"]["episodes"]))
    text = open(os.path.join(out, "REPORT.md"), encoding="utf-8").read()
    need = ("## Hypotheses (A10 section 4)", "## Real faults without the slowed-node gate", "## Real-fault T_D per episode",
            "## Attribution (A10 section 6", "## Reports beside the verdict", "EXPLORATORY")
    record("A10 report: the A10 sections are present", all(x in text for x in need),
           missing=[x for x in need if x not in text], bytes=len(text))


# ======================================================================================= part B: fault runner
def part_b(out, args, log, synth_out):
    cfg = yaml.safe_load(open(ROOT / "config" / "confirm.yaml", encoding="utf-8"))
    bdir = os.path.join(out, "partB")
    cdir = os.path.join(bdir, "config")
    os.makedirs(cdir, exist_ok=True)
    man = os.path.join(bdir, "CODE_MANIFEST.sha256")
    c2 = copy.deepcopy(cfg)
    c2["paths"]["results"] = os.path.join(bdir, "results")
    c2["paths"]["data"] = os.path.join(bdir, "data")
    c2["faults"]["code_manifest"] = man
    cpath = os.path.join(cdir, "confirm.yaml")                # same basename: echoed remote paths are the real ones
    yaml.safe_dump(c2, open(cpath, "w"), sort_keys=False)
    hosts = os.path.join(bdir, "hosts.json")
    nodes = cfg["arms"]["dedicated"]["nodes"]
    json.dump({**{n: f"127.0.0.{10 + i}" for i, n in enumerate(nodes)}, "w1": "127.0.0.2", "c0": "127.0.0.3"},
              open(hosts, "w"), indent=1)
    res = c2["paths"]["results"]
    fl = os.path.join(res, "faults", "faults.jsonl")

    run([PY, ROOT / "bin" / "kt-probe", "contention", "--config", cpath, "--hosts", hosts, "--arm", "dedicated",
         "--dry-run"], log)
    pr = read(os.path.join(res, "probe-dedicated-contention.json"))
    targets = sorted({e["node"] for e in cfg["faults"]["episodes"] if e["fault"] == "disk"})
    record("B0 contention probe (dry): targets d04 d05, 25/50/75%, 60% load, 5 min; none measured so 75% flagged",
           sorted(pr["chosen"]) == targets and all(x["frac"] == 0.75 and x["flagged"] for x in pr["chosen"].values()),
           chosen=pr["chosen"], settings=pr.get("settings"))

    # B1: the manifest
    run([PY, ROOT / "results" / "confirm" / "tools" / "code_manifest.py", "--out", man], log)
    lines = open(man, encoding="utf-8").read().splitlines()
    bad = man + ".bad"
    with open(bad, "w", encoding="utf-8") as f:
        for i, l in enumerate(lines):
            f.write(("0" * 64 + l[64:] if l.endswith("  bin/kt-faults") else l) + "\n")
    c3 = copy.deepcopy(c2)
    c3["faults"]["code_manifest"] = bad
    cbad = os.path.join(bdir, "config-bad", "confirm.yaml")
    os.makedirs(os.path.dirname(cbad), exist_ok=True)
    yaml.safe_dump(c3, open(cbad, "w"), sort_keys=False)
    r = run([PY, ROOT / "bin" / "kt-faults", "--config", cbad, "run", "--hosts", hosts, "--work",
             os.path.join(synth_out, "work"), "--dry-run", "--speed", str(args.speed)], log, expect_fail=True)
    ok_bad = r.returncode == 2 and "REFUSING TO START" in r.stdout and "bin/kt-faults" in r.stdout
    r = run([PY, ROOT / "results" / "confirm" / "tools" / "code_manifest.py", "--check", man], log, expect_fail=True)
    record("B1 manifest: this tree matches; a changed hash is refused (exit 2) before anything runs",
           ok_bad and r.returncode == 0 and len(lines) > 30, files=len(lines))

    def faults_run(tag, gate_cmd, extra=(), speed=None):
        if os.path.exists(fl):
            os.replace(fl, fl + f".{tag}-before")
        t = time.time()
        r = run([PY, ROOT / "bin" / "kt-faults", "--config", cpath, "run", "--hosts", hosts, "--work",
                 os.path.join(synth_out, "work"), "--dry-run", "--speed", str(speed or args.speed), *extra], log,
                env={"KT_GATE_CMD": gate_cmd})
        recs = jsonl(fl)
        os.replace(fl, fl + f".{tag}")
        return r, recs, time.time() - t

    # B2: the 22 episodes with a gate that passes
    r, recs, secs = faults_run("pass", "true")
    eps = [x for x in recs if x.get("event") == "episode"]
    tab = [(e["fault"], e["level_pct"], e["node"]) for e in cfg["faults"]["episodes"]]
    got = [(e["fault"], e["level_pct"], e["node"]) for e in eps]
    want_params = {"cpu": ["50", "200", "2"], "cpu_large": ["100", "200", "2"], "mem": ["300", "64"],
                   "disk": ["0.75", "4k", "4"], "ddelay": ["1"]}
    params_ok = all(e["params"] == want_params.get(e["fault"]) for e in eps if e["fault"] != "net")
    outs = [e.get("client_output", "") for e in eps]
    out_ok = all(o.endswith(f"/runner/dedicated/stress/d11-s{9000 + e['n']:03d}.out") for o, e in zip(outs, eps))
    dm = r.stdout.count("sudo env KT_FAULT_MAX_S=1500 ")
    starts = [l for l in r.stdout.splitlines() if "kt-fault.sh" in l and " start" in l and "[dry-run]" in l]
    # never short; late by at most the nominal tolerance or 0.25 s of wall time (scheduling jitter: at 600x, 10% of
    # the baseline is 50 ms of wall time; the first cbf5b78 run failed on episode 22 at 0.15 s late)
    def on_time(dt_wall, nominal_s, tol):
        x = dt_wall * args.speed
        return x > nominal_s * (1 - tol) and x - nominal_s < max(tol * nominal_s, 0.25 * args.speed)
    timing = all(on_time(e["fault_end"] - e["fault_start"], 900, 0.05)
                 and on_time(e["fault_start"] - e["baseline_start"], 300, 0.1) for e in eps)
    rec_long = all((e["recovery_end"] - e["fault_end"]) * args.speed > 850 for e in eps if e["fault"] == "mem")
    runner_cfg = "kt-runner --config /opt/sigphi/killtest/config/confirm.yaml hold --arm dedicated" in r.stdout
    seq = all(f"--seq {9000 + e['n']}" in r.stdout for e in eps)
    record("B2 runner: 22 episodes in the table's order on day 11, A10 sizes, 15-min faults, dead-man 1500 s, "
           "per-episode output (episode 1's file checked after episode 2), the run's config passed on",
           got == tab and all(e["day"] == 11 for e in eps) and params_ok and out_ok and len(starts) == 22
           and dm >= 3 * 22 and timing and rec_long and runner_cfg and seq
           and "episode 1's client output is still there" in r.stdout
           and not any(e.get("gate_flagged") or e.get("gate_crashed") for e in eps),
           episodes=len(eps), order_ok=got == tab, params_ok=params_ok, outputs_ok=out_ok, fault_starts=len(starts),
           dead_man_calls=dm, timing_ok=timing, mem_recovery_15min=rec_long, runner_config=runner_cfg,
           wall_s=round(secs))

    # B3: the real gate command against unreachable collectors -> crashes, logged, 3 in a row -> gate_crashed
    synth_cfg = os.path.join(synth_out, "config-synth.json")
    gate = " ".join(shlex.quote(str(x)) for x in KT + [
        "--config", synth_cfg, "gate", "--work", os.path.join(synth_out, "work"), "--arm", "dedicated",
        "--hosts", hosts, "--seconds", "900", "--target", "d06"])
    # a real gate run takes about a second, so the 15-minute timeout must stay long against it: --gate-speed (20x:
    # 45 s of wall time for 3 crashes at a 1.5-s poll), not --speed (600x would leave 1.5 s)
    r, recs, secs = faults_run("crash", gate, ("--from", "21"), speed=args.gate_speed)
    eps = [x for x in recs if x.get("event") == "episode"]
    cr = [x for x in recs if x.get("event") == "gate_crash"]
    gf = gate_flags(fl + ".crash", 11)
    record("B3 gate crash: the real `kt gate` fails (no collectors), each crash logged with exit code and reason, "
           "after 3 in a row the episode starts flagged gate_crashed, never gate_flagged; the report lists each "
           "flagged episode with its gate-crash count (3)",
           [(x["n"], x["flag"], x["gate_crashes"]) for x in gf["flagged"]] == [(21, "gate_crashed", 3),
                                                                             (22, "gate_crashed", 3)]
           and gf["crashes_total"] == 6 and gf["crashes_unflagged"] == 0 and len(eps) == 2 and all(e.get("gate_crashed") and not e.get("gate_flagged") and e.get("gate_crash_rc") not in (0, 3)
                                 and e.get("gate_crash_reason") for e in eps)
           and len(cr) == 6 and [x["consecutive"] for x in cr] == [1, 2, 3, 1, 2, 3]
           and all(x["rc"] not in (0, 3) and x["stderr_tail"] for x in cr),
           episodes=[(e["n"], e["fault"], e["node"], e.get("gate_crash_rc")) for e in eps], crashes=len(cr),
           report_gate_flags=[(x["n"], x["flag"], x["gate_crashes"]) for x in gf["flagged"]],
           reason=(cr[0]["stderr_tail"].strip().splitlines() or [""])[-1][:200] if cr else None)

    # B4: a gate that never passes -> timeout after gate_timeout_s, flagged
    r, recs, secs = faults_run("timeout", "sh -c 'exit 3'", ("--from", "22"))
    eps = [x for x in recs if x.get("event") == "episode"]
    gf = gate_flags(fl + ".timeout", 11)
    record("B4 gate timeout: phi never below 1 -> starts after 15 min, flagged gate_flagged (no crash records); "
           "the report lists it with 0 gate crashes",
           [(x["n"], x["flag"], x["gate_crashes"]) for x in gf["flagged"]] == [(22, "gate_flagged", 0)]
           and len(eps) == 1 and eps[0].get("gate_flagged") and not eps[0].get("gate_crashed")
           and abs(eps[0]["gate_wait_s"] * args.speed - 900) < 120
           and not any(x.get("event") == "gate_crash" for x in recs),
           gate_wait_s_scaled=round(eps[0]["gate_wait_s"] * args.speed) if eps else None)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--scale", type=float, default=0.2)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--noise", type=float, default=0.06)
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--speed", type=float, default=600.0)
    ap.add_argument("--gate-speed", type=float, default=20.0, help="B3's speed (real gate runs take real seconds)")
    ap.add_argument("--part", choices=["A", "B", "AB"], default="AB")
    a = ap.parse_args(argv)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    log = os.path.join(out, "dryrun.log")
    t = time.time()
    if "A" in a.part:
        part_a(out, a, log)
    if "B" in a.part:
        part_b(out, a, log, out)
    ok = all(x["pass"] for x in RES.values())
    from ktlib.preflight import code_hash
    rep = {"time": time.time(), "wall_s": round(time.time() - t), "args": {k: v for k, v in vars(a).items() if k != "out"},
           "code_hash": code_hash(), "git": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                                                           cwd=ROOT).stdout.strip(),
           "results": RES, "all_pass": ok}
    p = ROOT / "results" / "confirm" / "repro" / f"wp9-dryrun{'' if a.part == 'AB' else '-' + a.part}.json"
    p.write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
    print(f"ALL {'PASS' if ok else 'FAIL'} in {time.time() - t:.0f} s: {p}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
