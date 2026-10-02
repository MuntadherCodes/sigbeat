"""End-to-end dry run on synthetic data: every stage in order, sealing rules, a planted kill and real faults.

Small scale (days of 3.6 h) and few bootstrap replicates keep it to a few minutes; `kt dryrun` runs the same at a
larger scale from the command line.
"""
import json
import os

import numpy as np
import pandas as pd
import pytest

from ktlib import config as KC
from ktlib.analysis import stages as S
from ktlib.analysis.ingest import ingest, load_node_records, node_files, records_to_intervals
from ktlib.synth import generate


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("dry"))
    cfg0 = KC.load()
    generate(out, cfg0, scale=0.15, seed=11, noise=0.05, bias=["F3:n02:4:0.6"], faults=True)
    cfg = json.load(open(os.path.join(out, "config-synth.json")))
    KC._normalise(cfg)
    cfg["analysis"]["chain_states"] = 200
    cfg["analysis"]["power"]["oc_reps"] = 300
    hosts = json.load(open(os.path.join(out, "hosts.json")))
    cap = {a: json.load(open(os.path.join(out, f"capacity-{a}.json"))) for a in cfg["arms"]}
    work = os.path.join(out, "work")
    def ing(days):
        return ingest(os.path.join(out, "raw"), os.path.join(out, "runner"), hosts, cap, cfg, work, days)
    return {"out": out, "cfg": cfg, "work": work, "ingest": ing}


def test_sealing_and_stages(run):
    cfg, work, ing = run["cfg"], run["work"], run["ingest"]
    s2 = ing([2])
    assert all(v["days"] == [2] for v in s2.values())
    p = S.stage_power(work, cfg)
    assert p["recommendation"]["test_days"] in (1, 2, 3, 4)
    s23 = ing([2, 3])
    assert all(v["days"] == [2, 3] for v in s23.values())
    ch = S.stage_choose(work, cfg, reps=40)
    assert set(ch["arms"]) == {"shared", "dedicated"}
    m = S.stage_freeze(work, cfg, reps=40)
    for arm in m["arms"]:
        for fid, fm in m["arms"][arm].items():
            for pn, pm in fm["parts"].items():
                for u, d in pm["units"].items():
                    h = d["model"]["h"]
                    assert isinstance(h, float) and np.isfinite(h), (arm, pn, u, h)
    ing([2, 3, 4])
    with pytest.raises(SystemExit):
        S.stage_freeze(work, cfg, reps=10)          # a sealed day is open: no second freeze
    v = S.stage_verdict(work, cfg, [4], reps=60)
    f3 = v["arms"]["shared"]["fields"]["F3"]
    assert f3["verdict"] == "kill", f3["parts"]["F3"].get("bias", {}).get("status")
    killed_any = sum(r["verdict"] == "kill" for a in v["arms"].values() for r in a["fields"].values())
    assert killed_any == 1                          # only the planted bias is killed
    with pytest.raises(SystemExit):
        S.stage_confirm(work, cfg, [4], reps=10)    # a confirmation needs a day the verdict did not use
    ing([2, 3, 4, 5, 6])
    c = S.stage_confirm(work, cfg, [4, 5], reps=60)
    assert c["arms"]["shared"]["fields"]["F3"]["final"] == "kill"
    assert S._sealed_breach(work, cfg)              # the audit log shows day 4 was opened after the freeze
    flog = os.path.join(run["out"], "faults", "faults.jsonl")
    f = S.stage_faults(work, cfg, flog)
    for arm in ("shared", "dedicated"):
        st = {k: v["status"] for k, v in f["summary"][arm].items()}
        for key in ("cpu:F3", "mem:F5", "disk:F7", "net:F11"):
            assert st.get(key) == "go", (arm, key, st)
    fin = S.read_json(S.stage_path(work, "final"))
    assert fin["arms"]["shared"]["fields"]["F3"]["final"].startswith("kill")
    assert fin["arms"]["dedicated"]["fields"]["F5"]["real_faults"] == {"mem:F5": "go"}
    from ktlib.analysis.report import write_report
    rp = write_report(work, cfg, os.path.join(run["out"], "KILLTEST_REPORT.md"))
    text = open(rp).read()
    assert "Synthetic dry run" in text and "Real faults" in text and "fig1_bias.png" in text


def test_code_change_after_freeze_needs_a_declared_deviation(run, monkeypatch):
    cfg, work = run["cfg"], run["work"]
    model = S.load_model(work)
    monkeypatch.setattr(S, "code_hash", lambda: {"code_sha256": "changed", "files": 0})
    with pytest.raises(SystemExit):
        S.check_frozen(model, cfg, None)
    assert S.check_frozen(model, cfg, "reason") == ["analysis code changed since the freeze"]


def test_gate_phi_from_frames(run):
    """The online gate computes phi for every frozen CUSUM from collector records (here: synthetic day 6)."""
    from ktlib.analysis.gate import phi_from_frames
    from ktlib.analysis.ingest import assign_bins, derive_basic, link_intervals
    cfg, work, out = run["cfg"], run["work"], run["out"]
    model = S.load_model(work)
    hosts = json.load(open(os.path.join(out, "hosts.json")))
    ip_to_node = {ip: n for n, ip in hosts.items()}
    faults = [json.loads(l) for l in open(os.path.join(out, "faults", "faults.jsonl"))]
    ep = next(e for e in faults if e["arm"] == "shared" and e["fault"] == "cpu" and e["level_pct"] == 60)
    iv, links = {}, []
    ing = json.load(open(os.path.join(work, "ingest.json")))
    for n in cfg["arms"]["shared"]["nodes"]:
        hdr, recs = load_node_records(node_files(os.path.join(out, "raw"), n))
        def window(t0, t1, recs=recs):              # bind this node's records (not the loop's last)
            return [r for r in recs if t0 <= r["t"] <= t1]
        iv[n] = window
    def frames(t0, t1):
        fr, lk = {}, []
        for n in cfg["arms"]["shared"]["nodes"]:
            recs = iv[n](t0, t1)
            df = derive_basic(records_to_intervals(recs, {"clk_tck": 100, "devices": {"data": "dm-0", "slaves": ["vdb"]}},
                                                   n, cfg["collector"]["iface"]))
            df = assign_bins(df, ing[n]["x100"], cfg["analysis"]["load_bins_pct"])
            df["day"], df["seq"], df["step_start"] = 6, 0, float(df["t0"].min())
            df["usable"] = df["ok"] & (df["bin"] >= 0)
            df["fa_set"] = df["ok"]
            fr[n] = df
            lk.append(link_intervals(recs, n, ip_to_node))
        return fr, pd.concat(lk, ignore_index=True)
    quiet = phi_from_frames(model, cfg, "shared", *frames(ep["baseline_start"] - 600, ep["fault_start"]))
    busy = phi_from_frames(model, cfg, "shared", *frames(ep["fault_start"] - 300, ep["fault_end"]))
    # in control, phi stays low (the gate re-checks every 30 s, so an occasional phi just above 1 only delays it)
    assert quiet["max_phi"] < 3, quiet
    assert not busy["pass"] and busy["max_phi"] > 5
    top = max(busy["phi"], key=busy["phi"].get)
    assert top == f"F3/{ep['node']}", busy["phi"]
