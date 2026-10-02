"""Java <-> Python replay equivalence on the synthetic campaign (DATA_FORMATS.md).

Runs `java -jar <jar> replay --campaign <synthetic> --out <tmp>` when the jar exists at
../detector/sigphi-core/target/sigphi-core-1.0.0.jar (relative to the repo root) or at
$SIGPHI_JAR, and compares its nodes/<monitor>/events.jsonl with Python's: identical
transitions (t, target, detector, from, to; attribution for sigphi; oob_flag for phi-oob),
levels within 1e-6 on every line, sigphi components within 1.1e-3 (3-decimal rounding may
differ in the last digit between the two languages). Skips if the jar is absent.
"""
import json
import os
import shutil
import subprocess
import sys

import pytest

from conftest import ANALYSIS, SYNTHETIC

REPO = os.path.dirname(ANALYSIS)
JAR = os.environ.get("SIGPHI_JAR") or os.path.join(REPO, "detector", "sigphi-core", "target", "sigphi-core-1.0.0.jar")
TOL = 1e-6
COMP_TOL = 1.1e-3


def _load(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            key = (r["kind"], int(r["t"]), r["target"], r["detector"])
            out.setdefault(key, []).append(r)
    return out


# The synthetic campaign has 3 nodes, so with the default min_peers=3 the peer median of sigphi-rel is
# never applied; the second parameter set lowers it to 1 so the median subtraction itself is compared.
@pytest.mark.parametrize("extra_args", [[], ["--detectors", "sigphi", "sigphi-rel", "--sigphi-rel", "min_peers=1"]],
                         ids=["defaults", "sigphi-rel-min_peers=1"])
@pytest.mark.skipif(not os.path.isfile(JAR) or shutil.which("java") is None,
                    reason=f"Java replayer not available ({JAR})")
def test_java_python_equivalence(tmp_path, extra_args):
    jout = tmp_path / "java"
    pout = tmp_path / "python"
    jargs = list(extra_args)
    if "--detectors" in jargs:   # the Java CLI takes a comma-separated list
        i = jargs.index("--detectors")
        keys = []
        while i + 1 < len(jargs) and not jargs[i + 1].startswith("--"):
            keys.append(jargs.pop(i + 1))
        jargs.insert(i + 1, ",".join(keys))
    subprocess.run(["java", "-jar", JAR, "replay", "--campaign", SYNTHETIC, "--out", str(jout)] + jargs,
                   check=True, capture_output=True, text=True, timeout=1800)
    subprocess.run([sys.executable, os.path.join(ANALYSIS, "replay.py"), "--campaign", SYNTHETIC, "--out", str(pout)] + extra_args,
                   check=True, capture_output=True, text=True, timeout=1800)
    monitors = sorted(p for p in os.listdir(pout / "nodes"))
    assert monitors, "python replay produced no monitors"
    n_lines = 0
    for m in monitors:
        jp = jout / "nodes" / m / "events.jsonl"
        assert jp.is_file(), f"java replay missing {jp}"
        J = _load(jp)
        P = _load(pout / "nodes" / m / "events.jsonl")
        jt = sorted(k for k in J if k[0] == "transition")
        pt = sorted(k for k in P if k[0] == "transition")
        assert jt == pt, f"{m}: transition sets differ (java {len(jt)}, python {len(pt)}); first diff: {sorted(set(jt) ^ set(pt))[:5]}"
        assert set(J) == set(P), f"{m}: sample/transition keys differ: {sorted(set(J) ^ set(P))[:5]}"
        for key in P:
            pl, jl = P[key], J[key]
            assert len(pl) == len(jl), f"{m}: {key} multiplicity differs"
            for a, b in zip(pl, jl):
                n_lines += 1
                assert abs(float(a["level"]) - float(b["level"])) <= TOL, f"{m}: level differs at {key}: py {a['level']} java {b['level']}"
                if key[0] == "transition":
                    assert (a["from"], a["to"]) == (b["from"], b["to"]), f"{m}: direction differs at {key}"
                else:
                    assert bool(a["suspect"]) == bool(b["suspect"]), f"{m}: suspect differs at {key}"
                if key[3] in ("sigphi", "sigphi-rel"):
                    assert a.get("attribution") == b.get("attribution"), f"{m}: attribution differs at {key}"
                    assert a.get("sig_age_ms") == b.get("sig_age_ms"), f"{m}: sig_age_ms differs at {key}"
                    ca, cb = a.get("components") or {}, b.get("components") or {}
                    assert set(ca) == set(cb), f"{m}: component sets differ at {key}: {ca} vs {cb}"
                    for c in ca:
                        assert abs(float(ca[c]) - float(cb[c])) <= COMP_TOL, f"{m}: component {c} differs at {key}"
                    pa_, pb_ = a.get("peer_median") or {}, b.get("peer_median") or {}
                    assert set(pa_) == set(pb_), f"{m}: peer_median sets differ at {key}"
                    for c in pa_:
                        assert abs(float(pa_[c]) - float(pb_[c])) <= COMP_TOL, f"{m}: peer_median {c} differs at {key}"
                if key[3] == "phi-oob":
                    assert bool(a.get("oob_flag")) == bool(b.get("oob_flag")), f"{m}: oob_flag differs at {key}"
    assert n_lines > 0
