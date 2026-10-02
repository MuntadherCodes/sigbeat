# Running the SIG-φ experiment on DigitalOcean — step-by-step

This is the DigitalOcean-specific walk-through of `RUNBOOK.md`. Every step has the command, what you
should see, and how long it takes. Steps marked **[laptop]** run in a terminal on your machine inside the
`sigphi-experiment/` directory; **[c0]** run on the controller droplet; **[node]** on a Cassandra droplet.
The companion `CLAUDE_CODE_GUIDE.md` shows how to let Claude Code run the checks for you.

Total cluster time for the whole schedule is about 60–80 hours of a $0.54/h cluster (≈ $35–45) if you
destroy it between days; the droplets cost $360 per calendar month if left running.

---

## 0. Prerequisites [laptop] — once, ~1 hour

Tools: `terraform ≥ 1.6`, `ansible-core ≥ 2.14`, Java 11+ and Maven, Python 3.10+, `rsync`, `ssh`,
optionally `doctl` and Claude Code.

```
brew install terraform ansible maven openjdk@17 rsync doctl        # macOS; apt equivalents on Linux
pip install -r analysis/requirements.txt
```

DigitalOcean account: create a personal access token with **read/write** scope (API → Tokens), and make
sure an SSH key pair exists locally (`ls ~/.ssh/id_ed25519.pub`, else `ssh-keygen -t ed25519`). Check the
account droplet limit is at least 14 (Settings → Team → Limits; new accounts often start at 10 — request
an increase before day 1, it can take a day).

Build and test the package before spending money:

```
cd detector && ./build.sh all                       # produces sigphi-core-1.0.0.jar and sigphi-cassandra-1.0.0-all.jar
cd ../analysis && python3 -m pytest tests -q         # 43 passed (incl. Java↔Python equivalence)
cd ../orchestration && python3 -m unittest tests/test_dry_run.py
git add -A && git commit -m "pre-registration: protocol and code frozen"    # the manifest records this hash
```

If `./build.sh cassandra` fails on a Cassandra API symbol, fix it in
`detector/sigphi-cassandra/src/main/java/io/sigphi/cassandra/CassandraGossip.java` (the only class that
imports Cassandra) — the stub list in its Javadoc names each call used.

## 1. Provision the droplets [laptop] — ~5 minutes

```
cd infra/terraform-digitalocean
export TF_VAR_do_token=dop_v1_xxxxxxxx
cp terraform.tfvars.example terraform.tfvars      # pick region; fra1/ams3/lon1 for Iraq-adjacent latency
terraform init
terraform apply                                     # type yes; ~2 min
terraform output                                    # public_ips, private_ips, ssh_controller
```

This writes `infra/ansible/inventory.ini` and `infra/ansible/host_vars/*.yml` with the VPC addresses
DigitalOcean assigned. Then make the short names work from your laptop:

```
cd ../..
infra/ssh-config.sh                                 # writes ~/.ssh/config.d/sigphi
ssh c0 hostname && ssh n01 hostname && ssh w0 hostname
```

Expect the three hostnames back within a couple of seconds each. If a droplet refuses the key, wait a
minute (cloud-init may still be running) and retry.

## 2. Install everything with Ansible [laptop] — 30–40 minutes

```
cd infra/ansible
ansible-playbook site.yml
```

What happens: packages, 2 GB swapfile, chrony (all nodes against c0), Cassandra 4.1.9 on a dm-delay-backed
data directory on n01–n12 (started one node at a time, seeds first, each waiting for `UN`), fault tooling,
the workload node, the controller (Python venv, ssh key to all nodes, the orchestrator and fault scripts
copied to `/opt/sigphi/`), and finally a one-time `cassandra-stress` populate. The play prints a summary.
If it fails midway, re-run it; every task is idempotent. Useful partial runs:
`--tags cassandra -e cassandra_serial=1` (reconfigure a live cluster) and `--tags chrony`.

