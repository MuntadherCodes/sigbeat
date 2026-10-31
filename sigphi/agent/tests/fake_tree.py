"""A synthetic /proc, /sys and cgroup tree for a Cassandra-like process (the kill test's collector test tree), with a
script that advances every cumulative counter by known deltas per boundary, and an `ss` stub whose socket table
changes per boundary (SPEC.md 7.3)."""
import os
import stat

PID = 4242
# per-boundary deltas of the cumulative counters (k = boundary index); every one is a known integer
CPU_D = [120, 0, 40, 800, 4, 0, 2, 9]                 # user nice sys idle iowait irq softirq steal (jiffies)
VM_D = {"pgfault": 50, "pgmajfault": 3, "pswpin": 1, "pswpout": 0, "workingset_refault_anon": 4, "workingset_refault_file": 9}
DM_D = [100, 0, 800, 50, 200, 0, 1600, 90, 0, 120, 140]        # dm-0: reads rmerged rsect rms writes wmerged wsect wms inflight ioms wtime
LOOP_D = [100, 0, 800, 40, 200, 0, 1600, 80, 0, 110, 120]
NET_D = [1000, 10, 0, 1, 0, 0, 0, 0, 2000, 20, 0, 2, 0, 0, 0, 0]   # eth1: rx_bytes rx_pkts rx_errs rx_drop ... tx_bytes tx_pkts tx_errs tx_drop
TCP_D = {"ActiveOpens": 5, "PassiveOpens": 6, "CurrEstab": 0, "InSegs": 1000, "OutSegs": 2000, "RetransSegs": 3, "InErrs": 0, "OutRsts": 1}
PROC_D = (500, 100, 22)                               # ut, st, majflt
THREADS = {101: ("ReadStage-1", 30, 5, 1000, 400), 102: ("MutationStage-2", 20, 5, 900, 300),
           103: ("CompactionExec", 40, 10, 2000, 100), 104: ("GC Thread#0", 7, 1, 50, 5),
           105: ("Native-Transpor", 10, 2, 300, 200), 106: ("jolokia-agent", 1, 0, 10, 1), 107: ("java", 2, 1, 20, 2)}
THREAD_D = (3, 1, 100, 40)                            # ut, st, run_ns, wait_ns per thread per boundary


def _w(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)


