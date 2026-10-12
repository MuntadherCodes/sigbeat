"""A10 section 8 (WP1): the centring setting analysis.centring = solve | bin_means | ridge. The default is the kill
test's behaviour and is not written into the configuration, so the frozen config hash is unchanged."""
import copy

import numpy as np
import pytest

from ktlib import config as KC
from ktlib.analysis import curves as CV
from ktlib.analysis import stages as S
from ktlib.analysis.curves import ContFitter

CFG = KC.load()
FROZEN_CONFIG_SHA256 = "8210925b8eb911ad46293f34ab834ef032183a31aae82c3ee306fee4e9483618"


def _cfg(**analysis):
    c = copy.deepcopy(CFG)
    c["analysis"].update(analysis)
    KC.check_switches(c)
    return c


def _data(seed=4, n=4000):
    rng = np.random.default_rng(seed)
    lnx = rng.uniform(5, 8, n)
    lb = np.floor((lnx - 5) / 3 * 11).astype(int).clip(0, 10)
    y = 0.3 * lnx + 0.04 * np.sin(3 * lnx) + rng.standard_t(4, n) * 0.05
    return lnx, y, lb


def test_default_is_solve_and_the_config_hash_is_unchanged():
    assert "centring" not in CFG["analysis"] and "centring_ridge" not in CFG["analysis"]
    assert KC.optional(CFG, ("analysis", "centring")) == "solve"
    assert KC.optional(CFG, ("analysis", "centring_ridge")) is None
    assert S.config_hash(CFG) == FROZEN_CONFIG_SHA256


def test_bad_values_are_refused():
    for bad in [dict(centring="means"), dict(centring=True), dict(centring="ridge"),
                dict(centring="ridge", centring_ridge=0), dict(centring="ridge", centring_ridge=-1.0),
                dict(centring_ridge="1"), dict(centering="bin_means")]:
        with pytest.raises(SystemExit):
            _cfg(**bad)
    assert KC.optional(_cfg(centring="ridge", centring_ridge=0.5), ("analysis", "centring_ridge")) == 0.5


def test_solve_mode_is_the_kill_test_fit():
    lnx, y, lb = _data()
    a = ContFitter(lnx, y, None, lb, 0.1, 6, 0.1).point
    b = ContFitter(lnx, y, None, lb, 0.1, 6, 0.1, centring="solve").point
    assert a.to_dict() == b.to_dict()


def test_bin_means_sets_every_knot_to_its_bin_mean():
    lnx, y, lb = _data()
    f = ContFitter(lnx, y, None, lb, 0.1, 6, 0.1, centring="bin_means")
    c = f.point
    # the knot values are the weighted means of the winsorised residuals from the uncentred curve, per load bin
    base = np.interp(f.lnx, c.centers, c.values)
    ew = np.clip(f.yadj - base, f.lo_pt, f.hi_pt)
    means = sorted((float(np.mean(f.lnx[f.lb == b])), float(np.mean(ew[f.lb == b]))) for b in np.unique(f.lb))
    assert np.allclose(c.off_x, [m[0] for m in means]) and np.allclose(c.off_v, [m[1] for m in means])


def test_ridge_runs_between_solve_and_bin_means():
    lnx, y, lb = _data()
    sol = ContFitter(lnx, y, None, lb, 0.1, 6, 0.1, centring="solve").point.off_v
    bm = ContFitter(lnx, y, None, lb, 0.1, 6, 0.1, centring="bin_means").point.off_v
    assert not np.allclose(sol, bm, atol=1e-6)        # the test data make the two differ
    big = ContFitter(lnx, y, None, lb, 0.1, 6, 0.1, centring="ridge", centring_ridge=1e9).point.off_v
    tiny = ContFitter(lnx, y, None, lb, 0.1, 6, 0.1, centring="ridge", centring_ridge=1e-12).point.off_v
    assert np.allclose(big, bm, atol=1e-6) and np.allclose(tiny, sol, atol=1e-6)


def test_ridge_is_stable_where_solve_oscillates():
    # two load bins with nearly the same knot and different targets: an ill-conditioned system
    rng = np.random.default_rng(1)
    x = np.concatenate([rng.uniform(5.0, 7.0, 600), rng.uniform(5.02, 7.02, 600), rng.uniform(7.0, 8.0, 600)])
    b = np.repeat([0, 1, 2], 600)
    knots = np.array([np.mean(x[b == k]) for k in range(3)])
    means = np.array([0.1, -0.1, 0.0])
    w = np.ones(len(x))
    sol = CV._centre_offsets(x, b, w, [0, 1, 2], knots, means)
    rid = CV._centre_offsets(x, b, w, [0, 1, 2], knots, means, "ridge", 0.1)
    bm = CV._centre_offsets(x, b, w, [0, 1, 2], knots, means, "bin_means")
    assert np.array_equal(bm, means)
    assert np.max(np.abs(np.diff(rid))) < np.max(np.abs(np.diff(sol))) or np.array_equal(sol, means)


