# SIG-φ kill test — package and runbook

This folder implements the "SIG-φ Kill-Test Plan" (`docs/SIG-phi_Kill_Test_Plan.md`). It runs 9 DigitalOcean
droplets for about 126 hours (about $60), in two arms of three Cassandra nodes: shared-CPU n01–n03 and dedicated-CPU
d01–d03.

- A 96-hour healthy run, days 2–5, follows a pre-registered schedule.
- 18 short faults per arm run on day 6.
- The verdict per field (go, conditional, kill) comes before teardown.

Nothing here needs the SIG-φ detector build: nodes log raw counters, and curves and CUSUMs are replayed offline.

```
killtest/
  config/killtest.yaml     every pre-registered number and the §11 switches (frozen with the code)
  PREREG.md                the rules the code implements, day-0 amendments (§11), deviations log
  CLAUDE_KILLTEST.md       rules for Claude Code during the test (read with the repo's CLAUDE.md)
  docs/                    the plan, and the fixes made after the local review (REVIEW_FIXES_v2.md)
  ktlib/                   shared library: day plan, stress commands, episodes, analysis/
  bin/kt                   analysis stages (ingest, power, choose, freeze, verdict, confirm, faults, report, dryrun)
  bin/kt-runner            the load schedule (w1, w2)              bin/kt-calibrate   day-1 capacity (w1, w2)
  bin/kt-faults            day-6 fault episodes (c0)               bin/kt-probe       day-1 checks (c0)
  bin/kt-sync              copy raw data and logs to c0/laptop     bin/kt-health      one-screen status (c0)
  node/                    kt_collector.py (+ .service), kt-fault.sh, kt-lib.sh, kt-fio-baseline.sh
  infra/terraform-killtest standalone Terraform: 9 droplets, own VPC, firewall and project; writes the inventory,
                           config/hosts.json and infra/ssh_config
  infra/ansible            killtest.yml + check-vars.yml + kt_* roles, on top of the campaign's roles
  tools/                   install-tools.sh, check-env.sh, make-repo.sh, do-check.sh, backup.sh; docker/Dockerfile
  .claude/commands/        /kt-preflight /kt-day1 /kt-status /kt-freeze /kt-verdict /kt-faults /kt-teardown
  tests/                   pytest: maths against the plan's numbers, tools in dry-run, synthetic end-to-end
  examples/                a synthetic dry-run report (what the real KILLTEST_REPORT.md looks like)
  results/killtest/        created by the test: raw data (git-ignored), work/ (stages, frozen model), report
```

