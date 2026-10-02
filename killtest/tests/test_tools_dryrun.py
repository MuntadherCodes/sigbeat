"""Operational tools in dry-run mode: schedule runner, calibration, fault runner and the node fault script."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


@pytest.fixture()
def env(tmp_path):
    sys.path.insert(0, str(ROOT))
    from ktlib import config as KC
    cfg = KC.load()
    cfg["paths"]["data"] = str(tmp_path / "data")
    cfg["paths"]["results"] = str(tmp_path / "results")
    cp = tmp_path / "kt.json"
    cp.write_text(json.dumps(cfg))
    hosts = {n: f"10.110.0.{11 + i}" for i, n in enumerate(["n01", "n02", "n03", "d01", "d02", "d03", "w1", "w2", "c0"])}
    hp = tmp_path / "hosts.json"
    hp.write_text(json.dumps(hosts))
    return tmp_path, cp, hp


def test_calibration_and_runner_dry_run(env):
    tmp, cp, hp = env
    cap = tmp / "capacity-shared.json"
    r = subprocess.run([PY, str(ROOT / "bin/kt-calibrate"), "--config", str(cp), "--arm", "shared", "--hosts", str(hp),
                        "--dry-run", "--out", str(cap)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    c = json.loads(cap.read_text())
    assert c["client_ops_100"] > 0 and set(c["x100"]) == {"n01", "n02", "n03"}
    r = subprocess.run([PY, str(ROOT / "bin/kt-runner"), "--config", str(cp), "run", "--arm", "shared", "--hosts",
                        str(hp), "--capacity", str(cap), "--start", "2026-10-05T08:00:00Z", "--days", "2",
                        "--dry-run", "--speed", "100000"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    rows = [json.loads(l) for l in open(tmp / "data/runner/shared/steps.jsonl")]
    assert len(rows) == 189 and rows[0]["planned_start"] == 1791187200
    assert rows[-1]["planned_end"] - rows[0]["planned_start"] == 86400
    hot = [x for x in rows if x["hotspot"]]
    assert hot and all(x["hotspot_node"] == "n01" for x in hot)
    reps = [json.loads(l) for l in open(tmp / "data/runner/shared/repairs.jsonl")]
    assert [x["node"] for x in reps if x["event"] == "start"] == ["n01", "n02", "n03"]
    assert [x["node"] for x in reps if x["event"] == "end"] == ["n01", "n02", "n03"]
    # a restarted runner does not repeat a repair already started that day
    r = subprocess.run([PY, str(ROOT / "bin/kt-runner"), "--config", str(cp), "run", "--arm", "shared", "--hosts",
                        str(hp), "--capacity", str(cap), "--start", "2026-10-05T08:00:00Z", "--days", "2",
                        "--dry-run", "--speed", "100000"], capture_output=True, text=True, timeout=120)
    assert "nodetool repair" not in r.stdout


def test_fault_runner_dry_run(env):
    tmp, cp, hp = env
    r = subprocess.run([PY, str(ROOT / "bin/kt-faults"), "--config", str(cp), "run", "--hosts", str(hp), "--dry-run",
                        "--speed", "100000", "--out", str(tmp / "results")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    eps = [json.loads(l) for l in open(tmp / "results/faults/faults.jsonl")]
    assert len(eps) == 36 and all(e.get("fault_start") for e in eps)
    assert "kt-fault.sh prepare-disk" in r.stdout and "kt-fault.sh cleanup-disk" in r.stdout
    assert r.stdout.count("revert-all") >= 36
    steps = [json.loads(l) for l in open(tmp / "results/runner/shared-faults/steps.jsonl")]
    assert {s["phase"] for s in steps} == {"settle", "gate", "baseline", "fault", "recovery"}
    assert all(s["day"] == 6 for s in steps)


@pytest.mark.parametrize("args,expect", [
    (["cpu", "start", "50", "200", "2"], "CPUQuota=50% -p CPUQuotaPeriodSec=200ms stress-ng --cpu 2"),
    (["cpu_large", "start", "100", "200", "2"], "CPUQuota=100%"),
    (["disk", "start", "0.25", "4k", "4"], "--rate_iops=1000"),
    (["net", "start", "1", "0.5"], "netem delay 1ms loss 0.5%"),
    (["mem", "start", "300", "64"], "--vm-keep --vm-populate --vm-locked --vm-hang 0 --oomable"),
    (["revert-all"], "tc qdisc del dev eth1 root"),
])
def test_fault_script_dry_run(args, expect):
    e = dict(os.environ, DRY_RUN="1", KT_ENV="/dev/null", KT_DISK_IOPS="4000")
    r = subprocess.run(["bash", str(ROOT / "node/kt-fault.sh"), *args], capture_output=True, text=True, env=e)
    assert r.returncode == 0, r.stderr
    assert expect in r.stdout


def _fake_dmsetup(tmp_path, stateful=True):
    """A dmsetup that prints a two-device dm-delay table. Stateful, a reloaded table becomes active on resume, as on
    a real device; otherwise the table never changes."""
    fake = tmp_path / "dmsetup"
    swap = ("  reload) echo \"dmsetup $*\"; echo \"$4\" > \"$st.inactive\" ;;\n"
            "  resume) echo \"dmsetup $*\"; if [[ -f \"$st.inactive\" ]]; then mv \"$st.inactive\" \"$st.active\"; fi ;;\n")
    fake.write_text("#!/bin/bash\n"
                    f"st={tmp_path}/dm\n"
                    "case $1 in\n"
                    "  table) if [[ -f \"$st.active\" ]]; then cat \"$st.active\"; "
                    "else echo '0 52428800 delay 252:16 0 0 252:16 0 0'; fi ;;\n"
                    + (swap if stateful else "")
                    + "  *) echo \"dmsetup $*\" ;;\n"
                    "esac\n")
    fake.chmod(0o755)
    return dict(os.environ, PATH=f"{tmp_path}:{os.environ['PATH']}", KT_ENV="/dev/null", KT_DM_NAME="kt-data")


def test_dm_delay_table_rewrite(tmp_path):
    """dm_set_delay rewrites read, write and flush delays of a dm-delay table: the new table is loaded before the
    device is suspended (as the campaign's faults/lib.sh does), then swapped in and read back."""
    e = _fake_dmsetup(tmp_path)
    r = subprocess.run(["bash", "-c", f"source {ROOT}/node/kt-lib.sh; dm_set_delay 1"], capture_output=True, text=True,
                       env=e)
    assert r.returncode == 0, r.stderr
    assert "reload kt-data --table 0 52428800 delay 252:16 0 1 252:16 0 1" in r.stdout
    assert r.stdout.index("dmsetup reload") < r.stdout.index("dmsetup suspend") < r.stdout.index("dmsetup resume")


def test_dm_delay_readback_mismatch_fails(tmp_path):
    """A device whose table does not carry the new delay after the swap is an error, not a silent success."""
    e = _fake_dmsetup(tmp_path, stateful=False)
    r = subprocess.run(["bash", "-c", f"source {ROOT}/node/kt-lib.sh; dm_set_delay 1"], capture_output=True, text=True,
                       env=e)
    assert r.returncode == 5 and "reads back" in r.stderr
