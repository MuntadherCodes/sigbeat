"""Brook-Evans chains, thresholds and the bias-check operating characteristic against the plan's numbers."""
import math

import numpy as np
import pytest

from ktlib.analysis import chains as CH
from ktlib.analysis import cusum as K
from ktlib.analysis import oc as OC
from ktlib.analysis.curves import ContFitter, CountFitter, pava

LN10 = math.log(10)
D0 = math.log(1 / 0.75)
TARGET = 9 * 7 * 24 * 360


def test_proposal_worked_example_arl():
    cdf = CH.cont_cdf([D0 / 0.1], clip=1e9)
    assert CH.arl_from_cdf(8 * LN10, cdf, 1200) == pytest.approx(5.9e8, rel=0.03)


def test_operating_threshold_and_bias_multipliers():
    m = K.ContModel(rho=0.0, sigma_u={b: 0.1 for b in range(11)}, weights={b: 1 / 11 for b in range(11)},
                    df=float("inf"), clip=1e9)
    h0 = K.solve_threshold(lambda h: m.rate(h), TARGET)
    assert h0 / LN10 == pytest.approx(4.96, abs=0.02)
    r0 = m.rate(h0)
    assert 1 / r0 >= TARGET * 0.999
    mu = lambda f: {b: f * D0 / 0.1 for b in range(11)}          # a bias of f x D0 in units of sigma_u
    assert m.rate(h0, mus=mu(0.1)) / r0 == pytest.approx(11.4, rel=0.03)
    assert m.rate(h0, mus=mu(0.2)) / r0 == pytest.approx(118, rel=0.03)
    assert m.rate(h0, taus={b: 1.1 for b in range(11)}) / r0 == pytest.approx(7.8, rel=0.05)    # noise +10%
    # the 27% allowance absorbs a 0.1 D0 bias
    assert m.rate(1.27 * h0, mus=mu(0.1)) <= 1.05 / TARGET


@pytest.mark.parametrize("mu0,h_ref", [(0.5, 11.17), (2.0, 11.46), (10.0, 10.76)])
def test_count_chains_match_reference(mu0, h_ref):
    """counts.py (plan) solved ARL = target with brentq on a step function; here the threshold is the first lattice
    point that meets the target, so h agrees to the lattice step and +10% misfit costs 4-8x (plan: 4.7-6.1x)."""
    m = K.CountModel(r0=3.0, size=float("inf"), mu0={0: mu0}, weights={0: 1.0}, mu_min=0.0)
    h = K.solve_threshold(lambda hh: m.rate(hh), TARGET)
    assert h == pytest.approx(h_ref, abs=0.6)
    assert 1 / m.rate(h) >= TARGET
    assert 4.0 <= m.rate(h, 1.1) / m.rate(h) <= 8.0


def test_threshold_never_on_the_high_side_of_a_jump():
    m = K.CountModel(r0=3.0, size=float("inf"), mu0={0: 6e-5}, weights={0: 1.0}, mu_min=0.1)
    h = K.solve_threshold(lambda hh: m.rate(hh), TARGET)
    assert np.isfinite(h) and m.rate(h) <= 1 / TARGET


def test_simulated_excursions_match_the_chain():
    su = 0.1 * math.sqrt(0.75)
    m = K.ContModel(rho=0.5, sigma_u={0: su}, weights={0: 1.0}, df=float("inf"), clip=3.0)
    rng = np.random.default_rng(1)
    n = 8640 * 20
    e = np.empty(n); e[0] = 0.0
    inn = rng.normal(0, su, n)
    for i in range(1, n):
        e[i] = 0.5 * e[i - 1] + inn[i]
    ell = K.cont_increments(e, np.zeros(n, int), np.ones(n, bool), np.arange(n), m, 1)
    phi = K.cusum_path(ell) / LN10
    emp = len(K.excursions(phi, 2)) / 20
    model = 8640 * m.rate(2 * LN10)
    assert emp == pytest.approx(model, rel=0.2)


def test_bias_oc_matches_the_plan():
    # the plan's oc_days.py: 10 segments of 42 usable intervals per bin and day, two training days
    p1 = OC.bias_pass_prob([0.1] * 11, 0.5, [840] * 11, [420] * 11, reps=4000, seed=2)
    assert 0.94 <= p1 <= 0.99
    p_bias = OC.bias_pass_prob([0.1] * 11, 0.5, [840] * 11, [420] * 11, reps=4000, seed=2,
                               bias_bins=[0.0] * 5 + [0.12 * D0] + [0.0] * 5)
    assert p_bias < 0.05
    # shared shocks between nodes lower the pass probability; the peer rule is harder than the pooled rule
    assert OC.bias_pass_prob([0.1] * 11, 0.5, [840] * 11, [420] * 11, reps=4000, seed=2, r_nodes=0.5) < p1
    assert OC.bias_pass_prob([0.1] * 11, 0.5, [840] * 11, [420] * 11, reps=4000, seed=2, peer=True) < p1
    assert OC.recommend_test_days({1: 0.85, 2: 0.95, 3: 0.99, 4: 1.0})["test_days"] == 2
    assert OC.recommend_test_days({1: 0.5, 2: 0.6, 3: 0.7, 4: 0.8})["reached"] is False


def test_ratio_bounds():
    ub = float(OC.ratio_upper(50, 1.0, 50, 1.0, 0.9))
    lb = float(OC.ratio_lower(50, 1.0, 50, 1.0, 0.9))
    assert lb < 1.0 < ub and ub == pytest.approx(1 / lb, rel=0.05)


def test_pava_and_fitters():
    y = pava(np.array([1.0, 3.0, 2.0, 4.0]), np.ones(4), True)
    assert list(y) == [1.0, 2.5, 2.5, 4.0]
    rng = np.random.default_rng(3)
    lnx = rng.uniform(5, 8, 3000)
    lb = np.floor((lnx - 5) / 3 * 11).astype(int).clip(0, 10)
    yy = 0.3 * lnx + rng.standard_t(4, 3000) * 0.05
    f = ContFitter(lnx, yy, None, lb, 0.1, 6, 0.1)
    c = f.point
    assert c.ok and c.increasing and np.all(np.diff(c.values) >= 0)
    e = c.winsorise(yy - c.predict(lnx), lb)
    for b in range(11):          # centred: in-sample winsorised mean ~ 0 in every load bin
        assert abs(np.mean(e[lb == b])) < 0.01
    c1 = f.fit(np.ones(len(yy)))
    assert np.allclose(c1.values, c.values)
    n = rng.poisson(0.01 * np.exp(lnx - 5))
    cf = CountFitter(lnx, n, np.exp(lnx - 5), 0.1, 6, 0.1, floor_rate=1e-4).point
    assert cf.ok and np.all(np.asarray(cf.values) >= 1e-4)
