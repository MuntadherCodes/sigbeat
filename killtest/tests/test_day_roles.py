"""A10 WP4: day roles, the CUSUM set and the fixed choice as settings. Defaults are the kill test's; the confirm
config's roles are burn-in 2-3, curves 4-5, reference 6, final training 4-6, sealed test days 7-10, fault day 11."""
import copy
import json
import os
import shutil

import numpy as np
import pytest

from ktlib import config as KC
from ktlib.analysis import fields as FL
from ktlib.analysis import stages as S
from ktlib.analysis.ingest import ingest
from ktlib.synth import generate

CFG = KC.load()
CONFIRM = KC.load(KC.PACKAGE_ROOT / "config" / "confirm.yaml")


def _with(cfg, **top):
    c = copy.deepcopy(cfg)
    for k, v in top.items():
        if k.startswith("analysis__"):
            c["analysis"][k[len("analysis__"):]] = v
        else:
            c[k] = v
    KC.check_switches(c)
    return c


# ------------------------------------------------------------------ settings
def test_defaults_are_the_kill_test():
    assert "days" not in CFG and "cusum_fields" not in CFG["analysis"]
    assert KC.days(CFG) == {"burn_in": [], "curve": [2], "reference": 3, "final_training": [2, 3], "first_test": 4,
                            "test": None, "fault": 6}
    assert KC.cusum_fields(CFG) == FL.CUSUM_FIELDS == list(KC.KILLTEST_CUSUM_FIELDS)
    assert KC.report_only_fields(CFG) == [] and KC.judged_fields(CFG) == FL.CUSUM_FIELDS
    assert KC.optional(CFG, ("analysis", "choice")) == "search"
    assert S.config_hash(CFG) == "8210925b8eb911ad46293f34ab834ef032183a31aae82c3ee306fee4e9483618"
    assert KC.days({}) == KC.days(CFG)                     # stages called with an empty config (tests, tools)


def test_confirm_config_roles():
    d = KC.days(CONFIRM)
    assert d == {"burn_in": [2, 3], "curve": [4, 5], "reference": 6, "final_training": [4, 5, 6], "first_test": 7,
                 "test": [7, 8, 9, 10], "fault": 11}
    assert KC.cusum_fields(CONFIRM) == ["F2", "F3", "F4", "F5", "F7", "D7", "F10", "F11", "LINKR"]
    assert len(KC.cusum_fields(CONFIRM)) == CONFIRM["analysis"]["n_cusums_per_pair"] == 9
    assert KC.report_only_fields(CONFIRM) == ["LINK"]
    assert KC.optional(CONFIRM, ("analysis", "choice")) == "fixed"
    assert CONFIRM["analysis"]["fixed_variants"] == {"F2": "peer", "F3": "peer", "F7": "peer", "D7": "peer"}
    assert KC.optional(CONFIRM, ("analysis", "centring")) == "per_unit"
    assert list(CONFIRM["arms"]) == ["dedicated"] and len(CONFIRM["arms"]["dedicated"]["nodes"]) == 6


def test_day_and_field_settings_are_checked():
    bad = [dict(days={"curve": [2], "refrence": 3}), dict(days={"reference": 2}),             # typo; ref in curve
           dict(days={"first_test": 3}), dict(days={"burn_in": [2]}),                          # training not before
           dict(days={"test": [3]}), dict(days={"fault": 4, "test": [4, 5]}),                  # test < first; fault
           dict(days={"curve": []}), dict(days={"curve": [2, 2]}), dict(days={"reference": True}),
           dict(analysis__cusum_fields=[]), dict(analysis__cusum_fields=["F2", "F2"]),
           dict(analysis__report_only_fields=["LINK"]),                                        # LINK is a CUSUM field
           dict(analysis__choice="none"), dict(analysis__fixed_variants={"F2": "peer"})]       # needs choice: fixed
    for b in bad:
        with pytest.raises(SystemExit):
            _with(CFG, **b)
    _with(CFG, days={"burn_in": [1], "curve": [2], "reference": 3, "final_training": [2, 3], "first_test": 4,
                     "test": [4, 5], "fault": 6})


def test_days_text():
    assert KC.days_text([2]) == "day 2" and KC.days_text([3, 2]) == "days 2-3" and KC.days_text([4, 5, 6]) == "days 4-6"
    assert KC.days_text([2, 4]) == "days 2, 4"


def test_rollup_leaves_report_only_fields_out():
    f = {"LINK": {"verdict": "go"}, "F11": {"verdict": "kill"}, "LINKR": {"verdict": "kill"}, "F10": {"verdict": "kill"}}
    assert S.rollup(f)["network"] == {"passing": ["LINK"], "status": "kept"}
    assert S.rollup(f, exclude=["LINK"])["network"] == {"passing": [], "status": "dropped"}


# ------------------------------------------------------------------ sealing
def _freeze_stub(work):
    os.makedirs(os.path.join(work, "frozen"), exist_ok=True)
    with open(os.path.join(work, "frozen", "model.json"), "w") as f:
        json.dump({"meta": {}, "arms": {}}, f)


