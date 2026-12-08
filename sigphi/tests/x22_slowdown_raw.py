#!/usr/bin/env python3
"""EXPLORE-22 (killtest/results/confirm/explore/PLAN-21-22.md §8, with the readings of its §12, the author's note 1
(§13) and the readings of killtest/results/confirm/LOG.md, 2026-12-08, "x22_slowdown_raw.py committed"): slowed
resources read passively, on the raw 1-s records. Exploratory, decides nothing, changes no outcome of §5. ktlib, the
stage files, the configs, both archives and the earlier scripts are read only; ktlib and x21_slowdown.py are called,
never edited.

    P=killtest/.venv/bin/python; X=sigphi/tests/x22_slowdown_raw.py; O=sigphi/tests/out/explore-22
    $P $X selftest                                                     # window and link-rebuild code on made-up records
    --- part 1, the builder ---
    $P $X build --archive confirm --arm dedicated --node d01 --tag ref|rest --out $O   # one node's tables (npz)
    --- part 2, the analysis ---
    $P $X replicate --archive ... --arm ... --tags ref[,rest] --out $O # PLAN §8 item 2
    $P $X finer     --archive ... --arm ... --out $O [--dry]           # §8 item 3: windows of 1, 2, 5 (and 10) s, D-S and N-L
    $P $X retrans   --archive ... --arm ... --out $O [--dry]           # §8 item 4 and note 1 point 3 d
    $P $X conn      --archive ... --arm ... --out $O [--dry]           # §8 item 5 and note 1 point 3 b
    $P $X real      --archive confirm --arm dedicated --out $O [--dry] # note 1 point 3 a (interval and link tables only)
    $P $X loud      --archive confirm --arm dedicated --out $O [--dry] # note 1 point 3 c
    $P $X d04       --out $O [--dry]                                   # note 1 point 3 e
    $P $X report    --out $O                                           # the committed tables

--dry is a crash test before the script is committed: the reference days stand in for the judged days, and the
episodes are moved back onto a reference day. It reads no judged day and no fault day.

The builder keeps, per record: s, t, pid, whether it is a boundary record, whether it holds a socket list, the disk
rows of dm-0 (the data device), loop0 (its slave) and vda (reads, sectors read, ms reading, writes, sectors written,
ms writing), tcp (OutSegs, RetransSegs, InSegs) and the nine counters of tcpx. From the socket lists of the boundary
records it keeps, per pair of successive lists and per outgoing internode connection of the later list: peer, ports,
whether the connection is in both lists with counters that did not fall, its retransmitted segments and segments sent
between the two, and rtt, rttvar and minrtt at the later list.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import shutil
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import x21_slowdown as X  # noqa: E402  (called, never edited; it puts killtest/ on the path)
from ktlib import config as KC  # noqa: E402
from ktlib.analysis import ingest as ING  # noqa: E402
from ktlib.analysis import stages as S  # noqa: E402

ROOT, KT, EXPL = X.ROOT, X.KT, X.EXPL
ARCHIVES = {k: dict(v) for k, v in X.ARCHIVES.items()}
for _k, _d in (("confirm", "confirm"), ("killtest", "killtest")):
    ARCHIVES[_k].update(raw=os.path.join(KT, "results", _d, "raw"), hosts=os.path.join(KT, "results", _d, "hosts.json"))
X21_OUT = os.path.join(ROOT, "sigphi", "tests", "out", "explore-21")     # session 1's reference constants

DISK6 = ["reads", "rsect", "rms", "writes", "wsect", "wms"]              # diskstats fields 0, 2, 3, 4, 6, 7 after the name
DISK_IDX = [0, 2, 3, 4, 6, 7]
DEVS = ["dm", "sl", "vda"]                                               # the data device, its slave (loop0), the root disk
TCP3 = ["OutSegs", "RetransSegs", "InSegs"]
TCPX9 = ["TCPTimeouts", "TCPLostRetransmit", "TCPSynRetrans", "ListenDrops", "ListenOverflows", "TCPBacklogDrop",
         "TCPLossProbes", "TCPFastRetrans", "TCPSlowStartRetrans"]
COUNTERS = [f"{d}_{c}" for d in DEVS for c in DISK6] + TCP3 + TCPX9
COLS = ["s", "t", "pid", "bnd", "has_ss", "dev"] + COUNTERS
CI = {c: i for i, c in enumerate(COLS)}
JCOLS = ["g", "s0", "s1", "t0", "t1", "peer", "lport", "rport", "common", "dr", "ds", "rtt", "rttvar", "minrtt"]
JI = {c: i for i, c in enumerate(JCOLS)}
WIDTHS = [1, 2, 5, 10]
FINER = {"D-S": 2.0, "N-L": 0.2}                                         # the primary levels (§4); 2 consecutive windows
MIN_PER_S = {"D-S": 100.0, "N-L": 500.0}                                 # minimums per second of window (§8 item 3)
KINDS = ["TCPLossProbes", "TCPFastRetrans", "TCPSlowStartRetrans", "TCPTimeouts", "TCPSynRetrans", "TCPLostRetransmit"]
FORMS = {"min": "rtt_min", "minrtt": "minrtt_min"}                       # §8 item 5; note 1 point 3 b
LAT = {"local_read": ("d_j_tbl_read_total_us", "d_j_tbl_read_count"), "coord_read": ("d_j_cr_read_total_us", "d_j_cr_read_count"),
       "coord_write": ("d_j_cr_write_total_us", "d_j_cr_write_count")}
REAL_RULES = ["D-S", "D-A", "N-P", "N-PA"]
N_RANDOM, LOOKBACK, LOOKBACK_MIN = 1000, 60, 10
usage, wjson, utc = X.usage, X.wjson, X.utc


def tags_days(a: dict) -> dict:
    return {"ref": list(a["ref"]), "rest": sorted(set(a["judged"] + [a["fault_day"]]))}


def cfg_seed(cfg) -> int:
    """The seed of the config (analysis ... detection.seed), found by walking the config."""
    found = []

    def walk(o, path):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "seed" and isinstance(v, int):
                    found.append((path, v))
                walk(v, path + [k])
    walk(cfg, [])
    det = [v for p, v in found if p and p[-1] == "detection"]
    if not det:
        raise SystemExit("no detection.seed in the config")
    return int(det[0])


# ============================================================================================ part 1: the builder
def flat(r: dict, devices: dict, devkey: dict) -> list:
    nan = float("nan")
    disk = r.get("disk") or {}
    data = (devices or {}).get("data")
    slaves = (devices or {}).get("slaves") or []
    key = (data, slaves[0] if slaves else None)
    if key not in devkey:
        devkey[key] = len(devkey)
    row = [r.get("s", nan), r.get("t", nan), r.get("pid") if r.get("pid") is not None else nan,
           1.0 if ("thr" in r or "jmx" in r) else 0.0, 1.0 if r.get("ss") is not None else 0.0, float(devkey[key])]
    for name in (key[0], key[1], "vda"):
        v = disk.get(name) if name else None
        row += [v[i] if v and i < len(v) else nan for i in DISK_IDX]
    tcp, tcpx = r.get("tcp") or {}, r.get("tcpx") or {}
    row += [tcp.get(k, nan) for k in TCP3] + [tcpx.get(k, nan) for k in TCPX9]
    return [nan if v is None else v for v in row]


def snapshot(r: dict, monitor: str, ip_to_node: dict, port: int = 7000) -> dict:
    """The outgoing internode sockets of one socket list, per peer, as ingest.link_intervals selects and keys them."""
    per = {}
    for sock in r["ss"]:
        peer = ip_to_node.get(sock.get("peer"))
        if peer is None or peer == monitor:
            continue
        if not (sock.get("dir") == "out" or sock.get("rport") == port):
            continue
        per.setdefault(peer, {})[(sock.get("lport"), sock.get("rport"))] = (
            sock.get("retrans", 0) or 0, sock.get("segs_out", 0) or 0, sock.get("rtt"), sock.get("rttvar"), sock.get("minrtt"))
    return per


def join_snaps(snaps: list, peers: list) -> np.ndarray:
    """Successive socket lists -> one row per (pair of lists, outgoing connection of the later list)."""
    nan = float("nan")
    pidx = {p: i for i, p in enumerate(peers)}
    rows = []
    for (s0, t0, a), (s1, t1, b) in zip(snaps, snaps[1:]):
        g = round(s0 / 10.0)
        for peer, d1 in b.items():
            d0 = a.get(peer) or {}
            for key, (rt1, so1, rtt, rttvar, minrtt) in d1.items():
                common, dr, ds = 0.0, nan, nan
                if key in d0:
                    rt0, so0 = d0[key][0], d0[key][1]
                    if rt1 >= rt0 and so1 >= so0:
                        common, dr, ds = 1.0, rt1 - rt0, so1 - so0
                rows.append([g, s0, s1, t0, t1, pidx[peer], key[0] if key[0] is not None else nan,
                             key[1] if key[1] is not None else nan, common, dr, ds,
                             nan if rtt is None else rtt, nan if rttvar is None else rttvar, nan if minrtt is None else minrtt])
    return np.asarray(rows, dtype=np.float64) if rows else np.zeros((0, len(JCOLS)))


def build_tables(files: list, tlo: float, thi: float, monitor: str, ip_to_node: dict, peers: list):
    parts, devkey, snaps = [], {}, []
    n_files = 0
    for p in sorted(files):
        fs = ING.file_start(p)
        if fs is not None and (fs > thi or fs + 2 * 3600 < tlo):
            continue
        n_files += 1
        devices, rows = None, []
        for r in ING.iter_records(p):
            if "hdr" in r:
                devices = r["hdr"].get("devices")
                continue
            t = r.get("t")
            if t is None or t < tlo or t > thi:
                continue
            rows.append(flat(r, devices, devkey))
            if ("thr" in r or "jmx" in r) and r.get("ss") is not None:      # as ingest: boundary records, any socket list
                snaps.append((r["s"], r["t"], snapshot(r, monitor, ip_to_node)))
        if rows:
            parts.append(np.asarray(rows, dtype=np.float64))
    A = np.concatenate(parts) if parts else np.zeros((0, len(COLS)))
    A = A[np.argsort(A[:, CI["t"]], kind="stable")]
    s = A[:, CI["s"]]
    keep = np.ones(len(A), bool)
    if len(A):                                                # one record per s, the last
        last = {}
        for i, v in enumerate(s):
            last[v] = i
        keep[:] = False
        keep[list(last.values())] = True
    n_dup = int((~keep).sum())
    A = A[keep]
    snaps.sort(key=lambda x: x[1])                            # as ingest.load_node_records sorts the boundary records
    J = join_snaps(snaps, peers)
    meta = {"files": n_files, "records": int(len(A)), "dropped_duplicates": n_dup, "socket_lists": len(snaps),
            "connection_rows": int(len(J)), "devices": {str(v): list(k) for k, v in devkey.items()},
            "t_first": float(A[0, CI["t"]]) if len(A) else None, "t_last": float(A[-1, CI["t"]]) if len(A) else None}
    return A, J, meta


def table_path(out: str, archive: str, node: str, tag: str) -> str:
    return os.path.join(out, "tables1s", archive, f"{node}-{tag}.npz")


def cmd_build(args):
    a = ARCHIVES[args.archive]
    cfg = KC.load(a["config"])
    assert args.node in cfg["arms"][args.arm]["nodes"], f"{args.node} is not in arm {args.arm}"
    days = tags_days(a)[args.tag]
    iv = ING.load_intervals(a["work"], args.node)
    iv = iv[iv["day"].isin(days)]
    tlo, thi = float(iv["t0"].min()) - 15.0, float(iv["t1"].max()) + 15.0
    hosts = json.load(open(a["hosts"]))
    peers = sorted(hosts)
    A, J, meta = build_tables(ING.node_files(a["raw"], args.node), tlo, thi, args.node, {ip: n for n, ip in hosts.items()}, peers)
    path = table_path(args.out, args.archive, args.node, args.tag)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    np.savez_compressed(path, A=A, J=J, cols=np.array(COLS), jcols=np.array(JCOLS), peers=np.array(peers))
    meta.update({"archive": args.archive, "arm": args.arm, "node": args.node, "tag": args.tag, "days": days, "tlo": tlo,
                 "thi": thi, "bytes": os.path.getsize(path), **usage()})
    wjson(path[:-4] + ".json", meta)
    print(f"build {args.archive}/{args.node}-{args.tag}: days {days}, {meta['files']} files, {meta['records']} records, "
          f"{meta['socket_lists']} socket lists, {meta['bytes'] / 1e6:.1f} MB, {meta['run_s']} s, peak {meta['peak_rss_mb']} MB")


# ============================================================================================ part 2: the analysis
class Table1s:
    """A node's 1-s table (present records sorted by t, one per s) laid dense on the second s, and its connection rows."""

    def __init__(self, out: str, archive: str, node: str, tags: list):
        As, Js = [], []
        for tag in tags:
            z = np.load(table_path(out, archive, node, tag), allow_pickle=False)
            assert [str(c) for c in z["cols"]] == COLS and [str(c) for c in z["jcols"]] == JCOLS, "built by another version"
            As.append(z["A"]); Js.append(z["J"])
            self.peers = [str(p) for p in z["peers"]]
        A = np.concatenate(As)
        A = A[np.argsort(A[:, CI["t"]], kind="stable")]
        _, last = np.unique(A[::-1, CI["s"]], return_index=True)          # one record per s, the last
        self.A = A[np.sort(len(A) - 1 - last)]
        J = np.concatenate(Js)
        self.J = pd.DataFrame(J, columns=JCOLS).drop_duplicates(subset=["s0", "s1", "peer", "lport", "rport"], keep="last")
        self.J["target"] = np.array(self.peers, dtype=object)[self.J["peer"].to_numpy(int)]
        self.J["g"] = self.J["g"].astype(np.int64)
        s = self.A[:, CI["s"]].astype(np.int64)
        self.s_lo, self.s_hi = int(s.min()), int(s.max())
        self.n = self.s_hi - self.s_lo + 1
        self.pos = s - self.s_lo
        self._dense = {}

    def dense(self, c):
        if c not in self._dense:
            d = np.full(self.n, np.nan)
            d[self.pos] = self.A[:, CI[c]]
            self._dense[c] = d
        return self._dense[c]


