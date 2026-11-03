# Independent review of `sigphi/` (3 November 2026)

Reviewed at commit `fcd0e07` (the step-4b checkpoint). Read-only: no code under `sigphi/core`, `sigphi/cassandra`,
`sigphi/agent` or `sigphi/local3` was changed; the only additions are this file and the scripts under `sigphi/review/`.
Read first, as asked: `SPEC.md` with its "Changes", the `LOG.md` entries of 30–31 October, `AMENDMENT_A10.md` §3, §6
and §8, `CONFIRM_REPORT_ERRATA.md`. The code was judged against that contract, not against its own log.

What was run: `mvn test` in `core/` (57 tests, 0 failures) and `cassandra/` (8, 0 failures); the agent's pytest (9
passed); a fresh `replay-raw` on the confirmatory archive, exact and through the codec; a fresh `replay-trace` of the
p1 run's hours 12–13; `sigphi/review/recompute_f11.py` (my own CUSUM, curve, excursion, T_D and mask code, no ktlib
import, on `work/intervals` and `work/links`); `sigphi/review/check_replay.py`; `sigphi/review/WriterRestartDemo.java`.

## Findings, ranked by severity

| # | Severity | Where | Finding |
| --- | --- | --- | --- |
| 1 | **High** (campaign data loss) | `core/src/main/java/io/sigphi/core/io/JsonlWriter.java:66–71, 79–82` | A JVM restart inside the same UTC hour destroys that hour's earlier `trace`/`events` lines: the new writer truncates the hour's `.part` (`Files.newOutputStream` without `APPEND`) and the close renames it over the closed `.jsonl.gz` with `REPLACE_EXISTING`. Demonstrated: 600 lines → 5 survive, clean restart and crash alike. The campaign's crash episodes and every Cassandra restart hit this; the trace is the §7.6 and agreement-check input. The agent's writer is not affected (its file name carries the open time, `sigphi_agent.py:574`, as `kt_collector._open` does). |
| 2 | Medium (conformance, §5.1/§6.2) | `cassandra/.../SigPhiFailureDetector.java:73, 142, 157` | The synchronous Φ_stop window is fed from `System.currentTimeMillis()` (wall clock, ms); Cassandra 4.1.9 feeds its `ArrivalWindow` from `MonotonicClock.Global.preciseTime` (ns, monotonic; `FailureDetector.java:44, 303`). Intervals are rounded to ms and a chrony step moves them. "Φ_stop is exactly the stock φ-accrual with identical QoS by construction" (SPEC §5.1, §6.2, D15) is therefore not literally true in convict mode; the §7.4 result (−4…−1 ms from Cassandra's DOWN lines) is the measured, not constructed, agreement. |
| 3 | Medium (conformance, §4.5) | `core/.../live/Core.java:564–586` | The shadow is filled and cleared on the three-state learning gate (Φ_slow, Φ_stop and φ_stale all T) instead of on Φ_slow's state alone as §4.5 specifies ("observed at evaluations that left p's Φ_slow state S"; "cleared … on any evaluation of p that leaves Φ_slow's state T"). While Φ_stop or φ_stale is S and Φ_slow is T, healthy residuals accumulate in the shadow and are never cleared; a later suspicion then adopts a median diluted by pre-suspicion samples. Not covered by `LearningRebaseTest`. |
| 4 | Medium-low (conformance, §1.2, §1.4, §3.4) | agent and adapter | Three items the SPEC names are not implemented: the `hook_silent` transition after two consecutive missed work reports (§1.2); the `agent_down` log line when the agent link drops (§1.2; only a `connected` flag in status); the `late_source` counter for an age nibble ≥ 2 (§3.4). `remove(ep)`/`forceConviction(ep)` are not forwarded to the core ("the core drops/flags the target", §1.4 table): `QueueInputs.remove` is empty (`SigPhiFailureDetector.java:55`), only the synchronous window is removed. |
| 5 | Low (wrapper "never blocks") | `cassandra/.../NodeNames.java:40–41` via `SigPhiFailureDetector.name()` | For an endpoint absent from `-Dsigphi.nodemap`, `report()`/`interpret()` do a reverse DNS lookup (`getCanonicalHostName`) on the gossip thread the first time the endpoint is seen; cached afterwards. With a complete nodemap it never runs; with a mistyped one it blocks once per endpoint. The convict-mode listener adapter also keys endpoints by name (`:191`), so two endpoints with one name (the loopback case without a nodemap) deliver convictions to the wrong endpoint. |
| 6 | Low (records vs §5.1) | `core/.../live/StopDetector.java:45`, `SigPhiFailureDetector.java:162` | Two small departures from the stock `interpret`: the stock initialises `lastInterpret` at construction (so its first interpret after a slow start trips the local-pause guard), the core initialises it at the first interpret; and the stock passes the unscaled φ to `listener.convict(ep, phi)`, the wrapper the scaled one — Cassandra uses that value only in `GossiperDiagnostics` and a debug log. Neither changes a conviction decision. |
| 7 | Low (SPEC §1.2 canonical check) | `agent/sigphi_agent.py:748` | `/health` hard-codes `"writers": {"raw": {"dropped": 0}}`; the agent never counts dropped lines. A raw-file write failure raises inside `write()` and ends the sampling loop (systemd restarts it) rather than counting. The canonical check "every writer dropped: 0" cannot fail for the agent. |
| 8 | Low (defaults vs §1.1) | `core/.../live/CoreConfig.java:25`; `core/.../Config.java:100` | `stale.k` falls back to 8.0 when the model carries no `meta.stale.k` and no `-Dsigphi.stale_k` is given; the SPEC table gives no numeric default (the local tests passed 3 or 8 explicitly). `Config.peerMin()` defaults to 1 (ktlib's kill-test default) where the SPEC row says 3; the confirm configuration sets 3, the FlatModel configuration of the local test leaves `peers_used` 0 anyway. Harmless today, undocumented. |
| 9 | Low (unrecorded translation choice, §4.6) | `core/.../live/Core.java:628` | A suspected field whose shadow holds ≥ `n_min` samples in total but no bin with ≥ `n_bin` is treated as not adopted (shadow cleared, CUSUM and state kept). §4.6 as written would still "reset the field's CUSUM" with every offset unchanged (a silent alarm reset). The code's choice is the safer one but is not in the LOG's list of accepted choices. |
| 10 | Records | `LOG.md:1160`, commit `fcd0e07` message | "core 60 tests" — there are 57 (`@Test` count 57; surefire 57). The step-3 claim "the live schedule reproduces ktlib's arithmetic on real data" rests on a feed of the FA-set rows only (`CoreReplay.java:423–429`), so the AR(1) adjacency over excluded steps, the deadline and the partial path were never exercised on data (the LOG says so for the last two). The live attribution path (`Core.attribute`, peak excess since onset) is unit-tested only; the archive comparison covers the batch `Faults.java` path. |

Everything else checked is in order; the details, the evidence and the suggested fixes follow.

## 1. Conformance to SPEC

**Fields, curves, CUSUM, peer rule (§2–§4.3).** `fields/Fields.java` is `fields.py` line for line for the deployed
variants (validity rules, the 0.01 ms floor of F7, `reqok`, the link fields on `x_target`/`ok_target`);
`model/Curve.java` reproduces `numpy.interp` including the end constants and the NaN fallback, `in_range` on `[lo, hi]`,
the count floor; `accrual/Cusum.java` is `cusum.py`'s `consecutive`, `innovations`, `cont_increments` (nearest-bin σ with
the lower tie, Huber clip with NaN pass-through), `count_increments` (`numpy.maximum(NaN, floor)` kept NaN), `cusum_path`,
`excursions`; `accrual/Peer.java` is `PartSet.peer_transform` with `searchsorted` alignment and `peer_min`. The live
per-step form in `Core.stepField` (lines 458–490) is the same arithmetic one row at a time: adjacency `okNow && lastOk &&
g − lastG == 1`, hysteresis `k − 1`, `G` held on NaN. Confirmed on data: the fresh exact replay equals `verdict.json` per
unit for all ten fields (108 units; `sigphi/review/out/check_replay.txt`), and my own implementation of F11 and LINKR
equals both (518 / 197,815; 579 / 989,029; k = 2 and k = 3 counts; `sigphi/review/out/recompute_f11.md`).

**Φ_stop (§5.1).** `StopWindow` is `ArrivalWindow`/`ArrayBackedBoundedStats` line for line (seed with the initial
value, `≤ maxInterval` learned, ring of 1,000, `mean = sum / size`), checked bit-identical against Cassandra's own class
on ns instants by `ArrivalWindowCrossCheckTest`. `StopDetector.interpret` is `FailureDetector.interpret` with the strict
inequality and the pause guard. The departures are findings 2 and 6: the deployed clock (wall ms, not monotonic ns) and
the `lastInterpret` initialisation. Fix for 2: take `MonotonicClock.Global.preciseTime.now()` (or `System.nanoTime()`)
for the synchronous window with the constants in ns, keep the wall-clock ms for the core input and the trace; the
cross-check test already runs in ns. Then "by construction" holds up to the instants.

**φ_stale (§3.4 as corrected).** `StaleWindow.onArrival` evaluates at heartbeat arrivals only, `y = ln(1 + age)`,
`phiFromTail(Q((y − μ) / max(s, 0.1)))`, hysteresis `k − 1`; the frozen setting never learns, the learning setting
learns under the pre-and-post gate and the `age_p999` cap; `StaleBaseline.fit/pool/chooseK` is the §3.4 procedure
(`k ≥ 3`, steps of 0.1, `floor(budget × pair-weeks)`). `Core.newStaleWindow` takes the pair entry, else pooled, else
`stale.mu/sd`, else absent and counts `stale_no_baseline`. Correct. `calibrate-stale` reconstructs the ages the same way
(`StaleCalibration`, one test).

**Learning, shadow, re-baselining (§4.4–4.6, revision-4 rules).** The learning gate, the capped step, the own-residual
learning for peer fields, the count log-ratio `ln((n + 1)/(μ₀ + 1))`, the three conditions, adopt-only-suspected, the
per-bin median / `ln(Σn/Σμ₀)` with `Σn = 0` skipped, bins below `n_bin` untouched, the link shadows, the record at every
execution and the re-evaluation after adoption are all as written (`Core.java:558–682`). Finding 3 (the shadow's own
gate) and finding 9 are the two departures. Fix for 3: fill the shadow when `t.slowSuspected` after the evaluation and
clear it when `!t.slowSuspected`, independently of Φ_stop and φ_stale (which keep gating the live baseline and the
adoption, as §4.4 and §4.6 say).

**Attribution (§5.3).** `Attribution.name` is A10 §6 (largest excess per resource among candidates, margin 1.0, else
`unattributed`); the batch `Faults.attribution` reproduces `attribution.json` for all 22 episodes on both replay
paths (my check). Online, candidates are the fields with `preState` T at the onset step and the excess is the peak since
onset (`Core.java:480, 512`), which is the online reading of "below at onset / since onset"; it is tested only on the
synthetic world (`SlowAttributionTest`), see §3 below.

**Only StopVerdict convicts (§5.4).** `ConvictPath.consider(StopVerdict)` is the single route; `SlowVerdict` has no
listener, `isAlive` or convict member; the wrapper calls `consider` only from `interpret()` in convict mode. The
reflection test pins it. Correct.

**Agent (§1.2, §2.6, §3).** The hook refuses any bind but `127.0.0.1` (`Hook.__init__`), one connection at a time;
`work` is paired by `s`, kept when ahead, counted `hook_late`/`hook_absent` disjointly; `req` and every unreadable
quantity are the absent code, never zero, a true zero delta is code 0; an invalid interval sends all fourteen absent;
the HTTP port refuses wildcards and binds to the interface's address. The codec is the Java codec line for line (half-even
rounding in both). The §7.3 comparison against the original collector is independent and passed. Missing: finding 4's
`hook_silent`; finding 7's dropped count.

