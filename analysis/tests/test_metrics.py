import numpy as np
import pandas as pd
import pytest

import metrics as M
from replay import EVENT_COLUMNS, _cols_to_df


def _events(rows):
    cols = {c: [] for c in EVENT_COLUMNS}
    for r in rows:
        for c in EVENT_COLUMNS:
            cols[c].append(r.get(c))
    for i, k in enumerate(cols["kind"]):
        if cols["suspect"][i] is None:
            cols["suspect"][i] = cols["to"][i] == "S"
        if cols["level"][i] is None:
            cols["level"][i] = 0.0
    return _cols_to_df(cols)


def tr(t, monitor, target, det, to, level=10.0, attribution=None):
    return {"kind": "transition", "t": t, "monitor": monitor, "target": target, "detector": det,
            "from": "T" if to == "S" else "S", "to": to, "level": level, "attribution": attribution}


def sample(t, monitor, target, det, suspect=False, level=0.0, attribution=None):
    return {"kind": "sample", "t": t, "monitor": monitor, "target": target, "detector": det,
            "suspect": suspect, "level": level, "attribution": attribution}


GT = [
    {"episode_id": 1, "target": "n01", "fault": "cpu", "severity": "high", "status": "ok",
     "t_start": 100_000, "t_end": 220_000},
    {"episode_id": 2, "target": "n02", "fault": "crash", "severity": None, "status": "ok",
     "t_start": 400_000, "t_end": 560_000},
    {"episode_id": 3, "target": None, "fault": "spike", "severity": None, "status": "ok",
     "t_start": 700_000, "t_end": 760_000},
    # PROTOCOL §11 A1: single-node spike through coordinator n03 (healthy, no fault)
    {"episode_id": 4, "target": "n03", "fault": "spike-single", "severity": None, "status": "ok",
     "t_start": 900_000, "t_end": 960_000},
]


def test_dedupe_ground_truth():
    lines = [{"episode_id": 3, "status": "aborted", "t_start": None},
             {"episode_id": 1, "status": "ok", "t_start": 1},
             {"episode_id": 3, "status": "ok", "t_start": 5},
             {"episode_id": 3, "status": "failed", "t_start": 9},
             {"episode_id": 2, "status": "aborted", "t_start": None},
             {"episode_id": 2, "status": "failed", "t_start": 7}]
    out = M.dedupe_ground_truth(lines)
    assert [g["episode_id"] for g in out] == [1, 2, 3]
    assert out[2]["status"] == "ok" and out[2]["t_start"] == 5
    assert out[1]["status"] == "failed"
    assert M.campaign_validity({"episodes": [1, 2, 3, 4]}, out) == {"planned": 4, "ok": 2, "fraction_ok": 0.5, "valid": False}


def test_windows_classification():
    w = M.Windows(GT)
    c = w.classify_scalar
    assert c(99_999, "n01") == 0                     # before injection: baseline
    assert c(100_000, "n01") == 4                    # own fault window
    assert c(220_000 + 29_999, "n01") == 4           # 30 s grace after revert
    assert c(220_000 + 30_000, "n01") == 0
    assert c(150_000, "n02") == 2                    # other target's fault window: healthy, other_fault
    assert c(150_000, "n03") == 2
    assert c(230_000, "n02") == 0                    # grace applies to the target only
    assert c(450_000, "n02") == 4                    # crash target
    assert c(560_000 + 10_000, "n01") == 3           # 30 s after crash restart, every node
    assert c(560_000 + 30_000, "n01") == 0
    assert c(720_000, "n03") == 1                    # spike
    assert c(760_000, "n03") == 0
    codes = w.classify(np.array([720_000, 450_000]), np.array(["n01", "n02"]))
    assert list(codes) == [1, 4]


