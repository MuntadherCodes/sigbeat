"""The hold stop of kt-faults and kt-probe (A10 deviation, 17 October 2026), on real processes on this machine: a fake
`kt-runner hold` with a cassandra-stress-like sh wrapper and a grandchild, started the way an ssh `nohup … &` leaves it
(its own process group). The stop must end all three, leave a main runner, another arm's hold and its own caller
alone, and SIGKILL a group that ignores SIGTERM."""
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
sys.path.insert(0, str(ROOT))
from ktlib import remote  # noqa: E402

pytestmark = pytest.mark.skipif(subprocess.run(["sh", "-c", "command -v pgrep && command -v ps"],
                                               capture_output=True).returncode != 0, reason="needs pgrep and ps")

# kt-runner's _sig: terminate the running child (the sh wrapper) and stop. The wrapper's own child keeps running.
FAKE_RUNNER = """import signal, subprocess, sys
marker = sys.argv[-1]
child = subprocess.Popen(["sh", "-c", f"{sys.executable} {sys.argv[0]}.gc {marker}; echo end"])
def _sig(*_):
    child.terminate()
    sys.exit(0)
signal.signal(signal.SIGTERM, _sig)
child.wait()
"""
FAKE_JAVA = """import signal, sys, time
if "ignoreterm" in sys.argv[-1]:
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
time.sleep(300)
"""


@pytest.fixture
def fake(tmp_path):
    (tmp_path / "bin").mkdir()
    (tmp_path / "config").mkdir()
    (tmp_path / "bin" / "kt-runner").write_text(FAKE_RUNNER)
    (tmp_path / "bin" / "kt-runner.gc").write_text(FAKE_JAVA)
    started = []

    def start(words, marker):
        """Start `kt-runner <words> --hosts h <marker>` as `ssh lg 'nohup … &'` would: new session, shell exits."""
        cmd = (f"nohup {PY} {tmp_path}/bin/kt-runner {words} --hosts h {marker} "
               f"> {tmp_path}/{marker}.log 2>&1 &")
        subprocess.run(["sh", "-c", cmd], start_new_session=True, check=True)
        for _ in range(100):
            if alive(marker) >= 3:
                break
            time.sleep(0.05)
        assert alive(marker) >= 3, f"fake {words} did not start"
        started.append(marker)

    yield start, tmp_path
    for m in started:
        subprocess.run(["pkill", "-KILL", "-f", m])


def alive(marker) -> int:
    """Processes whose command line holds the marker: fake kt-runner, sh wrapper, fake java."""
    r = subprocess.run(["pgrep", "-f", marker], capture_output=True, text=True)
    return len(r.stdout.split())


def stop(arm, shell="sh", wait_s=30, prefix=""):
    r = subprocess.run([shell, "-c", prefix + remote.stop_hold_cmd(arm, wait_s)], capture_output=True, text=True,
                       timeout=wait_s + 30, start_new_session=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


@pytest.mark.parametrize("shell", ["sh", "bash"])
@pytest.mark.parametrize("cfg", ["--config {d}/config/confirm.yaml ", ""])
def test_hold_and_its_grandchild_end(fake, shell, cfg):
    start, d = fake
    arm, m = f"a{uuid.uuid4().hex[:8]}", f"m{uuid.uuid4().hex}"
    start(f"{cfg.format(d=d)}hold --arm {arm}", m)
    out = stop(arm, shell)
    time.sleep(0.3)
    assert alive(m) == 0, out
    assert "SIGTERM to groups [ " in out and "still running after SIGTERM [ ]" in out


def test_main_runner_and_other_arm_survive(fake):
    start, d = fake
    arm = f"a{uuid.uuid4().hex[:8]}"
    hold, main, other = (f"m{uuid.uuid4().hex}" for _ in range(3))
    start(f"--config {d}/config/confirm.yaml run --arm {arm}", main)
    start(f"--config {d}/config/confirm.yaml hold --arm {arm}x", other)
    start(f"--config {d}/config/confirm.yaml hold --arm {arm}", hold)
    out = stop(arm)
    time.sleep(0.3)
    assert alive(hold) == 0, out
    assert alive(main) == 3 and alive(other) == 3, out


def test_caller_whose_line_matches_is_not_signalled(fake):
    """The caller's own command line holds a matching string, so the helper finds it in its own group: skipped."""
    start, d = fake
    arm, m = f"a{uuid.uuid4().hex[:8]}", f"m{uuid.uuid4().hex}"
    start(f"hold --arm {arm}", m)
    r = subprocess.run(["sh", "-c", f": kt-runner --config /x hold --arm {arm} here; {remote.stop_hold_cmd(arm)}; "
                        "echo caller-alive"], capture_output=True, text=True, timeout=60, start_new_session=True)
    assert r.returncode == 0 and "caller-alive" in r.stdout, r.stdout + r.stderr
    assert "not signalled" in r.stdout
    time.sleep(0.3)
    assert alive(m) == 0, r.stdout


def test_group_that_ignores_sigterm_is_killed(fake):
    start, d = fake
    arm, m = f"a{uuid.uuid4().hex[:8]}", f"mignoreterm{uuid.uuid4().hex}"
    start(f"hold --arm {arm}", m)
    out = stop(arm, wait_s=2)
    time.sleep(0.3)
    assert alive(m) == 0, out
    assert "still running after 2 s" in out and "SIGKILL" in out


def test_nothing_to_stop():
    out = stop(f"a{uuid.uuid4().hex[:8]}")
    assert "matched pids [ ] groups [ ]" in out and "SIGTERM to groups [ ]" in out


def test_command_is_one_line_and_dry_run_only_echoes(capsys):
    cmd = remote.stop_hold_cmd("dedicated")
    assert "\n" not in cmd and "[k]t-runner( --config [^ ]+)? hold --arm dedicated( |$)" in cmd
    r = remote.stop_hold("root", "w1", "dedicated", dry_run=True)
    assert r.returncode == 0 and "[dry-run] ssh root@w1" in capsys.readouterr().out
