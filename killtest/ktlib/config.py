"""Load the pre-registered kill-test configuration and derive the constants every stage shares."""
from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = PACKAGE_ROOT / "config" / "killtest.yaml"


def load(path: str | os.PathLike | None = None) -> dict:
    """Read killtest.yaml (or a .json copy). KT_CONFIG overrides the default path."""
    p = Path(path or os.environ.get("KT_CONFIG") or DEFAULT_CONFIG)
    text = p.read_text(encoding="utf-8")
    if p.suffix in (".yaml", ".yml"):
        try:
            import yaml  # Ubuntu cloud images ship python3-yaml (cloud-init depends on it)
        except ImportError:  # pragma: no cover - exercised only on hosts without PyYAML
            alt = p.with_suffix(".json")
            if alt.exists():
                return json.loads(alt.read_text(encoding="utf-8"))
            raise SystemExit(f"PyYAML is missing: apt install python3-yaml, or provide {alt}")
        cfg = yaml.safe_load(text)
    else:
        cfg = json.loads(text)
    _normalise(cfg)
    return cfg


def _normalise(cfg: dict) -> None:
    seeds = cfg.get("schedule", {}).get("day_seeds", {})
    cfg["schedule"]["day_seeds"] = {int(k): int(v) for k, v in seeds.items()}
    check_switches(cfg)


# The day-0 amendment and choice switches of PREREG.md §11 and their allowed values (first = the default).
SWITCHES = {
    ("analysis", "choice_rule"): ("go_column", "kill_column"),                 # C1
    ("analysis", "centre_curves"): (True, False),                              # A4
    ("analysis", "exclude_hotspot_coordinator"): (True, False),                # A7
    ("analysis", "bias", "peer_rule"): ("node_interval", "pooled"),            # A5
    ("analysis", "counts", "cost_reference"): ("budget", "own_rate"),          # A3
    ("analysis", "fa_check", "ratio_go_mode"): ("bias_equivalent", "fixed"),   # A2
}


# A3's numeric parts: (path, minimum). 0 reverts to the plan.
NUMERIC_SWITCHES = {
    ("analysis", "count_llr_min_mu"): 0.0,
    ("analysis", "fa_check", "min_ref_excursions"): 0,
}


# Settings added after the kill test for amendment A10 (results/confirm/IMPLEMENT_A10.md). They are optional: a missing
# key takes the default, the kill test's behaviour, so config/killtest.yaml and its hash stay as frozen. Defaults are
# never written into the configuration. Choice settings: allowed values, the first is the default.
OPTIONAL_SWITCHES = {
    ("analysis", "centring"): ("solve", "bin_means", "ridge", "per_unit"),  # A10 section 8 and its WP1 clarification
    ("analysis", "choice"): ("search", "fixed"),                            # A10: no choice step (WP4)
    # A10 Clarification 3 (WP5): "curve" = the kill test's power stage (curve-day residuals in-sample, primaries,
    # pooled rule, recommends the test days); "reference" = the reference day's residuals against the curve-day
    # curves, the judged variants, A5's per-node rule for peer variants, len(final_training) training and
    # len(test) test days on the arm's nodes
    ("analysis", "power", "mode"): ("curve", "reference"),
}
# Numeric settings: (default, minimum exclusive); None = unused.
OPTIONAL_NUMERIC = {
    ("analysis", "centring_ridge"): (None, 0.0),                            # used only with centring: ridge
    ("analysis", "peer_min"): (1, 0.0),             # A10 section 3: peers needed for a peer-relative residual (WP5)
    ("analysis", "power", "undecided_below"): (None, 0.0),  # A10 section 4: between -> undecided below this power
}


# Structured settings (WP6): default and a check that returns an error text or None.
def _is_list_of(x, typ):
    return isinstance(x, list) and all(isinstance(v, typ) and not isinstance(v, bool) for v in x)


