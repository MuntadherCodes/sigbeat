#!/usr/bin/env python3
"""sigphi-agent: the SIG-φ node agent (SPEC.md section 1.2). Standard library only (Python 3.8+).

A copy of the confirmatory test's kt_collector.py (kt_collector.py beside this file, byte-identical to
killtest/node/kt_collector.py) does all the reading, so every quantity is the one the frozen model was fitted on.
On top of it this file adds:

  * the interval builder for one pair of consecutive 10-s boundary records (ingest.flatten and
    ingest.records_to_intervals, port) and the fourteen signature quantities (Quantities.fromRaw, port);
  * the L34 codec (SPEC 3.1-3.2; U16h and Signature, port) and the signature builder with per-resource ages;
  * the link table (ingest.link_intervals, port) from consecutive `ss` snapshots;
  * the host hook: a TCP server on 127.0.0.1 only (never 0.0.0.0; the agent refuses to start otherwise), one
    connection at a time, newline-delimited JSON; the host sends `hello` and, within the deadline after every
    boundary, `work` with the cumulative MBean counters kt_collector read through Jolokia; the agent answers every
    boundary with `sig` and `links`. A missing or late `work` leaves `req` ABSENT, never zero; lateness is logged on
    every boundary record (`hook.late_ms`) and counted (`hook_late`, `hook_absent`);
  * HTTP on the internode address only (never 0.0.0.0): /metrics (the nine September per-second signals, un-aged,
    for the phi-oob baseline), /health, /status (the adapter's last status, forwarded over the hook), /recent.

Raw records are written exactly as kt_collector writes them (hourly .jsonl.gz.part files), so replay-raw and
kt ingest read an agent's files unchanged. The boundary record is written once the host's report has arrived or the
deadline has passed, with the report's counters in `jmx` and the hook's outcome in `hook`.
"""
from __future__ import annotations

import argparse
import fcntl
import gzip
import json
import math
import os
import signal
import socket
import struct
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kt_collector as kc  # noqa: E402  (the verbatim copy)

VERSION = "sigphi-agent 0.1.0"
NAN = float("nan")

DEFAULTS = dict(kc.DEFAULTS)
DEFAULTS.update({
    "out_dir": "/var/lib/sigphi/raw",
    "port": 9114,                 # HTTP: /metrics, /health, /status
    "bind": "auto",               # the internode interface's address (iface); never 0.0.0.0
    "jolokia_url": "",            # the hook replaces Jolokia; a URL re-enables the collector's own read (tests)
    "interval_s": 10,
    "hook_bind": "127.0.0.1",
    "hook_port": 9116,
    "hook_deadline_ms": 3000,
    "raw": True,                  # write the raw records (False: signatures and links only)
})

# ------------------------------------------------------------------ ingest.flatten / records_to_intervals (port)
THREAD_CLASSES = ["request", "netio", "messaging", "compaction", "flush", "repair", "gc", "jit", "jolokia", "other", "all"]
CPU_NAMES = ["user", "nice", "sys", "idle", "iowait", "irq", "softirq", "steal"]
VM_KEYS = ["pgfault", "pgmajfault", "pswpin", "pswpout", "workingset_refault_anon", "workingset_refault_file",
           "pgscan_kswapd", "pgscan_direct"]
DISK_COLS = ["reads", "rmerged", "rsect", "rms", "writes", "wmerged", "wsect", "wms", "inflight", "ioms", "wtime"]
GAUGES = {"s", "t", "pid", "dev", "mem_avail", "mem_cached", "mem_free", "la1", "dm_inflight", "sl_inflight",
          "j_tbl_live_sstables", "j_tbl_pending_compactions", "j_tbl_memtable_live_bytes", "j_tbl_live_disk_bytes",
          "j_cp_pending", "j_tp_read_pending", "j_tp_mutation_pending", "j_heap_used", "j_storage_load",
          "thr_n_request", "thr_n_all"}


def _n(x):
    """A number or NaN (pandas' to_numeric on the flattened frame)."""
    if isinstance(x, bool):
        return float(x)
    if isinstance(x, (int, float)):
        return float(x)
    return NAN