**Adapter (§1.4, §6.2).** Shadow mode forwards every `IFailureDetector`/`FailureDetectorMBean` method to the inner stock
detector and registers the Gossiper's listener there; convict mode keeps the listeners and convicts through the path;
`setPhiConvictThreshold` updates both detectors. The wrapper's `report()`/`interpret()` do the window call, one
`ArrayBlockingQueue.offer` and the delegation, inside a catch of `Throwable` counted by call, and the delegation runs
outside the catch (so a stock exception still propagates as it would unmodified) — as specified. The queue drops and
counts when full (`CoreThread.offer`). The one blocking call reachable from a gossip thread is finding 5.

## 2. Bugs

- **Units.** The core is in ms throughout and the stop constants are converted from the `cassandra.fd_*_ms` properties;
  the agent's `rq_wait_us` is `d_thr_all_wait / 1000` (ns → µs) and `Quantities.rowFromSignature` multiplies back by
  1,000; `dt` is ms in the wire and seconds in the row. Consistent. The ms clock of the synchronous window is finding 2.
- **Overflow.** `JsonlWriter.lastFlushMs` is 0, not `Long.MIN_VALUE` (the fixed case); `U16h.encode` clamps at
  `MAX_CODE`; `Signature.boundaryFromStamp` uses `floorDiv/floorMod`; `StopWindow.sum` is a long over ≤ 1,000 ms-scale
  intervals. No overflow found.
