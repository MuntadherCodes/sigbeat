import math

import pytest
from scipy.special import erfc as sp_erfc

import detectors as D
import sigcodec as C


def test_erfc_and_q():
    for z in (-3.0, -1.0, -0.2, 0.0, 0.3, 1.0, 2.5, 5.0):
        assert D.erfc(z) == pytest.approx(float(sp_erfc(z)), rel=2e-7, abs=1e-12)
    assert D.Q(0.0) == pytest.approx(0.5, rel=2e-7)
    assert D.phi_from_tail(0.0) == 50.0
    assert D.phi_from_tail(1e-3) == pytest.approx(3.0)
    assert D.phi_from_tail(1.0) == 0.0


def test_normal_accrual_hand_values():
    acc = D.NormalAccrual(200, 0.1)
    for v in range(1, 26):
        acc.append(float(v))
    mu, sigma = acc.stats()
    assert mu == 13.0 and sigma == pytest.approx(7.359800721939872)
    assert acc.phi(20.0) == pytest.approx(0.7675793120691201, abs=1e-6)
    # n < n_min -> 0
    small = D.NormalAccrual(200, 0.1)
    for v in range(1, 20):
        small.append(float(v))
    assert small.phi(100.0) == 0.0
    small.append(20.0)
    assert small.phi(100.0) > 0
    # sigma floor on a constant window
    const = D.NormalAccrual(50, 1.0)
    for _ in range(30):
        const.append(5.0)
    assert const.stats() == (5.0, 1.0)
    assert const.phi(5.0) == pytest.approx(-math.log10(0.5), rel=1e-6)
    # window length
    w = D.NormalAccrual(10, 0.1)
    for v in range(100):
        w.append(v)
    assert len(w) == 10 and w.values == list(range(90, 100))


def test_timeout():
    d = D.Timeout(5.0)
    assert d.query(1000)[0] == 0.0 and d.state == "T"
    d.on_arrival(1000, None)
    assert d.query(3000)[0] == 2.0 and d.state == "T"
    assert d.query(6000)[0] == 5.0 and d.state == "S"
    d.on_arrival(6500, None)
    assert d.state == "T"


def test_phi_cassandra_hand_value():
    d = D.PhiCassandra(8.0)
    assert d.query(0)[0] == 0.0
    for t in (0, 1000, 2000, 3000, 4000):
        d.on_arrival(t, None)
    assert d.mean() == 1200.0     # INITIAL_VALUE 2000 then four 1000 ms intervals
    assert d.query(9000)[0] == pytest.approx(1.8095603412635493, abs=1e-9)
    # intervals above MAX_INTERVAL are not learned but t_last moves
    d.on_arrival(9000, None)
    assert d.mean() == 1200.0 and d.t_last == 9000
    # strict inequality at the threshold
    d2 = D.PhiCassandra(1.0)
    d2.on_arrival(0, None)
    d2.query(int(2000 * math.log(10)))
    assert d2.level <= 1.0 and d2.state == "T"


def test_phi_normal_hand_value():
    d = D.PhiNormal(8.0)
    d.on_arrival(0, None)
    assert d.query(5000)[0] == pytest.approx(2.656851905472509, abs=1e-9)
    assert d.query(0)[0] == pytest.approx(0.0, abs=1e-12)
    # trust gate: no learning while suspected
    d2 = D.PhiNormal(1.0)
    d2.on_arrival(0, None)
    d2.query(20000)
    assert d2.state == "S"
    n = len(d2.acc)
    d2.on_arrival(20000, None)
    assert len(d2.acc) == n
    assert d2.state == "T"
    d2.on_arrival(21000, None)
    assert len(d2.acc) == n + 1