FAULT_TYPES = ("cpu", "cpu_large", "mem", "disk", "ddelay", "net")
OPTIONAL_OTHER = {
    # A10 section 5: the synthetic detection window (s); 600 = the kill test (60 intervals of 10 s)
    ("analysis", "detection", "window_s"): (600, lambda v: None if isinstance(v, int) and not isinstance(v, bool)
                                            and v > 0 and v % 10 == 0 else "a whole number of seconds, multiple of 10"),
    # A10 section 5: lines also reported, labelled (s); e.g. [120] = the kill test's 2-minute line
    ("analysis", "detection", "report_lines_s"): (None, lambda v: None if _is_list_of(v, (int, float)) and v
                                                  else "a non-empty list of seconds"),
    # A10 Clarification 1: the shift window ends this long after onset (None = at the fault's end, the kill test)
    ("analysis", "real_faults", "shift_end_s"): (None, lambda v: None if isinstance(v, (int, float)) and
                                                 not isinstance(v, bool) and v > 0 else "a number of seconds > 0"),
    # PREREG:213 / A10 section 4 item 2: fault types judged at 60% alone
    ("analysis", "real_faults", "single_level"): (["cpu_large", "ddelay"], lambda v: None if _is_list_of(v, str)
                                                  and set(v) <= set(FAULT_TYPES) else "a list of fault types"),
    # A10 section 4: a fault type without a qualifying episode at 60% or at 85% is not evaluable
    ("analysis", "real_faults", "both_loads_required"): (False, lambda v: None if isinstance(v, bool) else "true/false"),
    # fault type -> judged fields (None = episodes.TARGETS, the kill test)
    ("analysis", "real_faults", "targets"): (None, lambda v: None if isinstance(v, dict) and set(v) <= set(FAULT_TYPES)
                                             and all(_is_list_of(x, str) for x in v.values())
                                             else "a mapping of fault types to lists of fields"),
    # A10 sections 6-7: measure every judged field in every episode (T_D by any field, attribution)
    ("analysis", "real_faults", "all_fields"): (False, lambda v: None if isinstance(v, bool) else "true/false"),
    # A10 section 7: T_D from the first crossing by a CUSUM below its threshold at onset ("below_at_onset"); the kill
    # test counts any crossing after onset ("first_crossing")
    ("analysis", "real_faults", "td_rule"): ("first_crossing", lambda v: None if v in ("first_crossing",
                                                                                       "below_at_onset")
                                             else "first_crossing or below_at_onset"),
    # A10 section 4: these fault types count only where the node measurably slowed (Jolokia local read latency)
    ("analysis", "real_faults", "slowed_gate"): ([], lambda v: None if _is_list_of(v, str) and set(v) <=
                                                 set(FAULT_TYPES) else "a list of fault types"),
    # A10 section 4: hypotheses {name: {fields: [...], faults: [...]}}, confirmed when any field's final is go
    ("analysis", "hypotheses"): (None, lambda v: None if isinstance(v, dict) and all(
        isinstance(h, dict) and _is_list_of(h.get("fields"), str) and _is_list_of(h.get("faults"), str)
        for h in v.values()) else "a mapping of names to {fields: [...], faults: [...]}"),
    # A10 section 6: attribution {resources: {name: [fields]}, fault_resource: {fault: name}, margin: 1.0}
    ("analysis", "attribution"): (None, lambda v: None if isinstance(v, dict) and isinstance(v.get("resources"), dict)
                                  and isinstance(v.get("fault_resource"), dict) and isinstance(v.get("margin"),
                                                                                                (int, float))
                                  else "{resources: {...}, fault_resource: {...}, margin: number}"),
    # A10 section 8: reports beside the verdict (descriptive): exploratory CPU bins, knee variants, diagnostics
    ("analysis", "reports"): (None, lambda v: None if isinstance(v, dict) else "a mapping"),
    # A10 9.4: ingest stops if a node has no data, or its last record ends more than this before the requested
    # days' window (taken from the runner's steps, i.e. from the data); None = the kill test (no check)
    ("analysis", "ingest_max_end_gap_s"): (None, lambda v: None if isinstance(v, (int, float)) and
                                           not isinstance(v, bool) and v > 0 else "a number of seconds > 0"),
}


def optional(cfg: dict, path: tuple):
    """An A10 setting's value, or its default when the key is absent."""
    node = cfg
    for k in path:
        if not isinstance(node, dict) or k not in node:
            if path in OPTIONAL_SWITCHES:
                return OPTIONAL_SWITCHES[path][0]
            if path in OPTIONAL_NUMERIC:
                return OPTIONAL_NUMERIC[path][0]
            return copy.deepcopy(OPTIONAL_OTHER[path][0])
        node = node[k]
    return node


# The kill test's CUSUM set (fields.CUSUM_FIELDS; kept here too so config needs no analysis import).
KILLTEST_CUSUM_FIELDS = ("F2", "F3", "F4", "F5", "F7", "F10", "F11", "LINK", "LINKR")

