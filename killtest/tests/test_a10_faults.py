"""A10 WP6: the detection window and other lines, the real-fault shift window, single-level and both-loads rules,
configurable targets, the slowed-node gate, T_D from a CUSUM below threshold at onset, attribution and the
hypotheses. Defaults are the kill test's behaviour (config/killtest.yaml and its hash unchanged)."""
import copy
import json
import math
import os
from types import SimpleNamespace

import numpy as np
import pytest

from ktlib import config as KC
from ktlib.analysis import checks as C
from ktlib.analysis import stages as S

CFG = KC.load()
CONFIRM = KC.load(os.path.join(os.path.dirname(__file__), "..", "config", "confirm.yaml"))
INF = float("inf")


def _with(cfg, **kw):
    c = copy.deepcopy(cfg)
    for k, v in kw.items():
        node = c
        path = k.split("__")
        for p in path[:-1]:
            node = node.setdefault(p, {})
        node[path[-1]] = v
    KC.check_switches(c)
    return c


# ------------------------------------------------------------------ settings
def test_defaults_are_the_kill_test():
    o = KC.optional
    assert o(CFG, ("analysis", "detection", "window_s")) == 600
    assert o(CFG, ("analysis", "detection", "report_lines_s")) is None
    assert o(CFG, ("analysis", "real_faults", "shift_end_s")) is None
    assert o(CFG, ("analysis", "real_faults", "single_level")) == ["cpu_large", "ddelay"]
    assert o(CFG, ("analysis", "real_faults", "both_loads_required")) is False
    assert o(CFG, ("analysis", "real_faults", "targets")) is None
    assert o(CFG, ("analysis", "real_faults", "td_rule")) == "first_crossing"
    assert o(CFG, ("analysis", "real_faults", "slowed_gate")) == []
    assert o(CFG, ("analysis", "hypotheses")) is None and o(CFG, ("analysis", "attribution")) is None
    from ktlib.episodes import TARGETS
    assert S.fault_targets(CFG) == TARGETS
    assert S.config_hash(CFG) == "8210925b8eb911ad46293f34ab834ef032183a31aae82c3ee306fee4e9483618"


def test_confirm_settings():
    a = CONFIRM["analysis"]
    assert a["detection"]["window_s"] == 1200 and a["detection"]["go_median_s"] == 600
    assert a["detection"]["kill_median_s_at_50"] == 600 and a["detection"]["report_lines_s"] == [120]
    rf = a["real_faults"]
    assert rf["shift_end_s"] == 300 and rf["censor_s"] == 900 and rf["single_level"] == ["cpu_large"]
    assert rf["both_loads_required"] and rf["td_rule"] == "below_at_onset" and rf["slowed_gate"] == ["ddelay", "mem"]
    assert S.fault_targets(CONFIRM) == {"net": ["F11", "LINKR"], "ddelay": ["F7"], "cpu": ["F3"], "cpu_large": ["F3"]}
    assert set(a["hypotheses"]) == {"H-NET", "H-DISK"} and a["attribution"]["margin"] == 1.0
    assert "LINK" not in sum(a["attribution"]["resources"].values(), [])


def test_bad_settings_are_refused():
    for kw in (dict(analysis__detection__window_s=605), dict(analysis__detection__window_s=0),
               dict(analysis__detection__report_lines_s=[]), dict(analysis__real_faults__shift_end_s=-1),
               dict(analysis__real_faults__single_level=["nope"]), dict(analysis__real_faults__td_rule="x"),
               dict(analysis__real_faults__both_loads_required="yes"),
               dict(analysis__real_faults__targets={"net": "F11"}), dict(analysis__hypotheses={"H": {"fields": []}}),
               dict(analysis__attribution={"resources": {}})):
        with pytest.raises(SystemExit):
            _with(CFG, **kw)


# ------------------------------------------------------------------ detection
def test_other_lines_are_reported_beside():
    det = {0.25: {"n": 10, "median_s": 300.0}, 0.5: {"n": 10, "median_s": 200.0}}
    c = _with(CFG, analysis__detection__go_median_s=600, analysis__detection__kill_median_s_at_50=600,
              analysis__detection__report_lines_s=[120])
    j = C.judge_detection(det, c)
    assert j["status"] == C.GO and j["other_lines"] == {"120": C.KILL}
    assert "other_lines" not in C.judge_detection(det, CFG)


