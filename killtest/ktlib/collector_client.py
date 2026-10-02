"""Tiny HTTP client for kt-collector's /status and /recent endpoints (standard library only)."""
from __future__ import annotations

import json
import urllib.request


def _get(url: str, timeout: float = 5.0):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def status(host: str, port: int = 9115, timeout: float = 5.0) -> dict:
    return _get(f"http://{host}:{port}/status", timeout)


def recent(host: str, port: int = 9115, seconds: int = 600, timeout: float = 10.0) -> list[dict]:
    return _get(f"http://{host}:{port}/recent?seconds={int(seconds)}", timeout)


def disk_pressure(dsk: dict) -> dict:
    """What the disk stop rule and kt-health judge in a collector disk record: the higher used fraction and the
    lower free space of the data file system and the root disk under it (a record without "root": the data file
    system alone). Never less strict than the data file system by itself."""
    fss = {"data": dsk or {}, "root": (dsk or {}).get("root") or {}}
    used = [(v["used_frac"], k) for k, v in fss.items() if v.get("used_frac") is not None]
    free = [(v["free_bytes"], k) for k, v in fss.items() if v.get("free_bytes") is not None]
    uf, ufs = max(used) if used else (None, None)
    fb, ffs = min(free) if free else (None, None)
    return {"used_frac": uf, "used_fs": ufs, "free_bytes": fb, "free_fs": ffs}


def data_budget(dsk: dict) -> float | None:
    """Day-1 budget of the data file system: its use now with the live data counted five times (size-tiered
    compaction can hold four near-full copies and a merge writes a fifth), as a fraction of its size."""
    total, data, uf = dsk.get("total_bytes"), dsk.get("data_bytes"), dsk.get("used_frac")
    if not total or data is None or uf is None:
        return None
    return (uf * total - data + 5 * data) / total


def root_budget(dsk: dict) -> float | None:
    """Day-1 budget of the root disk: its use now with the data device's loop file counted at its full size (it
    grows toward that size), as a fraction of the disk. OS, swap, logs and raw data are in the current use."""
    r = dsk.get("root") or {}
    total, uf = r.get("total_bytes"), r.get("used_frac")
    if not total or uf is None:
        return None
    return (uf * total - (r.get("loop_alloc_bytes") or 0) + (r.get("loop_file_bytes") or 0)) / total


def boundary_records(records: list[dict]) -> list[dict]:
    """Records that carry the 10-s data (per-thread classes and Jolokia)."""
    return [r for r in records if "thr" in r or "jmx" in r]


def work_count(rec: dict) -> float | None:
    """Field 1 work counter: local table reads and writes plus coordinated client requests."""
    j = rec.get("jmx") or {}
    keys = ("tbl_read_count", "tbl_write_count", "cr_read_count", "cr_write_count")
    if not all(k in j for k in keys):
        return None
    return float(sum(j[k] for k in keys))


def client_count(rec: dict) -> float | None:
    j = rec.get("jmx") or {}
    if "cr_read_count" not in j or "cr_write_count" not in j:
        return None
    return float(j["cr_read_count"] + j["cr_write_count"])


def rate(records: list[dict], getter, start: float | None = None, end: float | None = None) -> float | None:
    """Average per-second rate of a cumulative counter between the first and last boundary records in [start, end]."""
    pts = []
    for r in boundary_records(records):
        t = r.get("t")
        if t is None or (start is not None and t < start) or (end is not None and t > end):
            continue
        v = getter(r)
        if v is not None:
            pts.append((t, v))
    if len(pts) < 2 or pts[-1][0] <= pts[0][0]:
        return None
    return (pts[-1][1] - pts[0][1]) / (pts[-1][0] - pts[0][0])
