"""Signature wire format (ALGORITHM.md §1): 28-byte packed struct, base64 -> 40 chars.

Pure functions only. ``encode`` is used by the synthetic generator and tests;
``decode`` is what the detectors use. Both must match the Java implementation.

Conventions that the spec leaves implicit (the Java side must copy them):

* ``round`` in the log encoding is round-half-up (``floor(x + 0.5)``), i.e.
  Java's ``Math.round``; Python's banker's ``round`` is *not* used.
* u8 fields saturate at 254 (255 is the absent marker), u16 at 65534.
* Decoding of a log-encoded field computes ``x = pow(2, raw / 16) - 1`` first and
  then ``y = log(1 + x)`` (not ``log1p``, not ``raw / 16 * ln 2``).
* A signature is "undecodable" if the string is not exactly 40 base64
  characters, does not decode to 28 bytes, or has version != 1. Anything else
  (odd but well-formed values) decodes.
"""
from __future__ import annotations

import base64
import binascii
import math
import struct
from dataclasses import dataclass
from typing import Optional, Sequence

VERSION = 1
SIG_BYTES = 28
SIG_B64_LEN = 40

FIELDS: tuple[str, ...] = (
    "cpu_psi", "cpu_rq", "cpu_steal", "mem_psi", "mem_swap",
    "disk_lat", "disk_qd", "net_drop", "net_rtx",
)
FIELD_INDEX = {name: i for i, name in enumerate(FIELDS)}
RESOURCES: tuple[str, ...] = ("cpu", "mem", "disk", "net")
GROUPS: dict[str, tuple[int, ...]] = {
    "cpu": (0, 1, 2), "mem": (3, 4), "disk": (5, 6), "net": (7, 8),
}
FIELD_RESOURCE: tuple[str, ...] = ("cpu", "cpu", "cpu", "mem", "mem", "disk", "disk", "net", "net")
# sigma_min per field in y units (ALGORITHM §1 table)
SIGMA_MIN: tuple[float, ...] = (1.0, 0.2, 1.0, 1.0, 0.1, 0.1, 0.1, 0.1, 0.1)
# encoding kind per field
_KIND: tuple[str, ...] = ("u8", "u8", "u8", "u8", "log", "u16", "u8", "log", "log")
ABSENT_U8 = 255
ABSENT_U16 = 65535
AGE_UNKNOWN = 255
AGE_UNIT_MS = 100

_STRUCT = struct.Struct(">Bq" + "BBBBB" + "H" + "BBB" + "9B")
assert _STRUCT.size == SIG_BYTES


def _round_half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def log_encode(v: float) -> int:
    """enc = min(254, round(16 * log2(1 + v))) for a non-negative rate v."""
    if v is None or v < 0 or math.isnan(v):
        v = 0.0
    return min(254, _round_half_up(16.0 * math.log2(1.0 + v)))


def log_decode(enc: int) -> float:
    """v = 2^(enc/16) - 1."""
    return math.pow(2.0, enc / 16.0) - 1.0


def _u8(x: Optional[float], scale: float = 1.0) -> int:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return ABSENT_U8
    v = _round_half_up(x * scale)
    return max(0, min(254, v))


def _u16(x: Optional[float], scale: float = 1.0) -> int:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return ABSENT_U16
    v = _round_half_up(x * scale)
    return max(0, min(65534, v))


def encode_raw(ts_ms: int, raw: Sequence[int], ages: Sequence[int]) -> str:
    """Pack already-quantised raw field values (ints, absent markers allowed) and
    ages (0..254 in 100 ms units, 255 unknown) into the 40-character string."""
    if len(raw) != 9 or len(ages) != 9:
        raise ValueError("raw and ages must have 9 entries")
    vals = []
    for i, r in enumerate(raw):
        r = int(r)
        if _KIND[i] == "u16":
            if not 0 <= r <= 65535:
                raise ValueError(f"field {FIELDS[i]} out of range: {r}")
        elif not 0 <= r <= 255:
            raise ValueError(f"field {FIELDS[i]} out of range: {r}")
        vals.append(r)
    ag = []
    for a in ages:
        a = int(a)
        if not 0 <= a <= 255:
            raise ValueError(f"age out of range: {a}")
        ag.append(a)
    packed = _STRUCT.pack(VERSION, int(ts_ms), *vals, *ag)
    s = base64.b64encode(packed).decode("ascii")
    assert len(s) == SIG_B64_LEN
    return s


