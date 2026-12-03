#!/usr/bin/env python3
"""EXPLORE-15 (killtest/results/confirm/explore/PLAN-14-16.md §4, Part B): the learning mode as built.
Exploratory, decides nothing. ktlib, the frozen model, the stage files, the configs and the archive are read only; the
Java core is run as it stands at the repository head (no source change).

    killtest/.venv/bin/python sigphi/tests/x15_learning.py model  --out sigphi/tests/out/explore-15
    killtest/.venv/bin/python sigphi/tests/x15_learning.py run    --out sigphi/tests/out/explore-15     (detached, ~75 min)
    killtest/.venv/bin/python sigphi/tests/x15_learning.py report --out sigphi/tests/out/explore-15

model   The derived copy of work/frozen/model.json: arm `dedicated` keeps the F7, F11 and LINKR entries only, and every
        unit's `h` becomes k ln 10 with k = 166.3 (F11, EXPLORE-11 V1), 41.4 (LINKR, EXPLORE-11 V1) and A0's pooled k
        for F7 (read from tables/x14_summary.json: 183.3). Nothing else in the file changes. Its SHA-256 is recorded;
        the registered model's hash is checked before and after.
run     `java -Xmx10g -jar sigphi-core-0.1.0.jar replay-raw --core`, days 7-10 with fault day 11, 6 threads, one
        replay after the other. `--config` is work/config.json, the frozen JSON rendering of config/confirm.yaml that
        the 31 October runs passed (the program reads JSON only); its content is checked equal to the YAML first:
          repl          the registered model, frozen setting        -> must give the 31 October check (2,503 alarms on
                        days 7-10 over 108 units, per field as LOG.md records them) or the stage stops
          comp          the derived model, frozen setting (the comparator)
          L-<tau>-<dr>  the derived model, --learn --tau-s <tau> --drift-rate <dr>           tau 3600, 21600; dr 0.05, 0.2
          R-<tau>-<dr>  the same with --rebase --t-rebase-s 1200 (n_min 30, n_bin 6: the core's defaults)
        The comparator is cross-checked against EXPLORE-14's own continuous run (x14_summary.json: F11 V1 and F7 A0,
        days 7-10 onsets and the eight claimed faults' continuous detection times) before any learning run is started.
report  Reads the per-unit CSVs and summary.json of every run. Fixed before the first run:
        - Units: the program writes node units (F7, F11 on d01-d06) from the first monitor's core (d01) and each link
          unit (LINKR m>t) from its own monitor's core; counters come from all six cores.
        - Alarm: the CSV's `alarm` column (phi >= k while armed; re-arm below k - 1). Days 7-10 by the `day` column.
        - State S of a unit after a row: rebuilt from phi and k with the same rule.
        - Offset of a unit's row (the live baseline's offset of the row's bin, before that row's learning): for F7
          e_raw(comp) - e_raw(run); for F11 and LINKR ln(e_raw(run) / e_raw(comp)); rows joined on g.
        - Step at a row: the offset at the unit's next row in the same bin less the offset at this row.
        - Detection on day 11 (the core's CUSUM runs continuously from day 7): `suspected at onset` if the unit is in S
          after its last row ending at or before the fault start; otherwise T_D = end of the first row with an alarm
          and end > fault start, less the fault start, if that is within the fault and within the 900 s censoring.
        - Time to trust: from the fault's end to the end of the first row that leaves the unit re-armed.
        - Offset movement inside a fault window, per bin: the offset at the first row of that bin starting at or after
          the fault's end (else after the last row inside) less the offset at the first row of that bin ending after
          the fault's start. Reported for the bin with most rows in the window, and the largest |movement| over bins.
          CHANGED after the first report run (disclosed in EXPLORE-15.md): the end point is the bin's last row inside
          the window, because the bin's next row can lie long after the fault (in episodes 1 and 11 it came after the
          re-baselining 346-400 s after the fault's end, so the first table put that shift "inside the fault"). The
          first definition's values stay in summary.json as `move_to_next`; the first report is kept as report-run1.md.
        - Gate check: steps at rows after which the unit itself is in S (all 42 units), and after which the target's
          Phi_slow (F7, F11, LINKR d01>t) is S in monitor d01's core; a step explained by a re-baselining record of
          that monitor and target adopting the field between the two rows is counted apart.
        - For information only (no threshold is chosen from it): per unit the largest phi on days 7-10 and the
          excursions of the path as run at k = 3, 10, 20 and 50 (per field, and F7's on d01).
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import hashlib
import json
import math
import os
import resource
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CONF = os.path.join(ROOT, "killtest", "results", "confirm")
WORK = os.path.join(CONF, "work")
MODEL = os.path.join(WORK, "frozen", "model.json")
MODEL_SHA = os.path.join(WORK, "frozen", "model.sha256")
CONFIG_YAML = os.path.join(ROOT, "killtest", "config", "confirm.yaml")
# The Java program reads its configuration as JSON (Config.java); the 31 October runs passed the frozen rendering
# work/config.json (sigphi/LOG.md, 30 October). It is checked equal in content to confirm.yaml before every run stage.
CONFIG = os.path.join(WORK, "config.json")
JAR = os.path.join(ROOT, "sigphi", "core", "target", "sigphi-core-0.1.0.jar")
TABLES = os.path.join(CONF, "explore", "tables")
OLD_FROZEN = os.path.join(ROOT, "sigphi", "tests", "out", "core-frozen2")     # the 31 October run's outputs, if still there
LN10 = math.log(10.0)
ARM = "dedicated"
NODES = ["d01", "d02", "d03", "d04", "d05", "d06"]
TEST, FAULT = [7, 8, 9, 10], 11
FIELDS = ["F11", "LINKR", "F7"]
K_X11 = {"F11": 166.3, "LINKR": 41.4}            # EXPLORE-11 V1
NET_EPS, DDELAY_EPS = [1, 5, 11, 14], [2, 7, 12, 16]
CLAIMED = {**{n: "F11" for n in NET_EPS}, **{n: "F7" for n in DDELAY_EPS}}
# the 31 October archive check 2 (sigphi/LOG.md, step 3): alarms on days 7-10 per field, 2,503 over 108 units
EXPECT_REPL = {"F2": 87, "F3": 70, "F4": 30, "F5": 133, "F7": 95, "D7": 104, "F10": 0, "F11": 518, "LINKR": 579, "LINK": 887}
EXPECT_REPL_TOTAL, EXPECT_REPL_UNITS = 2503, 108
GRID = [(3600, 0.05), (3600, 0.2), (21600, 0.05), (21600, 0.2)]
T_REBASE_S = 1200
INFO_K = [3.0, 10.0, 20.0, 50.0]
EPS_STEP = 1e-9


def run_names():
    names = [("repl", "registered", [])]
    names.append(("comp", "derived", []))
    for tau, dr in GRID:
        names.append((f"L-{tau}-{dr:g}", "derived", ["--learn", "--tau-s", str(tau), "--drift-rate", f"{dr:g}"]))
    for tau, dr in GRID:
        names.append((f"R-{tau}-{dr:g}", "derived", ["--learn", "--tau-s", str(tau), "--drift-rate", f"{dr:g}",
                                                     "--rebase", "--t-rebase-s", str(T_REBASE_S)]))
    return names


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc(t):
    return dt.datetime.fromtimestamp(float(t), dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def log(msg):
    print(f"{now()} {msg}", flush=True)


def config_equal():
    sys.path.insert(0, os.path.join(ROOT, "killtest"))
    from ktlib import config as KC
    y = json.loads(json.dumps(KC.load(CONFIG_YAML)))
    j = json.load(open(CONFIG))
    if y != j:
        raise SystemExit("STOP: work/config.json differs in content from config/confirm.yaml")
    return sha256(CONFIG)


def registered_hash_ok():
    want = open(MODEL_SHA).read().split()[0]
    got = sha256(MODEL)
    if got != want:
        raise SystemExit(f"STOP: the registered model's hash differs: {got} vs {want}")
    return got


# ====================================================================================================== model
def stage_model(out):
    os.makedirs(out, exist_ok=True)
    reg = registered_hash_ok()
    x14 = json.load(open(os.path.join(TABLES, "x14_summary.json")))
    k = dict(K_X11)
    k["F7"] = float(x14["A0"]["k_pooled"])
    assert x14["replication"]["x11_k"]["F11/V1"] == K_X11["F11"] and x14["replication"]["x11_k"]["LINKR/V1"] == K_X11["LINKR"]
    text = open(MODEL, encoding="utf-8").read()
    assert "NaN" not in text
    m = json.loads(text)
    arm = m["arms"][ARM]
    kept = {fid: arm[fid] for fid in arm if fid in FIELDS}
    assert sorted(kept) == sorted(FIELDS)
    units, old_k = {}, {}
    for fid, entry in kept.items():
        assert len(entry["parts"]) == 1
        for part in entry["parts"].values():
            for u, unit in part["units"].items():
                old_k.setdefault(fid, {})[u] = unit["model"]["h"] / LN10
                unit["model"]["h"] = k[fid] * LN10
            units[fid] = len(part["units"])
    m["arms"][ARM] = kept
    path = os.path.join(out, "model-derived.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(m, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    info = {"written": now(), "path": os.path.relpath(path, ROOT), "sha256": sha256(path), "registered_sha256": reg,
            "k": k, "h": {f: k[f] * LN10 for f in k}, "units": units, "fields_removed": [f for f in arm if f not in FIELDS],
            "frozen_k_range": {f: [min(v.values()), max(v.values())] for f, v in old_k.items()},
            "x14_summary_sha256": sha256(os.path.join(TABLES, "x14_summary.json"))}
    assert registered_hash_ok() == reg
    with open(os.path.join(out, "model-derived.info.json"), "w") as fh:
        json.dump(info, fh, indent=1)
    log(f"derived model {info['path']} sha256 {info['sha256']} k {k} units {units}; registered model unchanged ({reg})")


# ====================================================================================================== run
def java_replay(name, model, extra, out):
    rd = os.path.join(out, name)
    if os.path.exists(os.path.join(rd, "summary.json")) and os.path.exists(os.path.join(rd, "run.json")):
        log(f"run {name}: already done, kept")
        return json.load(open(os.path.join(rd, "run.json")))
    os.makedirs(rd, exist_ok=True)
    cmd = ["java", "-Xmx10g", "-jar", JAR, "replay-raw", "--raw", os.path.join(CONF, "raw"), "--runner", os.path.join(CONF, "runner"),
           "--hosts", os.path.join(CONF, "hosts.json"), "--model", model, "--config", CONFIG, "--out", rd,
           "--days", ",".join(map(str, TEST)), "--fault-day", str(FAULT), "--arm", ARM, "--core", "--threads", "6"] + extra
    log(f"run {name}: {' '.join(os.path.relpath(c, ROOT) if c.startswith(ROOT) else c for c in cmd)}")
    t0 = time.time()
    hwm = 0
    with open(os.path.join(rd, "java.log"), "w") as lf:
        p = subprocess.Popen(cmd, cwd=ROOT, stdout=lf, stderr=subprocess.STDOUT)
        while p.poll() is None:
            try:
                for line in open(f"/proc/{p.pid}/status"):
                    if line.startswith("VmHWM:"):
                        hwm = max(hwm, int(line.split()[1]))
            except OSError:
                pass
            time.sleep(2.0)
    rec = {"name": name, "rc": p.returncode, "seconds": time.time() - t0, "peak_rss_mb": hwm / 1024.0, "extra": extra,
           "model": os.path.relpath(model, ROOT), "model_sha256": sha256(model), "jar_sha256": sha256(JAR), "ended": now()}
    log(f"run {name}: rc={p.returncode} {rec['seconds']:.0f} s, peak resident {rec['peak_rss_mb']:.0f} MB")
    if p.returncode != 0:
        raise SystemExit(f"STOP: run {name} failed (rc {p.returncode}); see {rd}/java.log")
    with open(os.path.join(rd, "run.json"), "w") as fh:
        json.dump(rec, fh, indent=1)
    return rec


def unit_file(rd, fid, unit):
    return os.path.join(rd, "units", f"{fid}__{fid}__{unit.replace('>', '-')}.csv.gz")


def count_alarms_all(rd):
    """Alarms on days 7-10 per field over every unit file of a run (no pandas: the run stage stays light)."""
    per_field, units = {}, 0
    ud = os.path.join(rd, "units")
    for fn in sorted(os.listdir(ud)):
        fid = fn.split("__")[0]
        units += 1
        with gzip.open(os.path.join(ud, fn), "rt") as fh:
            head = fh.readline().rstrip("\n").split(",")
            i_day, i_al = head.index("day"), head.index("alarm")
            n = 0
            for line in fh:
                c = line.rstrip("\n").split(",")
                if c[i_al] == "1" and c[i_day] in ("7", "8", "9", "10"):
                    n += 1
        per_field[fid] = per_field.get(fid, 0) + n
    return per_field, units


def check_replication(out):
    rd = os.path.join(out, "repl")
    per_field, units = count_alarms_all(rd)
    total = sum(per_field.values())
    res = {"per_field": per_field, "units": units, "total": total, "expected": EXPECT_REPL, "expected_total": EXPECT_REPL_TOTAL,
           "ok": per_field == EXPECT_REPL and total == EXPECT_REPL_TOTAL and units == EXPECT_REPL_UNITS}
    # the 31 October run's own per-unit files, if still on this disk: content equal file by file
    if os.path.isdir(os.path.join(OLD_FROZEN, "units")):
        a, b = os.path.join(rd, "units"), os.path.join(OLD_FROZEN, "units")
        names = sorted(set(os.listdir(a)) | set(os.listdir(b)))
        differ = [n for n in names if not (os.path.exists(os.path.join(a, n)) and os.path.exists(os.path.join(b, n))
                                           and gzip.open(os.path.join(a, n)).read() == gzip.open(os.path.join(b, n)).read())]
        res["old_run_units_compared"] = len(names)
        res["old_run_units_differing"] = differ
        res["ok"] = res["ok"] and not differ
    with open(os.path.join(out, "replication.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    log(f"replication: units {units}, alarms days 7-10 {total} (expected {EXPECT_REPL_TOTAL}), per field {per_field}; "
        f"31 October per-unit files: {res.get('old_run_units_compared', 'not present')} compared, "
        f"{len(res.get('old_run_units_differing', []))} differing -> {'OK' if res['ok'] else 'FAILED'}")
    if not res["ok"]:
        raise SystemExit("STOP: replication failed (PLAN §2, session rule 4); nothing else is run")
    return res


def stage_run(out):
    reg = registered_hash_ok()
    cfg_sha = config_equal()
    log(f"config: work/config.json (sha256 {cfg_sha}) equals config/confirm.yaml in content")
    derived = os.path.join(out, "model-derived.json")
    info = json.load(open(os.path.join(out, "model-derived.info.json")))
    assert sha256(derived) == info["sha256"]
    head = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", ROOT, "status", "--porcelain", "--", "sigphi/core"], capture_output=True, text=True).stdout.strip()
    log(f"head {head}; sigphi/core working tree {'clean' if not dirty else 'DIRTY: ' + dirty}; jar sha256 {sha256(JAR)}")
    if dirty:
        raise SystemExit("STOP: sigphi/core differs from the head")
    recs = []
    for name, which, extra in run_names():
        recs.append(java_replay(name, MODEL if which == "registered" else derived, extra, out))
        if name == "repl":
            check_replication(out)
        if name == "comp":
            r = subprocess.run([sys.executable, os.path.abspath(__file__), "crosscheck", "--out", out])
            if r.returncode != 0:
                raise SystemExit("STOP: the comparator does not reproduce EXPLORE-14's continuous run; nothing else is run")
    assert registered_hash_ok() == reg and sha256(derived) == info["sha256"]
    with open(os.path.join(out, "runs.json"), "w") as fh:
        json.dump({"head": head, "jar_sha256": sha256(JAR), "config_sha256": cfg_sha, "runs": recs}, fh, indent=1)
    log("all runs done")


# ====================================================================================================== reading a run
def load_run(out, name):
    import numpy as np
    import pandas as pd
    rd = os.path.join(out, name)
    summ = json.load(open(os.path.join(rd, "summary.json")))
    units = {}
    for fid in FIELDS:
        us = summ["fields"][f"{fid}/{fid}"]["units"]
        for u in sorted(us):
            df = pd.read_csv(unit_file(rd, fid, u))
            x = {c: df[c].to_numpy() for c in ("g", "day", "bin", "valid", "e_raw", "e", "ell", "G", "phi", "alarm")}
            x["t"] = x["g"].astype(float) * 10.0
            x["k"] = float(us[u]["k"])
            assert np.all(np.diff(x["g"]) > 0)
            x["S"] = state(x["phi"], x["k"])
            units[(fid, u)] = x
    return {"name": name, "summary": summ, "units": units, "run": json.load(open(os.path.join(rd, "run.json")))}


def state(phi, k, hyst=1.0):
    """S after each row, by the core's rule (alarm at phi >= k while armed, re-arm below k - hysteresis)."""
    import numpy as np
    s = np.zeros(len(phi), dtype=bool)
    armed = True
    for i, p in enumerate(phi):
        if armed and p >= k:
            armed = False
        elif not armed and p < k - hyst:
            armed = True
        s[i] = not armed
    return s


