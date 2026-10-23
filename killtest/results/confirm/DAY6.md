# Confirmatory test (A10), day 6 (training 3 of 3): 2026-10-21 21:00 – 2026-10-22 21:00 UTC

## Daily check and day-5 sync: pending (no SSH access from the laptop, 10:32 UTC)

Done on 23 October: see "Part A, done 23 October" at the end of this note. As of 22 October it was not done yet. It runs when the author is back on the usual network (author's choice, about 10:50 UTC).

- **What happened.** At 10:32 UTC the first `ssh -F infra/ssh_config_confirm w1` was refused on port 22. From then on
  c0, w1 and d01 all timed out.
- **Cause, from the laptop side.**
  - The laptop's public IP today is 82.199.216.123 (`curl https://api.ipify.org`).
  - That address is outside the firewall's SSH range, `ssh_allow_cidrs = ["169.224.0.0/21"]`
    (`infra/terraform-confirm/confirm.tfvars:6`, used at `main.tf:64`).
  - Outbound SSH works from this network: `github.com:22` answered (publickey refusal).
  - Nothing on the droplets or the firewall was changed, and no API call was made: `TF_VAR_do_token` is unset in this
    shell, and `tools/do-check.sh` was not run.
- **Why the test does not depend on it.** The runner on w1 and the collectors on d01–d06 run on their own. Laptop
  access is only needed for the checks and the sync.
- **Still to do from the usual network:** items A1–A5 at the end of this note (DAY5.md's list). After that, day 5 is
  synced, committed and backed up. If they are not done before Friday, Friday's sync (`--day-end` 22 Oct 21:00)
  brings day 5 and day 6 together. The daily-check items are then reported first, before the freeze.

## Freeze preparation (laptop only, 22 October)

Read-only on data, apart from the timing rehearsal (5), which ran in a scratch folder. Nothing on the droplets.

### 1. Which days the freeze ingests: 2–6

**The ingest.** `kt ingest --days 2 3 4 5 6`, as the 19 October entry says: "every stage ingests the training days
with the others: 2–6, 2–10, 2–11" (`AMENDMENT_A10.md:733–734`), and days 2–3 "still ingest for the burn-in report"
(`:738–739`). `ingest()` writes `ingest.json` afresh for exactly the days given (`ingest.py:408–409, 430–436`). So the
frozen model's `days_seen` will be [2, 3, 4, 5, 6] (`stages.py:523`).

**Curves and thresholds use days 4–6 only.**

| Use | Days | Where in the code |
| --- | --- | --- |
| Data the freeze loads | curve ∪ reference ∪ final_training = 4, 5, 6 | `stages.py:531–533` (`ArmData(days=…)`, filtered at `checks.py:111–112`) |
| Threshold models, references, excursion counts | day-6 residuals of the days 4–5 curve | `stages.py:582, 593–599` (`PartSet(F2, …, cd, [rd])`) |
| Cost-model coefficients | 4–5 (threshold curve), 4–6 (frozen curve) | `stages.py:588–589` |
| Frozen curves | refit on 4–6 | `stages.py:625–627` |
| Count floor | 4–6 | `stages.py:598` (`count_floor(F2, fd)`) |
| Knee variants (F3, F7; reported only) | 4, 5, 6 | `stages.py:556` |
| `kt power` (reference mode) | days 4–5 curve, day-6 residuals | `stages.py:325, 332` |
| x100 (load bins) fallback | 95% blocks of days 4–6 | `ingest.py:410–415` (`days_of(cfg)["final_training"]`) |
| **Days 2–3** | **only** the burn-in report, after the freeze, against the frozen curves | `a10.py:134–142` (`ArmData(days=final_training ∪ burn_in)`) |

No other caller loads days 2–3. Every other `ArmData(…)` call names curve, reference, final-training, test or fault
days (`grep -rn "ArmData(" ktlib/`: `stages.py:266, 332, 451, 533, 556, 867, 1025`; `a10.py:67, 104, 142, 185`).
`config.py:200–204` refuses a burn-in day that is also a training day. A10 says the same: "fitted from day 6's
residuals against the curve of days 4–5" (`AMENDMENT_A10.md:219–220`); "curves refitted on days 4–6" (`:330`).

### 2. Which capacity file the ingest reads: `results/confirm/capacity-dedicated.json`, by exact name

- **What `kt ingest` opens.** It builds the path `os.path.join(args.capacity_dir, f"capacity-{arm}.json")` for each
  arm (`bin/kt:60–61`). The only arm is `dedicated`. So with `--capacity-dir results/confirm` it opens
  `results/confirm/capacity-dedicated.json` and nothing else. There is no pattern.
- **What it uses from that file.** Only `x100` (`ingest.py:410`). The file has none (SHA-256 `d72529f1…`, 19 Oct
  entry), so ingest takes the registered fallback.
- **The one pattern in the code.** `capacity-*.json` appears only in `bin/kt-sync:62`. It copies both files from w1 to
  c0, and the laptop rsync mirrors them. That is a copy, not an analysis read. Other mentions: `bin/kt-faults:152`
  reads w1's `/var/lib/sigphi-kt/capacity-dedicated.json` on the fault day, by exact name; `ktlib/synth.py:136`
  writes synthetic files.
- **So `capacity-dedicated-day1.json` stays where it is.** No moving commit was made. A move would not stick anyway:
  the next `rsync -a c0:/opt/sigphi/results/confirm/ results/confirm/` would copy c0's copy back to
  `results/confirm/`.

### 3. Checks on the current code (`bcfedec`)

Same settings as on 17 October: run as `nohup setsid`, `OPENBLAS/OMP/MKL_NUM_THREADS=1`, `ulimit -v 6000000`, with a
log file. Checked once after the start: harness PID 721 had 1 thread, the three variables set to 1, and an address
space limit of 6,144,000,000 bytes. The tree was clean at `bcfedec`.

| Check | Result | Source |
| --- | --- | --- |
| `kt preflight --token-expires 2026-12-15 --test-end 2026-10-28` (10:37 UTC) | rc 0. PASS P1–P7, P9–P11. P1: 90 values, 0 mismatches. **P2 manifest: 35 files, matches the tree.** P11: dry run on this code, 15 checks. P8 MANUAL (no IP passed, as on 17 Oct; today's IP would fail it, see above) | `repro/day6-prefreeze-preflight.json` |
| `code_manifest.py --check` | matches; manifest SHA-256 `41f552f4…` (= the 17 Oct reference) | stdout |
| Harness `day6-prefreeze` (R0–R5, `--ingest`), 10:38:39–11:36:35 UTC | **ALL PASS**. `frozen_paths_dirty` false; `code_sha256` `0c426ce3…` (= DAY1.md's hold-stop commit value) | `repro/day6-prefreeze.json` |
| R0 config hash | `8210925b…` = frozen | same |
| R1 pytest | 134 passed, 2 warnings, 1,844 s | same |
| R2 freeze rebuild | 0 differences, 0 beyond 1e-9, 0 meta differences, 371 s | same |
| R3 verdict (days 4–7) | 0 differences, 0 beyond 1e-9, 486 s | same |
| R4 faults (day 8) and final | 0 and 0, 23 s | same |
| R5 ingest (days 2–8) | 12 files byte-identical, `ingest.json` equal, 751 s | same |

### 4. `results/confirm/work`

- **How the kill test made its folder.** `results/killtest/work` was never made by hand. The first
  `kt ingest --work results/killtest/work` created it (`bin/kt:44–45`, `ingest.py:371–372`), on 4 October.
- **Today.** `results/confirm/work` was created empty (`mkdir`, 10:38 UTC). Friday's ingest writes the first files
  into it: `config.json`, `ingest.json`, `ingest_log.jsonl`, `intervals/`, `links/`. `ingest_log.jsonl` therefore
  starts with the freeze's own ingest.
- **Committed or ignored.** As in the kill test (freeze commit `65c5f51`):
  - `work*/intervals/` and `work*/links/` are git-ignored (`.gitignore`: `results/confirm/work*/intervals/`,
    `…/links/`). They hold derived tables from raw data.
  - Everything else is committed at the freeze: `config.json`, `ingest.json`, `ingest_log.jsonl`, `frozen/`,
    `stages/`. Checked with `git check-ignore` on each path.
  - An empty folder does not show in git, so `work/` first appears with Friday's freeze commit.

### 5. Timing rehearsal (scratch, no commit; nothing is decided from its numbers)

- **Setup.**
  - Folder: the laptop scratchpad (`…/scratchpad/rehearsal/`), outside the repository. Nothing in it is committed.
  - Code: `bcfedec`, unchanged, in the same job as the harness (it ran after the harness, alone).
  - Scratch copy of `config/confirm.yaml`: only the `days:` block changed, every role shifted down one day, so day 5
    stands in for day 6. burn_in [2], curve [3, 4], reference 5, final_training [3, 4, 5], first_test 6, test
    [6–9], fault 10. This keeps the real freeze's shape: two curve days, one reference day, three final-training
    days.
- **Inputs.**
  - Read-only: `results/confirm/raw`, `hosts.json`, `--capacity-dir results/confirm` (the real capacity file).
  - A scratch copy of the runner logs, cut at the last raw record on the laptop (21 Oct 05:59:59 UTC). It ends at
    day 5 seq 84 (656 step records); otherwise the 60-s end check (P5) would stop the ingest.
  - So day 5 is 9 of its 24 hours. Day 5 is synced in full only in part A.
- **Commands.** `bin/kt --config <scratch>.yaml` with `ingest --days 2 3 4 5`, then `power`, `choose`, `freeze`.

| Stage | Run time | rc | Peak RSS | Note |
| --- | --- | --- | --- | --- |
| ingest (days 2–5, 5 to 06:00) | 488 s (11:36:36–11:44:44) | 0 | 3,469 MB | 29,116–29,117 intervals per node; 145,565–145,585 link rows |
| power (reference mode) | 20 s | 0 | 941 MB | |
| choose (fixed) | 1 s | 0 | 125 MB | |
| freeze (with knee variants) | 657 s (11:45:05–11:56:02) | 0 | 1,326 MB | `git` bcfedec, `dirty` false; code `0c426ce3…` |
| **Total** | **19 min 26 s** | | | |

- **Errors.** None. All four stages exited with rc 0.
- **Warnings: 17, none fatal.**
  - 14 × pandas "divide by zero encountered in log";
  - 2 × `curves.py:49` "An input array is constant" (spearmanr);
  - 1 × `stages.py:618` "All-NaN slice" (`np.nanmedian` of the bias-equivalent ratios of a field with no finite
    h0).
  - None stopped a stage. Whether the real data give the same warnings is seen on Friday.
- **Friday's estimate.** Scaled by data volume, about 25–35 min in all:
  - ingest: 5 full days against 3.4 here, so about 12 min;
  - freeze: 3 full training days against about 2.4, so about 14 min.
- **Memory.** Ingest peaked at 3.47 GB resident for 3.4 days, under a 6 GB address-space cap. With 5 days it could
  come near that cap, so Friday's cap is 10 GB (author's decision, below). An ingest stopped by the cap writes no
  `ingest.json` and no log line. Re-running it is harmless: it is days 2–6 only, with no sealed day.

### Author's decisions (22 October, about 12:00 UTC)

1. Friday's freeze job runs with a **10 GB** address-space cap (`ulimit -v 10000000`). The laptop has about 14 GB
   available.
2. The freeze commit holds only the frozen analysis and its note. The day-6 sync files (`steps.jsonl` as synced, the
   new captures) go in a separate commit after it.
3. Friday's note confirms that the freeze reads only days 2–6 from the synced step log. What the code does at the
   day-6/day-7 boundary is in 7 below. It is not quite "nothing"; the author decided to keep the code and report it
   (7).

### 6. The rehearsal's 17 warnings, by type

- **How they were found.** `power` and `freeze` were re-run on a copy of the rehearsal's work folder (scratch,
  12:01–12:13 UTC, same settings), with a hook that prints each warning's `ktlib` call path and the field in scope.
  The hook shows every repeat, so it printed 23 lines where Python's default filter printed 13 for the freeze. The
  types and sites are the same.
- **By stage** (from `rehearsal.log`): ingest 0, power 4, choose 0, freeze 13.
- **Counts below.** Each warning comes from a calculation over the training days' intervals (rehearsal days 2–5).
  None is from a test day.

| Type (count in the rehearsal) | Where, and why | With full data on Friday |
| --- | --- | --- |
| `RuntimeWarning: divide by zero encountered in log` (14: power 4, freeze 10) | `fields.py:166` (`_disk`), for F7 and D7 (`dm` and `sl`): `z = log(sectors × 512 / I/Os)` is −inf in an interval with I/Os but 0 sectors. Rehearsal days 2–5: 11 such intervals (d01 6, d05 4, d03 1; the same intervals on `dm` and `sl`). Every one has fewer than 10 I/Os, so `min_ios_per_interval` 10 (`fields.py:165`) marks it not ok and it enters no fit | **Expected.** About 3 per day appear (11 in 3.4 days). Harmless as long as every such interval stays under 10 I/Os. Friday check: count intervals with 0 sectors and at least 10 I/Os on days 4–6 (expect 0) |
| `ConstantInputWarning: An input array is constant` (2) | `curves.py:49` (`_direction`, `spearmanr`), for F10 (count field), in the threshold curve (`stages.py:599`) and the frozen curve (`stages.py:627`) | **Expected, at least the threshold curve's.** F10 had **0 events** on every node and every day 2–5 (drops + errors on eth1), so the days 4–5 curve is certainly constant. The frozen curve's warning appears unless day 6 has an F10 event. A10 lists F10 as descriptive (`AMENDMENT_A10.md:146`). The kill test's verdict had it as "undecided (constant zero)" (`:58`) |
| `RuntimeWarning: All-NaN slice encountered` (1) | `stages.py:618`, F10: no F10 model has a finite h0, so the bias-equivalent ratio is NaN. The ratio go line then takes the fixed `ratio_ub_max` 1.3 (`stages.py:619–621`) | **Expected unless day 6 has F10 events.** Same cause as the line above |

None of the 17 stopped a stage. None comes from the day handling, the capacity file or the sealing code.

### 7. Day 7 and the freeze's ingest: what the code reads at the boundary

Shown on real training data at the day-4/day-5 boundary. This was a scratch ingest of day 4 alone, with the real
config, code `bcfedec`, the scratch work folder `…/scratchpad/warn/work-day4`, and a file trace. Day 5 is a
training day, so this read nothing sealed. Friday's ingest of days 2–6 meets the day-6/day-7 boundary in the same way.

| What | What the code does | Day-4 test |
| --- | --- | --- |
| Step log | `load_steps` parses every line of every `steps.jsonl`, including the next day's (`ingest.py:233–246`). It uses only times and labels: start/end, day, seq, segment, level, mix, idle, phase, hotspot (`:244–245, 274–285, 362`). No measured value (p99, achieved, errors) is read | — |
| Day window | `t_max` = the latest `planned_end` of the requested days' steps (`ingest.py:355–363`), i.e. 21:00:00 of the last day | `t_max` = 20 Oct 21:00:00 |
| Raw files | Files that start after `t_max` are never opened (`ingest.py:68`). The file starting exactly at `t_max` (the next day's 21:00 file) **is opened**. Reading stops at the first record later than `t_max` + 10 s (`:77–78`) | `d0x-20261020T210000` opened; 13 lines read (to 21:00:11); records kept at 21:00:00 and 21:00:10 |
| Intervals | Each 10-s interval takes the label of the step whose actual `[start, end)` holds its midpoint (`ingest.py:273–282`). Then only the requested days are kept (`:408–409`) | 8,639 intervals per node, all day 4. One of them, **20 Oct 21:00:00–21:00:10, is labelled day 4** (seq 188, block 5%, `usable` true, `fa_set` true) |

- **Why that interval is day 4.** Day 4's last step (seq 188) actually ended at 21:00:07.06. Day 5's seq 0 started at
  21:00:07.06 (`steps.jsonl`). So the interval's midpoint, 21:00:05, falls in day 4's step.
- **What it holds.** About 7 s of day 4's last step and about 3 s of day 5's first step.
- **On Friday.** If day 6's seq 188 (mix 50%, 30 min) ends after 21:00:05, the interval 22 Oct 21:00:00–21:00:10
  enters as day 6 on each node. It would hold a few seconds of day 7's seq 0 (buffer 50%). That is at most one
  10-s interval per node, against about 8,640 per day 6. If seq 188 ends before 21:00:05, the interval is labelled
  day 7 and dropped.
- **Nothing else from day 7 enters.** No day-7 interval, no link row (`ingest.py:425–426`), no step measurement.
- **The kill test had the same case.** At its day-3/day-4 boundary, `results/killtest/work/intervals/d01.csv.gz`
  labels 4 Oct 21:00:00–21:00:10 as day 3, seq 188, usable. Its dedicated day-4 seq 0 started at 21:00:07.65. On
  the shared arm (n01), seq 0 started at 21:00:04.36, so that interval is day 4 and was dropped.
- **This is the frozen code's registered behaviour** (`ktlib/**` since the tag). Changing it would be a deviation
  (`CLAUDE_CONFIRM.md` §4).
- **Decided (author, 22 Oct, afternoon):** keep the code. At step 6 on Friday, report day 6's last-step (seq 188)
  actual end and each node's boundary interval (22 Oct 21:00:00–21:00:10: day, seq, `usable`). Say the same in the
  freeze note (DAY7.md).

## Friday's freeze steps (23 October)

Day 6 closes on 22 Oct 21:00 UTC. Days 7–10 stay sealed until `results/confirm/work/frozen/model.json` is committed
(`CLAUDE_CONFIRM.md` §3). The freeze commit needs the author's explicit go (§2). Run all of this from `killtest/` on
the laptop, from the usual network.

**Every `kt` call passes `--config config/confirm.yaml`.** Without it, `ktlib/config.py:16` loads
`DEFAULT_CONFIG`, which is the kill test's `config/killtest.yaml`.

1. **Precondition: part A.** If part A did not run on Thursday, do it first and report it (items A1–A5 below).
   Anything that looks wrong stops the freeze until the author has seen it.
2. **Empty work folder.** `bin/kt --config config/confirm.yaml status --work results/confirm/work` must show
   ingested days `[]`, no ingest, and frozen `no`. If any day is listed, stop.
3. **Sync day 6, after 21:00 UTC.** Before: `find results/killtest -newermt '2026-10-16 00:00' | wc -l` (expect 0).
   Then:

   ```bash
   ssh -F infra/ssh_config_confirm c0 'kt-sync --config /opt/sigphi/killtest/config/confirm.yaml --hosts /opt/sigphi/killtest/hosts.json --dest /opt/sigphi/results/confirm --day-end $(date -u -d "2026-10-22 21:00" +%s) --captures; echo rc=$?; test -e /opt/sigphi/results/killtest && echo "KILL-TEST FOLDER EXISTS ON c0: STOP" || echo "kill-test folder absent on c0: OK"'
   ```

   - rc 3 means a node's 20:00 hourly file has not closed yet. Wait a few minutes and run it again.
   - Then the rsync, dry run first:
     `rsync -a -n -i -e "ssh -F infra/ssh_config_confirm" c0:/opt/sigphi/results/confirm/ results/confirm/`.
     The laptop's `steps.jsonl` and `df-*.jsonl` must be byte prefixes of c0's.
   - Then the same command without `-n`. After it, the kill-test count again (expect 0).
   - Day-7 hourly files and day-7 step lines may arrive. They are copied, never read.
4. **Day 6 complete.** Count only: 24 hourly files per node from `d0x-20261021T210000` to `d0x-20261022T200000`
   (names only, by pattern). Count the day-6 records in `steps.jsonl`, filtering on `day == 6` only: expect all 189
   steps, seq 0–188. The sync must also have brought day 5 in full (24 files per node, 20 Oct 21:00 to 21 Oct 20:00).
5. **Freeze job, detached.** Single-threaded BLAS, a 10 GB cap (author's decision), a log file, run as `nohup setsid`:

   ```bash
   cat > <scratchpad>/freeze.sh <<'EOF'
   #!/bin/bash
   export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
   ulimit -v 10000000
   cd /home/kt/sigphi-experiment/killtest
   K="bin/kt --config config/confirm.yaml"; W=results/confirm/work
   echo "start $(date -u) head $(git rev-parse --short HEAD)"
   $K ingest --work $W --raw results/confirm/raw --runner results/confirm/runner --hosts results/confirm/hosts.json \
       --capacity-dir results/confirm --days 2 3 4 5 6 || exit 1
   echo "ingest done $(date -u)"; $K power --work $W || exit 2
   echo "power done $(date -u)";  $K choose --work $W || exit 3
   echo "choose done $(date -u)"; $K freeze --work $W || exit 4
   echo "freeze done $(date -u)"
   EOF
   chmod +x <scratchpad>/freeze.sh
   nohup setsid <scratchpad>/freeze.sh > <scratchpad>/freeze.log 2>&1 < /dev/null &
   ```

   - Check the threads and environment once after the start (`/proc/<pid>/environ`, `Threads`, `limits`).
   - Wait on the PID, never on a plain `pgrep -f` pattern.
   - Expected time: see the rehearsal (5) above.
6. **Checks after the freeze.** All of these are read from the freeze outputs:
   - `kt status`: ingested days [2, 3, 4, 5, 6]; one ingest logged; `power` and `choose` done; frozen yes.
   - `ingest.json`: all six nodes, days [2, 3, 4, 5, 6]. Each node's `x100` comes from the fallback.
     `capacity-dedicated.json` is still `d72529f1…`.
   - `stages/choose.json`: `choice` is `fixed`. Variants: peer for F2, F3, F7 and D7, primary elsewhere, no knee.
   - `stages/power.json`: `mode` is `reference`. Report the design pass probabilities, and flag any below
     `undecided_below` 0.90.
   - `frozen/model.json` `meta`:
     - `days_seen` [2, 3, 4, 5, 6], `breach` [], `forced` false;
     - `ingest_log`: the one ingest, days 2–6;
     - `git.commit` = HEAD and `git.dirty` false;
     - `config_sha256` = `config_hash(config/confirm.yaml)`;
     - `code_sha256` `0c426ce3…`, equal to today's harness run (3), unless the code changed since;
     - `x100` equal to `ingest.json`;
     - `knee_model_sha256` = SHA-256 of `frozen/knee_model.json`.
   - `frozen/model.sha256` = `sha256sum frozen/model.json`.
   - **To report**, quoted from the files:
     - the frozen k for every CUSUM (`kt freeze`'s printout);
     - each field's false-alarm ratio go line (`ref.ratio_go_line`);
     - every unit without a model, and any field with variant `null`;
     - the knee variants' s* (F3, F7).
   - Kill-test count still 0. No day ≥ 7 in any ingest.
   - **Day 7 at the boundary** (7 above). Report day 6's seq 188 actual end and day 7's seq 0 actual start, from
     the step records' times only. For each node, report the day, seq and `usable` of the interval with
     `t0` = 22 Oct 21:00:00, from `work/intervals/`. Report the largest `t1` among the day-6 intervals.
     Expect at most one interval per node after 21:00:00.
   - **Warnings** (6 above). List each warning type in `freeze.log` with its count. Count the F7/D7 intervals on
     days 4–6 with 0 sectors and at least 10 I/Os (expect 0). Anything outside the three known types is reported
     before the commit.
7. **Freeze commit (author's go first).** Show the file list and the report above, then wait for the go. Then:

   ```bash
   git add results/confirm/work/config.json results/confirm/work/ingest.json results/confirm/work/ingest_log.jsonl \
       results/confirm/work/stages results/confirm/work/frozen results/confirm/DAY7.md
   git commit -m "confirm A10: analysis frozen (end of day 6) ..."
   ```

   - This is the same set as the kill test's freeze commit `65c5f51`. `intervals/` and `links/` are ignored.
   - DAY7.md's freeze section states what the ingest read at the day-6/day-7 boundary: day 6's seq 188 actual end,
     and each node's 21:00:00–21:00:10 interval (day, seq, `usable`) from step 6 (author's decision, 22 Oct).
   - **Decided (author, 22 Oct):** the freeze commit holds only the frozen analysis and its note. The day-6 sync
     files (`steps.jsonl` as synced, the new captures) go in a separate commit after it. So day-7 step lines do
     not enter the record before the model.
   - Then `bash tools/backup.sh`, and say where the backup went. The report carries the freeze commit's hash.
8. **Stop.** Day 7 is ingested only after the commit, by a later stage. On Friday, the only contact with day 7 is
   in the ingest (7 above): the step lines are parsed for labels, and each node's 21:00 file is read to 21:00:10.
   Nobody reads, plots or summarises day 7.

## Part A, still to do today (from the usual network)

Read-only. No nodetool (`CLAUDE_CONFIRM.md` §3). Don't restart, re-arm or change anything. If something looks wrong,
stop and report first.

- **A1. w1.**
  - kt-runner active, `NRestarts=0`, main PID 191046, no STOP file; the capacity file still `d72529f1…`.
  - Every step since day-5 seq 89: on time, achieved against offered, errors, rc, loadgen CPU.
  - p99 for the 80–95% steps, with the spikes-95% steps listed separately.
- **A2. Repairs.** Day 5's repair (seq 121, 21 Oct 10:43) and day 6's (seq 105, 22 Oct 10:46): `repairs.jsonl`, rc on
  all six nodes.
- **A3. kt-health on c0.**
  - Collectors fresh (PIDs as in DAY5.md), Jolokia, disk; each node's CPU model.
  - Peak CPU busy per node, with any step above 0.90. Include day 5 seq 85–87 from the synced 06:00 file.
  - d01's `late` (921) and `chrony` (8) counters.
- **A4. Logs since 21 Oct 06:43.** Cassandra `system.log` (WARN/ERROR, drops, hints, timeouts, DOWN/UP, GCInspector,
  slow operations); the runner journal and the stress outputs.
- **A5. Sync day 5.**
  - kt-sync `--dest /opt/sigphi/results/confirm --day-end $(date -u -d "2026-10-21 21:00" +%s) --captures`, then both
    kill-test checks.
  - rsync dry run, then the rsync.
  - Commit, then `tools/backup.sh`.

## Part A, done 23 October (16:09–16:40 UTC, from the usual network)

Laptop IP 169.224.4.24, inside `ssh_allow_cidrs`. Read-only on the droplets apart from the sync. No nodetool. Nothing
restarted, re-armed or changed. Day 7 (22 Oct 21:00 – 23 Oct 21:00) is sealed. For day 7 only the runner logs on w1
(`steps.jsonl`, `repairs.jsonl`, the stress outputs) and kt-health's live status were used. No day-7 collector data
and no day-7 Cassandra log were read. "Since the last check" means day-5 seq 90 to day-7 seq 156 (ended 23 Oct
16:09:04). Scripts are in the laptop scratchpad.

| Check | Result | Source |
| --- | --- | --- |
| A1 kt-runner on w1 | active since 19 Oct 07:36:09, main PID 191046, `NRestarts=0`, `Result=success`, no STOP file | `systemctl show kt-runner`; `ls runner/dedicated/` |
| A1 capacity file | `d72529f1…`, unchanged | `sha256sum` on w1 |
| A1 steps since the last check | 445 (day 5 seq 90–188, day 6 seq 0–188, day 7 seq 0–156), contiguous and in the plan's order; segment, level, duration and offset as planned. The hotspot steps log level 20% against the plan's 60% because `kt-runner plan` without `--capacity` takes the default `hotspot_pct`; this is the same on every day since day 2 | `steps.jsonl`; `kt-runner plan --arm dedicated --day 5/6/7` |
| A1 timing | start lag: day 5 0.05–7.23 s, day 6 0.07–7.01 s, day 7 3.29–**14.36 s** (seq 36, after seq 35 ran 14.36 s past its end; the earlier maximum was 7.23 s). There is no numeric on-time rule | `start`, `end`, `planned_*` |
| A1 achieved against offered | all ≥ 0.98: lowest day 5 0.9978 (seq 98), day 6 0.9966 (seq 84), day 7 0.9974 (seq 146). Offered = level × 4,572.30 on all. No new guard step (10 under the guard, `health.jsonl` unchanged) | `achieved_ratio`, `offered_rate`; kt-health |
| A1 errors, rc, dry run | 0, 0, false on all 445. Every finished stress output says "Total errors: 0" (the one without a total was day 7 seq 160, then running) | `steps.jsonl`; `stress/` on w1 |
| A1 loadgen CPU | at most 0.445 (day 5 seq 131) | `loadgen_cpu` |
| A1 p99, 80–95% (not spikes) | day 5: 80% 39.2–58.8 ms (10), 90% 49.0–68.4 (9), 95% 53.6–83.1 (8). Day 6: 80% 37.1–57.4 (13), 81% 55.7–96.4 (4), 84% 51.4–77.7 (4), 85% 57.6–63.2 (2), 90% 48.1–71.0 (12), 95% 52.4–72.2 (11). Day 7: 80% 42.6–56.8 (10), 81% 54.5–64.8 (4), 84% 52.2–63.5 (4), 85% 56.0–61.1 (2), 90% 49.1–65.4 (10), 95% 55.0–**206.4** (9; seq 37) | `p99_ms` |
| A1 spikes 95% | day 5: none since seq 89. Day 6 seq 13/15/17: 44.2, 49.6, 45.8 ms. Day 7 seq 97/99/101: 64.5, 80.2, 96.3 ms | `p99_ms`, `seg` |
| A1 steps with p99 ≥ 100 ms | day 6 seq 157 (block 60%): **3,265.3 ms**; day 7 seq 37 (block 95%): **206.4 ms**. See "w1 pauses" below | `p99_ms` |
| A2 repairs | day 5 seq 121 (21 Oct 10:43:03–11:43:04), day 6 seq 105 (22 Oct 10:46:03–11:46:03), day 7 seq 84 (23 Oct 07:29:03–08:29:04): rc 0 and "Repair completed successfully" on all six nodes each day; 22–48 s per node | `repairs.jsonl` |
| A3 kt-health on c0 (16:11) | all healthy, rc 0; age ≤ 1 s, `jmx` True and disk 61% (root) on all six; free 14.6–19.8 GB; largest SSTable 2.59–2.71 GB; 1,106 steps logged; `attention` empty | `kt-health`, `--json` |
| A3 collectors | PIDs unchanged (d01 5231, d02 5263, d03 5313, d04 5315, d05 5315, d06 5313). Every error counter equals the 21 Oct 06:42 copy except the standing `jmx:hints_ok` (+20,695 on each). d01 `late` 921, `chrony` 8 | `kt-health --json` |
| A3 CPU models | d01 8168; d02, d05 8280; d03, d04, d06 8358. All booted 16 Oct 11:43. Unchanged | `/proc/cpuinfo`, `uptime -s` |
| A3 collector records, 21 Oct 05:00 – 22 Oct 21:00 | 144,000 per node, no gap over 1.5 s, largest `dt` 0.88 s (d01) | raw `s`, `dt` (synced files) |
| A3 peak CPU busy (step windows from start + 60 s), day-5 seq 85 – day-6 seq 188 | d01 0.598 (d6 seq 70, block 95%); d02 0.689 (d5 seq 117, block 95%); d03 0.799 (d6 seq 71, block 90%); d04 0.774 (d6 seq 49, block 90%); d05 0.748 (d5 seq 158, block 95%); d06 0.751 (d6 seq 70). **None above 0.90.** Day 5 seq 85/86/87 (uncovered on 21 Oct): at most 0.132 / 0.722 / 0.658. Every step fully covered | raw `cpu` |
| A4 Cassandra `system.log`, 21 Oct 06:43 – 22 Oct 21:00 | all INFO (7,561–8,391 lines per node); WARN/ERROR 0; exceptions 0; dropped, hints, timeouts, DOWN/UP 0; no restart. "Some operations were slow": d01 3 (21 Oct 09:30, 16:02; 22 Oct 14:12), d03 1 (22 Oct 16:12), 0 elsewhere. **New:** d02 3 GCInspector lines, G1 young GC 278 and 287 ms (22 Oct 00:06:02–03) and 225 ms (20:06:02); no node had any before | copies of the 21 and 22 Oct `system.log` zips |
| A4 runner journal and w1 kernel | `journalctl -u kt-runner` since 21 Oct 06:43: no entries. w1 kernel: the clocksource line below, and three "workqueue … hogged CPU" notices (22 Oct 16:50, 21:04; 23 Oct 07:13) | `journalctl` on w1 |

### w1 pauses (load generator)

- **Day 6 seq 157 (22 Oct 16:10:04–16:18:04, block 60%).**
  - p99 3,265.3 ms; worst 1-s interval 6,937.4 ms. The previous worst on days 4–6 was 972.0 ms (day 4 seq 34).
  - `d6-s157.out`: 11 op/s at t = 125 s, then 1,845–10,265 op/s while the backlog cleared; achieved ratio 1.0085.
  - w1 kernel at 16:12:10: "Marking clocksource 'tsc' as unstable because the skew is too large … skewed -124944995 ns
    (-124 ms) over watchdog 'kvm-clock' interval of 604920621 ns". w1 has used kvm-clock since. `chronyc tracking` on
    w1 at about 16:25 on 23 Oct: 4 µs fast, last offset -16 µs.
  - All six nodes, 16:12:11–16:12:17: eth1 receive fell from 2,500–4,000 to 3–53 packets/s at once (what remains
    fits gossip). At 16:12:18–20: a burst, CPU busy 0.85–1.00 and run queue 28–49 on all six. No collector gap.
  - So the client stopped sending for about 6 s. The Cassandra nodes did not stall. The most likely cause is that the
    host paused or descheduled the w1 VM. No guard fired.
- **Day 7 (runner logs only).** Seq 35 (block 10%): one 2,862.6 ms interval at t = 21 s (about 00:57:25), and the step
  ran 14.36 s past its end. Seq 37 (block 95%): one 1,457.5 ms interval at t = 66 s (about 01:14:10), p99 206.4 ms.
  Whether these have the same cause is not known from runner data.
- **Decided (author, 23 Oct):** freeze as registered, with no exclusion. The pause and day 7's runner-log stalls are
  recorded in DAY7.md. The freeze report states how the 16:12:10–16:12:20 intervals were labelled and whether a
  day-6 threshold or CUSUM maximum falls in that window, for the record only.

### Sync (A5 and Friday's step 3 together)

- **One sync.** `--day-end` only checks that the hour before the boundary has closed on every node. kt-sync then copies
  every closed hourly file and the whole `steps.jsonl` (`bin/kt-sync:42–64`). So a separate day-5 sync would have
  copied exactly what the day-6 sync copies. As this note allowed, one sync with `--day-end` 22 Oct 21:00 brought day 5
  and day 6.
- **kt-sync on c0** (16:16): `kt-sync --config /opt/sigphi/killtest/config/confirm.yaml --hosts
  /opt/sigphi/killtest/hosts.json --dest /opt/sigphi/results/confirm --day-end $(date -u -d "2026-10-22 21:00" +%s)
  --captures`: rc 0, 1,038 raw files, 1 step log, raw 1.6 GB. `/opt/sigphi/results/killtest` absent on c0.
- **rsync to the laptop.** Dry run: 366 new files, 58 hourly files per node (21 Oct 06:00 to 23 Oct 15:00) and six
  `compaction_history-d0x-20261023T161626.csv`. It also showed grown `steps.jsonl`, `repairs.jsonl` and `df-*.jsonl`;
  the laptop copies of all eight are byte prefixes of c0's (SHA-256 of c0's first n bytes). Then the rsync: rc 0.
  Kill-test count (`find results/killtest -newermt '2026-10-16 00:00' | wc -l`) 0 before and after.
- **Days 5 and 6 complete:** 24 hourly files per node each (20 Oct 21:00 – 21 Oct 20:00; 21 Oct 21:00 – 22 Oct 20:00);
  189 steps each in `steps.jsonl`, seq 0–188.
- **Day-7 files on the laptop** (hourly files from 22 Oct 21:00, step lines from day 7 seq 0) are copied only.
- **Not in this commit (author, 23 Oct).** The synced `steps.jsonl`, `repairs.jsonl`, `df-*.jsonl` and the new captures
  hold day-7 lines and rows. They go in the commit after the freeze. Their SHA-256 are recorded in the freeze note.

### Interpreter

`bin/kt` run directly uses the system python3, which has no numpy (`kt status`: `ModuleNotFoundError: No module named
'numpy'`). The freeze runs `.venv/bin/python bin/kt`, as the 22 Oct harness and rehearsal did; details in DAY7.md.
