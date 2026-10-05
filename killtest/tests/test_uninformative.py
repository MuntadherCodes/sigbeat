"""A definition with no variation on days 2-3 is skipped at the choice; a field left without an informative definition
is undecided, not go (PREREG.md, Deviations, 5 October 2026)."""
import numpy as np
import pandas as pd

from ktlib import config as KC
from ktlib.analysis import checks as C
from ktlib.analysis import stages as S
from ktlib.analysis.fields import CUSUM_FIELDS, registry

CFG = KC.load()


def _frame(kind: str, values, days=(2, 3)) -> pd.DataFrame:
    n = len(values)
    day = np.resize(np.asarray(days), n)
    F = pd.DataFrame({"day": day, "usable": True, "valid": True})
    F["n" if kind == "count" else "y"] = np.asarray(values, float)
    return F


def _variant(fid, name):
    return S._variant(fid, name)


def test_count_with_no_events_is_uninformative(monkeypatch):
    monkeypatch.setattr(S.C, "part_frame", lambda ad, v, part, coefs: _frame("count", [0.0] * 40))
    why = S._uninformative(None, CFG, _variant("F5", "swapanon"), None)
    assert why and "no events in 40" in why


def test_count_with_one_event_is_informative(monkeypatch):
    monkeypatch.setattr(S.C, "part_frame", lambda ad, v, part, coefs: _frame("count", [0.0] * 39 + [1.0]))
    assert S._uninformative(None, CFG, _variant("F5", "swapanon"), None) is None


def test_events_outside_usable_intervals_do_not_count(monkeypatch):
    def pf(ad, v, part, coefs):
        F = _frame("count", [0.0] * 39 + [5.0])
        F.loc[39, "usable"] = False
        return F
    monkeypatch.setattr(S.C, "part_frame", pf)
    assert S._uninformative(None, CFG, _variant("F10", "primary"), None)


def test_constant_continuous_part_is_uninformative(monkeypatch):
    monkeypatch.setattr(S.C, "part_frame", lambda ad, v, part, coefs: _frame("cont", [0.7] * 40))
    assert "constant over 40" in S._uninformative(None, CFG, _variant("F2", "primary"), None)
    monkeypatch.setattr(S.C, "part_frame", lambda ad, v, part, coefs: _frame("cont", np.linspace(0, 1, 40)))
    assert S._uninformative(None, CFG, _variant("F2", "primary"), None) is None


def test_no_data_is_left_to_the_day3_check(monkeypatch):
    monkeypatch.setattr(S.C, "part_frame", lambda ad, v, part, coefs: pd.DataFrame())
    assert S._uninformative(None, CFG, _variant("F5", "swapanon"), None) is None


def _choose(monkeypatch, tmp_path, skip: set, passes: set) -> dict:
    """stage_choose with the data replaced: `skip` = uninformative (fid, variant), `passes` = day-3 go."""
    monkeypatch.setattr(S.C, "ArmData", lambda *a, **k: None)
    monkeypatch.setattr(S, "_uninformative", lambda ad, cfg, v, coefs: "no events" if (v.fid, v.name) in skip else None)
    monkeypatch.setattr(S, "_costmodel_coefs", lambda *a, **k: None)

    def tv(ad, cfg, v, reps, rng, coefs, ci):
        ok = (v.fid, v.name) in passes
        return {"passed": {kn: ok for kn in S._knees(cfg, v)}, "diag": {}}
    monkeypatch.setattr(S, "_try_variant", tv)
    return S.stage_choose(str(tmp_path), CFG, arms=["shared"])["arms"]["shared"]


def test_choose_skips_to_the_next_alternative(monkeypatch, tmp_path):
    r = _choose(monkeypatch, tmp_path, skip={("F5", "swapanon")}, passes={("F5", "swapanon"), ("F5", "filerefault")})
    assert r["F5"]["variant"] == "filerefault" and r["F5"]["alternative_used"]
    assert r["F5"]["log"][1] == {"variant": "swapanon", "skipped": "no events"}


def test_field_with_no_informative_definition_is_undecided(monkeypatch, tmp_path):
    r = _choose(monkeypatch, tmp_path, skip={("F10", "primary")}, passes={("F10", "primary")})
    assert r["F10"]["variant"] is None and "undecided" in r["F10"]["note"]
    # the other fields are untouched: nothing passes, the primary is kept as before
    assert all(r[f]["variant"] == registry()[f][0].name for f in CUSUM_FIELDS if f != "F10")


def test_skipped_primary_falls_back_to_first_informative(monkeypatch, tmp_path):
    r = _choose(monkeypatch, tmp_path, skip={("F4", "primary")}, passes=set())
    assert r["F4"]["variant"] == "perreq" and "first informative definition 'perreq'" in r["F4"]["note"]


def test_undecided_field_is_judged_undecided():
    fm = {"variant": None, "knee": None, "alternative_used": False, "knee_used": False, "coef": None, "parts": {},
          "choice_note": "no informative definition on days 2-3; the field is reported as undecided"}
    r = S.judge_field(None, CFG, fm, "F10", [4], 0.9, 10, np.random.default_rng(0))
    assert r["verdict"] == "undecided" and r["parts"] == {}
    assert S.rollup({"F10": r, "F11": {"verdict": "go"}})["network"]["status"] == "kept"
