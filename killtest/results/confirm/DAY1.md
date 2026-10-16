# Confirmatory test (A10), day 1 — 2026-10-16

Notes for day 1, kept as the day goes. Author's go this morning: no-cost checks only; `terraform apply` and anything
else that costs money need a separate go.

## Laptop and container, before the checks (author's account)

- C: was full this morning. Docker Desktop's disk image was moved from C: to `D:\DockerDesktop` with Docker
  Desktop's own setting, and Windows hibernation was turned off. The container, volume and image lists were identical
  before and after the move. A copy of the old disk image is in `E:\docker-backup`.
- `/out` (the backup target of `tools/backup.sh`) is `D:\Sig-XP\kt-backup`:
  `findmnt -o TARGET,SOURCE,FSROOT /out` → `/out  D:\[/Sig-XP/kt-backup]  /Sig-XP/kt-backup`. (The mount options
  read `path=D:\`, which is the drive, not the folder.)

## Tagged tree (11:00–11:10 UTC)

| Check | Result |
| --- | --- |
| `confirm-prereg` | Annotated tag (object `d32e399…`, 2026-10-13 12:33:47 UTC) on `9082566`; HEAD = `9082566` |
| Harness `wp9-tag` | `repro/wp9-tag.json`: `head` `cbf5b78…`, `frozen_paths_dirty` false, `all_pass` true, 11:55:52–12:32:33 UTC on 13 October |
| `git diff --stat cbf5b78 9082566` | 8 files, not the 3 described on 13 October (below). Accepted by the author |
| `git status` | 14 untracked entries (below); clean after listing them in `.git/info/exclude` |
| Tag bundle | `/out/sigphi-experiment-20261013T123347Z.bundle` missing (below); new bundle made and verified |

**The tag commit's 8 files.** `CODE_MANIFEST.sha256`, `LOG.md`, `repro/tag-preflight.json` (as described), plus four
run records (`repro/wp9-tag.json`, `repro/wp9-dryrun.json`, `repro/wp9-dryrun-cbf5b78-run1.json`,
`repro/wp9-dryrun-fccca09.json`) and `results/confirm/tools/dryrun_a10.py` (+7 −2: the dry-run driver's B2 timing
tolerance, disclosed in the commit message and LOG.md). Nothing under `bin/`, `ktlib/`, `node/`, `config/` or
`infra/` differs between `cbf5b78` and `9082566`, so the 35 manifest files are those of `cbf5b78`. The passing dry
run (run 2, `repro/wp9-dryrun.json`) used the driver as committed with the tag, not the one at `cbf5b78`.

**Untracked files.** The kill-test raw data unpacked on 10 October for EXPLORE-05, never committed by design (file
times 2026-10-10 16:06–16:17, about 2 GB). Left in place; the 14 paths are listed, without wildcards, in the local
`.git/info/exclude` (not committed) so that daily checks show only new changes:

- `killtest/results/killtest/MANIFEST.sha256`
- `killtest/results/killtest/c0/`
- `killtest/results/killtest/cassandra/`
- `killtest/results/killtest/explore/tables/q5_corr.csv`
- `killtest/results/killtest/explore/tables/q5_corr_summary.csv`
- `killtest/results/killtest/explore/tables/q5_jolokia.csv`
- `killtest/results/killtest/explore/tables/q5_raw.csv.gz`
- `killtest/results/killtest/explore/tables/q5_truth.csv`
- `killtest/results/killtest/explore/tables/q5_truth_runs.csv`
- `killtest/results/killtest/explore/tables/residuals.csv.gz`
- `killtest/results/killtest/explore/tables/state.csv.gz`
- `killtest/results/killtest/faults/`
- `killtest/results/killtest/loadgen/`
- `killtest/results/killtest/runner/`

**The tag's backup bundle.** `/out` held `terraform.tfstate.20261013T123347Z` but not
`sigphi-experiment-20261013T123347Z.bundle`; `backup.sh` writes and verifies the bundle before copying the state, so
the bundle existed at 12:33 on 13 October. `/out` was last modified at 13:02 UTC that day. The author had been asked
to copy the 12:33 bundle to `E:\Sig-XP Backup` and probably moved it instead. The newest bundle left in `/out` was
`20261013T020810Z`, from before the tag. The author found the 12:33 bundle on E: and copied it back into `/out`
this morning; checked at 11:15 UTC: file time 2026-10-13 12:33:48 (unchanged), `git bundle verify` → "is okay",
`list-heads` → `9082566… refs/heads/main`, `d32e399… refs/tags/confirm-prereg` (equal to the local tag object);
SHA-256 `ce7a1a68…8c00c1a63d`.

New backup, 11:07:51 UTC (`bash tools/backup.sh`):

- `/out/sigphi-experiment-20261016T110751Z.bundle`: 69 commits; tags `confirm-prereg killtest-final
  killtest-prereg`; `git bundle verify` → "is okay", "records a complete history"; `list-heads` →
  `9082566… refs/heads/main`, `d32e399… refs/tags/confirm-prereg` (equal to the local tag object); SHA-256
  `876fa206…480de88d`.
- `/out/terraform.tfstate.20261016T110751Z`; confirm state: none yet.

## kt preflight (11:08:25 UTC)

`bin/kt preflight --public-ip <laptop IP> --token-expires 2026-12-15 --test-end 2026-10-28` (record:
`repro/day1-preflight.json`): **PASS P1–P11**, exit 0.

- **P8, public IP inside `ssh_allow_cidrs`: PASS** (1 range; the IP is inside it). The range in `confirm.tfvars`
  is the /21 that held from 5 October (A10 9.7). The IP and range are not written here, as in the tool's output.
- **P9, token valid past the test: PASS.** New DigitalOcean token made today, as A10 9.7 asks; expiry 2026-12-15,
  must outlast 2026-10-28 (the test end, which covers a start at 21:00 UTC today or tomorrow).
- The old token's panel said "expires in 2 months", not "around 1 November" as A10 9.7 says.
- P1 (90 values equal A10), P2 (35 manifest files match the tree), P3–P7, P10, P11 (dry run on this code, 15 checks):
  PASS.

## DigitalOcean account (`tools/do-check.sh 10.131.0.0/20`, author's window, about 11:13 UTC)

- PASS account active.
- PASS droplet limit 25, 1 running: room for 24 (8 needed).
- WARN droplets running: one s-1vcpu-2gb droplet in blr1, untagged. It is the author's own, unrelated to the test,
  and stays up (name not recorded here). It is not in the test's region (fra1) or VPC, and not part of its cost.
- PASS the confirm VPC range 10.131.0.0/20 overlaps no existing VPC (seven default VPCs, 10.104–10.124.0.0/20;
  fra1's is 10.114.0.0/20).
- NOTE billing alerts are not in the API ($80 alert: the control panel).

## Start day

Author's decision (about 11:15 UTC): the schedule starts at **21:00 UTC today, 2026-10-16**. If trouble means day 1
cannot finish calmly by then, the start moves to 21:00 UTC on 17 October rather than rushing any step.

## Plan (author's window, about 11:20 UTC; OpenTofu)

`terraform -chdir=infra/terraform-confirm plan -var-file=confirm.tfvars -out=confirm.plan`: **14 to add, 0 to change,
0 to destroy** — 8 droplets, the VPC `sigphi-confirm-fra1` (10.131.0.0/20), the firewall, the project, and three
local files (`config/hosts-confirm.json`, `infra/ansible/confirm-inventory.ini`, `infra/ssh_config_confirm`).

| Droplets | Size | $/h each (outputs table) | A10 section 7 |
| --- | --- | --- | --- |
| d01–d06 (6) | c2-2vcpu-4gb | 0.07 | 6 × c2-2vcpu-4gb, 0.0700 |
| w1 (1) | s-4vcpu-8gb | 0.0714 | s-4vcpu-8gb, 0.0714 |
| c0 (1) | s-1vcpu-2gb | 0.0179 | s-1vcpu-2gb, 0.0179 |
| **8** | | **`hourly_cost_usd` = 0.5093** | **8, 0.509** |

All in fra1, image ubuntu-24-04-x64, tag `sigphi-confirm`; SSH only from the /21 of A10 9.7, all ports inside the
VPC. Matches A10 section 7. The plan's rates are the configuration's list-price table (`outputs.tf`, `local.price`);
DigitalOcean's own `price_hourly` is known only after the apply and is checked then.

## Apply in fra1: failed partway (author's go about 11:22 UTC; apply 11:20:45–)

Author's go: "Go for the apply: 8 droplets, $0.5093/h, as listed." The apply created the VPC `sigphi-confirm-fra1`
(11:20:45) and w1 and c0 (11:20:46); all six of d01–d06 failed with "422 … Size is not available in this region"
(c2-2vcpu-4gb in fra1). The firewall and the project were not created. The plan file was already deleted (checked).

Local state afterwards (serial 2): c0 s-1vcpu-2gb, `price_hourly` 0.01786; w1 s-4vcpu-8gb, 0.07143; the VPC. So
**$0.0893/h from 11:20:46** until they are replaced. w1 and c0 are not configured and have no firewall (SSH by key
only); they are left for the new plan to replace, not destroyed separately (author).

Author's read-only availability check (second window): c2-2vcpu-4gb offered in lon1, nyc1 and sfo2 (0.06994 $/h),
not fra1. In fra1 the only 2-vCPU, 4 GB sizes with ≥ 50 GB are Basic (s-2vcpu-4gb 0.03571; -amd and -intel 0.04167;
-120gb-intel 0.04762), which A10 section 7 rules out. In lon1: c2-2vcpu-4gb 0.06994, s-4vcpu-8gb 0.07143,
s-1vcpu-2gb 0.01786, c-4 0.125 $/h.

**Deviation (agreed by the author): the testbed moves to lon1.** Only `infra/terraform-confirm` changes (`variables.tf`
default, `confirm.tfvars.example`, the local `confirm.tfvars`); `config/confirm.yaml` keeps `region: fra1`,
superseded by the entry in `AMENDMENT_A10.md` "Deviations", 16 October 2026, so the code manifest and the tag stay
unchanged. Sizes, counts, prices, the VPC range and every analysis setting are unchanged. The kill test's dedicated
nodes logged "Intel(R) Xeon(R) Platinum 8168 CPU @ 2.70GHz" (`results/killtest/raw/d01–d03`, `platform.model`); each
lon1 node's model is recorded here after provisioning.

Committed as `ff69e99` (11:36 UTC). Then: `code_manifest.py --check` → matches (no change under `bin/ ktlib/ node/
config/` since `confirm-prereg`); `kt preflight` (same IP and dates; `repro/day1-preflight-lon1.json`) → PASS P1–P11,
code hash `1ebcb8d5…`, the same as this morning's; `backup.sh` 11:36:32 → `/out/sigphi-experiment-20261016T113632Z.bundle`
verified (main `ff69e99`, tag object `d32e399…`), plus `terraform-confirm.tfstate.20261016T113632Z` (the partial
fra1 state).

## Plan in lon1 (author's window, saved 11:38:42 UTC)

**14 to add, 0 to change, 3 to destroy.** Destroyed and recreated: c0, w1 (`region "fra1" -> "lon1"`, forces
replacement; sizes unchanged and hidden; memory 2048/8192, vcpus 1/4) and the VPC (`sigphi-confirm-fra1` →
`sigphi-confirm-lon1`, range unchanged). Created: d01–d06 c2-2vcpu-4gb in lon1, the firewall (SSH only from the /21,
all ports inside 10.131.0.0/20), the project and the three local files. The `droplets` and `hourly_cost_usd`
outputs are unchanged and so not listed; local state holds them: 6 × c2-2vcpu-4gb 0.07, w1 s-4vcpu-8gb 0.0714,
c0 s-1vcpu-2gb 0.0179, **0.5093 $/h**. Matches A10 section 7 and the deviation entry; also checked by the author's
supervisor. Author's go: "this is my go for the apply: 8 droplets in lon1, about $0.509/h."

## Apply in lon1: complete (author's window)

`Apply complete! Resources: 14 added, 0 changed, 3 destroyed.` The fra1 w1 and c0 were destroyed after 21–22 s and
the fra1 VPC after 5 s (no "VPC with members" error); the lon1 VPC was created at 11:42:50 and **all eight droplets at
11:42:51 UTC** (the cost of the test runs from here), the firewall and project at 11:43:24. The plan file was deleted
by the author ("plan file gone") and checked here.

From local state: every droplet in lon1 and active; d01–d06 c2-2vcpu-4gb (2 vCPU, 4096 MB, 50 GB) at 0.06994 $/h,
w1 s-4vcpu-8gb (4, 8192, 160 GB) at 0.07143, c0 s-1vcpu-2gb (1, 2048, 50 GB) at 0.01786: **DigitalOcean's
`price_hourly` sum 0.50893 $/h** (the configuration's table: 0.5093). VPC `sigphi-confirm-lon1` 10.131.0.0/20; the
firewall covers all 8 droplets. Private addresses 10.131.0.2–.9. Written: `config/hosts-confirm.json`,
`infra/ansible/confirm-inventory.ini`, `infra/ssh_config_confirm`.

The fra1 droplets ran 11:20:46 to about 11:42:30 at 0.0893 $/h, about $0.03.

Backup 11:44:22: `/out/sigphi-experiment-20261016T114422Z.bundle` (verified) and
`/out/terraform-confirm.tfstate.20261016T114422Z`, the state with the eight lon1 droplets.

## Ansible `confirm.yml` (author's window; log `~/confirm-ansible-day1.log`, ended 12:17 UTC)

Syntax check passed (author). Full run: PLAY RECAP failed=0, unreachable=0 on all 8 hosts (c0 ok=43, w1 ok=53, each
d0x ok=107). The final "Checks" play passed: "kt-dedicated d01,d02,d03,d04,d05,d06, 6 x UN; swap off", "Time synced,
Jolokia on, SIG-φ agent off, commitlog capped, collectors answering". Notes from the log: c0's chrony was not yet
synchronised at the base play (waitsync rc=1) but passed the final time-sync check; the SIG-φ detector jar is absent,
as intended (no SIG-φ agent in the kill test or here); one Ansible deprecation warning.

Read-only checks on the nodes (12:20 UTC, ssh with `infra/ssh_config_confirm`):

- **Loop file:** on each of d01–d06, `/dev/loop0` → `/var/lib/cassandra-backing.img`, **25G**, direct I/O on (DIO 1);
  dm table `cass-delay: 0 52428800 delay 7:0 0 0` (25 GiB, 0 ms); `/var/lib/cassandra` on `/dev/mapper/cass-delay`,
  24.4G, 0% used. Root disk 48G, 12% used.
- **Swap:** no swap device on any node. **fstrim.timer:** masked on every node (`systemctl` shows the unit as
  "failed (Result: resources)", the state left by masking; it cannot fire).
- **Clocks:** System time within 0.00026 s and Last offset within 0.0006 s on d01–d06 and c0; w1 Last offset
  0.0030 s (all below 0.005 s).
- **CPU models** (`/proc/cpuinfo`, the same source as the collector's `platform.model`), 2 vCPU each:

| Node | CPU model |
| --- | --- |
| d01 | Intel(R) Xeon(R) Platinum 8168 CPU @ 2.70GHz (as in the kill test's fra1 d01–d03) |
| d02 | Intel(R) Xeon(R) Platinum 8280 CPU @ 2.70GHz |
| d03 | Intel(R) Xeon(R) Platinum 8358 CPU @ 2.60GHz |
| d04 | Intel(R) Xeon(R) Platinum 8358 CPU @ 2.60GHz |
| d05 | Intel(R) Xeon(R) Platinum 8280 CPU @ 2.70GHz |
| d06 | Intel(R) Xeon(R) Platinum 8358 CPU @ 2.60GHz |

  w1 (4 vCPU) and c0 (1 vCPU): "DO-Regular". Three CPU generations across the six nodes (8168 Skylake, 8280 Cascade
  Lake, 8358 Ice Lake); the kill test's dedicated nodes were all 8168.

## kt-probe static (c0, about 12:25 UTC, before the populate)

`kt-probe static --hosts /opt/sigphi/killtest/hosts.json --arm dedicated` → exit 0,
`/opt/sigphi/results/confirm/probe-dedicated-static.json`. No FAIL. PASS on every node: thread names, run_delay,
Jolokia bulk read, data-disk budget, root-disk budget (projected 63% of 51 GB with the loop file at its full 26.8 GB),
collector overhead 0.0018–0.0032 vCPU. Information only: kernel 6.8.0-142-generic on all six; disk_access_mode not
found; the replication-factor and work-per-operation checks wait for the populate and the calibration.

**Author's decision (about 12:27 UTC): the CPU mix is accepted.** It is an observation, not a deviation (A10 sets no
hardware-uniformity rule). The report lists each node's CPU model beside its results. If any node's CPU model changes
during the test (a live migration), that day's notes flag it.

## Populate (w1, detached unit `kt-populate`, started 12:28:35 UTC)

`systemd-run --unit=kt-populate /usr/local/bin/kt-runner populate --arm dedicated --hosts /opt/sigphi/killtest/hosts.json`
(the wrapper exports `KT_CONFIG=…/confirm.yaml`). Command, as in the dry run: `cassandra-stress write n=5000000
cl=QUORUM no-warmup -schema 'replication(factor=3)' -pop seq=1..5000000 -rate threads=128 -col 'n=fixed(1)'
'size=fixed(1024)' -errors ignore` against all six private addresses.

Ended **12:33:37 UTC**: rc=0 in 302 s (`populate.jsonl` on w1). From `/var/lib/sigphi-kt/runner/dedicated/populate.out`:
5,000,000 partitions, **0 errors**, 17,761 op/s, operation time 00:04:41, write latency mean 7.2 / p95 17.4 / p99
56.1 / max 621.8 ms. At 12:34 (Jolokia, `Compaction PendingTasks`): 1–2 pending per node; data 2.7–3.3 GB per node.

**No settling rule before the start** (author's correction, about 12:35): A10 section 2, row 3 replaces the kill
test's "major compaction and 2 h of settling" with "No major compaction; a 48-h burn-in before training". The kill
test's `README.md:145` ("at least 2 h after the populate") is superseded by it; `kt-runner` enforces no settle. The
21:00 UTC start does not depend on when the populate or its compactions end. Pending compactions must still reach 0
before the calibration, so capacity is not measured during compaction.

**Pending compactions 0 on all six nodes at 12:36:00 UTC** (Jolokia, polled every 30 s). keyspace1 2.5–2.6 GB per
node; data file system 14–15% used.

## kt-probe static after the populate (about 12:38 UTC)

Exit 0, 36 PASS, no FAIL. Data-disk budget projected 52–54% (data 2.57–2.70 GB per node; A10's rule: at most 60%),
root disk projected 63% of 51 GB (now 30–31%). Work per operation waits for the calibration.

**Replication factor: kt-probe's check could not run** ("no output (dry run or cqlsh missing)"). cqlsh of Cassandra
4.1.9 fails on the nodes' Python 3.12.3, as in the kill test (`results/killtest/DAY1.md`): `ModuleNotFoundError: No
module named 'six.moves'`. Cause, read on w1 (same tarball): cqlsh.py puts the bundled
`/opt/cassandra/lib/six-1.12.0-py2.py3-none-any.zip` ahead of the system's six 1.16.0, and six 1.12 does not import
on Python 3.12; the bundled driver 3.25 also needs `asyncore`, which Python 3.12 removed (`python3-pyasyncore` is in
Ubuntu's archive, not installed). Checked with nodetool instead (allowed on day 1): `nodetool describering keyspace1`
on d01 lists **3 endpoints for each of the 192 ranges**; `getendpoints keyspace1 standard1 4f4f4f4f` → 10.131.0.4,
10.131.0.2, 10.131.0.9. RF 3 confirmed.

**Consequence for A10 9.5:** `kt-sync --captures` takes `system.compaction_history` with the same cqlsh
(`bin/kt-sync:67–73`), so as things stand every daily capture would fail (it writes a warning and goes on). Raised
with the author before going on.

## cqlsh fix: two environment steps (author's go "Go for option A", about 13:05 UTC)

Option A of three (A: fix the nodes' environment; B: Jolokia in `kt-sync`, a code change; C: leave the capture
missing). Done in the author's order: w1 first, then the hosts that run cqlsh for `kt-sync --captures` and
`kt-probe static`. Both run cqlsh on the Cassandra nodes themselves (`bin/kt-sync:67–73`, `bin/kt-probe:108–109`),
so those are d01–d06. c0 does not run cqlsh.

On each of w1 (13:07:51 UTC), then d01–d06 (about 13:09), as root:

```
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3-pyasyncore
L=$(readlink -f /opt/cassandra/lib)        # /opt/dist/apache-cassandra-4.1.9/lib
mkdir -p $L/cqlsh-disabled && mv $L/six-1.12.0-py2.py3-none-any.zip $L/cqlsh-disabled/
```

- **Package:** `python3-pyasyncore 1.0.2-2` ("asyncore for Python 3.12 onwards"), the only package installed. Each
  host's `/var/log/apt/history.log` shows `Commandline: apt-get install -y --no-install-recommends
  python3-pyasyncore` and `Install: python3-pyasyncore:amd64 (1.0.2-2)`, nothing else.
- **The zip:** moved, not deleted, to `/opt/dist/apache-cassandra-4.1.9/lib/cqlsh-disabled/six-1.12.0-py2.py3-none-any.zip`
  (10,586 bytes, owner cassandra). cqlsh now uses the system's six 1.16.0 (`/usr/lib/python3/dist-packages`). The
  zip is read only by cqlsh.py, never by Cassandra's JVM, and Cassandra was not restarted.
- **Tests:**
  - w1 → d01: `DESCRIBE KEYSPACE keyspace1` → `replication = {'class': 'SimpleStrategy', 'replication_factor': '3'}`.
  - w1 → d01: kt-sync's exact `COPY system.compaction_history (id, keyspace_name, columnfamily_name, compacted_at,
    bytes_in, bytes_out) TO STDOUT WITH HEADER = true` → rc 0, header plus 14 rows.
  - Each of d01–d06 on its own address: `DESCRIBE` → RF 3.
- **End to end, marking no day synced:** on c0 at 13:10, `kt-sync --config /opt/sigphi/killtest/config/confirm.yaml
  --hosts /opt/sigphi/killtest/hosts.json --dest /tmp/kt-sync-captest-131002 --captures`. kt-sync keeps no "synced"
  record; it only copies into `--dest`. This was a scratch folder, without `--day-end`, so nothing went to
  `/opt/sigphi/results/confirm`. Result: rc 0, no capture warning; `compaction_history-d0x-20261016T131008.csv` on
  all six nodes (13–14 rows each, the expected header), `df-d0x.jsonl` written. The laptop's
  `ktlib.analysis.a10.disk_use` read the six files into compaction records (node, compacted_at, bytes in/out). The
  scratch folder on c0 and the test files on w1 were then removed.
- **kt-probe static again** (13:12): exit 0, 37 PASS, 0 FAIL; **`[PASS] keyspace1 has replication factor 3`**. Its
  detail text is blank because the probe prints the second line of the `DESCRIBE` output, which is empty; cosmetic.

Recorded as a dated note under "Deviations" in `AMENDMENT_A10.md` (16 October 2026, cqlsh). The code, the manifest
and A10 9.5's method are unchanged.

## Still to do on day 1

`kt-probe fio`; the calibration; then the remaining probes.
