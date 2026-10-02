"""Day-0 amendment switches (PREREG.md §11) reach the code that implements them, and the v2 portability fixes."""
import copy

import numpy as np
import pandas as pd
import pytest

from ktlib import config as KC
from ktlib.analysis import checks as C
from ktlib.analysis import cusum as K
from ktlib.analysis import stages as S

CFG = KC.load()


def _cfg(**changes):
    """A copy of the pre-registered config with changes given as keyword paths, e.g. analysis__bias__peer_rule="pooled"."""
    c = copy.deepcopy(CFG)
    for path, v in changes.items():
        node = c
        keys = path.split("__")
        for k in keys[:-1]:
            node = node[k]
        node[keys[-1]] = v
    KC.check_switches(c)
    return c


def test_defaults_are_the_amendments():
    assert C.centre_curves(CFG) is True
    assert C.exclude_hotspot_coordinator(CFG) is True
    assert C.peer_rule(CFG, True) is True and C.peer_rule(CFG, False) is False
    assert C.count_cost_reference(CFG) == "budget"
    assert CFG["analysis"]["choice_rule"] == "go_column"
    assert CFG["analysis"]["fa_check"]["ratio_go_mode"] == "bias_equivalent"


def test_typo_in_a_switch_is_refused():
    for path, bad in [("analysis__bias__peer_rule", "pooled_line"), ("analysis__centre_curves", "yes"),
                      ("analysis__counts__cost_reference", "own"), ("analysis__choice_rule", "kill"),
                      ("analysis__exclude_hotspot_coordinator", 1), ("analysis__fa_check__ratio_go_mode", "fix"),
                      ("analysis__count_llr_min_mu", -0.1), ("analysis__fa_check__min_ref_excursions", 2.5)]:
        with pytest.raises(SystemExit):
            _cfg(**{path: bad})
    # a misspelt key would otherwise keep the default silently
    c = copy.deepcopy(CFG)
    c["analysis"]["center_curves"] = c["analysis"].pop("centre_curves")
    with pytest.raises(SystemExit):
        KC.check_switches(c)
    # the plan's values are accepted
    _cfg(analysis__count_llr_min_mu=0, analysis__fa_check__min_ref_excursions=0)


