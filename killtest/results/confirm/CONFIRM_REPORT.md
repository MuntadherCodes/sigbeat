# SIG-φ kill test: report

Generated 2026-10-28 10:08 UTC. 
Analysis frozen 2026-10-23 16:50 UTC at commit `aa4e585c61de43a4d03e7361f4a133c3c2d9b4da`; code hash `0c426ce3214acb3a`, config hash `c0e220c3d572233d`; days seen before the freeze: [2, 3, 4, 5, 6].

**Data opened before the freeze:** 10-23 16:50 UTC days [2, 3, 4, 5, 6]

## Verdict

Healthy-day verdict (after confirmation) combined with the real-fault checks.

| Field | dedicated |
| --- | --- |
| F2 CPU-seconds per request | **conditional** |
| F3 Run-queue wait per request | **kill** (faults: cpu between, cpu_large go) |
| F4 Steal | **go** |
| F5 Major faults + swap-ins | **go** |
| F7 Mean latency per I/O | **kill** (faults: ddelay go) |
| D7  | **kill** |
| F10 Drops + errors | **go** |
| F11 Retransmits | **go** (faults: net go) |
| LINKR Link retransmits | **kill (real faults: net:LINKR)** (faults: net kill) |
| LINK Link RTT (monitor side) | **kill** |

- **dedicated** resources: cpu kept (F2, F4); memory kept (F5); disk dropped (none); network kept (F10, F11)

## Sample-size rule on the training days' noise (A10 Clarification 3)

Residuals of day 6 against the days 4-5 curves (out of sample); simulated with 3 training and 1-4 test days; design value at k = 4. P(bias go | stable) at 3 + 4 days:

| Arm/part | Variant | Rule | Units | P(go) |
| --- | --- | --- | --- | --- |
| dedicated/F2 | peer | node_interval (A5) | 6 | 0.919 |
| dedicated/F3 | peer | node_interval (A5) | 6 | 0.000 |
| dedicated/F7 | peer | node_interval (A5) | 6 | 1.000 |
| dedicated/D7 | peer | node_interval (A5) | 6 | 1.000 |
| dedicated/LINK (report-only) | primary | pooled | 30 | 0.062 |

## Definitions chosen on day 3

| Arm | Field | Definition | Knee s* | Note |
| --- | --- | --- | --- | --- |
| dedicated | F2 CPU-seconds per request | peer | – |  |
| dedicated | F3 Run-queue wait per request | peer | – |  |
| dedicated | F4 Steal | primary | – |  |
| dedicated | F5 Major faults + swap-ins | primary | – |  |
| dedicated | F7 Mean latency per I/O | peer | – |  |
| dedicated | D7  | peer | – |  |
| dedicated | F10 Drops + errors | primary | – |  |
| dedicated | F11 Retransmits | primary | – |  |
| dedicated | LINKR Link retransmits | primary | – |  |
| dedicated | LINK Link RTT (monitor side) | primary | – |  |

## Held-out day verdict (days [7, 8, 9, 10], 90% intervals)

### dedicated arm

| Field | Bias: max pooled \|b\| / Δ₀ | Counts: R (upper) → ×FA | Noise ratio | FA: k=2 ratio UB / line; implied | Median T_D 25% / 50% | Coverage | P(go\|stable) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F2 (peer) | 0.15 (between) | – | 0.99 (go) | 1.33 / 1.97; 10.12× (between) | 380 / 120 s | 100.0% | 0.00 | conditional – a check fell between the go and kill columns |
| F3 (peer) | 0.40 (between) | – | 0.99 (go) | 1.23 / 1.86; 38.75× (kill) | – / 730 s | 100.0% | 0.00 | kill |
| F4 (primary) | – | 0.70 (0.72) → ×0.0 (go) | – | 0.58 / 2.54; 0.00× (go) | – | 100.0% | 1.00 | go |
| F5 (primary) | – | 1.02 (1.03) → ×2.3 (go) | – | 2.32 / 3.70; 0.15× (go) | – | 100.0% | 1.00 | go |
| F7 (peer) | 0.05 (between) | – | 1.08 (go) | 1.39 / 2.09; 35.78× (kill) | 90 / 40 s | 99.8% | 0.00 | kill |
| D7 (peer) | 0.05 (between) | – | 1.10 (between) | 1.18 / 1.92; 41.14× (kill) | 100 / 40 s | 99.8% | 0.00 | kill |
| F10 (primary) | – | 0.00 (0.00) → ×0.0 (go) | – | – / 1.30; 0.00× (go) | – | 100.0% | 1.00 | go |
| F11 (primary) | – | 1.03 (1.04) → ×2.4 (go) | – | 1.11 / 3.19; 0.15× (go) | – | 100.0% | 1.00 | go |
| LINKR (primary) | – | 1.03 (1.05) → ×2.3 (go) | – | 1.42 / 2.75; 0.14× (go) | – | 100.0% | 1.00 | go |
| LINK (primary) | 0.09 (between) | – | 1.00 (go) | 0.95 / 2.15; 614.29× (kill) | 380 / 130 s | 100.0% | 0.00 | kill |