def raw_intervals(T: Table1s) -> pd.DataFrame:
    """Boundary records -> one row per successive pair, as ingest.records_to_intervals builds the interval tables:
    g = round(s0 / 10), differences of the counters (a counter going back -> NaN)."""
    B = T.A[T.A[:, CI["bnd"]] == 1.0]
    out = {"g": np.round(B[:-1, CI["s"]] / 10.0), "r_s0": B[:-1, CI["s"]], "r_s1": B[1:, CI["s"]],
           "r_t0": B[:-1, CI["t"]], "r_t1": B[1:, CI["t"]]}
    for c in COUNTERS:
        d = B[1:, CI[c]] - B[:-1, CI[c]]
        out[f"r_d_{c}"] = np.where(d >= 0, d, np.nan)
    R = pd.DataFrame(out)
    return R.sort_values("r_t0").drop_duplicates(subset="g", keep="last").reset_index(drop=True)


def pair_table(J: pd.DataFrame) -> pd.DataFrame:
    """Connection rows -> one row per (target, g), as ingest.link_intervals builds a link row; beside its mean rtt the
    smallest rtt and the smallest minrtt among the connections that sent a segment, and their number."""
    J = J.sort_values(["t1"]).drop_duplicates(subset=["target", "g", "lport", "rport"], keep="last")
    com = J["common"].to_numpy() == 1.0
    sent = com & (J["ds"].to_numpy() > 0)
    rt = J["rtt"].to_numpy(float)
    f = pd.DataFrame({"target": J["target"].to_numpy(), "g": J["g"].to_numpy(), "t0": J["t0"].to_numpy(), "t1": J["t1"].to_numpy(),
                      "com": com.astype(float), "dr": np.where(com, J["dr"].to_numpy(float), 0.0),
                      "ds": np.where(com, J["ds"].to_numpy(float), 0.0),
                      "rtt_s": np.where(sent & np.isfinite(rt), rt, np.nan),
                      "minrtt_s": np.where(sent, J["minrtt"].to_numpy(float), np.nan), "sent": sent.astype(float),
                      "ds_sent": np.where(sent, J["ds"].to_numpy(float), 0.0)})
    gb = f.groupby(["target", "g"], sort=True)
    P = gb.agg(t0=("t0", "last"), t1=("t1", "last"), n_common=("com", "sum"), dr=("dr", "sum"), ds=("ds", "sum"),
               rtt_ms=("rtt_s", "mean"), rtt_min=("rtt_s", "min"), minrtt_min=("minrtt_s", "min"), n_sent=("sent", "sum"),
               n_conn=("com", "size"))
    P["d_retrans"] = np.where(P["n_common"] > 0, P["dr"], np.nan)
    P["d_segs"] = np.where(P["n_common"] > 0, P["ds"], np.nan)
    return P.drop(columns=["dr", "ds"])


_T, _P = {}, {}


def table_of(out, archive, node, tags) -> Table1s:
    k = (archive, node, tuple(tags))
    if k not in _T:
        _T[k] = Table1s(out, archive, node, tags)
    return _T[k]


def pairs_of(out, archive, node, tags) -> pd.DataFrame:
    k = (archive, node, tuple(tags))
    if k not in _P:
        _P[k] = pair_table(table_of(out, archive, node, tags).J)
    return _P[k]


class Setup:
    """What a stage reads: the days, the episodes and the output folder, in a full run or a dry run."""

    def __init__(self, args):
        self.archive, self.arm, self.dry = args.archive, args.arm, bool(getattr(args, "dry", False))
        self.a = ARCHIVES[self.archive]
        self.cfg = KC.load(self.a["config"])
        self.nodes = list(self.cfg["arms"][self.arm]["nodes"])
        self.base = args.out
        self.tags = ["ref"] if self.dry else ["ref", "rest"]
        self.judged = list(self.a["ref"]) if self.dry else list(self.a["judged"])
        self.shift = (self.a["fault_day"] - self.a["ref"][-1]) if self.dry else 0
        self.fault_day = self.a["fault_day"] - self.shift
        eps = X.read_episodes(self.a, self.arm)
        self.eps = [dict(e, **{k: e[k] - 86400.0 * self.shift for k in ("baseline_start", "fault_start", "fault_end", "recovery_end")})
                    for e in eps]
        self.refs21 = X.load_refs(X21_OUT, self.archive, self.arm)
        self.out = os.path.join(args.out, f"{self.archive}-{self.arm}", ("dry-" if self.dry else "") + args.cmd)
        os.makedirs(self.out, exist_ok=True)
        self.days = sorted(set(self.a["ref"] + self.judged + [self.fault_day]))

    def key(self, ep):
        return {"archive": self.archive, "arm": self.arm, "n": ep["n"], "fault": ep["fault"], "level_pct": ep["level_pct"], "node": ep["node"]}

    def table(self, node) -> Table1s:
        return table_of(self.base, self.archive, node, self.tags)

    def pairs(self, node) -> pd.DataFrame:
        return pairs_of(self.base, self.archive, node, self.tags)


