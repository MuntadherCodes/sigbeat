#!/usr/bin/env python3
"""kt-collector: raw-counter logger for the SIG-φ kill test (runs on every Cassandra node).

Standard library only (Python 3.8+). Samples cumulative counters and writes them unprocessed; every field of
the plan is computed offline from these records, so any definition can be recomputed later.

  every second      : /proc/stat, loadavg, PSI, vmstat, meminfo, diskstats, net/dev, snmp, netstat,
                      Cassandra process stat/io, the Cassandra cgroup (cpu.stat, pressure, memory.stat),
                      the collector's own CPU time
  every 10 s (s%10) : per-thread CPU and run-queue wait grouped by thread class, one Jolokia bulk read,
                      ss -ti of internode connections (port 7000)
  every 60 s        : CPU model and MHz, kernel, chrony offset, largest SSTable, and the usage of the data file
                      system and of the root disk under it (with the loop file's size and allocation)

Output: <out_dir>/<host>-<UTC start>.jsonl.gz.part, renamed to .jsonl.gz when rotated (hourly) or on exit.
HTTP (VPC only): GET /status, GET /recent?seconds=N (records kept in memory, up to recent_buffer_s).
"""
from __future__ import annotations

import argparse
import collections
import gzip
import json
import math
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

VERSION = "kt-collector 1.0"

DEFAULTS = {
    "host": socket.gethostname().split(".")[0],
    "arm": "",
    "out_dir": "/var/lib/sigphi-kt/raw",
    "port": 9115,
    "bind": "0.0.0.0",
    "iface": "eth1",
    "data_dir": "/var/lib/cassandra/data",
    "data_dm": "auto",
    "cassandra_unit": "cassandra.service",
    "jolokia_url": "http://127.0.0.1:8778/jolokia/",
    "keyspace": "keyspace1",
    "table": "standard1",
    "internode_port": 7000,
    "thread_every_s": 10,
    "jolokia_every_s": 10,
    "ss_every_s": 10,
    "platform_every_s": 60,
    "disk_every_s": 60,
    "rotate_minutes": 60,
    "recent_buffer_s": 1800,
    "proc_root": "/proc",
    "sys_root": "/sys",
    "cgroup_root": "/sys/fs/cgroup",
    "ss_bin": "ss",
    "chronyc_bin": "chronyc",
    "http": True,
}

VM_KEYS = ["pgfault", "pgmajfault", "pswpin", "pswpout", "workingset_refault_anon", "workingset_refault_file",
           "workingset_refault", "workingset_activate_anon", "workingset_activate_file", "pgscan_kswapd",
           "pgscan_direct", "pgsteal_kswapd", "pgsteal_direct", "oom_kill"]
MEM_KEYS = ["MemTotal", "MemFree", "MemAvailable", "Buffers", "Cached", "SwapTotal", "SwapFree", "Dirty",
            "Writeback", "AnonPages", "Mlocked", "Shmem"]
TCP_KEYS = ["ActiveOpens", "PassiveOpens", "CurrEstab", "InSegs", "OutSegs", "RetransSegs", "InErrs", "OutRsts"]
TCPX_KEYS = ["TCPTimeouts", "TCPLostRetransmit", "TCPSynRetrans", "ListenDrops", "ListenOverflows",
             "TCPBacklogDrop", "TCPLossProbes", "TCPFastRetrans", "TCPSlowStartRetrans"]
CG_STAT_KEYS = ["pgmajfault", "pgfault", "workingset_refault_anon", "workingset_refault_file", "workingset_refault",
                "file", "anon", "file_mapped", "shmem"]

THREAD_CLASSES = [
    ("request", re.compile(r"^(ReadStage|MutationStage|Native-Transpor|RequestRespons|SharedPool-Work|"
                           r"CounterMutatio|ViewMutationSt|ReadRepairStag)")),
    ("netio", re.compile(r"^(nioEventLoopGr|epollEventLoop)")),
    ("messaging", re.compile(r"^(Messaging-|MessagingServic)")),
    ("compaction", re.compile(r"^(CompactionExec|ValidationExec|ViewBuildExecu|SecondaryIndexM)")),
    ("flush", re.compile(r"^(MemtableFlushWr|MemtablePostFlu|MemtableReclaim|PerDiskMemtable)")),
    ("repair", re.compile(r"^(AntiEntropySta|Repair|Stream|InternalRespons)")),
    ("gc", re.compile(r"^(GC Thread|G1 |CMS |Gang worker|VM Thread|ParGC)")),
    ("jit", re.compile(r"^(C1 CompilerThr|C2 CompilerThr|Sweeper)")),
    ("jolokia", re.compile(r"(?i)jolokia")),
]


