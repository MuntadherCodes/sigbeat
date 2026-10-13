"""A10 WP7 in dry-run mode: the configuration's episode table, the target gate and the gate-crash rule, one client
output file per episode, the code manifest, the dead-man timer, fio's per-interval logs, the contention probe,
kt-sync's closed-day rule and captures, and ingest's reader-window check. Without the new settings every tool is the
kill test's (test_tools_dryrun.py, unchanged)."""
import copy
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
sys.path.insert(0, str(ROOT))
from ktlib import config as KC  # noqa: E402
from ktlib.episodes import episodes  # noqa: E402

CONFIRM = KC.load(ROOT / "config" / "confirm.yaml")
NODES = ["d01", "d02", "d03", "d04", "d05", "d06"]


def _load_script(name):
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_"), str(ROOT / "bin" / name))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


@pytest.fixture()
def env(tmp_path):
    cfg = copy.deepcopy(CONFIRM)
    cfg["paths"]["data"] = str(tmp_path / "data")
    cfg["paths"]["results"] = str(tmp_path / "results")
    cfg["faults"]["code_manifest"] = None
    cp = tmp_path / "confirm.json"
    cp.write_text(json.dumps(cfg))
    hosts = {n: f"10.110.0.{11 + i}" for i, n in enumerate(NODES + ["w1", "c0"])}
    hp = tmp_path / "hosts.json"
    hp.write_text(json.dumps(hosts))
    (tmp_path / "results").mkdir()
    (tmp_path / "results" / "probe-dedicated-contention.json").write_text(json.dumps(
        {"chosen": {"d04": {"frac": 0.5, "flagged": False}, "d05": {"frac": 0.75, "flagged": True}}}))
    return tmp_path, cfg, cp, hp


def _write(cfg, tmp, name="cfg.json"):
    p = tmp / name
    p.write_text(json.dumps(cfg))
    return p


# ------------------------------------------------------------------ episode table and settings
def test_episode_table():
    kill = episodes()
    assert len(kill) == 18 and episodes(KC.load()) == kill                 # no table: the kill test's matrix
    e = episodes(CONFIRM)
    assert len(e) == 22 and [x.n for x in e] == list(range(1, 23))
    assert all(NODES[x.node_index] == x.node for x in e)
    per = {}
    for x in e:
        per.setdefault(x.node, set()).add(x.fault)
    assert all(len(v) == 2 for v in per.values()) and set(per) == set(NODES)
    for f in ("net", "ddelay", "cpu", "disk", "mem"):
        sel = [x for x in e if x.fault == f]
        assert sorted(x.level_pct for x in sel) == [60, 60, 85, 85] and len({x.node for x in sel}) == 2
    assert sorted((x.level_pct, x.node) for x in e if x.fault == "cpu_large") == [(60, "d05"), (60, "d06")]
    assert [x.n for x in e if x.long_recovery] == [19, 20, 21, 22]
    f = CONFIRM["faults"]
    assert (f["baseline_s"], f["fault_s"], f["recovery_s"], f["recovery_long_s"]) == (300, 900, 600, 900)
    assert f["dead_man_s"] > f["fault_s"] + 60
    assert set(CONFIRM["schedule"]["day_seeds"]) == set(range(2, 11))
    assert not set(CONFIRM["schedule"]["day_seeds"].values()) & set(KC.load()["schedule"]["day_seeds"].values())
    assert CONFIRM["workload"]["partitions"] == 5_000_000


def test_fault_settings_are_checked():
    def bad(**kw):
        c = copy.deepcopy(CONFIRM)
        c["faults"].update(kw)
        with pytest.raises(SystemExit):
            KC.check_switches(c)
    bad(gate_scope="node")
    bad(gate_crash_retries=0)
    bad(per_episode_output="yes")
    bad(dead_man_s=900)                                    # not above fault_s + 60
    bad(dead_man_s=None)                                   # 15-minute faults need it
    bad(episodes=[{"fault": "net", "level_pct": 60, "node": "n01"}])
    bad(episodes=[{"fault": "nope", "level_pct": 60, "node": "d01"}])
    c = KC.load()
    assert KC.fault_setting(c, "gate_scope") == "arm" and KC.fault_setting(c, "gate_crash_retries") is None
    assert KC.fault_setting(c, "per_episode_output") is False and KC.fault_setting(c, "code_manifest") is None


