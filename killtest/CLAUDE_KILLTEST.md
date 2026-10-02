# Claude Code rules for the SIG-φ kill test

Read these together with the repository's `CLAUDE.md`. They take precedence for anything under `killtest/` and for
the kill-test droplets. Kill-test commands run from `killtest/`; on the laptop, run the analysis with the venv's
Python, `.venv/bin/python bin/kt …` (an activated venv does not carry over between commands). Claude Code stops a background
command after 30 minutes unless it is given a longer timeout (up to 2 hours), and the real analysis runs 1,000
replicates on full days: give long laptop stages (ingest, verdict, confirm, faults, report) an explicit timeout. The droplets are
reached as root with `ssh -F infra/ssh_config <host>` (the file is written by Terraform); on them, the kill-test
commands are on the PATH, and `--hosts` is always `/opt/sigphi/killtest/hosts.json`.

The test's value rests on three things: data that were never peeked at, code frozen before the test day is opened,
and cloud spending the user approved. Every rule protects one of them.

1. **Money.**
   - Never run `terraform apply`, `terraform destroy`, `doctl compute droplet create|delete|resize` or anything else
     that creates, resizes or removes droplets without the user's explicit go-ahead in this conversation.
   - The repository's `.claude/settings.json` denies these commands, and `ansible-playbook`, to Claude. Do not look
     for another way to run them (a script, `bash -c`, a full path). Prepare the exact command and let the user run
     it: with a leading `!` in Claude Code for short commands, or in a second terminal with `| tee <log>` for long
     ones (the day-1 playbook takes about 40 min; in Docker the user opens one with
     `docker exec -it sigphi-kt bash -l`). Then read the output or the log.
   - Apply only a saved plan: `terraform -chdir=infra/terraform-killtest plan -var-file=killtest.tfvars -out=kt.plan`
     (Claude may run plans), shown to the user, then the user runs `terraform -chdir=infra/terraform-killtest apply
     kt.plan`. Teardown the same way with `plan -destroy … -out=kt-destroy.plan`.
   - Before asking, state the count, the sizes and the hourly cost. The full set is 9 droplets at about $0.478 an
     hour, about $11.50 a day.
   - Never ask the user to paste the DigitalOcean token into the conversation; it lives in the `TF_VAR_do_token`
     environment variable of the shell that started Claude Code. Never print it. A saved plan file (`kt.plan`,
     `kt-destroy.plan`) holds it in plain text: never show, copy or commit one, and delete it after the apply.
   - Remind the user to tear down after the day-6 verdict.
2. **Sealed days.**
   - Before `bin/kt freeze` has written `work/frozen/model.json` and the user has committed it:
     - never run `bin/kt ingest` with a day of 4 or later;
     - never open, `zcat`, `grep`, plot or summarise raw collector files or stress output from those days, and
       never compute a field, residual or rate from them.
   - Copying (`kt-sync`, `rsync`) is allowed. Reading is not.
   - The operational summaries of rule 4 (`kt-health`, `kt-runner status`: step progress, guard warnings, disk
     headroom) are allowed during sealed days, because they carry no field values.
   - The same holds for day 5 before the day-4 verdict is written, if day 5 is a confirmation day. `kt ingest`
     enforces this.
3. **Frozen rules.**
   - After the tag `killtest-prereg`, do not edit `config/killtest.yaml`, `ktlib/**`, `bin/*`, `node/*`,
     `infra/ansible/vars/killtest.yml` (it holds A6) or the rules in `PREREG.md`.
   - If a change is unavoidable (a crash, a parsing bug), stop and explain it to the user. With their agreement, fix
     it, add a dated entry under "Deviations" in `PREREG.md` saying which data were already open, commit, and pass
     the same text to `--deviation`.
   - Never tune a threshold, an alternative or a load bin after seeing test data.
4. **Hands off the healthy run (days 2–5).**
   - Do not restart Cassandra, the collectors or the runners. After the populate, the playbook is re-run only with
     `--tags kt` (day 1) or `--tags check` (read-only, any day); its Cassandra plays restart Cassandra.
   - Do not run `nodetool repair`, `nodetool compact`, `cassandra-stress` or faults by hand.
   - Do not change kernel or JVM settings.
   - Read-only checks (`kt-health`, `kt-runner status`, `nodetool status`, `df`) are fine.
5. **Faults.**
   - Inject only through `bin/kt-faults` (day 6) or `bin/kt-probe faults` (day 1).
   - After any interruption, run `kt-faults revert-all --hosts …` and confirm `kt-fault.sh status` is clean on every
     node before anything else.
6. **Guards fire → report, do not fix.** When the disk stop rule, the load-generator CPU guard, achieved/offered
   < 0.98, a silent collector or a Cassandra restart shows up:
   - report what fired, on which host, since when, with numbers;
   - propose what the plan's Risks table says;
   - wait for the user.
7. **Reporting.**
   - Quote the verdict tables from `work/stages/*.json` or `KILLTEST_REPORT.md`; do not paraphrase numbers from
     memory.
   - Say "go", "conditional", "kill" or "undecided" exactly as the stage wrote it.
   - A synthetic dry-run report is never a result.
8. **What to commit.**
   - Commit `work/frozen/model.json`, `work/stages/*.json`, `work/ingest.json`, `KILLTEST_REPORT.md` and `figs/`.
   - Do not commit raw data (`raw/`, `intervals/`, `links/`); archive them separately.
   - The repository has no remote unless the user adds one (in Docker it lives only in the volume
     `sigphi-kt-home`). Run `bash tools/backup.sh` after the day-0 tag, after the day-1 apply, after the freeze
     commit, after the report, and before the teardown, and say where the backup went.
