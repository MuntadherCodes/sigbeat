# Confirmatory test (A10), day 7 (test 1 of 4): 2026-10-22 21:00 – 2026-10-23 21:00 UTC

Day 7 is sealed until `results/confirm/work/frozen/model.json` is committed (`CLAUDE_CONFIRM.md` §3). Nothing in this
note comes from day-7 collector data. Day 7 appears only through the runner logs on w1 (the author allowed them for
part A) and through what the freeze's ingest reads at the day-6/day-7 boundary (section 6).

## Freeze (23 October, 16:38:51–17:05:00 UTC, laptop)

Part A (DAY6.md, committed in `aa4e585`) ran first. The day-5 and day-6 sync was one kt-sync with `--day-end`
22 Oct 21:00. The freeze ran `tools/freeze.sh` (committed with the freeze), DAY6.md's step 5 with three additions:
`.venv/bin/python` as the interpreter, a per-stage timer with the children's peak RSS, and a dirty count in the
first line. The `dirty=8` it printed counts the eight synced data files, which are tracked but not committed yet; the
frozen paths had 0 changes (`git status --porcelain -- ktlib bin node config PREREG.md infra/ansible/vars`).

### 1. Environment

- **Job:** run as `nohup setsid`, `OPENBLAS/OMP/MKL_NUM_THREADS=1`, `ulimit -v 10000000` (author's decision), log
  `logs/freeze-2026-10-23.log`. Checked once after the start: ingest PID 1796 had 1 thread, the three variables set
  to 1, and an address-space limit of 10,240,000,000 bytes.
- **Interpreter:** `.venv/bin/python` → `/usr/bin/python3.12` (3.12.3, built 31 Aug 2026), `sys.prefix`
  `killtest/.venv`. Packages (`pip freeze --all`, 19 lines, SHA-256 `5d57cd66…`): numpy 2.5.3, pandas 3.0.6,
  scipy 1.18.1, PyYAML 6.0.3, pytest 9.1.1.
- **Same as the R0–R5 harness of 22 Oct.** That run used `.venv/bin/python` (its job script; `sys.executable` for
  pytest and `kt`; tracebacks in `harness.log` point into `killtest/.venv/lib/python3.12/site-packages`). No file
  under `.venv` has changed since 22 Oct 10:30 UTC (`find .venv -newermt '2026-10-22 10:30'`: 0, `.pyc` included),
  and the harness started at 10:38:39. The harness report does not list package versions itself.
- **Why not bare `bin/kt`:** the system python3 has no numpy (`kt status`: `ModuleNotFoundError: No module named
  'numpy'`).

### 2. Inputs not committed yet (SHA-256 before the job, checked again after it)

`freeze-inputs.sha256` (977 lines, SHA-256 `21dc2aba…`) lists every file below with its hash. `sha256sum -c` after the
freeze: all 977 OK. The later commit of the synced files can be checked against it.

| File | SHA-256 | Read by the freeze |
| --- | --- | --- |
| `runner/dedicated/steps.jsonl` (618,508 bytes, to day 7 seq 156) | `dcca075f9c307bd82298d4e558647cc12d23d4025fabea85c1752b6518c3fe96` | yes: labels only (`ingest.py:233–246`) |
| `runner/dedicated/repairs.jsonl` | `5ecbbd5e9716ffe56cd6be984f9602eda3f33eafb040651c57c53db3a9fe92dc` | yes: repair windows (`:252`) |
| `captures/df-d01.jsonl` … `df-d06.jsonl` | `e6f17ce1…`, `993dd4d6…`, `4d186bcc…`, `61331cba…`, `70a78e6d…`, `88f45ab6…` (full values in the file) | no |
| `captures/compaction_history-*.csv` (36, six of them new: `…-20261023T161626.csv`) | in the file | no: only `kt report --captures` reads them (`a10.py:316–334`) |
| raw files with start ≤ 22 Oct 21:00:00: 155 per node, `d0x-20261016T121410` … `d0x-20261022T210000` (930) | the 930 raw lines hash to `826bfd03…` | yes: `ingest.py:63–78` opens every file that starts at or before `t_max`; the 21:00 file is read to 21:00:10 |

Committed inputs, for reference: `hosts.json` `d3b4ab5c…`, `capacity-dedicated.json` `d72529f1…` (unchanged),
`runner/dedicated/health.jsonl` `7f76c0ac…` (not read by the freeze).

### 3. Run

| Stage | Start | Run time | rc | Peak RSS |
| --- | --- | --- | --- | --- |
| ingest (days 2–6) | 16:38:51 | 674 s | 0 | 4,692 MB |
| power (reference mode) | 16:50:05 | 37 s | 0 | 1,293 MB |
| choose (fixed) | 16:50:42 | 1 s | 0 | 124 MB |
| freeze (with knee variants) | 16:50:43 | 857 s | 0 | 1,766 MB |
| **Total** | | **26 min 9 s** | | |

The 22 Oct estimate was 25–35 min. Peak RSS was 4.7 GB, under the 10 GB cap.

### 4. Checks (DAY6.md step 6)

| Check | Result | Source |
| --- | --- | --- |
| `kt status` | ingested days [2, 3, 4, 5, 6]; one ingest (16:50 UTC, days 2–6); power and choose done; frozen yes (17:05:00) | `kt status` |
| `ingest.json` | six nodes, days [2, 3, 4, 5, 6]; 43,185 intervals on d01, 43,186 on the others; 215,910–215,930 link rows; x100 from the fallback (section 5) | `ingest.json` |
| `ingest_log.jsonl` | 1 line: days [2–6], `t_max` 1792702800 (22 Oct 21:00:00), `last_record_t` 1792702810, `unsealed` false | `ingest_log.jsonl` |
| capacity file | `d72529f1…`, unchanged | `sha256sum` |
| `stages/choose.json` | `choice` fixed. peer: F2, F3, F7, D7; primary: F4, F5, F10, F11, LINKR, LINK; knee null everywhere | `choose.json` |
| `stages/power.json` | `mode` reference; curve days [4, 5], reference day 6 | `power.json` |
| `meta.days_seen`, `breach`, `forced` | [2, 3, 4, 5, 6], [], false | `model.json` |
| `meta.ingest_log` | the one ingest above | `model.json` |
| `meta.git` | commit `aa4e585c61de43a4d03e7361f4a133c3c2d9b4da` = HEAD, `dirty` false | `model.json`; `git rev-parse HEAD` |
| `meta.config_sha256` | `c0e220c3d572233d7785c718e7dd188b1fd81a29854541c8f5a373fded70fb2d` = `config_hash(load('config/confirm.yaml'))` now. `config/` is unchanged since the `confirm-prereg` tag (`git diff confirm-prereg HEAD -- config/`: empty) | `model.json`; `stages.config_hash` |
| `meta.code_sha256` | `0c426ce3214acb3a…`, 32 files = the 22 Oct harness run's value = the 17 Oct hold-stop deviation commit `0052f65` (DAY1.md:614). Since the tag only `bin/kt-faults`, `bin/kt-probe` and `ktlib/remote.py` changed, all in `0052f65`. `code_manifest.py --check`: matches (`41f552f4…`) | `model.json`; `stages.code_hash()` |
| `meta.x100` | equal to `ingest.json` | `model.json` |
| `meta.knee_model_sha256` | `0158c42b41e0d77eecae5e8624aa55743f310667214d54048ae0adb7065edd97` = `sha256sum frozen/knee_model.json` | same |
| `frozen/model.sha256` | `3235309dd47752b291ff6f2cd298d3c68efc5ba0d9d68b33fcebfa09c56e30f9` = `sha256sum frozen/model.json` | same |
| target ARL, δ0 | 544,320 intervals; 0.28768 | `model.json` `meta` |
| Kill-test count | 0 (`find results/killtest -newermt '2026-10-16 00:00' \| wc -l`) | — |
| No day ≥ 7 in any ingest | intervals per node only days 2–6; 1 row per node with `t0` ≥ 22 Oct 21:00:00 (section 6) | `work/intervals/` |

### 5. The frozen model

**Frozen k per CUSUM** (`kt freeze`'s printout; k = h / ln 10, from `parts.<f>.units.<u>.model.h`):

| Field | Variant | k (d01, d02, d03, d04, d05, d06) |
| --- | --- | --- |
| F2 | peer | 4.19, 5.63, 5.79, 5.84, 5.82, 5.64 |
| F3 | peer | 4.68, 5.03, 4.74, 4.87, 4.92, 4.72 |
| F4 | primary | 6.16, 6.04, 5.75, 6.20, 5.92, 6.04 |
| F5 | primary | 6.12, 6.03, 5.96, 6.07, 5.97, 5.94 |
| F7 | peer | 4.13, 6.60, 6.68, 5.38, 6.57, 6.64 |
| D7 | peer | 4.09, 6.17, 6.46, 5.53, 6.49, 6.33 |
| F10 | primary | 0.42 on all six |
| F11 | primary | 6.10, 6.16, 6.14, 6.13, 6.11, 6.09 |
| LINKR (30 links) | primary | 5.79–6.25 |
| LINK (30 links) | primary | 3.35–5.66 |

**False-alarm ratio go lines** (`ref.ratio_go_line`; `ratio_ub_max` 1.3 is the floor):

| F2 | F3 | F4 | F5 | F7 | D7 | F10 | F11 | LINKR | LINK |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1.972 | 1.862 | 2.537 | 3.695 | 2.088 | 1.917 | 1.300 (fixed: no finite h0 ratio, `stages.py:618–621`) | 3.188 | 2.751 | 2.150 |

- **Units without a model:** none. Every field has its 6 node units (LINKR and LINK 30 links each).
- **Variant `null`:** none.
- **Knee variants** (`frozen/knee_model.json`, candidates 5.0, 3.0, 2.0): F3 peer, s* null; F7 peer, s* null. "no
  knee candidate passed on the reference day" for both. They are reported only (A10 §8).
- **Day-6 reference excursions** (`ref.excursions`, summed over units; exposure in intervals): F2 k2 68, k3 40,
  frozen 19; F3 28/23/20; F4 164/98/13; F5 32/27/23; F7 118/42/13; D7 137/61/18; F10 0/0/0; F11 415/302/145;
  LINKR 549/315/105; LINK 677/480/295. The same order as the kill test's day-3 references (e.g. dedicated F11 frozen
  14, 24, 17 on 3 nodes).

**Sample-size rule (`kt power`, reference mode; `undecided_below` 0.90, design value at k = 4)**:

| Field | Design pass probability | By test days 1 / 2 / 3 / 4 |
| --- | --- | --- |
| F2 peer | 0.9195 | 0.01 / 0.5035 / 0.809 / 0.9195 |
| F3 peer | **0.0** (below 0.90) | 0 / 0 / 0 / 0 |
| F7 peer | 1.0 | 0.84 / 0.996 / 1.0 / 1.0 |
| D7 peer | 0.9995 | 0.6305 / 0.982 / 0.999 / 0.9995 |
| LINK (report only) | **0.062** (below 0.90) | 0 / 0.0005 / 0.016 / 0.062 |

Recommendation: `test_days` 4, `fixed` true. Note: "Residuals of day 6 against the days 4-5 curves (out of sample);
simulated with 3 training and 1-4 test days; design value at k = 4."

**For the report: the sample-size rule and the "undecided" outcome apply to continuous fields only.**
- **Why.** `kt power` simulates the pass probability of the bias check and skips every field that is not continuous
  (`stages.py`, `_power_reference`: `if v.kind != "cont": continue`). A10 has the bias check for continuous fields only
  (A10:212), and its power calculations (runs 27–29) size that check.
- **Which fields.** F4, F5, F10, F11 and LINKR are count fields (`fields.py:224–241`). So they have no entry in
  `meta.design_power`.
- **What it means for the verdict.** The undecided rule (A10:181; `stages.py:788–795`) finds no power for them and does
  not apply. A between-the-lines result on F11 or LINKR is therefore **conditional**, not undecided.
- **How count fields are judged.** By the count check (rate-ratio bounds), the false-alarm ratio and implied rate, and
  the real-fault rate-ratio line (lower bound at least 3).

**x100 (load-bin scale; fallback: median `x_req` of `ok` intervals in 95% block steps on days 4–6, ÷ 0.95,
`ingest.py:410–415`)**:

| Node (CPU) | x100 (req/s) | 95% intervals | Per day 4 / 5 / 6 | Block 20 / 50 / 80% as % of x100 |
| --- | --- | --- | --- | --- |
| d01 (8168) | 1,554.63 | 1,437 | 1,490.3 / 1,765.4 / 1,447.6 | 18.6 / 49.4 / 81.2 |
| d02 (8280) | 2,420.21 | 1,437 | 2,426.4 / 2,187.1 / 2,477.2 | 20.0 / 51.1 / 79.6 |
| d03 (8358) | 2,939.79 | 1,437 | 3,071.8 / 2,800.0 / 3,170.7 | 22.5 / 54.4 / 87.2 |
| d04 (8358) | 2,523.47 | 1,437 | 2,490.8 / 2,593.1 / 2,489.2 | 19.6 / 49.5 / 81.3 |
| d05 (8280) | 2,561.79 | 1,437 | 2,590.5 / 2,683.8 / 2,381.2 | 20.1 / 47.3 / 78.3 |
| d06 (8358) | 2,937.58 | 1,437 | 2,928.3 / 2,943.1 / 2,928.7 | 19.5 / 49.8 / 77.8 |

Sanity check, from `work/intervals/`:
- **Same as ingest.** The recomputed median equals `ingest.json` on all six nodes.
- **Transients make little difference.** Leaving out the 204 transient intervals changes it by at most 0.4%.
- **Near-linear scale.** The 20, 50 and 80% blocks fall at 18.6–22.5, 47.3–54.4 and 77.8–87.2% of x100.
- **Sum.** 14,937.5 req/s, or 3.27 node requests per client operation at 100% (4,572.30 op/s).
- **d01 carries less.** 10.4% of the requests against 16.2–19.7% on the others. The kill test showed the same:
  dedicated d01 x100 1,593.5, also an 8168, "the dynamic snitch sends more reads to faster replicas"
  (`results/killtest/DAY1.md:141, 179`).
- **Per-day spread.** Up to ±10% per node (d01 day 5: 1,765.4).

### 6. Day 6/day 7 boundary (author's decision, 22 Oct)

- **Day 6 seq 188** (mix `change`, 50%, 30 min) actually ended at 22 Oct 21:00:06.371. Day 7 seq 0 actually started
  at 21:00:06.379 (`steps.jsonl` `end`, `start`).
- **The 21:00:00–21:00:10 interval on every node** (d01–d06): day 6, seq 188, `usable` false, `fa_set` false, bin 2.
  Its midpoint 21:00:05 is before seq 188's end.
- **Why it is not usable.** Every interval of a mix step is `excluded` (`ingest.py:289`: `mix != "normal"`). All 181
  day-6 seq-188 intervals on d01 are excluded. So it enters no fit, no reference and no false-alarm set. On 22 Oct
  the day-4 test interval was usable because day 4's seq 188 was a block step.
- **Largest `t1` among the day-6 intervals:** 22 Oct 21:00:10.000 on all six nodes. Exactly one interval per node has
  `t0` ≥ 21:00:00.
- **Nothing else from day 7.** `last_record_t` is 21:00:10.

### 7. Warnings (`logs/freeze-2026-10-23.log`)

| Type | Count (power / freeze) | Rehearsal | Known (DAY6.md 6) |
| --- | --- | --- | --- |
| `RuntimeWarning: divide by zero encountered in log` (`fields.py:166`, F7/D7) | 21 (6 / 15) | 14 | yes |
| `ConstantInputWarning` (`curves.py:49`, F10) | 2 (0 / 2) | 2 | yes |
| `RuntimeWarning: All-NaN slice encountered` (`stages.py:618`, F10) | 1 (0 / 1) | 1 | yes |
| Other | 0 | 0 | — |

**Zero-sector check (days 4–6).** Intervals with 0 sectors and at least 10 I/Os: **0**, on `dm` and `sl`, for
read+write, read only and write only.
- Intervals with 0 sectors and any I/O: 8. They are d03 2, d05 4 and d06 2, all on the write side, each with 1 I/O.
- `min_ios_per_interval` 10 marks all of them not ok.
- F10 still had no event on days 4–6 (k 0.42 on all six; reference excursions 0).

### 8. The w1 pause of 22 Oct 16:12:10 in the freeze (for the record; nothing changes because of it)

- **The pause.** It is described in DAY6.md, "w1 pauses". The client sent almost nothing to any node from 16:12:11 to
  16:12:17. The backlog arrived at 16:12:18–20.
- **Labels.** The 16:12:10–16:12:20 interval (g 179268553) and the next one, 16:12:20–16:12:30 (g 179268554), are on
  every node: day 6, seq 157 (block 60%), `ok`, `usable` and `fa_set` true, not transient, not excluded. So they are
  in the reference-day fits and in the false-alarm reference.
  - Bins for 16:12:10–20: d01 10 (95%), d02 8 (80%), d03 7 (70%), d04 6 (60%), d05 7 (70%), d06 7 (70%).
  - Bins for 16:12:20–30: d01 9 (90%), d02 7, d03 3 (30%), d04 6, d05 6, d06 7.
  - In the interval before (16:12:00–10): d01 8, d02 7, d03 6, d04 6, d05 5, d06 6.
- **Thresholds.** h0 is solved from each unit's fitted model (AR(1) with Student-t innovations, or a per-bin count
  model; `checks.py:638–669`), not from a maximum. The two intervals are among the day-6 rows each fit
  uses. Their effect on h0 was not computed.
