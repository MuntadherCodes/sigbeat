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


def quote(*parts: str) -> str:
    return " ".join(shlex.quote(str(p)) for p in parts)