# Day roles (A10, WP4). Optional top-level `days:` block; missing keys take the kill test's roles.
#   burn_in         days kept but not used for training (informational)
#   curve           the days the threshold reference's curve is fitted on
#   reference       the day whose residuals against that curve set the thresholds and the references
#   final_training  the days the frozen curves are refitted on
#   first_test      the first sealed day: no ingest of it, or of any later day, before the freeze
#   test            the sealed test days of the verdict (None: from the sample-size rule, as in the kill test)
#   fault           the fault day
DAY_DEFAULTS = {"burn_in": [], "curve": [2], "reference": 3, "final_training": [2, 3], "first_test": 4,
                "test": None, "fault": 6}


def days(cfg: dict) -> dict:
    """The day roles: the config's `days:` block over DAY_DEFAULTS (never written into the configuration)."""
    d = {k: (list(v) if isinstance(v, list) else v) for k, v in DAY_DEFAULTS.items()}
    d.update({k: (list(v) if isinstance(v, list) else v) for k, v in ((cfg or {}).get("days") or {}).items()})
    return d


def days_text(ds) -> str:
    """'day 2', 'days 2-3', 'days 4-6', or 'days 2, 4' for a list of days."""
    ds = sorted(int(x) for x in ds)
    if len(ds) == 1:
        return f"day {ds[0]}"
    if ds == list(range(ds[0], ds[-1] + 1)):
        return f"days {ds[0]}-{ds[-1]}"
    return "days " + ", ".join(map(str, ds))


def _check_days(cfg: dict) -> None:
    blk = cfg.get("days")
    if blk is None:
        return
    if not isinstance(blk, dict):
        raise SystemExit("config: days must be a mapping")
    bad = sorted(set(blk) - set(DAY_DEFAULTS))
    if bad:
        raise SystemExit(f"config: days.{bad[0]} is not a day role (allowed: {', '.join(DAY_DEFAULTS)})")
    d = days(cfg)

    def is_day(x):
        return isinstance(x, int) and not isinstance(x, bool) and x >= 1

    for k in ("burn_in", "curve", "final_training") + (("test",) if d["test"] is not None else ()):
        if not isinstance(d[k], list) or not all(is_day(x) for x in d[k]) or len(set(d[k])) != len(d[k]):
            raise SystemExit(f"config: days.{k} must be a list of distinct day numbers, not {d[k]!r}")
    for k in ("reference", "first_test", "fault"):
        if not is_day(d[k]):
            raise SystemExit(f"config: days.{k} must be a day number, not {d[k]!r}")
    if not d["curve"] or not d["final_training"]:
        raise SystemExit("config: days.curve and days.final_training must not be empty")
    if d["reference"] in d["curve"]:
        raise SystemExit("config: days.reference must not be a curve day (its residuals are out of sample)")
    training = set(d["curve"]) | {d["reference"]} | set(d["final_training"]) | set(d["burn_in"])
    if max(training) >= d["first_test"]:
        raise SystemExit(f"config: every burn-in and training day must come before days.first_test = {d['first_test']}")
    if set(d["burn_in"]) & (set(d["curve"]) | {d["reference"]} | set(d["final_training"])):
        raise SystemExit("config: a burn-in day cannot also be a training day")
    if d["test"] is not None and (not d["test"] or min(d["test"]) < d["first_test"]):
        raise SystemExit("config: days.test must be non-empty and start at or after days.first_test")
    if d["fault"] < d["first_test"] or (d["test"] is not None and d["fault"] <= max(d["test"])):
        raise SystemExit("config: days.fault must come after the test days")


def cusum_fields(cfg: dict) -> list[str]:
    """The deployed CUSUM set (analysis.cusum_fields; default the kill test's nine)."""
    v = ((cfg or {}).get("analysis") or {}).get("cusum_fields")
    return list(KILLTEST_CUSUM_FIELDS) if v is None else list(v)


def report_only_fields(cfg: dict) -> list[str]:
    """Fields computed and judged at the same per-CUSUM budget but reported only: outside the resource roll-up and
    the episode gate (analysis.report_only_fields; default none). A10 Clarification 4: LINK."""
    v = ((cfg or {}).get("analysis") or {}).get("report_only_fields")
    return [] if v is None else list(v)