- **NaN.** Absent quantities are NaN end to end; `countIncrements` keeps a NaN μ₀ NaN (not floored); `Curve.interp`
  returns NaN for a NaN abscissa; `EventsSink.nz` writes NaN/∞ as `null`; `StateFile.nz` writes `"nan"` and reads it
  back. The learning step skips a non-finite own residual. Correct.
- **Concurrency.** The core is touched only by the core thread (inputs are closures on the queue; the status snapshot is
  built inside the tick task); the synchronous `StopWindow` is `synchronized`; counters are `LongAdder`s. The
  `ConvictPath.convictions` counter and `StopDetector.lastInterpret` are plain read-modify-writes from the single
  `GossipTasks` thread, as in the stock class. No race found.
- **gzip flushing and rotation.** The sync flush once a second is in place (`GZIPOutputStream(…, true)`); rotation is
  forward-only. **Finding 1** is the remaining defect: the file name is the hour start, so a second writer in the same
  hour reopens and then replaces the same path. Fix: open the `.part` with `CREATE, WRITE, APPEND` (concatenated gzip
  members read back as one stream with `GZIPInputStream`), and on close never `REPLACE_EXISTING` — if the target exists,
  append the `.part`'s bytes to it or rename with a `-<open time>` suffix as the collector does. Add the restart case to
  `JsonlWriterTest` (my `WriterRestartDemo.java` is the scenario).
