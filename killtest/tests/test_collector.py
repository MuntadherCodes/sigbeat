"""kt-collector on a fake /proc, /sys and cgroup tree (a Cassandra-like process with named threads)."""
import gzip
import json
import os

import kt_collector as kc

SS_SAMPLE = """0      0      10.110.0.5:7000     10.110.0.6:43210
\t cubic wscale:7,7 rto:204 rtt:0.512/0.245 ato:40 mss:1448 cwnd:10 bytes_sent:123456 bytes_acked:123457 bytes_received:654321 segs_out:1234 segs_in:2345 data_segs_out:1000 send 226.2Mbps retrans:0/2 minrtt:0.123
0      0      10.110.0.5:51234    10.110.0.7:7000
\t cubic rtt:0.700/0.300 bytes_acked:99 bytes_received:77 segs_out:50 segs_in:60 minrtt:0.2
"""


def _w(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)


def make_tree(tmp, pid=4242):
    P, S, CG = f"{tmp}/proc", f"{tmp}/sys", f"{tmp}/cg"
    _w(f"{P}/stat", "cpu  100 0 50 1000 5 0 3 7 0 0\ncpu0 50 0 25 500 2 0 1 3 0 0\nctxt 999\nprocs_running 3\nprocs_blocked 1\n")
    _w(f"{P}/loadavg", "0.50 0.40 0.30 1/200 4242\n")
    for r in ("cpu", "memory", "io"):
        _w(f"{P}/pressure/{r}", "some avg10=0.00 avg60=0.00 avg300=0.00 total=1111\nfull avg10=0.00 avg60=0.00 avg300=0.00 total=22\n")
    _w(f"{P}/vmstat", "pgfault 10\npgmajfault 3\npswpin 1\npswpout 0\nworkingset_refault_anon 4\nworkingset_refault_file 9\n")
    _w(f"{P}/meminfo", "MemTotal: 4000000 kB\nMemAvailable: 1500000 kB\nCached: 900000 kB\nSwapTotal: 2097148 kB\n")
    _w(f"{P}/diskstats", "  252       0 dm-0 100 0 800 50 200 0 1600 90 0 120 140 0 0 0 0 0 0\n"
                         "   7       0 loop0 100 0 800 40 200 0 1600 80 0 110 120 0 0 0 0 0 0\n"
                         " 253       0 vda 300 1 2400 60 400 2 3200 100 0 150 160 0 0 0 0 0 0\n")
    _w(f"{P}/net/dev", "Inter-|   Receive\n face |bytes\n  eth1: 1000 10 0 1 0 0 0 0 2000 20 0 2 0 0 0 0\n    lo: 5 5 0 0 0 0 0 0 5 5 0 0 0 0 0 0\n")
    _w(f"{P}/net/snmp", "Tcp: RtoAlgorithm ActiveOpens PassiveOpens CurrEstab InSegs OutSegs RetransSegs InErrs OutRsts\n"
                        "Tcp: 1 5 6 7 1000 2000 3 0 1\n")
    _w(f"{P}/net/netstat", "TcpExt: TCPTimeouts ListenDrops\nTcpExt: 4 0\n")
    _w(f"{P}/cpuinfo", "processor\t: 0\nmodel name\t: Fake CPU @ 2.0GHz\ncpu MHz\t\t: 1999.999\n")
    _w(f"{P}/self/mountinfo", "22 1 252:0 / /data rw - xfs /dev/dm-0 rw\n")
    stat = lambda comm, ut, st: f"{pid} ({comm}) S 1 1 1 0 -1 0 11 0 22 0 {ut} {st} 0 0 20 0 3 0 1 1 1\n"
    _w(f"{P}/{pid}/stat", stat("java", 500, 100))
    _w(f"{P}/{pid}/io", "rchar: 1\nwchar: 2\nsyscr: 3\nsyscw: 4\nread_bytes: 5\nwrite_bytes: 6\n")
    _w(f"{P}/{pid}/cgroup", "0::/system.slice/cassandra.service\n")
    _w(f"{P}/{pid}/cmdline", "java\0org.apache.cassandra.service.CassandraDaemon\0")
    threads = {101: ("ReadStage-1", 30, 5, 1000, 400), 102: ("MutationStage-2", 20, 5, 900, 300),
               103: ("CompactionExec", 40, 10, 2000, 100), 104: ("GC Thread#0", 7, 1, 50, 5),
               105: ("Native-Transpor", 10, 2, 300, 200), 106: ("jolokia-agent", 1, 0, 10, 1),
               107: ("java", 2, 1, 20, 2)}
    for tid, (comm, ut, st, run, wait) in threads.items():
        _w(f"{P}/{pid}/task/{tid}/comm", comm + "\n")
        _w(f"{P}/{pid}/task/{tid}/stat", f"{tid} ({comm}) S 1 1 1 0 -1 0 0 0 0 0 {ut} {st} 0 0 20 0 1 0 1 1 1\n")
        _w(f"{P}/{pid}/task/{tid}/schedstat", f"{run} {wait} 7\n")
    _w(f"{P}/self/stat", "1 (python3) S 1 1 1 0 -1 0 0 0 0 0 3 1 0 0 20 0 1 0 1 1 1\n")
    os.makedirs(f"{S}/block/dm-0/slaves/loop0", exist_ok=True)
    os.makedirs(f"{S}/block/vda", exist_ok=True)
    cg = f"{CG}/system.slice/cassandra.service"
    _w(f"{cg}/cpu.stat", "usage_usec 9000\nuser_usec 7000\nsystem_usec 2000\nnr_periods 0\nnr_throttled 0\nthrottled_usec 0\n")
    for r in ("cpu", "memory", "io"):
        _w(f"{cg}/{r}.pressure", "some avg10=0.00 avg60=0.00 avg300=0.00 total=333\nfull avg10=0.00 avg60=0.00 avg300=0.00 total=44\n")
    _w(f"{cg}/memory.current", "123456\n")
    _w(f"{cg}/memory.stat", "anon 100\nfile 200\npgmajfault 5\nworkingset_refault_file 6\n")
    return P, S, CG


