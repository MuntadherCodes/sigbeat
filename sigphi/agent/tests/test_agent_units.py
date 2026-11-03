"""SPEC.md 7.1 "agent": the interval builder against ingest.py on the archive, parse_ss and the link table, the L34 codec
(vectors and the Java decoder), the hook protocol, absent-never-zero, the invalid interval, the deadline, the
lateness log and counters, rotation and gzip, the bind refusals, the nine signals."""
import base64
import glob
import gzip
import json
import math
import os
import shutil
import socket
import subprocess
import time
import urllib.request

import pytest

import fake_tree as ft
import kt_collector as kc
import sigphi_agent as sa
from conftest import CONFIRM, JAR

S0 = 1_700_000_000


class FakeClock:
    def __init__(self, now):
        self.now = float(now)

    def __call__(self):
        return self.now


@pytest.fixture
def clock(monkeypatch):
    c = FakeClock(S0)
    monkeypatch.setattr(time, "time", c)
    return c


class FakeHost:
    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.buf = b""

    def send(self, msg):
        self.sock.sendall((json.dumps(msg) + "\n").encode())

    def recv(self, timeout=3.0):
        self.sock.settimeout(timeout)
        while b"\n" not in self.buf:
            try:
                d = self.sock.recv(65536)
            except socket.timeout:
                return None
            if not d:
                return None
            self.buf += d
        line, self.buf = self.buf.split(b"\n", 1)
        return json.loads(line)

    def recv_kind(self, k, timeout=3.0):
        t_end = time.monotonic() + timeout
        while time.monotonic() < t_end:
            m = self.recv(timeout)
            if m is None:
                return None
            if m.get("k") == k:
                return m
        return None

    def close(self):
        self.sock.close()


def counters(k):
    return {"tbl_read_count": 1000 + 300 * k, "tbl_write_count": 2000 + 200 * k, "cr_read_count": 500 + 150 * k,
            "cr_write_count": 700 + 250 * k, "cp_bytes": 10 ** 6 * k, "cp_completed": k, "tp_read_completed": 300 * k,
            "tp_mutation_completed": 200 * k}


def new_agent(tmp, deadline_ms=300, **over):
    P, S, CG = ft.write_tree(str(tmp), 0)
    ft.set_ss(str(tmp), 0)
    cfg = ft.cfg_for(sa, str(tmp), P, S, CG)
    cfg.update(hook_port=0, hook_deadline_ms=deadline_ms)
    cfg.update(over)
    agent = sa.Agent(cfg)
    agent.devs = agent.find_devices()
    agent.hook.start()
    return agent


def boundary(agent, clock, tmp, k, host=None, work=True, tree_k=None, **tree_kw):
    ft.write_tree(str(tmp), k if tree_k is None else tree_k, **tree_kw)
    ft.set_ss(str(tmp), k)
    s = S0 + 10 * k
    clock.now = s + 0.002
    rec = agent.sample(s)
    agent.on_boundary(rec)
    if host is not None and work:
        host.send({"k": "work", "s": s, "t": s + 0.05, **counters(k)})
    return s


def decode_b64(b):
    return sa.decode_signature(base64.b64decode(b))