def test_spike_single_classification_and_episodes():
    w = M.Windows(GT)
    c = w.classify_scalar
    assert c(930_000, "n03") == 5 and c(930_000, "n01") == 5     # spike-single: every target, own code
    assert M.CAT_NAMES[5] == "spike_single" and 5 in M.HEALTHY_CODES
    assert c(899_999, "n03") == 0 and c(960_000, "n03") == 0
    assert c(720_000, "n03") == 1                                # cluster-wide spike keeps code 1
    # the coordinator's spike-single window is healthy: a fault window of the same node wins over it
    gt2 = GT + [{"episode_id": 5, "target": "n03", "fault": "cpu", "severity": "low", "status": "ok",
                 "t_start": 950_000, "t_end": 1_000_000}]
    w2 = M.Windows(gt2)
    assert w2.classify_scalar(955_000, "n03") == 4 and w2.classify_scalar(955_000, "n01") == 2
    eps = M.spike_episodes(GT)
    assert [g["episode_id"] for g in eps] == [3, 4]
    assert [g["episode_id"] for g in M.spike_episodes(GT, ("spike",))] == [3]
    assert [g["episode_id"] for g in M.spike_episodes(GT, ("spike-single",))] == [4]
    assert M.spike_coordinator(eps[0]) is None and M.spike_coordinator(eps[1]) == "n03"
    # spike-single is not a fault episode: no detection time, no own-fault window
    assert all(g["fault"] != "spike-single" for g in M.fault_episodes(GT))


def test_spike_single_accounting():
    pairs = (("n01", "n03"), ("n02", "n03"), ("n01", "n02"), ("n03", "n01"))
    rows = [sample(900_000 + i * 1000, m, t, d) for i in range(60) for m, t in pairs for d in ("sigphi", "sigphi-rel", "phi-cassandra")]
    rows += [sample(700_000 + i * 1000, m, t, d) for i in range(60) for m, t in pairs for d in ("sigphi", "sigphi-rel", "phi-cassandra")]
    # sigphi: two mistakes on the coordinator (from two monitors), one on another node; phi-cassandra: none
    rows += [tr(910_000, "n01", "n03", "sigphi", "S"), tr(912_000, "n01", "n03", "sigphi", "T"),
             tr(920_000, "n02", "n03", "sigphi", "S"), tr(921_000, "n02", "n03", "sigphi", "T"),
             tr(930_000, "n01", "n02", "sigphi", "S"), tr(931_000, "n01", "n02", "sigphi", "T"),
             tr(710_000, "n03", "n01", "sigphi-rel", "S")]     # one mistake in the cluster-wide spike
    ev = _events(rows)
    sm = M.spike_mistakes(ev, GT, "c")
    assert list(sm.columns) == M.SPIKE_COLUMNS
    assert set(sm["spike_kind"]) == {"spike", "spike-single"}
    ss = sm[sm["spike_kind"] == "spike-single"].set_index("detector")
    assert (ss["coordinator"] == "n03").all() and (ss["episode_id"] == 4).all()
    assert ss.loc["sigphi", "mistakes"] == 3 and ss.loc["sigphi", "mistakes_coord"] == 2 and ss.loc["sigphi", "mistakes_other"] == 1
    assert ss.loc["sigphi", "pair_seconds"] == 240 and ss.loc["sigphi", "pair_seconds_coord"] == 120 and ss.loc["sigphi", "pair_seconds_other"] == 120
    assert ss.loc["sigphi", "mistakes_per_monitor_hour"] == pytest.approx(3 / (240 / 3600))
    assert ss.loc["phi-cassandra", "mistakes"] == 0 and ss.loc["phi-cassandra", "mistakes_coord"] == 0
    cw = sm[sm["spike_kind"] == "spike"].set_index("detector")
    assert cw["coordinator"].isna().all() and cw["mistakes_coord"].isna().all()
    assert cw.loc["sigphi-rel", "mistakes"] == 1 and cw.loc["sigphi", "mistakes"] == 0
    # healthy-time tables: spike and spike_single are separate rows, both healthy and counted in all_healthy
    w = M.Windows(GT)
    mk = M.mistakes(ev, w, "c")["table"]
    t = mk[mk["detector"] == "sigphi"].set_index("category")
    assert list(t.index) == ["baseline", "spike", "spike_single", "other_fault", "all_healthy"]
    assert t.loc["spike_single", "mistakes"] == 3 and t.loc["spike_single", "healthy_hours"] == pytest.approx(240 / 3600)
    assert t.loc["spike_single", "lambda_M"] == pytest.approx(3 / (240 / 3600))
    assert t.loc["spike", "mistakes"] == 0 and t.loc["all_healthy", "mistakes"] == 3
    assert t.loc["all_healthy", "healthy_hours"] == pytest.approx(480 / 3600)
    pa = M.query_accuracy(ev, w, "c")
    pa = pa[pa["detector"] == "sigphi"].set_index("category")
    assert pa.loc["spike_single", "n_samples"] == 240 and pa.loc["spike", "n_samples"] == 240
    assert pa.loc["spike_single", "P_A"] == 1.0
    # sigphi-rel attribution runs through the same code path
    at = M.attribution(ev, GT, 120, "c", detector="sigphi-rel")
    assert set(at) == {"pairs", "episodes", "confusion_pairs", "confusion_episodes"}