Resources: **cpu** kept (F2, F4); **memory** kept (F5); **disk** dropped (none); **network** kept (F10, F11, LINKR)

## Real faults (day 6)

Shift of the target field during fault minutes 2–5 against the baseline, one-sided 90% lower bound; 60% pools n02 and n03. T_D: Kaplan–Meier median at the frozen threshold, censored at 300 s.

| Arm | Fault : field | 30% | 60% | 85% | Status |
| --- | --- | --- | --- | --- | --- |
| dedicated | net:F11 | – | ×9.2 (lb ×8.7), T_D 6 s | ×12.3 (lb ×11.7), T_D 7 s | go |
| dedicated | net:LINKR | – | ×1.3 (lb ×1.2), T_D – s | ×1.0 (lb ×0.9), T_D – s | kill |
| dedicated | ddelay:F7 | – | 6.00 Δ₀ (lb 5.86), T_D 31 s | 6.13 Δ₀ (lb 6.05), T_D 32 s | go |
| dedicated | cpu:F3 | – | 1.08 Δ₀ (lb 0.62), T_D 760 s | 2.95 Δ₀ (lb 2.37), T_D 794 s | between |
| dedicated | cpu_large:F3 | – | 4.42 Δ₀ (lb 3.68), T_D 646 s | – | go |

Memory hog side check (field 3 must not move): dedicated ep19 60%: 0.75 Δ₀; dedicated ep20 60%: 2.01 Δ₀; dedicated ep21 85%: 1.54 Δ₀; dedicated ep22 85%: 0.97 Δ₀.

## Hypotheses (A10 section 4)

| Arm | Hypothesis | Status | Confirmed by | Finals |
| --- | --- | --- | --- | --- |
| dedicated | H-NET | **confirmed** | F11 | F11: go; LINKR: kill (real faults: net:LINKR) |
| dedicated | H-DISK | **not confirmed** | – | F7: kill |

## Real faults without the slowed-node gate (A10 section 4, reported beside)

| Arm | Fault : field | 60% | 85% | Status |
| --- | --- | --- | --- | --- |
| dedicated | net:F11 | lb ×8.7 (2 ep.) | lb ×11.7 (2 ep.) | go |
| dedicated | net:LINKR | lb ×1.2 (2 ep.) | lb ×0.9 (2 ep.) | kill |
| dedicated | ddelay:F7 | lb 5.86 Δ₀ (2 ep.) | lb 6.05 Δ₀ (2 ep.) | go |
| dedicated | cpu:F3 | lb 0.62 Δ₀ (2 ep.) | lb 2.37 Δ₀ (2 ep.) | between |
| dedicated | cpu_large:F3 | lb 3.68 Δ₀ (2 ep.) | – | go |

Slowed-node gate (local read latency, fault minutes 2–5 against the baseline, 90% interval): dedicated ep2 ddelay 60% d03: +119% [+109, +126] → counts; dedicated ep7 ddelay 60% d04: +181% [+144, +208] → counts; dedicated ep12 ddelay 85% d03: +78% [+63, +94] → counts; dedicated ep16 ddelay 85% d04: +134% [+119, +155] → counts; dedicated ep19 mem 60% d02: +42% [+39, +47] → counts; dedicated ep20 mem 60% d06: +91% [+84, +94] → counts; dedicated ep21 mem 85% d02: +152% [+139, +164] → counts; dedicated ep22 mem 85% d06: +66% [+58, +81] → counts

## Real-fault T_D per episode (A10 section 7, descriptive)