- **CUSUM maxima.** Day-6 φ was rebuilt for every unit with the freeze's own functions. Script (laptop scratchpad, not committed), read-only:
  `…/scratchpad/window_check.py`; log `window.log`. **No unit's day-6 φ maximum falls in the window, or in the 5
  minutes after it.**
- **Excursions that start in the window:**
  - **F11 (primary), all six nodes:** at 16:12:10 a k2, a k3 and a frozen-threshold excursion. The window
    increments are 23.0–61.5. These are 6 of F11's 145 day-6 frozen-threshold excursions.
  - **LINKR:** frozen-threshold excursions at 16:12:10 on d01>d03, d04>d03 and d04>d06, plus d03>d02 at 16:13:10.
    That is 4 of 105. k2 excursions at 16:12:10 on 7 links.
  - **LINK:** none at 16:12:10. Two frozen-threshold excursions start in the 5 minutes after it (d02>d06 16:13:50,
    d05>d03 16:15:10), out of 295. Whether they come from the pause is not known.
  - **F2, F3, F4, F5, F7, D7, F10:** no excursion in the window or the 5 minutes after. On d01, F7 and D7 φ were
    already high before the window: their maxima are at 16:07:20 and 16:10:00, before the pause.
- **Day 7 (runner logs only).** The seq 35 and seq 37 stalls are in DAY6.md, "w1 pauses". Their cause is not known
  from runner data. Nothing from day 7 was read beyond the runner logs.

