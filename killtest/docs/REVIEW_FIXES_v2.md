# Day-0 package v2: what changed after the local review

## v2.1 (2 October)

| # | Change | Why | Where |
| --- | --- | --- | --- |
| 1 | A Docker option for the laptop side | Your PC has Docker Desktop; one container with every tool avoids installing Ubuntu in WSL | `tools/docker/Dockerfile` and the bundle's `1_SETUP_DOCKER.md`. `make-repo.sh` and `check-env.sh` recognise the container and refuse its Windows folders (`/in`, `/out`) for the repository |
| 2 | The playbook starts Cassandra itself | Your local Claude found that the campaign's cassandra role installs and configures Cassandra but never starts it; `site.yml` starts the nodes in a separate play that `killtest.yml` did not include, so the first start depended on `kt_jolokia`'s restart handler | New play "Start Cassandra, one node at a time, seed first, each UN before the next" (tag `kt_cassandra`, behind the guard); play names corrected. On day 0 the local Claude compares it with the campaign's start play |
| 3 | Backups off the machine | In Docker, the repository (pre-registration and freeze commits) and the Terraform state live only in a volume | `tools/backup.sh`: a git bundle and the Terraform state to `/out` (a Windows folder) or `$KT_BACKUP_DIR`. Run after the day-0 tag, the day-1 apply, the freeze, the report and before the teardown |

Checked in the cloud session: the playbook's syntax and tag selection with the new play; its UN test on canned
`nodetool` output (UN, joining, and an address that only shares a prefix); the shared ssh-agent of the image in a shell
test; `backup.sh` (the bundle verifies and clones, tags included); `make-repo.sh` and `check-env.sh` again. Not checked:
building the image, because the cloud session cannot run a Docker daemon. The first build on your PC is that test.

Your local Claude Code checked v1 of this package and its prompt against your PC and the campaign repository
(DigitalOcean version) and found 16 problems. v2 fixes all of them. This file says how, and where to look.

## The 16 findings

