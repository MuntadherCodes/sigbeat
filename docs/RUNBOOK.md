# SIG-φ evaluation — Runbook

Day-by-day execution plan for PROTOCOL.md §9 on any 14 Ubuntu 24.04 VMs. For DigitalOcean specifically, `DIGITALOCEAN_GUIDE.md` repeats this with the exact commands and costs; the Terraform examples below are the Hetzner variant. Every
command is copy-pasteable; `c0` means "on the controller", `local` means your laptop with this repository.
Budget: ≈ €0.09/h for the 14 VMs (≈ €40 for three weeks if the cluster is destroyed at night and rebuilt
with `terraform apply`, ≈ €55 if kept up).

## Week 0 (before renting anything) — build and verify offline

```
local$ cd detector && ./build.sh all            # needs Maven + Maven Central; produces both jars
local$ cd ../analysis && pip install -r requirements.txt && python3 -m pytest tests -q
local$ cd ../orchestration && python3 -m unittest tests/test_dry_run.py
local$ cd ../faults && DRYRUN=1 NODE_ENV=/dev/null bash inject.sh cpu low && DRYRUN=1 NODE_ENV=/dev/null bash revert.sh all
```

All tests must pass, including `test_replay_equivalence` (Java and Python agree). If `./build.sh cassandra`
cannot reach Maven Central, `./build.sh check-cassandra` at least compiles the integration against the API
stubs; the real jar is still required before deployment.

Commit the repository now: the manifest of every campaign records the git hash, and the protocol is
considered pre-registered from this commit.

## Week 1 — provision, deploy, smoke test

Day 1, provision (≈ 45 min):

```
local$ cd infra/terraform && cp terraform.tfvars.example terraform.tfvars   # set hcloud_token, ssh key
local$ terraform init && terraform apply                                    # writes ../ansible/inventory.ini
local$ cd ../ansible && ansible-playbook site.yml                           # 25–35 min; seeds n01–n03 first
local$ ssh root@<c0 public ip> '/opt/cassandra/bin/nodetool -h 10.0.1.11 status'   # 12 × UN
local$ ssh root@<n05 public ip> 'chronyc tracking | grep -E "System time|Last offset"'  # < 5 ms
```

Then confirm the agent (detector/README.md "Things to confirm on the first cluster start"): `[sigphi] started`
in `system.log`, non-null `/metrics`, X1 values in `nodetool gossipinfo`, growing `trace.jsonl`.

Day 2, deploy the fault scripts and hand-test each fault on one node while watching the effect:

```
c0$ cd /opt/sigphi/orchestration && source /opt/sigphi/venv/bin/activate
c0$ python3 run_campaign.py deploy
c0$ ssh n07 'sudo /opt/sigphi/faults/inject.sh cpu high'; sleep 30; curl -s n03:9114/status | python3 -m json.tool | grep -A6 '"n07"'
c0$ ssh n07 'sudo /opt/sigphi/faults/revert.sh cpu'
```

Repeat for `mem high`, `disk high`, `net high`, `crash low` (severity is ignored for crash). What to expect:
within 5–20 s the `sigphi` level for n07 at every other node rises above 8 while `phi-cassandra` stays below
1 for cpu/mem/disk; for net, both rise. If a fault does not show up in `/metrics` of the target within
10 s, the collector is reading the wrong device or interface (fix `sigphi.datadev` / `sigphi.iface`) — do
not proceed to campaigns until all four resources register.

Day 3, smoke campaign and pipeline check:

```
c0$ python3 run_campaign.py smoke --campaign-id smoke-$(date +%F)          # ≈ 35 min
c0$ python3 run_campaign.py collect --campaign-id smoke-$(date +%F)
local$ rsync -a root@<c0>:/opt/sigphi/results/smoke-*/ results/smoke/
local$ cd analysis && python3 run_analysis.py --campaigns ../results/smoke --out ../results/smoke-analysis --sweeps none
```

Read `results/smoke-analysis/RESULTS.md` only for pipeline health: every episode `ok`, online/replay
agreement ≥ 99 %, T_D populated for all four resources, crash detected by all six detectors, no dropped
writer lines in `/health`. Fix anything that is wrong and re-run the smoke test; the smoke data are never
used for results.

