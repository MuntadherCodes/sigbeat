"""Day plan (pre-registered seeds and algorithm) and cassandra-stress command lines and output parsing."""
import json
from pathlib import Path

import pytest

from ktlib import config as KC
from ktlib.dayplan import day_plan, day_seconds, segment_order, summary
from ktlib.episodes import episodes, first_last_disk
from ktlib.stress import mixed_cmd, parse_output, populate_cmd

CFG = KC.load()
FIX = Path(__file__).parent / "fixtures"


def test_every_day_is_24_hours_with_the_planned_minutes():
    want = {"block": 880, "diurnal": 240, "sweep": 85, "repair": 60, "burst": 40, "spikes": 39, "trough": 30,
            "mix": 30, "hotspot": 20, "buffer": 16}
    for d in CFG["schedule"]["day_seeds"]:
        st = day_plan(CFG, d)
        assert day_seconds(st) == 86400
        assert {k: round(v) for k, v in summary(st).items()} == want


def test_day2_plan_matches_the_plan_document():
    ref = json.loads((FIX / "day2_plan_doc.json").read_text())
    mine = [{"t": s.offset_s / 60, "d": s.dur_s / 60, "lv": s.level_pct, "seg": s.seg} for s in day_plan(CFG, 2, 60.0)]
    assert len(ref) == len(mine)
    for a, b in zip(ref, mine):
        assert a["seg"] == b["seg"] and a["lv"] == b["lv"]
        assert a["t"] == pytest.approx(b["t"]) and a["d"] == pytest.approx(b["d"])


def test_days_differ_and_burst_never_next_to_repair():
    orders = []
    for d, seed in CFG["schedule"]["day_seeds"].items():
        order, _ = segment_order(CFG, seed)
        orders.append(tuple(order))
        for a, b in zip(order, order[1:]):
            assert not ({a, b} == {"burst", "repair"})
    assert len(set(orders)) == len(orders)


def test_blocks_hold_every_level_once():
    st = day_plan(CFG, 3)
    blocks = [s for s in st if s.seg == "block"]
    assert len(blocks) == 110
    for i in range(10):
        assert sorted(s.level_pct for s in blocks[11 * i:11 * i + 11]) == sorted(CFG["schedule"]["levels_pct"])


def test_mixed_command_is_open_loop_at_fixed_rate():
    cmd = mixed_cmd(CFG, 1234.4, 477, ["10.0.0.1", "10.0.0.2"], "normal", None, "/tmp/x.log")
    s = " ".join(cmd)
    assert "ratio(write=1,read=3)" in s and "duration=477s" in s and "cl=QUORUM" in s
    assert "fixed=1234/s" in s and "threads=512" in s and "dist=gaussian(1..2500000,1.5)" in s
    assert "-node 10.0.0.1,10.0.0.2" in s and "-log interval=1 file=/tmp/x.log" in s
    hot = " ".join(mixed_cmd(CFG, 100, 60, ["10.0.0.1"], "burst", "10.0.0.9", None))
    assert "-node whitelist 10.0.0.9" in hot and "ratio(write=3,read=1)" in hot
    pop = " ".join(populate_cmd(CFG, ["10.0.0.1"]))
    assert "n=2500000" in pop and "replication(factor=3)" in pop and "seq=1..2500000" in pop


STRESS_OUT = """type       total ops,    op/s,    pk/s,   row/s,    mean,     med,     .95,     .99,    .999,     max,   time,   stderr, errors,  gc: #,  max ms,  sum ms,  sdv ms,      mb
total,          1000,    1000,    1000,    1000,     1.2,     1.0,     2.0,     3.5,     9.0,    12.0,    1.0,  0.00000,      0,      0,       0,       0,       0,       0
total,          2990,    1990,    1990,    1990,     1.3,     1.1,     2.1,     4.5,     9.1,    13.0,    2.0,  0.01000,      0,      0,       0,       0,       0,       0
total,          4990,    2000,    2000,    2000,     1.3,     1.1,     2.1,    40.5,     9.1,    13.0,   12.0,  0.01000,      2,      0,       0,       0,       0,       0

Results:
Op rate                   :    1,995 op/s  [READ: 1,496 op/s, WRITE: 499 op/s]
Latency mean              :    1.3 ms [READ: 1.3 ms, WRITE: 1.2 ms]
Latency 99th percentile   :    4.4 ms [READ: 4.5 ms, WRITE: 4.1 ms]
Total errors              :          2 [READ: 2, WRITE: 0]
"""


def test_stress_output_parsed():
    s = parse_output(STRESS_OUT)
    assert s.op_rate == 1995 and s.p99_ms == 4.4 and s.mean_ms == 1.3 and s.errors == 2
    assert len(s.intervals) == 3
    assert s.achieved(skip_s=1.5) == pytest.approx(1995.0)
    assert s.p99_max_interval(skip_s=1.5) == 40.5


def test_fault_matrix():
    eps = episodes()
    assert len(eps) == 18
    assert sum(e.node_index == 1 for e in eps) == 14 and sum(e.node_index == 2 for e in eps) == 4
    assert [e.n for e in eps if e.long_recovery] == [14, 15, 16, 17, 18]
    assert all(e.fault == "mem" for e in eps[14:])
    assert first_last_disk(eps) == {1: (4, 6), 2: (12, 12)}