def flatten(rec: dict, devices: dict | None, iface: str) -> dict:
    """ingest.flatten: one boundary record -> the flat columns (numbers; NaN = missing), plus s, t, pid, dev."""
    devices = rec.get("_devices") or devices
    o: dict = {"s": rec.get("s"), "t": rec.get("t"), "pid": rec.get("pid"), "dev": (devices or {}).get("data")}
    cpu = rec.get("cpu") or []
    for i, n in enumerate(CPU_NAMES):
        o[f"cpu_{n}"] = _n(cpu[i]) if i < len(cpu) else NAN
    psi = rec.get("psi") or {}
    for r, k in (("cpu", "cpu"), ("memory", "mem"), ("io", "io")):
        v = list(psi.get(r) or [None, None]) + [None, None]
        o[f"psi_{k}_some"], o[f"psi_{k}_full"] = _n(v[0]), _n(v[1])
    vm = rec.get("vm") or {}
    for k in VM_KEYS:
        o[f"vm_{k}"] = _n(vm.get(k))
    mem = rec.get("mem") or {}
    o["mem_avail"], o["mem_cached"], o["mem_free"] = _n(mem.get("MemAvailable")), _n(mem.get("Cached")), _n(mem.get("MemFree"))
    la = rec.get("la") or [None]
    o["la1"] = _n(la[0])
    disk = rec.get("disk") or {}
    dev = (devices or {}).get("data")
    slaves = (devices or {}).get("slaves") or []
    for prefix, name in (("dm", dev), ("sl", slaves[0] if slaves else None)):
        v = disk.get(name) if name else None
        for i, c in enumerate(DISK_COLS):
            o[f"{prefix}_{c}"] = _n(v[i]) if v and i < len(v) else NAN
    net = (rec.get("net") or {}).get(iface)
    names = {1: "rx_pkts", 2: "rx_errs", 3: "rx_drop", 9: "tx_pkts", 10: "tx_errs", 11: "tx_drop", 0: "rx_bytes", 8: "tx_bytes"}
    for i, c in names.items():
        o[f"net_{c}"] = _n(net[i]) if net and i < len(net) else NAN
    tcp = rec.get("tcp") or {}
    o["tcp_outsegs"], o["tcp_retrans"], o["tcp_insegs"] = _n(tcp.get("OutSegs")), _n(tcp.get("RetransSegs")), _n(tcp.get("InSegs"))
    pr = rec.get("proc") or {}
    o["proc_ut"], o["proc_st"], o["proc_majflt"] = _n(pr.get("ut")), _n(pr.get("st")), _n(pr.get("majflt"))
    cg = rec.get("cg") or {}
    o["cg_usage_us"] = _n(cg.get("usage_usec"))
    o["cg_throttled_us"] = _n(cg.get("throttled_usec"))
    o["cg_cpu_some_us"] = _n((cg.get("cpu_psi") or [None])[0])
    o["cg_mem_some_us"] = _n((cg.get("memory_psi") or [None])[0])
    ms = cg.get("ms") or {}
    o["cg_pgmajfault"] = _n(ms.get("pgmajfault"))
    o["cg_ws_ref_file"] = _n(ms.get("workingset_refault_file"))
    o["cg_ws_ref_anon"] = _n(ms.get("workingset_refault_anon"))
    thr = rec.get("thr") or {}
    for cls in THREAD_CLASSES:
        v = thr.get(cls)
        for i, suf in enumerate(("ut", "st", "run", "wait")):
            o[f"thr_{cls}_{suf}"] = _n(v[i]) if v else (0.0 if thr else NAN)
    o["thr_n_request"] = _n((thr.get("request") or [0] * 6)[5]) if thr else NAN
    o["thr_n_all"] = _n((thr.get("all") or [0] * 6)[5]) if thr else NAN
    for k, v in (rec.get("jmx") or {}).items():
        o[f"j_{k}"] = _n(v)
    me = rec.get("self") or [None, None]
    o["self_ut"], o["self_st"] = _n(me[0]), _n(me[1])
    return o


def interval(prev: dict, cur: dict, clk_tck: float) -> dict:
    """records_to_intervals for the pair (prev, cur) of flattened boundary rows: t0, t1, s0, dt, g, ok, the deltas
    d_<counter> (a negative delta, a counter reset, is NaN; a missing side is NaN), the gauges at the end, clk_tck."""
    out: dict = {"t0": prev["t"], "t1": cur["t"], "s0": prev["s"]}
    out["dt"] = cur["t"] - prev["t"]
    out["g"] = int(round(prev["s"] / 10.0))
    same_pid = cur["pid"] is not None and prev["pid"] is not None and cur["pid"] == prev["pid"]
    same_dev = cur["dev"] is None or cur["dev"] == prev["dev"]
    out["ok"] = bool(same_pid and same_dev and 5 <= out["dt"] <= 15)
    for k in set(prev) | set(cur):
        if k in GAUGES:
            continue
        a, b = _n(prev.get(k, NAN)), _n(cur.get(k, NAN))
        d = b - a
        out["d_" + k] = d if d >= 0 else NAN          # NaN compares false -> NaN
    for k in sorted(GAUGES - {"s", "t", "pid", "dev"}):
        if k in cur:
            out[k] = _n(cur[k])
    out["clk_tck"] = float(clk_tck)
    return out


