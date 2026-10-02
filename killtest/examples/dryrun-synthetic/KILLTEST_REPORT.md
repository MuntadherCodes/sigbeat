# SIG-φ kill test: report

Generated 2026-10-01 13:56 UTC. **Synthetic dry run, not a result.** 
Analysis frozen 2026-10-01 13:48 UTC at commit `none` (dirty tree); code hash `921050bef9d624ec`, config hash `7c09af6504893c86`; days seen before the freeze: [2, 3].

**Data opened before the freeze:** 10-01 13:47 UTC days [2]; 10-01 13:47 UTC days [2, 3]

## Verdict

Healthy-day verdict (after confirmation) combined with the real-fault checks.

| Field | shared | dedicated |
| --- | --- | --- |
| F2 CPU-seconds per request | **go** | **go** |
| F3 Run-queue wait per request | **kill** (faults: cpu go, cpu_large go) | **go** (faults: cpu go, cpu_large go) |
| F4 Steal | **go** | **go** |
| F5 Major faults + swap-ins | **go** (faults: mem go) | **go** (faults: mem go) |
| F7 Mean latency per I/O | **go** (faults: disk go, ddelay go) | **go** (faults: disk go, ddelay go) |
| F10 Drops + errors | **go** | **go** |
| F11 Retransmits | **go** (faults: net go) | **go** (faults: net go) |
| LINK Link RTT (monitor side) | **go** (faults: net go) | **go** (faults: net go) |
| LINKR Link retransmits | **go** | **go** |

- **shared** resources: cpu kept (F2, F4); memory kept (F5); disk kept (F7); network kept (F10, F11, LINK, LINKR)
- **dedicated** resources: cpu kept (F2, F3, F4); memory kept (F5); disk kept (F7); network kept (F10, F11, LINK, LINKR)

## Sample-size rule (after day 2)

Worst P(go | stable) over primary continuous fields: 1 test day(s) 0.532, 2 test day(s) 0.907, 3 test day(s) 0.965, 4 test day(s) 0.982. Rule: **2 test day(s)**.

## Definitions chosen on day 3

| Arm | Field | Definition | Knee s* | Note |
| --- | --- | --- | --- | --- |
| shared | F2 CPU-seconds per request | primary | – |  |
| shared | F3 Run-queue wait per request | primary | – |  |
| shared | F4 Steal | primary | – |  |
| shared | F5 Major faults + swap-ins | primary | – |  |
| shared | F7 Mean latency per I/O | primary | – |  |
| shared | F10 Drops + errors | primary | – |  |
| shared | F11 Retransmits | primary | – |  |
| shared | LINK Link RTT (monitor side) | primary | – |  |
| shared | LINKR Link retransmits | primary | – |  |
| dedicated | F2 CPU-seconds per request | primary | – |  |
| dedicated | F3 Run-queue wait per request | primary | – |  |
| dedicated | F4 Steal | primary | – |  |
| dedicated | F5 Major faults + swap-ins | primary | – |  |
| dedicated | F7 Mean latency per I/O | primary | – |  |
| dedicated | F10 Drops + errors | primary | – |  |
| dedicated | F11 Retransmits | primary | – |  |
| dedicated | LINK Link RTT (monitor side) | primary | – |  |
| dedicated | LINKR Link retransmits | primary | – |  |

## Held-out day verdict (days [4, 5], 90% intervals)

### shared arm

| Field | Bias: max pooled \|b\| / Δ₀ | Counts: R (upper) → ×FA | Noise ratio | FA: k=2 ratio UB / line; implied | Median T_D 25% / 50% | Coverage | P(go\|stable) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F2 (primary) | 0.02 (go) | – | 1.01 (go) | 1.32 / 3.39; 0.14× (go) | 50 / 40 s | 100.0% | 0.98 | go |
| F3 (primary) | 0.14 (kill) | – | 0.96 (go) | 5.32 / 2.48; 303.55× (kill) | 70 / 40 s | 100.0% | 0.97 | kill |
| F4 (primary) | – | 1.01 (1.01) → ×1.3 (go) | – | 1.20 / 3.01; 0.06× (go) | – | 100.0% | 0.97 | go |
| F5 (primary) | – | 1.00 (1.01) → ×1.2 (go) | – | 4.50 / 6.34; 0.14× (go) | – | 100.0% | 1.00 | go |
| F7 (primary) | 0.03 (go) | – | 1.01 (go) | 1.88 / 2.84; 1.02× (go) | 60 / 40 s | 100.0% | 0.93 | go |
| F10 (primary) | – | 0.94 (1.14) → ×1.0 (go) | – | – / 143.95; 0.08× (go) | – | 100.0% | 1.00 | go |
| F11 (primary) | – | 1.01 (1.03) → ×1.5 (go) | – | 1.07 / 2.60; 0.08× (go) | – | 100.0% | 0.95 | go |
| LINK (primary) | 0.01 (go) | – | 1.00 (go) | 1.83 / 3.50; 0.11× (go) | 40 / 40 s | 100.0% | 0.99 | go |
| LINKR (primary) | – | 0.98 (1.01) → ×1.1 (go) | – | 1.14 / 2.57; 0.07× (go) | – | 100.0% | 0.95 | go |

Resources: **cpu** kept (F2, F4); **memory** kept (F5); **disk** kept (F7); **network** kept (F10, F11, LINK, LINKR)

### dedicated arm