def cfg_for(tmp, P, S, CG):
    cfg = dict(kc.DEFAULTS)
    cfg.update(proc_root=P, sys_root=S, cgroup_root=CG, out_dir=f"{tmp}/out", http=False, cassandra_unit="",
               data_dir="/data", jolokia_url="http://127.0.0.1:1/jolokia/", ss_bin="/bin/false",
               chronyc_bin="/bin/false", host="n01", arm="shared")
    return cfg


def test_parse_ss():
    socks = kc.Collector.parse_ss(SS_SAMPLE, 7000)
    assert len(socks) == 2
    a, b = socks
    assert a["peer"] == "10.110.0.6" and a["dir"] == "in" and a["rtt"] == 0.512 and a["retrans"] == 2
    assert a["segs_out"] == 1234 and a["bytes_acked"] == 123457
    assert b["peer"] == "10.110.0.7" and b["dir"] == "out" and b["rtt"] == 0.7 and "retrans" not in b


def test_classify():
    assert kc.classify_thread("ReadStage-12") == "request"
    assert kc.classify_thread("SharedPool-Work") == "request"
    assert kc.classify_thread("Native-Transpor") == "request"
    assert kc.classify_thread("CompactionExec") == "compaction"
    assert kc.classify_thread("G1 Conc#0") == "gc"
    assert kc.classify_thread("C2 CompilerThre") == "jit"
    assert kc.classify_thread("Jolokia-Agent") == "jolokia"
    assert kc.classify_thread("java") == "other"