# ---------------------------------------------------------------------------------------------- replication
def cmd_replicate(args):
    """PLAN §8 item 2: the boundary pairs of the 1-s tables against the interval tables' six columns, and the link rows
    rebuilt from the socket lists against the link tables, on every row of the days built. Computes no measure."""
    a = ARCHIVES[args.archive]
    cfg = KC.load(a["config"])
    nodes = cfg["arms"][args.arm]["nodes"]
    tags = args.tags.split(",")
    days = sorted(set(sum((tags_days(a)[t] for t in tags), [])))
    res = {"archive": args.archive, "arm": args.arm, "tags": tags, "days": days, "nodes": {}, "ok": True}
    six = {"d_dm_reads": "r_d_dm_reads", "d_dm_writes": "r_d_dm_writes", "d_dm_rms": "r_d_dm_rms", "d_dm_wms": "r_d_dm_wms",
           "d_tcp_retrans": "r_d_RetransSegs", "d_tcp_outsegs": "r_d_OutSegs"}
    for n in nodes:
        T = table_of(args.out, args.archive, n, tags)
        iv = X.load_iv(a["work"], n, days)
        M = iv.merge(raw_intervals(T), on="g", how="left")
        q = {"rows": int(len(iv)), "rows_with_raw_pair": int(M["r_t0"].notna().sum()),
             "t_differ": int((M["r_t0"].notna() & ((M["r_t0"] != M["t0"]) | (M["r_t1"] != M["t1"]))).sum())}
        bad = 0
        for c, rc in six.items():
            tv, rv = X.num(M, c), M[rc].to_numpy(float)
            both_nan = np.isnan(tv) & np.isnan(rv)
            d = int((~both_nan & ~(tv == rv)).sum())
            q[f"{c}_differ"] = d
            q[f"{c}_compared"] = int(np.isfinite(tv).sum())
            bad += d
        # the 1-s differences summed over the seconds of an interval, where every second is present
        s0, s1 = M["r_s0"].to_numpy(float), M["r_s1"].to_numpy(float)
        full = np.isfinite(s0) & (s1 - s0 == 10)
        i0 = (s0[full] - T.s_lo).astype(np.int64)
        sums_bad = n_full = 0
        for c, rc in (("dm_reads", "d_dm_reads"), ("dm_rms", "d_dm_rms"), ("RetransSegs", "d_tcp_retrans"), ("OutSegs", "d_tcp_outsegs")):
            d = T.dense(c)
            step = np.diff(d)
            cs = np.concatenate(([0.0], np.nancumsum(step)))
            nn = np.concatenate(([0], np.cumsum(np.isnan(step))))
            every = (nn[i0 + 10] - nn[i0]) == 0
            tot = cs[i0 + 10] - cs[i0]
            tv = X.num(M, rc)[full]
            cmp_ = every & np.isfinite(tv) & (np.diff(d)[np.clip(i0, 0, len(step) - 1)] >= 0)
            mono = np.array([bool((step[k:k + 10] >= 0).all()) for k in i0[cmp_]]) if cmp_.any() else np.zeros(0, bool)
            idx = np.flatnonzero(cmp_)[mono]
            sums_bad += int((tot[idx] != tv[idx]).sum())
            n_full += int(len(idx))
        q["sum_of_1s_compared"], q["sum_of_1s_differ"] = n_full, sums_bad
        # link rows
        P = pairs_of(args.out, args.archive, n, tags)
        L, dup = X.load_lk(a["work"], n)
        gset = np.asarray(sorted(set(iv["g"].astype(np.int64))))
        L = L[np.isin(L.index.get_level_values(1), gset)]
        Pd = P[np.isin(P.index.get_level_values(1), gset)]
        both = L.join(Pd, how="outer", rsuffix="_raw", lsuffix="_tab")
        only_tab, only_raw = int(both["t1_raw"].isna().sum()), int(both["t1_tab"].isna().sum())
        B = both.dropna(subset=["t1_raw", "t1_tab"])
        ra, rb = B["rtt_ms_tab"].to_numpy(float), B["rtt_ms_raw"].to_numpy(float)
        with np.errstate(invalid="ignore"):
            rtt_bad = int((~((np.isnan(ra) & np.isnan(rb)) | (np.abs(ra - rb) <= 1e-9 * np.maximum(1.0, np.abs(ra))))).sum())

        def cnt_bad(c):
            x, y = B[f"{c}_tab"].to_numpy(float), B[f"{c}_raw"].to_numpy(float)
            return int((~((np.isnan(x) & np.isnan(y)) | (x == y))).sum())
        q.update({"link_rows_table": int(len(L)), "link_rows_rebuilt": int(len(Pd)), "link_only_in_table": only_tab,
                  "link_only_rebuilt": only_raw, "link_rtt_differ": rtt_bad, "link_retrans_differ": cnt_bad("d_retrans"),
                  "link_segs_differ": cnt_bad("d_segs"), "link_duplicates_table": dup,
                  "link_t_differ": int(((B["t0_tab"] != B["t0_raw"]) | (B["t1_tab"] != B["t1_raw"])).sum())})
        q["ok"] = bool(bad == 0 and sums_bad == 0 and q["rows_with_raw_pair"] == q["rows"] and q["t_differ"] == 0
                       and only_tab == 0 and only_raw == 0 and rtt_bad == 0 and q["link_retrans_differ"] == 0
                       and q["link_segs_differ"] == 0 and len(L) > 0 and n_full > 0)
        res["nodes"][n] = q
        res["ok"] = res["ok"] and q["ok"]
        print(n, json.dumps(X.clean(q)))
    res.update(usage())
    wjson(os.path.join(args.out, f"replication-{args.archive}-{args.arm}-{'+'.join(tags)}.json"), res)
    print("REPLICATION PASSED" if res["ok"] else "REPLICATION FAILED", usage())
    return 0 if res["ok"] else 1


