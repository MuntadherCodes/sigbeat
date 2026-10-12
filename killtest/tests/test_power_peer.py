"""A10 WP5: field D7, the peer minimum (analysis.peer_min), the power stage on the training days' noise
(analysis.power.mode: reference; A10 Clarification 3) and the undecided rule's setting. Defaults are the kill test's
behaviour, so config/killtest.yaml and its hash are unchanged."""
import copy
import json
import os

import numpy as np
import pandas as pd
import pytest

from ktlib import config as KC
from ktlib.analysis import checks as C
from ktlib.analysis import fields as FL
from ktlib.analysis import stages as S

CFG = KC.load()
CONFIRM = KC.load(os.path.join(os.path.dirname(__file__), "..", "config", "confirm.yaml"))
ROOT = os.path.join(os.path.dirname(__file__), "..")
ARCHIVE = os.path.join(ROOT, "results", "killtest", "work")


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
    assert KC.optional(CFG, ("analysis", "peer_min")) == 1
    assert KC.optional(CFG, ("analysis", "power", "mode")) == "curve"
    assert KC.optional(CFG, ("analysis", "power", "undecided_below")) is None
    assert "peer_min" not in CFG["analysis"] and "mode" not in CFG["analysis"]["power"]
    assert S.config_hash(CFG) == "8210925b8eb911ad46293f34ab834ef032183a31aae82c3ee306fee4e9483618"
    assert S.design_power("unused", CFG) is None


def test_confirm_settings():
    a = CONFIRM["analysis"]
    assert KC.optional(CONFIRM, ("analysis", "peer_min")) == 3
    assert a["power"]["mode"] == "reference" and a["power"]["undecided_below"] == 0.9
    assert "D7" in KC.cusum_fields(CONFIRM) and a["fixed_variants"]["D7"] == "peer"


def test_bad_settings_are_refused():
    for kw in (dict(analysis__peer_min=0), dict(analysis__peer_min=2.5), dict(analysis__peer_min=True),
               dict(analysis__power__mode="peer"), dict(analysis__power__undecided_below=0.9),   # needs reference
               dict(analysis__power__mode="reference", analysis__power__undecided_below=1.5),
               dict(analysis__power__mode="reference", analysis__power__undecided_below=0)):
        with pytest.raises(SystemExit):
            _with(CFG, **kw)
    assert KC.optional(_with(CFG, analysis__peer_min=2), ("analysis", "peer_min")) == 2


# ------------------------------------------------------------------ D7
def test_d7_is_loop0_latency_per_io():
    reg = FL.registry()
    assert [v.name for v in reg["D7"]] == ["primary", "peer"] and reg["D7"][1].peer
    assert "D7" not in FL.CUSUM_FIELDS                       # not in the kill test's set
    rng = np.random.default_rng(0)
    n = 50
    iv = pd.DataFrame({"ok": True, "dt": 10.0, "x_req": 100.0,
                       **{f"d_{p}_{c}": rng.integers(50, 500, n).astype(float)
                          for p in ("sl", "dm") for c in ("reads", "writes", "rms", "wms", "rsect", "wsect")}})
    a, b = FL.d7_primary(iv, CFG), FL.f7_slave(iv, CFG)
    pd.testing.assert_frame_equal(a, b)
    exp = np.log((iv.d_sl_rms + iv.d_sl_wms) / (iv.d_sl_reads + iv.d_sl_writes))
    assert np.allclose(a["y"], exp)
    assert not np.allclose(a["y"], FL.f7_primary(iv, CFG)["y"])      # loop0, not dm-0