def classify_thread(comm: str) -> str:
    for name, rx in THREAD_CLASSES:
        if rx.search(comm):
            return name
    return "other"


def jolokia_requests(keyspace: str, table: str) -> list[tuple[str, dict]]:
    M = "org.apache.cassandra.metrics"
    T = f"{M}:type=Table,keyspace={keyspace},scope={table}"
    items = [
        ("tbl_read_count", f"{T},name=ReadLatency", "Count"),
        ("tbl_write_count", f"{T},name=WriteLatency", "Count"),
        ("tbl_read_total_us", f"{T},name=ReadTotalLatency", "Count"),
        ("tbl_write_total_us", f"{T},name=WriteTotalLatency", "Count"),
        ("tbl_live_sstables", f"{T},name=LiveSSTableCount", "Value"),
        ("tbl_pending_compactions", f"{T},name=PendingCompactions", "Value"),
        ("tbl_memtable_live_bytes", f"{T},name=MemtableLiveDataSize", "Value"),
        ("tbl_live_disk_bytes", f"{T},name=LiveDiskSpaceUsed", "Count"),
        ("cr_read_count", f"{M}:type=ClientRequest,scope=Read,name=Latency", "Count"),
        ("cr_write_count", f"{M}:type=ClientRequest,scope=Write,name=Latency", "Count"),
        ("cr_read_total_us", f"{M}:type=ClientRequest,scope=Read,name=TotalLatency", "Count"),
        ("cr_write_total_us", f"{M}:type=ClientRequest,scope=Write,name=TotalLatency", "Count"),
        ("cr_read_timeouts", f"{M}:type=ClientRequest,scope=Read,name=Timeouts", "Count"),
        ("cr_write_timeouts", f"{M}:type=ClientRequest,scope=Write,name=Timeouts", "Count"),
        ("tp_read_completed", f"{M}:type=ThreadPools,path=request,scope=ReadStage,name=CompletedTasks", "Value"),
        ("tp_mutation_completed", f"{M}:type=ThreadPools,path=request,scope=MutationStage,name=CompletedTasks", "Value"),
        ("tp_ntr_completed", f"{M}:type=ThreadPools,path=transport,scope=Native-Transport-Requests,name=CompletedTasks", "Value"),
        ("tp_read_pending", f"{M}:type=ThreadPools,path=request,scope=ReadStage,name=PendingTasks", "Value"),
        ("tp_mutation_pending", f"{M}:type=ThreadPools,path=request,scope=MutationStage,name=PendingTasks", "Value"),
        ("cp_bytes", f"{M}:type=Compaction,name=BytesCompacted", "Count"),
        ("cp_pending", f"{M}:type=Compaction,name=PendingTasks", "Value"),
        ("cp_completed", f"{M}:type=Compaction,name=CompletedTasks", "Value"),
        ("drop_mutation", f"{M}:type=DroppedMessage,scope=MUTATION,name=Dropped", "Count"),
        ("drop_read", f"{M}:type=DroppedMessage,scope=READ,name=Dropped", "Count"),
        ("hints_ok", f"{M}:type=HintsService,name=HintsSucceeded", "Count"),
        ("kc_hits", f"{M}:type=Cache,scope=KeyCache,name=Hits", "Count"),
        ("kc_requests", f"{M}:type=Cache,scope=KeyCache,name=Requests", "Count"),
        ("storage_load", f"{M}:type=Storage,name=Load", "Count"),
    ]
    reqs = [(k, {"type": "read", "mbean": mb, "attribute": at}) for k, mb, at in items]
    reqs.append(("heap_used", {"type": "read", "mbean": "java.lang:type=Memory", "attribute": "HeapMemoryUsage",
                               "path": "used"}))
    reqs.append(("gc*", {"type": "read", "mbean": "java.lang:type=GarbageCollector,name=*",
                         "attribute": ["CollectionCount", "CollectionTime"]}))
    return reqs