# ------------------------------------------------------------------ codec
def test_codec_vectors_and_round_trip():
    assert sa.u16h_encode(2345) == 2345
    assert sa.u16h_encode(184_000) == 35755 and abs(sa.u16h_decode(35755) - 183_977) < 1
    assert sa.u16h_encode(float("nan")) == 65535 and sa.u16h_encode(-1) == 65535
    assert sa.u16h_encode(32767.4) == 32767 and sa.u16h_encode(32768) == 32768
    assert sa.u16h_encode(1e13) == 65534, "clamped at the largest code"
    for c in list(range(0, 32768, 97)) + list(range(32768, 65535, 101)) + [65534]:
        assert sa.u16h_encode(sa.u16h_decode(c)) == c
    assert sa.dt_ms(10.003) == 10003 and sa.dt_ms(10.0005) == 10001 and sa.dt_ms(float("nan")) == -1 and sa.dt_ms(70) == -1
    sig = sa.encode_signature(sa.stamp_of(1761861600), 10003, [0, 1, 2, 14], [2345, 600, 280, 9, 171, 4, 300, 140, 2400, 20, 10, 3, 3, 184000])
    assert len(sig) == 34 and sig[2] == 0x27 and sig[3] == 0x13 and sig[0] >> 4 == 2      # 10,003 ms = 0x2713
    b = sa.b64(sig)
    assert len(b) == 48 and b.endswith("==")
    d = decode_b64(b)
    assert d["stamp"] == (1761861600 // 10) % 4096 and d["dt_ms"] == 10003 and d["ages"] == [0, 1, 2, 14]
    assert d["q"][0] == 2345 and d["codes"][13] == 35755
    # an absent resource (age 15) makes every field of the group absent, whatever the value
    d2 = decode_b64(sa.b64(sa.encode_signature(5, 10000, [0, 15, 0, 0], [1] * 14)))
    assert d2["codes"][5] == 65535 and math.isnan(d2["q"][5]) and d2["q"][6] == 1
    # absent, never zero: NaN encodes to the absent code, a true zero to code 0
    d3 = decode_b64(sa.b64(sa.encode_signature(5, 10000, [0, 0, 0, 0], [float("nan"), 0] + [1] * 12)))
    assert d3["codes"][0] == 65535 and d3["codes"][1] == 0


@pytest.mark.skipif(not os.path.exists(JAR) or shutil.which("java") is None, reason="sigphi-core jar or java not available")
def test_codec_matches_the_java_decoder():
    import random
    rng = random.Random(7)
    for trial in range(3):
        vals = [rng.choice([rng.randint(0, 32767), rng.randint(32768, 10 ** 6), rng.uniform(32768, 5e9), float("nan")]) for _ in range(14)]
        ages = [rng.randint(0, 14) for _ in range(4)]
        dt = rng.randint(5000, 15000)
        b = sa.b64(sa.encode_signature(sa.stamp_of(S0 + 10 * trial), dt, ages, vals))
        out = subprocess.run(["java", "-jar", JAR, "decode", b], capture_output=True, text=True, timeout=60).stdout
        head = out.splitlines()[0]
        assert f"stamp={sa.stamp_of(S0 + 10 * trial)} dt_ms={dt} ages={ages}" == head.strip().replace("ages=[", "ages=[").replace(", ", ", "), head
        codes = {}
        for line in out.splitlines()[1:]:
            p = line.split()
            codes[p[0]] = int(p[1].split("=")[1])
        mine = decode_b64(b)["codes"]
        for i, f in enumerate(sa.FIELDS):
            assert codes[f] == mine[i], f"{f}: java {codes[f]} python {mine[i]} for value {vals[i]}"


# ------------------------------------------------------------------ interval builder and links against ktlib on the archive
@pytest.mark.skipif(not os.path.isdir(os.path.join(CONFIRM, "raw", "d01")), reason="confirmatory archive not present")
def test_interval_builder_and_links_match_ingest_on_the_archive():
    import numpy as np
    from ktlib.analysis.ingest import link_intervals, load_node_records, records_to_intervals
    files = sorted(glob.glob(os.path.join(CONFIRM, "raw", "d01", "*.jsonl.gz")))
    picks = [files[100], files[101]]                                   # two consecutive hours of day 4 or 5
    hdr, recs = load_node_records(picks)
    assert len(recs) > 600
    df = records_to_intervals(recs, hdr, "d01", "eth1")
    rows = [sa.flatten(r, hdr.get("devices"), "eth1") for r in recs]
    rows.sort(key=lambda r: r["t"])
    last_by_s = {}
    for r in rows:
        last_by_s[r["s"]] = r
    rows = [r for r in rows if last_by_s[r["s"]] is r]
    assert len(rows) - 1 == len(df)
    clk = float(hdr.get("clk_tck", 100) or 100)
    checked = 0
    for i in range(len(rows) - 1):
        iv = sa.interval(rows[i], rows[i + 1], clk)
        ref = df.iloc[i]
        for c in df.columns:
            if c == "node":
                continue
            a = iv.get(c, float("nan"))
            b = ref[c]
            if c == "ok":
                assert bool(a) == bool(b), (i, c, a, b)
            elif isinstance(b, (float, np.floating, int, np.integer)):
                b = float(b)
                a = float(a) if a is not None else float("nan")
                assert (math.isnan(a) and math.isnan(b)) or a == b, (i, c, a, b)
            checked += 1
    assert checked > 100_000
    # link rows: ktlib's per (g, target) against the agent's per peer IP
    hosts = json.load(open(os.path.join(CONFIRM, "hosts.json")))
    ip_to_node = {ip: n for n, ip in hosts.items()}
    lk = link_intervals(recs, "d01", ip_to_node)
    own = {hosts["d01"]}
    snaps = [(r["s"], sa.ss_per_peer(r.get("ss"), 7000, own)) for r in recs if r.get("ss") is not None]
    mine = {}
    for (s0, a), (s1, b) in zip(snaps, snaps[1:]):
        for row in sa.link_rows(a, b):
            mine[(round(s0 / 10.0), ip_to_node.get(row["peer"]))] = row
    assert len(lk) == len([k for k in mine if k[1] is not None and k[1] != "d01"])
    for _, r in lk.iterrows():
        m = mine[(int(r["g"]), r["target"])]
        for c, k in (("rtt_ms", "rtt_ms"), ("d_retrans", "d_retrans"), ("d_segs", "d_segs")):
            b = float(r[c]); a = m[k]
            if math.isnan(b):
                assert a is None, (r["g"], r["target"], c, a)
            else:
                assert a is not None and abs(float(a) - b) <= 1e-9 * max(1.0, abs(b)), (r["g"], r["target"], c, a, b)


def test_parse_ss_and_link_rows_outbound_active_only():
    socks = kc.Collector.parse_ss(ft.ss_table(3), 7000)
    assert len(socks) == 4 and socks[2]["dir"] == "in" and socks[0]["dir"] == "out"
    per0 = sa.ss_per_peer(kc.Collector.parse_ss(ft.ss_table(2), 7000), 7000, {"10.0.0.1"})
    per1 = sa.ss_per_peer(kc.Collector.parse_ss(ft.ss_table(3), 7000), 7000, {"10.0.0.1"})
    rows = {r["peer"]: r for r in sa.link_rows(per0, per1)}
    assert rows["10.0.0.2"]["d_segs"] == 50 and rows["10.0.0.2"]["d_retrans"] == 2
    assert abs(rows["10.0.0.2"]["rtt_ms"] - 0.33) < 1e-9, "the idle outbound socket and the inbound one do not enter the RTT"
    assert rows["10.0.0.3"]["d_segs"] == 70 and rows["10.0.0.3"]["d_retrans"] == 1
    # a counter reset (new socket on the same ports) gives no common socket: None, not a negative delta
    per6 = sa.ss_per_peer(kc.Collector.parse_ss(ft.ss_table(6), 7000), 7000, {"10.0.0.1"})
    per7 = sa.ss_per_peer(kc.Collector.parse_ss(ft.ss_table(7), 7000), 7000, {"10.0.0.1"})
    r7 = {r["peer"]: r for r in sa.link_rows(per6, per7)}
    assert r7["10.0.0.3"]["d_segs"] is None and r7["10.0.0.3"]["rtt_ms"] is None and r7["10.0.0.2"]["d_segs"] == 50


# ------------------------------------------------------------------ the hook
def test_hook_protocol_signatures_links_absent_late_second_connection_reconnect(tmp_path, clock):
    agent = new_agent(tmp_path, deadline_ms=300)
    try:
        host = FakeHost(agent.hook.port)
        host.send({"k": "hello", "host": "cassandra", "pid": ft.PID, "version": "4.1.9", "keyspace": "keyspace1", "table": "standard1"})
        time.sleep(0.1)
        assert agent.hello and agent.hello["pid"] == ft.PID
        # boundary 0: nothing to difference against -> no signature, the record is written once the work arrives
        boundary(agent, clock, tmp_path, 0, host)
        time.sleep(0.2)
        assert agent.pending is None and agent.signatures == 0 and agent.records == 1
        # boundary 1: work on time -> sig and links
        boundary(agent, clock, tmp_path, 1, host)
        sig = host.recv_kind("sig")
        assert sig is not None and sig["s"] == S0 + 10 and sig["g"] == S0 // 10 and sig["valid"] and sig["dt_ms"] == 10000
        d = decode_b64(sig["b64"])
        exp = ft.expected_quantities(1, counters(0), counters(1), clk=agent.clk_tck)
        for i, f in enumerate(sa.FIELDS):
            assert d["q"][i] == exp[f], (f, d["q"][i], exp[f])
            assert sig["fields"][f] == exp[f]
        assert exp["req"] == 900 and d["codes"][0] == 900
        assert d["ages"] == [0, 0, 0, 0]
        assert sig["hook"]["absent"] is False and 0 <= sig["hook"]["late_ms"] < 100
        links = host.recv_kind("links")
        assert links is not None and links["s"] == S0 + 10
        rows = {r["peer"]: r for r in links["links"]}
        assert rows["10.0.0.2"]["d_segs"] == 50 and rows["10.0.0.2"]["d_retrans"] == 2 and "10.0.0.3" not in rows
        # boundary 2: no work -> after the deadline the signature goes out with req ABSENT (not zero), the rest present
        t_real = time.monotonic()
        boundary(agent, clock, tmp_path, 2, host, work=False)
        sig2 = host.recv_kind("sig")
        waited = time.monotonic() - t_real
        assert sig2 is not None and sig2["req_absent"] is True and sig2["fields"]["req"] is None and sig2["valid"] is True
        d2 = decode_b64(sig2["b64"])
        assert d2["codes"][0] == 65535 and d2["q"][1] == exp["cpu_cs"] and d2["q"][13] == exp["tcp_outsegs"]
        assert 0.25 <= waited <= 2.0, f"assembled at the 300-ms deadline, not before or long after: {waited:.2f} s"
        assert sig2["hook"]["absent"] is True and sig2["hook"]["deadline_ms"] == 300
        assert agent.hook_absent == 1 and agent.hook_late == 0
        links2 = host.recv_kind("links")
        assert "10.0.0.3" in {r["peer"] for r in links2["links"]}
        # the late report for boundary 2: counted, never applied
        host.send({"k": "work", "s": S0 + 20, "t": S0 + 20.4, **counters(2)})
        time.sleep(0.2)
        assert agent.hook_late == 1 and agent.hook_absent == 0, "a late report: counted late, no longer absent"
        host.send({"k": "work", "s": S0 + 20, "t": S0 + 20.5, **counters(2)})       # a repeated late report counts once
        time.sleep(0.2)
        assert agent.hook_late == 1
        # boundary 3: the previous boundary lacked the counters, so req is absent again (as ktlib differences it); present after
        boundary(agent, clock, tmp_path, 3, host)
        sig3 = host.recv_kind("sig")
        assert sig3["req_absent"] is True and decode_b64(sig3["b64"])["codes"][0] == 65535
        host.recv_kind("links")
        boundary(agent, clock, tmp_path, 4, host)
        sig4 = host.recv_kind("sig")
        assert sig4["req_absent"] is False and sig4["fields"]["req"] == 900
        host.recv_kind("links")
        # a second connection is refused while the first is up
        other = FakeHost(agent.hook.port)
        err = other.recv(2.0)
        assert err == {"k": "error", "reason": "busy"}
        assert other.sock.recv(10) == b""
        other.close()
        assert agent.hook.refused == 1
        # a status request is answered; an adapter status is kept for /status
        host.send({"k": "status"})
        st = host.recv_kind("status")
        assert st is not None and st["hook"]["connected"] is True and st["signatures"] == 4
        host.send({"k": "status", "status": {"node": "n01", "targets": 5}})
        time.sleep(0.1)
        assert agent.adapter_status == {"node": "n01", "targets": 5}
        # reconnect: the host drops and comes back; the next boundary's signature reaches the new connection
        host.close()
        for _ in range(40):
            if not agent.hook.connected():
                break
            time.sleep(0.05)
        assert not agent.hook.connected()
        host2 = FakeHost(agent.hook.port)
        host2.send({"k": "hello", "host": "cassandra", "pid": ft.PID})
        time.sleep(0.1)
        boundary(agent, clock, tmp_path, 5, host2)
        sig5 = host2.recv_kind("sig")
        assert sig5 is not None and sig5["s"] == S0 + 50 and sig5["fields"]["req"] == 900
        assert agent.hook_connects == 2
        host2.close()
        # work arriving before the boundary is sampled (the host's clock leads) is kept for it
        host3 = FakeHost(agent.hook.port)
        host3.send({"k": "work", "s": S0 + 60, "t": S0 + 60.01, **counters(6)})
        time.sleep(0.1)
        boundary(agent, clock, tmp_path, 6, host3, work=False)
        sig6 = host3.recv_kind("sig")
        assert sig6 is not None and sig6["fields"]["req"] == 900 and sig6["hook"]["absent"] is False
        host3.close()
    finally:
        agent.close()
        agent.hook.close()
    # the raw files: rotation and gzip, the header, the hook outcome on every boundary record
    files = os.listdir(agent.cfg["out_dir"])
    assert len(files) == 1 and files[0].endswith(".jsonl.gz")
    lines = [json.loads(l) for l in gzip.open(os.path.join(agent.cfg["out_dir"], files[0]), "rt")]
    assert lines[0]["hdr"]["version"] == sa.VERSION and lines[0]["hdr"]["collector"] == kc.VERSION and lines[0]["hdr"]["clk_tck"] == agent.clk_tck
    recs = [l for l in lines if "s" in l]
    assert [r["s"] for r in recs] == [S0 + 10 * k for k in range(7)]
    assert all("thr" in r and "jmx" in r and "hook" in r for r in recs)
    assert recs[2]["jmx"] == {} and recs[2]["hook"]["absent"] is True and recs[1]["jmx"]["tbl_read_count"] == 1300
    assert recs[1]["hook"]["absent"] is False and recs[1]["hook"]["late_ms"] is not None


def test_absent_never_zero_resource_absent_invalid_interval_and_health(tmp_path, clock):
    agent = new_agent(tmp_path, deadline_ms=200)
    try:
        host = FakeHost(agent.hook.port)
        host.send({"k": "hello", "pid": ft.PID})
        time.sleep(0.1)
        boundary(agent, clock, tmp_path, 0, host)
        time.sleep(0.1)
        # a counter reset (RetransSegs falls): that field alone is absent, its neighbours present
        boundary(agent, clock, tmp_path, 1, host, retrans_reset=True)
        d = decode_b64(host.recv_kind("sig")["b64"])
        assert d["codes"][12] == 65535 and math.isnan(d["q"][12]) and d["q"][13] == ft.TCP_D["OutSegs"] and d["ages"][3] == 0
        host.recv_kind("links")
        # a true zero delta is sent as zero: the same tree twice (and the same counters from the host)
        boundary(agent, clock, tmp_path, 2, host, work=False, tree_k=1, retrans_reset=True)
        host.send({"k": "work", "s": S0 + 20, "t": S0 + 20.05, **counters(1)})
        sig = host.recv_kind("sig")
        d = decode_b64(sig["b64"])
        assert sig["valid"] and all(c == 0 for c in d["codes"][:14]) and sig["fields"]["req"] == 0 and sig["fields"]["tcp_retrans"] == 0
        host.recv_kind("links")
        # /proc/net/snmp unreadable: the net resource is absent (age 15) and all its fields carry the absent code
        boundary(agent, clock, tmp_path, 3, host, drop_snmp=True)
        d = decode_b64(host.recv_kind("sig")["b64"])
        assert d["ages"][3] == 15 and all(c == 65535 for c in d["codes"][9:14]) and d["codes"][1] != 65535
        host.recv_kind("links")
        # the host PID changes between two boundaries: the interval is invalid, every field absent, dt as measured
        shutil.rmtree(os.path.join(agent.P, str(ft.PID)))
        host.send({"k": "hello", "pid": 4343})
        time.sleep(0.1)
        boundary(agent, clock, tmp_path, 4, host, pid=4343)
        sig = host.recv_kind("sig")
        d = decode_b64(sig["b64"])
        assert agent.pid == 4343 and sig["valid"] is False and sig["dt_ms"] == 10000
        assert all(c == 65535 for c in d["codes"]) and all(v is None for v in sig["fields"].values())
        assert agent.invalid_intervals == 1
        host.recv_kind("links")
        # health and status
        h = agent.health()
        assert h["ok"] is True and h["pid"] == 4343 and h["hook_absent"] == 0 and h["hook_late"] == 0 and h["writers"]["raw"]["dropped"] == 0
        host.close()
    finally:
        agent.close()
        agent.hook.close()


def test_bind_refusals_and_http_endpoints(tmp_path, clock):
    P, S, CG = ft.write_tree(str(tmp_path), 0)
    cfg = ft.cfg_for(sa, str(tmp_path), P, S, CG)
    cfg.update(hook_port=0, hook_bind="0.0.0.0")
    with pytest.raises(ValueError):
        sa.Agent(cfg)
    cfg["hook_bind"] = "10.0.0.1"
    with pytest.raises(ValueError):
        sa.Agent(cfg)
    cfg["hook_bind"] = "127.0.0.1"
    agent = sa.Agent(cfg)
    agent.devs = agent.find_devices()
    try:
        for bad in ("0.0.0.0", "::", ""):
            with pytest.raises(ValueError):
                sa.serve_http(agent, bad, 0)
        srv = sa.serve_http(agent, "127.0.0.1", 0)
        port = srv.server_address[1]
        ft.set_ss(str(tmp_path), 0)
        clock.now = S0 + 0.002
        rec = agent.sample(S0)
        agent.signals.update(rec, agent.devs["data"], rec["t"])
        ft.write_tree(str(tmp_path), 1)
        clock.now = S0 + 10.002
        rec = agent.sample(S0 + 10)
        agent.signals.update(rec, agent.devs["data"], rec["t"])
        m = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/metrics", timeout=5))
        assert set(sa.SIGNALS) <= set(m) and len(sa.SIGNALS) == 9
        assert abs(m["cpu_steal"] - 100.0 * ft.CPU_D[7] / sum(ft.CPU_D)) < 1e-9
        assert abs(m["net_rtx"] - ft.TCP_D["RetransSegs"] / 10.0) < 1e-9 and abs(m["net_drop"] - (ft.NET_D[3] + ft.NET_D[11]) / 10.0) < 1e-9
        assert abs(m["mem_swap"] - ft.VM_D["pswpin"] * 4.0 / 10.0) < 1e-9
        assert abs(m["disk_lat"] - ft.DM_D[10] / (ft.DM_D[0] + ft.DM_D[4])) < 1e-9 and m["disk_qd"] == 0.0
        assert abs(m["cpu_psi"] - 0.10) < 1e-9 and m["cpu_rq"] == 2.0 / (os.cpu_count() or 1)
        h = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5))
        assert "ok" in h and h["hook_late"] == 0 and h["writers"]["raw"]["dropped"] == 0
        st = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/status", timeout=5))
        assert st["agent"]["version"] == sa.VERSION and st["adapter"] is None
        srv.shutdown()
    finally:
        agent.close()
        agent.hook.close()
    assert sa.resolve_bind({"bind": "10.1.2.3", "iface": "eth1"}) == "10.1.2.3"