def test_sealing_kill_test_defaults(tmp_path):
    w = str(tmp_path / "w")
    os.makedirs(w)
    assert S.ingest_refusal(w, CFG, [2, 3]) is None
    assert "before `kt freeze`" in S.ingest_refusal(w, CFG, [2, 3, 4])
    _freeze_stub(w)                                       # tmp_path is not a repository: no commit check
    assert S.ingest_refusal(w, CFG, [2, 3, 4]) is None
    assert "confirmation days" in S.ingest_refusal(w, CFG, [2, 3, 4, 5])    # no power stage: one test day
    os.makedirs(os.path.join(w, "stages"))
    with open(os.path.join(w, "stages", "power.json"), "w") as f:
        json.dump({"recommendation": {"test_days": 4}}, f)
    assert S.ingest_refusal(w, CFG, [4, 5, 6, 7]) is None
    assert "[4, 5, 6, 7]" in S.ingest_refusal(w, CFG, [8])
    assert S.ingest_refusal(w, CFG, [8], unsealed_ok=True) is None


def test_sealing_confirm_days_7_to_10(tmp_path):
    w = str(tmp_path / "w")
    os.makedirs(w)
    for days in ([2], [2, 3], [4, 5], [2, 3, 4, 5, 6], [6]):            # burn-in and training days before the freeze
        assert S.ingest_refusal(w, CONFIRM, days) is None, days
    for d in (7, 8, 9, 10, 11):
        assert "before `kt freeze`" in S.ingest_refusal(w, CONFIRM, [4, 5, 6, d]), d
    _freeze_stub(w)
    assert S.ingest_refusal(w, CONFIRM, [4, 5, 6, 7, 8, 9, 10]) is None
    why = S.ingest_refusal(w, CONFIRM, [11])
    assert "confirmation days" in why and "[7, 8, 9, 10]" in why                 # the fault day waits for the verdict
    os.makedirs(os.path.join(w, "stages"))
    with open(os.path.join(w, "stages", "verdict.json"), "w") as f:
        json.dump({}, f)
    assert S.ingest_refusal(w, CONFIRM, [11]) is None


def test_sealed_breach_follows_first_test(tmp_path):
    w = tmp_path / "work"
    w.mkdir()
    (w / "ingest_log.jsonl").write_text(json.dumps({"time": 1, "days": [2, 3, 4, 5, 6]}) + "\n")
    assert S._sealed_breach(str(w), CONFIRM) == []
    assert len(S._sealed_breach(str(w), CFG)) == 1                           # day 4 is sealed in the kill test
    with open(w / "ingest_log.jsonl", "a") as f:
        f.write(json.dumps({"time": 2, "days": [7]}) + "\n")
    assert len(S._sealed_breach(str(w), CONFIRM)) == 1


# ------------------------------------------------------------------ fixed choice
def test_fixed_choice(tmp_path):
    c = _with(CFG, analysis__choice="fixed", analysis__fixed_variants={"F2": "peer", "F7": "slave"})
    out = S.stage_choose(str(tmp_path), c)
    for arm in c["arms"]:
        r = out["arms"][arm]
        assert set(r) == set(FL.CUSUM_FIELDS)
        assert r["F2"]["variant"] == "peer" and r["F7"]["variant"] == "slave" and r["F3"]["variant"] == "primary"
        assert all(x["knee"] is None and not x["knee_used"] for x in r.values())
        # fixed before any data: not an alternative chosen on data, so a go stays possible (corrected in WP5)
        assert not any(x["alternative_used"] for x in r.values()) and all(x["fixed"] for x in r.values())
    assert out["choice"] == "fixed"
    with pytest.raises(SystemExit):
        S.stage_choose(str(tmp_path), _with(c, analysis__fixed_variants={"F2": "nope"}))
    with pytest.raises(SystemExit):
        S.stage_choose(str(tmp_path), _with(c, analysis__fixed_variants={"F99": "peer"}))


# ------------------------------------------------------------------ synthetic pipeline, every day shifted by three
@pytest.fixture(scope="module")
def shifted(tmp_path_factory):
    """The kill test's synthetic dry run (test_pipeline.py), with every day role three days later: curve day 5,
    reference day 6, final training 5-6, first sealed day 7 (one test day), fault day 9."""
    out = str(tmp_path_factory.mktemp("shift3"))
    cfg0 = copy.deepcopy(CFG)
    seeds = cfg0["schedule"]["day_seeds"]
    cfg0["schedule"]["day_seeds"] = {d + 3: seeds[d] for d in (2, 3, 4, 5)}
    generate(out, cfg0, scale=0.15, seed=11, noise=0.05, bias=["F3:n02:7:0.6"], faults=True, days=(5, 6, 7, 8),
             fault_day=9)
    cfg = json.load(open(os.path.join(out, "config-synth.json")))
    KC._normalise(cfg)
    cfg["days"] = {"curve": [5], "reference": 6, "final_training": [5, 6], "first_test": 7, "test": [7], "fault": 9}
    KC.check_switches(cfg)
    cfg["analysis"]["chain_states"] = 200
    cfg["analysis"]["power"]["oc_reps"] = 300
    hosts = json.load(open(os.path.join(out, "hosts.json")))
    cap = {a: json.load(open(os.path.join(out, f"capacity-{a}.json"))) for a in cfg["arms"]}

    def ing(work, days):
        return ingest(os.path.join(out, "raw"), os.path.join(out, "runner"), hosts, cap, cfg, work, days)
    return {"out": out, "cfg": cfg, "ingest": ing}


