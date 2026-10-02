# SIG-φ evaluation results

Generated {{generated}} by `analysis/run_analysis.py` (seed {{seed}}) from {{n_campaigns}} campaign(s): {{campaign_ids}}.
Sweeps mode: {{sweeps_mode}}. Everything below is computed from the JSONL files with no manual step (PROTOCOL §7).

## Campaign validity (PROTOCOL §9)

A campaign is valid only if ≥ 90 % of its planned episodes completed with status `ok`.

{{validity_table}}

{{validity_note}}

## Default configuration (PROTOCOL §11, amendment A1)

Two SIG-φ configurations are evaluated on the same traces: `sigphi` (per-node baselines, §5) and `sigphi-rel` (peer-relative resource components, ALGORITHM §4.5). The paper's default is chosen by the pre-registered rule of §11 A1, which compares the two configurations directly and involves no baseline: each configuration's threshold-sweep curve of median fail-slow T_D against λ_M — λ_M measured over the *union* of the two spike-control windows only — is reduced to its lower envelope and interpolated on a common λ_M grid over [0, 2 h⁻¹] ({0} ∪ 20 log-spaced points in [0.01, 2]; λ_M = 0 is the best T_D achievable with no spike mistakes); `sigphi-rel` becomes the default iff its T_D is strictly lower at every grid point where both envelopes are defined (at least one such point), otherwise `sigphi` (ties, no overlap and non-evaluable cases resolve to `sigphi`). The grid values are in `tables/default_rule_points.csv`; the other configuration is reported as an ablation.

**Default configuration: `{{default_config}}` ({{default_label}}); ablation: `{{ablation_config}}` ({{ablation_label}}).** {{default_rule_detail}}

The quantified claim, the decision summary and the §10 numbers below refer to the default configuration; every table carries both.

## Quantified claim (PROTOCOL §10, default configuration `{{default_config}}`)

> SIG-φ detects fail-slow faults **{{X}} s** earlier than φ-accrual (median over resource classes and severities; per-cell range {{X_min}}–{{X_max}} s) with ≤ **{{Y}} %** extra heartbeat bytes and no statistically significant increase in mistake rate under load spikes (cluster-wide spikes: paired difference D = {{D}} mistakes per monitor-hour, one-sided 95 % bound U = {{U}} < Δ = 1: {{U_ok}}; single-node spikes: D = {{D_single}}, U = {{U_single}} < Δ = 1: {{U_single_ok}}), plus correct resource attribution in **{{Z}} %** of injected cases (Wilson 95 % CI [{{Z_lo}}, {{Z_hi}}]).

Decision summary (pre-registered rules, PROTOCOL §1 as amended by §11 A1):

| Hypothesis | Rule | Outcome ({{default_config}}) | Ablation ({{ablation_config}}) |
| --- | --- | --- | --- |
| H1 earlier detection | paired bootstrap 95 % CI of T_D(φ) − T_D(SIG-φ) excludes zero in ≥ 10 of 12 cells (Wilcoxon p < 0.05 after Holm over the 24 cells of both configurations) and the SIG-φ curve lies below φ over λ_M ∈ [0, 2 h⁻¹] | **{{H1}}** — {{H1_detail}} | {{H1_ablation}} — {{H1_ablation_detail}} |
| H2 bounded overhead | Y measured as the 95th percentile of signature/gossip bytes; collector CPU < 0.5 % of one core (configuration-independent: same signature) | **{{H2}}** — {{H2_detail}} | same |
| H3 no false-positive penalty | one-sided 95 % upper bound of λ_M(SIG-φ) − λ_M(φ) under load spikes < Δ = 1 per monitor-hour, evaluated separately for cluster-wide and single-node spikes (both rows must hold) | **{{H3}}** — {{H3_detail}} | {{H3_ablation}} |
| H4 attribution | correct attribution ≥ 80 % with Wilson lower bound ≥ 0.70 | **{{H4}}** — {{H4_detail}} | {{H4_ablation}} — {{H4_ablation_detail}} |