def quantise(values: dict) -> list[int]:
    """Physical values -> raw ints. Keys are field names; missing/None = absent.

    cpu_psi, cpu_steal, mem_psi: percent; cpu_rq: runnable tasks per core;
    mem_swap: KiB/s; disk_lat: ms; disk_qd: I/Os in flight; net_drop, net_rtx: /s.
    """
    out = []
    for i, name in enumerate(FIELDS):
        x = values.get(name)
        kind = _KIND[i]
        if x is None:
            out.append(ABSENT_U16 if kind == "u16" else ABSENT_U8)
        elif kind == "log":
            out.append(log_encode(float(x)))
        elif kind == "u16":
            out.append(_u16(float(x), 10.0))
        elif name == "cpu_rq" or name == "disk_qd":
            out.append(_u8(float(x), 10.0))
        else:
            out.append(_u8(float(x), 1.0))
    return out


def encode(ts_ms: int, values: dict, ages_ms: Optional[dict] = None) -> str:
    """Encode physical values (see ``quantise``) with per-field ages in ms
    (missing/None = unknown = 255)."""
    ages_ms = ages_ms or {}
    ages = []
    for name in FIELDS:
        a = ages_ms.get(name)
        if a is None:
            ages.append(AGE_UNKNOWN)
        else:
            ages.append(max(0, min(254, _round_half_up(float(a) / AGE_UNIT_MS))))
    return encode_raw(ts_ms, quantise(values), ages)


@dataclass(frozen=True)
class Signature:
    version: int
    ts_ms: int
    raw: tuple            # 9 ints, or None where absent
    ages: tuple           # 9 ints in 100 ms units, or None where unknown (255)
    x: tuple              # decoded physical value or None
    y: tuple              # model transform of x or None

    def t_collect(self, i: int) -> Optional[int]:
        """Collection time of field i (ts_ms - 100*age); None if the field or its age is absent."""
        if self.raw[i] is None or self.ages[i] is None:
            return None
        return self.ts_ms - AGE_UNIT_MS * self.ages[i]

    def present(self, i: int) -> bool:
        return self.raw[i] is not None and self.ages[i] is not None


def decode_value(i: int, raw: int) -> float:
    """Raw int -> physical value x (ALGORITHM §1 table)."""
    kind = _KIND[i]
    if kind == "log":
        return log_decode(raw)
    name = FIELDS[i]
    if name in ("cpu_rq", "disk_lat", "disk_qd"):
        return raw / 10.0
    return float(raw)


def transform(i: int, x: float) -> float:
    """Physical value x -> model variable y (ALGORITHM §1 table)."""
    name = FIELDS[i]
    if name in ("cpu_psi", "cpu_steal", "mem_psi", "cpu_rq"):
        return x
    return math.log(1.0 + x)


def decode(s: Optional[str]) -> Optional[Signature]:
    """Decode a base64 signature string. Returns None if undecodable."""
    if s is None or not isinstance(s, str) or len(s) != SIG_B64_LEN:
        return None
    try:
        b = base64.b64decode(s, validate=True)
    except (binascii.Error, ValueError):
        return None
    if len(b) != SIG_BYTES:
        return None
    parts = _STRUCT.unpack(b)
    version = parts[0]
    if version != VERSION:
        return None
    ts_ms = parts[1]
    rawv = parts[2:11]
    agev = parts[11:20]
    raw, ages, xs, ys = [], [], [], []
    for i in range(9):
        r = rawv[i]
        absent = (r == ABSENT_U16) if _KIND[i] == "u16" else (r == ABSENT_U8)
        a = agev[i]
        ages.append(None if a == AGE_UNKNOWN else a)
        if absent:
            raw.append(None); xs.append(None); ys.append(None)
        else:
            x = decode_value(i, r)
            raw.append(r); xs.append(x); ys.append(transform(i, x))
    return Signature(version, ts_ms, tuple(raw), tuple(ages), tuple(xs), tuple(ys))
