---
description: Day 1 of the kill test - provision, configure, populate, calibrate, day-1 checks, start the 96-hour run
---
Guide day 1 of the kill test step by step, following `killtest/README.md` (Day 1) and `killtest/CLAUDE_KILLTEST.md`.
Work from `killtest/`. Reach droplets with `ssh -F infra/ssh_config <host>`. Stop at every point marked ASK.

1. ASK before provisioning: 9 droplets (s-2vcpu-4gb ×3, c2-2vcpu-4gb ×3, s-4vcpu-8gb ×2, s-1vcpu-2gb ×1), about
   $0.478 an hour, about $60 for the whole test. Then:
   - run `terraform -chdir=infra/terraform-killtest plan -var-file=killtest.tfvars -out=kt.plan` and show the summary;
   - only after the user's yes, ask them to run `! terraform -chdir=infra/terraform-killtest apply kt.plan`
     (denied to Claude). Note the time: the cost starts here. Then delete the plan file (it holds the token):
     `rm infra/terraform-killtest/kt.plan`. Then run `bash tools/backup.sh`, so the Terraform state also exists
     outside the machine.
2. Ask the user to run the playbook in a second terminal (about 40 min; in Docker, open it with
   `docker exec -it sigphi-kt bash -l` in PowerShell):
   `cd ~/sigphi-experiment/killtest/infra/ansible && ansible-playbook killtest.yml 2>&1 | tee ~/kt-ansible-day1.log`.
   When it ends, read the log. The last plays check every host: chrony synced, 3 × UN per arm and only the arm's own
   nodes, cluster names kt-shared and kt-dedicated, Jolokia answering, nothing on 9114, commitlog 1024MiB, collectors
   answering. A failure is diagnosed and fixed (ASK before any change), and only the failed part is re-run.
   Until the populate, a re-run may include the Cassandra plays; after it, only `--tags kt` or `--tags check`.
3. On c0 (`ssh -F infra/ssh_config c0`), `kt-probe static --hosts /opt/sigphi/killtest/hosts.json --arm shared`, and
   the same with `--arm dedicated`. The playbook puts the kill-test commands on the PATH of each host (`kt-probe`,
   `kt-health`, `kt-sync`, `kt-faults` and `kt` on c0; `kt-runner` and `kt-calibrate` on w1 and w2; `kt-fault.sh` on
   the nodes); always give `--hosts` as `/opt/sigphi/killtest/hosts.json`. Every check must pass, or be explained,
   before going on.
4. Populate both arms in parallel (`kt-runner populate`, on w1 and w2). Wait until pending compactions are 0 on all 6
   nodes. Then re-run `kt-probe static` for both arms, because the replication-factor check needs the populated
   keyspace.
5. `kt-probe fio` for both arms. Report:
   - the measured IOPS;
   - the real added delay of dm-delay at 1 ms;
   - the kernel;
   - whether a loop device without direct I/O was found;
   - `same_physical_disk` (and `cotenant_on_dm`). The disk co-tenant must share dm-0's physical disk (amendment A6).
     If it does not, ASK. With the user's yes: set `kt_fio_file` in `infra/ansible/vars/killtest.yml` to a path on
     dm-0's backing disk outside the dm mapping, add a dated entry under "Deviations" in `PREREG.md` (it implements
     A6 on this hardware; no test data are open yet), commit, have the user run
     `ansible-playbook killtest.yml --tags kt`, and run `kt-probe fio` again.
6. `kt-calibrate` on w1 and w2 in parallel (about 1.5 h). Report for each arm:
   - S and the 100% level;
   - the holds;
   - work per operation (its spread must be ≤ 10%);
   - x100 per node;
   - the hotspot level.
7. `kt-sync`, then `kt-probe faults` for both arms. Report every PASS or FAIL. A FAIL is fixed, not waived; ASK before
   any change to the cluster.
8. ASK for the start time: a whole UTC hour, at least 2 h after the populate, the same on both arms. Then start
   `kt-runner run --days 2 3 4 5` on w1 and w2 as transient systemd units with `-p Restart=on-failure`, so they
   survive ssh disconnects. A restarted runner rejoins the current step and does not repeat a repair it has already
   started.
9. Write the apply time, the start time, x100, the hotspot level and the probe results into
   `results/killtest/DAY1.md`. Copy `config/hosts.json` (written by Terraform, git-ignored) to
   `results/killtest/hosts.json`: it is the only node-to-address map, and re-analysis after the teardown needs it.
   Commit both, then run `bash tools/backup.sh`.