### 9. Commit

- **Waiting for the author's go.**
- **Freeze commit:** `work/config.json`, `work/ingest.json`, `work/ingest_log.jsonl`, `work/stages/`, `work/frozen/`,
  this note, `tools/freeze.sh`, `freeze-inputs.sha256` and `logs/freeze-2026-10-23.log`. `work/intervals/` and
  `work/links/` are git-ignored.
- **After it, separately:** `steps.jsonl`, `repairs.jsonl`, `df-*.jsonl` and the six new captures (author's decision
  2), then `tools/backup.sh`.

## After the freeze (23 October)

- **Freeze commit:** `ed2f42f` (the 12 files of section 9).
- **Synced data files:** committed separately in `3be5022`. Before that, all 14 (`steps.jsonl`, `repairs.jsonl`, the six
  `df-*.jsonl`, the six `compaction_history-d0x-20261023T161626.csv`) matched `freeze-inputs.sha256` (`sha256sum -c`).
- **Backup** after both commits: `/out/sigphi-experiment-20261023T172017Z.bundle` (91 commits), and both Terraform
  states (`/out/terraform*.tfstate.20261023T172017Z`).
- **Checks:** `stages.model_committed(results/confirm/work)` True; tree clean; kill-test count 0.

## Coming days (author, 23 Oct)