| Field | Bias: max pooled \|b\| / Δ₀ | Counts: R (upper) → ×FA | Noise ratio | FA: k=2 ratio UB / line; implied | Median T_D 25% / 50% | Coverage | P(go\|stable) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F2 (primary) | 0.04 (go) | – | 1.00 (go) | 1.88 / 3.18; 0.07× (go) | 50 / 40 s | 100.0% | 0.93 | go |
| F3 (primary) | 0.03 (go) | – | 1.00 (go) | 1.03 / 2.43; 0.12× (go) | 90 / 40 s | 100.0% | 0.95 | go |
| F4 (primary) | – | 0.98 (1.00) → ×1.0 (go) | – | 1.14 / 2.56; 0.06× (go) | – | 100.0% | 0.87 | go |
| F5 (primary) | – | 1.00 (1.01) → ×1.2 (go) | – | 13.99 / 6.66; 0.15× (go) | – | 100.0% | 1.00 | go |
| F7 (primary) | 0.04 (go) | – | 0.99 (go) | 1.39 / 2.69; 0.15× (go) | 60 / 40 s | 100.0% | 0.96 | go |
| F10 (primary) | – | 1.10 (1.32) → ×1.7 (go) | – | – / 114.38; 0.17× (go) | – | 100.0% | 1.00 | go |
| F11 (primary) | – | 1.00 (1.01) → ×1.2 (go) | – | 2.69 / 2.70; 0.06× (go) | – | 100.0% | 0.88 | go |
| LINK (primary) | 0.02 (go) | – | 1.01 (go) | 1.65 / 3.54; 0.12× (go) | 40 / 30 s | 100.0% | 0.99 | go |
| LINKR (primary) | – | 0.99 (1.01) → ×1.2 (go) | – | 1.39 / 2.51; 0.07× (go) | – | 100.0% | 0.93 | go |

Resources: **cpu** kept (F2, F3, F4); **memory** kept (F5); **disk** kept (F7); **network** kept (F10, F11, LINK, LINKR)

## Real faults (day 6)

Shift of the target field during fault minutes 2–5 against the baseline, one-sided 90% lower bound; 60% pools n02 and n03. T_D: Kaplan–Meier median at the frozen threshold, censored at 300 s.

| Arm | Fault : field | 30% | 60% | 85% | Status |
| --- | --- | --- | --- | --- | --- |
| dedicated | cpu:F3 | 2.71 Δ₀ (lb 2.52), T_D 40 s | 4.06 Δ₀ (lb 3.94), T_D 40 s | 5.29 Δ₀ (lb 5.07), T_D 40 s | go |
| dedicated | cpu_large:F3 | – | 6.26 Δ₀ (lb 6.05), T_D 50 s | – | go |
| dedicated | mem:F5 | ×18.2 (lb ×17.9), T_D 10 s | ×19.5 (lb ×19.3), T_D 10 s | ×20.5 (lb ×20.3), T_D 10 s | go |
| dedicated | disk:F7 | 1.80 Δ₀ (lb 1.66), T_D 40 s | 1.87 Δ₀ (lb 1.75), T_D 40 s | 1.64 Δ₀ (lb 1.48), T_D 40 s | go |
| dedicated | ddelay:F7 | – | 2.67 Δ₀ (lb 2.53), T_D 40 s | – | go |
| dedicated | net:F11 | ×326.2 (lb ×232.3), T_D 10 s | ×240.9 (lb ×209.0), T_D 10 s | ×263.5 (lb ×220.2), T_D 10 s | go |
| dedicated | net:LINK | 5.24 Δ₀ (lb 5.18), T_D 30 s | 4.95 Δ₀ (lb 4.91), T_D 30 s | 4.68 Δ₀ (lb 4.61), T_D 30 s | go |
| shared | cpu:F3 | 2.60 Δ₀ (lb 2.37), T_D 40 s | 4.28 Δ₀ (lb 4.17), T_D 40 s | 5.43 Δ₀ (lb 5.27), T_D 50 s | go |
| shared | cpu_large:F3 | – | 5.96 Δ₀ (lb 5.81), T_D 50 s | – | go |
| shared | mem:F5 | ×21.0 (lb ×20.6), T_D 10 s | ×19.6 (lb ×19.4), T_D 10 s | ×20.3 (lb ×20.1), T_D 10 s | go |
| shared | disk:F7 | 1.66 Δ₀ (lb 1.50), T_D 50 s | 1.77 Δ₀ (lb 1.67), T_D 40 s | 1.51 Δ₀ (lb 1.33), T_D 40 s | go |
| shared | ddelay:F7 | – | 2.95 Δ₀ (lb 2.84), T_D 40 s | – | go |
| shared | net:F11 | ×388.3 (lb ×251.8), T_D 10 s | ×230.8 (lb ×196.5), T_D 10 s | ×206.6 (lb ×172.3), T_D 10 s | go |
| shared | net:LINK | 5.19 Δ₀ (lb 5.12), T_D 30 s | 4.90 Δ₀ (lb 4.86), T_D 30 s | 4.57 Δ₀ (lb 4.51), T_D 30 s | go |

Memory hog side check (field 3 must not move): shared ep15 30%: -0.02 Δ₀; shared ep16 60%: -0.09 Δ₀; shared ep17 85%: 0.07 Δ₀; shared ep18 60%: 0.09 Δ₀; dedicated ep15 30%: 0.06 Δ₀; dedicated ep16 60%: 0.06 Δ₀; dedicated ep17 85%: 0.06 Δ₀; dedicated ep18 60%: 0.17 Δ₀.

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