def _num(x):
    try:
        if isinstance(x, bool):
            return int(x)
        return int(x) if float(x).is_integer() else float(x)
    except (TypeError, ValueError):
        return None


class Collector:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.P = cfg["proc_root"]
        self.S = cfg["sys_root"]
        self.CG = cfg["cgroup_root"]
        self.lock = threading.Lock()
        self.recent: collections.deque = collections.deque(maxlen=int(cfg["recent_buffer_s"]))
        self.errors: collections.Counter = collections.Counter()
        self.records = 0
        self.last: dict = {}
        self.last_thr_counts: dict = {}
        self.last_jmx_ok = None
        self.last_dsk: dict = {}
        self.pid = None
        self.cg_path = None
        self.pid_checked = 0.0
        self.devs = None
        self.jreq = jolokia_requests(cfg["keyspace"], cfg["table"])
        self.clk_tck = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
        self.fh = None
        self.fname = None
        self.file_hour = None
        self.thr_last: dict = {}      # (tid, starttime) -> (class, [ut, st, run_ns, wait_ns, slices])
        self.thr_dead: dict = {}      # class -> totals of threads that have exited (keeps class sums monotone)
        self.thr_pid = None

    # ------------------------------------------------------------ helpers
    def _read(self, path: str) -> str | None:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            return None

    def _err(self, what: str) -> None:
        self.errors[what] += 1

    # ------------------------------------------------------------ system files
    def proc_stat(self) -> dict:
        txt = self._read(f"{self.P}/stat")
        out = {}
        if not txt:
            self._err("stat")
            return out
        for line in txt.splitlines():
            if line.startswith("cpu "):
                out["cpu"] = [int(x) for x in line.split()[1:]]
            elif line.startswith("ctxt "):
                out["ctxt"] = int(line.split()[1])
            elif line.startswith("procs_running "):
                out["run"] = int(line.split()[1])
            elif line.startswith("procs_blocked "):
                out["blk"] = int(line.split()[1])
        return out

    def loadavg(self):
        txt = self._read(f"{self.P}/loadavg")
        return [float(x) for x in txt.split()[:3]] if txt else None

    def psi_file(self, path: str):
        txt = self._read(path)
        if not txt:
            return None
        out = [None, None]
        for line in txt.splitlines():
            m = re.search(r"total=(\d+)", line)
            if not m:
                continue
            if line.startswith("some"):
                out[0] = int(m.group(1))
            elif line.startswith("full"):
                out[1] = int(m.group(1))
        return out

    def psi(self) -> dict:
        out = {}
        for r in ("cpu", "memory", "io"):
            v = self.psi_file(f"{self.P}/pressure/{r}")
            if v is None:
                self._err("psi")
            else:
                out[r] = v
        return out

    def kv_file(self, path: str, keys: list[str], scale: int = 1) -> dict:
        txt = self._read(path)
        if not txt:
            return {}
        want = set(keys)
        out = {}
        for line in txt.splitlines():
            parts = line.replace(":", " ").split()
            if len(parts) >= 2 and parts[0] in want:
                try:
                    out[parts[0]] = int(parts[1]) * scale
                except ValueError:
                    pass
        return out

    def find_devices(self) -> dict:
        """Data device-mapper device under data_dir, its slaves, and whole virtual disks."""
        devs = {"data": None, "slaves": [], "disks": []}
        dm = self.cfg.get("data_dm") or "auto"
        if dm == "auto":
            src = None
            best = ""
            mi = self._read(f"{self.P}/self/mountinfo") or ""
            data_dir = os.path.realpath(self.cfg["data_dir"])
            for line in mi.splitlines():
                parts = line.split()
                if len(parts) < 10:
                    continue
                mnt = parts[4]
                try:
                    sep = parts.index("-")
                    source = parts[sep + 2]
                except (ValueError, IndexError):
                    continue
                if (data_dir == mnt or data_dir.startswith(mnt.rstrip("/") + "/")) and len(mnt) > len(best):
                    best, src = mnt, source
            if src:
                real = os.path.realpath(src)
                name = os.path.basename(real)
                if name.startswith("dm-"):
                    devs["data"] = name
                else:
                    devs["data"] = name   # not device-mapper; still record it
        else:
            devs["data"] = dm
        if devs["data"]:
            try:
                devs["slaves"] = sorted(os.listdir(f"{self.S}/block/{devs['data']}/slaves"))
            except OSError:
                devs["slaves"] = []
        try:
            for d in sorted(os.listdir(f"{self.S}/block")):
                if re.match(r"^(vd[a-z]+|sd[a-z]+|xvd[a-z]+|nvme\d+n\d+)$", d):
                    devs["disks"].append(d)
        except OSError:
            pass
        return devs

    def diskstats(self) -> dict:
        if self.devs is None:
            self.devs = self.find_devices()
        want = set([self.devs["data"]] if self.devs["data"] else []) | set(self.devs["slaves"]) | set(self.devs["disks"])
        txt = self._read(f"{self.P}/diskstats")
        out = {}
        if not txt:
            self._err("diskstats")
            return out
        for line in txt.splitlines():
            p = line.split()
            if len(p) >= 14 and p[2] in want:
                out[p[2]] = [int(x) for x in p[3:]]
        return out

    def netdev(self) -> dict:
        txt = self._read(f"{self.P}/net/dev")
        out = {}
        if not txt:
            self._err("netdev")
            return out
        for line in txt.splitlines()[2:]:
            if ":" not in line:
                continue
            name, rest = line.split(":", 1)
            name = name.strip()
            if name in (self.cfg["iface"], "eth0", "eth1"):
                out[name] = [int(x) for x in rest.split()[:16]]
        return out

    def paired_table(self, path: str, prefix: str, keys: list[str]) -> dict:
        txt = self._read(path)
        if not txt:
            return {}
        lines = [l for l in txt.splitlines() if l.startswith(prefix + ":")]
        out = {}
        for i in range(0, len(lines) - 1, 2):
            names = lines[i].split()[1:]
            vals = lines[i + 1].split()[1:]
            for n, v in zip(names, vals):
                if n in keys:
                    try:
                        out[n] = int(v)
                    except ValueError:
                        pass
        return out

    # ------------------------------------------------------------ Cassandra process
    def find_pid(self) -> int | None:
        unit = self.cfg.get("cassandra_unit")
        pid = None
        if unit:
            try:
                r = subprocess.run(["systemctl", "show", "-p", "MainPID", "--value", unit],
                                   capture_output=True, text=True, timeout=3)
                v = int(r.stdout.strip() or 0)
                pid = v if v > 0 else None
            except (OSError, ValueError, subprocess.SubprocessError):
                pid = None
        if pid is None:
            try:
                for d in os.listdir(self.P):
                    if not d.isdigit():
                        continue
                    cmd = self._read(f"{self.P}/{d}/cmdline") or ""
                    if "org.apache.cassandra.service.CassandraDaemon" in cmd:
                        pid = int(d)
                        break
            except OSError:
                pid = None
        return pid

    def ensure_pid(self, now: float) -> None:
        if self.pid is not None and os.path.exists(f"{self.P}/{self.pid}/stat"):
            return
        if now - self.pid_checked < 5 and self.pid is None:
            return
        self.pid_checked = now
        self.pid = self.find_pid()
        self.cg_path = None
        if self.pid:
            txt = self._read(f"{self.P}/{self.pid}/cgroup") or ""
            for line in txt.splitlines():
                if line.startswith("0::"):
                    self.cg_path = self.CG + line[3:].strip()

    @staticmethod
    def _stat_fields(txt: str):
        rp = txt.rfind(")")
        return txt[rp + 2:].split()

    def proc(self) -> dict:
        if not self.pid:
            return {}
        txt = self._read(f"{self.P}/{self.pid}/stat")
        if not txt:
            self.pid = None
            return {}
        f = self._stat_fields(txt)
        out = {"minflt": int(f[7]), "majflt": int(f[9]), "ut": int(f[11]), "st": int(f[12]), "nthr": int(f[17])}
        io = self.kv_file(f"{self.P}/{self.pid}/io",
                          ["rchar", "wchar", "syscr", "syscw", "read_bytes", "write_bytes"])
        out.update(io)
        return out

    def cgroup(self) -> dict:
        if not self.cg_path or not os.path.isdir(self.cg_path):
            return {}
        out = {}
        st = self.kv_file(f"{self.cg_path}/cpu.stat",
                          ["usage_usec", "user_usec", "system_usec", "nr_periods", "nr_throttled", "throttled_usec"])
        out.update(st)
        for r in ("cpu", "memory", "io"):
            v = self.psi_file(f"{self.cg_path}/{r}.pressure")
            if v:
                out[f"{r}_psi"] = v
        mc = self._read(f"{self.cg_path}/memory.current")
        if mc:
            out["mem_current"] = int(mc.strip())
        out["ms"] = self.kv_file(f"{self.cg_path}/memory.stat", CG_STAT_KEYS)
        return out

    def threads(self) -> tuple[dict, dict]:
        """Per thread class: [utime, stime, run_ns, wait_ns, slices, nthreads].

        Sums are cumulative over the process lifetime: a thread that exits (Cassandra's pooled executors let idle
        threads go after a minute) keeps contributing its last values, so class sums never step down. Threads are
        keyed by (tid, start time), so a reused tid is a new thread."""
        if not self.pid:
            return {}, {}
        if self.thr_pid != self.pid:
            self.thr_last, self.thr_dead, self.thr_pid = {}, {}, self.pid
        base = f"{self.P}/{self.pid}/task"
        try:
            tids = os.listdir(base)
        except OSError:
            self._err("threads")
            return {}, {}
        agg: dict[str, list[int]] = {}
        counts: dict[str, int] = {}
        seen = set()
        for tid in tids:
            comm = (self._read(f"{base}/{tid}/comm") or "").strip()
            st = self._read(f"{base}/{tid}/stat")
            ss = self._read(f"{base}/{tid}/schedstat")
            if st is None:
                continue
            f = self._stat_fields(st)
            ut, stt = int(f[11]), int(f[12])
            start = int(f[19]) if len(f) > 19 else 0
            run = wait = sl = 0
            if ss:
                p = ss.split()
                if len(p) >= 3:
                    run, wait, sl = int(p[0]), int(p[1]), int(p[2])
            key = (tid, start)
            prev = self.thr_last.get(key)
            cls = prev[0] if prev else classify_thread(comm)      # a thread keeps the class it was first seen in
            self.thr_last[key] = (cls, [ut, stt, run, wait, sl])
            seen.add(key)
            for k in (cls, "all"):
                a = agg.setdefault(k, [0, 0, 0, 0, 0, 0])
                a[0] += ut; a[1] += stt; a[2] += run; a[3] += wait; a[4] += sl; a[5] += 1
            counts[cls] = counts.get(cls, 0) + 1
        for key in [k for k in self.thr_last if k not in seen]:
            cls, vals = self.thr_last.pop(key)
            for k in (cls, "all"):
                d = self.thr_dead.setdefault(k, [0, 0, 0, 0, 0])
                for i in range(5):
                    d[i] += vals[i]
        for k, d in self.thr_dead.items():
            a = agg.setdefault(k, [0, 0, 0, 0, 0, 0])
            for i in range(5):
                a[i] += d[i]
        return agg, counts

    # ------------------------------------------------------------ Jolokia, ss, platform, disk
    def jolokia(self) -> dict:
        body = json.dumps([r for _, r in self.jreq]).encode()
        req = urllib.request.Request(self.cfg["jolokia_url"], data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=2.5) as r:
                resp = json.loads(r.read().decode())
        except Exception:  # noqa: BLE001 - any failure is recorded, never fatal
            self._err("jolokia")
            self.last_jmx_ok = False
            return {}
        out = {}
        ok = 0
        for (key, _), item in zip(self.jreq, resp if isinstance(resp, list) else []):
            if not isinstance(item, dict) or item.get("status") != 200:
                self._err(f"jmx:{key}")
                continue
            val = item.get("value")
            if key == "gc*" and isinstance(val, dict):
                for mb, attrs in val.items():
                    m = re.search(r"name=([^,]+)", mb)
                    nm = re.sub(r"[^A-Za-z0-9]+", "_", m.group(1) if m else mb).strip("_").lower()
                    if isinstance(attrs, dict):
                        if _num(attrs.get("CollectionCount")) is not None:
                            out[f"gc_{nm}_count"] = _num(attrs.get("CollectionCount"))
                        if _num(attrs.get("CollectionTime")) is not None:
                            out[f"gc_{nm}_ms"] = _num(attrs.get("CollectionTime"))
                ok += 1
                continue
            v = _num(val)
            if v is not None:
                out[key] = v
                ok += 1
        self.last_jmx_ok = ok > 0
        return out

    _RX = {
        "rtt": re.compile(r"\brtt:([\d.]+)/([\d.]+)"),
        "retrans": re.compile(r"\bretrans:(\d+)/(\d+)"),
        "segs_out": re.compile(r"\bsegs_out:(\d+)"),
        "segs_in": re.compile(r"\bsegs_in:(\d+)"),
        "bytes_acked": re.compile(r"\bbytes_acked:(\d+)"),
        "bytes_received": re.compile(r"\bbytes_received:(\d+)"),
        "minrtt": re.compile(r"\bminrtt:([\d.]+)"),
    }

    @classmethod
    def parse_ss(cls, text: str, port: int) -> list[dict]:
        out = []
        cur = None
        addr = re.compile(r"^(\[?[0-9a-fA-F:.%]+\]?):(\d+)$")
        for line in text.splitlines():
            if not line.strip():
                continue
            if not line[0].isspace():
                toks = line.split()
                eps = [t for t in toks if addr.match(t)]
                if len(eps) >= 2:
                    la, lp = addr.match(eps[0]).groups()
                    ra, rp = addr.match(eps[1]).groups()
                    lp, rp = int(lp), int(rp)
                    cur = {"peer": ra.strip("[]").replace("::ffff:", ""), "lport": lp, "rport": rp,
                           "dir": "in" if lp == port else "out"}
                    out.append(cur)
                else:
                    cur = None
                continue
            if cur is None:
                continue
            for k, rx in cls._RX.items():
                m = rx.search(line)
                if not m:
                    continue
                if k == "rtt":
                    cur["rtt"], cur["rttvar"] = float(m.group(1)), float(m.group(2))
                elif k == "retrans":
                    cur["retrans"] = int(m.group(2))
                elif k == "minrtt":
                    cur["minrtt"] = float(m.group(1))
                else:
                    cur[k] = int(m.group(1))
        return out

    def ss(self) -> list[dict] | None:
        port = int(self.cfg["internode_port"])
        try:
            r = subprocess.run([self.cfg["ss_bin"], "-tinH", "state", "established",
                                f"( sport = :{port} or dport = :{port} )"],
                               capture_output=True, text=True, timeout=3)
        except (OSError, subprocess.SubprocessError):
            self._err("ss")
            return None
        return self.parse_ss(r.stdout, port)

    def platform(self) -> dict:
        out = {"kernel": os.uname().release}
        txt = self._read(f"{self.P}/cpuinfo") or ""
        m = re.search(r"^model name\s*:\s*(.+)$", txt, re.M)
        out["model"] = m.group(1).strip() if m else None
        out["mhz"] = [float(x) for x in re.findall(r"^cpu MHz\s*:\s*([\d.]+)", txt, re.M)]
        try:
            r = subprocess.run([self.cfg["chronyc_bin"], "-c", "tracking"], capture_output=True, text=True, timeout=2)
            p = r.stdout.strip().split(",")
            if len(p) > 5:
                out["chrony_sys_offset_s"] = float(p[4])
                out["chrony_last_offset_s"] = float(p[5])
        except (OSError, ValueError, subprocess.SubprocessError):
            self._err("chrony")
        out["err"] = dict(self.errors)
        return out

    @staticmethod
    def fs_usage(path: str) -> dict:
        st = os.statvfs(path)
        total = st.f_blocks * st.f_frsize
        return {"total_bytes": total, "free_bytes": st.f_bavail * st.f_frsize,
                "used_frac": (1 - (st.f_bfree * st.f_frsize) / total) if total else None}

    def loop_file(self) -> str | None:
        """Backing file of the loop device under the data device (the campaign's dm-delay setup), if there is one."""
        if self.devs is None:
            self.devs = self.find_devices()
        for s in self.devs.get("slaves") or []:
            if s.startswith("loop"):
                bf = (self._read(f"{self.S}/block/{s}/loop/backing_file") or "").strip()
                return bf[:-len(" (deleted)")] if bf.endswith(" (deleted)") else (bf or None)
        return None

    def disk_usage(self) -> dict:
        """The data file system (top-level keys) and the root disk under it ("root"): the file system that holds
        the data device's loop file, or / without one. The loop file is sparse and grows toward its full size as
        ext4 writes into it, so the root disk can fill while the data file system still looks empty."""
        out = {}
        d = self.cfg["data_dir"]
        try:
            out.update(self.fs_usage(d))
        except OSError:
            self._err("statvfs")
        lf = self.loop_file()
        root = {"path": os.path.dirname(lf) if lf else "/", "loop_file": lf}
        try:
            root.update(self.fs_usage(root["path"]))
        except OSError:
            self._err("statvfs_root")
        if lf:
            try:
                st = os.stat(lf)
                root.update(loop_file_bytes=st.st_size, loop_alloc_bytes=st.st_blocks * 512)
            except OSError:
                self._err("loop_file")
        out["root"] = root
        largest = 0
        live = 0
        ks = os.path.join(d, self.cfg["keyspace"])
        for root, _dirs, files in os.walk(ks):
            if "/snapshots" in root or "/backups" in root:
                continue
            for fn in files:
                if fn.endswith("-Data.db"):
                    try:
                        sz = os.path.getsize(os.path.join(root, fn))
                    except OSError:
                        continue
                    live += sz
                    largest = max(largest, sz)
        out.update(largest_sstable_bytes=largest, data_bytes=live)
        self.last_dsk = out
        return out

    # ------------------------------------------------------------ sampling
    def sample(self, s: int) -> dict:
        t = time.time()
        rec: dict = {"s": s, "t": round(t, 3), "m": round(time.monotonic(), 3)}
        rec.update(self.proc_stat())
        la = self.loadavg()
        if la:
            rec["la"] = la
        rec["psi"] = self.psi()
        rec["vm"] = self.kv_file(f"{self.P}/vmstat", VM_KEYS)
        rec["mem"] = self.kv_file(f"{self.P}/meminfo", MEM_KEYS, scale=1024)
        rec["disk"] = self.diskstats()
        rec["net"] = self.netdev()
        rec["tcp"] = self.paired_table(f"{self.P}/net/snmp", "Tcp", TCP_KEYS)
        rec["tcpx"] = self.paired_table(f"{self.P}/net/netstat", "TcpExt", TCPX_KEYS)
        self.ensure_pid(t)
        rec["pid"] = self.pid
        rec["proc"] = self.proc()
        rec["cg"] = self.cgroup()
        me = self._read(f"{self.P}/self/stat")
        if me:
            f = self._stat_fields(me)
            rec["self"] = [int(f[11]), int(f[12])]
        c = self.cfg
        if s % int(c["thread_every_s"]) == 0:
            agg, counts = self.threads()
            rec["thr"] = agg
            self.last_thr_counts = counts
        if s % int(c["jolokia_every_s"]) == 0:
            rec["jmx"] = self.jolokia()
        if s % int(c["ss_every_s"]) == 0:
            v = self.ss()
            if v is not None:
                rec["ss"] = v
        if s % int(c["platform_every_s"]) == 0:
            rec["plat"] = self.platform()
            devs = self.find_devices()
            if devs.get("data") and devs != self.devs:
                self._err("devices_changed")
                self.devs = devs
                self.close()                      # the next write opens a new file whose header names them
        if s % int(c["disk_every_s"]) == 0:
            rec["dsk"] = self.disk_usage()
        rec["dt"] = round(time.time() - t, 4)
        return rec

    # ------------------------------------------------------------ output
    def _open(self, now: float) -> None:
        os.makedirs(self.cfg["out_dir"], exist_ok=True)
        stamp = time.strftime("%Y%m%dT%H%M%S", time.gmtime(now))
        self.fname = os.path.join(self.cfg["out_dir"], f"{self.cfg['host']}-{stamp}.jsonl.gz.part")
        self.fh = gzip.open(self.fname, "at", encoding="utf-8", compresslevel=6)
        self.file_hour = int(now // (60 * int(self.cfg["rotate_minutes"])))
        hdr = {"hdr": {"host": self.cfg["host"], "arm": self.cfg.get("arm"), "version": VERSION,
                       "clk_tck": self.clk_tck, "started": now, "devices": self.devs,
                       "cfg": {k: v for k, v in self.cfg.items() if k not in ("http",)}}}
        self.fh.write(json.dumps(hdr, separators=(",", ":")) + "\n")

    def close(self) -> None:
        if self.fh:
            try:
                self.fh.close()
            finally:
                if self.fname and self.fname.endswith(".part"):
                    try:
                        os.replace(self.fname, self.fname[:-5])
                    except OSError:
                        pass
                self.fh = None

    def write(self, rec: dict) -> None:
        now = rec["t"]
        if self.fh is None or int(now // (60 * int(self.cfg["rotate_minutes"]))) != self.file_hour:
            self.close()
            self._open(now)
        self.fh.write(json.dumps(rec, separators=(",", ":")) + "\n")
        if rec["s"] % 10 == 0:
            self.fh.flush()
        with self.lock:
            self.recent.append(rec)
            self.records += 1
            self.last = {"s": rec["s"], "t": rec["t"], "dt": rec.get("dt")}

    def recover_parts(self) -> None:
        d = self.cfg["out_dir"]
        if not os.path.isdir(d):
            return
        for fn in os.listdir(d):
            if fn.endswith(".jsonl.gz.part"):
                try:
                    os.replace(os.path.join(d, fn), os.path.join(d, fn[:-5]))
                except OSError:
                    pass

    def status(self) -> dict:
        with self.lock:
            return {"host": self.cfg["host"], "arm": self.cfg.get("arm"), "version": VERSION,
                    "records": self.records, "last": self.last, "pid": self.pid, "cgroup": self.cg_path,
                    "devices": self.devs, "jmx_ok": self.last_jmx_ok, "thread_classes": self.last_thr_counts,
                    "disk": self.last_dsk, "errors": dict(self.errors), "file": self.fname}

    def recent_records(self, seconds: int) -> list[dict]:
        with self.lock:
            if not self.recent:
                return []
            cut = self.recent[-1]["s"] - int(seconds)
            return [r for r in self.recent if r["s"] > cut]


def serve(col: Collector) -> ThreadingHTTPServer:
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def do_GET(self):  # noqa: N802
            u = urlparse(self.path)
            if u.path == "/status":
                body = col.status()
            elif u.path == "/recent":
                q = parse_qs(u.query)
                body = col.recent_records(int(q.get("seconds", ["600"])[0]))
            else:
                self.send_response(404)
                self.end_headers()
                return
            data = json.dumps(body, separators=(",", ":")).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    srv = ThreadingHTTPServer((col.cfg["bind"], int(col.cfg["port"])), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def run(cfg: dict, seconds: int | None = None) -> Collector:
    col = Collector(cfg)
    col.recover_parts()
    col.devs = col.find_devices()
    srv = serve(col) if cfg.get("http") else None
    stop = threading.Event()

    def _term(*_):
        stop.set()

    signal.signal(signal.SIGTERM, _term)
    signal.signal(signal.SIGINT, _term)
    next_s = math.floor(time.time()) + 1
    end = None if seconds is None else next_s + seconds
    try:
        while not stop.is_set():
            now = time.time()
            if now < next_s:
                stop.wait(next_s - now)
                if stop.is_set():
                    break
            rec = col.sample(next_s)
            col.write(rec)
            next_s += 1
            if time.time() > next_s + 1:          # fell behind: skip ahead, never burst
                col._err("late")
                next_s = math.floor(time.time()) + 1
            if end is not None and next_s >= end:
                break
    finally:
        col.close()
        if srv:
            srv.shutdown()
    return col


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="/etc/sigphi-kt/collector.json")
    ap.add_argument("--seconds", type=int, default=None, help="stop after N seconds (tests)")
    ap.add_argument("--set", action="append", default=[], help="override, e.g. --set out_dir=/tmp/x")
    a = ap.parse_args(argv)
    cfg = dict(DEFAULTS)
    if os.path.exists(a.config):
        with open(a.config, encoding="utf-8") as f:
            cfg.update(json.load(f))
    for kv in a.set:
        k, v = kv.split("=", 1)
        try:
            cfg[k] = json.loads(v)
        except ValueError:
            cfg[k] = v
    run(cfg, a.seconds)
    return 0


if __name__ == "__main__":
    sys.exit(main())
