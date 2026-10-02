import math

import pytest

import sigcodec as C


def test_round_trip_all_present():
    vals = {"cpu_psi": 12.4, "cpu_rq": 1.3, "cpu_steal": 2.0, "mem_psi": 0.6, "mem_swap": 512.0,
            "disk_lat": 3.7, "disk_qd": 0.8, "net_drop": 0.0, "net_rtx": 7.0}
    ages = {k: 100 * i for i, k in enumerate(C.FIELDS)}
    s = C.encode(1758560060512, vals, ages)
    assert len(s) == C.SIG_B64_LEN
    sig = C.decode(s)
    assert sig is not None and sig.version == 1 and sig.ts_ms == 1758560060512
    assert sig.raw == (12, 13, 2, 1, 144, 37, 8, 0, 48)
    assert sig.ages == tuple(range(9))
    assert sig.x[0] == 12.0 and sig.x[1] == 1.3 and sig.x[5] == 3.7 and sig.x[6] == 0.8
    assert sig.x[7] == 0.0
    assert sig.x[8] == pytest.approx(7.0, rel=1e-12)
    assert sig.y[0] == 12.0 and sig.y[1] == 1.3
    assert sig.y[5] == pytest.approx(math.log(1 + 3.7))
    assert sig.y[4] == pytest.approx(math.log(1 + (2 ** (144 / 16) - 1)))
    assert sig.t_collect(3) == 1758560060512 - 300
    assert all(sig.present(i) for i in range(9))


def test_absent_and_unknown_age():
    vals = {"cpu_psi": 5.0, "disk_lat": None}
    s = C.encode(1000, vals, {"cpu_psi": 0})
    sig = C.decode(s)
    assert sig.raw[0] == 5 and sig.ages[0] == 0 and sig.present(0)
    assert sig.raw[5] is None and sig.x[5] is None and sig.y[5] is None
    assert sig.ages[1] is None and sig.raw[1] is None
    assert not sig.present(5) and sig.t_collect(5) is None
    # present value but unknown age -> not usable
    s2 = C.encode_raw(1000, [10] + [255] * 4 + [65535] + [255] * 3, [255] * 9)
    sig2 = C.decode(s2)
    assert sig2.raw[0] == 10 and sig2.ages[0] is None and not sig2.present(0) and sig2.t_collect(0) is None


def test_log_encoding():
    assert C.log_encode(0) == 0
    assert C.log_encode(1) == 16
    assert C.log_encode(3) == 32
    assert C.log_encode(1e9) == 254
    assert C.log_decode(16) == pytest.approx(1.0)
    assert C.log_decode(0) == 0.0
    # half-up rounding: 16*log2(1+v) = 8.5 exactly at v = 2^(8.5/16) - 1
    v = 2 ** (8.5 / 16) - 1
    assert C.log_encode(v) == 9


def test_saturation():
    raw = C.quantise({"cpu_psi": 300, "cpu_rq": 99, "disk_lat": 99999, "disk_qd": 1e6})
    assert raw[0] == 254 and raw[1] == 254 and raw[5] == 65534 and raw[6] == 254
    ages = {"cpu_psi": 10 ** 9}
    sig = C.decode(C.encode(0, {"cpu_psi": 1}, ages))
    assert sig.ages[0] == 254


def test_undecodable():
    assert C.decode(None) is None
    assert C.decode("") is None
    assert C.decode("A" * 39) is None
    assert C.decode("!" * 40) is None
    good = C.encode(1, {"cpu_psi": 1})
    bad_version = C.encode_raw(1, [1] + [255] * 4 + [65535] + [255] * 3, [0] * 9)
    import base64
    b = bytearray(base64.b64decode(bad_version))
    b[0] = 2
    assert C.decode(base64.b64encode(bytes(b)).decode()) is None
    assert C.decode(good) is not None


def test_field_tables():
    assert C.FIELDS == ("cpu_psi", "cpu_rq", "cpu_steal", "mem_psi", "mem_swap", "disk_lat", "disk_qd", "net_drop", "net_rtx")
    assert C.GROUPS == {"cpu": (0, 1, 2), "mem": (3, 4), "disk": (5, 6), "net": (7, 8)}
    assert C.SIGMA_MIN == (1.0, 0.2, 1.0, 1.0, 0.1, 0.1, 0.1, 0.1, 0.1)
    assert C.transform(1, 2.5) == 2.5 and C.transform(7, 0.0) == 0.0