def test_detection_time_and_censoring():
    ev = _events([
        tr(100_000, "n02", "n01", "sigphi", "S"),          # exactly at t_start: not "after"
        tr(103_500, "n02", "n01", "sigphi", "S"),
        tr(105_000, "n02", "n01", "sigphi", "T"),
        tr(110_000, "n02", "n01", "sigphi", "S"),
        tr(221_000, "n03", "n01", "sigphi", "S"),          # after the 120 s window
        tr(150_000, "n03", "n01", "phi-cassandra", "S"),
        sample(90_000, "n02", "n01", "sigphi"), sample(90_000, "n03", "n01", "sigphi"),
        sample(90_000, "n02", "n01", "phi-cassandra"), sample(90_000, "n03", "n01", "phi-cassandra"),
    ])
    td = M.detection_times(ev, GT, 120, "c")
    td = td[td["episode_id"] == 1].set_index(["monitor", "detector"])
    assert td.loc[("n02", "sigphi"), "T_D"] == 3.5 and not td.loc[("n02", "sigphi"), "censored"]
    assert td.loc[("n03", "sigphi"), "T_D"] == 120.0 and td.loc[("n03", "sigphi"), "censored"]
    assert td.loc[("n02", "phi-cassandra"), "censored"]
    assert td.loc[("n03", "phi-cassandra"), "T_D"] == 50.0
    ep = M.episode_detection_times(td.reset_index()).set_index("detector")
    assert ep.loc["sigphi", "T_D_median"] == pytest.approx((3.5 + 120) / 2) and not ep.loc["sigphi", "censored"]
    assert ep.loc["sigphi", "T_D_first"] == 3.5 and ep.loc["sigphi", "n_censored"] == 1
    assert ep.loc["phi-cassandra", "T_D_first"] == 50.0
    # explicit monitor list: absent monitors are censored
    td2 = M.detection_times(ev, GT, 120, "c", monitors=["n02", "n03", "n04"], detectors=["sigphi"])
    assert len(td2[td2["episode_id"] == 1]) == 3
    assert td2[(td2["episode_id"] == 1) & (td2["monitor"] == "n04")]["censored"].item()