**Daily checks on sealed days (from Sat 24 Oct: days 8, 9, 10, and day 7 as it closes) use only the runner logs on w1
and kt-health's live status.** That covers kt-runner state and steps (on time, achieved against offered, p99, errors,
rc, loadgen CPU), repairs, collectors, Jolokia and disk. It excludes collector data, `/recent`, Cassandra logs and
per-step CPU. No nodetool. Days 7–10 are ingested only by the verdict stage, after the fault day.

**The CPU-model read stays** (author, 23 Oct, about 17:25 UTC): `grep -m1 'model name' /proc/cpuinfo` on each node.
It is live hardware status, not test data. This corrects the first version of this paragraph (`0d3368f`), which had
left it out.

### The frozen model and ingest.json to c0 (planned for Monday 26 Oct; done 23 Oct, see "Copy to c0" below)

The gate on c0 loads `frozen/model.json` from `kt-faults --work` (`bin/kt-faults:186`, `ktlib/analysis/gate.py:57`).
Without it the gate is "settle time only" (`bin/kt-faults:187–188`). c0 has no `/opt/sigphi/results/confirm/work` yet
(checked 23 Oct). This is the kill test's README:187 step with the confirm paths. Copying to c0 changes c0, so it waits
for the author's go on Monday.

1. **Laptop, before:** `git status` clean at or after `ed2f42f`; `sha256sum results/confirm/work/frozen/model.json`
   = `3235309d…` = `frozen/model.sha256`.
