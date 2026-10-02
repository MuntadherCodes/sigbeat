# SIG-φ orchestration

`run_campaign.py` executes the pre-registered campaign of `docs/PROTOCOL.md`
(§2 design, §4 fault injection, §8 gates, §9 schedule, §11 amendment A1) on the controller `c0`
and writes the controller-side files of `docs/DATA_FORMATS.md`
(`manifest.json`, `ground_truth.jsonl`, `clock.jsonl`, `overhead.jsonl`) plus
`orchestrator.log` under `<results-dir>/<campaign-id>/`. The fault scripts it
calls on the nodes live in `../faults/`.

```
orchestration/
  run_campaign.py        plan | run | collect | overhead | smoke | deploy
  matrix.yaml            resources, severities, reps, controls, timings, endpoints, detector params
  tests/test_dry_run.py  offline test (unittest) of the whole flow with --dry-run
faults/
  lib.sh                 shared helpers (node.env, JSON output, DRYRUN, verification)
  inject.sh              inject.sh <cpu|mem|disk|net|crash> <low|med|high> [--mechanism primary|alt]
  revert.sh              revert.sh <cpu|mem|disk|net|crash|all>      (idempotent)
  status.sh              current fault state of the node as JSON
  measure_port7000.sh    measure_port7000.sh <window_s> [signature_enabled true|false]
```

Requirements on `c0` (all provided by `infra/ansible` roles/controller): Python
3.10+ with PyYAML (`/opt/sigphi/venv`), `ssh`/`scp`/`rsync`, an ssh config that
resolves `n01..n12`, `w0` by short name with the controller key, and
`/opt/sigphi/nodes.json`. The script itself needs nothing else: stdlib + yaml.

## Commands

All commands take `--campaign-id`, `--matrix` (default `matrix.yaml` next to
the script), `--nodes-file` (default `remote.nodes_file` in `matrix.yaml`,
i.e. `/opt/sigphi/nodes.json`; a bare `{name: ip}` map also works),
`--results-dir` (default `$SIGPHI_RESULTS_DIR`, else `/opt/sigphi/results` if
it exists, else `../results`) and `--dry-run`.

```bash
cd /opt/sigphi/orchestration && source /opt/sigphi/venv/bin/activate

# 0. put the fault scripts on every Cassandra node (once, and after every change)
python3 run_campaign.py deploy                      # scp faults/*.sh -> /opt/sigphi/faults/, runs status.sh everywhere

# 1. smoke test (week 1): cpu/mem/disk/net at high + crash + spike + spike-single, 60 s fault windows
python3 run_campaign.py smoke --campaign-id smoke-2026-09-16

# 2. one main campaign (week 2, one per day, different seed each day)
python3 run_campaign.py plan --campaign-id c1-2026-09-22 --seed 20260922
nohup python3 run_campaign.py run --campaign-id c1-2026-09-22 > run.out 2>&1 &
tail -f /opt/sigphi/results/c1-2026-09-22/orchestrator.log
python3 run_campaign.py run --campaign-id c1-2026-09-22 --resume      # after an interruption
python3 run_campaign.py collect --campaign-id c1-2026-09-22           # nodes/<node>/*.jsonl + system.log

# 3. overhead on the idle cluster between campaigns (H2)
python3 run_campaign.py overhead --campaign-id c1-2026-09-22
```

| Command | What it does | Expected duration |
| --- | --- | --- |
| `deploy` | scp `faults/*.sh` to `/opt/sigphi/faults/` on n01–n12, chmod, run `status.sh` | 1 min |
| `plan` | seeded permutation of the 85 episodes (60 faults + 10 crash + 10 spike + 5 spike-single), round-robin targets, git hash, versions → `manifest.json`; refuses to overwrite (pre-registration) unless `--force` | seconds |
| `run` | pre-check, then every episode of the manifest in order (see below) | 85 × 4.5 min ≈ 6.4 h, plus gates (≈10–30 s per episode) and the 10 Cassandra restarts after crashes (30–90 s each): **7–7.5 h** |
| `run --resume` | same, skipping episodes whose latest line in `ground_truth.jsonl` is `ok` | proportional |
| `smoke` | `plan` (7 episodes, `smoke.fault_s` = 60) + `run` | 7 × 3.5 min ≈ **30–35 min** |
| `collect` | `ansible-playbook infra/ansible/collect.yml -e campaign_id=<id>` if `ansible-playbook` is on the PATH and the playbook exists (needs `inventory.ini` next to it), otherwise rsync of `/var/log/sigphi/` and `system.log` from each node into `results/<id>/nodes/<node>/` | 2–10 min depending on trace size |
| `overhead` | stop the workload, wait 60 s, then 5 × {signature off, signature on}: toggle on every node, settle 30 s, `measure_port7000.sh 60` on every node in parallel → `overhead.jsonl`; finally signature on and workload restarted | 60 s + 10 × 90 s ≈ **17 min** |