def test_mistake_rate_units_and_healthy_time():
    rows = []
    # 3600 healthy samples for (n02 -> n01, sigphi) in baseline; 2 mistakes -> 2 per monitor-hour
    for i in range(3600):
        rows.append(sample(1_000_000 + i * 1000, "n02", "n01", "sigphi"))
    rows += [tr(1_500_000, "n02", "n01", "sigphi", "S"), tr(1_510_000, "n02", "n01", "sigphi", "T"),
             tr(2_000_000, "n02", "n01", "sigphi", "S"), tr(2_004_000, "n02", "n01", "sigphi", "T"),
             tr(150_000, "n02", "n01", "sigphi", "S"),       # inside n01's fault window: not a mistake
             tr(240_000, "n02", "n01", "sigphi", "S"),       # inside the 30 s grace: not a mistake
             tr(570_000, "n02", "n01", "sigphi", "S")]       # 30 s after the crash restart: not a mistake
    # samples inside non-healthy windows must not count as healthy time
    rows += [sample(150_000 + i * 1000, "n02", "n01", "sigphi", suspect=True) for i in range(10)]
    rows += [sample(720_000 + i * 1000, "n02", "n01", "sigphi", suspect=(i < 5)) for i in range(20)]
    ev = _events(rows)
    w = M.Windows(GT)
    mk = M.mistakes(ev, w, "c")
    t = mk["table"].set_index("category")
    assert t.loc["all_healthy", "mistakes"] == 2
    assert t.loc["all_healthy", "healthy_hours"] == pytest.approx((3600 + 20) / 3600)
    assert t.loc["baseline", "lambda_M"] == pytest.approx(2.0)
    assert t.loc["spike", "mistakes"] == 0 and t.loc["spike", "healthy_hours"] == pytest.approx(20 / 3600)
    d = mk["durations"].iloc[0]
    assert d["n_mistakes"] == 2 and d["T_M"] == pytest.approx((10 + 4) / 2) and d["T_MR"] == pytest.approx(500.0)
    pa = M.query_accuracy(ev, w).set_index("category")
    assert pa.loc["baseline", "P_A"] == 1.0
    assert pa.loc["spike", "P_A"] == pytest.approx(0.75)
    assert pa.loc["all_healthy", "n_samples"] == 3620


def test_spike_mistakes_and_attribution():
    rows = [sample(700_000 + i * 1000, m, t, d) for i in range(60) for m, t in (("n02", "n01"), ("n01", "n02"))
            for d in ("sigphi", "phi-cassandra")]
    rows += [tr(710_000, "n02", "n01", "sigphi", "S"), tr(711_000, "n02", "n01", "sigphi", "T"),
             tr(750_000, "n01", "n02", "sigphi", "S")]
    rows += [tr(101_000, "n02", "n01", "sigphi", "S", attribution="cpu"),
             tr(102_000, "n03", "n01", "sigphi", "S", attribution="mem"),
             sample(110_000, "n03", "n01", "sigphi", True, 30.0, "cpu"),
             sample(110_000, "n02", "n01", "sigphi", True, 30.0, "cpu")]
    ev = _events(rows)
    sm = M.spike_mistakes(ev, GT, "c")
    sm = sm[sm["spike_kind"] == "spike"].set_index("detector")
    assert sm.loc["sigphi", "mistakes"] == 2 and sm.loc["sigphi", "pair_seconds"] == 120
    assert sm.loc["sigphi", "mistakes_per_monitor_hour"] == pytest.approx(2 / (120 / 3600))
    assert sm.loc["phi-cassandra", "mistakes"] == 0
    at = M.attribution(ev, GT, 120, "c")
    p = at["pairs"].set_index("monitor")
    assert p.loc["n02", "correct_first"] and not p.loc["n03", "correct_first"]
    assert p.loc["n03", "correct_max"] and p.loc["n02", "correct_max"]
    e = at["episodes"].iloc[0]
    assert e["detected"] and e["attr_first"] == "unattributed" and e["attr_max"] == "cpu"   # 1-1 vote -> tie
    assert at["confusion_pairs"].loc["cpu", "cpu"] == 1 and at["confusion_pairs"].loc["cpu", "mem"] == 1


def test_iaso_majority_from_synthetic():
    from conftest import SYNTHETIC
    df = M.iaso_majority_events(SYNTHETIC)
    assert set(df["detector"]) == {"iaso-majority"} and set(df["monitor"]) == {"controller"}
    trs = df[df["kind"] == "transition"]
    assert (trs["target"] == "n02").any()      # the crash target is convicted by the majority
    assert (df["level"] <= 1.0).all()
