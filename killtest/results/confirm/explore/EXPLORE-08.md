# EXPLORE-08: why d01 drives the disk false alarms

**Exploratory, labelled; decides nothing.** No registered word, verdict, frozen model, stage file, config or report
changes. Plan: `PLAN-07-09.md` (committed `ede385e` before any computation). Script `x08_d01disk.py`, output
`tables/x08_d01disk.json`, per-node hourly series `tables/x08_hourly_*.csv`, log `logs/x08.log`. The parsed sysstat tables are host data and
stay outside the repository (`/home/kt/confirm-explore/x08_sar/`).

## Expectation (author's text, verbatim; written knowing the verdict's d01 figures, 211× and 237×)

> - Expected: d01's latency per I/O drifts against its peers over hours rather than sitting at a fixed offset; its
>   alarms bunch in time and coincide with higher disk await on d01 in sysstat; without d01, F7-rel's false-alarm
>   check is go and its bias check passes.

## Result

| # | Expectation (as operationalised in the plan) | Result | Held? |
| --- | --- | --- | --- |
| 1 | d01's hourly peer-relative latency per I/O (dm-0), days 7–10: lag-1 autocorrelation ≥ 0.5 and 10–90% spread ≥ 0.5 Δ₀ | autocorrelation 0.509, spread 1.01 Δ₀ (peers 0.31–0.41 Δ₀) | **held** (the autocorrelation only just) |
| 2a | d01's F7-rel alarm starts bunch: variance-to-mean ratio of hourly counts ≥ 2 | 1.64 (37 alarms in 23 of 96 hours, at most 4 an hour) | **not held** |
| 2b | Those alarms coincide with higher dm-0 await in d01's sysstat (median higher and Mann–Whitney p < 0.05) | median await 1.235 ms in alarm samples against 1.300 ms in the others; p = 0.79 | **not held** |
| 3 | Without d01, F7-rel's false-alarm check is go and its bias check passes | false alarms **go**; bias **between** | **not held** (false-alarm half held) |

Overall the expectation **did not hold**. d01's disk does drift against its peers over hours, but its alarms are not
markedly bunched and do not sit in periods of higher device await. Leaving d01 out fixes the false-alarm check but
not the bias check.

## Details

All numbers are from `tables/x08_d01disk.json`. Every reproduction check passed (`issues` empty): the per-node k = 2
counts, k = 3 counts, frozen alarms and exposure of F7-rel and D7-rel equal `verdict.json`'s `fa.per_unit_test`,
and the full-set bias equals the verdict's.

### 1. Per node, days 7–10 (registered verdict path)

| Node | F7-rel frozen alarms / k = 2 | F7-rel mean residual (Δ₀) | D7-rel frozen alarms / k = 2 | D7-rel mean residual (Δ₀) |
| --- | --- | --- | --- | --- |
| d01 | 37 / 96 | +0.061 | 29 / 90 | +0.067 |
| d02 | 4 / 47 | −0.099 | 2 / 54 | −0.112 |
| d03 | 0 / 21 | −0.076 | 0 / 26 | −0.070 |
| d04 | 24 / 217 | +0.015 | 59 / 280 | +0.013 |
| d05 | 30 / 150 | +0.083 | 14 / 87 | +0.086 |
| d06 | 0 / 44 | +0.016 | 0 / 34 | +0.014 |

**d01 by day** (F7-rel): mean residual −0.083, −0.043, +0.178, +0.188 Δ₀ on days 7, 8, 9, 10, with 8, 4, 10 and 15
alarms. D7-rel is the same shape (−0.102, −0.062, +0.210, +0.222 Δ₀; 7, 4, 9, 9 alarms). So d01's alarms
concentrate on days 9–10, when its residual moved up by about 0.25 Δ₀. d01 has 37 of F7-rel's 95 frozen alarms but
d04 and d05 have 54 together; d01's dominance in the verdict is in the implied rate (211× against 0.0–1.4×), not
in the alarm count.

### 2. Raw latency per I/O against the peers

r(t) = d01's ln(ms per I/O) minus the peers' mean, per interval (`tables/x08_d01disk.json`, `raw_relative`).

- **A large fixed offset, not seen before this run** (reported, no criterion): d01's median r is about 1.6–2.3 log
  units in every load bin and day, so d01's latency per I/O is roughly 5–10 times its peers'. sysstat agrees:
  d01's median dm-0 await is about 1.3 ms against 0.17–0.30 ms on d02–d06. d01 is the only node on the 8168 CPU
  model (DAY11.md); whether the disk path differs with it was not examined.
- **On top of the offset, a drift.** At the 50% bin, d01's median r was 1.66, 1.60, 1.60, 1.63 on days 4–7, then
  1.61, 1.71, 1.78 on days 8–10; the lowest bins rose most (5% bin 1.67 on day 6 to 2.29 on day 10).