Exit codes: 0 all good; 1 for `run` when at least one episode `failed`
(the campaign may still be valid if ≥ 90 % are `ok`, i.e. ≥ 77 of 85, PROTOCOL
§9 and §11 — the last log line says so); 130 after SIGINT/SIGTERM.

## Episode kinds

| `fault` | count / campaign | `target` | what happens |
| --- | --- | --- | --- |
| `cpu`, `mem`, `disk`, `net` | 5 per severity (`low`, `med`, `high`) = 60 | round-robin over n01–n12 | `inject.sh` / `revert.sh` on the target |
| `crash` | 10 | round-robin | `inject.sh crash` (kill -9), `revert.sh crash` restarts Cassandra |
| `spike` | 10 | `null` | 60 s unthrottled `cassandra-stress` burst from w0 over all 12 nodes; nothing injected |
| `spike-single` | 5 | round-robin (the **coordinator**, healthy) | the same burst from w0 through the target as the only coordinator (`-node whitelist <ip>`); nothing injected or reverted on the target (PROTOCOL §11, A1 change 2) |

The `spike-single` coordinators take slots of the same round-robin as the
fault and crash targets, so over the 75 targeted episodes every node is hit
6–7 times. The smoke campaign has one episode of each control.

## What `run` does per episode (PROTOCOL §2, §4, §8)

Pre-check once: `sudo -n /opt/sigphi/faults/revert.sh all` on every Cassandra
node must print `ok:true`; `nodetool status` on n01 must show exactly 12 `UN`
lines and nothing else; `workload.sh status` on w0 must show
`background: running` (it is started otherwise).

Then, in manifest order:

1. **Clock gate.** `chronyc tracking` on n01–n12 and w0 in parallel; the
   `Last offset` line is parsed; every node must have |offset| ≤
   `clock_gate_ms` (5) and `Leap status: Normal`. One `clock.jsonl` line per
   node per attempt. On failure: wait 30 s, retry up to 5 times, then the
   episode is `aborted`. The controller's own offset (against public NTP) is
   recorded with `"gated": false` and does not block.
2. **Quiescence gate.** `GET http://<node>:9114/status` on every Cassandra
   node every 5 s until, at every monitor, for every target, `sigphi` and
   `phi-cassandra` are < 1.0. After `quiescence_timeout_s` (300) the episode is
   `aborted`, logged, and pushed to the end of the order (once,
   `timings.max_requeues`).
