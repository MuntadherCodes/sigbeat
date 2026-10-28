# EXPLORE-08: why d01 drives the disk false alarms

## Erratum, 2026-10-28 (after the independent review, `REVIEW-07-09.md`, commit `4f34f3b`)

**What was wrong.** `x08_d01disk.py`'s sar parser carried a midnight rule: a record more than an hour before the
previous one was moved to the next day. A daily sar text report lists the whole day's CPU block before the device
block, so the device block's first 00:10 record tripped the rule and every device record (dm-0, loop0 and vda await,
%util, tps) was stamped one day late. The CPU rows (%usr, %sys, %iowait, %steal) were right, which is why the plan's
clock check, which uses the CPU block only, passed. The review found it (`REVIEW-07-09.md` §2.1). The parser was
fixed (records keep their report's date; a time that goes backwards inside a block stops the run), the fix was checked
(sar dm-0 await against the collector's own dm-0 ms per I/O over the same 10 minutes: correlation 0.9995 on d01 and
0.9857 on d05, median ratio 1.00; 0.03 and 0.20 with the old stamps) and EXPLORE-08 was re-run in full (`logs/x08.log`,
rc 0, 238 s, peak 2,942 MB, `issues` empty). Parts 1, 2 and 4 (no sar data), the alarm times, the bunching (2a), the
clock check and the compaction and gap shares are unchanged to the last digit. The first run's log and tables are in
commit `b2452ef`; its parsed sysstat tables are kept at `/home/kt/confirm-explore/x08_sar.day-shifted-b2452ef/`.

**Changed values (old → new):**
- Expectation 2b, d01's F7-rel alarms coincide with higher dm-0 await: **not held → held**. Median dm-0 await in the
  34 alarm samples 1.235 → 1.99 ms; in the other samples 1.300 → 1.44 ms; one-sided Mann–Whitney p 0.79 → 1.4e-5.
- "On the other nodes only d05's F7-rel alarms meet the await rule" → **d02, d04 and d05** meet it. d02: 0.29 against
  0.30 ms, p 0.84 → 0.33 against 0.30 ms, p 0.011. d04: 0.19 against 0.19, p 0.15 → 0.21 against 0.19 ms, p < 1e-6.
  d05: 0.28 against 0.26, p 0.022 → 0.30 against 0.26 ms, p 2e-6. d03 and d06 have no alarms.
- d01's median dm-0 await against its peers: "about 1.3 ms" → **1.46 ms over days 7–10** (1.44 ms outside the alarm
  samples). The old figure was the median of 21 Oct 21:10 to 25 Oct 21:00 UTC. The peers' 0.17–0.30 ms are unchanged.
- The sysstat table's device rows (d01, F7-rel alarm samples against the rest: median, median, p). dm-0 await 1.235 /
  1.300 / 0.79 → 1.99 / 1.44 / 1.4e-5. loop0 await 1.300 / 1.400 / 0.81 → 2.13 / 1.53 / 5.9e-5. vda await 1.415 /
  1.500 / 0.80 → 2.085 / 1.65 / 0.0013. dm-0 %util 15.9 / 15.7 / 0.40 → 11.2 / 13.1 / 0.81. dm-0 tps 253.6 / 226.2 /
  0.38 → 148.7 / 183.9 / 0.91. The CPU rows are unchanged.
- D7-rel's await row, now in the table: 27 alarm samples, dm-0 await 1.51 against 1.45 ms, p 0.030 (held by the rule);
  loop0 1.73 against 1.55 (p 0.056); vda 1.90 against 1.68 (p 0.17). With the old stamps it read 1.27 against 1.295,
  p 0.69.
- The overall verdict stays **did not hold**: 2a (VMR 1.64 < 2) and 3 (bias between) still fail; 1 and now 2b hold.