def test_the_setting_reaches_the_fitter():
    from ktlib.analysis import checks as C
    import pandas as pd
    lnx, y, lb = _data()
    F = pd.DataFrame({"unit": "n01", "g": np.arange(len(y)), "day": np.where(np.arange(len(y)) % 2, 2, 3),
                      "segkey": 2_000_000, "bin": lb, "usable": True, "valid": True, "fa_set": True, "lnx": lnx,
                      "y": y})
    for mode in ("solve", "bin_means"):
        ps = C.PartSet(F, "cont", _cfg(centring=mode), [2, 3], [3])
        assert ps.units["n01"].fitter.centring == mode


# ------------------------------------------------------------------ per_unit (A10, Clarification 12 October 2026, WP1)
def test_per_unit_keeps_the_solve_on_a_clean_unit_and_fixes_the_choice_for_refits():
    lnx, y, lb = _data()
    a = ContFitter(lnx, y, None, lb, 0.1, 6, 0.1).point
    f = ContFitter(lnx, y, None, lb, 0.1, 6, 0.1, centring="per_unit")
    assert f.centring_choice["mode"] == "solve" and not f.centring_choice["flagged"]
    assert f.point.to_dict() == a.to_dict()
    ch = dict(f.centring_choice)
    f.fit(np.random.default_rng(0).poisson(1.0, len(f.y)).astype(float))      # a bootstrap refit
    assert f.centring_choice == ch


def _ill(means, sh=0.2, n=600):
    """Four load bins; the first two cover almost the same ln x range, so the centring system is ill-conditioned."""
    rng = np.random.default_rng(1)
    x = np.concatenate([rng.uniform(5.0, 7.0, n), rng.uniform(5.0 + sh, 7.0 + sh, n), rng.uniform(6.5, 8.0, n),
                        rng.uniform(7.5, 8.5, n)])
    b = np.repeat([0, 1, 2, 3], n)
    knots = np.array([np.mean(x[b == k]) for k in range(4)])
    f = ContFitter.__new__(ContFitter)
    f.lnx = x
    return f, b, np.ones(len(x)), [0, 1, 2, 3], knots, np.asarray(means, float)


def test_per_unit_rule_steps():
    # the kill-test step keeps an oscillating solution here (under its fallback cap) -> weakest passing grid ridge
    f, b, w, kept, knots, means = _ill([0.1, 0.0, 0.0, 0.3])
    solve = CV._centre_offsets(f.lnx, b, w, kept, knots, means)
    assert CV._max_jump(solve) > 0.5 and not np.allclose(solve, means)
    ch = f._choose_centring(b, w, kept, knots, means)
    assert ch["mode"] == "ridge" and not ch["flagged"] and ch["solve_jump"] == CV._max_jump(solve)
    k = CV.PER_UNIT_RIDGE_GRID.index(ch["ridge"])
    assert CV._max_jump(CV._centre_offsets(f.lnx, b, w, kept, knots, means, "ridge", ch["ridge"])) <= 0.5
    assert k == 0 or CV._max_jump(CV._centre_offsets(f.lnx, b, w, kept, knots, means, "ridge",
                                                     CV.PER_UNIT_RIDGE_GRID[k - 1])) > 0.5
    # bin means that themselves jump by more than the limit: no ridge can help -> bin means, flagged
    f, b, w, kept, knots, means = _ill([0.3, -0.3, 0.0, 0.0], sh=0.02)
    ch = f._choose_centring(b, w, kept, knots, means)
    assert ch == {"mode": "bin_means", "ridge": None, "flagged": True, "solve_jump": ch["solve_jump"]}
    assert ch["solve_jump"] > 0.5


def test_per_unit_grid_is_the_amendments():
    g = CV.PER_UNIT_RIDGE_GRID
    assert len(g) == 33 and g[0] == pytest.approx(1e-4) and g[-1] == pytest.approx(1e4) and CV.PER_UNIT_JUMP == 0.5
    assert KC.optional(_cfg(centring="per_unit"), ("analysis", "centring")) == "per_unit"