| Arm | Fault | Judged field: KM median, censored, within line | Any field: KM median, censored, within line |
| --- | --- | --- | --- |
| dedicated | cpu | 794 s, 2/4, 0/4 ≤ 600 s | 128 s, 0/4, 2/4 ≤ 600 s |
| dedicated | cpu@60 | 760 s, 1/2, 0/2 ≤ 600 s | 49 s, 0/2, 1/2 ≤ 600 s |
| dedicated | cpu@85 | 794 s, 1/2, 0/2 ≤ 600 s | 128 s, 0/2, 1/2 ≤ 600 s |
| dedicated | cpu_large | 646 s, 1/2, 0/2 ≤ 600 s | 56 s, 0/2, 2/2 ≤ 600 s |
| dedicated | cpu_large@60 | 646 s, 1/2, 0/2 ≤ 600 s | 56 s, 0/2, 2/2 ≤ 600 s |
| dedicated | ddelay | 32 s, 0/4, 4/4 ≤ 600 s | 32 s, 0/4, 4/4 ≤ 600 s |
| dedicated | ddelay@60 | 31 s, 0/2, 2/2 ≤ 600 s | 31 s, 0/2, 2/2 ≤ 600 s |
| dedicated | ddelay@85 | 32 s, 0/2, 2/2 ≤ 600 s | 32 s, 0/2, 2/2 ≤ 600 s |
| dedicated | disk | – s, 4/4, 0/4 ≤ 600 s | 661 s, 2/4, 1/4 ≤ 600 s |
| dedicated | disk@60 | – s, 2/2, 0/2 ≤ 600 s | 661 s, 1/2, 0/2 ≤ 600 s |
| dedicated | disk@85 | – s, 2/2, 0/2 ≤ 600 s | 138 s, 1/2, 1/2 ≤ 600 s |
| dedicated | mem | – s, 4/4, 0/4 ≤ 600 s | 734 s, 2/4, 1/4 ≤ 600 s |
| dedicated | mem@60 | – s, 2/2, 0/2 ≤ 600 s | 16 s, 0/2, 1/2 ≤ 600 s |
| dedicated | mem@85 | – s, 2/2, 0/2 ≤ 600 s | – s, 2/2, 0/2 ≤ 600 s |
| dedicated | net | 7 s, 0/4, 4/4 ≤ 600 s | 7 s, 0/4, 4/4 ≤ 600 s |
| dedicated | net@60 | 6 s, 0/2, 2/2 ≤ 600 s | 6 s, 0/2, 2/2 ≤ 600 s |
| dedicated | net@85 | 7 s, 0/2, 2/2 ≤ 600 s | 7 s, 0/2, 2/2 ≤ 600 s |

## Attribution (A10 section 6, descriptive)

| Arm | Fault | Episodes | Undetected | Named | Correct |
| --- | --- | --- | --- | --- | --- |
| dedicated | net | 4 | 0 | network 4 | 4 |
| dedicated | ddelay | 4 | 0 | disk 4 | 4 |
| dedicated | disk | 4 | 2 | network 2 | 0 |
| dedicated | cpu_large | 2 | 0 | network 2 | 0 |
| dedicated | cpu | 4 | 0 | cpu 2, unattributed 1, network 1 | 2 |
| dedicated | mem | 4 | 2 | memory 1, network 1 | 1 |

Descriptive only (A10 section 6): no go or kill line. Memory episodes: only naming memory is correct. Contention episodes are scored as disk episodes. CPU, memory and contention carry no claim.

## Reports beside the verdict (A10 section 8)

**EXPLORATORY (A10 section 8): decides nothing in this test.** Load bins up to 50%: dedicated F3: kill, bias power 0.000

Knee variants (reported only): dedicated F3: s* = None, no knee candidate passed on the reference day; dedicated F7: s* = None, no knee candidate passed on the reference day

**Gate flags (A10 Clarification 2).** 9 of 22 episodes started flagged: dedicated ep1 net 60% d01: gate_flagged, 0 gate crashes; dedicated ep2 ddelay 60% d03: gate_flagged, 0 gate crashes; dedicated ep5 net 60% d02: gate_flagged, 0 gate crashes; dedicated ep7 ddelay 60% d04: gate_flagged, 0 gate crashes; dedicated ep9 cpu 60% d03: gate_flagged, 0 gate crashes; dedicated ep12 ddelay 85% d03: gate_flagged, 0 gate crashes; dedicated ep18 cpu 85% d03: gate_flagged, 0 gate crashes; dedicated ep19 mem 60% d02: gate_flagged, 0 gate crashes; dedicated ep21 mem 85% d02: gate_flagged, 0 gate crashes. Gate crashes logged: 0 in all, 0 in episodes that started unflagged.

Also in `stages/reports.json`: burn_in, hourly_corr, contention, disk_use, gate_flags.

## Figures

![Residual bias per load bin with the ±0.1Δ₀ (go) and ±0.2Δ₀ (kill) lines; pooled estimate with its interval, grey dots per node](figs/fig1_bias.png)

*Residual bias per load bin with the ±0.1Δ₀ (go) and ±0.2Δ₀ (kill) lines; pooled estimate with its interval, grey dots per node*

![Residual noise per load bin on the held-out day](figs/fig2_noise.png)

*Residual noise per load bin on the held-out day*

![Alarm rate against k: held-out day against day 3, per field](figs/fig3_alarms.png)

*Alarm rate against k: held-out day against day 3, per field*

![Median detection time: semi-synthetic shifts (bars) and real faults (×, Kaplan–Meier); the go line is 2 min](figs/fig5_td.png)

*Median detection time: semi-synthetic shifts (bars) and real faults (×, Kaplan–Meier); the go line is 2 min*

![Count fields: observed over expected rate per load bin on the held-out day](figs/fig6_counts.png)

*Count fields: observed over expected rate per load bin on the held-out day*

![H2b preview: occupancy signals against demand (top) and the alarm share of a static day-2 99.9th-percentile threshold per load bin (bottom)](figs/fig4_occupancy.png)

*H2b preview: occupancy signals against demand (top) and the alarm share of a static day-2 99.9th-percentile threshold per load bin (bottom)*