def judged_fields(cfg: dict) -> list[str]:
    """Every field that gets a frozen model and a verdict: the CUSUM set, then the report-only fields."""
    return cusum_fields(cfg) + [f for f in report_only_fields(cfg) if f not in cusum_fields(cfg)]


def _check_fields(cfg: dict) -> None:
    a = cfg["analysis"]
    for k in ("cusum_fields", "report_only_fields"):
        v = a.get(k)
        if v is not None and (not isinstance(v, list) or not all(isinstance(x, str) for x in v)
                              or len(set(v)) != len(v)):
            raise SystemExit(f"config: analysis.{k} must be a list of distinct field names")
    if a.get("cusum_fields") is not None and not a["cusum_fields"]:
        raise SystemExit("config: analysis.cusum_fields must not be empty")
    both = set(cusum_fields(cfg)) & set(report_only_fields(cfg))
    if both:
        raise SystemExit(f"config: {sorted(both)} cannot be both a CUSUM field and report-only")
    fv = a.get("fixed_variants")
    if fv is not None and (not isinstance(fv, dict) or not all(isinstance(k, str) and isinstance(x, str)
                                                                for k, x in fv.items())):
        raise SystemExit("config: analysis.fixed_variants must map field names to variant names")
    if fv and optional(cfg, ("analysis", "choice")) != "fixed":
        raise SystemExit("config: analysis.fixed_variants is used only with analysis.choice: fixed")


# Fault-day settings added for A10 (WP7), all optional; absent = the kill test's runner.
FAULT_SETTINGS = {
    "episodes": None,             # [{fault, level_pct, node, long_recovery?}] in run order; None = the kill test's matrix
    "gate_scope": "arm",          # target: the target node's CUSUMs and the monitors' LINKR CUSUMs to it (A10 sec. 7)
    "gate_crash_retries": None,   # A10 Clarification 2: consecutive gate crashes before starting flagged gate_crashed
    "per_episode_output": False,  # A10 9.3: one client output file per episode, checked after episode 2
    "code_manifest": None,        # A10 9.1: path (from killtest/) of the SHA-256 manifest the runner checks first
    "dead_man_s": None,           # every node fault ends by itself after this (kt-fault.sh KT_FAULT_MAX_S; 900)
    "disk_frac_from_probe": False,   # A10 section 7: contention size per node from kt-probe contention
}


def fault_setting(cfg: dict, key: str):
    return ((cfg or {}).get("faults") or {}).get(key, FAULT_SETTINGS[key])


def _check_faults(cfg: dict) -> None:
    f = cfg.get("faults") or {}
    if f.get("gate_scope", "arm") not in ("arm", "target"):
        raise SystemExit("config: faults.gate_scope must be arm or target")
    r = f.get("gate_crash_retries")
    if r is not None and (isinstance(r, bool) or not isinstance(r, int) or r < 1):
        raise SystemExit("config: faults.gate_crash_retries must be a whole number >= 1")
    for k in ("per_episode_output", "disk_frac_from_probe"):
        if not isinstance(f.get(k, False), bool):
            raise SystemExit(f"config: faults.{k} must be true or false")
    dm = f.get("dead_man_s")
    if dm is not None and (isinstance(dm, bool) or not isinstance(dm, int) or dm <= int(f.get("fault_s", 0)) + 60):
        raise SystemExit("config: faults.dead_man_s must be a whole number of seconds above fault_s + 60")
    if dm is None and int(f.get("fault_s", 0)) + 60 >= 900:
        raise SystemExit("config: faults.fault_s needs faults.dead_man_s: kt-fault.sh ends every fault after 900 s "
                         "by default")
    eps = f.get("episodes")
    if eps is None:
        return
    nodes = {n for spec in cfg.get("arms", {}).values() for n in spec["nodes"]}
    if not isinstance(eps, list) or not eps:
        raise SystemExit("config: faults.episodes must be a non-empty list")
    for i, e in enumerate(eps, start=1):
        if not isinstance(e, dict) or e.get("fault") not in FAULT_TYPES or e.get("node") not in nodes \
                or not isinstance(e.get("level_pct"), int) or isinstance(e.get("level_pct"), bool):
            raise SystemExit(f"config: faults.episodes[{i}] needs fault (one of {', '.join(FAULT_TYPES)}), level_pct "
                             f"(whole percent) and node (one of the arms' nodes): {e!r}")