# ------------------------------------------------------------------ the fourteen quantities (Quantities.fromRaw, port)
FIELDS = ["req", "cpu_cs", "rq_wait_us", "steal_cs", "busy_cs", "majflt_swapin", "dm_ios", "dm_ms", "dm_sect",
          "tx_pkts", "rx_pkts", "net_errs_drops", "tcp_retrans", "tcp_outsegs"]
RESOURCES = ["cpu", "mem", "disk", "net"]
RESOURCE_OF = [-1, 0, 0, 0, 0, 1, 2, 2, 2, 3, 3, 3, 3, 3]


def _rint(x: float) -> float:
    return NAN if x != x or math.isinf(x) else float(round(x))     # round-half-even, as Math.rint


def quantities(iv: dict) -> list:
    """The fourteen quantities of an interval row (NaN = absent): req from the host's counters; centiseconds,
    microseconds and integer counts as the Java agent-side function rounds them."""
    def v(k):
        return _n(iv.get(k, NAN))
    clk = v("clk_tck")
    q = [NAN] * 14
    q[0] = v("d_j_tbl_read_count") + v("d_j_tbl_write_count") + v("d_j_cr_read_count") + v("d_j_cr_write_count")
    q[1] = _rint((v("d_proc_ut") + v("d_proc_st")) * 100.0 / clk)
    q[2] = _rint(v("d_thr_all_wait") / 1000.0)
    q[3] = _rint(v("d_cpu_steal") * 100.0 / clk)
    q[4] = _rint((v("d_cpu_user") + v("d_cpu_nice") + v("d_cpu_sys") + v("d_cpu_steal")) * 100.0 / clk)
    q[5] = v("d_vm_pgmajfault") + v("d_vm_pswpin")
    q[6] = v("d_dm_reads") + v("d_dm_writes")
    q[7] = v("d_dm_rms") + v("d_dm_wms")
    q[8] = v("d_dm_rsect") + v("d_dm_wsect")
    q[9] = v("d_net_tx_pkts")
    q[10] = v("d_net_rx_pkts")
    q[11] = v("d_net_rx_errs") + v("d_net_tx_errs") + v("d_net_rx_drop") + v("d_net_tx_drop")
    q[12] = v("d_tcp_retrans")
    q[13] = v("d_tcp_outsegs")
    return q


def dt_ms(dt_seconds: float) -> int:
    """dt in ms as the agent sends it (Java Math.round: half up); -1 = unknown."""
    if dt_seconds != dt_seconds or dt_seconds < 0:
        return -1
    ms = int(math.floor(dt_seconds * 1000.0 + 0.5))
    return -1 if ms > 65534 else ms


# ------------------------------------------------------------------ the L34 codec (U16h, Signature; port)
U_EXACT, U_RATE, U_MAX, U_ABSENT = 32768, 1200, 65534, 65535
SIG_VERSION, SIG_BYTES, SIG_B64, STAMP_MOD, AGE_ABSENT, AGE_MAX, DT_UNKNOWN = 2, 34, 48, 4096, 15, 14, 65535
_LN2 = math.log(2.0)


def u16h_encode(v) -> int:
    v = _n(v)
    if v != v or math.isinf(v) or v < 0:
        return U_ABSENT
    if v < U_EXACT:
        return min(int(round(v)), U_EXACT - 1)
    log2 = math.log(v) / _LN2
    return min(U_EXACT + int(round(U_RATE * (log2 - 15.0))), U_MAX)


def u16h_decode(c: int) -> float:
    if c < 0 or c > U_ABSENT:
        raise ValueError(f"u16h code out of range: {c}")
    if c == U_ABSENT:
        return NAN
    if c < U_EXACT:
        return float(c)
    return 2.0 ** (15.0 + (c - U_EXACT) / U_RATE)