def n_excursions(phi, k):
    armed, n = True, 0
    for p in phi:
        if armed and p >= k:
            armed = False
            n += 1
        elif not armed and p < k - 1.0:
            armed = True
    return n


def episodes():
    eps = [json.loads(l) for l in open(os.path.join(CONF, "faults", "faults.jsonl")) if l.strip()]
    return sorted([e for e in eps if e.get("event") == "episode" and e.get("arm") == ARM and e.get("fault_start")], key=lambda e: e["n"])


def detect(x, ep, censor=900.0):
    """Continuous-CUSUM detection of one unit in one episode (see the docstring)."""
    import numpy as np
    t, S, al = x["t"], x["S"], x["alarm"]
    fs, fe = ep["fault_start"], ep["fault_end"]
    pre = np.flatnonzero(t + 10.0 <= fs)
    at_onset = bool(len(pre) and S[pre[-1]])
    inw = (t + 10.0 > fs) & (t < fe)
    peak = float(x["phi"][inw].max()) if inw.any() else float("nan")
    td = None
    if not at_onset:
        hit = np.flatnonzero((al == 1) & (t + 10.0 > fs))
        if len(hit):
            v = float(t[hit[0]] + 10.0 - fs)
            if v <= fe - fs and v <= censor:
                td = v
    # time to trust: the first re-armed row at or after the fault's end, if the unit was in S at the fault's end
    last_in = np.flatnonzero(t < fe)
    trust = None
    susp_end = bool(len(last_in) and S[last_in[-1]])
    if susp_end:
        after = np.flatnonzero((t >= t[last_in[-1]]) & (~S))
        trust = float(t[after[0]] + 10.0 - fe) if len(after) else float("inf")
    return {"td": td, "at_onset": at_onset, "peak_phi": peak, "phi_at_onset": float(x["phi"][pre[-1]]) if len(pre) else 0.0,
            "suspected_at_end": susp_end, "trust_s": trust}


