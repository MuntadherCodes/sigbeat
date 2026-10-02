import json
import os
import subprocess
import sys

import pandas as pd

from conftest import ANALYSIS, SYNTHETIC


def test_default_configuration_rule():
    import numpy as np
    import sweeps as SW
    lam = "lambda_M_spike_union"
    grid = SW.DEFAULT_RULE_GRID
    assert grid[0] == 0.0 and len(grid) == 21 and grid[-1] == 2.0 and np.all(np.diff(grid) > 0)

    def curves(sig_td, rel_td):
        rows = [("phi-cassandra", 8.0, 0.0, 100.0), ("phi-cassandra", 2.0, 3.0, 80.0)]     # baselines are ignored
        rows += [("sigphi", thr, l, t) for thr, l, t in sig_td]
        rows += [("sigphi-rel", thr, l, t) for thr, l, t in rel_td]
        return pd.DataFrame(rows, columns=["detector", "threshold", lam, "median_T_D"])

    sig = [(12.0, 0.0, 30.0), (8.0, 1.0, 20.0), (4.0, 3.0, 10.0)]
    # sigphi-rel strictly lower over the whole grid (incl. lambda = 0) -> sigphi-rel
    dc = SW.default_configuration(curves(sig, [(12.0, 0.0, 25.0), (8.0, 1.0, 15.0), (4.0, 3.0, 5.0)]))
    assert dc["default"] == "sigphi-rel" and dc["ablation"] == "sigphi" and dc["evaluable"]
    assert dc["n_points"] == 21 and dc["n_rel_lower"] == 21 and dc["points"][0]["lambda_M"] == 0.0
    # equal at lambda = 0 (tie), lower elsewhere -> sigphi
    dc = SW.default_configuration(curves(sig, [(12.0, 0.0, 30.0), (8.0, 1.0, 15.0), (4.0, 3.0, 5.0)]))
    assert dc["default"] == "sigphi" and dc["n_ties"] == 1 and dc["n_rel_lower"] == 20
    # lower at low lambda, higher at high lambda (mixed) -> sigphi
    dc = SW.default_configuration(curves(sig, [(12.0, 0.0, 25.0), (8.0, 1.0, 15.0), (4.0, 3.0, 40.0)]))
    assert dc["default"] == "sigphi" and dc["n_sig_lower"] > 0 and dc["n_rel_lower"] > 0
    # sigphi-rel only defined at lambda >= 0.5: compared only there, still strictly lower -> sigphi-rel
    dc = SW.default_configuration(curves(sig, [(8.0, 0.5, 15.0), (4.0, 3.0, 5.0)]))
    assert dc["default"] == "sigphi-rel" and 0 < dc["n_points"] < 21 and all(p["lambda_M"] >= 0.5 for p in dc["points"])
    # no overlap of the lambda ranges inside [0, 2] -> not evaluable, sigphi by the tie rule
    dc = SW.default_configuration(curves(sig, [(12.0, 5.0, 1.0), (8.0, 6.0, 1.0)]))
    assert dc["default"] == "sigphi" and not dc["evaluable"] and dc["n_points"] == 0
    # one configuration missing / empty input -> sigphi, not evaluable
    dc = SW.default_configuration(curves(sig, []))
    assert dc["default"] == "sigphi" and not dc["evaluable"]
    dc = SW.default_configuration(pd.DataFrame())
    assert dc["default"] == "sigphi" and not dc["evaluable"]


def test_end_to_end_on_synthetic(tmp_path):
    out = tmp_path / "results"
    r = subprocess.run([sys.executable, os.path.join(ANALYSIS, "run_analysis.py"), "--campaigns", SYNTHETIC,
                        "--out", str(out), "--sweeps", "none", "--jobs", "2"], capture_output=True, text=True, timeout=1800)
    assert r.returncode == 0, r.stderr[-2000:]
    assert (out / "RESULTS.md").is_file()
    text = (out / "RESULTS.md").read_text(encoding="utf-8")
    assert "{{" not in text                    # every placeholder filled
    assert "SIG-φ detects fail-slow faults" in text
    # amendment A1: two H1 tables, four H3 rows, the default-configuration statement
    assert "### H1, configuration `sigphi`" in text and "### H1, configuration `sigphi-rel`" in text
    for row in ("| sigphi | spike |", "| sigphi | spike-single |", "| sigphi-rel | spike |", "| sigphi-rel | spike-single |"):
        assert row in text, row
    assert "**Default configuration: `sigphi`" in text and "ablation: `sigphi-rel`" in text
    assert "λ_M spike_single" in text and "P_A spike_single" in text
    for t in ("h1_cells.csv", "td_episodes.csv", "mistakes_pooled.csv", "confusion.csv", "confusion_sigphi-rel.csv",
              "overhead.csv", "h3.csv", "h3_coordinator_split.csv", "h4.csv", "spike_mistakes.csv"):
        assert (out / "tables" / t).is_file()
    h1 = pd.read_csv(out / "tables" / "h1_cells.csv")
    assert len(h1) == 24 and set(h1["config"]) == {"sigphi", "sigphi-rel"}
    h3 = pd.read_csv(out / "tables" / "h3.csv")
    assert len(h3) == 4 and set(h3["spike kind"]) == {"spike", "spike-single"}
    spk = pd.read_csv(out / "tables" / "spike_mistakes.csv")
    ss = spk[(spk["spike_kind"] == "spike-single") & (spk["detector"] == "sigphi")].iloc[0]
    assert ss["coordinator"] == "n02" and ss["mistakes_coord"] > 0 and ss["mistakes_other"] == 0
    crash = pd.read_csv(out / "tables" / "crash_td.csv")
    assert "sigphi-rel" in set(crash["detector"])
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["default_configuration"] == "sigphi" and summary["ablation_configuration"] == "sigphi-rel"
    assert summary["default_rule"]["evaluable"] is False and summary["default_rule"]["grid"][0] == 0.0
    assert "description" in summary["default_rule"] and (out / "tables" / "default_rule_points.csv").is_file()
    assert len(summary["H3_rows"]) == 4 and set(summary["H1_by_config"]) == {"sigphi", "sigphi-rel"}
    assert set(summary["H4_by_config"]) == {"sigphi", "sigphi-rel"} and "D_single" in summary
    assert (out / "figures" / "fig_td_boxplots.pdf").is_file()
    assert (out / "figures" / "fig_attribution_confusion.png").is_file()
    assert (out / "figures" / "fig_attribution_confusion_sigphi-rel.pdf").is_file()
    assert (out / "figures" / "fig_spike_kinds.pdf").is_file()
    assert (out / "replay" / "synthetic-2026-09-22" / "nodes" / "n01" / "events.jsonl").is_file()
    # second run reuses the cached replay and gives the same summary
    r2 = subprocess.run([sys.executable, os.path.join(ANALYSIS, "run_analysis.py"), "--campaigns", SYNTHETIC,
                         "--out", str(out), "--sweeps", "none", "--jobs", "2"], capture_output=True, text=True, timeout=1800)
    assert r2.returncode == 0 and "loading cached replay" in r2.stdout
    assert json.loads((out / "summary.json").read_text(encoding="utf-8")) == summary
