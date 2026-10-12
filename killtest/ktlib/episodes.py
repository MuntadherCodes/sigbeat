"""Day-6 fault episodes: pre-registered matrix and order (kill-test plan, section "Fault checks").

18 episodes per arm. Episode i runs on both arms at the same time, on the arm's node with the same index
(index 1 = n02/d02, index 2 = n03/d03). Order: the other n02 episodes, then n03's, then the 85% CPU episode,
then every memory episode; the last five get the long recovery so the page cache can re-warm.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

# fault type -> fields whose shift is checked ("target"), and fields only reported
TARGETS = {
    "cpu": ["F3"],
    "cpu_large": ["F3"],
    "mem": ["F5"],
    "disk": ["F7"],
    "ddelay": ["F7"],
    "net": ["F11", "LINK"],
}
REPORTED = {
    "cpu": ["F2", "F4"], "cpu_large": ["F2", "F4"], "mem": ["F7", "F3"], "disk": ["F3"], "ddelay": ["F3"],
    "net": ["F10", "LINKR"],
}
# fields that must NOT move under a fault (side-effect checks): the memory hog leaves run-queue wait unchanged
MUST_NOT_MOVE = {"mem": ["F3"]}


@dataclass
class Episode:
    n: int
    fault: str
    level_pct: int
    node_index: int          # index into the arm's node list
    long_recovery: bool = False
    node: str | None = None  # A10: the target named in the configuration's episode table

    def as_dict(self) -> dict:
        return asdict(self)


_ORDER = [
    ("cpu", 30, 1), ("cpu", 60, 1), ("cpu_large", 60, 1),
    ("disk", 30, 1), ("disk", 60, 1), ("disk", 85, 1),
    ("ddelay", 60, 1),
    ("net", 30, 1), ("net", 60, 1), ("net", 85, 1),
    ("cpu", 60, 2), ("disk", 60, 2), ("net", 60, 2),
    ("cpu", 85, 1),
    ("mem", 30, 1), ("mem", 60, 1), ("mem", 85, 1), ("mem", 60, 2),
]


def episodes(cfg: dict | None = None, arm: str | None = None) -> list[Episode]:
    """The fault-day episodes in run order: the configuration's table (faults.episodes, A10: 22 episodes with fixed
    targets) when it has one, else the kill test's 18-per-arm matrix."""
    table = ((cfg or {}).get("faults") or {}).get("episodes")
    if table:
        arm = arm or next(iter(cfg["arms"]))
        nodes = cfg["arms"][arm]["nodes"]
        return [Episode(n=i, fault=e["fault"], level_pct=int(e["level_pct"]), node_index=nodes.index(e["node"]),
                        long_recovery=bool(e.get("long_recovery", e["fault"] == "mem")), node=e["node"])
                for i, e in enumerate(table, start=1)]
    out = []
    for i, (fault, level, idx) in enumerate(_ORDER, start=1):
        long_rec = i >= 14          # the 85% CPU episode and every memory episode
        out.append(Episode(n=i, fault=fault, level_pct=level, node_index=idx, long_recovery=long_rec))
    return out


def first_last_disk(eps: list[Episode]) -> dict[int, tuple[int, int]]:
    """node_index -> (first, last) episode number that uses the fio file on that node."""
    span: dict[int, list[int]] = {}
    for e in eps:
        if e.fault == "disk":
            span.setdefault(e.node_index, []).append(e.n)
    return {k: (min(v), max(v)) for k, v in span.items()}