def test_detection_window_sets_the_contiguous_run(monkeypatch):
    """A unit with 100 contiguous rows has onsets for a 600-s window (60 intervals) but none for 1,200 s (120)."""
    n = 100
    U = SimpleNamespace(g=np.arange(n), bin=np.zeros(n, int))
    ps = SimpleNamespace(units={"n01": U}, kind="cont", n_bins=11, knee_ok=lambda u, k: np.ones(n, bool))
    m = SimpleNamespace(h=5.0)
    monkeypatch.setattr(C.K, "cont_increments", lambda e, *a, **k: np.zeros(len(e)))
    monkeypatch.setattr(C.K, "run_windows", lambda ell, st, g0, W, h, shift_ell=None: np.full(len(st), 3))
    E = {"n01": np.zeros(n)}
    rng = np.random.default_rng(0)
    d600 = C.detection(ps, E, None, {"n01": m}, CFG, rng, losses=[0.25])
    d1200 = C.detection(ps, E, None, {"n01": m}, _with(CFG, analysis__detection__window_s=1200), rng, losses=[0.25])
    assert d600[0.25]["n"] == n - 60 - 1 and d600[0.25]["median_s"] == 40.0
    assert d1200[0.25]["n"] == 0


# ------------------------------------------------------------------ windows and status rules
def test_shift_window_ends_after_shift_end_s():
    ep = {"fault_start": 1000.0, "fault_end": 1900.0, "baseline_start": 700.0}
    w = S._episode_windows(ep, CFG)
    assert w["fault"] == (1060.0, 1900.0) and w["base"] == (700.0, 1000.0) and w["end"] == 1900.0
    w = S._episode_windows(ep, _with(CFG, analysis__real_faults__shift_end_s=300))
    assert w["fault"] == (1060.0, 1300.0) and w["end"] == 1900.0                 # fault minutes 2-5


def _lv(*lbs):
    return {lvl: {"kind": "cont", "lb_D0": lb} for lvl, lb in zip((60, 85), lbs) if lb is not None}


def test_fault_status_rules():
    a = CFG["analysis"]["real_faults"]
    assert S._fault_status(_lv(1.2, 1.1), a, "net", CFG) == C.GO
    assert S._fault_status(_lv(1.2, None), a, "net", CFG) == C.GO            # kill test: whatever level exists
    assert S._fault_status(_lv(1.2, 0.1), a, "ddelay", CFG) == C.GO          # single-level: 60% only
    c = CONFIRM
    assert S._fault_status(_lv(1.2, None), a, "net", c) == C.NA              # both loads needed: not evaluable
    assert S._fault_status(_lv(1.2, 0.1), a, "ddelay", c) == C.BETWEEN       # disk delay now at both loads
    assert S._fault_status(_lv(0.5, 0.6), a, "ddelay", c) == C.KILL
    assert S._fault_status(_lv(1.2, None), a, "cpu_large", c) == C.GO


def _ep(n, fault, level, node, shift, slowed=None, td=None, field="F7"):
    e = {"arm": "dedicated", "n": n, "fault": fault, "level_pct": level, "node": node,
         "fields": {field: {"field": field, "shift_D0": shift, "se_D0": 0.1, "td_s": [td if td is not None else INF]}}}
    if slowed is not None:
        e["slowed"] = {"slowed": slowed}
    return e


def test_summary_pools_two_nodes_per_load_and_gates_slowed_nodes():
    c = CONFIRM
    eps = [_ep(1, "ddelay", 60, "d01", 2.0, True), _ep(2, "ddelay", 60, "d02", 0.0, False),
           _ep(3, "ddelay", 85, "d01", 1.6, True), _ep(4, "ddelay", 85, "d02", 1.4, True)]
    D0 = S.delta0(c)
    g = S._fault_summary(eps, c, D0)["dedicated"]["ddelay:F7"]
    u = S._fault_summary(eps, c, D0, gate=False)["dedicated"]["ddelay:F7"]
    assert g["levels"][60]["episodes"] == 1 and g["levels"][60]["shift_D0"] == 2.0      # d02 did not slow
    assert u["levels"][60]["episodes"] == 2 and u["levels"][60]["shift_D0"] == 1.0
    assert g["levels"][85]["episodes"] == 2 and g["levels"][85]["shift_D0"] == pytest.approx(1.5)
    z = 1.2815515655446004
    assert g["levels"][85]["lb_D0"] == pytest.approx(1.5 - z * math.sqrt(0.02) / 2)
    assert g["status"] == C.GO and u["status"] == C.BETWEEN


# ------------------------------------------------------------------ T_D and attribution
def _unit(td, onset=False, exc=0.0, alarm=None):
    return {"td_s": td, "alarm_at_onset": onset, "alarm_in_fault": bool(alarm if alarm is not None else
                                                                        (td is not None and not onset)),
            "max_excess_phi": exc}


