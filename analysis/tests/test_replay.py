import filecmp
import json
import os
import subprocess
import sys

import pandas as pd
import pytest

import detectors as D
import metrics as M
import replay as R
from conftest import ANALYSIS, SYNTHETIC


@pytest.fixture(scope="module")
def events():
    man = M.load_manifest(SYNTHETIC)
    return R.replay_campaign(SYNTHETIC, man["params"]["detectors"])


def test_synthetic_layout_present():
    for f in ("manifest.json", "ground_truth.jsonl", "clock.jsonl", "overhead.jsonl"):
        assert os.path.isfile(os.path.join(SYNTHETIC, f))
    for n in ("n01", "n02", "n03"):
        for f in ("trace.jsonl", "oob.jsonl", "echo.jsonl"):
            assert os.path.isfile(os.path.join(SYNTHETIC, "nodes", n, f))


def test_replay_is_deterministic(events, tmp_path):
    man = M.load_manifest(SYNTHETIC)
    again = R.replay_campaign(SYNTHETIC, man["params"]["detectors"], jobs=2)
    pd.testing.assert_frame_equal(events.reset_index(drop=True), again.reset_index(drop=True))
    # CLI twice -> byte-identical files
    for i in (1, 2):
        out = tmp_path / f"r{i}"
        subprocess.run([sys.executable, os.path.join(ANALYSIS, "replay.py"), "--campaign", SYNTHETIC,
                        "--out", str(out)], check=True, capture_output=True)
    for n in ("n01", "n02", "n03"):
        a = tmp_path / "r1" / "nodes" / n / "events.jsonl"
        b = tmp_path / "r2" / "nodes" / n / "events.jsonl"
        assert a.is_file() and filecmp.cmp(a, b, shallow=False)


def test_event_format_and_schedule(tmp_path):
    out = tmp_path / "r"
    subprocess.run([sys.executable, os.path.join(ANALYSIS, "replay.py"), "--campaign", SYNTHETIC,
                    "--out", str(out), "--detectors", "sigphi", "phi-cassandra", "phi-oob"], check=True, capture_output=True)
    lines = [json.loads(l) for l in open(out / "nodes" / "n02" / "events.jsonl")]
    assert lines and {l["kind"] for l in lines} == {"transition", "sample"}
    keys = [(l["t"], l["target"], l["detector"], 0 if l["kind"] == "transition" else 1) for l in lines]
    assert keys == sorted(keys)
    for l in lines:
        assert l["monitor"] == "n02" and l["target"] in ("n01", "n03")
        if l["kind"] == "sample":
            assert l["t"] % 1000 == 0 and isinstance(l["suspect"], bool) and "level" in l
        else:
            assert {l["from"], l["to"]} == {"T", "S"} and "threshold" in l
        if l["detector"] == "sigphi":
            assert set(l["components"]) <= {"time", "cpu", "mem", "disk", "net", "stale"}
            assert l["attribution"] in ("cpu", "mem", "disk", "net", "unattributed")
            assert "sig_age_ms" in l
        elif l["detector"] == "phi-oob":
            assert isinstance(l["oob_flag"], bool)
        else:
            assert "components" not in l and "attribution" not in l
    # one sample per tick per (detector, target)
    samples = [l for l in lines if l["kind"] == "sample"]
    ticks = sorted({l["t"] for l in samples})
    assert all(b - a == 1000 for a, b in zip(ticks, ticks[1:]))
    per_tick = {}
    for l in samples:
        per_tick.setdefault(l["t"], set()).add((l["detector"], l["target"]))
    assert all(len(v) == 6 for t, v in per_tick.items() if t > ticks[0] + 5000)


def test_sigphi_earlier_than_phi_cassandra_and_crash_seen_by_all(events):
    gt = M.load_ground_truth(SYNTHETIC)
    td = M.detection_times(events, gt, 120, "syn")
    ep = M.episode_detection_times(td)
    piv = ep.pivot_table(index="episode_id", columns="detector", values="T_D_median")
    for g in M.fault_episodes(gt):
        if g["fault"] in M.FAIL_SLOW:
            assert piv.loc[g["episode_id"], "sigphi"] < piv.loc[g["episode_id"], "phi-cassandra"]
            assert piv.loc[g["episode_id"], "sigphi"] < 30
        else:  # crash: every detector at every monitor detects inside the window
            sub = td[td["episode_id"] == g["episode_id"]]
            assert len(sub) == len(D.DETECTOR_KEYS) * 2 and not sub["censored"].any()
            assert (sub["T_D"] < 60).all()
    # attribution names the injected resource at every monitor
    at = M.attribution(events, gt, 120)
    assert at["pairs"]["detected"].all() and at["pairs"]["correct_first"].all()


def test_arrival_before_tick_at_equal_timestamp():
    # an arrival at exactly a tick instant is processed first: the tick then sees t_last == tick
    trace = [(1000, 0, "x", None), (2000, 1, "x", None), (3000, 2, "x", None)]
    cols = R.replay_monitor("m", trace, [], [], ["timeout"], R.merge_params(None), emit_samples=True)
    df = R._cols_to_df(cols)
    s = df[df["kind"] == "sample"]
    assert list(s["t"]) == [1000, 2000, 3000] and list(s["level"]) == [0.0, 0.0, 0.0]


def test_missing_side_inputs_skip_detectors():
    trace = [(1000 * i, i, "x", None) for i in range(5)]
    cols = R.replay_monitor("m", trace, [], [], ["phi-oob", "iaso", "timeout"], R.merge_params(None))
    assert set(cols["detector"]) == {"timeout"}
