#!/usr/bin/env python3
"""SIG-phi campaign orchestrator (docs/PROTOCOL.md sections 2, 4, 8, 9).

Runs on the controller c0 inside /opt/sigphi/venv (Python 3.10+, stdlib +
PyYAML). Reaches every node with the `ssh` CLI by short name (c0's ssh config
supplies user, key and ControlMaster), always with BatchMode=yes and
ConnectTimeout=10, and every subprocess has a timeout.

    run_campaign.py plan     --campaign-id c1 --seed 20260922
    run_campaign.py run      --campaign-id c1 [--resume]
    run_campaign.py collect  --campaign-id c1
    run_campaign.py overhead --campaign-id c1
    run_campaign.py smoke    --campaign-id smoke
    run_campaign.py deploy                       # scp faults/*.sh to every node

Files written under <results-dir>/<campaign-id>/: manifest.json,
ground_truth.jsonl, clock.jsonl, overhead.jsonl, orchestrator.log
(shapes in docs/DATA_FORMATS.md). `--dry-run` replaces every ssh/http call
with a fake and every sleep with 10 ms, so the whole flow runs offline.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from pathlib import Path
from typing import Any

import yaml

SCRIPT_DIR = Path(__file__).resolve().parent
FAULTS = ("cpu", "mem", "disk", "net")
CONTROLS = ("crash", "spike", "spike-single")
STATUSES = ("ok", "aborted", "failed")
# matrix.yaml `controls` key -> fault kind (the kind carries a hyphen, YAML keys an underscore)
CONTROL_KINDS = {"crash": "crash", "spike": "spike", "spike_single": "spike-single"}


def now_ms() -> int:
    return int(time.time() * 1000)


def ts() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + "Z"


class OrchestratorError(Exception):
    """A step failed in a way that makes the current episode `failed`."""


class Aborted(Exception):
    """A gate did not pass; the episode is `aborted` and re-queued."""


class Interrupted(Exception):
    """SIGINT / SIGTERM."""


# ---------------------------------------------------------------------------
# Transports: real (ssh / http) and dry-run fake
# ---------------------------------------------------------------------------


class Transport:
    """All I/O to the cluster goes through here so it can be faked."""

    def __init__(self, cfg: dict[str, Any], log):
        self.cfg = cfg
        self.log = log
        r = cfg["remote"]
        self.connect_timeout = int(r.get("ssh_connect_timeout_s", 10))
        self.default_timeout = int(r.get("ssh_cmd_timeout_s", 120))

    # -- ssh ---------------------------------------------------------------
    def ssh(self, node: str, cmd: str, timeout: int | None = None) -> str:
        """Run `cmd` on `node`; return stdout. Raise OrchestratorError on failure."""
        argv = [
            "ssh", "-o", "BatchMode=yes", "-o", f"ConnectTimeout={self.connect_timeout}",
            node, cmd,
        ]
        try:
            p = subprocess.run(
                argv, capture_output=True, text=True,
                timeout=timeout or self.default_timeout, check=False,
            )
        except subprocess.TimeoutExpired as e:
            raise OrchestratorError(f"ssh {node} timed out after {e.timeout}s: {cmd}") from e
        if p.returncode != 0:
            err = (p.stderr or "").strip().splitlines()
            tail = err[-1] if err else ""
            out = (p.stdout or "").strip().splitlines()
            otail = out[-1] if out else ""
            raise OrchestratorError(
                f"ssh {node} exit {p.returncode}: {cmd!r} :: {otail or tail}"
            )
        return p.stdout

    def ssh_json(self, node: str, cmd: str, timeout: int | None = None) -> dict[str, Any]:
        """Run a fault script and parse its single JSON line (last line of stdout)."""
        try:
            out = self.ssh(node, cmd, timeout)
        except OrchestratorError as e:
            # the scripts print {"ok":false,...} and exit 1: surface the JSON error
            m = re.search(r"\{.*\"ok\"\s*:\s*false.*\}", str(e))
            if m:
                try:
                    j = json.loads(m.group(0))
                    raise OrchestratorError(f"{node}: {j.get('error', 'script failed')}") from e
                except json.JSONDecodeError:
                    pass
            raise
        return parse_json_line(out, f"{node}: {cmd}")

    def scp(self, files: list[str], node: str, dest: str, timeout: int = 120) -> None:
        argv = ["scp", "-q", "-o", "BatchMode=yes", "-o", f"ConnectTimeout={self.connect_timeout}",
                *files, f"{node}:{dest}"]
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False)
        if p.returncode != 0:
            raise OrchestratorError(f"scp to {node} failed: {p.stderr.strip()}")

    def rsync(self, node: str, src: str, dest: str, timeout: int = 600) -> int:
        ssh_opts = f"ssh -o BatchMode=yes -o ConnectTimeout={self.connect_timeout}"
        argv = ["rsync", "-az", "--timeout=120", "-e", ssh_opts, f"{node}:{src}", dest]
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False)
        if p.returncode not in (0, 23, 24):  # 23/24: partial transfer (file rotated)
            raise OrchestratorError(f"rsync {node}:{src} failed ({p.returncode}): {p.stderr.strip()}")
        return p.returncode

    def local(self, argv: list[str], timeout: int = 60, cwd: str | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False, cwd=cwd)

    # -- http --------------------------------------------------------------
    def http_get(self, url: str, timeout: float = 5.0) -> tuple[int, str]:
        try:
            with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310 (private net)
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, ""
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise OrchestratorError(f"GET {url}: {e}") from e

    def http_json(self, url: str, timeout: float = 5.0) -> Any:
        code, body = self.http_get(url, timeout)
        if code != 200:
            raise OrchestratorError(f"GET {url}: HTTP {code}")
        try:
            return json.loads(body)
        except json.JSONDecodeError as e:
            raise OrchestratorError(f"GET {url}: not JSON: {body[:80]!r}") from e

    # -- time --------------------------------------------------------------
    def sleep(self, seconds: float) -> None:
        if seconds > 0:
            time.sleep(seconds)

    def now_ms(self) -> int:
        return now_ms()


class DryTransport(Transport):
    """Offline fake: plausible outputs, 10 ms sleeps, no network.

    `fail_inject` / `abort_quiescence` are sets of episode ids used by the
    tests to exercise the failed / aborted paths; `current_episode` is set by
    the campaign before each episode.
    """

    def __init__(self, cfg, log, cassandra_nodes: list[str], fail_inject=(), abort_quiescence=()):
        super().__init__(cfg, log)
        self.cass = list(cassandra_nodes)
        self.fail_inject = set(fail_inject)
        self.abort_quiescence = set(abort_quiescence)
        self.current_episode: int | None = None
        self.signature_enabled = True
        self.workload_running = False
        self.spike_single_coord: str | None = None  # ip given to the last `workload.sh spike-single`
        self.calls: list[tuple[str, str]] = []
        self._quiesce_polls = 0

    def ssh(self, node: str, cmd: str, timeout: int | None = None) -> str:
        self.calls.append((node, cmd))
        self.log(f"[dry] ssh {node} {cmd}")
        t = now_ms()
        if "revert.sh" in cmd:
            fault = cmd.split("revert.sh", 1)[1].split()[0]
            return json.dumps({"ok": True, "fault": fault, "severity": None,
                               "mechanism": "all" if fault == "all" else f"dry-{fault}",
                               "params": {"reverted": []}, "t": t, "node": node}) + "\n"
        if "inject.sh" in cmd:
            parts = cmd.split("inject.sh", 1)[1].split()
            fault, sev = parts[0], (parts[1] if len(parts) > 1 else None)
            if self.current_episode in self.fail_inject:
                raise OrchestratorError(f'{node}: {{"ok":false,"error":"dry-run injected failure"}}')
            mech = {"cpu": "cgroup-cpu.max", "mem": "cgroup-memory.high", "disk": "dm-delay",
                    "net": "tc-netem", "crash": "systemctl-kill"}[fault]
            params = {"cpu": {"quota": "50000 200000"}, "mem": {"memory_high_bytes": 845570048, "pct": 70},
                      "disk": {"delay_ms": 100}, "net": {"delay_ms": 500, "jitter_ms": 100, "loss_pct": 1},
                      "crash": {"signal": "KILL"}}[fault]
            return json.dumps({"ok": True, "fault": fault, "severity": sev if sev in ("low", "med", "high") else None,
                               "mechanism": mech, "params": params, "t": t, "node": node}) + "\n"
        if "chronyc tracking" in cmd:
            return ("Reference ID    : 0A00010A (c0)\nStratum         : 3\n"
                    "Last offset     : -0.000412345 seconds\nLeap status     : Normal\n")
        if "nodetool status" in cmd:
            lines = ["Datacenter: datacenter1", "Status=Up/Down", "|/ State=Normal/Leaving/Joining/Moving",
                     "--  Address     Load       Tokens  Owns  Host ID  Rack"]
            for i, n in enumerate(self.cass):
                lines.append(f"UN  10.0.1.{11 + i}  1.2 GiB  16  25.0%  0000-{n}  rack1")
            return "\n".join(lines) + "\n"
        if "workload.sh status" in cmd:
            bg = "running (pid 1)" if self.workload_running else "stopped"
            ss = "running (pid 3)" if self.spike_single_coord else "stopped"
            return f"background: {bg}\nspike: running (pid 2)\nspike-single: {ss}\npopulated: yes\n"
        if "workload.sh background" in cmd:
            self.workload_running = True
            return "started pid 1, log /opt/sigphi/logs/background.out\n"
        if "workload.sh spike-single" in cmd:
            parts = cmd.split("workload.sh spike-single", 1)[1].split()
            coord = parts[0] if parts and parts[0] != "&&" else ""
            if not coord:
                raise OrchestratorError(f"{node}: usage: workload.sh spike-single <coordinator-ip>")
            self.spike_single_coord = coord
            return f"started pid 3, log /opt/sigphi/logs/spike-single.out\n{t}\n"
        if "workload.sh spike" in cmd:
            return f"started pid 2, log /opt/sigphi/logs/spike.out\n{t}\n"
        if "workload.sh stop" in cmd:
            self.workload_running = False
            self.spike_single_coord = None
            return "stopped\n"
        if "measure_port7000.sh" in cmd:
            parts = cmd.split("measure_port7000.sh", 1)[1].split()
            window = int(parts[0])
            enabled = parts[1] == "true" if len(parts) > 1 else True
            base = 13000 * window
            extra = int(base * 0.045) if enabled else 0
            return json.dumps({"kind": "port7000", "t": t, "node": node, "window_s": window,
                               "signature_enabled": enabled, "bytes_in": base + extra + random.randint(0, 999),
                               "bytes_out": base + extra + random.randint(0, 999), "sockets": 22}) + "\n"
        if "status.sh" in cmd:
            return json.dumps({"node": node, "t": t, "any_fault": False}) + "\n"
        if "date +%s%3N" in cmd:
            return f"{t}\n"
        if cmd.startswith("chmod") or cmd.startswith("mkdir"):
            return ""
        return ""

    def scp(self, files, node, dest, timeout=120):
        self.calls.append((node, f"scp {' '.join(files)} {dest}"))
        self.log(f"[dry] scp {len(files)} files -> {node}:{dest}")

    def rsync(self, node, src, dest, timeout=600):
        self.calls.append((node, f"rsync {src} {dest}"))
        self.log(f"[dry] rsync {node}:{src} -> {dest}")
        if dest.endswith("/"):
            Path(dest).mkdir(parents=True, exist_ok=True)
        return 0

    def local(self, argv, timeout=60, cwd=None):
        self.log(f"[dry] local {' '.join(argv)}")
        return subprocess.CompletedProcess(argv, 0, "", "")

    def http_get(self, url, timeout=5.0):
        self.calls.append(("http", url))
        self.log(f"[dry] GET {url}")
        if "/control/signature/" in url:
            self.signature_enabled = url.rstrip("/").endswith("/on")
            return 200, json.dumps({"signature_enabled": self.signature_enabled})
        if url.endswith("/status"):
            node = url.split("//", 1)[1].split(":", 1)[0]
            node = self.ip_to_name.get(node, node) if hasattr(self, "ip_to_name") else node
            high = self.current_episode in self.abort_quiescence
            lvl = 3.5 if high else 0.2
            targets = {t: {"sigphi": lvl, "phi-cassandra": lvl / 2, "phi-normal": 0.1,
                           "timeout": 0.0, "phi-oob": 0.1, "iaso": 0.0}
                       for t in self.cass if t != node}
            return 200, json.dumps({"node": node, "targets": targets})
        if url.endswith("/metrics"):
            return 200, json.dumps({"cpu_psi": 1.0})
        return 404, ""

    def sleep(self, seconds):
        time.sleep(0.01)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def parse_json_line(out: str, what: str) -> dict[str, Any]:
    for line in reversed(out.strip().splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    raise OrchestratorError(f"no JSON line in output of {what}: {out.strip()[-200:]!r}")


def parse_chronyc(out: str) -> dict[str, Any]:
    offset = stratum = None
    leap = ""
    for line in out.splitlines():
        m = re.match(r"^\s*Last offset\s*:\s*([-+]?[0-9.]+(?:e[-+]?\d+)?)\s*seconds", line)
        if m:
            offset = float(m.group(1)) * 1000.0
        m = re.match(r"^\s*Stratum\s*:\s*(\d+)", line)
        if m:
            stratum = int(m.group(1))
        m = re.match(r"^\s*Leap status\s*:\s*(.*)$", line)
        if m:
            leap = m.group(1).strip()
    return {"offset_ms": offset, "stratum": stratum, "leap": leap}


def parse_nodetool(out: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for line in out.splitlines():
        m = re.match(r"^([UD][NLJM]|\?N)\s+\S+", line)
        if m:
            counts[m.group(1)] = counts.get(m.group(1), 0) + 1
    return counts


def load_nodes(path: Path | None, dry: bool, log) -> dict[str, Any]:
    """Return {"nodes": {name: ip}, "cassandra_nodes": [...], "controller": .., "workload": .., ...}."""
    if path and path.exists():
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        if "nodes" in raw and isinstance(raw["nodes"], dict):
            info = dict(raw)
        else:  # bare name -> ip map
            info = {"nodes": raw}
    elif dry:
        log(f"nodes file {path} not found; dry-run uses the protocol's default 14 nodes")
        nodes = {f"n{i:02d}": f"10.0.1.{10 + i}" for i in range(1, 13)}
        nodes.update({"c0": "10.0.1.10", "w0": "10.0.1.30"})
        info = {"nodes": nodes}
    else:
        raise SystemExit(f"nodes file not found: {path} (pass --nodes-file)")
    nodes = info["nodes"]
    info.setdefault("cassandra_nodes", sorted(n for n in nodes if re.fullmatch(r"n\d{2}", n)))
    info.setdefault("controller", "c0" if "c0" in nodes else None)
    info.setdefault("workload", "w0" if "w0" in nodes else None)
    if not info["cassandra_nodes"]:
        raise SystemExit("no Cassandra nodes (n01..) in the nodes file")
    if not info["workload"]:
        raise SystemExit("no workload node (w0) in the nodes file")
    return info


def git_hash(cwd: Path) -> str | None:
    try:
        p = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                           timeout=10, cwd=str(cwd), check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if p.returncode != 0:
        return None
    return p.stdout.strip() or None


# ---------------------------------------------------------------------------
# Campaign
# ---------------------------------------------------------------------------


class Campaign:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        with open(args.matrix, encoding="utf-8") as f:
            self.cfg = yaml.safe_load(f)
        self.campaign_id = args.campaign_id
        self.results_dir = Path(args.results_dir)
        self.dir = self.results_dir / self.campaign_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.logf = open(self.dir / "orchestrator.log", "a", encoding="utf-8")  # noqa: SIM115
        self._log_lock = threading.Lock()
        self.dry = bool(args.dry_run)
        nodes_file = Path(args.nodes_file) if args.nodes_file else None
        self.info = load_nodes(nodes_file, self.dry, self.log)
        self.nodes: dict[str, str] = self.info["nodes"]
        self.cass: list[str] = list(self.info["cassandra_nodes"])
        self.w0: str = self.info["workload"]
        self.remote = self.cfg["remote"]
        self.timings = dict(self.cfg["timings"])
        if self.dry:
            self.tx: Transport = DryTransport(
                self.cfg, self.log, self.cass,
                fail_inject=parse_ids(getattr(args, "dry_fail_inject", "")),
                abort_quiescence=parse_ids(getattr(args, "dry_abort", "")),
            )
            self.tx.ip_to_name = {ip: n for n, ip in self.nodes.items()}  # type: ignore[attr-defined]
        else:
            self.tx = Transport(self.cfg, self.log)
        self.current_target: str | None = None
        self._interrupted = False
        self._in_cleanup = False

    # -- logging -----------------------------------------------------------
    def log(self, msg: str) -> None:
        line = f"{ts()} {msg}"
        with self._log_lock:
            try:
                print(line, flush=True)
            except OSError:  # stdout gone (broken pipe): the log file is the durable record
                pass
            try:
                self.logf.write(line + "\n")
                self.logf.flush()
            except ValueError:
                pass

    def append_jsonl(self, name: str, obj: dict[str, Any]) -> None:
        with open(self.dir / name, "a", encoding="utf-8") as f:
            f.write(json.dumps(obj, separators=(",", ":")) + "\n")
            f.flush()
            os.fsync(f.fileno())

    # -- remote helpers ----------------------------------------------------
    def faults_cmd(self, script: str, *argv: str, sudo: bool = True) -> str:
        path = f"{self.remote['faults_dir']}/{script}"
        cmd = " ".join([path, *argv])
        return f"sudo -n {cmd}" if sudo else cmd

    def url(self, node: str, path: str) -> str:
        host = self.nodes.get(node, node)
        return f"http://{host}:{self.remote['metrics_port']}{path}"

    def parallel(self, fn, items, max_workers: int = 16) -> dict[Any, Any]:
        """Run fn(item) for each item in threads; return {item: result-or-Exception}."""
        out: dict[Any, Any] = {}
        with cf.ThreadPoolExecutor(max_workers=max_workers) as ex:
            futs = {ex.submit(fn, it): it for it in items}
            for fut in cf.as_completed(futs):
                it = futs[fut]
                try:
                    out[it] = fut.result()
                except Exception as e:  # noqa: BLE001
                    out[it] = e
        return out

    def revert_all(self, node: str) -> dict[str, Any]:
        return self.tx.ssh_json(node, self.faults_cmd("revert.sh", "all"),
                                timeout=int(self.remote.get("ssh_start_timeout_s", 420)))

    def best_effort_revert(self, node: str | None, why: str) -> None:
        if not node:
            return
        try:
            j = self.revert_all(node)
            self.log(f"revert.sh all on {node} ({why}): ok reverted={j.get('params', {}).get('reverted')}")
        except Exception as e:  # noqa: BLE001
            self.log(f"WARNING revert.sh all on {node} ({why}) FAILED: {e} -- run reset.yml before continuing")

    # -- signals -----------------------------------------------------------
    def install_signal_handlers(self) -> None:
        def handler(signum, _frame):
            if self._in_cleanup:
                return
            self._interrupted = True
            raise Interrupted(signal.Signals(signum).name)
        signal.signal(signal.SIGINT, handler)
        signal.signal(signal.SIGTERM, handler)

    # -- plan ----------------------------------------------------------------
    def plan(self, seed: int, kind: str = "main", force: bool = False) -> dict[str, Any]:
        mpath = self.dir / "manifest.json"
        if mpath.exists() and not force:
            raise SystemExit(f"{mpath} exists; the episode order is pre-registered. Use --force to overwrite.")
        m = self.cfg["matrix"]
        t = self.timings
        episodes: list[dict[str, Any]] = []
        if kind == "smoke":
            sm = self.cfg.get("smoke", {})
            sev = sm.get("severity", "high")
            for r in m["resources"]:
                episodes.append({"fault": r, "severity": sev})
            episodes.append({"fault": "crash", "severity": None})
            episodes.append({"fault": "spike", "severity": None})
            episodes.append({"fault": "spike-single", "severity": None})
            t = dict(t, fault_s=int(sm.get("fault_s", t["fault_s"])))
        else:
            for r in m["resources"]:
                for s in m["severities"]:
                    for _ in range(int(m["reps"])):
                        episodes.append({"fault": r, "severity": s})
            for c, n in m.get("controls", {}).items():
                kind = CONTROL_KINDS.get(c, c)
                if kind not in CONTROLS:
                    raise SystemExit(f"matrix.yaml: unknown control {c!r} (known: {sorted(CONTROL_KINDS)})")
                for _ in range(int(n)):
                    episodes.append({"fault": kind, "severity": None})
        rng = random.Random(seed)
        rng.shuffle(episodes)
        # round-robin targets over the Cassandra nodes in manifest order. Cluster-wide
        # spikes have no target; a spike-single's target is its (healthy) coordinator
        # and takes the next slot of the same round-robin (PROTOCOL section 11, A1).
        k = rng.randrange(len(self.cass))
        for i, ep in enumerate(episodes, start=1):
            ep_out = {"episode_id": i, "target": None, "fault": ep["fault"], "severity": ep["severity"]}
            if ep["fault"] != "spike":
                ep_out["target"] = self.cass[k % len(self.cass)]
                k += 1
            episodes[i - 1] = ep_out
        versions = self.cfg.get("versions", {})
        manifest = {
            "campaign_id": self.campaign_id,
            "created": now_ms(),
            "kind": kind,
            "git_hash": git_hash(SCRIPT_DIR),
            "cassandra_version": self.info.get("cassandra_version", versions.get("cassandra_version")),
            "sigphi_version": self.info.get("sigphi_version", versions.get("sigphi_version")),
            "seed": seed,
            "nodes": self.nodes,
            "cassandra_nodes": self.cass,
            "controller": self.info.get("controller"),
            "workload": self.w0,
            "params": {
                "baseline_s": int(t["baseline_s"]), "fault_s": int(t["fault_s"]), "recovery_s": int(t["recovery_s"]),
                "clock_gate_ms": float(t["clock_gate_ms"]), "workload_rate": int(self.cfg.get("workload_rate", 1500)),
                "quiescence_timeout_s": int(t["quiescence_timeout_s"]), "quiescence_level": float(t["quiescence_level"]),
                "spike_duration_s": int(t["spike_duration_s"]),
                "detectors": self.cfg["detectors"],
            },
            "episodes": episodes,
        }
        with open(mpath, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=1)
            f.write("\n")
        counts: dict[str, int] = {}
        for ep in episodes:
            key = f"{ep['fault']}/{ep['severity']}" if ep["severity"] else ep["fault"]
            counts[key] = counts.get(key, 0) + 1
        per_ep = t["baseline_s"] + t["fault_s"] + t["recovery_s"]
        self.log(f"plan {self.campaign_id}: {len(episodes)} episodes, seed {seed}, git {manifest['git_hash']}, "
                 f"~{len(episodes) * per_ep / 3600:.1f} h + gates; cells {counts}")
        return manifest

    def load_manifest(self) -> dict[str, Any]:
        mpath = self.dir / "manifest.json"
        if not mpath.exists():
            raise SystemExit(f"{mpath} missing: run `plan` first")
        with open(mpath, encoding="utf-8") as f:
            return json.load(f)

    # -- pre-check -----------------------------------------------------------
    def precheck(self) -> None:
        self.log("pre-check: revert.sh all on every Cassandra node")
        res = self.parallel(self.revert_all, self.cass, max_workers=4)
        bad = {n: r for n, r in res.items() if isinstance(r, Exception) or not r.get("ok")}
        if bad:
            raise SystemExit(f"pre-check failed, revert.sh all not ok on: {bad}")
        first = self.cass[0]
        self.log(f"pre-check: nodetool status on {first}")
        out = self.tx.ssh(first, f"{self.remote['nodetool']} status", timeout=90)
        counts = parse_nodetool(out)
        if counts.get("UN", 0) != len(self.cass) or any(k != "UN" for k in counts):
            raise SystemExit(f"pre-check failed: nodetool status shows {counts}, expected UN x{len(self.cass)}")
        self.log(f"pre-check: workload status on {self.w0}")
        ws = self.remote["workload_script"]
        st = self.tx.ssh(self.w0, f"{ws} status", timeout=60)
        if "background: running" not in st:
            self.log("pre-check: background workload not running, starting it")
            self.tx.ssh(self.w0, f"{ws} background", timeout=120)
            st = self.tx.ssh(self.w0, f"{ws} status", timeout=60)
            if "background: running" not in st:
                raise SystemExit(f"pre-check failed: could not start the background workload: {st.strip()}")
        self.log("pre-check ok")

    # -- gates -------------------------------------------------------------
    def clock_gate(self, episode_id: int) -> bool:
        t = self.timings
        gate = float(t["clock_gate_ms"])
        nodes = [*self.cass, self.w0]
        for attempt in range(int(t["clock_gate_retries"]) + 1):
            res = self.parallel(lambda n: parse_chronyc(self.tx.ssh(n, "chronyc tracking", timeout=30)), nodes)
            bad = []
            for n in nodes:
                r = res[n]
                if isinstance(r, Exception):
                    rec = {"offset_ms": None, "stratum": None, "ok": False, "error": str(r)}
                else:
                    ok = (r["offset_ms"] is not None and abs(r["offset_ms"]) <= gate
                          and r["leap"] in ("", "Normal"))
                    rec = {"offset_ms": r["offset_ms"], "stratum": r["stratum"], "ok": ok}
                    if not ok:
                        rec["leap"] = r["leap"]
                self.append_jsonl("clock.jsonl", {"t": now_ms(), "episode_id": episode_id, "node": n, **rec})
                if not rec["ok"]:
                    bad.append((n, rec.get("offset_ms"), rec.get("error") or rec.get("leap")))
            # the controller's own offset (against public NTP) is recorded but does not gate
            if self.info.get("controller") and not self.dry and shutil.which("chronyc"):
                p = self.tx.local(["chronyc", "tracking"], timeout=15)
                r = parse_chronyc(p.stdout) if p.returncode == 0 else {"offset_ms": None, "stratum": None, "leap": ""}
                self.append_jsonl("clock.jsonl", {"t": now_ms(), "episode_id": episode_id,
                                                  "node": self.info["controller"], "offset_ms": r["offset_ms"],
                                                  "stratum": r["stratum"], "ok": True, "gated": False})
            if not bad:
                return True
            self.log(f"episode {episode_id}: clock gate failed (attempt {attempt + 1}): {bad}")
            if attempt < int(t["clock_gate_retries"]):
                self.tx.sleep(float(t["clock_gate_wait_s"]))
        return False

    def quiescence_gate(self, episode_id: int) -> bool:
        t = self.timings
        level = float(t["quiescence_level"])
        deadline = time.monotonic() + float(t["quiescence_timeout_s"])
        polls = 0
        while True:
            polls += 1
            res = self.parallel(lambda n: self.tx.http_json(self.url(n, "/status")), self.cass)
            bad: list[str] = []
            for n in self.cass:
                st = res[n]
                if isinstance(st, Exception):
                    bad.append(f"{n}: {st}")
                    continue
                targets = st.get("targets") if isinstance(st, dict) else None
                if not isinstance(targets, dict):
                    bad.append(f"{n}: no targets in /status")
                    continue
                for tgt, levels in targets.items():
                    for det in ("sigphi", "phi-cassandra"):
                        v = levels.get(det) if isinstance(levels, dict) else None
                        if v is None or float(v) >= level:
                            bad.append(f"{n}->{tgt} {det}={v}")
            if not bad:
                return True
            if polls == 1 or polls % 6 == 0:
                self.log(f"episode {episode_id}: waiting for quiescence ({len(bad)} pending, e.g. {bad[:3]})")
            if time.monotonic() >= deadline or (self.dry and polls >= 3):
                self.log(f"episode {episode_id}: quiescence timeout, still pending: {bad[:6]}")
                return False
            self.tx.sleep(float(t["quiescence_poll_s"]))

    # -- one episode -------------------------------------------------------
    def run_episode(self, ep: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
        eid, target, fault, sev = ep["episode_id"], ep["target"], ep["fault"], ep["severity"]
        gt: dict[str, Any] = {
            "episode_id": eid, "campaign_id": self.campaign_id, "target": target, "fault": fault, "severity": sev,
            "mechanism": None, "params": {}, "t_episode_start": None, "t_start": None, "t_end": None,
            "t_episode_end": None, "verified": False, "status": "failed", "notes": "",
        }
        if isinstance(self.tx, DryTransport):
            self.tx.current_episode = eid
        # the node to revert on failure/interrupt: none for the workload-driven controls
        # (a spike-single's target is a healthy coordinator, nothing is injected there)
        self.current_target = target if fault not in ("spike", "spike-single") else None
        ws = self.remote["workload_script"]
        cmd_to = int(self.remote.get("ssh_cmd_timeout_s", 120))
        try:
            if not self.clock_gate(eid):
                raise Aborted("clock gate: offset above clock_gate_ms after retries")
            if not self.quiescence_gate(eid):
                raise Aborted("quiescence gate: detectors not quiet within quiescence_timeout_s")
            gt["t_episode_start"] = self.tx.now_ms()
            self.tx.sleep(params["baseline_s"])
            if fault in ("spike", "spike-single"):
                # Both spikes are driven from w0; nothing is injected or reverted on any
                # Cassandra node. `spike` fans out over all nodes (target null); `spike-single`
                # goes through the episode's target as the only coordinator (A1 change 2).
                if fault == "spike-single":
                    if not target:
                        raise OrchestratorError("spike-single episode has no target (coordinator)")
                    coord_ip = self.nodes.get(target)
                    if not coord_ip:
                        raise OrchestratorError(f"no ip for coordinator {target} in the nodes file")
                    start_cmd = f"{ws} spike-single {coord_ip} && date +%s%3N"
                    running_line = "spike-single: running"
                    mech = "workload-spike-single"
                    sp_params = {"threads": 64, "duration_s": params["spike_duration_s"], "node": self.w0,
                                 "coordinator": target, "coordinator_ip": coord_ip}
                else:
                    start_cmd = f"{ws} spike && date +%s%3N"
                    running_line = "spike: running"
                    mech = "workload-spike"
                    sp_params = {"threads": 64, "duration_s": params["spike_duration_s"], "node": self.w0}
                out = self.tx.ssh(self.w0, start_cmd, timeout=cmd_to)
                lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
                if not lines or not lines[-1].isdigit():
                    raise OrchestratorError(f"{fault} start did not return a timestamp: {out.strip()[-120:]!r}")
                gt["t_start"] = int(lines[-1])
                gt["mechanism"] = mech
                gt["params"] = sp_params
                st = self.tx.ssh(self.w0, f"{ws} status", timeout=60)
                gt["verified"] = any(ln.strip().startswith(running_line) for ln in st.splitlines())
                if not gt["verified"]:
                    raise OrchestratorError(f"{fault} not running after start: {st.strip()!r}")
            else:
                j = self.tx.ssh_json(target, self.faults_cmd("inject.sh", fault, sev or "null"), timeout=cmd_to)
                if not j.get("ok"):
                    raise OrchestratorError(f"inject.sh not ok: {j.get('error')}")
                gt["t_start"] = int(j["t"])
                gt["mechanism"] = j.get("mechanism")
                gt["params"] = j.get("params", {})
                gt["verified"] = True
            self.tx.sleep(params["fault_s"])
            if fault in ("spike", "spike-single"):
                # the burst self-terminates on w0; nothing to revert anywhere
                gt["t_end"] = gt["t_start"] + int(params["spike_duration_s"]) * 1000
            else:
                to = int(self.remote.get("ssh_start_timeout_s", 420)) if fault == "crash" else cmd_to
                j = self.tx.ssh_json(target, self.faults_cmd("revert.sh", fault), timeout=to)
                if not j.get("ok"):
                    raise OrchestratorError(f"revert.sh not ok: {j.get('error')}")
                gt["t_end"] = int(j["t"])
            self.tx.sleep(params["recovery_s"])
            gt["t_episode_end"] = self.tx.now_ms()
            gt["status"] = "ok"
        except Aborted as e:
            gt["status"] = "aborted"
            gt["notes"] = str(e)
        except Interrupted:
            gt["notes"] = "interrupted by signal"
            raise
        except Exception as e:  # noqa: BLE001
            gt["status"] = "failed"
            gt["notes"] = f"{type(e).__name__}: {e}"
            self.log(f"episode {eid}: FAILED: {gt['notes']}")
            self.best_effort_revert(self.current_target, "after failure")
            if gt["t_episode_end"] is None:
                gt["t_episode_end"] = self.tx.now_ms()
        finally:
            self.current_target = None
        return gt

    # -- run -------------------------------------------------------------------
    def run(self, resume: bool = False) -> int:
        manifest = self.load_manifest()
        params = manifest["params"]
        episodes = manifest["episodes"]
        done: set[int] = set()
        gt_path = self.dir / "ground_truth.jsonl"
        if resume and gt_path.exists():
            with open(gt_path, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        rec = json.loads(line)
                        if rec.get("status") == "ok":
                            done.add(int(rec["episode_id"]))
            self.log(f"resume: {len(done)} episodes already ok, skipping them")
        queue = deque(ep for ep in episodes if ep["episode_id"] not in done)
        total = len(queue)
        if total == 0:
            self.log("nothing to run")
            return 0
        per_ep = params["baseline_s"] + params["fault_s"] + params["recovery_s"]
        self.log(f"run {self.campaign_id}: {total} episodes, ~{total * per_ep / 3600:.1f} h plus gates")
        self.install_signal_handlers()
        requeues: dict[int, int] = {}
        counts = {"ok": 0, "aborted": 0, "failed": 0}
        n_run = 0
        try:
            self.precheck()
            while queue:
                ep = queue.popleft()
                n_run += 1
                label = f"{ep['fault']}/{ep['severity'] or '-'} on {ep['target'] or '-'}"
                self.log(f"[{n_run}/{total + sum(requeues.values())}] episode {ep['episode_id']} {label}: start")
                try:
                    gt = self.run_episode(ep, params)
                except Interrupted as e:
                    self._cleanup_on_interrupt(ep, str(e))
                    return 130
                self.append_jsonl("ground_truth.jsonl", gt)
                counts[gt["status"]] += 1
                extra = ""
                if gt["status"] == "ok":
                    extra = f" fault_window={(gt['t_end'] - gt['t_start']) / 1000:.1f}s mech={gt['mechanism']}"
                elif gt["status"] == "aborted" and requeues.get(ep["episode_id"], 0) < int(self.timings["max_requeues"]):
                    requeues[ep["episode_id"]] = requeues.get(ep["episode_id"], 0) + 1
                    queue.append(ep)
                    extra = " -> re-queued at the end"
                self.log(f"[{n_run}] episode {ep['episode_id']} {label}: {gt['status']}{extra} {gt['notes']}".rstrip())
        except Interrupted as e:
            self._cleanup_on_interrupt(None, str(e))
            return 130
        valid = counts["ok"] / max(1, len(episodes))
        self.log(f"run {self.campaign_id} finished: {counts}; {valid:.0%} of {len(episodes)} episodes ok "
                 f"({'valid' if valid >= 0.9 else 'INVALID, < 90 %'} per PROTOCOL section 9)")
        return 0 if counts["failed"] == 0 else 1

    def _cleanup_on_interrupt(self, ep: dict[str, Any] | None, why: str) -> None:
        self._in_cleanup = True
        self.log(f"interrupted ({why}); reverting on the current target and exiting")
        target = self.current_target
        if target is None and ep is not None and ep["fault"] not in ("spike", "spike-single"):
            target = ep.get("target")
        self.best_effort_revert(target, "interrupt")
        if ep is not None:
            self.append_jsonl("ground_truth.jsonl", {
                "episode_id": ep["episode_id"], "campaign_id": self.campaign_id, "target": ep["target"],
                "fault": ep["fault"], "severity": ep["severity"], "mechanism": None, "params": {},
                "t_episode_start": None, "t_start": None, "t_end": None, "t_episode_end": now_ms(),
                "verified": False, "status": "failed", "notes": f"interrupted ({why})",
            })
        self.logf.flush()

    # -- collect -------------------------------------------------------------
    def collect(self, playbook: Path | None) -> int:
        nodes_dir = self.dir / "nodes"
        if playbook and playbook.exists() and shutil.which("ansible-playbook") and not self.dry:
            self.log(f"collect: ansible-playbook {playbook} -e campaign_id={self.campaign_id}")
            p = self.tx.local(["ansible-playbook", str(playbook), "-e", f"campaign_id={self.campaign_id}"],
                              timeout=3600, cwd=str(playbook.parent))
            sys.stdout.write(p.stdout[-4000:])
            if p.returncode != 0:
                self.log(f"collect: ansible failed ({p.returncode}): {p.stderr[-800:]}; falling back to rsync")
            else:
                return 0
        self.log("collect: rsync from every node")
        log_dir = self.remote["sigphi_log_dir"].rstrip("/")
        syslog = f"{self.remote['cassandra_log_dir'].rstrip('/')}/system.log"
        failed = []
        for n in self.cass:
            dest = nodes_dir / n
            dest.mkdir(parents=True, exist_ok=True)
            try:
                self.tx.rsync(n, f"{log_dir}/", f"{dest}/")
                self.tx.rsync(n, syslog, f"{dest}/system.log")
                self.log(f"collect: {n} done")
            except Exception as e:  # noqa: BLE001
                failed.append(n)
                self.log(f"collect: {n} FAILED: {e}")
        with open(self.dir / "collected.json", "w", encoding="utf-8") as f:
            json.dump({"campaign_id": self.campaign_id, "collected_at_ms": now_ms(), "nodes": self.cass,
                       "from": log_dir, "failed": failed}, f, indent=1)
        return 1 if failed else 0

    # -- overhead ------------------------------------------------------------
    def overhead(self) -> int:
        oc = self.cfg.get("overhead", {})
        repeats, window = int(oc.get("repeats", 5)), int(oc.get("window_s", 60))
        settle, idle = int(oc.get("settle_s", 30)), int(oc.get("idle_wait_s", 60))
        ws = self.remote["workload_script"]
        self.log(f"overhead: stopping the background workload on {self.w0}, waiting {idle}s for an idle cluster")
        self.tx.ssh(self.w0, f"{ws} stop", timeout=120)
        self.tx.sleep(idle)

        def toggle(enabled: bool) -> None:
            path = f"/control/signature/{'on' if enabled else 'off'}"
            res = self.parallel(lambda n: self.tx.http_get(self.url(n, path), timeout=10), self.cass)
            bad = {n: r for n, r in res.items() if isinstance(r, Exception) or r[0] != 200}
            if bad:
                raise OrchestratorError(f"signature toggle {path} failed on {bad}")

        def measure(n: str) -> dict[str, Any]:
            return self.tx.ssh_json(n, self.faults_cmd("measure_port7000.sh", str(window), sig_arg, sudo=False),
                                    timeout=window + 60)

        n_lines = 0
        try:
            for rep in range(1, repeats + 1):
                for enabled in (False, True):
                    sig_arg = "true" if enabled else "false"
                    self.log(f"overhead: rep {rep}/{repeats} signature {'on' if enabled else 'off'}: toggle, settle {settle}s, measure {window}s")
                    toggle(enabled)
                    self.tx.sleep(settle)
                    res = self.parallel(measure, self.cass)
                    for n in self.cass:
                        r = res[n]
                        if isinstance(r, Exception):
                            self.log(f"overhead: {n} measurement FAILED: {r}")
                            continue
                        r.setdefault("kind", "port7000")
                        r["rep"] = rep
                        self.append_jsonl("overhead.jsonl", r)
                        n_lines += 1
        finally:
            try:
                toggle(True)
            except Exception as e:  # noqa: BLE001
                self.log(f"WARNING: could not re-enable the signature everywhere: {e}")
            self.log(f"overhead: restarting the background workload on {self.w0}")
            try:
                self.tx.ssh(self.w0, f"{ws} background", timeout=120)
            except Exception as e:  # noqa: BLE001
                self.log(f"WARNING: could not restart the workload: {e}")
        self.log(f"overhead: {n_lines} port7000 lines appended to overhead.jsonl")
        return 0 if n_lines == 2 * repeats * len(self.cass) else 1

    # -- deploy --------------------------------------------------------------
    def deploy(self, faults_src: Path) -> int:
        files = sorted(str(p) for p in faults_src.glob("*.sh"))
        if not files:
            raise SystemExit(f"no *.sh in {faults_src}")
        dest = self.remote["faults_dir"]
        self.log(f"deploy: {len(files)} scripts -> {dest} on {len(self.cass)} nodes")
        for n in self.cass:
            self.tx.ssh(n, f"sudo -n mkdir -p {dest}", timeout=60)
            self.tx.scp(files, n, f"{dest}/")
            self.tx.ssh(n, f"sudo -n chmod 0755 {dest}/*.sh", timeout=60)
        # sanity: status.sh must run on every node
        res = self.parallel(lambda n: self.tx.ssh_json(n, self.faults_cmd("status.sh"), timeout=60), self.cass)
        bad = {n: r for n, r in res.items() if isinstance(r, Exception)}
        if bad:
            self.log(f"deploy: status.sh failed on {bad}")
            return 1
        self.log("deploy ok")
        return 0


def parse_ids(s: str) -> set[int]:
    return {int(x) for x in re.split(r"[,\s]+", s.strip()) if x} if s else set()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def default_results_dir() -> str:
    env = os.environ.get("SIGPHI_RESULTS_DIR")
    if env:
        return env
    if Path("/opt/sigphi/results").is_dir():
        return "/opt/sigphi/results"
    return str(SCRIPT_DIR.parent / "results")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, campaign=True):
        if campaign:
            sp.add_argument("--campaign-id", required=True)
        sp.add_argument("--matrix", default=str(SCRIPT_DIR / "matrix.yaml"))
        sp.add_argument("--nodes-file", default=None,
                        help="name->ip JSON (default: remote.nodes_file from matrix.yaml, /opt/sigphi/nodes.json)")
        sp.add_argument("--results-dir", default=default_results_dir())
        sp.add_argument("--dry-run", action="store_true", help="fake every ssh/http call, 10 ms sleeps")
        sp.add_argument("--dry-fail-inject", default="", help=argparse.SUPPRESS)
        sp.add_argument("--dry-abort", default="", help=argparse.SUPPRESS)

    sp = sub.add_parser("plan", help="write manifest.json with the seeded episode order")
    common(sp)
    sp.add_argument("--seed", type=int, required=True)
    sp.add_argument("--force", action="store_true", help="overwrite an existing manifest")

    sp = sub.add_parser("run", help="execute the episodes of manifest.json")
    common(sp)
    sp.add_argument("--resume", action="store_true", help="skip episodes already ok in ground_truth.jsonl")

    sp = sub.add_parser("collect", help="pull /var/log/sigphi from every node into results/<id>/nodes/")
    common(sp)
    sp.add_argument("--collect-playbook", default=str(SCRIPT_DIR.parent / "infra" / "ansible" / "collect.yml"))

    sp = sub.add_parser("overhead", help="port-7000 bytes with the signature off/on on an idle cluster")
    common(sp)

    sp = sub.add_parser("smoke", help="one episode per resource at high severity + crash + spike + spike-single")
    common(sp)
    sp.add_argument("--seed", type=int, default=1)
    sp.add_argument("--force", action="store_true")

    sp = sub.add_parser("deploy", help="scp faults/*.sh to /opt/sigphi/faults on every Cassandra node")
    common(sp, campaign=False)
    sp.add_argument("--faults-src", default=str(SCRIPT_DIR.parent / "faults"))
    sp.set_defaults(campaign_id="_deploy")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.nodes_file is None:
        with open(args.matrix, encoding="utf-8") as f:
            args.nodes_file = yaml.safe_load(f)["remote"].get("nodes_file", "/opt/sigphi/nodes.json")
    c = Campaign(args)
    if args.cmd == "plan":
        c.plan(args.seed, force=args.force)
        return 0
    if args.cmd == "run":
        return c.run(resume=args.resume)
    if args.cmd == "collect":
        return c.collect(Path(args.collect_playbook) if args.collect_playbook else None)
    if args.cmd == "overhead":
        return c.overhead()
    if args.cmd == "smoke":
        c.plan(args.seed, kind="smoke", force=args.force)
        return c.run()
    if args.cmd == "deploy":
        return c.deploy(Path(args.faults_src))
    return 2


if __name__ == "__main__":
    sys.exit(main())