def stamp_of(boundary_s: int) -> int:
    return (boundary_s // 10) % STAMP_MOD


def encode_signature(stamp: int, dtms: int, ages: list, values: list) -> bytes:
    if not 0 <= stamp < STAMP_MOD:
        raise ValueError(f"stamp out of range: {stamp}")
    b = bytearray(SIG_BYTES)
    b[0] = (SIG_VERSION << 4) | (stamp >> 8)
    b[1] = stamp & 0xFF
    dt = DT_UNKNOWN if (dtms < 0 or dtms > 65534) else dtms
    b[2], b[3] = dt >> 8, dt & 0xFF
    a = [AGE_ABSENT if (x < 0 or x > AGE_MAX) else int(x) for x in ages]
    b[4] = (a[0] << 4) | a[1]
    b[5] = (a[2] << 4) | a[3]
    for i in range(14):
        res = RESOURCE_OF[i]
        c = U_ABSENT if (res >= 0 and a[res] == AGE_ABSENT) else u16h_encode(values[i])
        b[6 + 2 * i], b[7 + 2 * i] = c >> 8, c & 0xFF
    return bytes(b)


def decode_signature(b: bytes) -> dict:
    if len(b) != SIG_BYTES:
        raise ValueError(f"signature must be {SIG_BYTES} bytes, got {len(b)}")
    if b[0] >> 4 != SIG_VERSION:
        raise ValueError(f"unsupported signature version {b[0] >> 4}")
    stamp = ((b[0] & 0x0F) << 8) | b[1]
    dt = (b[2] << 8) | b[3]
    ages = [b[4] >> 4, b[4] & 0x0F, b[5] >> 4, b[5] & 0x0F]
    codes, q = [], []
    for i in range(14):
        c = (b[6 + 2 * i] << 8) | b[7 + 2 * i]
        codes.append(c)
        res = RESOURCE_OF[i]
        q.append(NAN if (res >= 0 and ages[res] == AGE_ABSENT) else u16h_decode(c))
    return {"stamp": stamp, "dt_ms": -1 if dt == DT_UNKNOWN else dt, "ages": ages, "codes": codes, "q": q}


def b64(sig: bytes) -> str:
    import base64
    return base64.b64encode(sig).decode("ascii")


# ------------------------------------------------------------------ the link table (ingest.link_intervals, port)
def ss_per_peer(socks, port: int, own_ips) -> dict:
    """Outbound internode sockets (remote port `port`) grouped by peer IP: (lport, rport) -> (retrans, segs_out, rtt)."""
    per: dict = {}
    for sock in socks or []:
        peer = sock.get("peer")
        if not peer or peer in own_ips:
            continue
        if not (sock.get("dir") == "out" or sock.get("rport") == port):
            continue
        per.setdefault(peer, {})[(sock.get("lport"), sock.get("rport"))] = (sock.get("retrans", 0) or 0, sock.get("segs_out", 0) or 0, sock.get("rtt"))
    return per


def link_rows(prev_per: dict, cur_per: dict) -> list:
    """Per peer in the current snapshot: d_retrans and d_segs over the sockets present at both ends with monotone
    counters (None when none), rtt_ms = mean smoothed RTT over those that sent data (None when none)."""
    rows = []
    for peer, d1 in cur_per.items():
        d0 = prev_per.get(peer) or {}
        dr = ds = 0
        common = 0
        rtts = []
        for key, (rt1, so1, rtt) in d1.items():
            if key in d0:
                rt0, so0, _ = d0[key]
                if rt1 >= rt0 and so1 >= so0:
                    dr += rt1 - rt0
                    ds += so1 - so0
                    common += 1
                    if so1 > so0 and rtt is not None:
                        rtts.append(rtt)
        rows.append({"peer": peer, "rtt_ms": (sum(rtts) / len(rtts)) if rtts else None,
                     "d_retrans": dr if common else None, "d_segs": ds if common else None})
    return rows


# ------------------------------------------------------------------ the nine per-second signals (/metrics, ALGORITHM.md 5)
SIGNALS = ["cpu_psi", "cpu_rq", "cpu_steal", "mem_psi", "mem_swap", "disk_lat", "disk_qd", "net_drop", "net_rtx"]


class Signals:
    """cpu_psi/mem_psi: PSI some avg10; cpu_rq: runnable tasks (loadavg field 4) minus one, per core; cpu_steal: steal
    % of the CPU time delta; mem_swap: swap-in KiB/s; disk_lat: weighted I/O time per completed I/O (ms); disk_qd:
    in flight; net_drop, net_rtx: drops and TCP retransmits per second. Un-aged values, as the September collector."""

    def __init__(self, proc_root: str, iface: str, nproc: int):
        self.P, self.iface, self.nproc = proc_root, iface, max(1, nproc)
        self.prev = None
        self.values = {k: None for k in SIGNALS}
        self.ts_ms = 0
        self.lock = threading.Lock()

    @staticmethod
    def _avg10(path: str):
        try:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if line.startswith("some "):
                        for tok in line.split():
                            if tok.startswith("avg10="):
                                return float(tok[6:])
        except (OSError, ValueError):
            return None
        return None

    def _runnable(self):
        try:
            with open(f"{self.P}/loadavg", encoding="utf-8") as f:
                f4 = f.read().split()[3]
            r = float(f4.split("/")[0])
            return max(0.0, r - 1.0)
        except (OSError, ValueError, IndexError):
            return None

    def update(self, rec: dict, data_dev, t: float) -> None:
        v = {k: None for k in SIGNALS}
        v["cpu_psi"] = self._avg10(f"{self.P}/pressure/cpu")
        v["mem_psi"] = self._avg10(f"{self.P}/pressure/memory")
        rq = self._runnable()
        v["cpu_rq"] = None if rq is None else rq / self.nproc
        cpu = rec.get("cpu") or []
        swap = (rec.get("vm") or {}).get("pswpin")
        disk = (rec.get("disk") or {}).get(data_dev) if data_dev else None
        net = (rec.get("net") or {}).get(self.iface)
        drops = (net[3] + net[11]) if net and len(net) >= 12 else None
        rtx = (rec.get("tcp") or {}).get("RetransSegs")
        if disk and len(disk) >= 11:
            v["disk_qd"] = float(disk[8])
        p = self.prev
        if p is not None and t > p["t"]:
            dts = t - p["t"]
            if cpu and p["cpu"] and len(cpu) >= 8 and sum(cpu) > sum(p["cpu"]):
                v["cpu_steal"] = 100.0 * (cpu[7] - p["cpu"][7]) / (sum(cpu) - sum(p["cpu"]))
            if swap is not None and p["swap"] is not None:
                v["mem_swap"] = (swap - p["swap"]) * 4.0 / dts
            if disk and p["disk"] and len(disk) >= 11:
                ios = (disk[0] - p["disk"][0]) + (disk[4] - p["disk"][4])
                v["disk_lat"] = (disk[10] - p["disk"][10]) / ios if ios > 0 else 0.0
            if drops is not None and p["drops"] is not None:
                v["net_drop"] = (drops - p["drops"]) / dts
            if rtx is not None and p["rtx"] is not None:
                v["net_rtx"] = (rtx - p["rtx"]) / dts
        self.prev = {"t": t, "cpu": list(cpu) if cpu else None, "swap": swap, "disk": list(disk) if disk else None, "drops": drops, "rtx": rtx}
        with self.lock:
            self.values = v
            self.ts_ms = int(t * 1000)

    def metrics(self) -> dict:
        with self.lock:
            m = dict(self.values)
            m["ts_ms"] = self.ts_ms
            return m


# ------------------------------------------------------------------ the host hook
class Hook(threading.Thread):
    """TCP server on 127.0.0.1 only, one connection at a time (a second is told "busy" and closed), newline-delimited
    JSON. Inbound: hello, work, status (with a payload: the adapter's status to serve; without: a request for the
    agent's). Outbound: sig and links at every boundary, status on request."""

    def __init__(self, agent: "Agent", bind: str, port: int):
        super().__init__(name="sigphi-hook", daemon=True)
        if bind != "127.0.0.1":
            raise ValueError(f"the hook must bind to 127.0.0.1, not {bind!r} (SPEC 1.2)")
        self.agent = agent
        self.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind((bind, int(port)))
        self.srv.listen(2)
        self.port = self.srv.getsockname()[1]
        self.conn = None
        self.wlock = threading.Lock()
        self.stop = threading.Event()
        self.refused = 0
        self.connections = 0
        self.send_errors = 0

    def run(self) -> None:
        self.srv.settimeout(0.5)
        while not self.stop.is_set():
            try:
                c, _ = self.srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with self.wlock:
                busy = self.conn is not None
            if busy:
                self.refused += 1
                try:
                    c.sendall(b'{"k":"error","reason":"busy"}\n')
                    c.close()
                except OSError:
                    pass
                continue
            self.connections += 1
            with self.wlock:
                self.conn = c
            self.agent.on_hook_connected()
            threading.Thread(target=self._serve_conn, args=(c,), name="sigphi-hook-conn", daemon=True).start()

    def _serve_conn(self, c: socket.socket) -> None:
        """One connection's reader; the accept loop keeps running so a second connection can be told "busy"."""
        try:
            self._serve(c)
        finally:
            with self.wlock:
                if self.conn is c:
                    self.conn = None
            try:
                c.close()
            except OSError:
                pass
            self.agent.on_hook_disconnected()

    def _serve(self, c: socket.socket) -> None:
        c.settimeout(0.5)
        buf = b""
        while not self.stop.is_set():
            try:
                data = c.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                return
            if not data:
                return
            buf += data
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line.decode("utf-8"))
                except ValueError:
                    self.agent.errors["hook_json"] += 1
                    continue
                self.agent.on_hook_message(msg, time.time())

    def send(self, msg: dict) -> bool:
        data = (json.dumps(msg, separators=(",", ":")) + "\n").encode("utf-8")
        with self.wlock:
            c = self.conn
            if c is None:
                return False
            try:
                c.sendall(data)
                return True
            except OSError:
                self.send_errors += 1
                try:
                    c.close()
                except OSError:
                    pass
                self.conn = None
                return False

    def connected(self) -> bool:
        with self.wlock:
            return self.conn is not None

    def close(self) -> None:
        self.stop.set()
        try:
            self.srv.close()
        except OSError:
            pass
        with self.wlock:
            if self.conn is not None:
                try:
                    self.conn.close()
                except OSError:
                    pass
                self.conn = None