2. **Copy:**
   ```bash
   ssh -F infra/ssh_config_confirm c0 'mkdir -p /opt/sigphi/results/confirm/work'
   rsync -a -e "ssh -F infra/ssh_config_confirm" results/confirm/work/frozen results/confirm/work/ingest.json \
       c0:/opt/sigphi/results/confirm/work/
   ```
   Only `frozen/` (model.json, model.sha256, knee_model.json) and `ingest.json`. Not `intervals/`, `links/` or
   `stages/`.
3. **c0, after:**
   - `sha256sum` of the four files equals the laptop's: model `3235309d…`, knee `0158c42b…`, and `ingest.json`'s
     hash from the laptop.
   - `cd /opt/sigphi/killtest && venv/bin/python bin/kt --config config/confirm.yaml status --work
     /opt/sigphi/results/confirm/work` shows frozen yes.
   - c0's code: `venv/bin/python -c "from ktlib.analysis.stages import code_hash; print(code_hash())"` gives
     `0c426ce3…`, 32 files. The manifest check that `kt-faults run` makes (`bin/kt-faults:72–90`) matches.
4. **Later laptop rsyncs from c0** (`c0:/opt/sigphi/results/confirm/ → results/confirm/`) now see a `work/` on c0.
   Add `--exclude work/`, so c0's copy never overwrites the laptop's work folder after the verdict stages start.

