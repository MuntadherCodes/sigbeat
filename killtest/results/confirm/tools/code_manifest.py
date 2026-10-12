"""A10 9.1: the code manifest. SHA-256 of every git-tracked file under bin/, ktlib/, node/ and config/ (paths relative
to killtest/), one "<sha256>  <path>" line each, sorted. Written at the tag `confirm-prereg` to
results/confirm/CODE_MANIFEST.sha256 and committed; `kt-faults run` refuses to start on a host whose files differ
(faults.code_manifest in config/confirm.yaml).

Run from killtest/:  .venv/bin/python results/confirm/tools/code_manifest.py [--out PATH] [--check PATH]
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]                 # killtest/
DIRS = ("bin", "ktlib", "node", "config")


def tracked() -> list[str]:
    r = subprocess.run(["git", "ls-files", "--", *DIRS], capture_output=True, text=True, cwd=ROOT, check=True)
    return sorted(p for p in r.stdout.splitlines() if p and "__pycache__" not in p)


def manifest_text() -> str:
    return "".join(f"{hashlib.sha256((ROOT / p).read_bytes()).hexdigest()}  {p}\n" for p in tracked())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "results" / "confirm" / "CODE_MANIFEST.sha256"))
    ap.add_argument("--check", default=None, help="compare this manifest with the working tree instead")
    a = ap.parse_args(argv)
    if a.check:
        want = Path(a.check).read_text(encoding="utf-8")
        have = manifest_text()
        if want != have:
            print("differs", file=sys.stderr)
            return 1
        print("matches")
        return 0
    dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no", "--", *DIRS], capture_output=True,
                           text=True, cwd=ROOT).stdout.strip()
    if dirty:
        print(f"refusing: uncommitted changes under {', '.join(DIRS)}:\n{dirty}", file=sys.stderr)
        return 2
    Path(a.out).write_text(manifest_text(), encoding="utf-8")
    print(f"wrote {a.out} ({len(tracked())} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