{{reframe_note}}

## H1 — detection time per cell

Episode-level T_D is the median over monitors of the first T→S after injection (right-censored at the fault window, {{fault_s}} s). Medians carry BCa 95 % bootstrap CIs (10 000 resamples over episodes, stratified by campaign). The paired difference is φ-cassandra − SIG-φ per episode; Wilcoxon signed-rank p-values are Holm-corrected across the 24 cells of both configurations combined (PROTOCOL §11 A1). Cells with > 20 % censored episodes for a detector report the Kaplan–Meier median instead and are flagged.

### H1, configuration `sigphi`

{{h1_table_sigphi}}

Cells meeting the H1 rule: **{{h1_cells_ok_sigphi}} of {{h1_cells_total_sigphi}}** (cells with n < 3 cannot meet it). Curve condition (SIG-φ below φ for λ_M ≤ 2 h⁻¹): {{curve_condition_sigphi}}.

### H1, configuration `sigphi-rel`

{{h1_table_sigphi_rel}}

Cells meeting the H1 rule: **{{h1_cells_ok_sigphi_rel}} of {{h1_cells_total_sigphi_rel}}**. Curve condition: {{curve_condition_sigphi_rel}}.

Crash control (T_D floor, all detectors):

{{crash_table}}

First-monitor T_D (secondary statistic, what a membership protocol would act on), median over episodes per detector and resource:

{{first_monitor_table}}

## H2 — overhead

{{h2_table}}

Monitor compute per `interpret()` call (median over nodes of the reported p50 / p99):

{{monitor_compute_table}}

## H3 — mistakes under load spikes

Per spike episode, mistakes are summed over monitor–target pairs and converted to mistakes per monitor-hour using the observed pair-seconds. One paired observation (SIG-φ configuration, φ-cassandra) per episode; the two spike kinds (cluster-wide `spike`, n = {{h3_n_spike}}; single-coordinator `spike-single`, n = {{h3_n_single}}) are evaluated separately, each against the pre-registered margin Δ = 1 mistake per monitor-hour with the one-sided 95 % bootstrap bound and the two-sided paired permutation p (PROTOCOL §11 A1, change 2).

{{h3_table}}

Single-node spikes, mistakes on the coordinator versus on the other nodes (appendix bookkeeping, PROTOCOL §11 A1 change 3; pooled over spike-single episodes, per detector):

{{h3_coord_table}}

P_A during spike windows, all detectors, per spike kind:

{{h3_pa_table}}

## H4 — attribution

Among detected fail-slow episodes, the episode-level attribution (plurality over detecting monitors of the attribution at each monitor's first T→S) matches the injected resource; the "unattributed" outcome counts as incorrect. Both configurations:

{{h4_table}}

Default configuration `{{default_config}}`: {{Z}} % correct (n = {{h4_n}}, Wilson 95 % CI [{{Z_lo}}, {{Z_hi}}]); at the instant of maximum Φ within the fault window: {{Z_max}} %; per (episode, monitor) pair: {{Z_pairs}} % (n = {{h4_pairs_n}}).

Confusion matrix for `{{default_config}}` (pairs, rows = injected, columns = attributed at first T→S):

{{confusion_table_default}}

Confusion matrix for the ablation `{{ablation_config}}`:

{{confusion_table_ablation}}

## Mistake rate, P_A and mistake durations (all healthy time)

λ_M = mistakes per healthy monitor-hour; healthy time excludes the target's fault window + 30 s grace and 30 s after every crash restart. Reported separately for baseline periods, cluster-wide load-spike windows (`spike`), single-node load-spike windows (`spike_single`, treated exactly like `spike`: healthy, mistakes counted) and fault windows of other targets (cross-talk).

{{mistakes_table}}

{{pa_table}}

{{durations_table}}

## Online vs replay agreement (PROTOCOL §8)

{{agreement_table}}

## Figures

{{figures_list}}

## Flags

{{flags_list}}

## Reproduction

```
{{command}}
```