Verify (or run `/preflight` in Claude Code):

```
ssh n01 /opt/cassandra/bin/nodetool status          # 12 × UN
ssh n05 'chronyc tracking | grep -E "System time|Last offset"'   # < 0.005 s
ssh n03 'curl -s localhost:9114/health'             # "ok": true, dropped 0
ssh n01 'nodetool gossipinfo | grep -c X1'          # 12
ssh n07 'curl -s localhost:9114/metrics'            # nine numbers
ssh n07 'grep sigphi /opt/cassandra/logs/system.log | tail -1'   # [sigphi] started ... iface=eth1 datadev=dm-0
```

If `iface=null` or `datadev=null` in the last line, set `-Dsigphi.iface=eth1` / `-Dsigphi.datadev=dm-0`
in `roles/cassandra/tasks/main.yml` (the SIGPHI block of cassandra-env.sh) and re-run
`ansible-playbook site.yml --tags cassandra -e cassandra_serial=1`.

## 3. Deploy the fault scripts and hand-test each fault [c0] — ~30 minutes

```
ssh c0
cd /opt/sigphi/orchestration && source /opt/sigphi/venv/bin/activate
python3 run_campaign.py deploy                      # copies faults/*.sh to /opt/sigphi/faults/ on n01–n12
```

Then, one fault at a time on one node, watching from another node:

```
ssh n07 'sudo /opt/sigphi/faults/inject.sh cpu high'            # prints {"ok":true,...}
sleep 30; curl -s n03:9114/status | python3 -m json.tool | grep -A7 '"n07"'
ssh n07 'sudo /opt/sigphi/faults/revert.sh cpu'
```

Expected within 5–20 s of injection: `sigphi` for n07 at n03 rises above 8 with `phi-cassandra` still
below 1 (cpu, mem, disk); for `net high` both rise. Repeat for `mem high`, `disk high`, `net high`, then
`crash low` (Cassandra is killed; `revert.sh crash` restarts it and waits for port 7000; expect ~60 s).
If a resource does not move in `curl n07:9114/metrics` within 10 s of injection, the collector reads the
wrong device/interface — fix before continuing. Finish with `ssh n07 'sudo /opt/sigphi/faults/status.sh'`
showing `"any_fault": false`.

## 4. Smoke campaign [c0] — ~35 minutes, plus 15 minutes analysis on the laptop

```
python3 run_campaign.py smoke --campaign-id smoke-$(date +%F)
python3 run_campaign.py collect --campaign-id smoke-$(date +%F)
```

Back on the laptop:

```
rsync -a c0:/opt/sigphi/results/smoke-<date>/ results/smoke-<date>/
cd analysis && python3 run_analysis.py --campaigns ../results/smoke-<date> --out ../results/smoke-<date>-analysis --sweeps none
```

Read `RESULTS.md` for pipeline health only: all 7 episodes `ok` (incl. the single-node spike), online/replay agreement ≥ 99 %, T_D
populated for all four resources for sigphi, crash detected by all detectors, attribution correct. The smoke
data are never used for results. Fix whatever is wrong and repeat the smoke test.

Decide now whether to keep the cluster overnight ($13) or destroy and re-apply tomorrow (`terraform
destroy` then steps 1–3 again, ~1 h of your time). Results already collected are on your laptop.

## 5. The three campaigns [c0] — one per day, ~7.5 hours each

```
python3 run_campaign.py plan --campaign-id c1-$(date +%F) --seed $(date +%Y%m%d)
nohup python3 run_campaign.py run --campaign-id c1-$(date +%F) > run-c1.out 2>&1 &
tail -f /opt/sigphi/results/c1-*/orchestrator.log
```

Leave it alone. Check progress with `/campaign-status c1-<date>` from Claude Code or
`grep -c '"status": "ok"' /opt/sigphi/results/c1-<date>/ground_truth.jsonl` (out of 85). If your laptop
disconnects, the run continues (`nohup`); `run --resume` continues after an orchestrator crash. When the
last log line reports the campaign valid (≥ 77 of 85 ok):