- **State file.** `StateFile` saves and restores the CUSUM states, offsets, shadows, last rows, the stop windows and the
  guard, the stale window and the target bookkeeping, and `TraceStateTest` shows a cut-and-restore continuing
  identically at a quiet point. Pending intervals, link observations and the September baselines are not saved (the
  first two are documented; a restart loses the baselines' windows, cold-started afterwards — acceptable, not stated).
- **Hysteresis.** `k − 1` everywhere (fields, φ_stale, `chooseK`), re-arm strictly below. Correct.
- **Σn = 0.** Skipped in adoption (`Core.java:616`), tested (`countBinWithZeroCountsIsSkipped`). Correct.
- **Config defaults.** All table rows of §1.1 match (`interval_s` 10, `peer_min` 3, `peer_wait` 1, `peer_expect` 3,
  `attr_margin` 1, `hysteresis` 1, `stale.window/sigma_min/n_min` 200/0.1/20, `stale.age_max_ms` 20,000,
  `stale.in_phi_slow` off, `proc.k` 3, learning off, `t_rebase_s` 600, `n_min/n_bin` 30/6, queue 65,536, hook deadline
  3,000, ports 9116/9114) except finding 8.

## 3. Tests

**What each test checks, against its claim.** The codec, field, curve, CUSUM and peer tests compare the Java against
fixtures written by ktlib (`make_fixtures.py`) — independent. `ArrivalWindowCrossCheckTest` drives Cassandra's own
class — independent, in ns. `FieldsTest`/`RecordsTest` cover the builder on hand-made records; the archive equality
(`compare_intervals.py`, 39,802 rows per node) is the real evidence. `CoreScheduleTest` does check the expected-node
rule, the deadline, the early evaluation, late and duplicate stamps and `peers_used`. `LearningRebaseTest` checks the
gate, the cap, the shadow, adopt-only-suspected, `Σn = 0`, the link shadow and the stop-S refusal. `StaleWindowTest`
checks the §7.1 sentences (stopped collector within 2 minutes at k = 3; one late signature not). `WrapperTest`,
`RobustnessTest`, `TraceOrderTest` check what they say with a mock inner and a scripted clock. The agent tests check the
hook protocol, absent-never-zero, the bind refusals and the synthetic tree against the **original** collector.

**Tests that judge code with the same code.** `TraceStateTest.liveEqualsReplay…`, `SignatureInputTest` and
`compare_core_path.py` compare one Java core with another Java core on the same inputs: they establish determinism
and the equivalence of the input paths, not correctness against ktlib. `StaleWindowTest` pins numbers produced by the
implementation itself (the "finding" rows); its pass criteria are the spec's, the pinned values are regression pins.
The §7.6 pass is of the same kind (live Java = replayed Java); it is what §7.6 asks for. `compare_equivalence.py`'s
reference is ktlib — independent — but its judgement of D7 "not carried" and the grazing rule are the test's own.

**Untested paths that matter for the campaigns.**

1. A JVM restart inside an hour (finding 1) — no test; `JsonlWriterTest` covers one writer lifetime.
2. The shadow's gate when Φ_stop or φ_stale is S while Φ_slow is T (finding 3).
3. Convict mode against the real Gossiper with the wall-clock ms window under clock discipline (finding 2); the §7.4
   check did two STOP/CONT episodes.
4. `hook_silent`, `agent_down`, `late_source` (finding 4) — do not exist.
5. The wrapper under real gossip concurrency (several `report()` callers while the core thread lags); `RobustnessTest`
   uses one offering thread.
6. The peer-relative rule at the deadline against ktlib on data: the archive never reaches the deadline (the LOG says
   so), so `deadline_evaluations`, `partial`, and the "evaluated alone with `peers_used` 0" case have unit tests only.
   On a campaign a single late node will produce residuals that ktlib's offline replay (all peers present) will not
   reproduce; the agreement check should expect that and the LOG does not say so.
7. The live attribution path on data (peak excess since onset vs ktlib's `max_excess_phi` over the fault window) —
   only the batch path is compared; a `replay-raw --core` on day 11 with the verdicts' `resource` against
   `attribution.json` would close it.
8. A state-file restore with pending intervals or an open suspicion (the test cuts at a quiet point).
9. `NodeNames` without a nodemap (finding 5) and `HttpStatus` binding to `names.addressFor(node)` when the host name
   resolves to a loopback entry in `/etc/hosts` (`SigPhiRuntime.java:184`).

## 4. Recomputations

All numbers below were recomputed by me; the scripts are in `sigphi/review/`, their outputs in `sigphi/review/out/`.

| Quantity | Claimed (LOG / SPEC / errata) | Recomputed | Reproduces |
| --- | --- | --- | --- |
| Exact path: alarms / k = 2 / k = 3 per field vs `verdict.json` | all ten fields equal (F2 87/303/167 … F11 518/1717/1190, LINKR 579/2944/1614, LINK 887/2423/1549) | fresh `replay-raw` (449 s each path): every unit of all ten fields equal to `verdict.json`; `F11 d01` unit file byte-identical to the 31 Oct run | yes |
| Exact path: fault day | 22 attribution rows identical | detected/named/correct identical to `attribution.json`, both paths | yes |
| Codec path, F11 | max \|Δφ\| 0.011, alarms 518/518, k2/k3 unchanged | 0.0114, 518/518, 1717/1717, 1190/1190 | yes |
| Codec path, other fields | F2 0.0005, F3 0.0036 (2 grazing), F4 0, F5 0.019, F7 0.034 (1 grazing, k3 262→263), F10 0, LINKR 0.008, LINK 0.030 (2 grazing, k2 2423→2425 miss) | the same numbers under my own grazing rule; LINK's k = 2 line missed by one, as recorded; D7 absent through the codec | yes |
| §7.6: live events = replay | 73,693 = 73,693, identical | my `replay-trace` of hours 12–13 with `model-p1.json`: 73,693 lines, **byte-identical** (`cmp`) to the live files; the driver had compared key-sorted JSON | yes, and stronger |
| F11 false alarms | 518 onsets over 197,815 intervals; 158.4 per pair-week; 1,425× the budget | 518 / 197,815; 158.37; 1,425× (no ktlib) | yes |
| LINKR | 579 / 989,029; 35.4; 319× | 579 / 989,029; 35.41; 319× | yes |
| k\* on days 4–6 | 166.3 (0 allowed; 156.8 with one), exposure 148,369; 413 training alarms at the frozen k; 0 alarms on days 7–10 | 166.3 / 156.8 / 148,369 / 413 / 0; grid 1263/908/170/17/11/3/1/0 at k = 2/3/10/50/100/150/157/167 | yes |
| Four network faults, F11 T_D | 8.2 → 98.2, 6.0 → 116.0, 12.7 → 92.7, 6.9 → 116.9 s | 8.16 → 98.16, 5.97 → 115.97, 12.72 → 92.72, 6.93 → 116.93; all 22 F11 and 110 LINKR `td_unit` records equal `faults.json` | yes |
| EXPLORE-11 thresholds | F11 V1 166.3, V2 166.3, V3 41.2, V4 119.6, V5 20.3, V2f 41.2; LINKR 41.4, 41.4, 34.5, 30.4, 30.4, 34.5 | identical, every variant and field | yes |
| EXPLORE-11 masks and exposures | F11 342 / 485 / 32,353 / 42,957; LINKR 1,710 / 2,425 / 186,963 / 246,591; training exposures 148,369 and 741,813 | identical | yes |
| EXPLORE-11 days 7–10 alarms | F11 0/0/2/0/3/1; LINKR 0/0/0/1/0/0 | identical | yes |
| EXPLORE-11 net faults' F11 T_D | V1 98.2/116.0/92.7/116.9; V3 28.2/36.0/22.7/36.9; V4 78.2/86.0/72.7/86.9; V5 28.2/26.0/32.7/26.9; V2f 208.2/206.0/202.7/206.9 | identical | yes |

Not recomputed: the implied factor 0.1512 (it is ktlib's Markov chain; reproduced by `f11_fa_gap.py` with ktlib, which I
read but did not re-derive), the `ref` cross-check table, the (d) tables of `f11_fa_gap.py`, and the "named resource
changed" column of EXPLORE-11 for the 18 non-network episodes.

## 5. Records that claim more than was shown

1. "Φ_stop is exactly the stock φ-accrual and its QoS is identical by construction" (SPEC §5.1, §6.2, D15; LOG step 4a).
   The formula is identical and cross-checked; the deployed clock is not Cassandra's (finding 2). The honest statement
   is the §7.4 measurement: within −4…−1 ms of Cassandra's own DOWN lines on two episodes.
2. "core 60 tests" (LOG step 4b, commit `fcd0e07`): 57.
3. LOG step 3, archive check 2: "the live schedule reproduces ktlib's arithmetic on real data" — on the FA-set rows fed
   with every node present; the schedule's distinctive parts (deadline, partial, alone) were not exercised, which the
   same entry says two sentences later. The headline should carry the qualification.
4. SPEC §4.5 vs the code (finding 3): the SPEC text and the LOG's "implementation choices accepted" do not mention that
   the shadow follows the three-state gate; either the text or the code should change.
5. SPEC §1.2/§1.4/§3.4 name `hook_silent`, `agent_down`, `late_source` and the forwarding of `remove`/`forceConviction`
   to the core as implemented behaviour; they are not (finding 4). §7.1's agent and cassandra test lists do not claim
   tests for them, so the gap is in the normative text only.
6. LOG step 4b, §7.6: "identical line for line" was judged on key-sorted JSON (`run_7_4.py:731`); it is in fact
   byte-identical, so the claim is understated rather than overstated. Recorded here so the stronger check is used.
7. The SPEC's §7.4 check-4 wording "the hook's lateness under the `cpu.max` throttle" is met by the SIGSTOP/SIGCONT
   deviation, recorded in "Changes" — fine; but "two orders below the 3,000-ms default" rests on 186 boundaries of one
   JVM at duty 0.2, which is one datum, as the LOG itself says.

## Suggested fixes, in order

1. `JsonlWriter`: append-mode `.part`, no `REPLACE_EXISTING`; test a restart inside the hour. (Before any campaign.)
2. `SigPhiFailureDetector`: feed the synchronous window from the monotonic ns clock with ns constants; keep wall ms for
   the core. Re-run §7.4 check 3/4 once.
3. `Core.learnPhase`: shadow on Φ_slow's state alone; add the Φ_stop-S/Φ_slow-T case to `LearningRebaseTest`.
4. Implement or strike from the SPEC: `hook_silent`, `agent_down`, `late_source`, `remove` → core.
5. `NodeNames`: never resolve on a gossip thread (fall back to the IP text and resolve off-thread); key the convict
   adapter by endpoint.
6. Count dropped raw lines in the agent, or say in the SPEC that the agent's writer has no drop counter.
7. Record findings 8 and 9 in SPEC "Changes" (the `stale.k` fallback, `peer_min`'s ktlib default, the no-qualifying-bin
   case), and correct the test count and the three sentences of §5.

## Confirmation of the fix round (3 November 2026, commits `5a974ef` … `5b0ba8e`)

Method. A worktree at `ae1edaa` (the code before any fix) received each new test file, or — where a test uses an
interface that did not exist before (findings 2, 4, 5, 6) — a probe written in the old API that asserts the same
behaviour; every one was run there and at `5b0ba8e`. The nine diffs were read for anything beyond the findings. The two
changes made after the local re-check were checked against `cassandra-all-4.1.9-sources.jar` (`Gossiper.java`,
`FailureDetector.java`). One hazard of the confirmation itself: the old worktree's `mvn install` replaced the shared
`sigphi-core` artefact in `~/.m2`, so the adapter suite at HEAD first ran against the old core (5 failures, 2 errors);
after reinstalling HEAD's core the three suites pass: core 69, cassandra 11, agent 10.

| # | Status | Evidence |
| --- | --- | --- |
| 1 | **Fixed as suggested** (first-record names rather than append; a dead writer's `.part` recovered; plain files appended) | `JsonlWriterRestartTest` (4): old code 4 failures ("5 of 605 lines"), new code passes. Local re-check: the killed life's two `.part` files recovered, no file shrunk across two restarts, last trace line 432 ms before the kill. Gap: `Trace.readLines` over a cut file has no unit test; its evidence is the re-check's replay of the recovered file (3,434 lines). |
| 2 | **Fixed as suggested** (`MonotonicClock.Global.preciseTime`, ns constants, `tn` in the trace and the replay) | Probe `finding2_windowRunsOnNanoseconds`: old "expected 11000000000 but was 11000"; probe `finding2_replayUsesTn`: old "expected 3000700000 but was 3000"; the committed `StopDetectorTest`/`WrapperTest`/`TraceStateTest` tests do not compile against the old API and pass at HEAD. Re-check: core S within −4…0 ms of every DOWN line. |
| 3 | **Fixed as suggested** | `LearningRebaseTest.shadowFollowsPhiSlowAloneNotStopOrStale`: old "expected 0 but was 9", new passes. Not exercised live (re-baselining off in the shadow run). |
| 4 | **Fixed, with one correction after the re-check** (see below) | Probe `finding4_coreInputsExist`: the old core has none of the five inputs; `AdapterInputsTest` (3) and `AdapterEventsTest` pass at HEAD; `RuntimeWiringTest` on the old code: "expected init but was hb". Re-check: `remove`/`force` lines at both restarts, `hook_silent`/`agent_down` by the fake-agent test. |
| 5 | **Fixed as suggested** | Probes in the old API: `finding5_convictionsKeyedByEndpoint` fails (a conviction reached the other endpoint), `finding5_noDnsOnTheAddressSide` fails ("expected 127.0.0.1 but was localhost"); `WrapperTest.convictionsAreKeyedByEndpointNotByName` passes at HEAD. |
| 6 | **Fixed as suggested** | Probes: `finding6_guardFromConstructionAndInitLine` old "expected true but was false"; `finding6_listenerGetsUnscaledPhi` old "expected 32.67 but was 14.19" (scaled); new passes. Re-check: the clean shutdown's forced conviction S +1 ms from the DOWN line. |
| 7 | **Fixed as suggested** | `test_health_reports_the_raw_writers_real_dropped_count`: old `ValueError` at `sigphi_agent.py:597` (the closed handle propagates); new passes. |
| 8 | **Fixed** (`peer_min` 3) **and recorded** (`stale.k` 8 fallback, SPEC Changes) | `ConfigTest`: old "expected 3 but was 1"; new passes. No archive result changes: every configuration in use sets `peer_min` explicitly. |
| 9 | **Recorded** in SPEC Changes (3 Nov, item 9) | Text only; the code is unchanged. |
| 10 | **Recorded** in LOG (3 Nov, "Corrections of the record first") | The three sentences as asked: 57 tests, the step-3 headline's scope, the live attribution path. |

**The two changes made after the local re-check, against Cassandra 4.1.9.**

- *`remove(ep)` resets Φ_stop's window only.* `FailureDetector.remove` is `arrivalSamples.remove(ep)` and nothing else.
  The Gossiper calls it in two places: `notifyFailureDetector` (`Gossiper.java:1355–1365`) on a generation change
  **when the local state is not alive** ("this node was dead and the generation changed … clean the fd intervals for it
  and relearn them"), immediately before `fd.report(endpoint)` of the new generation; and `evictFromMembership`
  (`:652–658`) on a membership removal. The first version of the fix dropped the whole target, which on every restart
  of a dead peer erased the monitor's capacity state and swallowed Φ_stop's S→T (a fresh target starts T): the first
  re-check showed no T after either restart. The corrected `Core.onRemove` matches the stock exactly for the first
  call site; for the second (eviction) the core keeps a target that will never be evaluated again (its pending
  intervals age out of the expected set after `peer_expect_intervals`) — harmless, and a membership removal is outside
  the campaigns' faults. Confirmed correct.
- *`forceConviction(ep)` holds S until the next heartbeat.* The stock `forceConviction` (`FailureDetector.java`) hands
  `getPhiConvictThreshold()` to every listener and keeps no state; its only caller is `Gossiper.markAsShutdown`
  (`:612–631`), which calls `markDead` first (the DOWN line, `isAlive` false) and then `forceConviction`. The stock
  node's `isAlive` then stays false until the next applied state of a newer generation (`handleMajorStateChange` →
  `markAlive` → ECHO → `realMarkAlive`, the UP line). The core's flag is cleared by the first heartbeat of that
  generation (`notifyFailureDetector` reports before `applyStateLocally` marks alive), so the core's T precedes
  `realMarkAlive` by at most the ECHO round trip and follows it by at most one interpret: re-check +113 ms (clean) and
  +991 ms (kill, where the T was the window's own verdict). The first version let the next interpret's φ override the
  flag 60 ms after the DOWN line. Confirmed correct; the `stop` transition's scope `forced` marks the source.

**Anything new, found by reading the nine diffs.**

1. `hook_silent` counts a boundary as missed when `req_absent` is true as well as when `hook.absent` is true
   (`SigPhiRuntime.java`, the `onSig` handler). `req_absent` is also true when the host *did* report but the four
   counters were missing (the table's beans do not exist yet, `WorkCounters`), so `hook_silent` can be raised at a cold
   start although the hook is not silent. Low; the agent's `hook.absent` alone is the SPEC's signal. Not changed here.
2. The `init` trace line is written with the wrapper's clock suppliers at construction; a test that scripts the clocks
   after construction gets an `init` instant on the real clock (the core thread's guard then starts from a meaningless
   instant). Production and the two runtime tests use real clocks throughout; no effect on a deployment.
3. `JsonlWriter.recoverParts` recovers every `<name>-*.jsonl.gz.part` in the directory at construction, so two adapters
   pointed at one output directory would recover each other's open files. No configuration does that.
4. `Trace.readLines` holds one trace file in memory (an hour's file, tens of MB); acceptable for the replayer.
5. The LOG's sentence "each failed on the code before its fix" is loose for findings 2, 4 (wrapper), 5 and 6, whose
   committed tests fail to *compile* against the old code; the probes above are the behavioural evidence.
6. Finding 8 recorded `stale.k` 8 as the fallback; nothing in the archive replays or the local test depends on it.

Verdict: the fix round closes findings 1–8 as suggested or acceptably otherwise, records 9 and 10, and the local
re-check's two corrections are faithful to Cassandra 4.1.9. Residual items: 1 above (low), the `Trace.readLines` unit
test gap, and the finding-3 path's lack of live exercise.