def test_phi_oob_flag():
    d = D.PhiOob(8.0, 1.0)
    d.on_arrival(0, None)
    assert d.query(1000) == (pytest.approx(1000 / 2000 / math.log(10)), {"oob_flag": False})
    d.on_scrape(1000, True, {"cpu_psi": 49.9, "mem_psi": 0, "disk_lat": 1, "net_rtx": 0})
    assert d.query(1500)[1]["oob_flag"] is False
    d.on_scrape(2000, True, {"cpu_psi": 50.0})
    assert d.query(2500)[1]["oob_flag"] is True and d.state == "S"
    assert d.query(2000 + 14999)[1]["oob_flag"] is True
    assert d.query(2000 + 15000)[1]["oob_flag"] is False and d.state == "T"
    d.on_scrape(20000, False, {"cpu_psi": 99})
    assert d.query(20001)[1]["oob_flag"] is False
    half = D.PhiOob(8.0, 0.5)
    half.on_scrape(0, True, {"net_rtx": 2.5})
    assert half.query(1)[1]["oob_flag"] is True


def test_iaso_window():
    d = D.Iaso(0.5, 10)
    for i in range(4):
        d.on_probe(i * 1000, True)
    assert d.query(3500)[0] == 0.0      # < 5 probes
    d.on_probe(4000, True)
    assert d.query(4000)[0] == 1.0 and d.state == "S"
    for i in range(5, 10):
        d.on_probe(i * 1000, False)
    assert d.query(9000)[0] == pytest.approx(0.5) and d.state == "S"
    # window (t-10 s, t]: probes at 0 leave at t = 10000
    assert d.query(10000)[0] == pytest.approx(4 / 9) and d.state == "T"


def test_fisher_and_wsum_hand_values():
    assert D.SigPhi.fuse({"time": 2.0, "cpu": 1.0}, "fisher") == pytest.approx(2.1019467792452864, abs=1e-9)
    assert D.SigPhi.fuse({"time": 2.0, "cpu": 1.0}, "wsum") == pytest.approx((0.4 * 2 + 0.125 * 1) / 0.525)
    assert D.SigPhi.fuse({"time": 2.0, "cpu": 1.0, "stale": 3.0}, "max") == 3.0
    assert D.SigPhi.fuse({"time": 0.0}, "fisher") == pytest.approx(0.0, abs=1e-12)
    assert D.SigPhi.fuse({"time": 50.0, "cpu": 50.0, "mem": 50.0}, "fisher") == 50.0


def test_attribution_margin():
    A = D.SigPhi.attribute
    assert A({"cpu": 9.0, "mem": 7.5, "disk": 0.1}, True) == "cpu"
    assert A({"cpu": 9.0, "mem": 8.5}, True) == "unattributed"
    assert A({"cpu": 9.0, "mem": 8.0}, True) == "cpu"           # margin exactly 1.0 counts
    assert A({"cpu": 9.0, "mem": 9.0}, True) == "unattributed"  # tie
    assert A({"cpu": 9.0}, True) == "cpu"                       # runner-up is -inf
    assert A({"cpu": 9.0, "mem": 7.5}, False) == "unattributed"
    assert A({"time": 40.0}, True) == "unattributed"
    assert A({"disk": 3.0, "net": 3.0, "cpu": 1.0}, True) == "unattributed"


class _Fixed(D.SigPhi):
    def __init__(self, comp, gamma=0.5, fusion="max"):
        super().__init__(200, fusion, 3.0, gamma, 8.0)
        self._comp = comp
        self.t_last = 0

    def components(self, t):
        return dict(self._comp)


