"""A10 WP6: a synthetic run with the confirmatory analysis settings and 15-minute fault windows (fault minutes 2-5
for the shift, T_D censored at 15 minutes, every field measured, the slowed-node gate, attribution, hypotheses and
the reports). The synthetic set has the kill test's episode matrix, three nodes per arm and one test day, so
results are checked for their rules and shapes, never for values (a synthetic dry run is never a result)."""
import copy
import json
import os

import numpy as np
import pytest

from ktlib import config as KC
from ktlib.analysis import stages as S
from ktlib.analysis.ingest import ingest
from ktlib.synth import generate

CFG = KC.load()
INF = float("inf")


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("a10"))
    cfg0 = copy.deepcopy(CFG)
    cfg0["faults"].update(fault_s=900, recovery_s=600, recovery_long_s=900, dead_man_s=1500)
    generate(out, cfg0, scale=0.15, seed=12, noise=0.05, faults=True, days=(2, 3, 4), fault_day=6,
             jolokia_latency=True)
    cfg = json.load(open(os.path.join(out, "config-synth.json")))
    KC._normalise(cfg)
    cfg["days"] = {"burn_in": [], "curve": [2], "reference": 3, "final_training": [2, 3], "first_test": 4,
                   "test": [4], "fault": 6}
    conf = KC.load(os.path.join(os.path.dirname(__file__), "..", "config", "confirm.yaml"))["analysis"]
    a = cfg["analysis"]
    a.update(choice="fixed", fixed_variants={"F2": "peer", "F3": "peer", "F7": "peer", "D7": "peer"},
             cusum_fields=["F2", "F3", "F4", "F5", "F7", "D7", "F10", "F11", "LINKR"], report_only_fields=["LINK"],
             centring="per_unit", hypotheses=conf["hypotheses"], attribution=conf["attribution"],
             reports=dict(conf["reports"], contention={"devices": ["dm-0", "vdb"]}))
    a["detection"].update({k: conf["detection"][k] for k in ("go_median_s", "kill_median_s_at_50", "window_s",
                                                              "report_lines_s")})
    a["real_faults"].update(conf["real_faults"])
    a["power"].update(mode="reference", undecided_below=0.9, oc_reps=300)
    a["chain_states"] = 200
    KC.check_switches(cfg)
    hosts = json.load(open(os.path.join(out, "hosts.json")))
    cap = {x: json.load(open(os.path.join(out, f"capacity-{x}.json"))) for x in cfg["arms"]}
    work = os.path.join(out, "work")

    def ing(days):
        return ingest(os.path.join(out, "raw"), os.path.join(out, "runner"), hosts, cap, cfg, work, days)
    ing([2, 3])
    S.stage_power(work, cfg)
    S.stage_choose(work, cfg, reps=40)
    model = S.stage_freeze(work, cfg, reps=40)
    ing([2, 3, 4])
    verdict = S.stage_verdict(work, cfg, [4], reps=60)
    ing([2, 3, 4, 6])
    faults = S.stage_faults(work, cfg, os.path.join(out, "faults", "faults.jsonl"))
    return {"out": out, "cfg": cfg, "work": work, "model": model, "verdict": verdict, "faults": faults}


def test_detection_window_and_lines(run):
    for ar in run["verdict"]["arms"].values():
        for fid, r in ar["fields"].items():
            for p in r["parts"].values():
                d = p.get("detection", {})
                if d.get("status") not in (None, "n/a"):
                    assert set(d["other_lines"]) == {"120"}
                    for x in d["detail"].values():
                        assert x["n"] == 0 or x["median_s"] <= 1200 or x["median_s"] == INF


def test_fault_windows_censoring_and_measures(run):
    f, cfg = run["faults"], run["cfg"]
    for e in f["episodes"]:
        judged = set(S.fault_targets(cfg).get(e["fault"], []))
        assert {x["field"] for x in e["fields"].values()} >= judged
        for pn, x in e["fields"].items():
            for u, st in (x.get("per_unit") or {}).items():
                if "n_fault" in st:
                    assert st["n_fault"] <= 24                     # fault minutes 2-5: at most 24 intervals of 10 s
            for u, t in (x.get("td_unit") or {}).items():
                assert t["td_s"] is None or 0 < t["td_s"] <= 900 + 10
                assert not (t["alarm_at_onset"] and t["alarm_in_fault"])
            assert all(v == INF or v <= 900 for v in x["td_s"])
        assert set(e["td"]) >= {"judged_s", "any_s", "alarm_at_onset"}
        if e["fault"] in ("ddelay", "mem"):
            assert e["slowed"]["slowed"] is True                  # the synthetic latency triples / doubles
        else:
            assert "slowed" not in e
    assert "summary_ungated" in f and "td_summary" in f