# ------------------------------------------------------------------ A4: centred curves
def _skewed_frame(seed=5):
    """One node, days 2 and 3, a rising curve with right-skewed noise (median below the mean)."""
    rng = np.random.default_rng(seed)
    n = 3000
    lnx = rng.uniform(5.0, 6.0, n)
    rows = []
    for day, off in ((2, 0), (3, n)):
        y = 0.4 * lnx + rng.exponential(0.08, n)
        rows.append(pd.DataFrame({
            "unit": "n01", "target": "n01", "monitor": "n01", "g": np.arange(n) + off, "day": day, "seq": 0,
            "segkey": (np.arange(n) // 42) + day * 1000, "bin": np.floor((lnx - 5.0) * 11).astype(int).clip(0, 10),
            "usable": True, "fa_set": True, "valid": True, "lnx": lnx, "y": y}))
    return pd.concat(rows, ignore_index=True)


def _train_mean_residual(cfg):
    """Winsorised in-sample residual mean on the training day (the statistic the checks use)."""
    F = _skewed_frame()
    ps = C.PartSet(F, "cont", cfg, [2], [3])
    tr = F[F["day"] == 2]
    c = ps.point["n01"]
    e = c.winsorise(tr["y"].to_numpy() - c.predict(tr["lnx"].to_numpy(), None), tr["bin"].to_numpy())
    return float(np.nanmean(e))


def test_a4_switch_reaches_the_curve_fit():
    centred = _train_mean_residual(CFG)
    median = _train_mean_residual(_cfg(analysis__centre_curves=False))
    assert abs(centred) < 0.002                  # centred: mean-zero in-control residuals
    assert median > 0.015                        # median curve: the skew reads as a positive bias (~0.08 (1 - ln 2))


# ------------------------------------------------------------------ A5: peer rule
def _kb(point, sd=0.005, reps=400, seed=1):
    rng = np.random.default_rng(seed)
    point = np.asarray(point, float)
    R = point[None] + rng.normal(0, sd, (reps,) + point.shape)
    return {"point": point, "reps": R, "count": np.full(point.shape, 200.0),
            "coverage_bin": np.ones(point.shape[1]), "coverage": 1.0}


def test_a5_switch_changes_the_peer_rule_only_for_peer_variants():
    D0 = C._delta0(CFG)
    # peer-differenced residuals sum to zero over nodes; node 1 sits inside go_node (0.15 D0) but its interval does not
    p = 0.14 * D0
    kb = _kb([[p, 0.0], [-p / 2, 0.0], [-p / 2, 0.0]])
    node_rule = C.judge_bias(kb, CFG, 0.90, peer=True)
    pooled = C.judge_bias(kb, _cfg(analysis__bias__peer_rule="pooled"), 0.90, peer=True)
    plain = C.judge_bias(kb, CFG, 0.90, peer=False)
    assert node_rule["peer_rule"] is True and node_rule["status"] == C.BETWEEN
    assert pooled["peer_rule"] is False and pooled["status"] == C.GO
    assert plain["peer_rule"] is False and plain["status"] == C.GO


# ------------------------------------------------------------------ A7: hotspot coordinator
def _hot_frame():
    n = 120
    return pd.DataFrame({"g": np.arange(n), "day": 2, "seq": 0, "step_start": 0.0, "ok": True, "fa_set": True,
                         "usable": True, "hot": np.arange(n) < 30, "bin": 3})


def test_a7_switch_applies_when_tables_are_loaded():
    on = C.ArmData.from_frames(CFG, "shared", {"n01": _hot_frame()}, None)
    off = C.ArmData.from_frames(_cfg(analysis__exclude_hotspot_coordinator=False), "shared",
                                {"n01": _hot_frame()}, None)
    assert int(on.iv["n01"]["usable"].sum()) == 90 and int(on.iv["n01"]["fa_set"].sum()) == 120
    assert int(off.iv["n01"]["usable"].sum()) == 120
    # the gate's in-memory frames have no hot column; the rule leaves them alone
    g = _hot_frame().drop(columns=["hot"])
    assert int(C.ArmData.from_frames(CFG, "shared", {"n01": g}, None).iv["n01"]["usable"].sum()) == 120


# ------------------------------------------------------------------ A3: count cost reference
def _count_model():
    target = KC.target_arl(CFG)
    m = K.CountModel(r0=3.0, size=5.0, mu0={0: 2.0, 1: 4.0}, weights={0: 0.5, 1: 0.5}, mu_min=0.1)
    m.h0 = K.solve_threshold(lambda h: m.rate(h), target)
    m.h = m.h0 * 1.27
    return m, target


def test_a3_cost_reference():
    m, target = _count_model()
    r1, r2 = m.rate(m.h0, 1.0), m.rate(m.h0, 2.0)
    assert C.count_multiplier(m, 2.0, target) == pytest.approx(r2 * target)
    assert C.count_multiplier(m, 2.0, target, reference="own_rate") == pytest.approx(r2 / r1)
    assert C.count_multiplier(m, 1.0, target, reference="own_rate") == pytest.approx(1.0)
    with pytest.raises(ValueError):
        C.count_multiplier(m, 2.0, target, reference="rate")
    kc = {"reps": np.full(200, 1.5), "ratio": 1.5, "coverage": 1.0, "per_unit": {}}
    budget = C.judge_counts(kc, [m], CFG, 0.90, target)
    own = C.judge_counts(kc, [m], _cfg(analysis__counts__cost_reference="own_rate"), 0.90, target)
    assert budget["mult_hi"] == pytest.approx(C.count_multiplier(m, 1.5, target))
    assert own["mult_hi"] == pytest.approx(C.count_multiplier(m, 1.5, target, reference="own_rate"))
    assert np.isfinite(C.count_go_ratio(m, CFG)) and np.isfinite(
        C.count_go_ratio(m, _cfg(analysis__counts__cost_reference="own_rate")))


# ------------------------------------------------------------------ portability: CRLF checkouts hash the same
def test_code_hash_ignores_crlf(tmp_path, monkeypatch):
    for d in ("ktlib", "bin", "node"):
        (tmp_path / d).mkdir()
    (tmp_path / "ktlib" / "a.py").write_bytes(b"x = 1\ny = 2\n")
    (tmp_path / "bin" / "kt").write_bytes(b"#!/usr/bin/env python3\nprint('kt')\n")
    (tmp_path / "node" / "kt-lib.sh").write_bytes(b"set -e\necho ok\n")
    monkeypatch.setattr(S, "PACKAGE_ROOT", tmp_path)
    lf = S.code_hash()
    for p in tmp_path.rglob("*"):
        if p.is_file():
            p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
    assert S.code_hash() == lf
    (tmp_path / "ktlib" / "a.py").write_bytes(b"x = 1\r\ny = 3\r\n")
    assert S.code_hash()["code_sha256"] != lf["code_sha256"]


def test_dirty_means_frozen_files_only(tmp_path, monkeypatch):
    """Results and other untracked files in killtest/ do not make the tree dirty; a change to frozen code does."""
    import subprocess

    def git(*a):
        subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True,
                       env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.org", "GIT_COMMITTER_NAME": "t",
                            "GIT_COMMITTER_EMAIL": "t@example.org", "HOME": str(tmp_path), "PATH": "/usr/bin:/bin"})
    (tmp_path / "ktlib").mkdir()
    (tmp_path / "ktlib" / "a.py").write_text("x = 1\n")
    (tmp_path / "PREREG.md").write_text("rules\n")
    git("init", "-q")
    git("add", "-A")
    git("commit", "-q", "-m", "prereg")
    monkeypatch.setattr(S, "PACKAGE_ROOT", tmp_path)
    (tmp_path / "results" / "killtest" / "work").mkdir(parents=True)
    (tmp_path / "results" / "killtest" / "work" / "ingest.json").write_text("{}")
    st = S.git_state()
    assert st["commit"] and st["dirty"] is False
    (tmp_path / "ktlib" / "new.py").write_text("y = 2\n")             # untracked code counts
    assert S.git_state()["dirty"] is True
    (tmp_path / "ktlib" / "new.py").unlink()
    (tmp_path / "ktlib" / "a.py").write_text("x = 2\n")               # modified code counts
    assert S.git_state()["dirty"] is True