def offsets(x, c, cont):
    """The live offset of the row's bin before the row's learning, from the run's and the comparator's e_raw (joined on g)."""
    import numpy as np
    _, ia, ib = np.intersect1d(x["g"], c["g"], return_indices=True)
    off = np.full(len(x["g"]), np.nan)
    a, b = x["e_raw"][ia], c["e_raw"][ib]
    with np.errstate(divide="ignore", invalid="ignore"):
        v = (b - a) if cont else np.log(a / b)
    ok = np.isfinite(a) & np.isfinite(b) & np.isfinite(v)
    off[ia[ok]] = v[ok]
    return off


def steps_by_bin(x, off):
    """Per row: the offset at the unit's next observed row in the same bin less the offset at this row (NaN if none)."""
    import numpy as np
    step = np.full(len(off), np.nan)
    nxt = np.full(len(off), -1)
    for b in np.unique(x["bin"]):
        idx = np.flatnonzero((x["bin"] == b) & np.isfinite(off))
        if len(idx) > 1:
            step[idx[:-1]] = off[idx[1:]] - off[idx[:-1]]
            nxt[idx[:-1]] = idx[1:]
    return step, nxt


# ====================================================================================================== cross-check
def stage_crosscheck(out):
    """The comparator (Java core, derived model, frozen setting, continuous days 7-11) against EXPLORE-14's A2 uncapped run."""
    import numpy as np
    x14 = json.load(open(os.path.join(TABLES, "x14_summary.json")))
    comp = load_run(out, "comp")
    eps = {e["n"]: e for e in episodes()}
    mism, rows = [], []
    for fid, key in (("F11", "F11/V1"), ("F7", "F7/A0")):
        ref = x14["A2"][key]
        got = {u: int(((comp["units"][(fid, u)]["alarm"] == 1) & np.isin(comp["units"][(fid, u)]["day"], TEST)).sum()) for u in NODES}
        want = ref["healthy"]["unc"]["per_unit"]
        if got != {u: int(want[u]) for u in NODES}:
            mism.append(f"{fid} days 7-10 onsets {got} vs x14 {want}")
        # rows in S: x14's `suspected_rows` (its `suspected_s` is the clock span from onset to re-arm, (g_end - g_on) x 10 s,
        # which also counts an interval missing from the false-alarm set; the first run of this stage compared the seconds
        # and stopped on 12,680 against 12,690 for the same 1,268 rows)
        susp = int(sum(((comp["units"][(fid, u)]["S"]) & np.isin(comp["units"][(fid, u)]["day"], TEST)).sum() for u in NODES))
        if susp != int(ref["healthy"]["unc"]["suspected_rows"]):
            mism.append(f"{fid} days 7-10 suspected rows {susp} vs x14 {ref['healthy']['unc']['suspected_rows']}")
        rows.append((fid, sum(got.values()), susp))
        for n in (NET_EPS if fid == "F11" else DDELAY_EPS):
            d = detect(comp["units"][(fid, eps[n]["node"])], eps[n])
            r = ref["faults"][str(n)]["unc"]
            a, b = d["td"], r["td"]
            if (a is None) != (b is None) or (a is not None and abs(a - b) > 1e-6) or d["at_onset"] != bool(r["suspected_at_onset"]):
                mism.append(f"{fid} ep {n}: T_D {a} (at onset {d['at_onset']}) vs x14 {b} (suspected at onset {r['suspected_at_onset']})")
            rows.append((fid, n, a, b))
    res = {"mismatches": mism, "rows": rows}
    with open(os.path.join(out, "crosscheck.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    log(f"cross-check of the comparator against x14_summary.json (A2, uncapped continuous): {'OK' if not mism else 'MISMATCH ' + '; '.join(mism)}")
    return 0 if not mism else 1


# ====================================================================================================== report
def md_table(rows, cols):
    out = ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    return "\n".join(out)


def f(x, nd=3):
    if x is None:
        return "none"
    if isinstance(x, float):
        if math.isnan(x):
            return "n/a"
        if math.isinf(x):
            return "not by the end of day 11"
        return f"{x:.{nd}f}"
    return str(x)


def td_txt(d):
    if d["at_onset"]:
        return "suspected at onset"
    return "none" if d["td"] is None else f"{d['td']:.1f}"


def stage_report(out):
    import numpy as np
    t_start = time.time()
    reg = registered_hash_ok()
    info = json.load(open(os.path.join(out, "model-derived.info.json")))
    repl = json.load(open(os.path.join(out, "replication.json")))
    cross = json.load(open(os.path.join(out, "crosscheck.json")))
    runs_meta = json.load(open(os.path.join(out, "runs.json")))
    assert repl["ok"] and not cross["mismatches"]
    eps = episodes()
    EP = {e["n"]: e for e in eps}
    delta0 = None
    m = json.load(open(MODEL))
    for part in m["arms"][ARM]["F7"]["parts"].values():
        delta0 = float(next(iter(part["units"].values()))["model"]["delta0"])
    names = [n for n, _, _ in run_names() if n != "repl"]
    R = {n: load_run(out, n) for n in names}
    comp = R["comp"]
    unit_keys = list(comp["units"].keys())
    link_units = [u for (fid, u) in unit_keys if fid == "LINKR"]
    S = {"model": info, "replication": repl, "crosscheck_mismatches": cross["mismatches"], "head": runs_meta["head"],
         "jar_sha256": runs_meta["jar_sha256"], "delta0": delta0, "grid": GRID, "t_rebase_s": T_REBASE_S, "runs": {}}
    rep = ["# EXPLORE-15 (Part B): the learning mode as built — tables (exploratory, decides nothing)\n",
           f"Generated {now()} by `sigphi/tests/x15_learning.py report`. Head `{runs_meta['head'][:7]}`, jar SHA-256 `{runs_meta['jar_sha256'][:16]}…`; "
           f"derived model SHA-256 `{info['sha256']}`; registered model `{reg}` (unchanged).\n",
           "Node units (F7, F11) are those of monitor d01's core; each LINKR unit m>t is from monitor m's core; counters are from all six cores. "
           f"Run names: `comp` the derived model in the frozen setting; `L-<tau_s>-<drift_rate>` learning without re-baselining; `R-…` with `--rebase --t-rebase-s {T_REBASE_S}`.\n"]

    # ---------------------------------------------------------------- 0. runs
    rows = []
    for rm in runs_meta["runs"]:
        rows.append({"run": rm["name"], "seconds": f"{rm['seconds']:.0f}", "peak resident (MB)": f"{rm['peak_rss_mb']:.0f}",
                     "arguments after `--core --threads 6`": " ".join(rm["extra"]) or "(frozen setting)", "model": "registered" if rm["name"] == "repl" else "derived"})
    rep.append("## 0. Runs\n\n" + md_table(rows, ["run", "model", "arguments after `--core --threads 6`", "seconds", "peak resident (MB)"]) + "\n")
    rep.append(f"Replication (`repl`): {repl['units']} units, {repl['total']:,} alarms on days 7–10 (31 October: {EXPECT_REPL_TOTAL:,}); per field "
               + ", ".join(f"{k} {v}" for k, v in repl["per_field"].items()) + f". The 31 October run's per-unit files (`out/core-frozen2/units`): "
               f"{repl.get('old_run_units_compared', 'not present')} compared, {len(repl.get('old_run_units_differing', []))} differing in content.\n")
    rep.append("Cross-check of `comp` against EXPLORE-14's uncapped continuous run (`x14_summary.json`, A2: F11 V1 and F7 A0 — onsets per unit and suspected rows on days 7–10, "
               "the eight claimed faults' detection times): " + ("identical." if not cross["mismatches"] else "; ".join(cross["mismatches"])) + "\n")

    # ---------------------------------------------------------------- per run numbers
    def healthy(run):
        o = {}
        for fid in FIELDS:
            per_unit, per_day, susp, peak, exc, exc_u = {}, {d: 0 for d in TEST}, 0.0, {}, {k: 0 for k in INFO_K}, {}
            for (fx, u), x in run["units"].items():
                if fx != fid:
                    continue
                td = np.isin(x["day"], TEST)
                per_unit[u] = int(((x["alarm"] == 1) & td).sum())
                for d in TEST:
                    per_day[d] += int(((x["alarm"] == 1) & (x["day"] == d)).sum())
                susp += float((x["S"] & td).sum() * 10.0)
                peak[u] = float(x["phi"][td].max())
                for k in INFO_K:
                    c = n_excursions(x["phi"][td], k)
                    exc[k] += c
                    exc_u.setdefault(u, {})[str(k)] = c
            o[fid] = {"alarms": sum(per_unit.values()), "per_unit": per_unit, "per_day": per_day, "suspected_s": susp,
                      "exposure": int(sum(np.isfinite(x["ell"][np.isin(x["day"], TEST)]).sum() for (fx, u), x in run["units"].items() if fx == fid)),
                      "peak_phi": peak, "excursions_info": {str(k): v for k, v in exc.items()}, "excursions_info_per_unit": exc_u}
        return o

    def offsets_of(run):
        o = {}
        for key, x in run["units"].items():
            off = offsets(x, comp["units"][key], key[0] == "F7")
            step, nxt = steps_by_bin(x, off)
            o[key] = {"off": off, "step": step, "next": nxt}
        return o

    H = {n: healthy(R[n]) for n in names}
    OFF = {n: offsets_of(R[n]) for n in names if n != "comp"}

    # ---------------------------------------------------------------- 1. alarms on days 7-10
    rows = []
    for n in names:
        h = H[n]
        rows.append({"run": n, "F11 alarms": h["F11"]["alarms"], "F7 alarms": h["F7"]["alarms"],
                     "F7 per unit d01–d06": " / ".join(str(h["F7"]["per_unit"][u]) for u in NODES),
                     "LINKR alarms (30 links)": h["LINKR"]["alarms"],
                     "suspected time F11 / F7 / LINKR (s)": f"{h['F11']['suspected_s']:.0f} / {h['F7']['suspected_s']:.0f} / {h['LINKR']['suspected_s']:.0f}",
                     "Φ_slow onsets, days 7–11, per monitor d01–d06": " / ".join(str(R[n]["summary"]["counts"][mn]["slow_transitions_to_S"]) for mn in NODES)})
        S["runs"].setdefault(n, {})["healthy"] = h
        S["runs"][n]["slow_transitions_to_S"] = {mn: R[n]["summary"]["counts"][mn]["slow_transitions_to_S"] for mn in NODES}
    rep.append("## 1. Alarms on days 7–10\n\nk: F11 166.3, LINKR 41.4, F7 183.3 in every unit. Exposure (rows with evidence): F11 "
               f"{H['comp']['F11']['exposure']:,}, F7 {H['comp']['F7']['exposure']:,}, LINKR {H['comp']['LINKR']['exposure']:,} in `comp`.\n\n"
               + md_table(rows, ["run", "F11 alarms", "F7 alarms", "F7 per unit d01–d06", "LINKR alarms (30 links)", "suspected time F11 / F7 / LINKR (s)",
                                 "Φ_slow onsets, days 7–11, per monitor d01–d06"]) + "\n")
    rows = []
    for n in names:
        for fid in FIELDS:
            h = H[n][fid]
            if h["alarms"]:
                rows.append({"run": n, "field": fid, "per day 7 / 8 / 9 / 10": " / ".join(str(h["per_day"][d]) for d in TEST),
                             "units with alarms": ", ".join(f"{u} {c}" for u, c in h["per_unit"].items() if c)})
    rep.append("Where the alarms are:\n\n" + md_table(rows, ["run", "field", "per day 7 / 8 / 9 / 10", "units with alarms"]) + "\n")
    # information: the evidence paths as run
    rows = []
    for n in names:
        h = H[n]
        rows.append({"run": n,
                     "F7 largest φ, d01–d06": " / ".join(f"{h['F7']['peak_phi'][u]:.1f}" for u in NODES),
                     "F7 excursions at k = 3 / 10 / 20 / 50": " / ".join(str(h["F7"]["excursions_info"][str(k)]) for k in INFO_K),
                     "of them on d01": " / ".join(str(h["F7"]["excursions_info_per_unit"]["d01"][str(k)]) for k in INFO_K),
                     "F11 largest φ, d01–d06": " / ".join(f"{h['F11']['peak_phi'][u]:.1f}" for u in NODES),
                     "F11 excursions at k = 3 / 10 / 20 / 50": " / ".join(str(h["F11"]["excursions_info"][str(k)]) for k in INFO_K),
                     "LINKR largest φ (any link)": f"{max(h['LINKR']['peak_phi'].values()):.1f}",
                     "LINKR excursions at k = 3 / 10 / 20 / 50": " / ".join(str(h["LINKR"]["excursions_info"][str(k)]) for k in INFO_K)})
    rep.append("For information only — the evidence paths as run, days 7–10 (excursions of the φ path at other k with hysteresis k − 1; the learning gate and the "
               "re-baselining acted at the derived model's k, so these are not what a run at those k would give):\n\n"
               + md_table(rows, ["run", "F7 largest φ, d01–d06", "F7 excursions at k = 3 / 10 / 20 / 50", "of them on d01", "F11 largest φ, d01–d06",
                                 "F11 excursions at k = 3 / 10 / 20 / 50", "LINKR largest φ (any link)", "LINKR excursions at k = 3 / 10 / 20 / 50"]) + "\n")

    # ---------------------------------------------------------------- 2. day 11
    def day11(run):
        o = {}
        for ep in eps:
            node = ep["node"]
            rec = {"fault": ep["fault"], "load": ep["level_pct"], "node": node}
            for fid in ("F11", "F7"):
                rec[fid] = detect(run["units"][(fid, node)], ep)
            lk = {u: detect(run["units"][("LINKR", u)], ep) for u in link_units if u.endswith(">" + node)}
            tds = [d["td"] for d in lk.values() if d["td"] is not None]
            rec["LINKR"] = {"links": len(lk), "alarming": len(tds), "td_min": min(tds) if tds else None,
                            "at_onset": sum(1 for d in lk.values() if d["at_onset"])}
            cand = [rec[fid]["td"] for fid in ("F11", "F7") if rec[fid]["td"] is not None] + tds
            rec["any_td"] = min(cand) if cand else None
            o[ep["n"]] = rec
        return o

    D = {n: day11(R[n]) for n in names}
    for n in names:
        S["runs"][n]["day11"] = {str(k): v for k, v in D[n].items()}
    rows = []
    for n in names:
        row = {"run": n}
        for e in NET_EPS:
            row[f"ep {e} F11"] = td_txt(D[n][e]["F11"])
        for e in DDELAY_EPS:
            row[f"ep {e} F7"] = td_txt(D[n][e]["F7"])
        row["episodes with an alarm on the faulted node (of 22)"] = sum(1 for e in D[n] if D[n][e]["any_td"] is not None)
        rows.append(row)
    rep.append("## 2. Day 11: detection times (s), the CUSUM running continuously from day 7\n\n"
               + md_table(rows, ["run"] + [f"ep {e} F11" for e in NET_EPS] + [f"ep {e} F7" for e in DDELAY_EPS] + ["episodes with an alarm on the faulted node (of 22)"]) + "\n")
    rows = []
    for n in names:
        for e in NET_EPS + DDELAY_EPS:
            fid = CLAIMED[e]
            d = D[n][e][fid]
            rows.append({"run": n, "ep": e, "field": fid, "node": EP[e]["node"], "load %": EP[e]["level_pct"], "φ at onset": f"{d['phi_at_onset']:.1f}",
                         "peak φ in the fault": f"{d['peak_phi']:.1f}", "T_D (s)": td_txt(d),
                         "time to trust after the fault's end (s)": "not suspected at the end" if not d["suspected_at_end"] else f(d["trust_s"], 0)})
    rep.append("The eight claimed faults, the faulted unit:\n\n" + md_table(rows, ["run", "ep", "field", "node", "load %", "φ at onset", "peak φ in the fault", "T_D (s)",
                                                                                 "time to trust after the fault's end (s)"]) + "\n")
    rows = []
    for e in sorted(EP):
        row = {"ep": e, "fault": EP[e]["fault"], "load %": EP[e]["level_pct"], "node": EP[e]["node"]}
        for n in names:
            r = D[n][e]
            parts = []
            for fid in ("F11", "F7"):
                if r[fid]["at_onset"]:
                    parts.append(f"{fid} at onset")
                elif r[fid]["td"] is not None:
                    parts.append(f"{fid} {r[fid]['td']:.0f}")
            if r["LINKR"]["td_min"] is not None:
                parts.append(f"LINKR {r['LINKR']['td_min']:.0f} ({r['LINKR']['alarming']})")
            if r["LINKR"]["at_onset"]:
                parts.append(f"LINKR at onset ({r['LINKR']['at_onset']})")
            row[n] = "; ".join(parts) or "—"
        rows.append(row)
    rep.append("All 22 episodes, the faulted node's units (T_D in s; LINKR: the earliest of the links to the node, with the number of links alarming):\n\n"
               + md_table(rows, ["ep", "fault", "load %", "node"] + names) + "\n")

    # ---------------------------------------------------------------- 3. learning updates and offsets
    rows = []
    for n in names:
        if n == "comp":
            continue
        c = R[n]["summary"]["counts"]
        tot = [c[mn]["learn_updates"] for mn in NODES]
        byday = {d: [c[mn]["by_day"][str(d)]["learn_updates"] for mn in NODES] for d in TEST + [FAULT]}
        S["runs"][n]["learn_updates"] = {mn: {"total": c[mn]["learn_updates"], "by_day": {d: c[mn]["by_day"][str(d)]["learn_updates"] for d in TEST + [FAULT]}} for mn in NODES}
        rows.append({"run": n, "monitor d01": f"{tot[0]:,}", "other monitors (range)": f"{min(tot[1:]):,}–{max(tot[1:]):,}",
                     "d01 by day 7 / 8 / 9 / 10 / 11": " / ".join(f"{byday[d][0]:,}" for d in TEST + [FAULT])})
    rep.append("## 3. Learning updates and offsets\n\nLearning updates (one per field and interval whose step is not zero; a monitor has 12 node units and 5 link units):\n\n"
               + md_table(rows, ["run", "monitor d01", "other monitors (range)", "d01 by day 7 / 8 / 9 / 10 / 11"]) + "\n")
    rows = []
    for n in names:
        if n == "comp":
            continue
        o = {}
        for fid in FIELDS:
            mx, end10, capped, moved, nrows = 0.0, [], 0, 0, 0
            for key, x in R[n]["units"].items():
                if key[0] != fid:
                    continue
                off, step = OFF[n][key]["off"], OFF[n][key]["step"]
                td = np.isin(x["day"], TEST)
                if np.isfinite(off[td]).any():
                    mx = max(mx, float(np.nanmax(np.abs(off[td]))))
                for b in np.unique(x["bin"]):
                    idx = np.flatnonzero((x["bin"] == b) & np.isfinite(off) & td)
                    if len(idx):
                        end10.append(float(off[idx[-1]]))
                st = step[td & np.isfinite(step)]
                moved += int((np.abs(st) > EPS_STEP).sum())
                nrows += int(len(st))
                tau, dr = [(a, b) for a, b in GRID if n.endswith(f"-{a}-{b:g}")][0]
                capped += int((np.abs(st) >= dr * 10.0 / 3600.0 * (1 - 1e-6)).sum())
            o[fid] = {"max_abs_offset_days_7_10": mx, "offset_end_day_10_min": min(end10), "offset_end_day_10_max": max(end10),
                      "offset_end_day_10_median": float(np.median(end10)), "rows_with_a_step": moved, "rows_observed": nrows, "rows_at_the_drift_cap": capped}
        S["runs"][n]["offsets"] = o
        for fid in FIELDS:
            x = o[fid]
            rows.append({"run": n, "field": fid, "largest absolute offset on days 7–10": f"{x['max_abs_offset_days_7_10']:.3f}"
                         + (f" ({x['max_abs_offset_days_7_10'] / delta0:.2f} Δ0)" if fid == "F7" else f" (×{math.exp(x['max_abs_offset_days_7_10']):.2f})"),
                         "offsets at the end of day 10, per unit and bin: min / median / max": f"{x['offset_end_day_10_min']:+.3f} / {x['offset_end_day_10_median']:+.3f} / {x['offset_end_day_10_max']:+.3f}",
                         "rows with a step (of observed)": f"{x['rows_with_a_step']:,} of {x['rows_observed']:,}",
                         "of them at the drift cap": f"{x['rows_at_the_drift_cap']:,}"})
    rep.append("Offsets (log units; node units from monitor d01's core, the 30 links from their own monitors; F7's against Δ0 = "
               f"{delta0:.4f}, a count field's as the factor on the expected count). Re-baselining shifts are included in the `R-` runs:\n\n"
               + md_table(rows, ["run", "field", "largest absolute offset on days 7–10", "offsets at the end of day 10, per unit and bin: min / median / max",
                                 "rows with a step (of observed)", "of them at the drift cap"]) + "\n")

    # ---------------------------------------------------------------- 4. offset movement inside fault windows
    def movement(run_name, key, t0, t1):
        x = R[run_name]["units"][key]
        off = OFF[run_name][key]["off"]
        t = x["t"]
        inw = (t + 10.0 > t0) & (t < t1) & np.isfinite(off)
        res = {}
        for b in np.unique(x["bin"][inw]):
            idx = np.flatnonzero(inw & (x["bin"] == b))
            aft = np.flatnonzero((t >= t1) & (x["bin"] == b) & np.isfinite(off))
            nxt_row = aft[0] if len(aft) else idx[-1]
            # `move`: between the bin's first and last row inside the window (the last row's own step is not seen: at most
            # one capped step). `move_to_next`: the definition as first written, to the bin's first row at or after t1,
            # which can lie long after the window (in episodes 1 and 11 after the re-baselining); kept in summary.json.
            res[int(b)] = {"rows": int(len(idx)), "move": float(off[idx[-1]] - off[idx[0]]), "start": float(off[idx[0]]),
                           "move_to_next": float(off[nxt_row] - off[idx[0]]), "next_row_s_after_window": float(t[nxt_row] - t1) if len(aft) else None}
        return res

    rows, mv_all = [], {}
    for n in names:
        if n == "comp":
            continue
        mv_all[n] = {}
        for e in sorted(EP):
            ep = EP[e]
            for fid in ("F11", "F7"):
                key = (fid, ep["node"])
                mv = movement(n, key, ep["fault_start"], ep["fault_end"])
                rc = movement(n, key, ep["fault_start"], ep["fault_end"] + 600.0)
                if not mv:
                    continue
                bmain = max(mv, key=lambda b: mv[b]["rows"])
                big = max(mv.values(), key=lambda v: abs(v["move"]))
                bigr = max(rc.values(), key=lambda v: abs(v["move"]))
                d = D[n][e][fid]
                x = R[n]["units"][key]
                inw = (x["t"] + 10.0 > ep["fault_start"]) & (x["t"] < ep["fault_end"])
                susp_rows = int((x["S"] & inw).sum())
                mv_all[n][f"{e}/{fid}"] = {"bins": mv, "main_bin": bmain, "main_move": mv[bmain]["move"], "max_abs_move": big["move"],
                                          "max_abs_move_to_fault_end_plus_600": bigr["move"], "rows_in_S": susp_rows, "rows": int(inw.sum())}
                if e in CLAIMED and CLAIMED[e] == fid:
                    rows.append({"run": n, "ep": e, "field": fid, "node": ep["node"], "bin (rows)": f"{bmain} ({mv[bmain]['rows']})",
                                 "offset at the fault's start": f"{mv[bmain]['start']:+.4f}",
                                 "movement in the fault": f"{mv[bmain]['move']:+.4f}" + (f" ({mv[bmain]['move'] / delta0:+.3f} Δ0)" if fid == "F7" else ""),
                                 "largest over bins": f"{big['move']:+.4f}",
                                 "to 600 s after the end, largest over bins": f"{bigr['move']:+.4f}",
                                 "next row of the bin after the end (s)": "none" if mv[bmain]["next_row_s_after_window"] is None else f"{mv[bmain]['next_row_s_after_window']:.0f}",
                                 "T_D (s)": td_txt(d), "rows in S (unit) / rows": f"{susp_rows} / {int(inw.sum())}"})
        S["runs"][n]["fault_window_offsets"] = mv_all[n]
    rep.append("## 4. Offset movement inside the fault windows\n\nThe faulted unit of the eight claimed faults (log units; the load bin with most rows in the window; movement between the bin's first and last row inside the window):\n\n"
               + md_table(rows, ["run", "ep", "field", "node", "bin (rows)", "offset at the fault's start", "movement in the fault", "largest over bins",
                                 "to 600 s after the end, largest over bins", "next row of the bin after the end (s)", "T_D (s)", "rows in S (unit) / rows"]) + "\n")
    rows = []
    for n in mv_all:
        f11 = [abs(v["max_abs_move"]) for k, v in mv_all[n].items() if k.endswith("/F11")]
        f7 = [abs(v["max_abs_move"]) for k, v in mv_all[n].items() if k.endswith("/F7")]
        w11 = max((k for k in mv_all[n] if k.endswith("/F11")), key=lambda k: abs(mv_all[n][k]["max_abs_move"]))
        w7 = max((k for k in mv_all[n] if k.endswith("/F7")), key=lambda k: abs(mv_all[n][k]["max_abs_move"]))
        rows.append({"run": n, "F11: largest absolute movement (episode)": f"{max(f11):.4f} (ep {w11.split('/')[0]}, {EP[int(w11.split('/')[0])]['fault']})",
                     "F7: largest absolute movement (episode)": f"{max(f7):.4f} = {max(f7) / delta0:.3f} Δ0 (ep {w7.split('/')[0]}, {EP[int(w7.split('/')[0])]['fault']})"})
    rep.append("All 22 episodes, the faulted node's F11 and F7 (the largest movement of any bin inside the fault window):\n\n"
               + md_table(rows, ["run", "F11: largest absolute movement (episode)", "F7: largest absolute movement (episode)"]) + "\n")

    # ---------------------------------------------------------------- 5. the gate
    rows = []
    for n in names:
        if n == "comp":
            continue
        recs = {mn: R[n]["summary"]["counts"][mn]["rebaseline_records"] for mn in NODES}

        def explained(monitor, target, fid, unit, ta, tb):
            name = fid if ">" not in unit else f"{fid}@{unit}"
            return any(r["target"] == target and name in r["adopted"] and ta < r["t"] / 1000.0 <= tb for r in recs[monitor])

        own_s = own_s_moved = own_adopt = 0
        for key, x in R[n]["units"].items():
            fid, u = key
            monitor = u.split(">")[0] if ">" in u else "d01"
            target = u.split(">")[1] if ">" in u else u
            step, nxt = OFF[n][key]["step"], OFF[n][key]["next"]
            idx = np.flatnonzero(x["S"] & np.isfinite(step))
            own_s += len(idx)
            for i in idx[np.abs(step[idx]) > EPS_STEP]:
                if explained(monitor, target, fid, u, x["t"][i] + 10.0, x["t"][nxt[i]] + 13.0):
                    own_adopt += 1
                else:
                    own_s_moved += 1
        # monitor d01's core: the target's Phi_slow = OR of F7, F11 and LINKR d01>t
        tgt_s = tgt_moved = tgt_adopt = trusted_rows = trusted_moved = 0
        for tname in NODES:
            keys = [("F7", tname), ("F11", tname)] + ([("LINKR", f"d01>{tname}")] if tname != "d01" else [])
            g0 = R[n]["units"][keys[0]]["g"]
            assert all(np.array_equal(R[n]["units"][k]["g"], g0) for k in keys)
            slow = np.zeros(len(g0), dtype=bool)
            for k in keys:
                slow |= R[n]["units"][k]["S"]
            for k in keys:
                x = R[n]["units"][k]
                step, nxt = OFF[n][k]["step"], OFF[n][k]["next"]
                fin = np.isfinite(step)
                tgt_s += int((slow & fin).sum())
                trusted_rows += int((~slow & fin).sum())
                trusted_moved += int((~slow & fin & (np.abs(step) > EPS_STEP)).sum())
                for i in np.flatnonzero(slow & fin & (np.abs(step) > EPS_STEP)):
                    if explained("d01", tname, k[0], k[1], x["t"][i] + 10.0, x["t"][nxt[i]] + 13.0):
                        tgt_adopt += 1
                    else:
                        tgt_moved += 1
        g = {"unit_in_S_rows": int(own_s), "unit_in_S_steps_unexplained": int(own_s_moved), "unit_in_S_steps_at_a_rebaselining": int(own_adopt),
             "d01_core_target_in_S_rows": tgt_s, "d01_core_target_in_S_steps_unexplained": tgt_moved, "d01_core_target_in_S_steps_at_a_rebaselining": tgt_adopt,
             "d01_core_trusted_rows": trusted_rows, "d01_core_trusted_rows_with_a_step": trusted_moved}
        S["runs"][n]["gate"] = g
        rows.append({"run": n, "rows with the unit in S (42 units)": f"{own_s:,}", "steps there: unexplained / at a re-baselining": f"{own_s_moved} / {own_adopt}",
                     "monitor d01's core: unit rows with the target's Φ_slow in S": f"{tgt_s:,}", "steps there: unexplained / at a re-baselining ": f"{tgt_moved} / {tgt_adopt}",
                     "rows with Φ_slow T: with a step / all": f"{trusted_moved:,} / {trusted_rows:,}"})
    rep.append("## 5. Does an offset move while a node is suspected?\n\nDays 7–11. A step is the change of a bin's offset between two successive rows of that bin; "
               "a step counted \"at a re-baselining\" has a record of the same monitor and target adopting the field between the two rows.\n\n"
               + md_table(rows, ["run", "rows with the unit in S (42 units)", "steps there: unexplained / at a re-baselining",
                                 "monitor d01's core: unit rows with the target's Φ_slow in S", "steps there: unexplained / at a re-baselining ",
                                 "rows with Φ_slow T: with a step / all"]) + "\n")

    # ---------------------------------------------------------------- 6. re-baselining records
    rows, det_rows = [], []
    for n in names:
        if not n.startswith("R-"):
            c = R[n]["summary"]["counts"]
            assert os.environ.get("X15_DEBUG") or all(c[mn]["rebaselines"] == 0 for mn in NODES)
            continue
        c = R[n]["summary"]["counts"]
        tot = {mn: c[mn]["rebaselines"] for mn in NODES}
        byday = {d: [c[mn]["by_day"][str(d)]["rebaselines"] for mn in NODES] for d in TEST + [FAULT]}
        adopted = {}
        susp = []
        for mn in NODES:
            for r in c[mn]["rebaseline_records"]:
                susp.append(r["suspicion_s"])
                for a in r["adopted"]:
                    fid = a.split("@")[0]
                    adopted[fid] = adopted.get(fid, 0) + 1
        S["runs"][n]["rebaselines"] = {"per_monitor": tot, "by_day": {d: byday[d] for d in byday}, "adopted_by_field_all_monitors": adopted,
                                       "adopted_fields": {mn: c[mn]["adopted_fields"] for mn in NODES},
                                       "suspicion_s_min": min(susp) if susp else None, "suspicion_s_max": max(susp) if susp else None,
                                       "records": {mn: c[mn]["rebaseline_records"] for mn in NODES}}
        rows.append({"run": n, "records per monitor d01–d06": " / ".join(str(tot[mn]) for mn in NODES),
                     "monitor d01 by day 7 / 8 / 9 / 10 / 11": " / ".join(str(byday[d][0]) for d in TEST + [FAULT]),
                     "all monitors, days 7–10 / day 11": f"{sum(sum(byday[d]) for d in TEST)} / {sum(byday[FAULT])}",
                     "adoptions by field (all monitors)": ", ".join(f"{k} {v}" for k, v in sorted(adopted.items())) or "none",
                     "suspicion length at execution (s)": f"{min(susp):.0f}–{max(susp):.0f}" if susp else "—"})
        # monitor d01's records, each with the shift the offsets show
        for r in c["d01"]["rebaseline_records"]:
            tr = r["t"] / 1000.0
            inside = [e["n"] for e in eps if e["node"] == r["target"] and e["fault_start"] <= tr <= e["fault_end"] + 600.0]
            after = [e["n"] for e in eps if e["node"] == r["target"] and e["fault_end"] < tr]
            shifts = []
            for a in r["adopted"]:
                fid = a.split("@")[0]
                key = (fid, a.split("@")[1]) if "@" in a else (fid, r["target"])
                if key not in R[n]["units"]:
                    continue
                x = R[n]["units"][key]
                off = OFF[n][key]["off"]
                parts = []
                for b in np.unique(x["bin"]):
                    idx = np.flatnonzero((x["bin"] == b) & np.isfinite(off))
                    before = idx[x["t"][idx] + 10.0 <= tr]
                    later = idx[x["t"][idx] + 10.0 > tr + 3.0]
                    if len(before) and len(later) and abs(off[later[0]] - off[before[-1]]) >= 0.01:
                        parts.append(f"bin {int(b)} {off[later[0]] - off[before[-1]]:+.3f}")
                shifts.append(f"{a}: " + (", ".join(parts) or "no bin's offset seen to change"))
            det_rows.append({"run": n, "time (UTC)": utc(tr), "day": r["day"], "target": r["target"], "named before": r["attribution_before"],
                             "suspicion (s)": f"{r['suspicion_s']:.0f}", "adopted": "; ".join(shifts) or "none (cleared only)",
                             "episode on the target (fault start to end + 600 s)": ", ".join(map(str, inside)) or "—",
                             "last episode on the target before it": str(after[-1]) if after else "—"})
    rep.append("## 6. Re-baselining records\n\nNone in `comp` and the `L-` runs (checked). With `--rebase --t-rebase-s 1200`:\n\n"
               + (md_table(rows, ["run", "records per monitor d01–d06", "monitor d01 by day 7 / 8 / 9 / 10 / 11", "all monitors, days 7–10 / day 11",
                                  "adoptions by field (all monitors)", "suspicion length at execution (s)"]) if rows else "(no run)") + "\n")
    rep.append("Monitor d01's records, with the offset change the per-row offsets show across each (log units; node units and d01's own links; "
               "a bin is listed when its offset differs by at least 0.01 between its last row before the record and its first row after it):\n\n"
               + (md_table(det_rows, ["run", "time (UTC)", "day", "target", "named before", "suspicion (s)", "adopted",
                                      "episode on the target (fault start to end + 600 s)", "last episode on the target before it"]) if det_rows else "(none)") + "\n")

    # what the adoptions leave (added after the first report run was read; descriptive): the offsets per bin at the unit's
    # last row of day 11, for the four units of the claimed network faults and the unit of the day-7 F7 adoption
    rows = []
    left = {}
    for n in names:
        if not n.startswith("R-"):
            continue
        left[n] = {}
        for key in (("F11", "d01"), ("F11", "d02"), ("F7", "d04")):
            x = R[n]["units"][key]
            off = OFF[n][key]["off"]
            vals = {}
            for b in np.unique(x["bin"]):
                idx = np.flatnonzero((x["bin"] == b) & np.isfinite(off))
                if len(idx):
                    vals[int(b)] = float(off[idx[-1]])
            left[n]["/".join(key)] = vals
            big = {b: v for b, v in vals.items() if abs(v) >= 0.2}
            rows.append({"run": n, "unit": f"{key[0]} {key[1]}", "bins with an absolute offset of 0.2 or more at their last row (days 7–11)":
                         ", ".join(f"bin {b} {v:+.2f}" for b, v in sorted(big.items())) or "none",
                         "the other bins: min / max": " / ".join(f"{v:+.3f}" for v in (min(v for b, v in vals.items() if b not in big), max(v for b, v in vals.items() if b not in big)))})
        S["runs"][n]["offsets_at_last_row"] = left[n]
    rep.append("What the adoptions leave — the offset of each bin at the unit's last row with that bin (log units; added after the first report run, descriptive):\n\n"
               + md_table(rows, ["run", "unit", "bins with an absolute offset of 0.2 or more at their last row (days 7–11)", "the other bins: min / max"]) + "\n")

    # ---------------------------------------------------------------- counters
    rows = []
    for n in names:
        c = R[n]["summary"]["counts"]
        rows.append({"run": n, **{k: " / ".join(str(c[mn].get(k, "n/a")) for mn in NODES) for k in ("dropped_late", "duplicates", "deadline_evaluations", "partial_evaluations", "stale_no_baseline")}})
    rep.append("## 7. The cores' counters (monitors d01–d06)\n\n" + md_table(rows, ["run", "dropped_late", "duplicates", "deadline_evaluations", "partial_evaluations", "stale_no_baseline"]) + "\n")

    assert registered_hash_ok() == reg
    S["report_seconds"] = time.time() - t_start
    S["report_peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    rep.append(f"Report stage: {S['report_seconds']:.0f} s, peak resident memory {S['report_peak_rss_mb']:.0f} MB.\n")
    with open(os.path.join(out, "report.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(rep))

    def clean(o):
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
            return None if math.isnan(o) else "inf"
        if hasattr(o, "item"):
            return clean(o.item())
        return o

    with open(os.path.join(out, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(clean(S), fh, indent=1, ensure_ascii=False)
    log(f"report written to {out}/report.md and summary.json ({S['report_seconds']:.0f} s)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["model", "run", "crosscheck", "report"])
    ap.add_argument("--out", default=os.path.join(ROOT, "sigphi", "tests", "out", "explore-15"))
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    if a.stage == "model":
        stage_model(out)
    elif a.stage == "run":
        stage_run(out)
    elif a.stage == "crosscheck":
        sys.exit(stage_crosscheck(out))
    else:
        stage_report(out)


if __name__ == "__main__":
    main()
