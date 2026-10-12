# CLAUDE.md — context for Claude Code in this repository

You are helping run a pre-registered distributed-systems experiment: the evaluation of SIG-φ, a
signature-enriched accrual failure detector, against four baselines inside Apache Cassandra 4.1 on a
14-VM DigitalOcean testbed. The person running it is the paper's author. Your job during the experiment is
**supervision and diagnosis**: run the checks, read the logs, explain what you see, and propose fixes.
The cluster is reached over SSH by short names (`c0` controller, `n01`..`n12` Cassandra nodes, `w0`
workload) once `infra/ssh-config.sh` has been run.

## Read these first

* `docs/PROTOCOL.md` — what the experiment is and the decision rules. Do not edit it after the first
  campaign has started; changes go into a dated "Deviations" section at the end, never into the rules.
* `docs/RUNBOOK.md` — the week-by-week sequence and the troubleshooting table.
* `docs/DATA_FORMATS.md` — every JSONL file you will be asked to read.
* `docs/ALGORITHM.md` — the detector spec, if a question is about *why* a detector reacted.
* `detector/README.md` "Things to confirm on the first cluster start".

## Layout

```
infra/terraform-digitalocean   droplets + VPC + firewall; writes infra/ansible/inventory.ini and host_vars/
infra/ansible                  site.yml (provision), collect.yml, reset.yml
faults/                        inject.sh / revert.sh / status.sh run as root ON THE NODES
orchestration/                 run_campaign.py runs ON c0 in /opt/sigphi/orchestration (venv /opt/sigphi/venv)
analysis/                      run ON THE LAPTOP against rsync'ed results
detector/                      Java; the agent jar must exist before `ansible-playbook site.yml`
results/                       campaigns rsync'ed from c0:/opt/sigphi/results/<campaign-id>/
```

## Where things run (get this right)

| Task | Where | Command |
| --- | --- | --- |
| provision / reprovision | laptop | `cd infra/terraform-digitalocean && terraform apply`; `cd infra/ansible && ansible-playbook site.yml` |
| campaign control | c0 | `ssh c0 'cd /opt/sigphi/orchestration && /opt/sigphi/venv/bin/python run_campaign.py <cmd> ...'` |
| fault scripts | a node, as root | `ssh n07 'sudo /opt/sigphi/faults/status.sh'` (inject/revert only via the orchestrator or when the author asks) |
| node health | a node | `ssh n03 'curl -s localhost:9114/health'`, `ssh n03 'tail -n 5 /var/log/sigphi/events.jsonl'` |
| analysis | laptop | `cd analysis && python3 run_analysis.py --campaigns ../results/<id> --out ../results/<id>-analysis` |

## Rules

1. Never run `terraform destroy`, `ansible-playbook reset.yml`, `inject.sh`, `revert.sh`, `kill`, `systemctl stop/restart`
   or anything that changes cluster state unless the author asked for exactly that in this conversation.
   Read-only checks (`status.sh`, `curl .../health`, `tail`, `grep`, `nodetool status`, `chronyc tracking`,
   `terraform output`) are always fine.
2. While a campaign is running (`run_campaign.py run` is alive on c0), do not ssh into the Cassandra
   nodes for anything heavier than `tail`/`curl` — CPU or disk activity on a node is a confound. Prefer
   reading the orchestrator log on c0 and the `/status` endpoints.
3. Do not edit `docs/PROTOCOL.md` thresholds, grids, tests, or margins. Do not edit `matrix.yaml` between
   campaigns of the same matrix. If a change is unavoidable, say so and record it under "Deviations".
4. Never delete or rewrite files under `results/`. Analysis outputs go to `results/<id>-analysis/`.
5. Report numbers with their source line (file + field). When a check fails, quote the exact output, then
   consult the troubleshooting table in `docs/RUNBOOK.md` before proposing a fix.
6. The Java and Python detector implementations must stay equivalent: any change to `detector/sigphi-core`
   or `analysis/detectors.py` requires `analysis/tests/test_replay_equivalence.py` to pass again.

## Canonical checks and what "good" looks like

* `ssh c0 '/opt/cassandra/bin/nodetool -h $(ssh n01 hostname -I | cut -d" " -f2) status'` → 12 lines starting `UN`.
  (Simpler: `ssh n01 /opt/cassandra/bin/nodetool status`.)
* `ssh n05 'chronyc tracking'` → `System time` and `Last offset` below 0.005 s.
* `ssh n03 'curl -s localhost:9114/health'` → `"ok": true`, every writer `"dropped": 0`.
* `ssh n03 'curl -s localhost:9114/status'` → 11 targets; when idle every `sigphi` and `phi-cassandra` level < 1.
* `ssh n07 'curl -s localhost:9114/metrics'` → nine numeric fields (net_drop may be 0.0, none `null` except transiently).
* `ssh n01 'nodetool gossipinfo | grep -c X1'` → 12 (every node publishes a signature).
* `ssh n03 'tail -n 3 /var/log/sigphi/trace.jsonl'` → `"sig"` is a 40-character string, `t` advancing ~1 s per peer.
* `ssh c0 'tail -n 20 /opt/sigphi/results/<id>/orchestrator.log'` → one `episode ... status=ok` line per 4.5 min.
* `ssh c0 "grep -c '\"status\": \"ok\"' /opt/sigphi/results/<id>/ground_truth.jsonl"` → progress out of 85 (60 faults + 10 crash + 10 spike + 5 spike-single).
* `ssh c0 "grep -c 'aborted\|failed' /opt/sigphi/results/<id>/ground_truth.jsonl"` → should stay ≤ 8 (90 % rule: ≥ 77 of 85 ok).

## Slash commands available (`.claude/commands/`)

`/preflight`, `/node-check <node>`, `/campaign-status <id>`, `/episode-explain <id> <episode>`,
`/collect-and-analyze <id>`, `/agreement-check <id>`, `/cost`. Each describes exactly what it runs.

Kill test: follow killtest/CLAUDE_KILLTEST.md for anything under killtest/ or on the kill-test droplets.
Confirmatory test (amendment A10): follow killtest/CLAUDE_CONFIRM.md for the A10 implementation, anything under
killtest/results/confirm/, the confirm profile and the confirmatory-test droplets; it takes precedence there.