# ------------------------------------------------------------------ the agent
def iface_ipv4(name: str):
    """IPv4 address of a network interface (SIOCGIFADDR), or None."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            packed = struct.pack("256s", name.encode("utf-8")[:15])
            return socket.inet_ntoa(fcntl.ioctl(s.fileno(), 0x8915, packed)[20:24])
        finally:
            s.close()
    except (OSError, ValueError):
        return None


class Agent(kc.Collector):
    def __init__(self, cfg: dict):
        super().__init__(cfg)
        self.interval = int(cfg["interval_s"])
        self.deadline_s = float(cfg["hook_deadline_ms"]) / 1000.0
        self.iface = cfg["iface"]
        self.lock2 = threading.RLock()
        self.pending = None            # {"s", "rec", "t", "timer"}: the boundary waiting for the host's report
        self.prev_row = None           # the previous boundary, flattened
        self.prev_ss = None            # the previous boundary's outbound sockets per peer
        self.prev_s = None
        self.work: dict = {}           # s -> (counters, t_received)
        self.hello: dict | None = None
        self.adapter_status = None
        self.hook_late = 0             # boundaries whose report arrived after the deadline (sent with req absent)
        self.hook_absent = 0           # boundaries with no report at all
        self.absent_s: dict = {}       # s -> True for boundaries counted absent (a late report moves them to hook_late)
        self.hook_connects = 0
        self.last_sig: dict | None = None
        self.last_links: list | None = None
        self.last_assembled_s = None
        self.last_assembled_t = None
        self.signatures = 0
        self.invalid_intervals = 0
        self.own_ips = set()
        ip = iface_ipv4(self.iface)
        if ip:
            self.own_ips.add(ip)
        self.signals = Signals(cfg["proc_root"], self.iface, os.cpu_count() or 1)
        self._last_write_t = 0.0
        self.raw_dropped = 0           # raw-file lines that could not be written (review finding 7: /health reports the real count)
        self.hook = Hook(self, cfg["hook_bind"], int(cfg["hook_port"]))

    # ---------------------------------------------------------------- the collector, adjusted
    def jolokia(self) -> dict:
        """The hook replaces Jolokia (SPEC 1.2); with jolokia_url set, the collector's own read is kept (tests)."""
        if not self.cfg.get("jolokia_url"):
            return {}
        return super().jolokia()

    def find_pid(self):
        """The host's hello PID takes precedence (SPEC 1.2), then the collector's rule."""
        h = self.hello
        if h and isinstance(h.get("pid"), int) and h["pid"] > 0 and os.path.exists(f"{self.P}/{h['pid']}/stat"):
            return h["pid"]
        return super().find_pid()

    def _open(self, now: float) -> None:
        """As the collector's, with this agent's version and hook settings in the header (the format is the same)."""
        os.makedirs(self.cfg["out_dir"], exist_ok=True)
        stamp = time.strftime("%Y%m%dT%H%M%S", time.gmtime(now))
        self.fname = os.path.join(self.cfg["out_dir"], f"{self.cfg['host']}-{stamp}.jsonl.gz.part")
        self.fh = gzip.open(self.fname, "at", encoding="utf-8", compresslevel=6)
        self.file_hour = int(now // (60 * int(self.cfg["rotate_minutes"])))
        hdr = {"hdr": {"host": self.cfg["host"], "arm": self.cfg.get("arm"), "version": VERSION, "collector": kc.VERSION,
                       "clk_tck": self.clk_tck, "started": now, "devices": self.devs,
                       "cfg": {k: v for k, v in self.cfg.items() if k not in ("http",)}}}
        self.fh.write(json.dumps(hdr, separators=(",", ":")) + "\n")

    def write(self, rec: dict) -> None:
        """The collector's writer; a boundary record written up to the deadline late must not reopen the previous
        hour's file, so rotation follows the latest time written."""
        if not self.cfg.get("raw", True):
            with self.lock:
                self.recent.append(rec)
                self.records += 1
                self.last = {"s": rec["s"], "t": rec["t"], "dt": rec.get("dt")}
            return
        t_rot = max(float(rec["t"]), self._last_write_t)
        self._last_write_t = t_rot
        try:
            if self.fh is None or int(t_rot // (60 * int(self.cfg["rotate_minutes"]))) != self.file_hour:
                self.close()
                self._open(t_rot)
            self.fh.write(json.dumps(rec, separators=(",", ":")) + "\n")
            if rec["s"] % 10 == 0:
                self.fh.flush()
        except (OSError, ValueError):
            # the line is lost and counted; the file is reopened at the next write (a full disk, a closed handle)
            self.raw_dropped += 1
            self.errors["raw_write"] += 1
            try:
                self.close()
            except Exception:
                pass
            self.fh = None
        with self.lock:
            self.recent.append(rec)
            self.records += 1
            self.last = {"s": rec["s"], "t": rec["t"], "dt": rec.get("dt")}

    # ---------------------------------------------------------------- the hook
    def on_hook_connected(self) -> None:
        self.hook_connects += 1

    def on_hook_disconnected(self) -> None:
        pass

    def on_hook_message(self, msg: dict, t_recv: float) -> None:
        k = msg.get("k")
        if k == "hello":
            self.hello = msg
            with self.lock2:
                self.pid_checked = 0.0           # re-check the PID at the next sample
        elif k == "work":
            self.on_work(msg, t_recv)
        elif k == "status":
            if "status" in msg:
                self.adapter_status = msg["status"]
            else:
                self.hook.send({"k": "status", **self.status()})
        else:
            self.errors["hook_unknown"] += 1

    def on_work(self, msg: dict, t_recv: float) -> None:
        s = msg.get("s")
        if not isinstance(s, int):
            self.errors["hook_work_no_s"] += 1
            return
        late_ms = (t_recv - s) * 1000.0
        counters = {k: v for k, v in msg.items() if k not in ("k", "s", "t") and isinstance(v, (int, float)) and not isinstance(v, bool)}
        with self.lock2:
            p = self.pending
            if p is not None and p["s"] == s:
                self.work[s] = (counters, t_recv, late_ms)
                self._assemble(s, "work")
            elif (self.last_assembled_s is not None and s <= self.last_assembled_s) or (p is not None and s < p["s"]):
                if self.absent_s.pop(s, None):    # the boundary was sent with req absent: counted late, no longer absent
                    self.hook_absent -= 1
                    self.hook_late += 1
                    self.last_late_ms = late_ms
            else:
                self.work[s] = (counters, t_recv, late_ms)     # ahead of the boundary (the host's clock leads): kept for it
                for old in [x for x in self.work if x < s - 10 * self.interval]:
                    self.work.pop(old, None)

    # ---------------------------------------------------------------- boundaries
    def on_boundary(self, rec: dict) -> None:
        """A boundary record was sampled: hold it until the host's report for this s arrives or the deadline passes."""
        s = int(rec["s"])
        with self.lock2:
            if self.pending is not None:         # a previous boundary still pending (never with a 3-s deadline and 10-s intervals)
                self._assemble(self.pending["s"], "superseded")
            self.pending = {"s": s, "rec": rec, "t": rec["t"], "timer": None}
            if s in self.work:
                self._assemble(s, "work")
                return
            delay = max(0.0, s + self.deadline_s - time.time())
            tm = threading.Timer(delay, self._deadline, args=(s,))
            tm.daemon = True
            self.pending["timer"] = tm
            tm.start()

    def _deadline(self, s: int) -> None:
        with self.lock2:
            if self.pending is not None and self.pending["s"] == s:
                self._assemble(s, "deadline")

    def _ages(self, rec: dict, t_now: float) -> list:
        a = max(0, min(AGE_MAX, int(t_now - float(rec["t"]))))
        cpu_ok = bool(rec.get("cpu")) and bool(rec.get("proc")) and "thr" in rec
        mem_ok = "pgmajfault" in (rec.get("vm") or {}) and "pswpin" in (rec.get("vm") or {})
        disk_ok = bool(self.devs and self.devs.get("data") and (rec.get("disk") or {}).get(self.devs["data"]))
        net_ok = self.iface in (rec.get("net") or {}) and "OutSegs" in (rec.get("tcp") or {})
        return [a if cpu_ok else AGE_ABSENT, a if mem_ok else AGE_ABSENT, a if disk_ok else AGE_ABSENT, a if net_ok else AGE_ABSENT]

    def _assemble(self, s: int, reason: str) -> None:
        """Called under lock2: complete the boundary record, build the interval against the previous boundary, encode
        and send the signature and the links, write the record."""
        p = self.pending
        if p is None or p["s"] != s:
            return
        self.pending = None
        if p["timer"] is not None:
            p["timer"].cancel()
        rec = p["rec"]
        t_now = time.time()
        w = self.work.pop(s, None)
        if w is not None:
            counters, t_recv, late_ms = w
            rec["jmx"] = dict(counters)
            rec["hook"] = {"late_ms": round(late_ms, 1), "absent": False, "deadline_ms": int(self.deadline_s * 1000)}
        else:
            rec["jmx"] = {}
            rec["hook"] = {"late_ms": None, "absent": True, "deadline_ms": int(self.deadline_s * 1000), "reason": reason}
            self.hook_absent += 1
            self.absent_s[s] = True
            for old in [x for x in self.absent_s if x < s - 100 * self.interval]:
                self.absent_s.pop(old, None)
        cur = flatten(rec, self.devs, self.iface)
        cur_ss = ss_per_peer(rec.get("ss"), int(self.cfg["internode_port"]), self.own_ips) if rec.get("ss") is not None else None
        if self.prev_row is not None:
            iv = interval(self.prev_row, cur, self.clk_tck)
            q = quantities(iv)
            if not iv["ok"]:
                q = [NAN] * 14
                self.invalid_intervals += 1
            ages = self._ages(rec, t_now)
            dtms = dt_ms(iv["dt"])
            sig = encode_signature(stamp_of(s), dtms, ages, q)
            fields = {FIELDS[i]: (None if q[i] != q[i] else q[i]) for i in range(14)}
            msg = {"k": "sig", "s": s, "g": iv["g"], "b64": b64(sig), "dt_ms": dtms, "ages": ages, "fields": fields, "valid": iv["ok"],
                   "req_absent": q[0] != q[0], "hook": rec["hook"]}
            self.last_sig = msg
            self.signatures += 1
            self.last_assembled_s, self.last_assembled_t = s, t_now
            self.hook.send(msg)
            if cur_ss is not None and self.prev_ss is not None:
                links = link_rows(self.prev_ss, cur_ss)
                lmsg = {"k": "links", "s": s, "g": iv["g"], "links": links}
                self.last_links = links
                self.hook.send(lmsg)
        else:
            self.last_assembled_s, self.last_assembled_t = s, t_now
        self.prev_row, self.prev_s = cur, s
        if cur_ss is not None:
            self.prev_ss = cur_ss
        self.write(rec)

    # ---------------------------------------------------------------- status
    def status(self) -> dict:
        st = super().status()
        st.update({"version": VERSION, "hook": {"connected": self.hook.connected(), "connections": self.hook_connects,
                                                "refused": self.hook.refused, "late": self.hook_late, "absent": self.hook_absent,
                                                "deadline_ms": int(self.deadline_s * 1000), "hello": self.hello},
                   "signatures": self.signatures, "invalid_intervals": self.invalid_intervals,
                   "last_sig": self.last_sig, "last_links": self.last_links, "own_ips": sorted(self.own_ips)})
        return st

    def health(self) -> dict:
        now = time.time()
        fresh = self.last_assembled_t is not None and now - self.last_assembled_t < 2.5 * self.interval
        return {"ok": bool(self.pid is not None and (fresh or self.records < 2 * self.interval)), "node": self.cfg["host"],
                "version": VERSION, "pid": self.pid, "records": self.records, "last": self.last,
                "writers": {"raw": {"dropped": self.raw_dropped, "file": self.fname}},
                "hook_late": self.hook_late, "hook_absent": self.hook_absent, "hook_connected": self.hook.connected(),
                "signatures": self.signatures, "errors": dict(self.errors)}


def serve_http(agent: Agent, bind: str, port: int) -> ThreadingHTTPServer:
    if bind in ("0.0.0.0", "::", "", "*"):
        raise ValueError("the agent's HTTP port binds to the internode address only, never 0.0.0.0 (SPEC 1.2)")

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def do_GET(self):  # noqa: N802
            u = urlparse(self.path)
            if u.path == "/metrics":
                body = agent.signals.metrics()
            elif u.path == "/health":
                body = agent.health()
            elif u.path == "/status":
                body = {"agent": agent.status(), "adapter": agent.adapter_status}
            elif u.path == "/recent":
                q = parse_qs(u.query)
                body = agent.recent_records(int(q.get("seconds", ["600"])[0]))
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

    srv = ThreadingHTTPServer((bind, int(port)), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True, name="sigphi-http").start()
    return srv


def resolve_bind(cfg: dict):
    b = cfg.get("bind", "auto")
    if b == "auto":
        ip = iface_ipv4(cfg["iface"])
        if not ip:
            raise ValueError(f"no IPv4 address on {cfg['iface']!r} to bind the HTTP port to; set bind explicitly")
        return ip
    return b


def run(cfg: dict, seconds: int | None = None) -> Agent:
    agent = Agent(cfg)
    agent.recover_parts()
    agent.devs = agent.find_devices()
    agent.hook.start()
    srv = serve_http(agent, resolve_bind(cfg), int(cfg["port"])) if cfg.get("http") else None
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
            rec = agent.sample(next_s)
            agent.signals.update(rec, (agent.devs or {}).get("data"), rec["t"])
            if next_s % agent.interval == 0:
                agent.on_boundary(rec)
            else:
                agent.write(rec)
            next_s += 1
            if time.time() > next_s + 1:          # fell behind: skip ahead, never burst
                agent._err("late")
                next_s = math.floor(time.time()) + 1
            if end is not None and next_s >= end:
                break
    finally:
        with agent.lock2:
            if agent.pending is not None:
                agent._assemble(agent.pending["s"], "shutdown")
        agent.close()
        agent.hook.close()
        if srv:
            srv.shutdown()
    return agent


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="/etc/sigphi/agent.json")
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