**Also changed in this revision:** the §1 table is labelled as winsorised means and carries the unwinsorised means
beside them (`REVIEW-07-09.md` §2.2; the script now writes `mean_resid_raw_D0`), and the clock-check sentence in §3
gives every node's figures (lag 0 0.9994–0.9998, at ±1 sample up to 0.39; it said 0.9997 and at most 0.32, d01's
values). Nothing else changed.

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
| 2b | Those alarms coincide with higher dm-0 await in d01's sysstat (median higher and Mann–Whitney p < 0.05) | median await 1.99 ms in the 34 alarm samples against 1.44 ms in the other 538; p = 1.4e-5 (corrected 2026-10-28, erratum; D7-rel beside: 1.51 against 1.45 ms, p = 0.030) | **held** |
| 3 | Without d01, F7-rel's false-alarm check is go and its bias check passes | false alarms **go**; bias **between** | **not held** (false-alarm half held) |

Overall the expectation **did not hold**: two of its four parts fail. d01's disk does drift against its peers over
hours and its alarms do sit in periods of higher device await (corrected 2026-10-28, see the erratum), but they are not
markedly bunched, and leaving d01 out fixes the false-alarm check but not the bias check.

## Details

All numbers are from `tables/x08_d01disk.json`. Every reproduction check passed (`issues` empty): the per-node k = 2
counts, k = 3 counts, frozen alarms and exposure of F7-rel and D7-rel equal `verdict.json`'s `fa.per_unit_test`,
and the full-set bias equals the verdict's.

### 1. Per node, days 7–10 (registered verdict path)

| Node | F7-rel frozen alarms / k = 2 | F7-rel mean residual, winsorised / unwinsorised (Δ₀) | D7-rel frozen alarms / k = 2 | D7-rel mean residual, winsorised / unwinsorised (Δ₀) |
| --- | --- | --- | --- | --- |
| d01 | 37 / 96 | +0.061 / +0.263 | 29 / 90 | +0.067 / +0.268 |
| d02 | 4 / 47 | −0.099 / −0.154 | 2 / 54 | −0.112 / −0.168 |
| d03 | 0 / 21 | −0.076 / −0.141 | 0 / 26 | −0.070 / −0.140 |
| d04 | 24 / 217 | +0.015 / +0.035 | 59 / 280 | +0.013 / +0.048 |
| d05 | 30 / 150 | +0.083 / +0.043 | 14 / 87 | +0.086 / +0.044 |
| d06 | 0 / 44 | +0.016 / −0.048 | 0 / 34 | +0.014 / −0.054 |

The first mean is of the winsorised residuals, the bias check's input; the second, after the slash, of the unwinsorised
residuals the CUSUM runs on (`mean_resid_raw_D0`, added 2026-10-28 after `REVIEW-07-09.md` §2.2).

**d01 by day** (F7-rel): winsorised mean residual −0.083, −0.043, +0.178, +0.188 Δ₀ on days 7, 8, 9, 10
(unwinsorised +0.024, +0.059, +0.420, +0.546 Δ₀), with 8, 4, 10 and 15 alarms. D7-rel is the same shape (winsorised
−0.102, −0.062, +0.210, +0.222 Δ₀; unwinsorised +0.006, +0.044, +0.445, +0.574 Δ₀; 7, 4, 9, 9 alarms). So d01's alarms
concentrate on days 9–10, when its winsorised residual moved up by about 0.25 Δ₀ and its unwinsorised residual by
about 0.5 Δ₀. d01 has 37 of F7-rel's 95 frozen alarms but
d04 and d05 have 54 together; d01's dominance in the verdict is in the implied rate (211× against 0.0–1.4×), not
in the alarm count.

### 2. Raw latency per I/O against the peers

r(t) = d01's ln(ms per I/O) minus the peers' mean, per interval (`tables/x08_d01disk.json`, `raw_relative`).

- **A large fixed offset, not seen before this run** (reported, no criterion): d01's median r is about 1.6–2.3 log
  units in every load bin and day, so d01's latency per I/O is roughly 5–10 times its peers'. sysstat agrees:
  d01's median dm-0 await over days 7–10 is 1.46 ms (1.44 ms outside its alarm samples) against 0.17–0.30 ms on
  d02–d06 (corrected 2026-10-28; the earlier "about 1.3 ms" came from day-shifted device records, see the erratum). d01 is the only node on the 8168 CPU
  model (DAY11.md); whether the disk path differs with it was not examined.
- **On top of the offset, a drift.** At the 50% bin, d01's median r was 1.66, 1.60, 1.60, 1.63 on days 4–7, then
  1.61, 1.71, 1.78 on days 8–10; the lowest bins rose most (5% bin 1.67 on day 6 to 2.29 on day 10).
