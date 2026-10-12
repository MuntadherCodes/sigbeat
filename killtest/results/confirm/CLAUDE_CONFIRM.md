# Claude Code rules for the SIG-φ confirmatory test (amendment A10): PROPOSED

**Proposed 12 October 2026; not in force.** It takes effect when the user moves it to `killtest/CLAUDE_CONFIRM.md`
and the repository's `CLAUDE.md` points to it.

Read with the repository's `CLAUDE.md` and `killtest/CLAUDE_KILLTEST.md`. For the confirmatory test these rules take
precedence. `CLAUDE_KILLTEST.md` still governs the kill test's record. The test's value rests on the same three
things as the kill test's: data never peeked at, code frozen before the test days are opened, and spending the user
approved.

## 1. What is frozen, and when

| From | Frozen | Change only as |
| --- | --- | --- |
| Always | The kill test's record: `results/killtest/**`, `config/killtest.yaml`, `PREREG.md`'s rules, the kill test's frozen model and stage files | Never changed. Kill-test re-runs go to copies |
| `4e64338` (A10 committed) | `AMENDMENT_A10.md` | A dated entry in a "Deviations" section at its end, with the user's agreement, committed |
| Until the tag `confirm-prereg` | Nothing new is frozen, but frozen code (`ktlib/`, `bin/`, `node/`) changes only behind a setting whose default is the kill test's behaviour. Every work package ends with the reproduction check (R0–R4, `results/confirm/IMPLEMENT_A10.md` §2) passing and logged | — |
| Tag `confirm-prereg` | `config/confirm.yaml`, `ktlib/**`, `bin/*`, `node/*`, `infra/ansible/vars/confirm.yml`, `infra/terraform-confirm/`, `results/confirm/CODE_MANIFEST.sha256` | Deviation (section 4) |
| Day-6 freeze (model committed) | `results/confirm/work/frozen/model.json` | Deviation |

## 2. What needs the user's explicit go in this conversation

- **Anything that creates, resizes or removes droplets, or otherwise costs money:**
  - `terraform apply` (always a saved plan, applied by the user) and `terraform destroy`;
  - `doctl` create, delete or resize;
  - the c-4 resize of w1. A10 pre-agrees it, but applying it still costs money.
- **Before asking:** state the count, the sizes and the hourly cost: 8 droplets, $0.509/h, about $12.20 a day;
  with c-4 about $0.563/h.
- **Plans:** Claude may run `terraform plan`. A saved plan file holds the token: never show, copy or commit it;
  delete it after the apply.
- **Never ask for the token.** It lives in `TF_VAR_do_token`.
- **Commands Claude never runs:** `ansible-playbook`, and any command denied in `.claude/settings.json`. Claude
  prepares the command; the user runs it.
- **Tags:** `killtest-final`, `confirm-prereg`, and any tag or commit that freezes something.
- **Activating this file.**
- Remind the user to tear down after the fault day.

## 3. Sealed days and hands off

- **Sealed days.** Days 7–10 are sealed until `results/confirm/work/frozen/model.json` is committed. Before that:
  no ingest, no reading, no plotting, no summary of their raw files, and no field, residual or rate computed from
  them. Copying is allowed, and `kt ingest` enforces the rule.
- **Operational summaries are allowed:** `kt-health`, `kt-runner status` and disk headroom.
- **Days 2–10:**
  - no restart of Cassandra, the collectors or the runners;
  - no `nodetool repair`, `compact` or `cassandra-stress` by hand;
  - no kernel or JVM changes.
- **nodetool from day 4 through the fault run:** only the schedule's own repair step, and anything the user asks
  for and the day notes log (A10 9.6).
- **Faults:** only through `kt-faults` (fault day) or `kt-probe` (day 1). After any interruption: `revert-all`, and
  a clean `kt-fault.sh status` on every node.
- **When a guard fires** (disk stop, load-generator CPU, achieved/offered < 0.98, a silent collector, a gate crash,
  a Cassandra restart): report what fired, where, since when and the numbers; propose the Risks-table response;
  wait.

## 4. Deviations

- **Before the tag:**
  - A10's text changes only by a dated deviation.
  - Code is not a deviation: it is A10's implementation, under rule 1's default-and-reproduce condition.
- **After the tag, if a change is unavoidable** (a crash, a parsing bug):
  1. stop and explain;
  2. with the user's agreement, fix it;
  3. add a dated entry under "Deviations" in `AMENDMENT_A10.md`, saying which data were already open;
  4. commit, and pass the same text to `--deviation`.
- **Never** tune a threshold, a line, a load bin or a day count after seeing test data.

## 5. Analysis, reporting and records

- **Laptop jobs:** single-threaded BLAS, detached (`nohup setsid`, a log file), a per-process memory cap, each unit
  written when done, and a bounded memo cache. Check the threads and environment once after starting.
- **Exploratory work:** goes in `results/confirm/LOG.md`, with the plan and the user's verbatim expectation
  committed before any run.
- **Reporting:**
  - quote the stage files; never quote numbers from memory;
  - use the stage's own word: go, conditional, kill, undecided, not evaluable;
  - a resource is "confirmed" or "not confirmed";
  - a synthetic dry run is never a result.
- **What to commit:** the frozen model, the stage files, the ingest record, the report, the figures and
  `results/confirm/LOG.md`. Never commit raw data.
- **Backups:** run `tools/backup.sh` after the tag, after the day-1 apply, after the freeze, after the report and
  before the teardown, and say where the backup went.