3. `t_episode_start`; sleep `baseline_s` (60).
4. **Inject.** `ssh <target> sudo -n /opt/sigphi/faults/inject.sh <fault> <sev>`;
   the JSON line is parsed, `t_start` = its `t` (target clock, taken after the
   readback verification), `mechanism`/`params` are copied, `verified` = its
   `ok`. Spike: `ssh w0 /opt/sigphi/workload.sh spike && date +%s%3N`
   (`t_start` on w0's clock), verified through `workload.sh status` showing
   `spike: running`; `mechanism` `workload-spike`, `params`
   `{threads, duration_s, node: w0}`. Spike-single:
   `ssh w0 /opt/sigphi/workload.sh spike-single <target private ip> && date +%s%3N`
   (the ip is resolved from `nodes.json`), verified through `workload.sh status`
   showing `spike-single: running`; `mechanism` `workload-spike-single`,
   `params` `{threads, duration_s, node: w0, coordinator: <target>,
   coordinator_ip: <ip>}`. Nothing is run on the target for either spike kind.
5. Sleep `fault_s` (120).
6. **Revert.** `revert.sh <fault>` on the target, `t_end` = its `t`. For
   `crash` the revert starts Cassandra and returns only when port 7000
   listens (up to 300 s). Spike and spike-single: nothing (the burst
   self-terminates on w0); `t_end = t_start + spike_duration_s × 1000` (60 000).
7. Sleep `recovery_s` (90); `t_episode_end`; append the `ground_truth.jsonl`
   line with `status` `ok`.

Any exception in 3–7 → `revert.sh all` on the target, `status: failed`,
`notes` carries the error, the campaign continues. SIGINT/SIGTERM →
`revert.sh all` on the current target, a `failed` line for the current
episode, flush, exit 130. For `spike` and `spike-single` there is no
`revert.sh` on failure or interrupt (a spike-single's target is a healthy
coordinator; nothing was injected there). `ground_truth.jsonl` is append-only: an episode
that was aborted and later completed has two lines; the analysis must take
the `ok` line (or, absent one, the last line) per `episode_id`.

## Contract with the detector jar (port 9114)

The orchestrator relies on exactly these three endpoints served by
`sigphi-cassandra` on every Cassandra node (`sigphi_metrics_port` in
`group_vars/all.yml`); only `/metrics` is documented in `ALGORITHM.md` §5, the
other two must be implemented to match:

| Endpoint | Method | Expected response | Used by |
| --- | --- | --- | --- |
| `/status` | GET | 200, JSON `{"node": "n03", "targets": {"n07": {"sigphi": 0.3, "phi-cassandra": 0.2, "phi-normal": 0.1, "timeout": 0.0, "phi-oob": 0.1, "iaso": 0.0}, ...}}` — current suspicion level of every detector for every target this monitor tracks; a missing `sigphi` or `phi-cassandra` key counts as *not quiescent* | quiescence gate |
| `/control/signature/off` | GET | 200 (body ignored); the node stops publishing `ApplicationState.X1` | `overhead` |
| `/control/signature/on` | GET | 200; publishing resumes | `overhead` |
| `/metrics` | GET | 200, JSON of the nine signature fields (phi-oob scrape; not called by the orchestrator) | — |

Anything other than HTTP 200 (or unreachable) is treated as "not quiescent"
in the gate and as an error in `overhead`. Levels are compared as floats
against `timings.quiescence_level`.

## Contract with the fault scripts

`inject.sh` / `revert.sh` print exactly one JSON line on stdout; diagnostics
and the `DRYRUN` echoes go to stderr. Success:

```json
{"ok":true,"fault":"cpu","severity":"med","mechanism":"cgroup-cpu.max","params":{"quota":"50000 200000","cgroup":"/sys/fs/cgroup/system.slice/cassandra.service"},"t":1758560060012,"node":"n07"}
{"ok":true,"fault":"cpu","severity":null,"mechanism":"cgroup-cpu.max","params":{"reverted":["cgroup-cpu.max"],"cpu_max":"max 100000"},"t":1758560180020,"node":"n07"}
```

Failure: `{"ok":false,"error":"...","node":"n07","t":...}` with exit 1. `t`
is `date +%s%3N` on the node after the state change was applied **and read
back** (`cpu.max`, `memory.high`, `dmsetup table`, `tc qdisc show`,
`systemctl is-active` / `ss -ltn` for port 7000). Primary mechanisms and
parameters are those of PROTOCOL §4:

| fault | primary (`mechanism`) | low / med / high | alt (`--mechanism alt`, extension campaign only) |
| --- | --- | --- | --- |
| cpu | `cgroup-cpu.max`: write `$CASS_CGROUP/cpu.max` | `100000 200000` / `50000 200000` / `20000 200000` | `stress-ng-cpu`: `stress-ng --cpu $(nproc) --cpu-load 50/75/90 --taskset <cassandra cpus>` |
| mem | `cgroup-memory.high` = 90/70/50 % of `memory.current` (page-rounded); refuses if `$SWAPFILE` is not active | — | `stress-ng-vm`: `stress-ng --vm 1 --vm-bytes 60/80/95% --vm-keep` |
| disk | `dm-delay`: `dmsetup reload/suspend/resume $DM_DEV` with every delay field of the current table set to the ms value | 20 / 100 / 500 ms | `fio-randwrite`: `fio` randwrite 4k on `$DATA_DIR/fio-contention`, iodepth 4/16/64 |
| net | `tc-netem`: `tc qdisc replace dev $IFACE root netem delay X Y [loss Z]` | 100±20 ms / 500±100 ms 1 % / 2000±500 ms 5 % | none |
| crash | `systemctl-kill`: `systemctl kill -s KILL cassandra`; revert = `reset-failed` + `start` + wait for port 7000 | — | — |

`revert.sh <fault>` undoes both mechanisms of that fault; `revert.sh all`
undoes everything, kills stray `stress-ng`/`fio`, and restarts Cassandra if it
is down. State (pid files, saved original `cpu.max`, active-fault markers)
lives in `/run/sigphi-faults`. `DRYRUN=1 NODE_ENV=<fake node.env>` runs any
script without touching the system (a simulated store under
`$TMPDIR/sigphi-faults-dry` keeps the readback checks meaningful).

## Contract with `workload.sh` on w0

`/opt/sigphi/workload.sh` (rendered by `infra/ansible/roles/workload`) takes
`populate | background | spike | spike-single <coordinator-ip> | stop | status`.
`spike` and `spike-single` start a 60 s, 64-thread, unthrottled `mixed`
`cassandra-stress` run in the background (`replication(factor=3)`,
`cl=QUORUM`, self-terminating) and print `started pid <pid>, log <file>`; the
orchestrator appends `&& date +%s%3N` and takes the last line as `t_start`.
`spike-single` differs only in `-node whitelist <coordinator-ip>` instead of
all twelve ips, its own pid file (`run/spike-single.pid`) and logs
(`logs/spike-single-<ts>.out`, `logs/spike-single.log`). `status` prints one
`<name>: running (pid N)|stopped` line for `background`, `spike` and
`spike-single` plus `populated: yes|no`; `stop` kills all three.
After changing the template, re-run
`ansible-playbook site.yml --tags workload -e workload_populate=false` so that
w0 has the new script before `smoke` (`workload.sh status` must then print a
`spike-single:` line).

`measure_port7000.sh <window_s> [true|false]` sums the per-socket
`bytes_received`/`bytes_acked` deltas of every `ss -tin` socket with local or
remote port 7000 and prints the `overhead.jsonl` `port7000` line
(`bytes_in`, `bytes_out`, plus `sockets`; the orchestrator adds `rep`).
Long-lived internode connections are assumed: a socket that closes during
the window loses its bytes, one that opens counts from zero.

## Offline testing

```bash
# fault scripts: syntax, shellcheck, dry-run against a fake node.env
bash -n faults/*.sh && shellcheck -x -s bash faults/*.sh
printf 'NODE=n07\nPRIVATE_IP=10.0.1.17\nIFACE=eth1\nCASS_CGROUP=/sys/fs/cgroup/system.slice/cassandra.service\nDM_DEV=cass-delay\nDM_IMG=/x.img\nDATA_DIR=/var/lib/cassandra\nSWAPFILE=/swapfile\n' > /tmp/node.env
DRYRUN=1 NODE_ENV=/tmp/node.env faults/inject.sh net med && DRYRUN=1 NODE_ENV=/tmp/node.env faults/revert.sh all

# orchestrator: whole flow with fake ssh/http and 10 ms sleeps (~6 s)
python3 -m unittest orchestration/tests/test_dry_run.py -v
python3 orchestration/run_campaign.py plan --campaign-id t --seed 1 --results-dir /tmp/r --dry-run --nodes-file /none
python3 orchestration/run_campaign.py run  --campaign-id t --results-dir /tmp/r --dry-run --nodes-file /none
```

`--dry-run` without a nodes file synthesises the protocol's 14 nodes. The
hidden options `--dry-fail-inject <ids>` and `--dry-abort <ids>` make the
fake fail the injection / never become quiescent for those episode ids (used
by the test to cover the `failed`, `aborted` and re-queue paths).

## Before running on the cluster

* `deploy` first; then on one node check `sudo /opt/sigphi/faults/status.sh`
  and `sudo /opt/sigphi/faults/inject.sh cpu low && sudo /opt/sigphi/faults/revert.sh cpu`
  by hand while watching `cat $CASS_CGROUP/cpu.max`.
* `ssh n01 /opt/cassandra/bin/nodetool status` must work non-interactively
  from c0 (`java` on the PATH of the ssh login shell).
* The `net` fault delays **all** traffic on `$IFACE`, including the
  controller's ssh session to the target (c0 talks to the nodes on the
  private network). ControlMaster keeps the session up; `remote.ssh_cmd_timeout_s`
  (120) leaves room for the 2 s ± 0.5 s / 5 % loss case. Do not lower it.
* The `mem` fault refuses to run unless the 2 GB swapfile is active
  (`swapon --show`); `ALLOW_NO_SWAP=1` overrides for experiments outside the
  protocol.
* `cassandra.service` has `Restart=no`; the crash revert (and `revert.sh all`)
  is what restarts it. If the JVM takes longer than 300 s to listen on 7000
  the episode is `failed`; run `ansible-playbook reset.yml` before continuing.
* The 9114 endpoints above must exist; without `/status` every episode aborts
  at the quiescence gate, without `/control/signature/*` `overhead` fails
  (the workload is restarted anyway).
* The manifest records `git rev-parse HEAD` of the checkout containing
  `run_campaign.py`; deploy the orchestration from a committed tree so the
  hash is meaningful (it is `null` otherwise).
* Results directory: `collect.yml` and this script both use
  `/opt/sigphi/results/<campaign-id>/` (DATA_FORMATS shows the layout as
  `results/campaign-<id>/`; choose ids like `c1-2026-09-22` and the analysis
  should glob `results/*/manifest.json`).
