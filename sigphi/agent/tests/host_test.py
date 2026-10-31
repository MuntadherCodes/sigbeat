#!/usr/bin/env python3
"""SPEC.md 7.3, second half: on this machine, for 30 minutes, the original kt_collector and the agent run side by side
against the real /proc with a real Java process as the host (a tiny class named org.apache.cassandra.service.CassandraDaemon,
so the collector's cmdline scan finds it; the agent gets the PID from the stub host's hello). A stub host connects to
the hook and sends `work` with synthetic cumulative counters within 50 ms of every boundary. Afterwards the two raw
record streams are compared boundary by boundary: identical PID, devices and ok; counter deltas equal within the
activity of one second (reported, not asserted). Writes <out>/report.md, report.json, sigs.jsonl.

    killtest/.venv/bin/python sigphi/agent/tests/host_test.py --seconds 1800 --out sigphi/tests/out/agent-host-test
"""
import argparse
import glob
import json
import math
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "killtest"))
sys.path.insert(0, os.path.join(ROOT, "sigphi", "agent"))

JAVA_SRC = """
package org.apache.cassandra.service;
public class CassandraDaemon {
    static volatile long sink;
    public static void main(String[] a) throws Exception {
        long end = System.currentTimeMillis() + Long.parseLong(a[0]) * 1000L;
        String[] names = {"ReadStage-1", "MutationStage-1", "CompactionExecutor:1", "GossipStage:1", "Native-Transport-Requests-1"};
        for (String n : names) {
            Thread t = new Thread(() -> {
                java.util.Random r = new java.util.Random();
                while (System.currentTimeMillis() < end) {
                    byte[] b = new byte[256 * 1024];
                    for (int i = 0; i < b.length; i += 4096) b[i] = (byte) r.nextInt();
                    sink += b[r.nextInt(b.length)];
                    try { Thread.sleep(20 + r.nextInt(60)); } catch (InterruptedException e) { return; }
                }
            }, n);
            t.setDaemon(true);
            t.start();
        }
        while (System.currentTimeMillis() < end) Thread.sleep(500);
    }
}
"""


def build_java(tmp):
    d = os.path.join(tmp, "org", "apache", "cassandra", "service")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "CassandraDaemon.java"), "w") as f:
        f.write(JAVA_SRC)
    subprocess.run(["javac", "-d", tmp, os.path.join(d, "CassandraDaemon.java")], check=True)


def counters(k):
    return {"tbl_read_count": 10_000 + 2000 * k, "tbl_write_count": 20_000 + 1000 * k, "cr_read_count": 5_000 + 500 * k,
            "cr_write_count": 7_000 + 700 * k, "cp_bytes": 1_000_000 * k, "cp_completed": k, "tp_read_completed": 2000 * k,
            "tp_mutation_completed": 1000 * k}


