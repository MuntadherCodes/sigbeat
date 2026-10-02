"""Sealing and integrity helpers: committed-model check, ingest audit, final-verdict merge."""
import json
import os
import subprocess

import pytest

from ktlib.analysis import stages as S


def _git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True,
                   env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                            GIT_COMMITTER_EMAIL="t@t"))


def test_model_committed_with_relative_and_absolute_work(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "results" / "work" / "frozen").mkdir(parents=True)
    _git(repo, "init", "-q")
    mp = repo / "results" / "work" / "frozen" / "model.json"
    mp.write_text("{}")
    assert S.model_committed(str(repo / "results" / "work")) is False          # in a repo, not committed
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "freeze")
    monkeypatch.chdir(repo)
    assert S.model_committed("results/work") is True                           # relative --work (the README's)
    assert S.model_committed(str(repo / "results" / "work")) is True
    mp.write_text('{"edited": true}')
    assert S.model_committed("results/work") is False
    outside = tmp_path / "plain" / "frozen"
    outside.mkdir(parents=True)
    (outside / "model.json").write_text("{}")
    assert S.model_committed(str(tmp_path / "plain")) is None                  # not a repository


def test_sealed_breach_reads_the_log_not_only_the_tables(tmp_path):
    w = tmp_path / "work"
    w.mkdir()
    (w / "ingest_log.jsonl").write_text(json.dumps({"time": 1, "days": [2, 3]}) + "\n")
    assert S._sealed_breach(str(w), {}) == []
    with open(w / "ingest_log.jsonl", "a") as f:
        f.write(json.dumps({"time": 2, "days": [2, 3, 4]}) + "\n")
        f.write(json.dumps({"time": 3, "days": [2, 3]}) + "\n")                 # re-ingesting 2-3 does not hide it
    assert len(S._sealed_breach(str(w), {})) == 1


def _stage(work, name, obj):
    os.makedirs(os.path.join(work, "stages"), exist_ok=True)
    with open(os.path.join(work, "stages", f"{name}.json"), "w") as f:
        json.dump(obj, f)


def test_final_merges_real_faults(tmp_path):
    work = str(tmp_path)
    fields = {f: {"verdict": "go", "parts": {}} for f in ("F2", "F3", "F5", "F7", "F11", "LINK")}
    _stage(work, "verdict", {"test_days": [4], "arms": {"shared": {"fields": fields}}})
    _stage(work, "faults", {"summary": {"shared": {
        "cpu:F3": {"field": "F3", "status": "kill"},
        "cpu_large:F3": {"field": "F3", "status": "go"},
        "mem:F5": {"field": "F5", "status": "between"},
        "disk:F7": {"field": "F7", "status": "go"},
        "ddelay:F7": {"field": "F7", "status": "go"},
        "net:F11": {"field": "F11", "status": "go"},
        "net:LINK": {"field": "LINK", "status": "n/a"}}}})
    fin = S.stage_final(work, {})["arms"]["shared"]["fields"]
    assert fin["F3"]["final"].startswith("kill (real faults: cpu:F3")
    assert fin["F5"]["final"].startswith("conditional (real faults between")
    assert fin["F7"]["final"] == "go" and fin["F11"]["final"] == "go" and fin["F2"]["final"] == "go"
    assert fin["LINK"]["final"].startswith("conditional (real-fault check not judged: net")
    res = S.read_json(S.stage_path(work, "final"))["arms"]["shared"]["resources"]
    assert res["cpu"]["status"] == "kept"                                     # F2 still passes


def test_write_stage_keeps_history(tmp_path):
    work = str(tmp_path)
    S.write_stage(work, "verdict", {"x": 1})
    assert S.read_json(S.stage_path(work, "verdict"))["previous_runs"] == 0
    S.write_stage(work, "verdict", {"x": 2})
    assert S.read_json(S.stage_path(work, "verdict"))["previous_runs"] == 1
    assert len(os.listdir(os.path.join(work, "stages", "history"))) == 1