Day 4–5, buffer for fixes; start campaign 1 early if everything is green.

## Week 2 — the three campaigns

One campaign per day, different seed each day; keep the cluster otherwise idle (no ssh sessions doing work
on the nodes during a run).

```
c0$ python3 run_campaign.py plan --campaign-id c1-$(date +%F) --seed $(date +%Y%m%d)
c0$ nohup python3 run_campaign.py run --campaign-id c1-$(date +%F) > run-c1.out 2>&1 &
c0$ tail -f /opt/sigphi/results/c1-*/orchestrator.log
```

≈ 7–7.5 h later: check the last log line (`valid campaign` requires ≥ 90 % `ok`), then

```
c0$ python3 run_campaign.py collect --campaign-id c1-<date>
c0$ python3 run_campaign.py overhead --campaign-id c1-<date>          # idle-cluster port-7000 bytes, 17 min
local$ rsync -a root@<c0>:/opt/sigphi/results/c1-<date>/ results/c1-<date>/
```

Repeat as `c2`, `c3`. If a campaign is invalid (crashed orchestrator, > 10 % failed episodes), repeat it with
a new id; never merge partial campaigns. Do not run the analysis against the hypotheses until three valid
campaigns are on disk (PROTOCOL §9).

## Week 3 — analysis, figures, validation run

```
local$ cd analysis
local$ python3 run_analysis.py --campaigns ../results/c1-* ../results/c2-* ../results/c3-* --out ../results/final --sweeps full --jobs 8
```

`--sweeps full` replays every threshold and the SIG-φ sensitivity grid (hours on 8 cores; `--sweeps quick`
for a first look in minutes). Outputs: `RESULTS.md` (H1–H4 verdicts, the §10 sentence with X/Y/Z filled),
`tables/*.csv`, `figures/*.pdf|png` (curves per resource, T_D boxplots, attribution confusion matrix,
overhead bars, sensitivity family).

Validation run (drop-in convict mode, PROTOCOL §9): build Cassandra with
`detector/sigphi-cassandra/cassandra-4.1-pluggable-fd.patch`, set `sigphi_mode: convict` and the extra JVM
flag in `group_vars/all.yml`, redeploy with `ansible-playbook site.yml --tags cassandra -e cassandra_serial=1`,
then run a 12-episode campaign (`plan` with `reps: 1`, no controls) and confirm from `system.log`
(`InetAddress ... is now DOWN`) that the convict time per episode matches the shadow T_D within one gossip
round. This is the evidence that the drop-in behaves as the shadow evaluation predicts.

## Week 4 (optional) — extension campaign

`--mechanism alt` faults (stress-ng cpu/vm contention, fio contention) with `matrix.yaml` `mechanism: alt`;
same pipeline. Reported as a robustness appendix.

## Tear-down

```
local$ cd infra/terraform && terraform destroy
```

Results and manifests live in `results/`; nothing on the VMs is needed after `collect`.

## When something goes wrong

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| clock gate keeps failing on one node | chrony not synced to c0 | `chronyc sources -v` on the node; `ansible-playbook site.yml --tags chrony` |
| quiescence gate times out after a `net` episode | tc qdisc not removed | `ssh nXX sudo /opt/sigphi/faults/revert.sh all`; check `tc qdisc show` |
| `disk` fault verified but `disk_lat` flat in `/metrics` | data dir not on the dm-delay device or wrong `sigphi.datadev` | `findmnt /var/lib/cassandra`, `dmsetup table cass-delay`, set `-Dsigphi.datadev=dm-0` |
| `mem` inject refuses to run | swapfile not active | `swapon /swapfile` (Ansible common role) |
| trace.jsonl has `sig: null` for a peer | that peer's agent is not publishing (jar missing or `sigphi.enabled` false) | `curl peer:9114/health`; `grep sigphi system.log` on the peer |
| events.jsonl `dropped` > 0 in `/health` | disk too slow for the writer during a disk fault | expected for the *target* during `disk high`; monitors must show 0 — if not, raise the queue size |
| a node crashed outside a crash episode | OOM under `mem high` | lower the `high` memory severity to 60 % in `faults/inject.sh` and record the change in the manifest notes |
