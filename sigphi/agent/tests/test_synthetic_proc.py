"""SPEC.md 7.3: the agent against kt_collector on the same synthetic /proc tree for 12 boundaries. The original collector
(killtest/node/kt_collector.py) and the agent sample the same tree, advanced by known deltas at every boundary, with an
`ss` stub whose table changes per boundary and a stub host that sends `work` over the hook (withheld for two
boundaries). Pass: the agent's decoded signatures equal the quantities ktlib's interval builder derives from the
collector's records (the builder SPEC 7.2 showed equal to the Java one) for every Linux counter delta, dt and ok; the
link rows equal ingest.link_intervals on the collector's records; the codes equal encode() of those deltas; the two
withheld boundaries carry the absent code for req, not zero."""
import base64
import json
import math
import os
import time

import pytest

import fake_tree as ft
import sigphi_agent as sa
from conftest import load_original_collector
from test_agent_units import FakeClock, FakeHost, counters, decode_b64

S0 = 1_700_000_000
N = 12
WITHHELD = {4, 9}


def ref_quantities(iv_row, clk):
    """Quantities.fromRaw on a ktlib interval row (the Java agent-side function, in Python for the test)."""
    def v(k):
        x = iv_row.get(k)
        return float(x) if x is not None and x == x else float("nan")

    def rint(x):
        return float("nan") if x != x else float(round(x))
    return [v("d_j_tbl_read_count") + v("d_j_tbl_write_count") + v("d_j_cr_read_count") + v("d_j_cr_write_count"),
            rint((v("d_proc_ut") + v("d_proc_st")) * 100.0 / clk), rint(v("d_thr_all_wait") / 1000.0), rint(v("d_cpu_steal") * 100.0 / clk),
            rint((v("d_cpu_user") + v("d_cpu_nice") + v("d_cpu_sys") + v("d_cpu_steal")) * 100.0 / clk),
            v("d_vm_pgmajfault") + v("d_vm_pswpin"), v("d_dm_reads") + v("d_dm_writes"), v("d_dm_rms") + v("d_dm_wms"), v("d_dm_rsect") + v("d_dm_wsect"),
            v("d_net_tx_pkts"), v("d_net_rx_pkts"), v("d_net_rx_errs") + v("d_net_tx_errs") + v("d_net_rx_drop") + v("d_net_tx_drop"),
            v("d_tcp_retrans"), v("d_tcp_outsegs")]