def _get(cfg: dict, path: tuple):
    node = cfg
    for k in path:
        if not isinstance(node, dict) or k not in node:
            raise SystemExit(f"config: {'.'.join(path)} is missing (PREREG.md §11 lists every switch; a misspelt key "
                             f"would silently keep the default)")
        node = node[k]
    return node


def check_switches(cfg: dict) -> None:
    """Refuse a missing or misspelt switch, or a value outside its list, at load time rather than deep inside a
    stage. Configurations without an analysis section (tools that only need the schedule) are not checked."""
    if "analysis" not in cfg:
        return
    for path, allowed in SWITCHES.items():
        v = _get(cfg, path)
        if not any(v is a if isinstance(a, bool) else v == a for a in allowed):
            raise SystemExit(f"config: {'.'.join(path)} = {v!r}; allowed: {', '.join(map(str, allowed))}")
    for path, lo in NUMERIC_SWITCHES.items():
        v = _get(cfg, path)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < lo or (isinstance(lo, int) and
                                                                               not float(v).is_integer()):
            raise SystemExit(f"config: {'.'.join(path)} = {v!r}; must be a number >= {lo}"
                             + (" (a whole number)" if isinstance(lo, int) else ""))
    for path, allowed in OPTIONAL_SWITCHES.items():
        v = optional(cfg, path)
        if v not in allowed or isinstance(v, bool):
            raise SystemExit(f"config: {'.'.join(path)} = {v!r}; allowed: {', '.join(map(str, allowed))}")
    for path, (default, lo) in OPTIONAL_NUMERIC.items():
        v = optional(cfg, path)
        if v is not default and (isinstance(v, bool) or not isinstance(v, (int, float)) or not v > lo):
            raise SystemExit(f"config: {'.'.join(path)} = {v!r}; must be a number > {lo}")
    for k in ("centering", "centering_ridge", "centring_mode"):     # misspellings would silently keep the default
        if k in cfg["analysis"]:
            raise SystemExit(f"config: analysis.{k} is not a setting (did you mean analysis.centring?)")
    for path, (default, check) in OPTIONAL_OTHER.items():
        v = optional(cfg, path)
        err = None if v == default and (v is None or type(v) is type(default)) else check(v)
        if err:
            raise SystemExit(f"config: {'.'.join(path)} = {v!r}; must be {err}")
    pm = optional(cfg, ("analysis", "peer_min"))
    if isinstance(pm, bool) or not isinstance(pm, int):
        raise SystemExit(f"config: analysis.peer_min = {pm!r}; must be a whole number >= 1")
    ub = optional(cfg, ("analysis", "power", "undecided_below"))
    if ub is not None and (ub > 1 or optional(cfg, ("analysis", "power", "mode")) != "reference"):
        raise SystemExit("config: analysis.power.undecided_below must be in (0, 1] and needs analysis.power.mode: "
                         "reference")
    _check_days(cfg)
    _check_fields(cfg)
    _check_faults(cfg)
    if optional(cfg, ("analysis", "centring")) == "ridge" and optional(cfg, ("analysis", "centring_ridge")) is None:
        raise SystemExit("config: analysis.centring = ridge needs analysis.centring_ridge (a number > 0)")


def delta0(cfg: dict) -> float:
    """Design shift Δ0 = ln(1/(1-s)) for the design capacity loss s."""
    return math.log(1.0 / (1.0 - float(cfg["analysis"]["design_loss"])))


def intervals_per_week(cfg: dict) -> int:
    return int(7 * 24 * 3600 // int(cfg["interval_s"]))


def target_arl(cfg: dict) -> float:
    """Average run length to a false alarm that one CUSUM must reach: 1/9 of the per-pair weekly budget."""
    a = cfg["analysis"]
    return intervals_per_week(cfg) * float(a["n_cusums_per_pair"]) / float(a["target_fa_per_pair_week"])


def arm_of(cfg: dict, node: str) -> str:
    for arm, spec in cfg["arms"].items():
        if node in spec["nodes"]:
            return arm
    raise KeyError(f"node {node!r} is in no arm")


def all_nodes(cfg: dict) -> list[str]:
    return [n for spec in cfg["arms"].values() for n in spec["nodes"]]


def hotspot_node(cfg: dict, arm: str, day: int) -> str:
    """Coordinator for the hotspot segment: rotates through the arm's nodes, one per healthy day."""
    nodes = cfg["arms"][arm]["nodes"]
    return nodes[(int(day) - 2) % len(nodes)]