def test_shifted_pipeline(shifted):
    cfg, ing, out = shifted["cfg"], shifted["ingest"], shifted["out"]
    work = os.path.join(out, "work")
    assert all(v["days"] == [5] for v in ing(work, [5]).values())
    p = S.stage_power(work, cfg)
    assert "day-5 in-sample" in p["notes"][0] and "day-6 choice" in p["notes"][0]
    assert all(v["days"] == [5, 6] for v in ing(work, [5, 6]).values())
    assert S.ingest_refusal(work, cfg, [5, 6, 7]) and "before `kt freeze`" in S.ingest_refusal(work, cfg, [7])
    S.stage_choose(work, cfg, reps=40)
    pre = os.path.join(out, "work-at-freeze")
    shutil.copytree(work, pre)                           # for the fixed-choice run below
    m = S.stage_freeze(work, cfg, reps=40)
    assert m["meta"]["days_seen"] == [5, 6] and m["meta"]["breach"] == []
    for arm in m["arms"]:
        for fm in m["arms"][arm].values():
            for pm in fm["parts"].values():
                for d in pm["units"].values():
                    assert isinstance(d["model"]["h"], float) and np.isfinite(d["model"]["h"])
    assert S.ingest_refusal(work, cfg, [5, 6, 7]) is None
    ing(work, [5, 6, 7])
    with pytest.raises(SystemExit):
        S.stage_freeze(work, cfg, reps=10)               # day 7 is open: no second freeze
    v = S.stage_verdict(work, cfg, [7], reps=60)
    assert v["arms"]["shared"]["fields"]["F3"]["verdict"] == "kill"
    assert sum(r["verdict"] == "kill" for a in v["arms"].values() for r in a["fields"].values()) == 1
    ing(work, [5, 6, 7, 9])
    f = S.stage_faults(work, cfg, os.path.join(out, "faults", "faults.jsonl"))       # day from days.fault
    assert f["day"] == 9
    for arm in ("shared", "dedicated"):
        st = {k: x["status"] for k, x in f["summary"][arm].items()}
        for key in ("cpu:F3", "mem:F5", "disk:F7", "net:F11"):
            assert st.get(key) == "go", (arm, key, st)
    fin = S.read_json(S.stage_path(work, "final"))
    assert fin["arms"]["shared"]["fields"]["F3"]["final"].startswith("kill")

    # the same data with A10's choice settings: fixed peer variants, LINK report-only (out of the roll-up)
    c2 = copy.deepcopy(cfg)
    c2["analysis"].update(choice="fixed", fixed_variants={"F2": "peer", "F3": "peer", "F7": "peer"},
                          cusum_fields=["F2", "F3", "F4", "F5", "F7", "F10", "F11", "LINKR"],
                          report_only_fields=["LINK"])
    # WP5: power on the reference day's noise and the undecided rule (at 1.0, every between-the-lines field)
    c2["analysis"]["power"].update(mode="reference", undecided_below=1.0)
    KC.check_switches(c2)
    os.remove(os.path.join(pre, "stages", "choose.json"))
    pw = S.stage_power(pre, c2)
    assert pw["mode"] == "reference" and pw["train_days"] == 2 and pw["test_days"] == 1
    assert pw["fields"]["shared/F3"]["rule"].startswith("node_interval") and pw["fields"]["shared/LINK"]["report_only"]
    ch = S.stage_choose(pre, c2, reps=40)
    assert ch["arms"]["shared"]["F3"]["variant"] == "peer" and ch["arms"]["shared"]["LINK"]["variant"] == "primary"
    m2 = S.stage_freeze(pre, c2, reps=40)
    assert m2["meta"]["design_power"] == {k: x["design_pass_prob"] for k, x in pw["fields"].items()}
    assert not m2["arms"]["shared"]["F3"]["alternative_used"]          # fixed in advance: go stays possible
    assert m2["arms"]["shared"]["F3"]["variant"] == "peer" and "LINK" in m2["arms"]["shared"]
    ing(pre, [5, 6, 7])
    v2 = S.stage_verdict(pre, c2, [7], reps=60)
    for arm, ar in v2["arms"].items():
        assert "LINK" in ar["fields"]                    # judged and reported
        assert all("LINK" not in r["passing"] for r in ar["resources"].values())
        for fid, r in ar["fields"].items():
            between = "a check fell between the go and kill columns" in r["reasons"]
            low = any(x.startswith("design power") for x in r["reasons"])
            ps_ = [pw["fields"][f"{arm}/{p}"]["design_pass_prob"] for p in r["parts"] if f"{arm}/{p}" in pw["fields"]]
            if between and ps_ and min(ps_) < 1.0:
                assert r["verdict"] == "undecided" and low, (arm, fid, r["verdict"], r["reasons"])
            else:
                assert not low