- **Hourly, days 7–10,** after removing each bin's days 4–6 median: d01 lag-1 autocorrelation 0.509, 10–90% spread
  0.290 log units (1.01 Δ₀). The peers have autocorrelations 0.45–0.69 but spreads of only 0.090–0.117 (0.31–0.41
  Δ₀). For D7 (loop0) d01's spread is the same (1.06 Δ₀) but its autocorrelation is 0.494, just under the plan's 0.5
  (reported beside; the plan judges F7).

### 3. d01's alarm times against sysstat, compaction and collector gaps

- **Clock check:** sar %usr + %sys against the intervals' CPU busy fraction correlates 0.9997 at lag 0 and at most
  0.32 at ±1 sample, on every node. The sar clock is UTC and aligned, so 2b is judged.
- **Bunching:** F7-rel 37 alarms over 96 hours, VMR 1.64; D7-rel 29, VMR 1.25. For comparison, d05's F7-rel alarms
  are strongly bunched (VMR 8.49, 30 alarms in 6 hours, up to 13 in one hour).
- **sysstat, d01's 10-minute samples holding an F7-rel alarm start (34) against the rest (539)**, medians, one-sided
  Mann–Whitney p for "higher in alarm samples":

  | Metric | Alarm samples | Other samples | p |
  | --- | --- | --- | --- |
  | dm-0 await (ms) | 1.235 | 1.300 | 0.79 |
  | loop0 await (ms) | 1.300 | 1.400 | 0.81 |
  | vda await (ms) | 1.415 | 1.500 | 0.80 |
  | dm-0 %util | 15.9 | 15.7 | 0.40 |
  | dm-0 tps | 253.6 | 226.2 | 0.38 |
  | %iowait | 2.96 | 4.42 | 0.93 |
  | %steal | 0.03 | 0.03 | 0.51 |
  | %usr | 14.7 | 12.5 | 0.23 |
  | %sys | 9.2 | 8.8 | 0.54 |

  None is higher at p < 0.05. Steal is nil throughout. On the other nodes only d05's F7-rel alarms meet the await
  rule (0.28 against 0.26 ms, p = 0.022).
- **Compaction:** 34 of d01's 37 F7-rel alarms have a keyspace1 compaction completion within ±10 minutes, against
  a base share of 0.95 of all test-day time. Completions are near-continuous, so this measure cannot separate
  alarms from other times. Restricting to merges with at least 100 MB in gives the same numbers: every keyspace1
  completion in the captures has at least 100 MB in. Not informative as defined.
- **Collector gaps:** d01 had one missing or not-ok interval in the 34,559 of days 7–10; no alarm had a gap in the
  10 minutes before it.

### 4. F7-rel and D7-rel with d01's own intervals left out (d01 kept in the peer means)

| Check | F7-rel | D7-rel |
| --- | --- | --- |
| Bias (A5 node rule) | **between**: max node estimate 0.197 Δ₀; no kill cell | **between**: 0.192 Δ₀; no kill cell |
| Noise | go (ratio 1.050) | go (1.075) |
| False alarms | **go**: k = 2 ratio 1.156, upper bound 1.338 against the line 2.088; implied 0.58× (kill threshold 0.0004×) | **go**: ratio 0.972, upper bound 1.113 against 1.917; implied 1.87× (d04 8.90×) |
| Detection | go: median T_D 80 s at 25%, 40 s at 50% | go: 90 s and 40 s |
| Combined | between | between |

The bias fails on other nodes, not on d01. Under A5 every node's 90% interval must lie inside ±0.15 Δ₀; no
interval lies wholly outside, but several cross the line. Point estimates beyond ±0.15 Δ₀ (F7-rel): d02 from 80% to
95% (−0.190, −0.163, −0.164 Δ₀; at 80% the interval is [−0.240, −0.126]), d03 at 5% (−0.198 Δ₀) and d05 at 60%
(+0.150 Δ₀). Intervals that cross ±0.15 Δ₀ also occur on d04, d05 and d06 at some bins. D7-rel is similar: d02
from 70% to 95% (to −0.193 Δ₀), d03 at 5% (−0.159 Δ₀), d05 at 60% (+0.153 Δ₀). Part of d02's and d03's negative bias may come from d01's upward drift through the
peer means (each peer's reference moves by d/5); this was not separated here.

## Variants run

One run (`logs/x08.log`, rc 0, 310 s, peak 2,939 MB), no variant beyond the plan. After the run, the script's output
location for the parsed sysstat tables was changed from `tables/` to `/home/kt/confirm-explore/x08_sar/` (host data
stays outside the repository); the files were moved there and nothing else changed. D7-rel was run beside F7-rel
throughout, as the plan says. No definition was changed after seeing results.

**Seen after the results and not planned:** the 5–10 fold fixed offset of d01's raw latency per I/O; that every
keyspace1 compaction is at least 100 MB, so the ≥ 100 MB filter changes nothing; the d02/d03 bias pattern and the
possible pull from d01 through the peer means. These are observations, not tested.
