import math

import numpy as np
import pytest

import stats as ST


def test_wilson_known_values():
    p, lo, hi = ST.wilson(8, 10)
    assert p == 0.8 and lo == pytest.approx(0.490, abs=0.002) and hi == pytest.approx(0.943, abs=0.002)
    p, lo, hi = ST.wilson(0, 10)
    assert p == 0.0 and lo == 0.0 and hi == pytest.approx(0.278, abs=0.002)
    assert all(math.isnan(v) for v in ST.wilson(0, 0))


def test_holm():
    assert ST.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    adj = ST.holm([0.2, float("nan"), 0.01])
    assert adj[0] == pytest.approx(0.2) and math.isnan(adj[1]) and adj[2] == pytest.approx(0.02)
    assert ST.holm([]) == []


def test_bca_bootstrap_guards_and_coverage():
    r = ST.bca_bootstrap([1.0, 2.0])
    assert r.n == 2 and not r.ok and math.isnan(r.lo) and r.est == 1.5
    r = ST.bca_bootstrap([])
    assert r.n == 0 and not r.ok
    rng = np.random.default_rng(1)
    x = rng.normal(5, 1, size=40)
    r = ST.bca_bootstrap(x, np.median, n_boot=2000, strata=np.repeat([0, 1], 20), seed=3)
    assert r.ok and r.lo < r.est < r.hi and r.lo < 5.0 < r.hi
    r2 = ST.bca_bootstrap(x, np.median, n_boot=2000, strata=np.repeat([0, 1], 20), seed=3)
    assert (r.lo, r.hi) == (r2.lo, r2.hi)      # seeded
    d = ST.paired_median_diff([5, 6, 7, 8, 9, 10], [1, 2, 3, 4, 5, 6], n_boot=500)
    assert d.est == 4.0 and d.lo == d.hi == 4.0 and d.excludes_zero()


def test_wilcoxon_guard():
    assert math.isnan(ST.wilcoxon_signed_rank([1.0, 2.0]))
    assert math.isnan(ST.wilcoxon_signed_rank([0.0, 0.0, 0.0, 0.0]))
    assert ST.wilcoxon_signed_rank([1, 2, 3, 4, 5, 6, 7, 8]) < 0.05


def test_kaplan_meier_median():
    km = ST.kaplan_meier_median([1, 2, 3, 4, 5], [False] * 5)
    assert km.median == 3.0 and km.censored_fraction == 0 and not km.flagged
    km = ST.kaplan_meier_median([1, 2, 120, 120, 120], [False, False, True, True, True])
    assert math.isnan(km.median) and km.flagged and km.censored_fraction == 0.6
    km = ST.kaplan_meier_median([2, 4, 4, 6, 120], [False, False, True, False, True])
    # S(2)=0.8, S(4)=0.8*(1-1/4)=0.6, S(6)=0.6*(1-1/2)=0.3 -> median 6
    assert km.median == 6.0 and km.survival == pytest.approx([0.8, 0.6, 0.3, 0.3])
    km = ST.kaplan_meier_median([], [])
    assert km.n == 0 and math.isnan(km.median)


def test_noninferiority_and_permutation():
    ni = ST.noninferiority_upper_bound([0.1, 0.2])
    assert not ni.ok and ni.passes is None
    d = np.array([0.1, -0.2, 0.05, 0.0, 0.1, -0.1, 0.2, 0.0, -0.05, 0.1])
    ni = ST.noninferiority_upper_bound(d, delta=1.0, n_boot=2000)
    assert ni.ok and ni.passes and ni.upper_bound > ni.mean_diff
    ni2 = ST.noninferiority_upper_bound(d + 5, delta=1.0, n_boot=2000)
    assert ni2.passes is False
    pt = ST.permutation_test_paired([1.0, 2.0])
    assert not pt["ok"] and math.isnan(pt["p"])
    pt = ST.permutation_test_paired([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
    assert pt["exact"] and pt["p"] == pytest.approx(2 / 1024)
    pt2 = ST.permutation_test_paired(np.arange(1, 21, dtype=float), n_perm=5000)
    assert not pt2["exact"] and pt2["p"] < 0.01
    pt3 = ST.permutation_test_paired([0.0] * 6)
    assert pt3["p"] == 1.0
