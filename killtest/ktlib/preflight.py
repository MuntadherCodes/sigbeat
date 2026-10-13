"""A10 section 9: the pre-flight checklist (`kt preflight`), and section 4/7's outcome-deciding values checked against
the configuration. Read-only: nothing connects to a host or to DigitalOcean. Items that need the author (the token,
the public IP) are MANUAL unless their value is passed in.

  P1  the configuration: loads, no PENDING section, every outcome-deciding value equals A10 (A10_VALUES below)
  P2  code manifest (9.1): results/confirm/CODE_MANIFEST.sha256 exists and matches this tree (generated at the tag)
  P3  gate (9.2, Clarification 2): target scope, crash retries, 15-minute timeout, phi line 1
  P4  one client output file per episode, episode 1's checked after episode 2 (9.3)
  P5  readers' time window (9.4): ingest stops if a node's data end early
  P6  sync rule and captures (9.5): kt-sync --day-end and --captures, compaction history through cqlsh
  P7  nodetool (9.6): invoked only by the schedule's repair step
  P8  public IP inside ssh_allow_cidrs (9.7); MANUAL without --public-ip. The ranges are never printed
  P9  DigitalOcean token (9.7): a new one, valid past the test's end; MANUAL without --token-expires
  P10 laptop analysis (9.8): single-threaded BLAS, bounded memo caches
  P11 the WP9 synthetic dry run passed on this exact code (results/confirm/repro/wp9-dryrun.json)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import ipaddress
import json
import os
import re
import subprocess
from pathlib import Path

from . import config as KC

ROOT = Path(__file__).resolve().parents[1]                 # killtest/
MANIFEST_DIRS = ("bin", "ktlib", "node", "config")

# A10 (sections 3-7, Clarifications 1-4 and WP1) -> the value confirm.yaml must carry. Dotted paths into the config.
A10_VALUES = {
    # day roles (section 7 schedule; section 4 "day 3 -> day 6, day 2 -> days 4-5")
    "days.burn_in": [2, 3], "days.curve": [4, 5], "days.reference": 6, "days.final_training": [4, 5, 6],
    "days.first_test": 7, "days.test": [7, 8, 9, 10], "days.fault": 11,
    # testbed (section 2 items 1-2, section 7)
    "arms.dedicated.nodes": ["d01", "d02", "d03", "d04", "d05", "d06"],
    "arms.dedicated.droplet_size": "c2-2vcpu-4gb", "loadgen_size": "s-4vcpu-8gb", "controller_size": "s-1vcpu-2gb",
    "workload.partitions": 5000000, "workload.replication_factor": 3, "workload.consistency": "QUORUM",
    # field set and budgets (section 3, Clarification 4)
    "analysis.cusum_fields": ["F2", "F3", "F4", "F5", "F7", "D7", "F10", "F11", "LINKR"],
    "analysis.report_only_fields": ["LINK"], "analysis.n_cusums_per_pair": 9, "analysis.target_fa_per_pair_week": 1.0,
    "analysis.choice": "fixed", "analysis.fixed_variants": {"F2": "peer", "F3": "peer", "F7": "peer", "D7": "peer"},
    "analysis.peer_min": 3, "analysis.centring": "per_unit",
    # thresholds (section 4, fixed procedures)
    "analysis.threshold_allowance": 0.27, "analysis.fa_check.kill_threshold_factor": 1.70,
    # healthy checks (section 4 table, quoting PREREG and A2/A3/A5)
    "analysis.design_loss": 0.25, "analysis.bias.go_pooled": 0.10, "analysis.bias.go_node": 0.15,
    "analysis.bias.kill": 0.20, "analysis.bias.ci": 0.90, "analysis.bias.peer_rule": "node_interval",
    "analysis.counts.go_mult_max": 11.4, "analysis.counts.kill_mult_min": 118.0,
    "analysis.counts.cost_reference": "budget", "analysis.noise.go_ratio_max": 1.10,
    "analysis.fa_check.ratio_ub_max": 1.3, "analysis.fa_check.ratio_go_mode": "bias_equivalent",
    "analysis.fa_check.min_ref_excursions": 10, "analysis.fa_check.implied_max_factor": 2.0,
    "analysis.segment_intervals": 42, "analysis.coverage.conditional_below": 0.95,
    "analysis.coverage.no_claim_below": 0.80,
    # detection (section 4 item 1, section 5)
    "analysis.detection.go_median_s": 600, "analysis.detection.kill_median_s_at_50": 600,
    "analysis.detection.window_s": 1200, "analysis.detection.report_lines_s": [120],
    "analysis.detection.losses": [0.10, 0.25, 0.50], "analysis.detection.onsets_per_node": 200,
    "analysis.detection.seed": 4242,
    # undecided rule (section 4, Clarification 3)
    "analysis.power.mode": "reference", "analysis.power.undecided_below": 0.90,
    # real faults (section 4 items 2-3, section 7, Clarification 1)
    "analysis.real_faults.go_lb": 1.0, "analysis.real_faults.kill_lb": 0.75, "analysis.real_faults.count_go_lb": 3.0,
    "analysis.real_faults.count_kill_lb": 1.82, "analysis.real_faults.ci_one_sided": 0.90,
    "analysis.real_faults.skip_first_s": 60, "analysis.real_faults.shift_end_s": 300,
    "analysis.real_faults.censor_s": 900, "analysis.real_faults.single_level": ["cpu_large"],
    "analysis.real_faults.both_loads_required": True, "analysis.real_faults.td_rule": "below_at_onset",
    "analysis.real_faults.slowed_gate": ["ddelay", "mem"],
    "analysis.real_faults.targets": {"net": ["F11", "LINKR"], "ddelay": ["F7"], "cpu": ["F3"], "cpu_large": ["F3"]},
    "analysis.hypotheses": {"H-NET": {"fields": ["F11", "LINKR"], "faults": ["net"]},
                            "H-DISK": {"fields": ["F7"], "faults": ["ddelay"]}},
    # attribution (section 6)
    "analysis.attribution.margin": 1.0,
    "analysis.attribution.resources": {"cpu": ["F2", "F3", "F4"], "memory": ["F5"], "disk": ["F7", "D7"],
                                       "network": ["F10", "F11", "LINKR"]},
    "analysis.attribution.fault_resource": {"net": "network", "ddelay": "disk", "disk": "disk", "cpu": "cpu",
                                            "cpu_large": "cpu", "mem": "memory"},
    # faults (section 7, section 9, Clarification 2)
    "faults.baseline_s": 300, "faults.fault_s": 900, "faults.recovery_s": 600, "faults.recovery_long_s": 900,
    "faults.gate_phi_max": 1.0, "faults.gate_timeout_s": 900, "faults.gate_scope": "target",
    "faults.gate_crash_retries": 3, "faults.per_episode_output": True,
    "faults.code_manifest": "results/confirm/CODE_MANIFEST.sha256", "faults.stress_settle_s": 120,
    "faults.cpu": {"quota_pct": 50, "period_ms": 200, "workers": 2},
    "faults.cpu_large": {"quota_pct": 100, "period_ms": 200, "workers": 2},
    "faults.mem.leave_cache_mb": 300, "faults.ddelay.ms": 1, "faults.net": {"delay_ms": 1, "loss_pct": 0.5},
    "faults.disk_frac_from_probe": True,
    "probes.contention": {"fracs": [0.25, 0.5, 0.75], "level_pct": 60, "minutes": 5, "min_rise_pct": 25,
                          "skip_s": 60},
    "analysis.ingest_max_end_gap_s": 60,
}

# section 7: counts per fault type and load; each node exactly two fault types
A10_EPISODES = {("net", 60): 2, ("net", 85): 2, ("ddelay", 60): 2, ("ddelay", 85): 2, ("disk", 60): 2, ("disk", 85): 2,
                ("cpu", 60): 2, ("cpu", 85): 2, ("cpu_large", 60): 2, ("mem", 60): 2, ("mem", 85): 2}


def _get(cfg, path):
    x = cfg
    for k in path.split("."):
        if not isinstance(x, dict) or k not in x:
            return KeyError
        x = x[k]
    return x


def _same(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) < 1e-12
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def check_a10_values(cfg: dict) -> list[dict]:
    """Every mismatch between the configuration and A10_VALUES / A10_EPISODES (empty: all match)."""
    bad = []
    for path, want in A10_VALUES.items():
        have = _get(cfg, path)
        if have is KeyError or not _same(have, want):
            bad.append({"setting": path, "config": None if have is KeyError else have, "a10": want})
    eps = (cfg.get("faults") or {}).get("episodes") or []
    counts = {}
    per_node = {}
    for e in eps:
        counts[(e["fault"], int(e["level_pct"]))] = counts.get((e["fault"], int(e["level_pct"])), 0) + 1
        per_node.setdefault(e["node"], set()).add(e["fault"])
    if counts != A10_EPISODES:
        bad.append({"setting": "faults.episodes (counts)", "config": {f"{k[0]}@{k[1]}": v for k, v in counts.items()},
                    "a10": {f"{k[0]}@{k[1]}": v for k, v in A10_EPISODES.items()}})
    nodes = (_get(cfg, "arms.dedicated.nodes") or [])
    if sorted(per_node) != sorted(nodes) or any(len(v) != 2 for v in per_node.values()):
        bad.append({"setting": "faults.episodes (two fault types per node)",
                    "config": {k: sorted(v) for k, v in per_node.items()}, "a10": "each of the six nodes: 2 types"})
    for f, lv in counts:
        same = {e["node"] for e in eps if e["fault"] == f and int(e["level_pct"]) == lv}
        if len(same) != 2:
            bad.append({"setting": f"faults.episodes ({f} at {lv}%)", "config": sorted(same), "a10": "2 distinct nodes"})
    if eps and eps[-1]["fault"] != "mem" or any(e["fault"] == "mem" for e in eps[:-4]):
        bad.append({"setting": "faults.episodes (order)", "config": [e["fault"] for e in eps],
                    "a10": "memory last (approved table)"})
    return bad


def manifest_text() -> str:
    r = subprocess.run(["git", "ls-files", "--", *MANIFEST_DIRS], capture_output=True, text=True, cwd=ROOT, check=True)
    files = sorted(p for p in r.stdout.splitlines() if p and "__pycache__" not in p)
    return "".join(f"{hashlib.sha256((ROOT / p).read_bytes()).hexdigest()}  {p}\n" for p in files)


def code_hash() -> str:
    """SHA-256 of the manifest text: one hash for the whole tagged code (bin, ktlib, node, config)."""
    return hashlib.sha256(manifest_text().encode()).hexdigest()


def _src(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _nodetool_calls() -> list[str]:
    """Lines of code (not comments or help text) that would run nodetool."""
    hits = []
    for d in ("bin", "node", "ktlib"):
        for p in sorted((ROOT / d).rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts or p.suffix in (".pyc",):
                continue
            try:
                lines = p.read_text(encoding="utf-8").splitlines()
            except UnicodeDecodeError:
                continue
            for i, l in enumerate(lines, 1):
                s = l.strip()
                if not s or s.startswith("#") or "nodetool" not in s:
                    continue
                hits.append(f"{p.relative_to(ROOT)}:{i}")
    return hits


def run(config_path=None, public_ip: str | None = None, token_expires: str | None = None,
        tfvars: str | None = None, test_end: str | None = None) -> dict:
    res = {}

    def item(k, status, **kw):
        res[k] = {"status": status, **kw}

    cpath = Path(config_path or ROOT / "config" / "confirm.yaml")
    cfg = KC.load(cpath)
    text = cpath.read_text(encoding="utf-8")
    pend = re.search(r"^# PENDING:(.*)$", text, re.M)
    bad = check_a10_values(cfg)
    item("P1 configuration equals A10", "PASS" if (pend and pend.group(1).strip().startswith("none") and not bad)
         else "FAIL", file=str(cpath.relative_to(ROOT)) if cpath.is_relative_to(ROOT) else str(cpath),
         values_checked=len(A10_VALUES) + 4, mismatches=bad, pending=pend.group(1).strip() if pend else "no marker")

    man = cfg["faults"].get("code_manifest")
    mp = ROOT / man if man and not os.path.isabs(man) else Path(man or "")
    if not man:
        item("P2 code manifest", "FAIL", why="faults.code_manifest not set")
    elif not mp.exists():
        item("P2 code manifest", "PENDING", why=f"{man} is generated at the tag (results/confirm/tools/code_manifest.py)")
    else:
        same = mp.read_text(encoding="utf-8") == manifest_text()
        item("P2 code manifest", "PASS" if same else "FAIL", manifest=man,
             files=len(mp.read_text(encoding="utf-8").splitlines()), matches_tree=same)

    f = cfg["faults"]
    kf = _src("bin/kt-faults")
    ok = (f.get("gate_scope") == "target" and f.get("gate_crash_retries") == 3 and f["gate_timeout_s"] == 900
          and f["gate_phi_max"] == 1.0 and '"event": "gate_crash"' in kf and "gate_crashed" in kf
          and 'cmd += ["--target", target]' in kf)
    item("P3 gate: target scope, crashes logged and retried (3 -> gate_crashed), 15-min timeout", "PASS" if ok else "FAIL",
         gate_scope=f.get("gate_scope"), crash_retries=f.get("gate_crash_retries"), timeout_s=f["gate_timeout_s"])
    ok = f.get("per_episode_output") is True and "--seq {9000 + ep.n}" in kf and "len(self.outputs) == 2" in kf
    item("P4 one client output file per episode, episode 1's checked after episode 2", "PASS" if ok else "FAIL")
    gap = _get(cfg, "analysis.ingest_max_end_gap_s")
    item("P5 readers' time window from the data", "PASS" if gap == 60 else "FAIL", ingest_max_end_gap_s=gap)
    ks = _src("bin/kt-sync")
    ok = "--day-end" in ks and "--captures" in ks and "cqlsh" in ks and "compaction_history" in ks
    item("P6 sync after the day's last hourly file; compaction history through cqlsh", "PASS" if ok else "FAIL",
         note="run as: kt-sync --config config/confirm.yaml --day-end <21:00 UTC epoch> --captures")
    calls = _nodetool_calls()
    allowed = {"bin/kt-runner"}                            # run_repairs: the schedule's daily repair step
    other = [c for c in calls if c.split(":")[0] not in allowed and not c.startswith("ktlib/dayplan.py")
             and not c.startswith(("ktlib/config.py", "ktlib/preflight.py"))]
    item("P7 nodetool only in the schedule's repair step", "PASS" if not other else "CHECK",
         repair_step=[c for c in calls if c.split(":")[0] in allowed], other_mentions=other)

    tv = Path(tfvars) if tfvars else ROOT / "infra" / "terraform-confirm" / "confirm.tfvars"
    cidrs = []
    if tv.exists():
        m = re.search(r"^\s*ssh_allow_cidrs\s*=\s*\[(.*?)\]", tv.read_text(encoding="utf-8"), re.M | re.S)
        cidrs = re.findall(r'"([^"]+)"', m.group(1)) if m else []
    if not cidrs:
        item("P8 public IP inside ssh_allow_cidrs", "FAIL", why=f"no ssh_allow_cidrs in {tv.name}")
    elif not public_ip:
        item("P8 public IP inside ssh_allow_cidrs", "MANUAL", ranges=len(cidrs),
             how="kt preflight --public-ip $(curl -s https://api.ipify.org)")
    else:
        inside = any(ipaddress.ip_address(public_ip) in ipaddress.ip_network(c, strict=False) for c in cidrs)
        item("P8 public IP inside ssh_allow_cidrs", "PASS" if inside else "FAIL", ranges=len(cidrs), inside=inside)

    end = dt.date.fromisoformat(test_end) if test_end else None
    if not token_expires:
        item("P9 DigitalOcean token valid past the test", "MANUAL",
             how="a new token (A10 9.7: the current one expires around 1 November); pass --token-expires YYYY-MM-DD"
                 " [--test-end YYYY-MM-DD]")
    else:
        exp = dt.date.fromisoformat(token_expires)
        need = end or (dt.date.today() + dt.timedelta(days=14))
        item("P9 DigitalOcean token valid past the test", "PASS" if exp > need else "FAIL", expires=str(exp),
             must_outlast=str(need))

    kt = _src("bin/kt")
    cu = _src("ktlib/analysis/cusum.py")
    ok = ('os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")' in kt and "lru_cache(maxsize=" in cu)
    item("P10 laptop analysis: single-threaded BLAS, bounded caches", "PASS" if ok else "FAIL",
         note="long jobs: nohup setsid, ulimit -v, OPENBLAS/OMP/MKL_NUM_THREADS=1 (CLAUDE_CONFIRM.md)")

    dp = ROOT / "results" / "confirm" / "repro" / "wp9-dryrun.json"
    if not dp.exists():
        item("P11 synthetic dry run on this code", "FAIL", why=f"{dp.name} missing")
    else:
        d = json.loads(dp.read_text(encoding="utf-8"))
        same = d.get("code_hash") == code_hash()
        item("P11 synthetic dry run on this code", "PASS" if d.get("all_pass") and same else "FAIL",
             all_pass=d.get("all_pass"), same_code=same, checks=len(d.get("results", {})))
    fails = [k for k, v in res.items() if v["status"] in ("FAIL", "CHECK")]
    return {"time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "code_hash": code_hash(),
            "items": res, "fails": fails, "manual": [k for k, v in res.items() if v["status"] == "MANUAL"],
            "pending": [k for k, v in res.items() if v["status"] == "PENDING"]}