def test_jolokia_replaced_by_the_hook_and_pid_from_hello(tmp_path):
    P, S, CG = ft.write_tree(str(tmp_path), 0)
    cfg = ft.cfg_for(sa, str(tmp_path), P, S, CG)
    cfg.update(hook_port=0)
    agent = sa.Agent(cfg)
    try:
        assert agent.jolokia() == {} and agent.errors["jolokia"] == 0, "no Jolokia read, no error: the hook carries the counters"
        assert agent.find_pid() == ft.PID, "the collector's cmdline scan"
        ft.write_tree(str(tmp_path), 0, pid=5555)
        agent.hello = {"k": "hello", "pid": 5555}
        assert agent.find_pid() == 5555, "the hello PID takes precedence"
        agent.hello = {"k": "hello", "pid": 9999}
        assert agent.find_pid() == ft.PID, "a hello PID that does not exist falls back to the collector's rule"
    finally:
        agent.hook.close()


def test_health_reports_the_raw_writers_real_dropped_count(tmp_path, clock):
    """Review finding 7: a raw line that cannot be written is counted and /health shows the count, not a constant 0."""
    agent = new_agent(tmp_path, deadline_ms=200)
    try:
        host = FakeHost(agent.hook.port)
        host.send({"k": "hello", "pid": ft.PID})
        time.sleep(0.1)
        boundary(agent, clock, tmp_path, 0, host)
        host.recv_kind("sig")
        assert agent.health()["writers"]["raw"]["dropped"] == 0
        # the raw file's handle is closed underneath the agent (the stand-in for a full disk): the next line is lost and counted
        agent.fh.close()
        clock.now = S0 + 1.0
        agent.write(agent.sample(S0 + 1))
        assert agent.raw_dropped == 1 and agent.errors["raw_write"] == 1
        h = agent.health()
        assert h["writers"]["raw"]["dropped"] == 1, h
        # the writer reopens and the next line is written
        clock.now = S0 + 2.0
        agent.write(agent.sample(S0 + 2))
        assert agent.raw_dropped == 1 and agent.fh is not None
        host.close()
    finally:
        agent.close()
        agent.hook.close()
