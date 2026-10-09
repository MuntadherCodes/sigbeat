# SIG-φ kill test: report

Generated 2026-10-09 22:18 UTC. 
Analysis frozen 2026-10-05 12:39 UTC at commit `504a7b264fcd0f51c5aeb7cde9ff15a33a023784`; code hash `df0a56cb5503bec3`, config hash `8210925b8eb911ad`; days seen before the freeze: [2, 3].

**Declared deviations:** - **9 October 2026 (day 8, during `kt-faults run --day 8`): c0 ran the pre-deviation `gate.py`, so the gate of episodes 1 and 2 crashed; c0 was brought to the frozen code at 12:33:52 UTC.** - *What happened:* the fault run started on c0 at 11:40:58 UTC (`kt-faults run --hosts … --work /opt/sigphi/results/killtest/work --day 8`, PID 32467). c0's `bin/kt`, `ktlib/analysis/gate.py` and `ktlib/analysis/stages.py` predated commit 77a836d (5 October deviation above): `gate.py` there had no skip for a field with no variant, and the frozen model has F10 = `None` on both arms, so every `kt gate` call ended in `StopIteration` (`gate.py`, line 65, `phi_from_frames`). `kt-faults` counts any non-zero exit as "φ not yet below 1" and discards the output, so the gate of episodes 1 and 2 on both arms timed out after 15 minutes (`gate_wait_s` 928–929 s for episode 1; episode 2's gate 12:15:43–12:30:49 on the shared arm). Those episodes started anyway and are recorded with `gate_flagged: true`, as the plan provides for a timeout. - *Fix:* no code changed. c0's three files were replaced by their versions at the freeze commit 65c5f51 (sha256 `bin/kt` 631d6941…, `gate.py` 84d7e4e5…, `stages.py` 9d8b16fd…); all 32 tracked files under `bin/`, `ktlib/`, `node/` and `config/` on c0 now match 65c5f51. The running `kt-faults` process was not touched: it imports only `ktlib.config`, `ktlib.remote` and `ktlib.episodes`, which were unchanged, and starts `bin/kt gate` as a new process at every poll. From episode 3 on, every gate is evaluated with the frozen code, as pre-registered. - *Why:* the 5 October deviation was committed and frozen but never copied to c0; only the laptop stages had used it. - *Data already open:* days 2–7 (ingested; verdict on days 4–7 written 8 October). Of day 8, only the gate's own output: two crash tracebacks (12:28 UTC) and one φ printout per arm at 12:34 UTC from the fixed gate (`max_phi` 22.30 shared, 34.25 dedicated, during episode 2's baseline load), which `kt-faults` computes at every poll anyway. No fault-stage statistic was computed. The treatment of flagged episodes is unchanged: `kt faults` carries `gate_flagged` into each episode record and does not use it in the summary or verdict.

**Stages run more than once:** choose (1 earlier run(s), kept in stages/history)

**Data opened before the freeze:** 10-04 20:42 UTC days [2]; 10-05 11:08 UTC days [2, 3]

## Verdict

Healthy-day verdict (after confirmation) combined with the real-fault checks.

| Field | shared | dedicated |
| --- | --- | --- |
| F2 CPU-seconds per request | **kill** | **kill** |
| F3 Run-queue wait per request | **kill** (faults: cpu between, cpu_large go) | **kill** (faults: cpu go, cpu_large go) |
| F4 Steal | **go** | **go** |
| F5 Major faults + swap-ins | **kill** (faults: mem kill) | **kill** (faults: mem kill) |
| F7 Mean latency per I/O | **kill** (faults: disk kill, ddelay go) | **kill** (faults: disk kill, ddelay go) |
| F10 Drops + errors | **undecided** | **undecided** |
| F11 Retransmits | **conditional** (faults: net go) | **conditional** (faults: net go) |
| LINK Link RTT (monitor side) | **kill** (faults: net go) | **kill** (faults: net go) |
| LINKR Link retransmits | **go** | **conditional** |

- **shared** resources: cpu STOP: CPU lost both its cost (F2) and waiting (F3) fields - redesign first (F4); memory dropped (none); disk dropped (none); network kept (F11, LINKR)
- **dedicated** resources: cpu STOP: CPU lost both its cost (F2) and waiting (F3) fields - redesign first (F4); memory dropped (none); disk dropped (none); network kept (F11, LINKR)

## Sample-size rule (after day 2)

Worst P(go | stable) over primary continuous fields: 1 test day(s) 0.000, 2 test day(s) 0.000, 3 test day(s) 0.000, 4 test day(s) 0.000. Rule: **4 test day(s)**, 2 extra healthy day(s) (0.9 not reached within the allowed days).

## Definitions chosen on day 3

| Arm | Field | Definition | Knee s* | Note |
| --- | --- | --- | --- | --- |
| shared | F2 CPU-seconds per request | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |
| shared | F3 Run-queue wait per request | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |
| shared | F4 Steal | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |
| shared | F5 Major faults + swap-ins | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |
| shared | F7 Mean latency per I/O | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |
| shared | F10 Drops + errors | None | – | no informative definition on days 2-3; the field is reported as undecided |
| shared | F11 Retransmits | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |
| shared | LINK Link RTT (monitor side) | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |
| shared | LINKR Link retransmits | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |
| dedicated | F2 CPU-seconds per request | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |
| dedicated | F3 Run-queue wait per request | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |
| dedicated | F4 Steal | primary | – |  |
| dedicated | F5 Major faults + swap-ins | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |
| dedicated | F7 Mean latency per I/O | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |
| dedicated | F10 Drops + errors | None | – | no informative definition on days 2-3; the field is reported as undecided |
| dedicated | F11 Retransmits | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |
| dedicated | LINK Link RTT (monitor side) | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |
| dedicated | LINKR Link retransmits | primary | – | no definition passed the day-3 go check; the primary is kept and judged as is |

## Held-out day verdict (days [4, 5, 6, 7], 90% intervals)

### shared arm

| Field | Bias: max pooled \|b\| / Δ₀ | Counts: R (upper) → ×FA | Noise ratio | FA: k=2 ratio UB / line; implied | Median T_D 25% / 50% | Coverage | P(go\|stable) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F2 (primary) | 0.36 (kill) | – | 0.98 (go) | 0.95 / 1.93; 92.48× (kill) | 110 / 50 s | 100.0% | 0.02 | kill |
| F3 (primary) | 2.29 (kill) | – | 0.96 (go) | 0.99 / 3.10; 5569.64× (kill) | 10 / 10 s | 100.0% | 0.00 | kill |
| F4 (primary) | – | 1.08 (1.11) → ×9.2 (go) | – | 0.73 / 2.72; 1.05× (go) | – | 100.0% | 1.00 | go |
| F5 (primary) | – | 1.33 (1.37) → ×1349.9 (kill) | – | 1.09 / 3.17; 452.83× (kill) | – | 100.0% | 1.00 | kill |
| F7 (primary) | 0.52 (kill) | – | 1.17 (between) | 1.04 / 2.04; 5431.14× (kill) | 10 / 10 s | 99.8% | 0.00 | kill |
| F11 (primary) | – | 1.20 (1.23) → ×110.0 (between) | – | 0.94 / 2.89; 19.38× (between) | – | 100.0% | 1.00 | conditional – a check fell between the go and kill columns |
| LINK (primary) | 2.39 (kill) | – | 1.02 (go) | 0.56 / 1.87; 1984.97× (kill) | 10 / 10 s | 100.0% | 0.00 | kill |
| LINKR (primary) | – | 1.01 (1.03) → ×1.9 (go) | – | 1.06 / 2.80; 0.11× (go) | – | 100.0% | 1.00 | go |

Resources: **cpu** STOP: CPU lost both its cost (F2) and waiting (F3) fields - redesign first (F4); **memory** dropped (none); **disk** dropped (none); **network** kept (F11, LINKR)

### dedicated arm

| Field | Bias: max pooled \|b\| / Δ₀ | Counts: R (upper) → ×FA | Noise ratio | FA: k=2 ratio UB / line; implied | Median T_D 25% / 50% | Coverage | P(go\|stable) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F2 (primary) | 0.42 (kill) | – | 1.06 (go) | 0.88 / 1.96; 413.07× (kill) | 160 / 70 s | 100.0% | 0.00 | kill |
| F3 (primary) | 1.70 (kill) | – | 1.03 (go) | 0.99 / 2.67; 3225.87× (kill) | 10 / 10 s | 100.0% | 0.00 | kill |
| F4 (primary) | – | 0.91 (0.92) → ×0.2 (go) | – | 1.30 / 2.53; 0.01× (go) | – | 100.0% | 0.98 | go |
| F5 (primary) | – | 1.41 (1.46) → ×3193.7 (kill) | – | 6.18 / 3.02; 1553.21× (kill) | – | 100.0% | 0.96 | kill |
| F7 (primary) | 0.25 (between) | – | 1.03 (go) | 1.27 / 1.82; 49.58× (kill) | 70 / 40 s | 99.9% | 0.00 | kill |
| F11 (primary) | – | 1.14 (1.18) → ×30.1 (between) | – | 0.98 / 2.71; 4.00× (between) | – | 99.9% | 1.00 | conditional – a check fell between the go and kill columns |
| LINK (primary) | 0.85 (kill) | – | 1.00 (go) | 1.10 / 2.14; 1601.92× (kill) | 220 / 70 s | 99.9% | 0.00 | kill |
| LINKR (primary) | – | 1.17 (1.21) → ×31.3 (between) | – | 1.12 / 2.70; 4.25× (between) | – | 99.9% | 1.00 | conditional – a check fell between the go and kill columns |

Resources: **cpu** STOP: CPU lost both its cost (F2) and waiting (F3) fields - redesign first (F4); **memory** dropped (none); **disk** dropped (none); **network** kept (F11, LINKR)

## Real faults (day 6)

Shift of the target field during fault minutes 2–5 against the baseline, one-sided 90% lower bound; 60% pools n02 and n03. T_D: Kaplan–Meier median at the frozen threshold, censored at 300 s.

| Arm | Fault : field | 30% | 60% | 85% | Status |
| --- | --- | --- | --- | --- | --- |
| dedicated | cpu:F3 | 2.79 Δ₀ (lb 2.04), T_D 261 s | 1.87 Δ₀ (lb 1.37), T_D 249 s | 2.29 Δ₀ (lb 1.30), T_D – s | go |
| dedicated | cpu_large:F3 | – | 2.97 Δ₀ (lb 2.07), T_D 189 s | – | go |
| dedicated | mem:F5 | ×0.8 (lb ×0.8), T_D – s | ×1.0 (lb ×1.0), T_D 207 s | ×1.2 (lb ×1.2), T_D – s | kill |
| dedicated | disk:F7 | 0.26 Δ₀ (lb -0.63), T_D – s | -0.09 Δ₀ (lb -0.29), T_D – s | 0.23 Δ₀ (lb 0.08), T_D – s | kill |
| dedicated | ddelay:F7 | – | 2.00 Δ₀ (lb 1.63), T_D 43 s | – | go |
| dedicated | net:F11 | ×22.8 (lb ×18.9), T_D 15 s | ×14.7 (lb ×13.5), T_D 11 s | ×14.1 (lb ×12.9), T_D 17 s | go |
| dedicated | net:LINK | 5.58 Δ₀ (lb 5.29), T_D 45 s | 6.29 Δ₀ (lb 5.99), T_D 41 s | 5.03 Δ₀ (lb 4.40), T_D 87 s | go |
| shared | cpu:F3 | 1.01 Δ₀ (lb -0.45), T_D 10 s | 1.62 Δ₀ (lb 0.89), T_D 259 s | 1.84 Δ₀ (lb 0.77), T_D 216 s | between |
| shared | cpu_large:F3 | – | 3.89 Δ₀ (lb 2.64), T_D 143 s | – | go |
| shared | mem:F5 | ×1.5 (lb ×1.5), T_D 286 s | ×1.4 (lb ×1.3), T_D 140 s | ×1.3 (lb ×1.2), T_D – s | kill |
| shared | disk:F7 | -0.83 Δ₀ (lb -1.72), T_D 9 s | -0.73 Δ₀ (lb -1.25), T_D 6 s | -0.12 Δ₀ (lb -1.01), T_D 6 s | kill |
| shared | ddelay:F7 | – | 3.40 Δ₀ (lb 2.71), T_D 6 s | – | go |
| shared | net:F11 | ×4.6 (lb ×4.2), T_D 84 s | ×4.2 (lb ×4.0), T_D 23 s | ×3.7 (lb ×3.5), T_D 18 s | go |
| shared | net:LINK | 2.48 Δ₀ (lb 2.12), T_D 284 s | 1.56 Δ₀ (lb 1.08), T_D – s | 1.81 Δ₀ (lb 1.07), T_D – s | go |

Memory hog side check (field 3 must not move): shared ep15 30%: 0.52 Δ₀; shared ep16 60%: 1.11 Δ₀; shared ep17 85%: 2.66 Δ₀; shared ep18 60%: -0.37 Δ₀; dedicated ep15 30%: 0.41 Δ₀; dedicated ep16 60%: -1.19 Δ₀; dedicated ep17 85%: 2.00 Δ₀; dedicated ep18 60%: 1.49 Δ₀.

**Note (added by hand after generation, 9 October 2026): the day-8 T_D values above are unreliable.** The faults
ran on day 8, not day 6 as the section title says. Before each episode, the gate waits up to 15 minutes for φ to fall
below 1 on the arm (`gate_phi_max` 1.0, `gate_timeout_s` 900). That wait ran out before 35 of the 36 episodes
(`gate_flagged: true` in `faults/faults.jsonl`; only dedicated episode 5 passed, after 474 s), so each baseline and
fault window began with the detector not yet back to its resting state:
- episodes 1–2 on both arms: the gate crashed (see the 9 October deviation above), so φ was not measured;
- the other 31 timed-out episodes: the gate ran the frozen code and never saw φ < 1. The one φ printout read, at
  12:34 UTC during episode 2's baseline, was `max_phi` 22.30 (shared) and 34.25 (dedicated).

A detection time measured from a detector that is already raised says little about how fast it reacts to the fault:
for example, the shared arm's 6–9 s T_D for disk and ddelay. The shift and rate-ratio lower bounds and the
go/kill statuses are computed against each episode's own baseline window and do not depend on T_D. As
pre-registered, `gate_flagged` is recorded but not used in the summary or verdict.

**Figures:** none were drawn. Figure 1 (bias) stopped on three cells of `stages/verdict.json` whose pooled
estimate lies outside its own bootstrap 90% interval: shared F7 bin 10 (0.151 against [0.022, 0.120]), dedicated
LINK bin 6 (−0.081 against [−0.040, 0.103]) and dedicated LINK bin 7 (0.245 against [−0.138, 0.196]) (raw units).
The figure code draws all six figures inside one `try`, so none of them were saved. None of these cells
decided its field's verdict:
- in the bias check, the pooled interval only affects the "go" side, and the kill comes from node-level cells;
- each field is also killed by the FA check on its own, which uses each unit's residuals directly and not the
  pooled cells (factor at the kill threshold 2796.78 for shared F7 and 800.46 for dedicated LINK, against 1).

The figures will be drawn separately, from the stage files, outside the frozen code.

_Figure generation failed: ValueError("'yerr' must not contain negative values")_
