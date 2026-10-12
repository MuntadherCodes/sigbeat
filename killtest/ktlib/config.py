"""Load the pre-registered kill-test configuration and derive the constants every stage shares."""
from __future__ import annotations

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
}
# Numeric settings: (default, minimum exclusive); None = unused.
OPTIONAL_NUMERIC = {
    ("analysis", "centring_ridge"): (None, 0.0),                            # used only with centring: ridge
}


def optional(cfg: dict, path: tuple):
    """An A10 setting's value, or its default when the key is absent."""
    node = cfg
    for k in path:
        if not isinstance(node, dict) or k not in node:
            return OPTIONAL_SWITCHES[path][0] if path in OPTIONAL_SWITCHES else OPTIONAL_NUMERIC[path][0]
        node = node[k]
    return node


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