def test_agent_equals_collector_on_the_synthetic_tree(tmp_path, monkeypatch):
    from ktlib.analysis.ingest import link_intervals, records_to_intervals
    kco = load_original_collector()
    clock = FakeClock(S0)
    monkeypatch.setattr(time, "time", clock)
    P, S, CG = ft.write_tree(str(tmp_path), 0)
    ft.set_ss(str(tmp_path), 0)
    ccfg = ft.cfg_for(kco, str(tmp_path), P, S, CG)
    ccfg["jolokia_url"] = "http://127.0.0.1:1/jolokia/"          # the original collector: Jolokia unreachable, error counted
    acfg = ft.cfg_for(sa, str(tmp_path), P, S, CG)
    acfg.update(hook_port=0, hook_deadline_ms=300)
    col = kco.Collector(ccfg)
    col.devs = col.find_devices()
    agent = sa.Agent(acfg)
    agent.devs = agent.find_devices()
    agent.hook.start()
    sigs, links = {}, {}
    col_recs = []
    try:
        host = FakeHost(agent.hook.port)
        host.send({"k": "hello", "host": "cassandra", "pid": ft.PID, "version": "4.1.9"})
        time.sleep(0.1)
        for k in range(N):
            ft.write_tree(str(tmp_path), k)
            ft.set_ss(str(tmp_path), k)
            s = S0 + 10 * k
            clock.now = s + 0.003
            crec = col.sample(s)                       # the original collector (Jolokia unreachable: jmx {})
            col.write(crec)
            col_recs.append(crec)
            arec = agent.sample(s)                     # the same instant: t0, t1 and dt must come out identical
            agent.on_boundary(arec)
            if k not in WITHHELD:
                host.send({"k": "work", "s": s, "t": s + 0.05, **counters(k)})
            if k >= 1:
                m = host.recv_kind("sig")
                assert m is not None and m["s"] == s, f"boundary {k}: no signature"
                sigs[k] = m
                lm = host.recv_kind("links")
                assert lm is not None and lm["s"] == s
                links[k] = lm["links"]
        host.close()
    finally:
        col.close()
        agent.close()
        agent.hook.close()
    assert col.errors["jolokia"] == N and agent.errors["jolokia"] == 0
    # the collector's records through ktlib's interval builder (SPEC 7.2: equal to the Java builder on the archive)
    hdr = {"clk_tck": col.clk_tck, "devices": col.devs}
    df = records_to_intervals(col_recs, hdr, "n01", "eth1")
    assert len(df) == N - 1
    assert df["ok"].all() and (df["dt"] == 10.0).all() or all(abs(x - 10.0) < 1e-6 for x in df["dt"])
    mismatches = []
    for k in range(1, N):
        row = df.iloc[k - 1].to_dict()
        d = decode_b64(sigs[k]["b64"])
        ref = ref_quantities(row, col.clk_tck)
        assert sigs[k]["valid"] is True and d["dt_ms"] == 10000 and sigs[k]["dt_ms"] == 10000
        assert d["stamp"] == ((S0 + 10 * k) // 10) % 4096 and sigs[k]["g"] == int(row["g"])
        for i, f in enumerate(sa.FIELDS):
            if f == "req":
                continue                                # the collector had no Jolokia; req is checked against the host below
            got, exp = d["q"][i], ref[i]
            if not ((math.isnan(got) and math.isnan(exp)) or got == exp):
                mismatches.append((k, f, got, exp))
            assert d["codes"][i] == sa.u16h_encode(exp), (k, f, d["codes"][i], exp)
        # req: the host's counters, absent (not zero) for the two withheld boundaries and the one after each
        expect_absent = k in WITHHELD or (k - 1) in WITHHELD
        assert sigs[k]["req_absent"] is expect_absent, (k, sigs[k]["req_absent"])
        if expect_absent:
            assert d["codes"][0] == 65535 and sigs[k]["fields"]["req"] is None
        else:
            assert d["q"][0] == 900 and d["codes"][0] == 900
        # the hand-known deltas of the tree
        exp_hand = ft.expected_quantities(k, counters(k - 1), counters(k), clk=col.clk_tck)
        for f in sa.FIELDS[1:]:
            assert sigs[k]["fields"][f] == exp_hand[f], (k, f, sigs[k]["fields"][f], exp_hand[f])
        assert d["ages"] == [0, 0, 0, 0]
    assert mismatches == [], mismatches
    # the link rows against ingest.link_intervals on the collector's records (peers by IP)
    ip_to_node = {"10.0.0.2": "n02", "10.0.0.3": "n03", "10.0.0.1": "n01"}
    lk = link_intervals(col_recs, "n01", ip_to_node)
    for _, r in lk.iterrows():
        k = int(round(r["g"] - S0 / 10)) + 1
        mine = {ip_to_node[x["peer"]]: x for x in links[k]}
        m = mine[r["target"]]
        for c in ("rtt_ms", "d_retrans", "d_segs"):
            b = float(r[c])
            if math.isnan(b):
                assert m[c] is None, (k, r["target"], c, m[c])
            else:
                assert m[c] is not None and abs(float(m[c]) - b) < 1e-9, (k, r["target"], c, m[c], b)
    assert len(lk) == sum(len(v) for v in links.values())
    # the agent's own raw records rebuild the same intervals (replay-raw and kt ingest read them unchanged)
    out = agent.cfg["out_dir"]
    files = sorted(os.listdir(out))
    import gzip
    arecs = [json.loads(l) for f in files for l in gzip.open(os.path.join(out, f), "rt")]
    hdr_a = arecs[0]["hdr"]
    arecs = [r for r in arecs if "thr" in r or "jmx" in r]
    df_a = records_to_intervals(arecs, hdr_a, "n01", "eth1")
    assert len(df_a) == N - 1
    for c in df.columns:
        if c.startswith("d_j_") or c == "node":
            continue
        for i in range(N - 1):
            a, b = df_a.iloc[i][c], df.iloc[i][c]
            if isinstance(b, (bool,)) or c == "ok":
                assert bool(a) == bool(b), (c, i)
            else:
                a, b = float(a), float(b)
                assert (math.isnan(a) and math.isnan(b)) or a == b, (c, i, a, b)
    req_a = (df_a["d_j_tbl_read_count"] + df_a["d_j_tbl_write_count"] + df_a["d_j_cr_read_count"] + df_a["d_j_cr_write_count"]).tolist()
    for k in range(1, N):
        exp_absent = k in WITHHELD or (k - 1) in WITHHELD
        assert (math.isnan(req_a[k - 1])) is exp_absent and (exp_absent or req_a[k - 1] == 900)
