"""ssh helpers shared by the runner (repairs), the fault runner and the probes (standard library only)."""
from __future__ import annotations

import os
import shlex
import subprocess

SSH_OPTS = ["-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=10",
            "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=4"]


def ssh_cmd(user: str, host: str, command: str, key: str | None = None) -> list[str]:
    cmd = ["ssh", *SSH_OPTS]
    key = key or os.environ.get("KT_SSH_KEY")
    if key:
        cmd += ["-i", key]
    return cmd + [f"{user}@{host}", command]


def run(user: str, host: str, command: str, timeout: float | None = None, check: bool = False,
        dry_run: bool = False) -> subprocess.CompletedProcess:
    """Run one command on a host. In dry-run mode the command is only echoed."""
    if dry_run:
        print(f"[dry-run] ssh {user}@{host} {command}", flush=True)
        return subprocess.CompletedProcess(args=[host, command], returncode=0, stdout="", stderr="")
    return subprocess.run(ssh_cmd(user, host, command), capture_output=True, text=True, timeout=timeout, check=check)


# Stops the arm's `kt-runner hold` on the load generator (A10 deviation, 17 October 2026). The hold is matched with or
# without `--config <file>` before `hold` (the confirm runs pass one); "[k]" keeps the pattern from matching the shell
# that carries it. kt-runner's SIGTERM handler ends only the cassandra-stress sh wrapper, and the Java load would run on
# (results/killtest/DAY1.md:284), so the hold's whole process group gets SIGTERM, then SIGKILL after WAIT seconds.
# Groups <= 1 and the script's own group are never signalled. POSIX sh, one line, ends with status 0.
_STOP_HOLD = (
    "pat='[k]t-runner( --config [^ ]+)? hold --arm ARM( |$)'; me=$(ps -o pgid= -p $$ | tr -d ' '); "
    "pids=$(pgrep -f \"$pat\" | tr '\\n' ' '); gs=''; "
    "for p in $pids; do g=$(ps -o pgid= -p $p | tr -d ' '); case \" $gs \" in *\" $g \"*) ;; *) gs=\"$gs $g\";; esac; done; "
    "echo \"stop-hold ARM: matched pids [ $pids] groups [$gs ] own group $me\"; sent=''; "
    "for g in $gs; do case $g in ''|*[!0-9]*) ok=n;; *) if [ $g -gt 1 ] && [ $g != \"$me\" ]; then ok=y; else ok=n; fi;; esac; "
    "if [ $ok = y ]; then kill -TERM -$g && sent=\"$sent $g\"; else echo \"stop-hold ARM: group $g not signalled\"; fi; done; "
    "echo \"stop-hold ARM: SIGTERM to groups [$sent ]\"; left=''; i=0; "
    "while [ $i -lt WAIT ]; do left=''; for g in $sent; do pgrep -g $g >/dev/null && left=\"$left $g\"; done; "
    "[ -z \"$left\" ] && break; sleep 1; i=$((i+1)); done; "
    "for g in $left; do echo \"stop-hold ARM: group $g still running after WAIT s: $(pgrep -a -g $g | cut -c1-100 | tr '\\n' ';') SIGKILL\"; "
    "kill -KILL -$g; done; echo \"stop-hold ARM: still running after SIGTERM [$left ]\"; true"
)


def stop_hold_cmd(arm: str, wait_s: int = 30) -> str:
    """The shell command that stops the arm's `kt-runner hold` and everything in its process group."""
    return _STOP_HOLD.replace("ARM", arm).replace("WAIT", str(int(wait_s)))


def stop_hold(user: str, host: str, arm: str, dry_run: bool = False) -> subprocess.CompletedProcess:
    """Stop the arm's hold on the load generator and print what was matched, signalled and left running."""
    r = run(user, host, stop_hold_cmd(arm), timeout=120, dry_run=dry_run)
    for line in (r.stdout or "").splitlines():
        print(f"{host}: {line}", flush=True)
    return r


def quote(*parts: str) -> str:
    return " ".join(shlex.quote(str(p)) for p in parts)