- **Hourly, days 7–10,** after removing each bin's days 4–6 median: d01 lag-1 autocorrelation 0.509, 10–90% spread
  0.290 log units (1.01 Δ₀). The peers have autocorrelations 0.45–0.69 but spreads of only 0.090–0.117 (0.31–0.41
  Δ₀). For D7 (loop0) d01's spread is the same (1.06 Δ₀) but its autocorrelation is 0.494, just under the plan's 0.5
  (reported beside; the plan judges F7).

### 3. d01's alarm times against sysstat, compaction and collector gaps

- **Clock check:** sar %usr + %sys against the intervals' CPU busy fraction correlates 0.9994–0.9998 at lag 0 and at
  most 0.39 at ±1 sample (d01: 0.9997 and 0.32), on every node. The sar clock is UTC and aligned, so 2b is judged.
  This check covers the CPU block only; the device block's alignment is verified by its correlation with the
  collector's ms per I/O (erratum).
- **Bunching:** F7-rel 37 alarms over 96 hours, VMR 1.64; D7-rel 29, VMR 1.25. For comparison, d05's F7-rel alarms
  are strongly bunched (VMR 8.49, 30 alarms in 6 hours, up to 13 in one hour).
- **sysstat, d01's 10-minute samples holding an F7-rel alarm start (34) against the rest (538)**, medians, one-sided
  Mann–Whitney p for "higher in alarm samples" (device rows corrected 2026-10-28, see the erratum; CPU rows unchanged):

  | Metric | Alarm samples | Other samples | p |
  | --- | --- | --- | --- |
  | dm-0 await (ms) | 1.99 | 1.44 | 1.4e-5 |
  | loop0 await (ms) | 2.13 | 1.53 | 5.9e-5 |
  | vda await (ms) | 2.085 | 1.65 | 0.0013 |
  | dm-0 %util | 11.2 | 13.1 | 0.81 |
  | dm-0 tps | 148.7 | 183.9 | 0.91 |
  | %iowait | 2.96 | 4.42 | 0.93 |
  | %steal | 0.03 | 0.03 | 0.51 |
  | %usr | 14.7 | 12.5 | 0.23 |
  | %sys | 9.2 | 8.8 | 0.54 |

  The three device latencies are higher in the alarm samples at p < 0.05, while the device is less busy there (lower
  %util and tps) and %iowait is not higher. Steal is nil throughout. D7-rel's alarm samples (27) against the rest
  (545): dm-0 await 1.51 against 1.45 ms, p = 0.030; loop0 1.73 against 1.55 ms (p = 0.056); vda 1.90 against 1.68 ms
  (p = 0.17); D7-rel meets the await rule too, by less. On the other nodes every node with F7-rel alarms meets the
  await rule: d02 (4 alarms) 0.33 against 0.30 ms, p = 0.011; d04 (23 alarm samples) 0.21 against 0.19 ms, p < 1e-6;
  d05 (14) 0.30 against 0.26 ms, p = 2e-6. d03 and d06 have no alarms.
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

First run (`logs/x08.log` in commit `b2452ef`, rc 0, 310 s, peak 2,939 MB), no variant beyond the plan. After the run,
the script's output location for the parsed sysstat tables was changed from `tables/` to
`/home/kt/confirm-explore/x08_sar/` (host data stays outside the repository); the files were moved there and nothing
else changed. D7-rel was run beside F7-rel throughout, as the plan says. No definition was changed after seeing results.

**Re-run, 2026-10-28,** after the sar parser fix (erratum above): one run, `logs/x08.log`, rc 0, 238 s, peak
2,942 MB, `issues` empty. The only other change to the script is that it now also writes the unwinsorised means
(`mean_resid_raw_D0`, `by_bin_pct_raw`). No definition, line or window changed; the plan's criteria were applied as
written.

**Seen after the results and not planned:** the 5–10 fold fixed offset of d01's raw latency per I/O; that every
keyspace1 compaction is at least 100 MB, so the ≥ 100 MB filter changes nothing; the d02/d03 bias pattern and the
possible pull from d01 through the peer means. These are observations, not tested.