### Copy to c0 (author's go, 23 Oct, 17:25–17:28 UTC, from the home network, laptop IP 169.224.4.24)

Steps 1–4 above, done on Friday instead of Monday.

| Step | Result |
| --- | --- |
| 1. Laptop | tree clean at `0d3368f` (after `ed2f42f`); `frozen/` and `ingest.json` unchanged against HEAD. `model.json` `3235309d…` = `frozen/model.sha256` |
| 2. Folder on c0 | `/opt/sigphi/results/confirm/work` did not exist; created (`mkdir -p`, owner root) |
| 2. Copy | rsync dry run: exactly `ingest.json`, `frozen/`, `frozen/knee_model.json`, `frozen/model.json`, `frozen/model.sha256`. Then the rsync: rc 0. On c0 the folder holds only those four files |
| 3. Hashes on c0 = laptop | `model.json` `3235309dd47752b291ff6f2cd298d3c68efc5ba0d9d68b33fcebfa09c56e30f9`; `model.sha256` `2cce96d3…` (it holds `3235309d…`); `knee_model.json` `0158c42b41e0d77eecae5e8624aa55743f310667214d54048ae0adb7065edd97`; `ingest.json` `38e2703bc1da6ee6b8bf931433949850ed99239ad2ccc008caaa4f39d99ea7fb` |
| 3. `kt status` on c0 | c0's venv, `--config config/confirm.yaml`: ingested days [2, 3, 4, 5, 6]; frozen yes (Fri Oct 23 17:05:00). power and choose show "-" because `stages/` is not copied; the gate does not read them |
| 3. c0's code | `code_hash()`: `0c426ce3214acb3aa49190b8c15611c0953efdd6ac578eda56711b4b8ac8832b`, 32 files = the frozen model's `code_sha256`. `config_hash(config/confirm.yaml)` on c0: `c0e220c3…` = the model's |
| 3. Manifest | c0's `results/confirm/CODE_MANIFEST.sha256` is `41f552f4…`. `kt-faults`' own `check_manifest` (loaded from c0's `bin/kt-faults`, run with c0's venv, the path from `faults.code_manifest`): **0 mismatches** |
| 3. Frozen checks | `stages.check_frozen(model, cfg, work=c0's folder)`: no issue (code, config, `model.sha256`, x100 against `ingest.json`). Run as a read-only call; `model_committed` is None on c0, which is not a git checkout |

**What the gate reads from that folder.** `frozen/model.json` (`gate.py:57`) and each node's x100 from `ingest.json`
(`gate.py:24–25, 45`). Nothing else.

**Step 4: rsyncs from c0 from now on.** Laptop syncs exclude the work folder:

```bash
rsync -a -n -i --exclude work/ -e "ssh -F infra/ssh_config_confirm" c0:/opt/sigphi/results/confirm/ results/confirm/
rsync -a    --exclude work/ -e "ssh -F infra/ssh_config_confirm" c0:/opt/sigphi/results/confirm/ results/confirm/
```

The rsync from c0 appears only in the day notes (DAY6.md step 3, a past record, is not changed). kt-sync on c0 writes
`raw/`, `runner/`, `fio/`, `captures/` and the capacity files (`bin/kt-sync:52–79`). It never touches `work/`.