| # | Finding (v1) | Fix (v2) | Where |
| --- | --- | --- | --- |
| 1 | No repository: the DigitalOcean campaign existed only as a zip, nothing was under git, and Windows git would turn LF into CRLF (breaks `node/*.sh`, changes the freeze hashes) | `make-repo.sh` builds `~/sigphi-experiment` from the zip: `.gitattributes` with `* text=auto eol=lf` before the first commit, `git init`, a "campaign baseline" commit, then `killtest/` added uncommitted. `killtest/.gitattributes` as well. The code hash reads CRLF as LF, so a Windows checkout of the same commit hashes the same | `tools/make-repo.sh`, `.gitattributes`, `ktlib/analysis/stages.py` (`code_hash`) |
| 2 | Windows, not Linux: no unzip, python3, Terraform or Ansible; bash tests could not run | Everything runs in WSL 2 (Ubuntu 24.04) with the repository on the Linux file system. `install-tools.sh` installs the tools, `check-env.sh` verifies them read-only | `1_SETUP_WSL.md` (bundle), `tools/install-tools.sh`, `tools/check-env.sh` |
| 3 | `ansible-playbook` is denied to Claude; the deny list missed `terraform -chdir=… apply` and `doctl compute droplet-action` | `make-repo.sh` adds the missing deny rules (`terraform -chdir=* apply*`, `terraform -chdir=* destroy*`, `doctl compute droplet *`, `doctl compute droplet-action *`, and apply, destroy and `ansible-playbook` if absent). Claude prepares commands; you run them with `!` or in a second terminal. Only saved plans are applied | `tools/make-repo.sh`, `CLAUDE_KILLTEST.md` rule 1, `/kt-day1`, `/kt-teardown` |
| 4 | The ADAPT search covered only `infra/` | `grep -rn ADAPT` over all of `killtest/`. The two values your review confirmed (data directory, mount point) are no longer marked | prompt step 5, `/kt-preflight` |
| 5 | No `sigphi` user exists; the campaign runs as root | Root everywhere: `paths.ssh_user`, Terraform `ssh_user`, inventory `kt_ssh_user`, role defaults, `kt-sync` (reads the config). The sudoers file is written only for a non-root user. `systemd-run` without `--uid` | `config/killtest.yaml`, `infra/`, `bin/kt-sync`, `README.md` |
| 6 | No ":9114 collector unit": 9114 is the SIG-φ Java agent | `kt_old_collector_unit: ""`; the task runs only if a name is set. The new Checks play asserts that nothing listens on 9114 | `roles/kt_node`, `killtest.yml` (Checks) |
| 7 | Seeds bug (a string looped per character); no listen-address variable; the agent switch is `sigphi_enabled` | `cassandra_seed_hosts` = the arm's first node (a list); `cassandra_cluster_name` = `kt-<arm>`; `sigphi_enabled: false`; no listen-address variable | `infra/ansible/vars/killtest.yml` |
| 8 | The playbook could not find the campaign's roles or `group_vars/all.yml`; chrony on c0 serves only `private_net_cidr` | `ansible.cfg` sets the inventory and `roles_path` (kill-test roles, then the campaign's). Every play loads the campaign's `group_vars/all.yml` and then `vars/killtest.yml` (later `vars_files` win; they beat inventory, play vars and role defaults). `private_net_cidr` comes from Terraform's VPC (`kt_vpc_cidr`). `check-vars.yml` asserts the values offline | `infra/ansible/ansible.cfg`, `vars/killtest.yml`, `check-vars.yml`, `inventory.sample.ini` |
| 9 | Image 22.04; the campaign uses `ubuntu-24-04-x64` | `ubuntu-24-04-x64` | `infra/terraform-killtest/variables.tf` |
| 10 | Choose option (b) | The standalone `terraform-killtest` is the only path. It also writes `infra/ssh_config` (its own known-hosts file, as DigitalOcean reuses addresses) | `infra/terraform-killtest/`, `README.md` |
| 11 | Re-running `killtest.yml` restarted every Cassandra node (campaign role and `kt_jolokia` rewrite each other's lines) | The campaign role and `kt_jolokia` are separate plays (tags `cassandra`, `kt_cassandra`). Both start with a guard that refuses once `keyspace1` exists (after the populate) unless `-e kt_allow_cassandra_restart=true`. Re-runs use `--tags kt` (day 1) or `--tags check` (read-only). The prompt asks the local Claude whether the campaign role takes variables for JVM options or the commitlog cap, which would remove the conflict entirely | `infra/ansible/killtest.yml`, `tasks/cassandra-guard.yml` |
| 12 | The step-6 thread-name check was moot | Dropped; day 1's `kt-probe static` is the check | prompt |
| 13 | Only A2, C1 and part of A3 were settings; A4, A5 and A7 were hard-coded | New settings, read by the code: `analysis.centre_curves` (A4), `analysis.bias.peer_rule` (A5), `analysis.exclude_hotspot_coordinator` (A7, applied when tables load, so no new ingest is needed), `analysis.counts.cost_reference` (A3). `ktlib/config.py` refuses any other value. A6 is `kt_fio_file` in `vars/killtest.yml`, and `kt-fio-baseline.sh` now accepts the reverted placement. 7 new tests | `config/killtest.yaml`, `ktlib/analysis/checks.py`, `ktlib/config.py`, `tests/test_amendments.py`, `PREREG.md` §11 table |
| 14 | Dry runs at the default `--scale 0.25` (the example used 0.5); the expected fault list missed `cpu_large:F3` and `ddelay:F7` | Prompt, README and `/kt-preflight` use `--scale 0.5` and list all seven real-fault rows | prompt step 3, `README.md`, `/kt-preflight` |
| 15 | Missing checklist items | Droplet limit ≥ 10 (with no campaign droplets running) and a billing alert at $80 in the prompt, README and `/kt-preflight` | same |
| 16 | `/kt-preflight` and the README listed only A2–A5 and used the narrow ADAPT search | Both list A2–A7, C1 and C2 and search all of `killtest/` | same |

Your review also confirmed, unchanged: the day adds up to 1,440 minutes; $0.455 an hour; the `--bias` format; the
Jolokia URL resolves (only its SHA-256 needs pinning, C2); A6's default holds, because the data disk is a file on
the root disk.

## Second review, before delivery

An independent review of v2 found no critical problem and 11 others (5 major, 6 minor). All are fixed.

| # | Finding | Fix |
| --- | --- | --- |
| 1 | The package upload to c0, w1 and w2 included the laptop's `.venv` (about 400 MB each, over a home connection, with 9 droplets billing) | Both synchronize tasks exclude `.venv` and `results` |
| 2 | `fault.env` was written once (`force: false`), so a corrected `kt_fio_file` never reached the nodes; `vars/killtest.yml` was not in the frozen list | The settings are a managed block that a re-run updates (the `KT_DISK_IOPS` line that `kt-fio-baseline.sh` adds stays below it). `vars/killtest.yml` is frozen by rule 3, and `/kt-day1` step 5 logs an A6 path change as a deviation |
| 3 | Reports always said "dirty tree", because results are untracked inside `killtest/` | `dirty` looks only at the frozen paths (`ktlib`, `bin`, `node`, `config`, `PREREG.md`, `infra/ansible/vars`); new test |
| 4 | Day-1 commands were called by bare name with a relative `--hosts`; they would fail on the droplets | Ansible puts the commands on each host's PATH (wrappers in `/usr/local/bin`; on c0 they use the analysis venv). The docs give `--hosts /opt/sigphi/killtest/hosts.json` |
| 5 | The README's CRLF fix (`git reset --hard`) would discard the uncommitted day-0 wiring, deny rules included; `check-env.sh` checked tracked files only | Per-file `sed -i 's/\r$//'`; `check-env.sh` scans tracked and untracked files |
| 6 | `terraform plan` cannot detect a VPC range overlap; DigitalOcean refuses it only at apply time | `tools/do-check.sh` (read-only API calls): account active, room for 9 droplets, droplets running, VPC overlap |
| 7 | An untagged re-run after the populate re-ran the campaign's base roles before any guard | A guard play runs first whenever a base or Cassandra play is selected |
| 8 | A misspelt switch key silently kept the default; A3's numbers were not checked | Every switch must be present; A3's numbers are range-checked; tests extended |
| 9 | The Cassandra home, unit and tool paths in `config/killtest.yaml` had no ADAPT marker | Marked, to be kept in step with `vars/killtest.yml` |
| 10 | `config/hosts.json`, needed to re-ingest, is git-ignored and deleted at teardown; the destroy plan file was never deleted | Copied to `results/killtest/hosts.json` and committed on day 1; the teardown checks it and deletes the plan file |
| 11 | Dry-run times differed between documents; "venv active" does not hold between Claude Code commands | 10–20 min everywhere; commands call `.venv/bin/python` explicitly |

## Also new in v2

- **Checks play** at the end of `killtest.yml` (read-only, tag `check`): chrony has a selected source on every host;
  each arm is its own cluster of 3 × UN with only its own nodes, named `kt-shared` or `kt-dedicated`; Jolokia
  answers; nothing listens on 9114; `commitlog_total_space` is 1024MiB; every collector answers.
- **Results location:** `killtest/results/killtest/` (raw data, intervals and links are git-ignored).
- **Saved plans hold the token in plain text:** they are git-ignored and deleted after the apply.

## How v2 was checked (in the cloud session)

- `pytest`: 47 passed (39 before, plus 8 for the switches, the CRLF-safe hash and the dirty flag), about 6 min on
  2 CPUs.
- Ansible 9.2 (ansible-core 2.16, as in Ubuntu 24.04), against a stand-in for the campaign with conflicting values
  (`private_net_cidr: 10.110.0.0/20`, `sigphi_enabled: true`, `cassandra_cluster_name: sigphi`, two seeds from the
  whole `cassandra` group): `--syntax-check` passes; `check-vars.yml` with the sample inventory passes without
  connecting to anything; with `-e private_net_cidr=…` (higher precedence) it fails, as it should. The Checks
  play's expressions were evaluated on canned `chronyc` and `nodetool` output, including a 6-node and a joining
  cluster, which fail.
- Terraform (OpenTofu 1.8.5): `fmt -check` passes; the inventory and ssh-config templates render as expected
  (`infra/ansible/inventory.sample.ini` is that rendering).
- `make-repo.sh` against a stand-in zip with a CRLF script, a `.env`, a `terraform.tfvars` and a `.terraform/`
  folder: the secrets stay out of git, the CRLF file is rewritten with LF, the deny rules are merged with the
  file's own indentation, and `check-env.sh` then passes the repository checks.
- Synthetic dry runs at `--scale 0.5`: see the prompt for the expected verdict tables.

## What could not be checked here

Everything that needs the campaign repository or real droplets: the ADAPT values, the campaign roles' own
variables and group names, what the workload role does, the Jolokia SHA-256 (Maven Central is not reachable from the
cloud session), and the behaviour on the hosts. The local Claude checks the first four on day 0; the playbook's
Checks play and `kt-probe static`, `kt-probe fio` and `kt-probe faults` check the rest on day 1.

## Day 0 on the local machine (2 October)

- **Terraform is OpenTofu.** In the `sigphi-kt` container, `terraform` is OpenTofu v1.13.1 (installed as
  `/usr/local/bin/terraform`; there is no separate `tofu` command), because HashiCorp's download servers block this
  network. Every `terraform …` command in this package runs it unchanged, and the deny rules for `terraform apply` and
  `terraform destroy` in `.claude/settings.json` cover it. Providers come from `registry.opentofu.org`
  (digitalocean/digitalocean 2.103.0 and hashicorp/local 2.9.1, pinned in
  `infra/terraform-killtest/.terraform.lock.hcl`). `init`, `validate`, `fmt -check` and
  `plan -var-file=killtest.tfvars` pass. The cloud session used OpenTofu 1.8.5 (see above).
- **Two amendments from the check against the campaign repository** (PREREG.md §11).
  - A8: the 20 GB sparse loop file behind Cassandra's data directory cannot fit on the c-2's 25 GB disk, so the
    dedicated arm moves to c2-2vcpu-4gb (same vCPUs and RAM, 50 GB). The disk guards also watch the root disk now.
  - A9: the campaign attached that loop file without the direct I/O the plan's day-1 check requires, so
    `--direct-io=on` was added in the campaign's `cass-delay-setup.sh.j2`.
- **Smaller fixes.**
  - The ADAPT spots now name the campaign file and line they were checked against.
  - `kt_node` asserts that `eth1` carries the private address; the campaign discovers the interface instead.
  - `kt-lib.sh` loads a new dm-delay table before suspending the device, and reads the delay back, as the campaign's
    `faults/lib.sh` does.
  - The Jolokia jar is pinned (C2).
- **fstrim.timer is masked on the Cassandra nodes.** Ubuntu's weekly `fstrim.timer` (Mondays 00:00 UTC plus up to
  100 minutes) would trim the data file system through dm-0 in the middle of a test or fault day. **The campaign
  should mask it too**, for the same reason its common role masks the apt timers.
- **Laptop analysis runs single-threaded.** In this container OpenBLAS starts 12 threads that spin.
  - 50 calls of `ktlib.analysis.cusum.arl_cont(8.0, 0.2877, 0.0, 1.0, 6.0)` took 179–244 ms each by default, and
    46–57 ms with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` (36 ms in the cloud session).
  - The results agree to 12 significant digits.
  - The day-0 dry runs and tests ran with both variables set. `bin/kt` and `tests/conftest.py` now set both by
    default (`os.environ.setdefault`, before numpy is imported), so later laptop stages run single-threaded too.