def test_episode_td_by_judged_and_any_field():
    rec = {"fault": "net", "fields": {
        "F11": {"field": "F11", "td_unit": {"d01": _unit(300.0)}},
        "LINKR": {"field": "LINKR", "td_unit": {"d02>d01": _unit(200.0), "d03>d01": _unit(None, onset=True)}},
        "F3": {"field": "F3", "td_unit": {"d01": _unit(100.0, onset=True)}},
        "F7": {"field": "F7", "td_unit": {"d01": _unit(150.0)}},
        "LINK": {"field": "LINK", "td_unit": {"d02>d01": _unit(10.0)}},              # report-only: never counts
        "F5": {"field": "F5", "td_unit": {"d01": _unit(950.0)}}}}                    # beyond 900 s: censored
    td = S._episode_td(rec, CONFIRM)
    assert td["judged_s"] == 200.0 and td["any_s"] == 150.0 and td["any_field"] == "F7"
    assert sorted(td["alarm_at_onset"]) == ["F3/d01", "LINKR/d03>d01"]
    eps = [dict(rec, arm="dedicated", level_pct=60, td=td),
           dict(rec, arm="dedicated", level_pct=85, td={"judged_s": INF, "any_s": 700.0})]
    s = S._td_summary(eps, CONFIRM)["dedicated"]
    assert s["net"]["judged"]["censored"] == 1 and s["net"]["judged"]["within_line"] == 1
    assert s["net"]["any"]["km_median_s"] == 150.0 and s["net@85"]["any"]["within_line"] == 0


def test_attribution(tmp_path):
    work = tmp_path / "w"
    (work / "stages").mkdir(parents=True)
    f = lambda fid, u, **k: {"field": fid, "td_unit": {u: _unit(**k)}}             # noqa: E731
    eps = [
        # network named by 2.0 over disk: correct
        {"arm": "a", "n": 1, "fault": "net", "level_pct": 60, "node": "d01",
         "fields": {"F11": f("F11", "d01", td=120.0, exc=3.0), "F7": f("F7", "d01", td=None, exc=1.0, alarm=False)}},
        # disk and cpu within 1.0: unattributed (wrong)
        {"arm": "a", "n": 2, "fault": "ddelay", "level_pct": 60, "node": "d02",
         "fields": {"F7": f("F7", "d02", td=60.0, exc=2.0), "F3": f("F3", "d02", td=90.0, exc=1.5)}},
        # memory hog named disk: detected, wrong attribution
        {"arm": "a", "n": 3, "fault": "mem", "level_pct": 85, "node": "d03",
         "fields": {"D7": f("D7", "d03", td=60.0, exc=4.0), "F5": f("F5", "d03", td=None, exc=0.5, alarm=False)}},
        # only an alarm at onset: undetected
        {"arm": "a", "n": 4, "fault": "cpu", "level_pct": 60, "node": "d04",
         "fields": {"F3": f("F3", "d04", td=None, onset=True, exc=9.0)}},
        # LINK is not in the attribution set: its alarm does not detect
        {"arm": "a", "n": 5, "fault": "net", "level_pct": 85, "node": "d05",
         "fields": {"LINK": f("LINK", "d01>d05", td=30.0, exc=5.0)}}]
    S.write_stage(str(work), "faults", {"stage": "faults", "episodes": eps})
    out = S.stage_attribution(str(work), CONFIRM)
    r = {e["n"]: e for e in out["episodes"]}
    assert r[1]["named"] == "network" and r[1]["correct"]
    assert r[2]["named"] == "unattributed" and not r[2]["correct"]
    assert r[3]["named"] == "disk" and not r[3]["correct"] and r[3]["injected"] == "memory"
    assert not r[4]["detected"] and "named" not in r[4] and not r[5]["detected"]
    c = out["confusion"]["a"]
    assert c["net"] == {"episodes": 2, "undetected": 1, "named": {"network": 1}, "correct": 1}
    with pytest.raises(SystemExit):
        S.stage_attribution(str(work), CFG)                                   # needs analysis.attribution


# ------------------------------------------------------------------ hypotheses in the final stage
def test_hypotheses(tmp_path):
    work = str(tmp_path)
    fields = {f: {"verdict": v} for f, v in (("F11", "go"), ("LINKR", "conditional"), ("F7", "go"), ("F3", "kill"))}
    S.write_stage(work, "verdict", {"arms": {"dedicated": {"fields": fields}}})
    summ = {"net:F11": {"field": "F11", "status": C.GO}, "net:LINKR": {"field": "LINKR", "status": C.GO},
            "ddelay:F7": {"field": "F7", "status": C.NA}, "cpu:F3": {"field": "F3", "status": C.GO}}
    S.write_stage(work, "faults", {"summary": {"dedicated": summ}})
    fin = S.stage_final(work, CONFIRM)["arms"]["dedicated"]
    h = fin["hypotheses"]
    assert h["H-NET"]["status"] == "confirmed" and h["H-NET"]["confirmed_by"] == ["F11"]
    assert h["H-DISK"]["status"] == "not confirmed"                     # disk delay not evaluable -> conditional
    assert fin["fields"]["F7"]["final"].startswith("conditional")
    assert "hypotheses" not in S.stage_final(work, CFG)["arms"]["dedicated"]