def test_sample_fake_tree(tmp_path):
    P, S, CG = make_tree(str(tmp_path))
    cfg = cfg_for(str(tmp_path), P, S, CG)
    col = kc.Collector(cfg)
    col.devs = col.find_devices()
    assert col.devs["data"] == "dm-0" and col.devs["slaves"] == ["loop0"]
    rec = col.sample(1700000000)            # s % 10 == 0: boundary record
    assert rec["cpu"][7] == 7 and rec["run"] == 3
    assert rec["psi"]["cpu"] == [1111, 22]
    assert rec["vm"]["pgmajfault"] == 3 and rec["mem"]["MemAvailable"] == 1500000 * 1024
    assert set(rec["disk"]) == {"dm-0", "loop0", "vda"} and rec["disk"]["dm-0"][0] == 100
    assert rec["net"]["eth1"][1] == 10 and rec["net"]["eth1"][9] == 20
    assert rec["tcp"]["RetransSegs"] == 3 and rec["tcpx"]["TCPTimeouts"] == 4
    assert rec["pid"] == 4242 and rec["proc"]["ut"] == 500 and rec["proc"]["majflt"] == 22
    assert rec["cg"]["usage_usec"] == 9000 and rec["cg"]["cpu_psi"] == [333, 44] and rec["cg"]["ms"]["pgmajfault"] == 5
    thr = rec["thr"]
    assert thr["request"][:5] == [60, 12, 2200, 900, 21] and thr["request"][5] == 3
    assert thr["compaction"][3] == 100 and thr["jolokia"][5] == 1
    assert thr["all"][5] == 7 and thr["all"][3] == 1008
    assert rec["jmx"] == {}                 # Jolokia unreachable: empty, error counted
    assert col.errors["jolokia"] == 1
    rec2 = col.sample(1700000001)
    assert "thr" not in rec2 and "jmx" not in rec2


def test_write_rotate_and_recent(tmp_path):
    P, S, CG = make_tree(str(tmp_path))
    cfg = cfg_for(str(tmp_path), P, S, CG)
    col = kc.Collector(cfg)
    col.devs = col.find_devices()
    for s in range(1700000000, 1700000005):
        r = col.sample(s)
        r["t"] = float(s)
        col.write(r)
    assert len(col.recent_records(3)) == 3
    col.close()
    files = os.listdir(cfg["out_dir"])
    assert len(files) == 1 and files[0].endswith(".jsonl.gz")
    lines = [json.loads(l) for l in gzip.open(os.path.join(cfg["out_dir"], files[0]), "rt")]
    assert "hdr" in lines[0] and lines[0]["hdr"]["clk_tck"] > 0 and len(lines) == 6


def test_thread_sums_survive_thread_exit(tmp_path):
    """A pooled thread that exits keeps its CPU and run-queue wait in the class sums (no negative deltas)."""
    import shutil
    P, S, CG = make_tree(str(tmp_path))
    cfg = cfg_for(str(tmp_path), P, S, CG)
    col = kc.Collector(cfg)
    col.devs = col.find_devices()
    r1 = col.sample(1700000000)
    shutil.rmtree(f"{P}/4242/task/103")                      # the compaction thread exits
    with open(f"{P}/4242/task/101/schedstat", "w") as f:     # ReadStage keeps waiting
        f.write("1100 500 8\n")
    r2 = col.sample(1700000010)
    assert r2["thr"]["all"][3] == r1["thr"]["all"][3] + 100
    assert r2["thr"]["compaction"][3] == r1["thr"]["compaction"][3]
    assert r2["thr"]["request"][3] == r1["thr"]["request"][3] + 100


def test_ingest_link_uses_outbound_active_sockets():
    """Link RTT comes from outbound sockets (remote port 7000) that sent data; inbound handshake RTTs are ignored."""
    from ktlib.analysis.ingest import link_intervals
    ip = {"10.0.0.2": "n02"}
    def rec(s, out_segs, in_rtt):
        return {"s": s, "t": float(s), "ss": [
            {"peer": "10.0.0.2", "lport": 40000, "rport": 7000, "dir": "out", "rtt": 0.3, "retrans": 0,
             "segs_out": out_segs},
            {"peer": "10.0.0.2", "lport": 7000, "rport": 51000, "dir": "in", "rtt": in_rtt, "retrans": 0,
             "segs_out": 5}]}
    df = link_intervals([rec(0, 100, 9.0), rec(10, 200, 9.0), rec(20, 200, 9.0)], "n01", ip)
    assert list(df["rtt_ms"].round(3)[:1]) == [0.3]
    assert df["rtt_ms"].isna().iloc[1]                        # no data sent in the second interval
    assert list(df["d_segs"]) == [100, 0]