# ------------------------------------------------------------------ peer minimum
def _peerset(cfg, n_units=4, n=400):
    rng = np.random.default_rng(3)
    rows = []
    for i in range(n_units):
        lnx = rng.uniform(5, 8, n)
        rows.append(pd.DataFrame({"unit": f"d0{i + 1}", "g": np.arange(n), "day": np.where(np.arange(n) < n // 2, 2, 4),
                                  "segkey": np.arange(n) // 40, "bin": np.floor((lnx - 5) / 3 * 11).clip(0, 10),
                                  "usable": True, "valid": True, "fa_set": True, "lnx": lnx,
                                  "y": 0.3 * lnx + rng.normal(0, 0.05, n), "z": np.nan}))
    F = pd.concat(rows, ignore_index=True)
    F["bin"] = F["bin"].astype(int)
    return C.PartSet(F, "cont", cfg, [2], [4], peer=True)


def test_peer_minimum():
    E = {f"d0{i + 1}": np.arange(200, dtype=float) * 0 + (i + 1) for i in range(4)}
    E["d02"][:50] = np.nan                     # rows 0-49: d01 has 2 valid peers (d03, d04)
    E["d03"][:25] = np.nan                     # rows 0-24: d01 has 1 valid peer (d04)
    for pm in (1, 2, 3):
        ps = _peerset(_with(CFG, analysis__peer_min=pm))
        assert ps.peer_min == pm
        r = ps.peer_transform(E)["d01"]
        assert np.isfinite(r[:25]).all() == (pm <= 1)                        # 1 valid peer
        assert np.isfinite(r[25:50]).all() == (pm <= 2)                      # 2 valid peers
        assert np.isnan(r[:25]).all() == (pm > 1) and np.isnan(r[25:50]).all() == (pm > 2)
        assert np.allclose(r[50:], 1 - (2 + 3 + 4) / 3)                     # 3 valid peers: always evidence
        if pm == 1:
            assert np.allclose(r[:25], 1 - 4) and np.allclose(r[25:50], 1 - (3 + 4) / 2)


def test_peer_minimum_default_reproduces_the_kill_test():
    E = {f"d0{i + 1}": np.random.default_rng(i).normal(size=200) for i in range(4)}
    E["d02"][:80] = np.nan
    a = _peerset(CFG).peer_transform(E)
    b = _peerset(_with(CFG, analysis__peer_min=1)).peer_transform(E)
    for u in a:
        assert np.array_equal(a[u], b[u], equal_nan=True)


# ------------------------------------------------------------------ power: run 29's table from the same inputs
def test_power_matches_run_29():
    """IMPLEMENT_A10 WP5: t = 3, k = 4, six nodes, A5's per-node rule, run 27's inputs (q6_power.json, case A)
    give run 29's F7-rel 0.954 and F3-rel 0.072, through the function the power stage calls."""
    inp = json.load(open(os.path.join(ROOT, "results", "killtest", "explore", "tables", "q6_power.json")))
    got = {}
    for fid in ("F3", "F7"):
        x = inp[fid]
        got[fid] = S.design_pass_prob(CFG, x["sig_bin"], x["rho"], x["rows_per_day"], x["r_nodes"], 6, True, 3, 4)
        assert round(S.design_pass_prob(CFG, x["sig_bin"], x["rho"], x["rows_per_day"], x["r_nodes"], 6, True, 2, 4),
                     3) == round(x["A"]["4"], 3)                             # run 27's A row, k = 4
    G = pd.read_csv(os.path.join(ROOT, "results", "killtest", "explore", "tables", "q6_power_train.csv"))
    row = G[(G.train_days == 3) & (G.test_days == 4)].set_index("field")["pass_prob"]
    assert got["F7"] == row["F7-rel"] == 0.954 and got["F3"] == row["F3-rel"] == 0.0715     # printed as 0.072


@pytest.mark.skipif(not os.path.isdir(os.path.join(ARCHIVE, "intervals")), reason="kill-test interval tables absent")
def test_power_reference_mode_on_the_archive(tmp_path):
    """The reference-mode stage on the three-node archive (dedicated arm; 2 peers, as A10 allows for test runs):
    day 3's residuals against the day-2 curves, the fixed variants, A5's rule for peer variants."""
    work = tmp_path / "work"
    work.mkdir()
    for d in ("intervals", "links"):
        os.symlink(os.path.abspath(os.path.join(ARCHIVE, d)), work / d)
    cfg = copy.deepcopy(CFG)
    cfg["arms"] = {"dedicated": cfg["arms"]["dedicated"]}
    cfg["days"] = {"curve": [2], "reference": 3, "final_training": [2, 3], "first_test": 4, "test": [4, 5, 6, 7],
                   "fault": 8}
    cfg["analysis"].update(choice="fixed", fixed_variants={"F2": "peer", "F3": "peer", "F7": "peer", "D7": "peer"},
                           cusum_fields=["F2", "F3", "F4", "F5", "F7", "D7", "F10", "F11", "LINKR"],
                           report_only_fields=["LINK"], peer_min=2)
    cfg["analysis"]["power"].update(mode="reference", undecided_below=0.9, oc_reps=300)
    KC.check_switches(cfg)
    p = S.stage_power(str(work), cfg)
    assert p["mode"] == "reference" and p["train_days"] == 2 and p["test_days"] == 4
    assert set(p["fields"]) == {f"dedicated/{f}" for f in ("F2", "F3", "F7", "D7", "LINK")}
    for k, x in p["fields"].items():
        peer = x["field"] != "LINK"
        assert x["units"] == (3 if peer else 6) and x["rule"].startswith("node_interval" if peer else "pooled")
        assert x["report_only"] == (x["field"] == "LINK") and x["design_pass_prob"] == x["pass_prob"][4]
        assert x["design_pass_prob"] == S.design_pass_prob(cfg, [x["sd_bin"].get(b, np.nan) for b in range(11)],
                                                           x["rho"], x["rows_per_bin"], x["r_nodes"], x["units"], peer, 2, 4)
    assert S.design_power(str(work), cfg) == {k: x["design_pass_prob"] for k, x in p["fields"].items()}