```
python3 run_campaign.py collect --campaign-id c1-<date>
python3 run_campaign.py overhead --campaign-id c1-<date>          # 17 min on the idle cluster
```

and on the laptop `rsync -a c0:/opt/sigphi/results/c1-<date>/ results/c1-<date>/`. Repeat as c2 and c3 on
the following days with new seeds. An invalid campaign is repeated under a new id, never merged.

## 6. Analysis and figures [laptop] — a few hours of compute, no cluster needed

```
cd analysis
python3 run_analysis.py --campaigns ../results/c1-* ../results/c2-* ../results/c3-* --out ../results/final --sweeps full --jobs 8
```

`results/final/RESULTS.md` contains the H1–H4 verdicts and the filled-in quantified claim;
`figures/` has the curves per resource, T_D boxplots, attribution confusion matrix, overhead bars and the
sensitivity family; `tables/` the CSVs behind them. Use `--sweeps quick` first (minutes) to look at the
data while the full sweep runs.

## 7. Validation run in convict mode [laptop + c0] — half a day

Only after the shadow-mode results are in. Build Cassandra with
`detector/sigphi-cassandra/cassandra-4.1-pluggable-fd.patch` (instructions in the patch header), point
`cassandra_tarball_url`/checksum in `group_vars/all.yml` at your tarball, set `sigphi_mode: convict` and add
`-Dcassandra.failuredetector.class=io.sigphi.cassandra.SigPhiFailureDetector` to the SIGPHI block, then
`ansible-playbook site.yml --tags cassandra -e cassandra_serial=1`. Run a 12-episode campaign (edit a copy
of `matrix.yaml` with `reps: 1` and no controls, pass it with `--matrix`) and confirm from
`system.log` that `is now DOWN` for the target appears within one gossip round of the shadow T_D.

## 8. Tear down [laptop]

```
cd infra/terraform-digitalocean && terraform destroy
```

Check the DigitalOcean console project "sigphi" is empty (a leftover droplet is $24/month). Everything you
need is under `results/` on your laptop; commit `results/*/manifest.json`, `ground_truth.jsonl`,
`clock.jsonl`, `overhead.jsonl` and `results/final/` to the repository (the raw node traces are large —
archive them separately, they are the reproducibility artefact for the paper).

---

## DigitalOcean-specific gotchas

* **Droplet limit.** 14 droplets in one region; request the limit increase before day 1.
* **VPC addressing.** You cannot choose private IPs; Terraform writes what was assigned into `host_vars/`.
  Never edit those files by hand — re-run `terraform apply` (it only rewrites the local files).
* **Interfaces.** `eth0` public, `eth1` VPC. Cassandra listens on the VPC address only; the firewall allows
  only SSH and ICMP from the internet, so port 9042/7000/9114 are not exposed publicly.
* **Kernel modules.** `dm_delay` needs `linux-modules-extra`; the playbook installs it if `modprobe` fails.
  If a kernel update lands during the weeks (unattended-upgrades is masked by the `common` role, so it
  should not), re-run `ansible-playbook site.yml --tags cassandra`.
* **CPU steal.** Shared-CPU droplets can show non-zero `cpu_steal` in the signature under noisy neighbours;
  this is real and is one of the signals. If baseline steal is chronically above ~5 % on a node, note it in
  the campaign notes; consider `c-2` (dedicated CPU, $42/mo) for n01–n12 if it dominates false positives.
* **Snapshots.** After step 2 succeeds, `doctl compute droplet-action snapshot` of n01 and c0 ($0.06/GB/mo)
  lets you rebuild faster if you destroy the cluster nightly — optional.
* **Time.** Droplet clocks start synced to DigitalOcean NTP; chrony re-points them at c0 for sub-5 ms
  agreement. The clock gate before every episode enforces it.