**Where things run.** The "laptop" is Ubuntu 24.04 on your PC: either the `sigphi-kt` Docker container
(`tools/docker/Dockerfile`, set up by the bundle's `1_SETUP_DOCKER.md`) or WSL 2 (`1_SETUP_WSL.md`). The repository is
on the Linux file system (`~/sigphi-experiment`; never `/mnt/c` or `/mnt/d`, nor the container's `/in` or `/out`
folders, which are Windows folders). Every laptop command below runs from `killtest/`, and
`bin/kt` on the laptop means `.venv/bin/python bin/kt`. The droplets are reached with the ssh configuration Terraform
writes: `ssh -F infra/ssh_config c0`, and `rsync -a -e "ssh -F infra/ssh_config" …`. Everything runs as root, as in
the campaign.

**What Claude may not run.** The repository's `.claude/settings.json` denies Claude `terraform apply`,
`terraform destroy`, `ansible-playbook` and `doctl compute droplet…`. Claude prepares the exact command; you run it,
either in Claude Code with a leading `!` (short commands) or in a second terminal (the 40-minute playbook): another
Ubuntu window in WSL, or `docker exec -it sigphi-kt bash -l` in PowerShell. Claude reads the output or the log.

**Backups.** The repository has no remote unless you add one, and in Docker it lives in the volume `sigphi-kt-home`.
`bash tools/backup.sh` writes a git bundle of the repository and a copy of the Terraform state outside the machine
(the container's `/out` folder, or `$KT_BACKUP_DIR` in WSL). Run it after the day-0 tag, the day-1 apply, the freeze,
the report, and before the teardown. Never delete the Docker volume before the teardown.

## Day 0 — laptop (build, dry-run, pre-register; no cost)

```bash
cd ~/sigphi-experiment/killtest
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest tests -q              # 47 tests, ~7 min (the end-to-end test is most of it)
.venv/bin/python bin/kt plancheck                # every day 24 h, the planned minutes per segment
.venv/bin/python bin/kt dryrun --out ~/kt-dry --scale 0.5 --reps 200        # synthetic end to end, ~10-20 min
.venv/bin/python bin/kt dryrun --out ~/kt-dry-kill --scale 0.5 --reps 200 --bias F3:n02:4:0.4 --bias F3:n02:5:0.4
```

The venv's Python is named explicitly because Claude Code does not keep an activated venv between commands.

The dry runs use half-length days (`--scale 0.5`), as in `examples/`. The default `--scale 0.25` is faster but
leaves the day-3 choice so little data that a few stable fields come out conditional (PREREG.md §11, C1).

Then:

1. **Decide `PREREG.md` §11**: amendments A2–A7 and choices C1–C2. Each is one setting; the table at the top of §11
   gives the setting, the default and the revert value.
2. **Infrastructure** (no droplets yet).
   - `infra/terraform-killtest/` is the kill test's own Terraform: separate VPC (10.130.0.0/20), firewall and
     project; it never touches the campaign's state or inventory. Copy `killtest.tfvars.example` to
     `killtest.tfvars` (your DigitalOcean SSH key name, your public IP), export `TF_VAR_do_token`, then
     `terraform -chdir=infra/terraform-killtest init`, `validate` and `plan -var-file=killtest.tfvars`.
   - Every spot that depends on the campaign repository was checked on day 0 and names the campaign file and line it
     was checked against (`grep -rni 'checked against the campaign' .`): the Cassandra home, unit and tool paths (in
     `config/killtest.yaml` and `infra/ansible/vars/killtest.yml`, kept in step), the SIGPHI block markers, and the
     path of the campaign's `group_vars`. Check them again if the campaign's roles change. The Jolokia hash (C2) is
     pinned.
   - Offline Ansible checks (you run these; `ansible-playbook` is denied to Claude), from `infra/ansible/`:
     `ansible-playbook killtest.yml --syntax-check`, then `ansible-playbook -i inventory.sample.ini check-vars.yml`.
     The second loads the campaign's `group_vars/all.yml` and `vars/killtest.yml` exactly as the real run does, and
     shows that the kill-test values win. It connects to nothing.
3. **Check the account.** `bash tools/do-check.sh` (read-only, uses `TF_VAR_do_token`): the account is active,
   there is room for 9 droplets, no campaign droplets are running, and the kill-test VPC range overlaps no existing
   VPC (DigitalOcean refuses an overlap only at apply time). Also: a billing alert at $80, and the SSH key on the
   laptop is the one registered at DigitalOcean.
4. **Commit and tag** (from the repository root): `git add -A && git commit -m "kill test: day-0 package and
   pre-registration" && git tag killtest-prereg`. Then `bash killtest/tools/backup.sh`.

## Day 1 — provision and calibrate (both arms in parallel)

```bash
# laptop, killtest/  (Claude may run the plan; you run the apply)
terraform -chdir=infra/terraform-killtest plan -var-file=killtest.tfvars -out=kt.plan
terraform -chdir=infra/terraform-killtest apply kt.plan          # you; ~3 min, 9 droplets, ~$0.478/h from now
rm infra/terraform-killtest/kt.plan                              # a saved plan holds the token in plain text
bash tools/backup.sh                                             # the Terraform state, off the machine
# laptop, second terminal (you; ~40 min):
cd ~/sigphi-experiment/killtest/infra/ansible && ansible-playbook killtest.yml 2>&1 | tee ~/kt-ansible-day1.log
```

The campaign's cassandra role installs and configures Cassandra but does not start it; the playbook starts the
nodes itself, one at a time, seed first (n01, d01), each UN before the next. It ends with read-only checks on every
host: chrony has a selected source, each arm is its own cluster
of 3 × UN named kt-shared or kt-dedicated (never 6 nodes), Jolokia answers, nothing listens on 9114 (no SIG-φ agent),
`commitlog_total_space` is 1024MiB, and every collector answers. Re-run them any time with `--tags check`.

**After the populate, never re-run the Cassandra plays:** they restart Cassandra. Their guard refuses once the stress
keyspace exists. Later runs use `--tags kt` (day 1 only) or `--tags check` (read-only, any day).

Then on the hosts shown (`ssh -F infra/ssh_config c0`, `… w1`, `… w2`). The playbook puts the commands on each
host's PATH (`kt-probe`, `kt-health`, `kt-sync`, `kt-faults` and `kt` on c0; `kt-runner` and `kt-calibrate` on w1 and
w2; `kt-fault.sh` on the nodes). In the commands below, `H` stands for the full path `/opt/sigphi/killtest/hosts.json`.

- **c0:**
  ```bash
  kt-probe static --hosts /opt/sigphi/killtest/hosts.json --arm shared      # and --arm dedicated
  ```
  Collectors, schedstat, Jolokia, disk budget.
- **w1 and w2:**
  ```bash
  kt-runner populate --arm shared --hosts /opt/sigphi/killtest/hosts.json    # w2: --arm dedicated
  ```
  This takes about 30 min. Then wait until pending compactions are 0: `kt-health` shows it, or `nodetool compactionstats`.
- **c0:**
  ```bash
  kt-probe static --hosts H --arm shared      # again: the replication-factor check needs the populated keyspace
  kt-probe fio --hosts H --arm shared         # IOPS and dm-delay QD1 latency; sets KT_DISK_IOPS
  ```
  `kt-probe fio` also checks that the disk co-tenant's file shares dm-0's physical disk (amendment A6).
- **w1 and w2:**
  ```bash
  kt-calibrate --arm shared --hosts /opt/sigphi/killtest/hosts.json          # ~1.5 h
  ```
  This writes `/var/lib/sigphi-kt/capacity-shared.json`.
- **c0:**
  ```bash
  kt-sync && kt-probe faults --hosts H --arm shared                  # 2-min probes, ~20 min
  kt-probe static --hosts H --arm shared --capacity /opt/sigphi/results/killtest/capacity-shared.json
  ```
- **w1 and w2, the same start on both:** a whole hour, at least 2 h after the populate.
  ```bash
  systemd-run --unit=kt-runner -p Restart=on-failure /opt/sigphi/killtest/bin/kt-runner run --arm shared \
       --hosts /opt/sigphi/killtest/hosts.json --capacity /var/lib/sigphi-kt/capacity-shared.json \
       --start 2026-10-08T00:00:00Z --days 2 3 4 5
  ```

Every day-1 check in the plan must pass before the start. A failing check is fixed, not waived.

Finally, on the laptop, copy `config/hosts.json` (written by Terraform, git-ignored, deleted at teardown) to
`results/killtest/hosts.json` and commit it with `results/killtest/DAY1.md`: it is the only map from node names to
addresses, and any later re-analysis needs it.

## Days 2–5 — healthy run (hands off)

`kt-health` on c0 (or `/kt-status`) shows collector freshness, disk headroom against the stop rule, and the runner's
last step and guard warnings. **Do not restart Cassandra** during days 2–5, and do not re-run the playbook except
with `--tags check`. A restarted runner rejoins the current step by itself and does not repeat a repair it has
already started.

| When (after day N ends) | Where | Command |
| --- | --- | --- |
| end of day 2 | c0 → laptop | `kt-sync` on c0, `rsync -a -e "ssh -F infra/ssh_config" c0:/opt/sigphi/results/killtest/ results/killtest/`, then `bin/kt ingest --days 2 ...` and `bin/kt power --work W` → number of test days |
| end of day 3 | laptop | `kt-sync` + rsync, `bin/kt ingest --days 2 3`, `bin/kt choose`, `bin/kt freeze`, then **commit `frozen/model.json`** (early day 4; day 4 is never opened before this) |
| end of day 4 | laptop | `bin/kt ingest --days 2 3 4`, `bin/kt verdict --days 4` (or `--days 4 5` after day 5 if the sample-size rule said two test days) |
| end of day 5 | laptop | `bin/kt ingest --days 2 3 4 5`, `bin/kt confirm --days 4 5` (conditional fields, after a one-day verdict; `kt ingest` keeps day 5 sealed until the day-4 verdict exists) |

`W` is the analysis work directory, `results/killtest/work`. The common ingest arguments are
`--raw results/killtest/raw --runner results/killtest/runner --hosts config/hosts.json --capacity-dir results/killtest`.

If `kt power` asks for extra healthy days, extend the run: `kt-runner run --start <day-6 start> --days 6 7` on
w1/w2, and move the faults to day 8 (`kt-faults run --day 8`, then `kt faults --day 8`). It costs about $11.50 a day.
With two test days (4–5), conditional fields need an added healthy day to be confirmed; otherwise they are reported
as conditional.

`kt ingest` refuses a test day until `frozen/model.json` is committed, and logs every call in
`work/ingest_log.jsonl`. The freeze audits that log.

## Day 6 — faults, verdict, teardown

```bash
# laptop -> c0: the frozen model and x100 values, for the gate
rsync -a -e "ssh -F infra/ssh_config" results/killtest/work/frozen results/killtest/work/ingest.json c0:/opt/sigphi/results/killtest/work/
# c0 (about 5 h). It starts by reverting any leftover fault; Ctrl-C or any error reverts every fault on every node,
# and every fault also ends by itself on the node after 15 min.
nohup /opt/sigphi/killtest/venv/bin/python /opt/sigphi/killtest/bin/kt-faults run --hosts /opt/sigphi/killtest/hosts.json \
      --work /opt/sigphi/results/killtest/work > kt-faults.out 2>&1 &
# laptop, afterwards
# kt-sync on c0, rsync to results/killtest/, then:
bin/kt ingest --days 2 3 4 5 6 ...; bin/kt faults --work W --faults-log results/killtest/faults/faults.jsonl
bin/kt report --work W --out results/killtest/KILLTEST_REPORT.md
```

Read the verdict first. The report's headline is `stages/final.json`: the healthy-day verdict after confirmation,
combined with the real-fault checks. Then **tear down** (`/kt-teardown`): Claude runs
`terraform -chdir=infra/terraform-killtest plan -destroy -var-file=killtest.tfvars -out=kt-destroy.plan`, you run
`terraform -chdir=infra/terraform-killtest apply kt-destroy.plan`, and Claude checks that the DigitalOcean project
is empty. Left running, the set costs about $321 a month.

## What each stage writes

- `work/intervals/<node>.csv.gz` and `work/links/<node>.csv.gz`: 10-second tables.
- `work/ingest.json`: days and x100 per node.
- `work/stages/{power,choose,verdict,confirm,faults,final}.json`: every number behind the report. Earlier runs of a
  stage are kept in `work/stages/history/`.
- `work/ingest_log.jsonl`: every ingest, audited by the freeze.
- `work/frozen/model.json`: definitions, curves, CUSUM parameters, thresholds and hashes.
- `KILLTEST_REPORT.md` with `figs/`: the decision tables, real faults, and figures 1–6 of the plan.

## Troubleshooting

- **Docker: `error during connect`, or the container is gone after a restart:** start Docker Desktop; the container
  restarts by itself (`docker start sigphi-kt` otherwise). After a `docker rm`, create it again with the run command
  of `1_SETUP_DOCKER.md`: the volume `sigphi-kt-home` still holds everything.

- **`ssh` says the host key changed**: DigitalOcean reuses addresses. The kill test keeps its own known-hosts file,
  `~/.ssh/known_hosts_sigphi_killtest`; remove the line for that address with
  `ssh-keygen -f ~/.ssh/known_hosts_sigphi_killtest -R <address>`.
- **Ansible ignores `ansible.cfg`** ("world writable directory"): the repository is on `/mnt/c` or `/mnt/d`. Move it
  to the Linux file system (`~/sigphi-experiment`).
- **A script fails with `$'\r': command not found`**: a file has Windows line endings (an editor on the Windows
  side, or a copy through `/mnt/c`). `bash tools/check-env.sh`, run from inside the repository, lists such files
  (tracked or not). Fix each with `sed -i 's/\r$//' <file>`, then run `check-env.sh` again. Do not use
  `git reset --hard` for this: it discards uncommitted work, including the day-0 wiring of `.claude/settings.json`.
