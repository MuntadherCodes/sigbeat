"""A10 WP9: the outcome-deciding values of config/confirm.yaml against A10 (ktlib/preflight.py), and the checklist."""
import copy
import os

from ktlib import config as KC
from ktlib import preflight as P

HERE = os.path.dirname(__file__)
CONF = KC.load(os.path.join(HERE, "..", "config", "confirm.yaml"))


def test_confirm_yaml_equals_a10():
    assert P.check_a10_values(CONF) == []


def test_killtest_yaml_differs():
    bad = {b["setting"] for b in P.check_a10_values(KC.load(os.path.join(HERE, "..", "config", "killtest.yaml")))}
    assert {"days.test", "analysis.detection.window_s", "analysis.peer_min", "faults.fault_s"} <= bad


def test_each_value_change_is_caught():
    for path, change in (("analysis.power.undecided_below", 0.8), ("analysis.threshold_allowance", 0.3),
                         ("analysis.detection.window_s", 600), ("faults.gate_timeout_s", 600),
                         ("analysis.real_faults.single_level", ["cpu_large", "ddelay"]), ("days.reference", 5),
                         ("analysis.cusum_fields", ["F2", "F3", "F4", "F5", "F7", "D7", "F10", "F11", "LINK"])):
        c = copy.deepcopy(CONF)
        x = c
        keys = path.split(".")
        for k in keys[:-1]:
            x = x[k]
        x[keys[-1]] = change
        assert [b["setting"] for b in P.check_a10_values(c)] == [path], path


def test_episode_table_rules():
    c = copy.deepcopy(CONF)
    c["faults"]["episodes"][0]["node"] = "d03"            # net at 60% on d02 and d03; d03 gets a third type
    bad = {b["setting"] for b in P.check_a10_values(c)}
    assert bad == {"faults.episodes (two fault types per node)"}
    c = copy.deepcopy(CONF)
    c["faults"]["episodes"][4]["node"] = "d01"            # net at 60% twice on d01
    bad = {b["setting"] for b in P.check_a10_values(c)}
    assert bad == {"faults.episodes (net at 60%)"}
    c = copy.deepcopy(CONF)
    c["faults"]["episodes"] = c["faults"]["episodes"][:-1]
    assert "faults.episodes (counts)" in {b["setting"] for b in P.check_a10_values(c)}
    c = copy.deepcopy(CONF)
    e = c["faults"]["episodes"]
    e[0], e[-1] = e[-1], e[0]
    assert "faults.episodes (order)" in {b["setting"] for b in P.check_a10_values(c)}


def test_checklist_runs_offline():
    r = P.run(public_ip="192.0.2.1", token_expires="2027-01-01", test_end="2026-11-30")
    it = r["items"]
    assert it["P1 configuration equals A10"]["status"] == "PASS"
    assert it["P7 nodetool only in the schedule's repair step"]["status"] == "PASS"
    assert it["P9 DigitalOcean token valid past the test"]["status"] == "PASS"
    assert P.run(token_expires="2026-11-01", test_end="2026-11-30")["items"][
        "P9 DigitalOcean token valid past the test"]["status"] == "FAIL"
    assert len(r["code_hash"]) == 64