def test_contradiction_rule():
    lvl, ex = _Fixed({"time": 4.0, "cpu": 0.5, "mem": 0.9, "stale": 0.2})._level(0)
    assert lvl == pytest.approx(4.0 + 0.5 * 4.0)
    lvl, _ = _Fixed({"time": 4.0, "cpu": 0.5, "mem": 1.0})._level(0)      # a resource >= 1: no bonus
    assert lvl == 4.0
    lvl, _ = _Fixed({"time": 2.99, "cpu": 0.5})._level(0)                  # phi_time < 3
    assert lvl == pytest.approx(2.99)
    lvl, _ = _Fixed({"time": 4.0, "stale": 0.2})._level(0)                 # no resource present
    assert lvl == 4.0
    lvl, _ = _Fixed({"time": 4.0, "cpu": 0.5}, gamma=0.0)._level(0)
    assert lvl == 4.0
    lvl, _ = _Fixed({"time": 40.0, "cpu": 0.5})._level(0)                  # cap at 50
    assert lvl == 50.0
    lvl, ex = _Fixed({"time": 4.0, "cpu": 0.5}, fusion="wsum")._level(0)
    assert lvl == pytest.approx((0.4 * 4 + 0.125 * 0.5) / 0.525 + 2.0)
    assert ex["attribution"] == "unattributed" and ex["sig_age_ms"] is None
    assert ex["components"] == {"time": 4.0, "cpu": 0.5}


def _sig(ts, cpu_psi, net_rtx=1.5, age=100):
    return C.encode(ts, {"cpu_psi": cpu_psi, "cpu_rq": 0.8, "cpu_steal": 0.0, "mem_psi": 0.0, "mem_swap": 8.0,
                         "disk_lat": 2.0, "disk_qd": 0.5, "net_drop": 0.0, "net_rtx": net_rtx},
                    {k: age for k in C.FIELDS})


def test_sigphi_end_to_end_and_trust_gate():
    d = D.SigPhi(200, "max", 3.0, 0.5, 8.0)
    t = 0
    for i in range(40):
        t = i * 1000
        tr = d.on_arrival(t + 300, _sig(t, 2.0 + (i % 3)))
        assert tr is None
    assert d.state == "T" and d.level < 8
    n_cpu = len(d.acc_f[0])
    tr = d.on_arrival(40300, _sig(40000, 80.0))
    assert tr is not None and tr["from"] == "T" and tr["to"] == "S"
    assert tr["attribution"] == "cpu"
    assert tr["components"]["cpu"] == pytest.approx(50.0 * math.exp(-400 / 3000.0), abs=1e-3)
    assert tr["sig_age_ms"] == 300
    # post-state gating: the sample that tripped the detector is not learned, nor anything after
    assert len(d.acc_f[0]) == n_cpu
    d.on_arrival(41300, _sig(41000, 80.0))
    assert len(d.acc_f[0]) == n_cpu and d.state == "S"
    # staleness discount: the field ages out after age_max
    lvl, ex = d.query(41300 + 10000 + 1)
    assert "cpu" not in ex["components"] and "stale" in ex["components"]
    # undecodable signature keeps the previous one; timing still runs
    d2 = D.SigPhi()
    d2.on_arrival(0, _sig(0, 1.0))
    d2.on_arrival(1000, "not-a-signature")
    assert d2.sig is not None and d2.t_last == 1000 and d2.sig.ts_ms == 0


def test_sigphi_discount_and_clamp():
    d = D.SigPhi(200, "max", 3.0, 0.5, 8.0)
    for i in range(30):
        d.on_arrival(i * 1000 + 300, _sig(i * 1000, 2.0 + (i % 3)))
    d.on_arrival(30300, _sig(30000, 60.0))
    phi_arr = d.phi_arr[0]
    comp_now = d.components(30300)["cpu"]
    comp_later = d.components(33300)["cpu"]
    # age at 30300 = 30300 - (30000 - 100) = 400 ms
    assert comp_now == pytest.approx(math.exp(-400 / 3000.0) * phi_arr)
    assert comp_later == pytest.approx(math.exp(-3400 / 3000.0) * phi_arr)
    # sender clock ahead of the monitor: ages clamp at 0
    d.on_arrival(31300, _sig(31500, 60.0, age=0))
    assert d.components(31300)["cpu"] == pytest.approx(d.phi_arr[0])


def test_make_detector_defaults():
    for k in D.DETECTOR_KEYS:
        d = D.make_detector(k)
        assert d.key == k and d.state == "T"
    assert D.make_detector("sigphi", {"fusion": "fisher", "window": 50}).fusion == "fisher"
    with pytest.raises(ValueError):
        D.SigPhi(fusion="mean")