# ---------------------------------------------------------------------------------------------- finer windows (§8 item 3)
def window_frame(T: Table1s, w: int, gflags: pd.DataFrame, Dstar: float) -> pd.DataFrame:
    """Windows of width w s: window k ends at the record with s = k w and begins at the record with s = k w - w, so it
    covers the records with s in (k w - w, k w]. Kept: the windows whose end second lies in a table row (any day read).
    Valid: both records present, the same pid and device, a length within 0.5 w to 1.5 w, and the window's minimum."""
    k = np.arange(-(-(T.s_lo + w) // w), T.s_hi // w + 1, dtype=np.int64)
    e = k * w - T.s_lo
    b = e - w
    F = gflags.reindex((k * w - 1) // 10)
    keep = F["day"].notna().to_numpy()
    k, e, b, F = k[keep], e[keep], b[keep], F[keep]
    D = T.dense
    t1, t0 = D("t")[e], D("t")[b]
    length = t1 - t0
    with np.errstate(invalid="ignore", divide="ignore"):
        base = np.isfinite(t1) & np.isfinite(t0) & (D("pid")[e] == D("pid")[b]) & (D("dev")[e] == D("dev")[b]) \
            & (length >= 0.5 * w) & (length <= 1.5 * w)

        def d(c):
            x = D(c)[e] - D(c)[b]
            return np.where(x >= 0, x, np.nan)
        ios = d("dm_reads") + d("dm_writes")
        DT = np.where(ios > 0, (d("dm_rms") + d("dm_wms")) / ios, np.nan)
        outs, retr = d("OutSegs"), d("RetransSegs")
        NL = np.where(outs > 0, 100.0 * retr / outs, np.nan)
    f = pd.DataFrame({"g": k, "t0": t0, "t1": t1, "day": F["day"].to_numpy(float), "level_pct": F["level_pct"].to_numpy(float),
                      "idle": F["idle"].to_numpy(bool), "in_repair": F["in_repair"].to_numpy(bool),
                      "transient": F["transient"].to_numpy(bool), "ios": ios, "outsegs": outs, "D-T": DT, "D-S": DT / Dstar, "N-L": NL})
    f["v_D-S"] = base & np.isfinite(f["D-S"].to_numpy(float)) & (ios >= MIN_PER_S["D-S"] * w)
    f["v_N-L"] = base & np.isfinite(NL) & (outs >= MIN_PER_S["N-L"] * w)
    f["base"] = base
    return f.reset_index(drop=True)


def gflags_of(iv: pd.DataFrame) -> pd.DataFrame:
    f = iv[["g", "day", "level_pct", "idle", "in_repair", "transient"]].copy()
    f["g"] = f["g"].astype(np.int64)
    for c in ("idle", "in_repair", "transient"):
        f[c] = f[c].astype(bool)
    return f.set_index("g")


def cmd_finer(args):
    U = Setup(args)
    det, counts, olist, matrix = [], [], [], []
    for n in U.nodes:
        iv = X.load_iv(U.a["work"], n, U.days)
        gf = gflags_of(iv)
        T = U.table(n)
        Dstar = float(U.refs21["D"][n]["D*"])
        for w in WIDTHS:
            F = window_frame(T, w, gf, Dstar)
            G = X.Grid(F)
            aside = ~(F["transient"].to_numpy(bool) | F["in_repair"].to_numpy(bool))
            for m, c in FINER.items():
                for ep in [e for e in U.eps if e["node"] == n]:
                    fs, fe = float(ep["fault_start"]), float(ep["fault_end"])
                    d = X.detect(G, m, c, 2, fs, fe)
                    d1 = X.detect(G, m, c, 1, fs, fe)
                    x, v, t0 = F[m].to_numpy(float), F[f"v_{m}"].to_numpy(bool), F["t0"].to_numpy(float)
                    kb = v & (t0 >= float(ep["baseline_start"])) & (t0 < fs)
                    k25 = v & (t0 >= fs + 60) & (t0 < min(fs + 300, fe))
                    kf = v & (t0 >= fs) & (t0 < fe)
                    det.append({**U.key(ep), "measure": m, "w": w, "c": c, "m": 2, **d, "first_window_at_level_s": d1["td_restart_s"],
                                "baseline": float(x[kb].mean()) if kb.any() else None, "mean_min2_5": float(x[k25].mean()) if k25.any() else None,
                                "valid_share_fault": float(kf.sum() / max(1, ((t0 >= fs) & (t0 < fe)).sum())),
                                "share_at_level_fault": float((x[kf] >= c).mean()) if kf.any() else None})
                for am, mask in ((False, None), (True, aside)):
                    val = G.value(m, mask)
                    os_ = X.onsets(G, m, c, 2, mask)
                    for gname, gd in (("judged", U.judged), ("reference", U.a["ref"])):
                        if U.dry and gname == "reference":
                            continue
                        mine = [o for o in os_ if o["day"] in gd]
                        nv = int((np.isfinite(val) & np.isin(G.day, gd)).sum())
                        nb = int((G._lay(F["base"].to_numpy(float), 0.0) > 0)[np.isin(G.day, gd)].sum())
                        counts.append({"archive": U.archive, "arm": U.arm, "group": gname, "node": n, "measure": m, "w": w,
                                       "set_aside": am, "onsets": len(mine), "valid_windows": nv, "windows": nb,
                                       "node_days": nv * w / 86400.0, "blind_share": 1.0 - nv / nb if nb else None,
                                       "by_day": json.dumps({str(d_): sum(1 for o in mine if o["day"] == d_) for d_ in gd})})
                        if not am and gname == "judged":
                            for o in mine:
                                r, r0 = F.iloc[int(G.row[o["k"]])], F.iloc[int(G.row[o["a"]])]
                                olist.append({"archive": U.archive, "arm": U.arm, "node": n, "measure": m, "w": w, "day": o["day"],
                                              "utc": utc(o["t_onset"]), "run_start_utc": utc(o["t_start"]),
                                              "length_s": int(o["length_s"] * w / 10), "peak": o["peak"], "level_pct": r["level_pct"],
                                              "idle": bool(r["idle"]), "in_repair": bool(r["in_repair"]), "transient": bool(r["transient"]),
                                              "work_first_window": float(r0["ios"] if m == "D-S" else r0["outsegs"])})
            del F, G
        print(f"finer {n}", usage(), flush=True)
    pd.DataFrame(det).to_csv(os.path.join(U.out, "detection.csv"), index=False)
    pd.DataFrame(counts).to_csv(os.path.join(U.out, "onset_counts.csv"), index=False)
    pd.DataFrame(olist, columns=["archive", "arm", "node", "measure", "w", "day", "utc", "run_start_utc", "length_s", "peak",
                                 "level_pct", "idle", "in_repair", "transient", "work_first_window"]
                 ).to_csv(os.path.join(U.out, "onsets.csv.gz"), index=False)
    wjson(os.path.join(U.out, "run.json"), {"archive": U.archive, "arm": U.arm, "dry": U.dry, "judged": U.judged, **usage()})
    print(f"finer {U.archive}/{U.arm} -> {U.out}", usage())


# ---------------------------------------------------------------------------------------------- what the retransmissions are (§8 item 4; note 1 d)
def kinds_frame(U: Setup, A: X.Arm, n: str, extra: pd.DataFrame) -> pd.DataFrame:
    """Node n's measured rows with the differences of the tcpx counters of the same boundary pair, N-F, and the
    outgoing bytes per second."""
    iv = A.iv[n].copy()
    R = raw_intervals(U.table(n))
    iv = iv.merge(R[["g"] + [f"r_d_{k}" for k in KINDS]], on="g", how="left")
    iv = iv.merge(extra, on="g", how="left")
    outs, retr = X.num(iv, "d_tcp_outsegs"), X.num(iv, "d_tcp_retrans")
    pr, sy = iv["r_d_TCPLossProbes"].to_numpy(float), iv["r_d_TCPSynRetrans"].to_numpy(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        iv["N-F"] = np.where(outs > 0, 100.0 * np.maximum(0.0, retr - pr - sy) / outs, np.nan)
        iv["tx_Bps"] = X.num(iv, "d_net_tx_bytes") / X.num(iv, "dt")
    iv["v_N-F"] = iv["v_N-L"].to_numpy(bool) & np.isfinite(iv["N-F"].to_numpy(float))
    return iv


def kind_sums(iv: pd.DataFrame, k: np.ndarray) -> dict:
    outs, retr = float(np.nansum(X.num(iv, "d_tcp_outsegs")[k])), float(np.nansum(X.num(iv, "d_tcp_retrans")[k]))
    r = {"intervals": int(k.sum()), "outsegs": outs, "retrans": retr, "NL_pct": 100 * retr / outs if outs else None}
    for kk in KINDS:
        v = float(np.nansum(iv[f"r_d_{kk}"].to_numpy(float)[k]))
        r[kk] = v
        r[f"{kk}_pct_of_segs"] = 100 * v / outs if outs else None
    r["probes_over_retrans"] = r["TCPLossProbes"] / retr if retr else None
    r["NF_pct"] = 100 * max(0.0, retr - r["TCPLossProbes"] - r["TCPSynRetrans"]) / outs if outs else None
    r["tx_Bps_median"] = float(np.nanmedian(iv["tx_Bps"].to_numpy(float)[k])) if k.any() else None
    return r


def cmd_retrans(args):
    U = Setup(args)
    A = X.Arm(U.archive, U.arm, U.days, U.refs21)
    FR = {}
    for n in U.nodes:
        full = ING.load_intervals(U.a["work"], n)
        full = full[full["day"].isin(U.days)].sort_values("t0").drop_duplicates(subset="g", keep="last")
        FR[n] = kinds_frame(U, A, n, full[["g", "d_net_tx_bytes"]])
    levels, eprows, det, counts, olist, rep, per_onset = [], [], [], [], [], [], []
    pooled = {}
    for n in U.nodes:
        iv = FR[n]
        G = X.Grid(iv)
        v = iv["v_N-L"].to_numpy(bool) & iv[[f"r_d_{k}" for k in KINDS]].notna().all(axis=1).to_numpy()
        dd, lv, idle = iv["day"].to_numpy(float), iv["level_pct"].to_numpy(float), iv["idle"].astype(bool).to_numpy()
        rp, tr = iv["in_repair"].astype(bool).to_numpy(), iv["transient"].astype(bool).to_numpy()
        j = np.isin(dd, U.judged) & v
        cells = [("idle", j & idle)] + [(f"{int(L)}", j & ~idle & (lv == L)) for L in sorted(set(lv[j & ~idle & np.isfinite(lv)]))] + [("all", j)]
        cells += [("in_repair", j & rp), ("not in_repair, level 50", j & ~rp & ~idle & (lv == 50)), ("transient", j & tr),
                  ("neither flag", j & ~rp & ~tr)]
        for name, k in cells:
            if k.any():
                levels.append({"archive": U.archive, "arm": U.arm, "node": n, "cell": name, **kind_sums(iv, k)})
                pooled.setdefault(name, []).append((n, k))
        for ep in [e for e in U.eps if e["node"] == n]:
            W = X.windows(ep, U.cfg)
            t0 = iv["t0"].to_numpy(float)
            kb, kf = S._in(t0, W["base"]) & v, S._in(t0, W["shift"]) & v
            b, f = kind_sums(iv, kb), kind_sums(iv, kf)
            x, vf = iv["N-F"].to_numpy(float), iv["v_N-F"].to_numpy(bool)
            nb, nf_ = S._in(t0, W["base"]) & vf, S._in(t0, W["shift"]) & vf
            row = {**U.key(ep), "NF_base": float(x[nb].mean()) if nb.any() else None, "NF_min2_5": float(x[nf_].mean()) if nf_.any() else None}
            row["NF_rise"] = None if row["NF_base"] is None or row["NF_min2_5"] is None else row["NF_min2_5"] - row["NF_base"]
            for kk in ["NL_pct", "NF_pct", "probes_over_retrans"] + [f"{q}_pct_of_segs" for q in KINDS]:
                row[f"{kk}_base"], row[f"{kk}_fault"] = b[kk], f[kk]
            eprows.append(row)
            for m in ("N-L", "N-F"):
                det.append({**U.key(ep), "measure": m, **X.detect(G, m, 0.2, 2, W["fs"], W["fe"])})
        aside = ~(rp | tr)
        for m in ("N-L", "N-F"):
            for am, mask in ((False, None), (True, aside)):
                os_ = X.onsets(G, m, 0.2, 2, mask)
                for gname, gd in (("judged", U.judged), ("reference", U.a["ref"])):
                    mine = [o for o in os_ if o["day"] in gd]
                    nv = int((np.isfinite(G.value(m, mask)) & np.isin(G.day, gd)).sum())
                    counts.append({"archive": U.archive, "arm": U.arm, "group": gname, "node": n, "measure": m, "set_aside": am,
                                   "onsets": len(mine), "valid": nv, "node_days": nv / 8640.0})
                    if not am and gname == "judged" and m == "N-F":
                        for o in mine:
                            r = iv.iloc[int(G.row[o["k"]])]
                            olist.append({"archive": U.archive, "arm": U.arm, "node": n, "measure": m, "day": o["day"], "utc": utc(o["t_onset"]),
                                          "length_s": o["length_s"], "peak": o["peak"], "level_pct": r["level_pct"],
                                          "in_repair": bool(r["in_repair"]), "transient": bool(r["transient"])})
        # note 1 point 3 d: the judged-day onsets of N-L and N-O one by one
        for m in ("N-L", "N-O"):
            for o in [o for o in X.onsets(G, m, 0.2, 2) if o["day"] in U.judged]:
                rows = G.row[o["a"]:o["b"]]
                k = np.zeros(len(iv), bool)
                k[rows[rows >= 0]] = True
                r = iv.iloc[int(G.row[o["k"]])]
                L = r["level_pct"]
                cmp_ = np.isin(dd, U.judged) & ~rp & ~idle & (lv == L) & iv["ok"].astype(bool).to_numpy()
                ks = kind_sums(iv, k)
                per_onset.append({"archive": U.archive, "arm": U.arm, "node": n, "measure": m, "utc": utc(o["t_onset"]),
                                  "run_start_utc": utc(o["t_start"]), "length_s": o["length_s"], "peak": o["peak"], "level_pct": L,
                                  "in_repair": bool(r["in_repair"]), "transient": bool(r["transient"]), **ks,
                                  "NO_pct": 100 * float(np.nansum(iv["N-O"].to_numpy(float)[k] * iv["segs_own"].to_numpy(float)[k]))
                                  / float(np.nansum(iv["segs_own"].to_numpy(float)[k])) if np.nansum(iv["segs_own"].to_numpy(float)[k]) else None,
                                  "segs_own": float(np.nansum(iv["segs_own"].to_numpy(float)[k])),
                                  "tx_Bps_same_level_outside_repair_median": float(np.nanmedian(iv["tx_Bps"].to_numpy(float)[cmp_])) if cmp_.any() else None,
                                  "tx_Bps_same_level_outside_repair_p99": float(np.nanpercentile(iv["tx_Bps"].to_numpy(float)[cmp_], 99)) if cmp_.any() else None})
    for name, parts in pooled.items():                        # all nodes pooled
        tot = {}
        txs = []
        for n, k in parts:
            ks = kind_sums(FR[n], k)
            txs.append(FR[n]["tx_Bps"].to_numpy(float)[k])
            for kk in ["intervals", "outsegs", "retrans"] + KINDS:
                tot[kk] = tot.get(kk, 0.0) + ks[kk]
        o, r = tot["outsegs"], tot["retrans"]
        row = {"archive": U.archive, "arm": U.arm, "node": "all", "cell": name, "intervals": int(tot["intervals"]), "outsegs": o,
               "retrans": r, "NL_pct": 100 * r / o if o else None}
        for kk in KINDS:
            row[kk] = tot[kk]
            row[f"{kk}_pct_of_segs"] = 100 * tot[kk] / o if o else None
        row["probes_over_retrans"] = tot["TCPLossProbes"] / r if r else None
        row["NF_pct"] = 100 * max(0.0, r - tot["TCPLossProbes"] - tot["TCPSynRetrans"]) / o if o else None
        row["tx_Bps_median"] = float(np.nanmedian(np.concatenate(txs)))
        levels.append(row)
    pd.DataFrame(levels).to_csv(os.path.join(U.out, "kinds_levels.csv"), index=False)
    pd.DataFrame(eprows).to_csv(os.path.join(U.out, "kinds_episodes.csv"), index=False)
    pd.DataFrame(det).to_csv(os.path.join(U.out, "detection.csv"), index=False)
    pd.DataFrame(counts).to_csv(os.path.join(U.out, "onset_counts.csv"), index=False)
    pd.DataFrame(olist, columns=["archive", "arm", "node", "measure", "day", "utc", "length_s", "peak", "level_pct", "in_repair",
                                 "transient"]).to_csv(os.path.join(U.out, "nf_onsets.csv"), index=False)
    pd.DataFrame(per_onset).to_csv(os.path.join(U.out, "kinds_per_onset.csv"), index=False)
    wjson(os.path.join(U.out, "run.json"), {"archive": U.archive, "arm": U.arm, "dry": U.dry, **usage()})
    print(f"retrans {U.archive}/{U.arm} -> {U.out}", usage())


# ---------------------------------------------------------------------------------------------- the round trip per connection (§8 item 5; note 1 b)
ORIG_ARM, ORIG_LOAD_REFS = X.Arm, X.load_refs


def form_arm_factory(U: Setup, col: str):
    """x21's Arm with each link row's rtt_ms replaced by the pair's value of another form (the smallest rtt, or the
    smallest minrtt, among the connections that sent a segment). Everything else of x21 then runs unchanged."""
    def make(archive, arm, days, refs):
        A = ORIG_ARM(archive, arm, days, None)
        for n in A.nodes:
            P = U.pairs(n)
            L = A.links[n].copy()
            L["rtt_ms"] = P[col].reindex(L.index).to_numpy(float)
            A.links[n] = L
        A.refs = refs
        A.iv = {n: X.measures(A, n) for n in A.nodes} if refs is not None else {}
        return A
    return make


def cmd_conn(args):
    U = Setup(args)
    out_rows, rise_rows = [], []
    for form, col in FORMS.items():
        make = form_arm_factory(U, col)
        refs = X.reference(make(U.archive, U.arm, U.a["ref"], None))        # the same references, rebuilt the same way
        fdir = os.path.join(U.out, form)
        os.makedirs(fdir, exist_ok=True)
        wjson(X.refs_path(fdir, U.archive, U.arm), refs)
        X.Arm, X.load_refs = make, (lambda out, archive, arm, _r=refs: _r)   # x21's own fault and healthy code, on the form
        try:
            ns = argparse.Namespace(archive=U.archive, arm=U.arm, out=fdir, dry_shift_days=U.shift)
            X.cmd_fault(ns)
            groups = {"judged": U.judged} if U.dry else {"judged": U.judged, "reference": U.a["ref"]}
            X.cmd_healthy(ns, groups=groups, tag="healthy")
        finally:
            X.Arm, X.load_refs = ORIG_ARM, ORIG_LOAD_REFS
        if form == "minrtt":                                  # note 1 b: the time until the added time has risen by 0.5 ms
            A = make(U.archive, U.arm, [U.fault_day], refs)
            for ep in U.eps:
                iv = A.iv[ep["node"]]
                W = X.windows(ep, U.cfg)
                t0, t1 = iv["t0"].to_numpy(float), iv["t1"].to_numpy(float)
                for m in ("N-PA", "N-SA"):
                    x, v = iv[m].to_numpy(float), iv[f"v_{m}"].to_numpy(bool)
                    kb = S._in(t0, W["base"]) & v
                    b = float(x[kb].mean()) if kb.any() else float("nan")
                    hit = np.flatnonzero(v & (t0 >= W["fs"]) & (t1 <= W["fe"]) & (x - b >= 0.5))
                    k25 = S._in(t0, W["shift"]) & v
                    kf = S._in(t0, W["fault"]) & v
                    rise_rows.append({**U.key(ep), "measure": m + " of minrtt", "baseline": b,
                                      "mean_min2_5": float(x[k25].mean()) if k25.any() else None,
                                      "rise": float(x[k25].mean()) - b if k25.any() else None,
                                      "max_fault": float(x[kf].max()) if kf.any() else None,
                                      "last_fault": float(x[kf][-1]) if kf.any() else None,
                                      "s_until_risen_0_5ms": float(t1[hit[0]] - W["fs"]) if len(hit) else None})
        for k, v in refs["R"].items():
            out_rows.append({"archive": U.archive, "arm": U.arm, "form": form, "pair": k, **v})
    pd.DataFrame(out_rows).to_csv(os.path.join(U.out, "references.csv"), index=False)
    pd.DataFrame(rise_rows).to_csv(os.path.join(U.out, "minrtt_rise.csv"), index=False)
    wjson(os.path.join(U.out, "run.json"), {"archive": U.archive, "arm": U.arm, "dry": U.dry, **usage()})
    print(f"conn {U.archive}/{U.arm} -> {U.out}", usage())


# ---------------------------------------------------------------------------------------------- note 1 a: were the judged-day onsets real?
def lat_grid(G: X.Grid, iv: pd.DataFrame, which: str):
    tot, cnt = X.num(iv, LAT[which][0]), X.num(iv, LAT[which][1])
    v = iv["ok"].astype(bool).to_numpy() & np.isfinite(tot) & np.isfinite(cnt) & (cnt > 0)
    return G._lay(np.where(v, tot, 0.0), 0.0), G._lay(np.where(v, cnt, 0.0), 0.0), G._lay(v.astype(float), 0.0) > 0


def ratio_at(L, a: int, b: int):
    """Mean latency over the valid intervals of [a, b) ÷ the same over the valid of the 60 slots before a."""
    tot, cnt, v = L
    lo = a - LOOKBACK
    if lo < 0 or v[lo:a].sum() < LOOKBACK_MIN or not v[a:b].any():
        return None
    num_, den = tot[a:b].sum() / cnt[a:b].sum(), tot[lo:a].sum() / cnt[lo:a].sum()
    return float(num_ / den) if den > 0 else None


def cmd_real(args):
    U = Setup(args)
    days = sorted(set(U.a["ref"] + U.judged))
    A = X.Arm(U.archive, U.arm, days, U.refs21)
    rng = np.random.default_rng(cfg_seed(U.cfg))
    rows, summ = [], []
    for n in U.nodes:
        iv = A.iv[n]
        G = X.Grid(iv)
        L = {w: lat_grid(G, iv, w) for w in LAT}
        inrun = np.zeros(G.n, bool)
        per = {}
        for m in REAL_RULES:
            os_ = X.onsets(G, m, X.LEVEL[m], 2)
            for o in os_:
                inrun[o["a"]:o["b"]] = True
            per[m] = [o for o in os_ if o["day"] in U.judged]
        for m in REAL_RULES:
            for o in per[m]:
                r = iv.iloc[int(G.row[o["k"]])]
                rows.append({"archive": U.archive, "arm": U.arm, "node": n, "rule": m, "utc": utc(o["t_onset"]),
                             "run_start_utc": utc(o["t_start"]), "length_s": o["length_s"], "peak": o["peak"],
                             "level_pct": r["level_pct"], **{f"ratio_{w}": ratio_at(L[w], o["a"], o["b"]) for w in LAT}})
        okg = G._lay(iv["ok"].astype(float).to_numpy(), 0.0) > 0
        cand = np.flatnonzero(okg & np.isin(G.day, U.judged) & ~inrun)
        pick = np.sort(rng.choice(cand, size=min(N_RANDOM, len(cand)), replace=False))
        for k in pick:
            rows.append({"archive": U.archive, "arm": U.arm, "node": n, "rule": "random", "utc": utc(G.t1[k]),
                         "run_start_utc": utc(G.t0[k]), "length_s": 10, "peak": None, "level_pct": iv.iloc[int(G.row[k])]["level_pct"],
                         **{f"ratio_{w}": ratio_at(L[w], int(k), int(k) + 1) for w in LAT}})
    R = pd.DataFrame(rows)
    for (rule, node), d in list(R.groupby(["rule", "node"])) + [((r_, "all"), d_) for r_, d_ in R.groupby("rule")]:
        row = {"archive": U.archive, "arm": U.arm, "rule": rule, "node": node, "onsets": int(len(d))}
        for w in LAT:
            q = d[f"ratio_{w}"].dropna().to_numpy(float)
            row.update({f"{w}_n": int(len(q)), f"{w}_median": float(np.median(q)) if len(q) else None,
                        f"{w}_share_ge_1_2": float((q >= 1.2).mean()) if len(q) else None,
                        f"{w}_share_ge_2": float((q >= 2).mean()) if len(q) else None})
        summ.append(row)
    R.to_csv(os.path.join(U.out, "ratios.csv.gz"), index=False)
    pd.DataFrame(summ).to_csv(os.path.join(U.out, "summary.csv"), index=False)
    wjson(os.path.join(U.out, "run.json"), {"archive": U.archive, "arm": U.arm, "dry": U.dry, "seed": cfg_seed(U.cfg),
                                           "onsets": {m: int((R["rule"] == m).sum()) for m in REAL_RULES}, **usage()})
    print(f"real {U.archive}/{U.arm} -> {U.out}", {m: int((R["rule"] == m).sum()) for m in REAL_RULES}, usage())


# ---------------------------------------------------------------------------------------------- note 1 c: why N-P is loud at 5 to 10% load
def quant(x, name):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    r = {"quantity": name, "n": int(len(x))}
    for p in (10, 25, 50, 75, 90, 99):
        r[f"p{p}"] = float(np.percentile(x, p)) if len(x) else None
    r["mean"] = float(x.mean()) if len(x) else None
    return r


def cmd_loud(args):
    U = Setup(args)
    days = sorted(set(U.a["ref"] + U.judged))
    A = X.Arm(U.archive, U.arm, days, U.refs21)
    rng = np.random.default_rng(cfg_seed(U.cfg))
    want = {"onset": [], "random": []}                       # (target j, g)
    cand_all = []
    for n in U.nodes:
        iv = A.iv[n]
        G = X.Grid(iv)
        lvg = G._lay(iv["level_pct"].to_numpy(float))
        idle = G._lay(iv["idle"].astype(float).to_numpy(), 1.0) > 0
        inrun = np.zeros(G.n, bool)
        for o in X.onsets(G, "N-P", X.LEVEL["N-P"], 2):
            inrun[o["a"]:o["b"]] = True
            if o["day"] in U.judged and lvg[o["k"]] in (5.0, 10.0):
                want["onset"] += [(n, int(G.g0 + k)) for k in range(o["a"], o["b"])]
        c = np.flatnonzero(np.isin(G.day, U.judged) & np.isin(lvg, (5.0, 10.0)) & ~idle & ~inrun & (G.row >= 0))
        cand_all += [(n, int(G.g0 + k)) for k in c]
    pick = rng.choice(len(cand_all), size=min(N_RANDOM, len(cand_all)), replace=False)
    want["random"] = [cand_all[i] for i in sorted(pick)]
    Jm = {}
    for i in U.nodes:                                         # the monitor's connection rows, keyed by (target, g)
        J = U.table(i).J
        J = J.sort_values("t1").drop_duplicates(subset=["target", "g", "lport", "rport"], keep="last")
        Jm[i] = J.set_index(["target", "g"]).sort_index()
    pv_rows, cn_rows = [], []
    for kind, items in want.items():
        for j, g in items:
            for i in U.nodes:
                if i == j or (j, g) not in Jm[i].index:
                    continue
                d = Jm[i].loc[[(j, g)]]
                com = d["common"].to_numpy() == 1.0
                sent = com & (d["ds"].to_numpy(float) > 0)
                rstar = U.refs21["R"].get(f"{i}>{j}", {}).get("R*")
                rt, rv, ds = d["rtt"].to_numpy(float), d["rttvar"].to_numpy(float), d["ds"].to_numpy(float)
                segs = float(ds[com].sum()) if com.any() else float("nan")
                mean_rtt = float(np.nanmean(rt[sent])) if sent.any() else float("nan")
                pv_rows.append({"kind": kind, "monitor": i, "target": j, "g": g, "connections": int(len(d)), "in_both_lists": int(com.sum()),
                                "sent_a_segment": int(sent.sum()), "segments": segs, "usable": bool(np.isfinite(mean_rtt) and segs >= X.MIN_PAIR_SEGS),
                                "rtt_mean": mean_rtt, "rtt_min": float(np.nanmin(rt[sent])) if sent.any() else float("nan"),
                                "rtt_max": float(np.nanmax(rt[sent])) if sent.any() else float("nan"), "R_star": rstar,
                                "ratio": mean_rtt / rstar if rstar else float("nan"),
                                "ratio_of_min": (float(np.nanmin(rt[sent])) / rstar) if sent.any() and rstar else float("nan")})
                for q in np.flatnonzero(sent):
                    cn_rows.append({"kind": kind, "monitor": i, "target": j, "g": g, "segments": float(ds[q]), "rtt": float(rt[q]),
                                    "rttvar": float(rv[q]), "minrtt": float(d["minrtt"].to_numpy(float)[q]),
                                    "rtt_over_R_star": float(rt[q]) / rstar if rstar else float("nan")})
    PV, CN = pd.DataFrame(pv_rows), pd.DataFrame(cn_rows)
    dist = []
    for kind in ("onset", "random"):
        p, c = PV[PV["kind"] == kind], CN[CN["kind"] == kind]
        for name, x in (("pair value: connections that sent a segment", p["sent_a_segment"]), ("pair value: segments sent", p["segments"]),
                        ("pair value: mean rtt (ms)", p["rtt_mean"]), ("pair value: mean rtt ÷ R*", p["ratio"]),
                        ("pair value: smallest rtt ÷ R*", p["ratio_of_min"]), ("pair value: largest − smallest rtt (ms)", p["rtt_max"] - p["rtt_min"]),
                        ("connection: segments sent", c["segments"]), ("connection: rtt (ms)", c["rtt"]),
                        ("connection: rtt ÷ R*", c["rtt_over_R_star"]), ("connection: rttvar (ms)", c["rttvar"]),
                        ("connection, fewer than 10 segments: rtt ÷ R*", c.loc[c["segments"] < 10, "rtt_over_R_star"]),
                        ("connection, 10 to 99 segments: rtt ÷ R*", c.loc[(c["segments"] >= 10) & (c["segments"] < 100), "rtt_over_R_star"]),
                        ("connection, 100 segments or more: rtt ÷ R*", c.loc[c["segments"] >= 100, "rtt_over_R_star"])):
            dist.append({"kind": kind, **quant(x, name)})
        dist.append({"kind": kind, "quantity": "pair values", "n": int(len(p)), "mean": None})
        dist.append({"kind": kind, "quantity": "share of pair values that are usable", "n": int(len(p)), "mean": float(p["usable"].mean()) if len(p) else None})
        dist.append({"kind": kind, "quantity": "share of pair values at or above 2 R*", "n": int(p["usable"].sum()),
                     "mean": float((p.loc[p["usable"], "ratio"] >= 2).mean()) if p["usable"].any() else None})
        dist.append({"kind": kind, "quantity": "share of usable pair values whose smallest rtt is at or above 2 R*", "n": int(p["usable"].sum()),
                     "mean": float((p.loc[p["usable"], "ratio_of_min"] >= 2).mean()) if p["usable"].any() else None})
        dist.append({"kind": kind, "quantity": "share of connections with fewer than 10 segments", "n": int(len(c)),
                     "mean": float((c["segments"] < 10).mean()) if len(c) else None})
        dist.append({"kind": kind, "quantity": "intervals", "n": int(len(want[kind])), "mean": None})
    pd.DataFrame(dist).to_csv(os.path.join(U.out, "distributions.csv"), index=False)
    PV.to_csv(os.path.join(U.out, "pair_values.csv.gz"), index=False)       # built from the raw records: stays under out/
    CN.to_csv(os.path.join(U.out, "connections.csv.gz"), index=False)
    wjson(os.path.join(U.out, "run.json"), {"archive": U.archive, "arm": U.arm, "dry": U.dry, "seed": cfg_seed(U.cfg),
                                           "onset_intervals": len(want["onset"]), "random_intervals": len(want["random"]), **usage()})
    print(f"loud {U.archive}/{U.arm} -> {U.out}", usage())


# ---------------------------------------------------------------------------------------------- note 1 e: d04 on 23 October
def cmd_d04(args):
    args.archive, args.arm = "confirm", "dedicated"
    U = Setup(args)
    node, day = "d04", (U.judged[0] if not U.dry else U.a["ref"][0])           # day 7 is 22 October 21:00 to 23 October 21:00 UTC
    A = X.Arm(U.archive, U.arm, sorted(set(U.a["ref"] + U.judged)), U.refs21)
    iv = A.iv[node]
    full = ING.load_intervals(U.a["work"], node).sort_values("t0").drop_duplicates(subset="g", keep="last")
    iv = iv.merge(full[["g", "d_j_cp_bytes", "j_cp_pending"]], on="g", how="left")
    G = X.Grid(iv)
    os_ = [o for o in X.onsets(G, "D-S", 2.0, 2) if o["day"] == day]
    rows = []
    for o in os_:
        r = G.row[o["a"]:o["b"]]
        d = iv.iloc[r[r >= 0]]
        tot, cnt = X.num(d, "d_j_tbl_read_total_us").sum(), X.num(d, "d_j_tbl_read_count").sum()
        rows.append({"utc": utc(o["t_onset"]), "run_start_utc": utc(o["t_start"]), "length_s": o["length_s"], "peak": o["peak"],
                     "level_pct": d["level_pct"].iloc[-1], "ios_per_s": float(d["ios"].sum() / X.num(d, "dt").sum()),
                     "bytes_per_io": float(np.nanmean(d["bytes_io"])), "D-T": float(np.nanmean(d["D-T"])),
                     "ms_per_read": float(np.nanmean(d["D-Tr"])), "ms_per_write": float(np.nanmean(d["D-Tw"])),
                     "writes_share": float(X.num(d, "d_dm_writes").sum() / d["ios"].sum()),
                     "loop0_ms_per_io": float(np.nanmean(d["L-T"])), "psi_io_frac": float(np.nanmean(X.num(d, "psi_io_frac"))),
                     "cp_bytes_per_s": float(np.nansum(X.num(d, "d_j_cp_bytes")) / X.num(d, "dt").sum()),
                     "cp_pending_max": float(np.nanmax(X.num(d, "j_cp_pending"))), "in_repair": bool(d["in_repair"].astype(bool).any()),
                     "transient": bool(d["transient"].astype(bool).any()),
                     "local_read_ms": float(tot / cnt / 1000.0) if cnt else None})
    O = pd.DataFrame(rows)
    O.to_csv(os.path.join(U.out, "d04_onsets.csv"), index=False)
    dj = iv[(iv["day"] == day) & iv["v_D-S"]]
    ref = {"ios_per_s": float(np.median(dj["ios"] / X.num(dj, "dt"))), "bytes_per_io": float(np.nanmedian(dj["bytes_io"])),
           "ms_per_read": float(np.nanmedian(dj["D-Tr"])), "ms_per_write": float(np.nanmedian(dj["D-Tw"])),
           "loop0_ms_per_io": float(np.nanmedian(dj["L-T"])), "psi_io_frac": float(np.nanmedian(X.num(dj, "psi_io_frac"))),
           "cp_bytes_per_s": float(np.nanmedian(X.num(dj, "d_j_cp_bytes") / X.num(dj, "dt"))),
           "local_read_ms": float(np.nansum(X.num(dj, "d_j_tbl_read_total_us")) / np.nansum(X.num(dj, "d_j_tbl_read_count")) / 1000.0)}
    summ = {"day": day, "onsets": len(os_), "day_medians_valid_intervals": ref}
    if os_:                                                   # the 1-s rows of dm-0, loop0 and vda around these onsets
        T = U.table(node)
        tlo, thi = min(o["t_start"] for o in os_) - 60.0, max(G.t1[o["b"] - 1] for o in os_) + 60.0
        t = T.A[:, CI["t"]]
        k = np.flatnonzero((t >= tlo) & (t <= thi))
        B = T.A[k]
        cols = {"s": B[1:, CI["s"]], "utc": [utc(x) for x in B[1:, CI["t"]]], "dt": np.diff(B[:, CI["t"]])}
        for dv in DEVS:
            for c in DISK6:
                x = np.diff(B[:, CI[f"{dv}_{c}"]])
                cols[f"{dv}_{c}"] = np.where(x >= 0, x, np.nan)
        F = pd.DataFrame(cols)
        inon = np.zeros(len(F), bool)
        tt = B[1:, CI["t"]]
        for o in os_:
            inon |= (tt > o["t_start"]) & (tt <= G.t1[o["b"] - 1])
        F["in_onset_run"] = inon
        F.to_csv(os.path.join(U.out, "d04_1s_rows.csv.gz"), index=False)   # built from the raw records: stays under out/
        st = {}
        for name, sel in (("in an onset's run", inon), ("outside", ~inon)):
            q = {"seconds": int(sel.sum())}
            for dv in DEVS:
                ios = (F[f"{dv}_reads"] + F[f"{dv}_writes"]).to_numpy(float)[sel]
                ms = (F[f"{dv}_rms"] + F[f"{dv}_wms"]).to_numpy(float)[sel]
                with np.errstate(divide="ignore", invalid="ignore"):
                    per = np.where(ios >= 100, ms / ios, np.nan)
                q[dv] = {"ios_per_s_median": float(np.nanmedian(ios)), "ios_per_s_p99": float(np.nanpercentile(ios, 99)),
                         "ms_per_io_total": float(np.nansum(ms) / np.nansum(ios)) if np.nansum(ios) else None,
                         "ms_per_io_1s_median": float(np.nanmedian(per)) if np.isfinite(per).any() else None,
                         "ms_per_io_1s_p99": float(np.nanpercentile(per, 99)) if np.isfinite(per).any() else None,
                         "ms_per_io_1s_max": float(np.nanmax(per)) if np.isfinite(per).any() else None,
                         "share_of_seconds_at_2_Dstar": float((per[np.isfinite(per)] >= 2 * U.refs21["D"][node]["D*"]).mean()) if np.isfinite(per).any() else None,
                         "write_share": float(np.nansum(F[f"{dv}_writes"].to_numpy(float)[sel]) / np.nansum(ios)) if np.nansum(ios) else None,
                         "bytes_per_io": float(512.0 * (np.nansum(F[f"{dv}_rsect"].to_numpy(float)[sel]) + np.nansum(F[f"{dv}_wsect"].to_numpy(float)[sel])) / np.nansum(ios)) if np.nansum(ios) else None,
                         "ms_per_read": float(np.nansum(F[f"{dv}_rms"].to_numpy(float)[sel]) / np.nansum(F[f"{dv}_reads"].to_numpy(float)[sel])),
                         "ms_per_write": float(np.nansum(F[f"{dv}_wms"].to_numpy(float)[sel]) / max(1.0, np.nansum(F[f"{dv}_writes"].to_numpy(float)[sel])))}
            other = (F["vda_reads"] + F["vda_writes"] - F["sl_reads"] - F["sl_writes"]).to_numpy(float)[sel]
            q["vda_minus_loop0_ios_per_s"] = {"median": float(np.nanmedian(other)), "p99": float(np.nanpercentile(other, 99)), "max": float(np.nanmax(other))}
            st[name] = q
        summ.update({"rows_1s": int(len(F)), "from_utc": utc(tlo), "to_utc": utc(thi), "seconds": st})
    wjson(os.path.join(U.out, "d04_summary.json"), {**summ, "dry": U.dry, **usage()})
    print(f"d04 -> {U.out}: {len(os_)} onsets on day {day}", usage())


# ---------------------------------------------------------------------------------------------- selftest
def cmd_selftest(args):
    import tempfile
    rng = np.random.default_rng(1)
    hosts = {"a": "10.0.0.1", "b": "10.0.0.2", "c": "10.0.0.3"}
    ip = {v: k for k, v in hosts.items()}
    recs, ctr = [], {}
    dm = np.zeros(6); tcp = np.zeros(3); tx = np.zeros(9)
    for s in range(1000, 1400):
        dm += rng.integers(0, 50, 6); tcp += rng.integers(0, 900, 3); tx += rng.integers(0, 3, 9)
        r = {"s": s, "t": s + 0.01, "pid": 7, "disk": {"dm-0": [dm[0], 0, dm[1], dm[2], dm[3], 0, dm[4], dm[5]],
                                                      "loop0": [1] * 8, "vda": [2] * 8},
             "tcp": dict(zip(TCP3, tcp.tolist())), "tcpx": dict(zip(TCPX9, tx.tolist()))}
        if s % 10 == 0:
            r["thr"] = {}
            ss = []
            for peer in ("10.0.0.2", "10.0.0.3", "10.0.0.1", "10.9.9.9"):
                for lp in (5000, 5001, 5002):
                    if rng.random() < 0.1:
                        continue                              # a connection missing from this list
                    key = (peer, lp)
                    c = ctr.setdefault(key, [0, 0])
                    c[1] += int(rng.integers(0, 3) * rng.integers(0, 200))
                    c[0] += int(rng.integers(0, 2))
                    if rng.random() < 0.03:
                        c[0], c[1] = 0, 0                     # a new connection on the same ports
                    sk = {"peer": peer, "lport": lp, "rport": 7000, "dir": "out", "rtt": float(rng.random()), "rttvar": 0.1,
                          "minrtt": 0.05, "segs_out": c[1]}
                    if c[0]:
                        sk["retrans"] = c[0]
                    ss.append(sk)
                ss.append({"peer": peer, "lport": 7000, "rport": 40000, "dir": "in", "rtt": 9.0, "segs_out": 5})
            r["ss"] = ss
        recs.append(r)
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "a-20260101T000000.jsonl.gz")
        with gzip.open(p, "wt", encoding="utf-8") as f:
            f.write(json.dumps({"hdr": {"devices": {"data": "dm-0", "slaves": ["loop0"]}}}) + "\n")
            for r in recs:
                f.write(json.dumps(r) + "\n")
        A, J, meta = build_tables([p], 0, 1e12, "a", ip, sorted(hosts))
        np.savez_compressed(os.path.join(td, "x.npz"), A=A, J=J, cols=np.array(COLS), jcols=np.array(JCOLS), peers=np.array(sorted(hosts)))
        T = Table1s.__new__(Table1s)
        T.peers = sorted(hosts)
        T.A = A
        T.J = pd.DataFrame(J, columns=JCOLS)
        T.J["target"] = np.array(T.peers, dtype=object)[T.J["peer"].to_numpy(int)]
        T.J["g"] = T.J["g"].astype(np.int64)
        s = A[:, CI["s"]].astype(np.int64)
        T.s_lo, T.s_hi = int(s.min()), int(s.max()); T.n = T.s_hi - T.s_lo + 1; T.pos = s - T.s_lo; T._dense = {}
    # the link rows against ktlib's own builder on the same records
    bnd = [r for r in recs if "thr" in r]
    K = ING.link_intervals(bnd, "a", ip).set_index(["target", "g"]).sort_index()
    P = pair_table(T.J)
    assert len(K) == len(P) and (K.index == P.index).all(), "link rows: another set of (target, g)"
    for c in ("d_retrans", "d_segs"):
        x, y = K[c].to_numpy(float), P[c].to_numpy(float)
        assert ((np.isnan(x) & np.isnan(y)) | (x == y)).all(), c
    x, y = K["rtt_ms"].to_numpy(float), P["rtt_ms"].to_numpy(float)
    assert ((np.isnan(x) & np.isnan(y)) | (np.abs(x - y) < 1e-12)).all(), "rtt_ms"
    with np.errstate(invalid="ignore"):
        assert (P["rtt_min"].to_numpy(float)[np.isfinite(y)] <= y[np.isfinite(y)] + 1e-12).all()
    # windows: the 10-s windows equal the boundary pairs; the 1-s windows sum to them
    gf = pd.DataFrame({"day": 1.0, "level_pct": 50.0, "idle": False, "in_repair": False, "transient": False}, index=np.arange(90, 150))
    R = raw_intervals(T)
    F10 = window_frame(T, 10, gf, 1.0).set_index("g")
    for _, r in R.iterrows():
        k = int(r["r_s1"]) // 10
        ios = r["r_d_dm_reads"] + r["r_d_dm_writes"]
        assert abs(F10.loc[k, "ios"] - ios) < 1e-9 and abs(F10.loc[k, "outsegs"] - r["r_d_OutSegs"]) < 1e-9
    F1 = window_frame(T, 1, gf, 1.0)
    assert abs(F1["ios"].sum() - (A[-1, CI["dm_reads"]] + A[-1, CI["dm_writes"]] - A[0, CI["dm_reads"]] - A[0, CI["dm_writes"]])) < 1e-6
    assert (F1["t1"] - F1["t0"]).round(6).eq(1.0).all() and len(F1) == 399
    F2 = window_frame(T, 2, gf, 1.0)
    assert (F2["g"] * 2 - T.s_lo >= 2).all() and (F2["t1"] - F2["t0"]).round(6).eq(2.0).all()
    assert cfg_seed({"analysis": {"detection": {"seed": 42}}}) == 42
    assert ratio_at((np.ones(100) * 2, np.ones(100), np.ones(100, bool)), 70, 72) == 1.0
    assert ratio_at((np.ones(100), np.ones(100), np.zeros(100, bool)), 70, 72) is None
    print("selftest ok:", len(P), "link rows equal ktlib's;", len(F1), "1-s windows")


# ---------------------------------------------------------------------------------------------- report: the committed tables
def cmd_report(args):
    tdir = os.path.join(EXPL, "tables") if not args.dry else os.path.join(args.out, "dry-tables")
    os.makedirs(tdir, exist_ok=True)
    pre = "dry-" if args.dry else ""
    arms = [("confirm", "dedicated"), ("killtest", "dedicated"), ("killtest", "shared")]

    def cat(rel, name, gz=False):
        parts = []
        for ar, arm in arms:
            p = os.path.join(args.out, f"{ar}-{arm}", rel)
            if os.path.exists(p):
                d = pd.read_csv(p)
                if "archive" not in d.columns:
                    d.insert(0, "archive", ar); d.insert(1, "arm", arm)
                parts.append(d)
        if parts:
            pd.concat(parts).to_csv(os.path.join(tdir, name + (".gz" if gz else "")), index=False)
            print("table", name, sum(len(p) for p in parts))
    cat(f"{pre}finer/detection.csv", "x22_finer_detection.csv")
    cat(f"{pre}finer/onset_counts.csv", "x22_finer_onset_counts.csv")
    cat(f"{pre}finer/onsets.csv.gz", "x22_finer_onsets.csv", gz=True)
    cat(f"{pre}retrans/kinds_levels.csv", "x22_kinds_levels.csv")
    cat(f"{pre}retrans/kinds_episodes.csv", "x22_kinds_episodes.csv")
    cat(f"{pre}retrans/detection.csv", "x22_nf_detection.csv")
    cat(f"{pre}retrans/onset_counts.csv", "x22_nf_onset_counts.csv")
    cat(f"{pre}retrans/nf_onsets.csv", "x22_nf_onsets.csv")
    cat(f"{pre}retrans/kinds_per_onset.csv", "x22_kinds_per_onset.csv")
    cat(f"{pre}conn/references.csv", "x22_conn_references.csv")
    cat(f"{pre}conn/minrtt_rise.csv", "x22_minrtt_rise.csv")
    for form in FORMS:
        for f, gz in (("fault/matrix.csv", False), ("fault/detection.csv", False), ("fault/naming.csv", False),
                      ("healthy/onset_counts.csv", False), ("healthy/levels.csv", False), ("healthy/onsets.csv", True)):
            src = "dry-fault" if (args.dry and f.startswith("fault")) else f.split("/")[0]
            parts = []
            for ar, arm in arms:
                p = os.path.join(args.out, f"{ar}-{arm}", f"{pre}conn", form, f"{ar}-{arm}", src, f.split("/")[1])
                if os.path.exists(p):
                    parts.append(pd.read_csv(p))
            if parts:
                d = pd.concat(parts)
                if "measure" in d.columns:                    # the round-trip forms only; the other measures are x21's own
                    d = d[d["measure"].astype(str).str.match(r"^N-(P|PA|S|SA)(@reg)?$")]
                name = f"x22_{form}_{f.split('/')[0]}_{f.split('/')[1]}" + (".gz" if gz else "")
                d.to_csv(os.path.join(tdir, name), index=False)
                print("table", name, len(d))
    cat(f"{pre}real/summary.csv", "x22_real_summary.csv")
    cat(f"{pre}real/ratios.csv.gz", "x22_real_ratios.csv", gz=True)
    cat(f"{pre}loud/distributions.csv", "x22_loud_distributions.csv")
    cat(f"{pre}d04/d04_onsets.csv", "x22_d04_onsets.csv")
    p = os.path.join(args.out, "confirm-dedicated", f"{pre}d04", "d04_summary.json")
    if os.path.exists(p):
        shutil.copyfile(p, os.path.join(tdir, "x22_d04_summary.json"))
    print("report ->", tdir, usage())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("build", "replicate", "finer", "retrans", "conn", "real", "loud"):
        p = sub.add_parser(name)
        p.add_argument("--archive", choices=list(ARCHIVES), required=True)
        p.add_argument("--arm", required=True)
        p.add_argument("--out", required=True)
        if name == "build":
            p.add_argument("--node", required=True)
            p.add_argument("--tag", choices=["ref", "rest"], required=True)
        elif name == "replicate":
            p.add_argument("--tags", default="ref")
        else:
            p.add_argument("--dry", action="store_true")
    for name in ("d04", "report"):
        p = sub.add_parser(name)
        p.add_argument("--out", required=True)
        p.add_argument("--dry", action="store_true")
    sub.add_parser("selftest")
    args = ap.parse_args()
    if args.cmd == "selftest":
        return cmd_selftest(args)
    if args.cmd == "report":
        return cmd_report(args)
    if args.cmd == "d04":
        return cmd_d04(args)
    if args.arm not in ARCHIVES[args.archive]["arms"]:
        raise SystemExit(f"arm {args.arm} is not in the {args.archive} archive")
    return {"build": cmd_build, "replicate": cmd_replicate, "finer": cmd_finer, "retrans": cmd_retrans, "conn": cmd_conn,
            "real": cmd_real, "loud": cmd_loud}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main() or 0)
