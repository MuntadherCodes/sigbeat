"""cassandra-stress command lines and output parsing (Cassandra 4.1 tools/bin/cassandra-stress)."""
from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field


def _mix(m: dict) -> str:
    return f"ratio(write={int(m['write'])},read={int(m['read'])})"


def mix_for(cfg: dict, name: str) -> dict:
    w = cfg["workload"]
    return {"normal": w["normal_mix"], "burst": w["burst_mix"], "change": w["change_mix"]}[name]


def common_tail(cfg: dict, contact: list[str], whitelist: str | None, logfile: str | None) -> list[str]:
    w = cfg["workload"]
    tail = ["-col", "n=fixed(1)", f"size=fixed({int(w['value_bytes'])})",
            "-errors", "ignore",
            "-node"]
    tail += (["whitelist", whitelist] if whitelist else [",".join(contact)])
    if logfile:
        tail += ["-log", "interval=1", f"file={logfile}"]
    return tail


def populate_cmd(cfg: dict, contact: list[str], logfile: str | None = None) -> list[str]:
    w = cfg["workload"]
    n = int(w["partitions"])
    return ([w["stress_bin"], "write", f"n={n}", f"cl={w['consistency']}", "no-warmup",
             "-schema", f"replication(factor={int(w['replication_factor'])})",
             "-pop", f"seq=1..{n}",
             "-rate", f"threads={int(w['populate_threads'])}"]
            + common_tail(cfg, contact, None, logfile))


def mixed_cmd(cfg: dict, rate: float | None, dur_s: int, contact: list[str], mix: str = "normal",
              whitelist: str | None = None, logfile: str | None = None, threads: int | None = None) -> list[str]:
    """Open-loop fixed-rate step (rate given) or closed-loop saturation run (rate None)."""
    w = cfg["workload"]
    rate_args = ([f"threads={int(threads or w['threads'])}", f"fixed={max(1, int(round(rate)))}/s"]
                 if rate is not None else [f"threads={int(threads or w['threads'])}"])
    return ([w["stress_bin"], "mixed", _mix(mix_for(cfg, mix)), f"duration={max(1, int(dur_s))}s",
             f"cl={w['consistency']}", "no-warmup",
             "-pop", f"dist={w['population']}",
             "-rate", *rate_args]
            + common_tail(cfg, contact, whitelist, logfile))


def shell(cmd: list[str]) -> str:
    return " ".join(shlex.quote(c) for c in cmd)


# ---------------------------------------------------------------- output parsing

_NUM = r"[-+]?\d[\d,]*\.?\d*(?:[eE][-+]?\d+)?"


@dataclass
class StressSummary:
    op_rate: float | None = None
    p99_ms: float | None = None
    mean_ms: float | None = None
    errors: int | None = None
    intervals: list[dict] = field(default_factory=list)   # per-second "total," lines

    def achieved(self, skip_s: float = 10.0) -> float | None:
        """Mean of the per-interval total op/s after the first skip_s seconds (startup excluded)."""
        rows = [r for r in self.intervals if r.get("time", 0) > skip_s]
        if not rows:
            return self.op_rate
        return sum(r["ops"] for r in rows) / len(rows)

    def p99_max_interval(self, skip_s: float = 10.0) -> float | None:
        rows = [r for r in self.intervals if r.get("time", 0) > skip_s and r.get("p99") is not None]
        return max((r["p99"] for r in rows), default=self.p99_ms)


def _f(x: str) -> float:
    return float(x.replace(",", ""))


def parse_output(text: str) -> StressSummary:
    """Parse cassandra-stress stdout: interval lines 'total, <ops>, <op/s>, ...' and the 'Results:' block."""
    s = StressSummary()
    header = None
    for line in text.splitlines():
        ls = line.strip()
        if ls.startswith("type") and "total ops" in ls:
            header = [h.strip() for h in ls.split(",")]
            if header and header[0].startswith("type") and "total ops" in header[0]:
                header = ["type", "total ops"] + header[1:]       # "type   total ops," has no comma after type
            continue
        if ls.startswith("total,"):
            parts = [p.strip() for p in ls.split(",")]
            try:
                row = {"total_ops": _f(parts[1]), "ops": _f(parts[2])}
                cols = header or ["type", "total ops", "op/s", "pk/s", "row/s", "mean", "med", ".95", ".99",
                                  ".999", "max", "time", "stderr", "errors"]
                idx = {name: i for i, name in enumerate(cols)}
                if ".99" in idx and idx[".99"] < len(parts):
                    row["p99"] = _f(parts[idx[".99"]])
                if "mean" in idx and idx["mean"] < len(parts):
                    row["mean"] = _f(parts[idx["mean"]])
                if "time" in idx and idx["time"] < len(parts):
                    row["time"] = _f(parts[idx["time"]])
                if "errors" in idx and idx["errors"] < len(parts):
                    row["errors"] = _f(parts[idx["errors"]])
                s.intervals.append(row)
            except (ValueError, IndexError):
                pass
            continue
        m = re.match(rf"Op rate\s*:\s*({_NUM})\s*op/s", ls)
        if m:
            s.op_rate = _f(m.group(1))
        m = re.match(rf"Latency 99th percentile\s*:\s*({_NUM})\s*ms", ls)
        if m:
            s.p99_ms = _f(m.group(1))
        m = re.match(rf"Latency mean\s*:\s*({_NUM})\s*ms", ls)
        if m:
            s.mean_ms = _f(m.group(1))
        m = re.match(rf"Total errors\s*:\s*({_NUM})", ls)
        if m:
            s.errors = int(_f(m.group(1)))
    return s
