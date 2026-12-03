# EXPLORE-14 (Part A): three changes on the frozen curves — results (exploratory, labelled; decides nothing)

## Erratum after the independent review, 2026-12-03 (`REVIEW-14-16.md`, commit `0b065cf`)

**What was wrong.** Two statements of wording. The review recomputed every number of this report with its own scripts and found each as reported (`REVIEW-14-16.md` §2); it corrected one count in the text and one sentence that reads too broadly (§3.1 and §3.2). Nothing was re-run for this erratum: the figures below are the review's. No table, threshold, alarm count, detection time or time to trust changes, and neither do the three answers Part C branches on.

1. **The tally in §4, expectation 3 (A2 uncapped, 2–3.5 hours after a network fault), was miscounted.** The twelve uncapped times to trust, in hours: V1 4.80 / 3.74 / 1.93 / 3.71; V3 5.38 / 3.99 / 2.10 / 4.07; A1 2.24 / 3.05 / 1.70 / 2.50 (episodes 1 / 5 / 11 / 14; §3's table in minutes). Four are inside the range, as reported. Six are longer and two are shorter, not seven and one. The table of §3 and the ranges in the same row are right.
2. **"LINKR alarms in no network episode" (§1) holds for the judged links only.** The 22-episode table judges LINKR on the links that point at the faulted node (`faults.json`; episode 1 lists `d02>d01` … `d06>d01`), and none of those alarms at k = 41.4. The faulted node's own outgoing links do: all five in each of the four network episodes, 46.9–512.7 s after the fault's start (episode 1: `d01>d03` 78.2 s, `d01>d04` and `d01>d05` 68.2 s, `d01>d06` 88.2 s, `d01>d02` 338.2 s). That fits an egress-only fault (PLAN §2), and `EXPLORE-15.md` §5 reports the same from the core.

**Changed statements (old → new):**
- §4, expectation 3, first row, "Held?": "partly: 4 of 12 inside the range (A1 three, V3 one, V1 none); 7 longer, 1 shorter" → "partly: 4 of 12 inside the range (A1 three, V3 one, V1 none); **6 longer (V1 three, V3 three), 2 shorter (episode 11 under V1 and under A1)**".
- §1, the reduced set's bullet: "LINKR alarms in no network episode." → "**None of the judged LINKR links (those that point at the faulted node) alarms in a network episode. The faulted node's own outgoing links, which the table does not judge, all do: five in each of the four network episodes, 46.9–512.7 s after the fault's start.**"

**Unchanged:** the counts of that bullet (5 detected, 4 named correctly, episode 4 by one LINKR link at 725.9 s), which rest on the judged links; every other statement and number. `tables/x14_report.md` and `x14_summary.json` carry neither sentence and are not touched.

**Run 2026-12-02 23:28 UTC** (the author's 3 December; `sigphi/tests/x14_frozen_curves.py`, 62 s, peak resident memory 2.44 GB; plan `PLAN-14-16.md` §3, committed `51970c3` with the author's note at `9315e47`, before any computation). Full output: `tables/x14_report.md`, `tables/x14_summary.json`; per-alarm rows and A2's suspected spans in `sigphi/tests/out/explore-14/` (git-ignored). ktlib, the frozen model, the stage files and the archive were read only; nothing registered changed; nothing here decides anything.

## The three answers Part C branches on

1. **Did A1 meet its criterion? Yes.** Without the repair mask k = 24.6 (at most 60), and the four network faults are detected in 28.2, 26.0, 22.7 and 26.9 s (within 60 s).
2. **Did the cap in A2 leave every detection time unchanged? Not every one: 15 of 16.**
   - A1: all four unchanged, and equal to the times with the CUSUM restarted at each baseline.
   - V1: all four unchanged between capped and uncapped.
   - V3: three unchanged. In episode 1 the uncapped CUSUM is already above threshold at onset, so it has no detection time; the capped one detects in 8.2 s. The change is in the cap's favour.
   - F7-rel at A0's pooled k: no disk-delay fault is detected capped or uncapped, so "unchanged" holds only vacuously.
   - Part C takes A1 for F11 by answer 1. Whether "unchanged" is read on the variants Part C uses (then the cap applies) or on all sixteen (then it does not) is the author's call; the plan's sentence does not say.
3. **A0's pooled k for F7-rel is 183.3.** At that threshold none of the four disk-delay faults is detected: their evidence peaks at 145–171 φ.

## Replication first

Before any variant was read the script reproduced:

- `verdict.json`'s per-unit alarms and exposure on days 7–10 at the frozen thresholds: F11 518 / 197,815; F7 95 / 197,359 (d01 37, d02 4, d03 0, d04 24, d05 30, d06 0); LINKR 579 / 989,029;
- every `td_unit` record of `faults.json` for F11, LINKR and F7 in all 22 episodes, and `attribution.json`'s detected and named;
- EXPLORE-11's rule: F11 k = 166.3 under V1 and 41.2 under V3, LINKR k = 41.4 under V1, with EXPLORE-11's training exposure, its day-7–10 alarms and exposure, and the four network faults' F11 detection times under V1 and V3 (`tables/x11_summary.json`).

Identical. The vectorised search helpers, the span finder and the capped path with an infinite cap agree with `cusum.cusum_path` and `cusum.excursions`. The peer sums of A1 were checked row by row on 1,800 rows.

## Disclosure

- **A first run.** The first run (23:24 UTC, outputs kept at `sigphi/tests/out/explore-14-run1/`, git-ignored) had no `A0u` rows in A2. They were added after it showed that F7-rel at the pooled k is never suspected in a disk-delay episode, so its time to trust could not be measured there. They use A0's own per-unit k (PLAN §3: "one k per unit for information"), are labelled information, and no criterion or branch counts them. Sections 1–3 of the two runs are identical line for line; A2's rows for the plan's four variants are the same numbers in both.
- **A1's μ0_j.** The peer sum uses each peer's frozen expected count as it is (curve rate × sent segments); `count_increments` floors μ0′ at `mu_min` afterwards, as for every count field. The other reading, each peer's μ0 floored at `mu_min` inside the sum, is reported as A1f: k, alarms and detection times are identical.
- **Peers of A1.** "The other nodes with a finite increment in g" was taken as a finite frozen (V1) increment. Every row of the four fault windows had 5 peers.
- **Peak memory** is the process's own `ru_maxrss`; `/usr/bin/time` is not installed in the container.
- No definition, criterion or threshold rule was changed after a result was seen.

## 1. A0: F7-rel at a counted-alarm threshold

Training exposure 148,023 intervals over six units, so rule R0 allows 0 excursions. **Pooled k = 183.3**, set by one excursion on d01.

| unit | frozen k | largest training φ = per-unit k | training excursions at k = 3 / 10 / 20 / 50 | days 7–10 alarms: frozen k | pooled k 183.3 | per-unit k |
| --- | --- | --- | --- | --- | --- | --- |
| d01 | 4.13 | 183.3 | 25 / 7 / 2 / 1 | 37 | 0 | 0 |
| d02 | 6.60 | 15.4 | 19 / 4 / 0 / 0 | 4 | 0 | 3 |
| d03 | 6.68 | 73.2 | 7 / 1 / 1 / 1 | 0 | 0 | 0 |
| d04 | 5.38 | 23.2 | 59 / 8 / 4 / 0 | 24 | 1 | 1 |
| d05 | 6.57 | 7.8 | 13 / 0 / 0 / 0 | 30 | 0 | 20 |
| d06 | 6.64 | 4.8 | 4 / 0 / 0 / 0 | 0 | 0 | 0 |
| all | | 183.3 | 127 / 20 / 7 / 2 | 95 | 1 | 24 |

Days 7–10, exposure 197,359, budget allows 0.36 alarms:

| threshold | alarms | per day 7/8/9/10 | × budget |
| --- | --- | --- | --- |
| frozen k | 95 | 20 / 37 / 19 / 19 | 262.0 |
| pooled k 183.3 | 1 | 1 / 0 / 0 / 0 | 2.8 |
| per-unit k | 24 | 5 / 16 / 3 / 0 | 66.2 |

- **What sets k.** One excursion on d01 on day 5, from 02:49:30 UTC (21 October), peak φ 183.3, 2,135 rows at φ ≥ 2 (5.9 hours), starting 325 s into a 40 % spikes step, not in a transient or a repair run. The next largest are d03 day 5 (73.2, 110 rows) and d01 day 6 (31.7). Its cause was not examined here; EXPLORE-08 looked at d01's disk.
- **The one alarm at the pooled k**: d04, day 7, 12:46:00 UTC, 115 s into a 70 % diurnal step; suspected for 12,690 s (3.5 hours) uncapped.
- **The four disk-delay episodes** (CUSUM from the baseline start):

| ep | load | node | frozen k: T_D (s) | pooled k 183.3: T_D | peak φ − k at the pooled k | per-unit k | per-unit k: T_D (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | 60 | d03 | 31.3 | none | −12.5 | 73.2 | 381.3 |
| 7 | 60 | d04 | 36.1 | none | −34.4 | 23.2 | 146.1 |
| 12 | 85 | d03 | 31.8 | none | −12.3 | 73.2 | 381.8 |
| 16 | 85 | d04 | 39.9 | none | −38.5 | 23.2 | 149.9 |

- **Gain inside the fault**: 1.57–1.88 φ per interval on average (largest 1.64–1.95). The four faults gathered 145–171 φ in their 15 minutes, below 183.3.
- **The 22 episodes with the deployed set reduced** to F11 (V1, k 166.3), LINKR (V1, k 41.4) and F7-rel (pooled k 183.3): 5 detected (18 with the frozen full set), 4 named correctly (11). The four are the network faults, by F11 in 92.7–116.9 s. The fifth is episode 4 (cpu_large on d05), named network wrongly because one LINKR link crosses at 725.9 s. No disk-delay episode is detected. None of the judged LINKR links (those that point at the faulted node) alarms in a network episode. The faulted node's own outgoing links, which the table does not judge, all do: five in each of the four network episodes, 46.9–512.7 s after the fault's start. The full 22-row table is in `tables/x14_report.md` §2.

## 2. A1: peer-adjusted counts for F11

| variant | k | training excursions at k = 3 / 10 / 20 / 50 | days 7–10 alarms | × budget | T_D (s), ep 1 / 5 / 11 / 14 |
| --- | --- | --- | --- | --- | --- |
| V1 | 166.3 | 908 / 170 / 39 / 17 | 0 | 0.0 | 98.2 / 116.0 / 92.7 / 116.9 |
| V3 (repair mask) | 41.2 | 890 / 152 / 21 / 0 | 2 | 5.5 | 28.2 / 36.0 / 22.7 / 36.9 |
| **A1** | **24.6** | 93 / 5 / 1 / 0 | **0** | 0.0 | **28.2 / 26.0 / 22.7 / 26.9** |
| A1m (A1 + repair mask) | 13.6 | 83 / 2 / 0 / 0 | 1 | 2.8 | 18.2 / 16.0 / 12.7 / 16.9 |
| A1f (information) | 24.6 | 93 / 5 / 1 / 0 | 0 | 0.0 | 28.2 / 26.0 / 22.7 / 26.9 |

- **What sets k.** A1: d05 on day 6 at 10:46:50 UTC, peak φ 24.6, 46 s into the repair step and inside a repair run. The repair storm still sets the threshold, but at 24.6 instead of 166.3. Next: d03 day 6 in the same repair (14.8), then d05 day 4 in a spikes step (13.5). A1m: that spikes-step excursion (13.5), then d01 day 5 at 20 % load (11.0). The six largest of each are in `tables/x14_report.md` §3.
- **A1m's one alarm on days 7–10**: d05, day 9, 14:58:30 UTC, 745 s into the 5 % trough step. It is the same event as one of V3's two alarms (EXPLORE-11 §6).
- **μ0′/μ0 inside the fault windows, faulted node** (91 rows each, 5 peers throughout):

| ep | load | node | mean μ0′/μ0 | largest | the node's own n / μ0 | mean μ0′/μ0 on the five peers |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 60 | d01 | 1.395 | 2.08 | 10.0 | 2.88–2.94 |
| 5 | 60 | d02 | 1.102 | 1.51 | 13.2 | 2.73–2.76 |
| 11 | 85 | d01 | 1.022 | 1.35 | 9.0 | 2.15–2.21 |
| 14 | 85 | d02 | 1.088 | 1.61 | 10.5 | 2.40–2.45 |

- **Two costs of the adjustment, for the record.** While one node is faulted, each of the other five has its expected count raised 2.2–2.9 times, because the faulted node is one of its five peers. And on healthy days μ0′/μ0 averages 1.16 (days 4–6) and 1.17 (days 7–10), above 1 in 45–49 % of rows, because the rule takes max(1, r); inside repair runs it averages 4.0–4.4.

## 3. A2: evidence cap and time to trust

One continuous CUSUM per unit over the false-alarm-set rows of days 7–11, uncapped and capped at G ≤ (k + 5) ln 10.

**Time from the fault's end to re-arm** (faulted unit):

| signal, variant, k | ep (load, node) | peak φ, uncapped | uncapped | decrement, φ per row | capped |
| --- | --- | --- | --- | --- | --- |
| F11 V1 166.3 | 1 (60, d01) | 1,744 | 287.9 min ¹ | 0.92 | 76 s |
| | 5 (60, d02) | 1,399 | 224.6 min | 0.92 | 75 s |
| | 11 (85, d01) | 1,618 | 115.8 min | 2.10 | 30 s |
| | 14 (85, d02) | 1,344 | 222.4 min ² | 0.89 | 46 s |
| F11 V3 41.2 | 1 | 1,744 | 322.6 min ¹ | 0.88 | 76 s |
| | 5 | 1,399 | 239.6 min | 0.95 | 75 s |
| | 11 | 1,618 | 126.3 min | 2.09 | 30 s |
| | 14 | 1,344 | 244.4 min ² | 0.89 | 46 s |
| F11 A1 24.6 | 1 | 1,278 | 134.4 min | 1.56 | 66 s |
| | 5 | 1,312 | 183.1 min | 1.18 | 75 s |
| | 11 | 1,593 | 102.2 min | 2.57 | 30 s |
| | 14 | 1,260 | 149.9 min | 1.38 | 46 s |
| F7 A0 183.3 | 2, 7, 12, 16 | 145–171 | never suspected | | never suspected |
| F7 A0u, per-unit k (information) | 2 (60, d03, k 73.2) | 171 | 11.8 min | 1.38 | 30 s |
| | 7 (60, d04, k 23.2) | 149 | 26.9 min | 0.79 | 65 s |
| | 12 (85, d03, k 73.2) | 171 | 24.2 min | 0.68 | 41 s |
| | 16 (85, d04, k 23.2) | 145 | 36.1 min | 0.56 | 89 s |

¹ Episode 6 (cpu on d01) starts before the re-arm. ² Episode 19 (mem on d02) starts before the re-arm.

**Days 7–10 under the cap:**

| signal, variant | onsets: uncapped | capped | suspected time: uncapped (s) | capped (s) |
| --- | --- | --- | --- | --- |
| F11 V1 | 0 | 0 | 0 | 0 |
| F11 V3 | 2 | 2 | 1,410 | 1,150 |
| F11 A1 | 0 | 0 | 0 | 0 |
| F7 A0 | 1 | 1 | 12,690 | 5,450 |
| F7 A0u (information) | 24 | 36 | 28,720 | 15,280 |

**Detection times** (s; "restarted" is the CUSUM from each baseline start, as `_fault_field`):

| signal, variant | ep | restarted | continuous, uncapped | continuous, capped |
| --- | --- | --- | --- | --- |
| F11 V1 | 1 | 98.2 | 28.2 | 28.2 |
| | 5 / 11 / 14 | 116.0 / 92.7 / 116.9 | same | same |
| F11 V3 | 1 | 28.2 | alarm at onset | 8.2 |
| | 5 / 11 / 14 | 36.0 / 22.7 / 36.9 | same | same |
| F11 A1 | 1 / 5 / 11 / 14 | 28.2 / 26.0 / 22.7 / 26.9 | same | same |
| F7 A0 | 2 / 7 / 12 / 16 | none | none | none |
| F7 A0u (information) | 2 / 7 / 12 / 16 | 381.3 / 146.1 / 381.8 / 149.9 | same | same |

- **Why episode 1 differs under V1 and V3.** Day 11's rows begin at 08:07:20 UTC, 17.5 minutes before episode 1's baseline. In the continuous run d01's F11 climbs to φ 145.3 at 08:24:10 in those rows and still stands at 128.2 at the onset (08:29:51). The restarted CUSUM never sees this. Under V1 the continuous run therefore crosses 166.3 sooner (28.2 s against 98.2 s); under V3 it is already above 41.2 at onset when uncapped, and at 29.1 when capped. A1 is at φ 0.0 at that onset: the pre-baseline burst is common to the nodes and cancels.

## 4. The expectations of PLAN-14-16 §7, checked

| # | Expectation | Result | Held? |
| --- | --- | --- | --- |
| 1 | A0: k between 20 and 80, set by d01 | k 183.3, set by d01 | d01 yes; value **no** |
| 1 | Disk delay detected in all four episodes, in 2–6 minutes | none detected at the pooled k (peaks 145–171 φ) | **no** |
| 1 | The 3σ clip limits the gain to about 1.5–1.9 φ per interval | 1.57–1.88 on average | yes |
| 1 | Per-unit: d03 a k under 10 and about 60 s | d03 k 73.2, 381 s (d04 k 23.2, 146–150 s) | **no** |
| 1 | Per-unit: more alarms on days 7–10 than the pooled k | 24 against 1 | yes |
| 2 | A1: storm and step bursts largely cancel | training excursions at k = 10 fall from 170 to 5; k from 166.3 to 24.6 | yes |
| 2 | k falls to 20–60 without the mask | 24.6 | yes |
| 2 | Network faults detected in 20–40 s | 22.7–28.2 s | yes |
| 2 | μ0′/μ0 inside fault windows stays under 1.2 | 1.40 in episode 1; 1.02–1.10 in the other three | **no** for episode 1 |
| 2 | Alarms on days 7–10 at most 2 | 0 (1 with the mask) | yes |
| 2 | Risk: the cancellation is partial | k is still set by a repair-run excursion (24.6); 13.6 with the mask | present |
| 3 | A2 uncapped: 2–3.5 hours after a network fault | A1 1.7–3.1 h; V1 1.9–4.8 h; V3 2.1–5.4 h | partly: 4 of 12 inside the range (A1 three, V3 one, V1 none); 6 longer (V1 three, V3 three), 2 shorter (episode 11 under V1 and under A1) |
| 3 | Uncapped: 20–45 minutes after disk delay | not measurable at the pooled k; 11.8–36.1 min at the per-unit k (information) | **not evaluable** as planned |
| 3 | Capped: under 3 minutes at 60–85 % load | 30–76 s (F11); 30–89 s (F7, per-unit k, information) | yes |
| 3 | Onsets on days 7–10 rise slightly under the cap | unchanged for the four planned variants (0, 2, 0, 1); 24 → 36 at F7's per-unit k (information) | **no** for the planned variants |
| 3 | Suspected time falls | 1,410 → 1,150 s (V3); 12,690 → 5,450 s (F7 A0) | yes |

## 5. Reading (decides nothing)

- **A1 works on this archive.** It brings F11's training-day threshold from 166.3 to 24.6 without declaring maintenance, holds days 7–10 at zero alarms and detects the four network faults in 23–28 s. That is V3's detection time with V1's alarm count. The repair mask on top roughly halves k again and costs one alarm.
- **A0 does not work as a pooled threshold.** One six-hour excursion on d01 on a training day puts k above the evidence a 15-minute disk-delay fault can gather through the clip. Per-unit thresholds detect the four faults in 2.4–6.4 minutes, at 24 alarms in four days (66 times the budget), 20 of them on d05, whose training days were quiet (k 7.8).
- **The cap does what finding 1 said it should.** Uncapped, a node stays suspected 1.7 to 5.4 hours after a 15-minute network fault, and a later fault on the same node begins inside that span in four of the twelve rows. Capped, trust returns in 30–76 s. On the plan's four variants the cap changes no onset count on days 7–10 and shortens suspected time.

## 6. For the next sessions

- **Part B (session 3).** The derived model's F7 threshold is A0's pooled k: h = 183.3 ln 10. At that h the comparator detects no disk-delay fault, so Part B's day-11 comparison for F7 starts from no detections. F11 takes 166.3 and LINKR 41.4, as planned.
- **Part C (session 4), F11.** A1 met its criterion, so C1 uses the A1 adjustment and no repair mask.
- **Part C, the cap.** See answer 2 above; the author's reading is needed before C1 is written.
- **Part C, the gate for F7-rel.** The comparator is A0: 1 onset on days 7–10 and no claimed disk fault detected. Condition 3 (median detection time at most 1.5 times the comparator's) has no finite comparator median for the four disk-delay episodes. The plan does not say how to read that; it is the author's to settle before session 4.
- **The continuous run on day 11** starts 17.5 minutes before episode 1's baseline, and those rows carry a common F11 burst. Any continuous-CUSUM result for episode 1 depends on it.