def test_summary_rules(run):
    for arm, s in run["faults"]["summary"].items():
        keys = set(s)
        assert {"net:F11", "net:LINKR", "ddelay:F7", "cpu:F3", "cpu_large:F3"} <= keys
        assert not any(k.startswith(("mem:", "disk:")) for k in keys)        # no claim: not judged
        assert s["ddelay:F7"]["status"] == "n/a"           # the kill-test matrix has no 85% disk-delay episode
        assert set(s["cpu_large:F3"]["levels"]) == {60}
        assert s["net:F11"]["status"] == "go" and s["net:LINKR"]["status"] == "go"


def test_final_hypotheses_attribution_reports(run):
    work, cfg = run["work"], run["cfg"]
    fin = S.read_json(S.stage_path(work, "final"))
    for arm, ar in fin["arms"].items():
        h = ar["hypotheses"]
        assert h["H-DISK"]["status"] == "not confirmed"          # disk delay not evaluable here
        net_go = [f for f in ("F11", "LINKR") if str(ar["fields"][f]["final"]).startswith("go")]
        assert (h["H-NET"]["status"] == "confirmed") == bool(net_go)
    att = S.stage_attribution(work, cfg)
    net = [e for e in att["episodes"] if e["fault"] == "net" and e["detected"]]
    assert net and all(e["named"] in ("network", "unattributed") or e["named"] in att["resources"] for e in net)
    assert sum(e.get("correct", False) for e in net) >= len(net) // 2
    from ktlib.analysis.a10 import stage_reports
    km = S.read_json(os.path.join(work, "frozen", "knee_model.json"))
    assert run["model"]["meta"]["knee_model_sha256"] == S.file_sha256(os.path.join(work, "frozen", "knee_model.json"))
    rep = stage_reports(work, cfg, raw_dir=os.path.join(run["out"], "raw"),
                        faults_file=os.path.join(run["out"], "faults", "faults.jsonl"), reps=40)
    assert rep["exploratory_cpu"]["label"].startswith("EXPLORATORY") and rep["exploratory_cpu"]["max_bin"] == 5
    for arm in km["arms"]:
        assert set(rep["knee_variants"]["arms"][arm]) == {"F3", "F7"}
    assert rep["burn_in"] == {"note": "no burn-in days (days.burn_in)"}
    assert all(len(v) > 0 for v in rep["hourly_corr"]["arms"].values())
    disk = rep["contention"]["episodes"]
    assert disk and all(e["base"] and e["fault"] for e in disk)
    assert rep["disk_use"] == {"note": "no day captures found"}


def test_report_has_the_a10_sections(run):
    from ktlib.analysis.report import write_report
    p = write_report(run["work"], run["cfg"], os.path.join(run["out"], "REPORT.md"))
    text = open(p, encoding="utf-8").read()
    for h in ("## Hypotheses (A10 section 4)", "## Real faults without the slowed-node gate",
              "## Real-fault T_D per episode", "## Attribution (A10 section 6", "## Reports beside the verdict",
              "EXPLORATORY", "Sample-size rule on the training days' noise"):
        assert h in text, h


def test_gate_target_filter(run):
    """A10 section 7: the gate on the target node's own CUSUMs and the monitors' link CUSUMs to it; peer fields still
    see every node's frames; report-only LINK never gates."""
    import pandas as pd
    from ktlib.analysis.gate import phi_from_frames
    from ktlib.analysis.ingest import load_intervals, load_links
    work, cfg = run["work"], run["cfg"]
    model = S.load_model(work)
    for arm, spec in cfg["arms"].items():
        nodes = spec["nodes"]
        iv = {}
        for n in nodes:
            d = load_intervals(work, n)
            iv[n] = d[d["day"] == 6].head(90).reset_index(drop=True)
        g = set().union(*(set(x["g"]) for x in iv.values()))
        lk = pd.concat([load_links(work, n) for n in nodes], ignore_index=True)
        lk = lk[lk["g"].isin(g)]
        every = phi_from_frames(model, cfg, arm, iv, lk)
        tgt = nodes[1]
        one = phi_from_frames(model, cfg, arm, iv, lk, target=tgt)
        assert one["target"] == tgt and one["phi"] and set(one["phi"]) < set(every["phi"])
        for k in one["phi"]:
            part, unit = k.split("/", 1)
            assert unit == tgt or unit.endswith(">" + tgt), k
            assert one["phi"][k] == every["phi"][k]
        assert any(k.startswith("LINKR/") for k in one["phi"]) and not any(k.startswith("LINK/") for k in every["phi"])