class StubHost(threading.Thread):
    def __init__(self, port, pid, sig_path, stop):
        super().__init__(daemon=True)
        self.port, self.pid, self.sig_path, self.stop = port, pid, sig_path, stop
        self.sent = 0
        self.received = {"sig": 0, "links": 0}
        self.late_ms = []
        self.errors = 0

    def run(self):
        sock = None
        for _ in range(100):
            try:
                sock = socket.create_connection(("127.0.0.1", self.port), timeout=5)
                break
            except OSError:
                time.sleep(0.2)
        if sock is None:
            self.errors += 1
            return
        sock.sendall((json.dumps({"k": "hello", "host": "cassandra", "pid": self.pid, "version": "host-test", "keyspace": "keyspace1", "table": "standard1"}) + "\n").encode())
        sock.settimeout(0.2)
        buf = b""
        k = 0
        next_s = (int(time.time()) // 10 + 1) * 10
        with open(self.sig_path, "w") as out:
            while not self.stop.is_set():
                now = time.time()
                if now >= next_s + 0.05:
                    msg = {"k": "work", "s": next_s, "t": round(now, 3), **counters(k)}
                    try:
                        sock.sendall((json.dumps(msg) + "\n").encode())
                        self.sent += 1
                    except OSError:
                        self.errors += 1
                    k += 1
                    next_s += 10
                try:
                    d = sock.recv(65536)
                    if not d:
                        break
                    buf += d
                except socket.timeout:
                    pass
                except OSError:
                    break
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    try:
                        m = json.loads(line)
                    except ValueError:
                        continue
                    kind = m.get("k")
                    if kind in self.received:
                        self.received[kind] += 1
                    if kind == "sig" and m.get("hook", {}).get("late_ms") is not None:
                        self.late_ms.append(m["hook"]["late_ms"])
                    out.write(json.dumps(m) + "\n")
                    out.flush()
        try:
            sock.close()
        except OSError:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=1800)
    ap.add_argument("--out", default=os.path.join(ROOT, "sigphi", "tests", "out", "agent-host-test"))
    ap.add_argument("--iface", default="eth0")
    ap.add_argument("--data-dm", default="loop0")
    ap.add_argument("--hook-port", type=int, default=19116)
    ap.add_argument("--http-port", type=int, default=19114)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="sigphi-host-")
    build_java(tmp)
    java = subprocess.Popen(["java", "-Xmx256m", "-cp", tmp, "org.apache.cassandra.service.CassandraDaemon", str(a.seconds + 120)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    base = {"iface": a.iface, "data_dir": "/", "data_dm": a.data_dm, "cassandra_unit": "", "jolokia_url": "http://127.0.0.1:1/jolokia/",
            "http": False, "arm": "host-test"}
    cfg_c = dict(base, host="colA", out_dir=os.path.join(a.out, "raw-collector"))
    cfg_a = dict(base, host="agtB", out_dir=os.path.join(a.out, "raw-agent"), jolokia_url="", http=True, bind="127.0.0.1", port=a.http_port,
                 hook_bind="127.0.0.1", hook_port=a.hook_port, hook_deadline_ms=3000)
    pc, pa = os.path.join(tmp, "collector.json"), os.path.join(tmp, "agent.json")
    json.dump(cfg_c, open(pc, "w")); json.dump(cfg_a, open(pa, "w"))
    t0 = time.time()
    col = subprocess.Popen([sys.executable, os.path.join(ROOT, "killtest", "node", "kt_collector.py"), "--config", pc, "--seconds", str(a.seconds)],
                           stdout=open(os.path.join(a.out, "collector.log"), "w"), stderr=subprocess.STDOUT)
    agt = subprocess.Popen([sys.executable, os.path.join(ROOT, "sigphi", "agent", "sigphi_agent.py"), "--config", pa, "--seconds", str(a.seconds)],
                           stdout=open(os.path.join(a.out, "agent.log"), "w"), stderr=subprocess.STDOUT)
    stop = threading.Event()
    host = StubHost(a.hook_port, java.pid, os.path.join(a.out, "sigs.jsonl"), stop)
    host.start()
    health_samples = []
    while col.poll() is None or agt.poll() is None:
        time.sleep(30)
        try:
            h = json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.http_port}/health", timeout=3))
            m = json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.http_port}/metrics", timeout=3))
            health_samples.append({"t": time.time(), "health": h, "metrics": m})
        except Exception:  # noqa: BLE001
            pass
        if time.time() - t0 > a.seconds + 120:
            break
    stop.set()
    for p in (col, agt):
        try:
            p.wait(timeout=30)
        except subprocess.TimeoutExpired:
            p.terminate()
    java.terminate()
    host.join(timeout=5)
    # ---------------------------------------------------------------- compare the two record streams
    from ktlib.analysis.ingest import load_node_records, records_to_intervals
    fc = sorted(glob.glob(os.path.join(cfg_c["out_dir"], "*.jsonl.gz")))
    fa = sorted(glob.glob(os.path.join(cfg_a["out_dir"], "*.jsonl.gz")))
    hc, rc = load_node_records(fc)
    ha, ra = load_node_records(fa)
    dc = records_to_intervals(rc, hc, "colA", a.iface)
    da = records_to_intervals(ra, ha, "agtB", a.iface)
    dc = dc.set_index("g"); da = da.set_index("g")
    common = sorted(set(dc.index) & set(da.index))
    rep = {"seconds": a.seconds, "java_pid": java.pid, "iface": a.iface, "data_dm": a.data_dm,
           "boundaries": {"collector": int(len(rc)), "agent": int(len(ra))}, "intervals": {"collector": int(len(dc)), "agent": int(len(da)), "common": len(common)},
           "host": {"work_sent": host.sent, "sig_received": host.received["sig"], "links_received": host.received["links"], "errors": host.errors,
                    "late_ms": {"n": len(host.late_ms), "median": (sorted(host.late_ms)[len(host.late_ms) // 2] if host.late_ms else None),
                                "p99": (sorted(host.late_ms)[int(0.99 * (len(host.late_ms) - 1))] if host.late_ms else None), "max": (max(host.late_ms) if host.late_ms else None)}},
           "health_last": health_samples[-1]["health"] if health_samples else None, "metrics_last": health_samples[-1]["metrics"] if health_samples else None}
    pid_c = {r["s"]: r.get("pid") for r in rc}; pid_a = {r["s"]: r.get("pid") for r in ra}
    common_s = sorted(set(pid_c) & set(pid_a))
    pid_same = int(sum(1 for s_ in common_s if pid_c[s_] == pid_a[s_] == java.pid))
    dev_same = int(sum(1 for r in ra if r.get("_devices") == (hc.get("devices"))))
    ok_same = int(sum(1 for g in common if bool(dc.loc[g, "ok"]) == bool(da.loc[g, "ok"])))
    rep["identical"] = {"pid": f"{pid_same}/{len(common_s)} boundaries (= the Java PID)", "dev": f"{dev_same}/{len(ra)} agent boundaries carry the collector's devices", "ok": f"{ok_same}/{len(common)}",
                        "ok_true": int(sum(bool(x) for x in da.loc[common, "ok"])), "dt_max_abs_diff_s": float(max(abs(dc.loc[g, "dt"] - da.loc[g, "dt"]) for g in common)) if common else None,
                        "devices_collector": hc.get("devices"), "devices_agent": ha.get("devices")}
    cols = [c for c in dc.columns if c.startswith("d_") and not c.startswith("d_j_") and not c.startswith("d_self_") and c in da.columns]   # d_self_*: each process's own CPU
    per = []
    for c in cols:
        x = dc.loc[common, c].astype(float).to_numpy(); y = da.loc[common, c].astype(float).to_numpy()
        import numpy as np
        fin = np.isfinite(x) & np.isfinite(y)
        if not fin.any():
            per.append({"column": c, "n": 0}); continue
        diff = np.abs(x[fin] - y[fin])
        rate = np.abs(x[fin]) / 10.0                      # one second of the collector's own activity
        within = np.mean(diff <= np.maximum(rate, 1.0))
        per.append({"column": c, "n": int(fin.sum()), "equal_share": float(np.mean(diff == 0)), "max_abs_diff": float(diff.max()),
                    "max_diff_over_one_second_activity": float(np.max(diff / np.maximum(rate, 1.0))), "within_one_second_share": float(within),
                    "nan_mismatch": int(np.sum(np.isfinite(x) != np.isfinite(y)))})
    rep["counters"] = per
    # req from the agent's own records: 4,200 per interval once the stub host is on (the collector had no Jolokia)
    if all(c in da.columns for c in ("d_j_tbl_read_count", "d_j_tbl_write_count", "d_j_cr_read_count", "d_j_cr_write_count")):
        req = (da["d_j_tbl_read_count"] + da["d_j_tbl_write_count"] + da["d_j_cr_read_count"] + da["d_j_cr_write_count"])
        rep["agent_req"] = {"present": int(req.notna().sum()), "absent": int(req.isna().sum()), "equal_4200": int((req == 4200).sum())}
    json.dump(rep, open(os.path.join(a.out, "report.json"), "w"), indent=1, default=str)
    lines = [f"# Agent against kt_collector on this machine, {a.seconds} s, real Java host (PID {java.pid})\n",
             f"Boundaries: collector {rep['boundaries']['collector']}, agent {rep['boundaries']['agent']}; intervals in common {len(common)}.",
             f"Identical: pid {rep['identical']['pid']}, devices {rep['identical']['dev']}, ok {rep['identical']['ok']} (ok true: {rep['identical']['ok_true']}); "
             f"largest |dt difference| {rep['identical']['dt_max_abs_diff_s']} s.",
             f"Hook: work sent {host.sent}, sig received {host.received['sig']}, links {host.received['links']}, errors {host.errors}; "
             f"late_ms median {rep['host']['late_ms']['median']}, p99 {rep['host']['late_ms']['p99']}, max {rep['host']['late_ms']['max']}.",
             f"Agent req: {rep.get('agent_req')}", f"Health (last): {rep['health_last']}", f"Metrics (last): {rep['metrics_last']}", "",
             "| counter | n | share exactly equal | max abs diff | max diff / one second of activity | share within one second's activity | NaN mismatches |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for p in per:
        if p["n"] == 0:
            lines.append(f"| {p['column']} | 0 | | | | | |"); continue
        lines.append(f"| {p['column']} | {p['n']} | {100 * p['equal_share']:.1f} % | {p['max_abs_diff']:.3g} | {p['max_diff_over_one_second_activity']:.3g} | {100 * p['within_one_second_share']:.1f} % | {p['nan_mismatch']} |")
    open(os.path.join(a.out, "report.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