def write_tree(tmp, k, pid=PID, drop_snmp=False, retrans_reset=False):
    """Write the tree at boundary k (counters = base + k × delta)."""
    P, S, CG = f"{tmp}/proc", f"{tmp}/sys", f"{tmp}/cg"
    base = [100, 0, 50, 1000, 5, 0, 3, 7]
    cpu = [b + k * d for b, d in zip(base, CPU_D)]
    _w(f"{P}/stat", "cpu  " + " ".join(str(x) for x in cpu) + " 0 0\ncpu0 " + " ".join(str(x // 2) for x in cpu) + " 0 0\nctxt 999\nprocs_running 3\nprocs_blocked 1\n")
    _w(f"{P}/loadavg", "0.50 0.40 0.30 3/200 4242\n")
    for r in ("cpu", "memory", "io"):
        _w(f"{P}/pressure/{r}", f"some avg10=0.{k % 10}0 avg60=0.00 avg300=0.00 total={1111 + 7 * k}\nfull avg10=0.00 avg60=0.00 avg300=0.00 total={22 + k}\n")
    vm_base = {"pgfault": 10, "pgmajfault": 3, "pswpin": 1, "pswpout": 0, "workingset_refault_anon": 4, "workingset_refault_file": 9}
    _w(f"{P}/vmstat", "".join(f"{key} {vm_base[key] + k * VM_D[key]}\n" for key in vm_base))
    _w(f"{P}/meminfo", "MemTotal: 4000000 kB\nMemFree: 500000 kB\nMemAvailable: 1500000 kB\nCached: 900000 kB\nSwapTotal: 2097148 kB\n")
    dm = [100, 0, 800, 50, 200, 0, 1600, 90, 0, 120, 140]
    lo = [100, 0, 800, 40, 200, 0, 1600, 80, 0, 110, 120]
    dmk = [b + k * d for b, d in zip(dm, DM_D)]
    lok = [b + k * d for b, d in zip(lo, LOOP_D)]
    dmk[8], lok[8] = 2 if k % 3 == 0 else 0, 0            # in flight is a gauge
    pad = " 0 0 0 0 0 0"
    _w(f"{P}/diskstats", f"  252       0 dm-0 {' '.join(map(str, dmk))}{pad}\n   7       0 loop0 {' '.join(map(str, lok))}{pad}\n 253       0 vda 300 1 2400 60 400 2 3200 100 0 150 160 0 0 0 0 0 0\n")
    net_base = [1000, 10, 0, 1, 0, 0, 0, 0, 2000, 20, 0, 2, 0, 0, 0, 0]
    netk = [b + k * d for b, d in zip(net_base, NET_D)]
    _w(f"{P}/net/dev", "Inter-|   Receive\n face |bytes\n  eth1: " + " ".join(map(str, netk)) + "\n    lo: 5 5 0 0 0 0 0 0 5 5 0 0 0 0 0 0\n")
    if not drop_snmp:
        tcp_base = {"ActiveOpens": 5, "PassiveOpens": 6, "CurrEstab": 7, "InSegs": 1000, "OutSegs": 2000, "RetransSegs": 3, "InErrs": 0, "OutRsts": 1}
        tcpk = {key: tcp_base[key] + k * TCP_D[key] for key in tcp_base}
        if retrans_reset:
            tcpk["RetransSegs"] = 0
        _w(f"{P}/net/snmp", "Tcp: RtoAlgorithm " + " ".join(tcpk) + "\nTcp: 1 " + " ".join(str(v) for v in tcpk.values()) + "\n")
    else:
        try:
            os.remove(f"{P}/net/snmp")
        except FileNotFoundError:
            pass
    _w(f"{P}/net/netstat", f"TcpExt: TCPTimeouts ListenDrops\nTcpExt: {4 + k} 0\n")
    _w(f"{P}/cpuinfo", "processor\t: 0\nmodel name\t: Fake CPU @ 2.0GHz\ncpu MHz\t\t: 1999.999\n")
    _w(f"{P}/self/mountinfo", "22 1 252:0 / /data rw - xfs /dev/dm-0 rw\n")
    ut, st, mf = 500 + k * PROC_D[0], 100 + k * PROC_D[1], 22 + k * PROC_D[2]
    _w(f"{P}/{pid}/stat", f"{pid} (java) S 1 1 1 0 -1 0 11 0 {mf} 0 {ut} {st} 0 0 20 0 3 0 1 1 1\n")
    _w(f"{P}/{pid}/io", "rchar: 1\nwchar: 2\nsyscr: 3\nsyscw: 4\nread_bytes: 5\nwrite_bytes: 6\n")
    _w(f"{P}/{pid}/cgroup", "0::/system.slice/cassandra.service\n")
    _w(f"{P}/{pid}/cmdline", "java\0org.apache.cassandra.service.CassandraDaemon\0")
    for tid, (comm, tut, tst, run, wait) in THREADS.items():
        _w(f"{P}/{pid}/task/{tid}/comm", comm + "\n")
        _w(f"{P}/{pid}/task/{tid}/stat", f"{tid} ({comm}) S 1 1 1 0 -1 0 0 0 0 0 {tut + k * THREAD_D[0]} {tst + k * THREAD_D[1]} 0 0 20 0 1 0 1 1 1\n")
        _w(f"{P}/{pid}/task/{tid}/schedstat", f"{run + k * THREAD_D[2]} {wait + k * THREAD_D[3]} {7 + k}\n")
    _w(f"{P}/self/stat", f"1 (python3) S 1 1 1 0 -1 0 0 0 0 0 {3 + k} {1 + k} 0 0 20 0 1 0 1 1 1\n")
    os.makedirs(f"{S}/block/dm-0/slaves/loop0", exist_ok=True)
    os.makedirs(f"{S}/block/vda", exist_ok=True)
    cg = f"{CG}/system.slice/cassandra.service"
    _w(f"{cg}/cpu.stat", f"usage_usec {9000 + 100 * k}\nuser_usec 7000\nsystem_usec 2000\nnr_periods 0\nnr_throttled 0\nthrottled_usec {5 * k}\n")
    for r in ("cpu", "memory", "io"):
        _w(f"{cg}/{r}.pressure", f"some avg10=0.00 avg60=0.00 avg300=0.00 total={333 + k}\nfull avg10=0.00 avg60=0.00 avg300=0.00 total=44\n")
    _w(f"{cg}/memory.current", "123456\n")
    _w(f"{cg}/memory.stat", f"anon 100\nfile 200\npgmajfault {5 + k}\nworkingset_refault_file {6 + k}\n")
    return P, S, CG


def ss_table(k, own_ip="10.0.0.1"):
    """The monitor's internode sockets at boundary k: two outbound to 10.0.0.2 (one active), one inbound from
    10.0.0.2 (stale handshake RTT), one outbound to 10.0.0.3 that appears from k = 2 and resets at k = 7."""
    rows = [
        (f"{own_ip}:40000", "10.0.0.2:7000", 0.3 + 0.01 * k, 2 * k, 100 + 50 * k),     # active outbound: 50 segs per boundary, 2 retrans
        (f"{own_ip}:40001", "10.0.0.2:7000", 0.9, 0, 300),                             # idle outbound: no data sent
        (f"{own_ip}:7000", "10.0.0.2:51000", 9.0, 0, 5 + k),                           # inbound: ignored for the link
    ]
    if k >= 2:
        segs = 1000 + 70 * k if k < 7 else 10 + 70 * (k - 7)                           # counter reset at k = 7 (new socket on the same ports)
        rows.append((f"{own_ip}:40002", "10.0.0.3:7000", 0.5, k if k < 7 else 0, segs))
    out = []
    for la, ra, rtt, retrans, segs in rows:
        out.append(f"0      0      {la}     {ra}\n\t cubic wscale:7,7 rto:204 rtt:{rtt:.3f}/0.1 ato:40 mss:1448 cwnd:10 bytes_sent:1 bytes_acked:1 "
                   f"segs_out:{segs} segs_in:{segs} data_segs_out:{segs} send 1Mbps retrans:0/{retrans} minrtt:0.1\n")
    return "".join(out)


def make_ss_stub(tmp):
    """An `ss` replacement: prints the table in $SIGPHI_SS_TABLE regardless of its arguments."""
    p = f"{tmp}/ss"
    _w(p, "#!/bin/sh\ncat \"$SIGPHI_SS_TABLE\"\n")
    os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
    return p


def set_ss(tmp, k):
    p = f"{tmp}/ss_table.txt"
    _w(p, ss_table(k))
    os.environ["SIGPHI_SS_TABLE"] = p
    return p


def cfg_for(mod, tmp, P, S, CG, host="n01"):
    cfg = dict(mod.DEFAULTS)
    cfg.update(proc_root=P, sys_root=S, cgroup_root=CG, out_dir=f"{tmp}/out-{mod.__name__}", http=False, cassandra_unit="",
               data_dir="/data", jolokia_url="", ss_bin=make_ss_stub(tmp), chronyc_bin="/bin/false", host=host, arm="dedicated",
               iface="eth1")
    return cfg


def expected_quantities(k, work_prev, work_cur, clk=100):
    """The fourteen quantities of the interval ending at boundary k from the tree's deltas and the host's counters."""
    req = None
    if work_prev is not None and work_cur is not None:
        req = sum(work_cur[x] - work_prev[x] for x in ("tbl_read_count", "tbl_write_count", "cr_read_count", "cr_write_count"))
    nthr = len(THREADS)
    return {
        "req": req,
        "cpu_cs": round((PROC_D[0] + PROC_D[1]) * 100 / clk),
        "rq_wait_us": round(nthr * THREAD_D[3] / 1000),
        "steal_cs": round(CPU_D[7] * 100 / clk),
        "busy_cs": round((CPU_D[0] + CPU_D[1] + CPU_D[2] + CPU_D[7]) * 100 / clk),
        "majflt_swapin": VM_D["pgmajfault"] + VM_D["pswpin"],
        "dm_ios": DM_D[0] + DM_D[4], "dm_ms": DM_D[3] + DM_D[7], "dm_sect": DM_D[2] + DM_D[6],
        "tx_pkts": NET_D[9], "rx_pkts": NET_D[1], "net_errs_drops": NET_D[2] + NET_D[10] + NET_D[3] + NET_D[11],
        "tcp_retrans": TCP_D["RetransSegs"], "tcp_outsegs": TCP_D["OutSegs"],
    }