# ------------------------------------------------------------------ fault runner
def test_fault_runner_confirm_dry_run(env):
    tmp, cfg, cp, hp = env
    r = subprocess.run([PY, str(ROOT / "bin/kt-faults"), "--config", str(cp), "run", "--hosts", str(hp), "--dry-run",
                        "--speed", "100000", "--out", str(tmp / "results")], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    eps = [json.loads(l) for l in open(tmp / "results/faults/faults.jsonl")]
    assert len(eps) == 22 and all(e["day"] == 11 for e in eps)          # days.fault
    assert [e["node"] for e in eps] == [x["node"] for x in cfg["faults"]["episodes"]]
    assert len({e["client_output"] for e in eps}) == 22                 # one client output file per episode
    for n in range(1, 23):
        assert f"--seq {9000 + n}" in r.stdout
    assert "episode 1's client output is still there" in r.stdout and "test -s" in r.stdout
    assert "sudo env KT_FAULT_MAX_S=1500" in r.stdout
    # WP8: the load generator's kt-runner loads the same configuration (never the package default)
    assert r.stdout.count("kt-runner --config /opt/sigphi/killtest/config/confirm.json hold") == 22
    disk = {e["node"]: e["params"][0] for e in eps if e["fault"] == "disk"}
    assert disk == {"d04": "0.5", "d05": "0.75"}                        # sized by kt-probe contention
    assert all(e["fault_end"] - e["fault_start"] > 0 for e in eps)


def _two_eps(cfg, tmp, **faults):
    c = copy.deepcopy(cfg)
    c["faults"]["episodes"] = c["faults"]["episodes"][:2]
    c["faults"].update(faults)
    work = tmp / "work"
    (work / "frozen").mkdir(parents=True, exist_ok=True)
    (work / "frozen" / "model.json").write_text("{}")
    return _write(c, tmp, "two.json"), work


@pytest.mark.parametrize("gate_rc,crashed", [(1, True), (3, False)])
def test_gate_crash_rule(env, gate_rc, crashed):
    tmp, cfg, cp, hp = env
    c2, work = _two_eps(cfg, tmp)
    e = dict(os.environ, KT_GATE_CMD=f"bash -c 'exit {gate_rc}'")
    r = subprocess.run([PY, str(ROOT / "bin/kt-faults"), "--config", str(c2), "run", "--hosts", str(hp), "--dry-run",
                        "--speed", "1000", "--work", str(work), "--out", str(tmp / "results")],
                       capture_output=True, text=True, timeout=600, env=e)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    rows = [json.loads(l) for l in open(tmp / "results/faults/faults.jsonl")]
    eps = [x for x in rows if x["event"] == "episode"]
    crashes = [x for x in rows if x["event"] == "gate_crash"]
    assert len(eps) == 2
    if crashed:      # three consecutive crashes: started, flagged gate_crashed (not gate_flagged), each crash logged
        assert all(x["gate_crashed"] and not x["gate_flagged"] and x["gate_crash_rc"] == 1 for x in eps)
        assert len(crashes) == 6 and [x["consecutive"] for x in crashes] == [1, 2, 3, 1, 2, 3]
    else:            # "not below 1" until the timeout: flagged, never counted as a crash
        assert all(x["gate_flagged"] and not x.get("gate_crashed") for x in eps) and not crashes


def test_gate_flag_report_counts_crashes(env):
    """The edge case kept as is (author, 2026-10-13): a gate alternating crash and "not below 1" never reaches three
    consecutive crashes, so the episode ends gate_flagged at the timeout; the report lists it with its crash count."""
    from ktlib.analysis.a10 import gate_flags
    from ktlib.analysis.report import _a10_sections
    from ktlib.analysis.stages import write_stage
    tmp, cfg, cp, hp = env
    c2, work = _two_eps(cfg, tmp)
    cnt = tmp / "gate-calls"
    e = dict(os.environ, KT_GATE_CMD=f"bash -c 'echo x >> {cnt}; [ $(( $(wc -l < {cnt}) % 2 )) -eq 0 ] && exit 3 "
                                     f"|| exit 1'")      # odd calls crash, even calls answer "not below 1"
    r = subprocess.run([PY, str(ROOT / "bin/kt-faults"), "--config", str(c2), "run", "--hosts", str(hp), "--dry-run",
                        "--speed", "1000", "--work", str(work), "--out", str(tmp / "results")],
                       capture_output=True, text=True, timeout=600, env=e)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    fl = str(tmp / "results/faults/faults.jsonl")
    rows = [json.loads(l) for l in open(fl)]
    crashes = {n: sum(1 for x in rows if x["event"] == "gate_crash" and x["n"] == n) for n in (1, 2)}
    gf = gate_flags(fl, 11)
    # crash, "not below 1", crash, ... -> never 3 crashes in a row -> each episode times out, flagged gate_flagged
    assert [(x["n"], x["flag"]) for x in gf["flagged"]] == [(1, "gate_flagged"), (2, "gate_flagged")]
    assert [x["gate_crashes"] for x in gf["flagged"]] == [crashes[1], crashes[2]] and crashes[1] >= 3
    assert gf["crashes_total"] == crashes[1] + crashes[2] and gf["crashes_unflagged"] == 0
    assert max(x["consecutive"] for x in rows if x["event"] == "gate_crash") == 1
    write_stage(str(work), "reports", {"gate_flags": gf})
    text = "\n".join(_a10_sections(str(work), None, None))
    assert f"ep1 {gf['flagged'][0]['fault']}" in text and f"gate_flagged, {crashes[1]} gate crashes" in text
    assert "2 of 2 episodes started flagged" in text


def test_runner_refuses_on_a_manifest_mismatch(env):
    tmp, cfg, cp, hp = env
    man = tmp / "MANIFEST.sha256"
    good = subprocess.run([PY, str(ROOT / "results/confirm/tools/code_manifest.py"), "--out", str(man)],
                          capture_output=True, text=True, cwd=ROOT)
    if good.returncode == 2:                                   # uncommitted code: build the manifest from the tree
        tool = _load_tool()
        man.write_text(tool.manifest_text())
    kf = _load_script("kt-faults")
    assert kf.check_manifest(str(man)) == []
    lines = man.read_text().splitlines()
    lines[0] = "0" * 64 + lines[0][64:]
    man.write_text("\n".join(lines) + "\n")
    assert kf.check_manifest(str(man)) == [f"{lines[0][66:]}: differs"]
    c2, work = _two_eps(cfg, tmp, code_manifest=str(man))
    r = subprocess.run([PY, str(ROOT / "bin/kt-faults"), "--config", str(c2), "run", "--hosts", str(hp), "--dry-run",
                        "--speed", "100000", "--out", str(tmp / "results")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 2 and "REFUSING TO START" in r.stdout
    assert not (tmp / "results/faults/faults.jsonl").exists()


def _load_tool():
    loader = importlib.machinery.SourceFileLoader("code_manifest", str(ROOT / "results/confirm/tools/code_manifest.py"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def test_hold_writes_one_output_per_step_id(env):
    tmp, cfg, cp, hp = env
    cap = tmp / "cap.json"
    cap.write_text(json.dumps({"client_ops_100": 5000, "x100": {}, "hotspot_pct": 40}))
    for seq in (9001, 9002):
        r = subprocess.run([PY, str(ROOT / "bin/kt-runner"), "--config", str(cp), "hold", "--arm", "dedicated",
                            "--hosts", str(hp), "--capacity", str(cap), "--level", "60", "--seconds", "30",
                            "--tag", f"ep{seq - 9000}", "--day", "11", "--seq", str(seq), "--dry-run", "--speed",
                            "1000"], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stderr
    outs = sorted(os.listdir(tmp / "data/runner/dedicated/stress"))
    assert [o for o in outs if o.endswith(".out")] == ["d11-s9001.out", "d11-s9002.out"]


# ------------------------------------------------------------------ node script, probe
@pytest.mark.parametrize("logdir", ["", "/tmp/kt-fio-logs"])
def test_fio_interval_logs(logdir):
    e = dict(os.environ, DRY_RUN="1", KT_ENV="/dev/null", KT_DISK_IOPS="4000", KT_FIO_LOG_DIR=logdir)
    r = subprocess.run(["bash", str(ROOT / "node/kt-fault.sh"), "disk", "start", "0.25", "4k", "4"],
                       capture_output=True, text=True, env=e)
    assert r.returncode == 0, r.stderr
    has = "--write_iops_log=/tmp/kt-fio-logs/kt-disk-" in r.stdout and "--log_avg_msec=10000" in r.stdout \
        and "--write_lat_log=/tmp/kt-fio-logs/kt-disk-" in r.stdout
    assert has == bool(logdir) and "--rate_iops=1000" in r.stdout


def test_contention_probe(env):
    tmp, cfg, cp, hp = env
    kp = _load_script("kt-probe")
    fr = [0.25, 0.5, 0.75]
    assert kp.choose_frac({0.25: 10.0, 0.5: 30.0, 0.75: 80.0}, fr, 25) == (0.5, False)
    assert kp.choose_frac({0.25: 26.0}, fr, 25) == (0.25, False)
    assert kp.choose_frac({0.25: 1.0, 0.5: 2.0, 0.75: 24.9}, fr, 25) == (0.75, True)
    assert kp.read_latency_ms([{"t": 0, "jmx": {"tbl_read_total_us": 0, "tbl_read_count": 0}},
                               {"t": 10, "jmx": {"tbl_read_total_us": 5000, "tbl_read_count": 10}}]) == 0.5
    os.remove(tmp / "results" / "probe-dedicated-contention.json")
    r = subprocess.run([PY, str(ROOT / "bin/kt-probe"), "contention", "--config", str(cp), "--hosts", str(hp), "--arm",
                        "dedicated", "--dry-run"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "kt-runner --config /opt/sigphi/killtest/config/confirm.json hold" in r.stdout
    out = json.load(open(tmp / "results/probe-dedicated-contention.json"))
    assert out["targets"] == ["d04", "d05"] and set(out["chosen"]) == {"d04", "d05"}
    assert out["settings"]["level_pct"] == 60 and out["settings"]["min_rise_pct"] == 25


# ------------------------------------------------------------------ kt-sync
def _fake_bin(tmp, root):
    fb = tmp / "fakebin"
    fb.mkdir(exist_ok=True)
    (fb / "ssh").write_text("#!/bin/bash\n"
                            "cmd=\"${@: -1}\"\n"
                            f"cmd=\"${{cmd//\\/var\\/lib\\/sigphi-kt/{root}}}\"\n"
                            "case \"$cmd\" in\n"
                            "  *compaction_history*) printf 'id,keyspace_name,columnfamily_name,compacted_at,bytes_in,"
                            "bytes_out\\nabc,keyspace1,standard1,2026-11-01 10:00:00.000+0000,100,90\\n' ;;\n"
                            "  df*) echo '26843545600 13000000000 13843545600' ;;\n"
                            "  *) bash -c \"$cmd\" ;;\n"
                            "esac\n")
    (fb / "rsync").write_text("#!/bin/bash\nexit 0\n")
    for f in ("ssh", "rsync"):
        (fb / f).chmod(0o755)
    return dict(os.environ, PATH=f"{fb}:{os.environ['PATH']}")


def test_sync_waits_for_a_closed_day_and_captures(env):
    tmp, cfg, cp, hp = env
    root = tmp / "node"
    (root / "raw").mkdir(parents=True)
    e = _fake_bin(tmp, root)
    day_end = 1793394000                                   # a day boundary, 21:00 UTC
    import time as _t
    last = _t.strftime("%Y%m%dT%H0000", _t.gmtime(day_end - 3600))
    args = ["bash", str(ROOT / "bin/kt-sync"), "--hosts", str(hp), "--dest", str(tmp / "sync"), "--config",
            str(ROOT / "config/confirm.yaml"), "--day-end", str(day_end)]
    for n in NODES[:5]:
        (root / "raw" / f"{n}-{last}.jsonl.gz").write_text("")
    r = subprocess.run(args, capture_output=True, text=True, env=e, timeout=120)
    assert r.returncode == 3 and "day not closed" in r.stderr and "d06" in r.stderr
    assert not (tmp / "sync").exists()
    (root / "raw" / f"d06-{last}.jsonl.gz").write_text("")
    r = subprocess.run(args + ["--captures"], capture_output=True, text=True, env=e, timeout=120)
    assert r.returncode == 0, r.stderr
    caps = sorted(os.listdir(tmp / "sync/captures"))
    assert len([c for c in caps if c.startswith("compaction_history-")]) == 6 and "df-d01.jsonl" in caps
    d = json.loads(open(tmp / "sync/captures/df-d01.jsonl").readline())
    assert d["node"] == "d01" and d["size"] == 26843545600
    from ktlib.analysis.a10 import disk_use
    u = disk_use(cfg, str(tmp / "sync/captures"))
    assert len(u["merges"]) == 6 and {m["node"] for m in u["merges"]} == set(NODES)


# ------------------------------------------------------------------ ingest: the reader window (A10 9.4)
def test_ingest_stops_when_a_node_ends_early(tmp_path):
    from ktlib.analysis.ingest import ingest
    from ktlib.synth import generate
    out = str(tmp_path)
    generate(out, KC.load(), scale=0.1, seed=3, faults=False, days=(2,))
    cfg = json.load(open(os.path.join(out, "config-synth.json")))
    KC._normalise(cfg)
    hosts = json.load(open(os.path.join(out, "hosts.json")))
    cap = {a: json.load(open(os.path.join(out, f"capacity-{a}.json"))) for a in cfg["arms"]}
    files = sorted(os.listdir(os.path.join(out, "raw", "n02")))
    os.remove(os.path.join(out, "raw", "n02", files[-1]))             # n02's last hour is missing

    def run(c, work):
        return ingest(os.path.join(out, "raw"), os.path.join(out, "runner"), hosts, cap, c, str(tmp_path / work), [2])
    assert "n02" in run(cfg, "w0")                                    # default: the kill test's ingest, no check
    c = copy.deepcopy(cfg)
    c["analysis"]["ingest_max_end_gap_s"] = 60
    KC.check_switches(c)
    with pytest.raises(SystemExit, match="n02: last record"):
        run(c, "w1")
    for n in os.listdir(os.path.join(out, "raw", "n02")):
        os.remove(os.path.join(out, "raw", "n02", n))
    with pytest.raises(SystemExit, match="n02: no raw files"):
        run(c, "w2")


def test_config_source_reaches_the_gate_and_the_runner(env, monkeypatch):
    kf = _load_script("kt-faults")
    monkeypatch.delenv("KT_CONFIG", raising=False)
    assert kf.config_source(type("A", (), {"config": None})()) is None          # the kill test: package default
    monkeypatch.setenv("KT_CONFIG", "/opt/sigphi/killtest/config/confirm.yaml")
    assert kf.config_source(type("A", (), {"config": None})()) == "/opt/sigphi/killtest/config/confirm.yaml"
    assert kf.config_source(type("A", (), {"config": "x.yaml"})()) == "x.yaml"
    kp = _load_script("kt-probe")
    monkeypatch.delenv("KT_CONFIG", raising=False)
    assert kp.runner_cfg_arg(CONFIRM, type("A", (), {"config": None})()) == ""
    assert kp.runner_cfg_arg(CONFIRM, type("A", (), {"config": "/x/confirm.yaml"})()) == \
        " --config /opt/sigphi/killtest/config/confirm.yaml"
