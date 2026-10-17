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

Committed as `c59a14a` (13:11); manifest check: matches; backup `/out/sigphi-experiment-20261016T131144Z.bundle`
verified.

## kt-probe fio (c0, detached unit `kt-probe-fio`, 13:12:00–13:24:56 UTC, quiet disks, before calibration)

All PASS on every node; `/opt/sigphi/results/confirm/probe-dedicated-fio.json`. The dm-delay was put back to 0 after
each node.

| Node | CPU | IOPS (co-tenant's disk, written as KT_DISK_IOPS) | QD1 latency 0 → 1 ms | Added delay | Loop direct I/O | Co-tenant on dm-0's disk (A6) |
| --- | --- | --- | --- | --- | --- | --- |
| d01 | 8168 | 9,905 | 396 → 1,141 µs | 0.745 ms | loop0 dio=1 | yes (vda) |
| d02 | 8280 | 35,128 | 120 → 993 µs | 0.873 ms | loop0 dio=1 | yes (vda) |
| d03 | 8358 | 33,779 | 117 → 994 µs | 0.876 ms | loop0 dio=1 | yes (vda) |
| d04 | 8358 | 33,172 | 117 → 993 µs | 0.876 ms | loop0 dio=1 | yes (vda) |
| d05 | 8280 | 36,960 | 103 → 994 µs | 0.890 ms | loop0 dio=1 | yes (vda) |
| d06 | 8358 | 32,776 | 120 → 992 µs | 0.872 ms | loop0 dio=1 | yes (vda) |

Kernel 6.8.0-142-generic on all six. **d01's disk is slower:** about 3.5× fewer IOPS and 3× the QD1 latency of the
other five, on the same node that has the oldest CPU. d01 is not a disk-contention target (those are d04 and d05,
`config/confirm.yaml` episodes), so its KT_DISK_IOPS sizes no fault. d01 does carry the network and CPU faults. Its
slower disk may also set the cluster's capacity in the calibration. The real added delay of dm-delay at 1 ms
nominal is 0.75–0.89 ms (A10 section 7: "real delay measured on day 1").

## Calibration (w1, detached unit `kt-calibrate`, started 13:26:05 UTC)

- **Dry run first** (13:25): the commands were right (`mixed ratio(write=1,read=3)`, `gaussian(1..5000000,1.5)`, QUORUM,
  512 threads, the extended ladder). But the dry run **wrote its synthetic results to the real paths**:
  `/var/lib/sigphi-kt/capacity-dedicated.json` (holds of 3,500–5,000 op/s, p99 12.0 ms) and 72-byte placeholder files
  `calibration/dedicated/cal-*.out`. Both were renamed before the real run, so that a failed calibration cannot
  leave a synthetic capacity file behind. They are now
  `/var/lib/sigphi-kt/DRYRUN-not-a-result-capacity-dedicated-20261016T132526.json` and
  `/var/lib/sigphi-kt/DRYRUN-not-a-result-calibration-dedicated-20261016T132526/`. kt-sync had not copied them to c0.
- **Real run:** `systemd-run --unit=kt-calibrate /usr/local/bin/kt-calibrate --arm dedicated --hosts
  /opt/sigphi/killtest/hosts.json`, with no restart on failure.
- **w1 CPU for A10's c-4 rule** ("if its CPU passes 0.70 at the calibrated 95% step"): kt-calibrate does not record
  it. A sampler unit `kt-cal-cpu` on w1 appends w1's aggregate `/proc/stat` line every 10 s to
  `/var/lib/sigphi-kt/cal-w1-procstat.txt` and exits when kt-calibrate ends. The busy fraction over the 95% step is
  computed as kt-runner's guard does (`bin/kt-runner` `cpu_busy`: 1 − (idle + iowait) / total, steal counted as busy).

**Calibrated: exit 0 at 14:26:29 UTC** (`Result=success`; `/var/lib/sigphi-kt/capacity-dedicated.json` on w1, 4,399
bytes; 1 h 0 min). From the capacity file:

- **S** (5-minute saturation) = 13,064 op/s (`saturation_ops` 13063.7).
- **Holds:** 70% of S (9,145/s) sustained, achieved 9,145.2, p99 75.7 ms, compactions stable; 80% of S (10,451/s) not
  sustained, p99 117.6 ms (limit 100 ms), compactions rising.
- **100% = 9,145 client op/s** (`client_ops_100` 9144.59), 70% of S.
- **Work per client op:** 3.250 / 3.248 / 3.261 at 5 / 20 / 95%, spread 0.004 (rule ≤ 0.10). The 95% step achieved
  8,685 op/s.
- **x100 per node:**

| d01 | d02 | d03 | d04 | d05 | d06 |
| --- | --- | --- | --- | --- | --- |
| 3,033 | 5,203 | 6,063 | 4,805 | 5,369 | 5,125 |

  d01 (slowest disk, oldest CPU) does about half of d03's work, at a similar share of client requests (1,256 vs
  1,618 /s at 95%).
- **Hotspot level 20%** (`hotspot_pct`), the lowest candidate. The rule is coordinator work at most 0.9 × its work at
  95% load. The reference 2,881.1 is d01's work at 95%, so the level was measured on d01 as coordinator; the limit
  is 2,593. Coordinator work: 60% 6,170, 50% 5,138, 40% 4,109, 30% 3,071 (all no); **20% 2,053 (ok)**, p99 25.3 ms,
  compactions stable.
- **w1 CPU, A10's c-4 rule:** busy over the 95% step (13:57:55–14:00:45, the first 10 s skipped, as kt-runner's
  achieved rate does) **0.445**, steal 0.019, **below 0.70: no resize**. For reference: 5% step 0.070, 20% step 0.172,
  hotspot 20% 0.171; the highest 10-s value of the run was 0.876 at 13:41:33, during the holds. Sampler file:
  `/var/lib/sigphi-kt/cal-w1-procstat.txt` on w1 (357 samples, 13:27:01–14:26:28), copied to the laptop scratchpad
  for the computation.

## kt-sync: the destination trap, and the daily sync command

`kt-sync`'s default destination is the kill test's `/opt/sigphi/results/killtest` (`bin/kt-sync`, `DEST=`), and the
c0 wrapper sets only `KT_CONFIG`. It is the same kind of trap as the missing config the build caught. Every sync of
the confirmatory test passes `--dest` explicitly. **Daily sync, run from the laptop in `killtest/` after day N's 21:00
UTC boundary** (D = the boundary that ends day N, e.g. day 2 ends 2026-10-17 21:00):

```
ssh -F infra/ssh_config_confirm c0 'kt-sync --config /opt/sigphi/killtest/config/confirm.yaml --hosts /opt/sigphi/killtest/hosts.json --dest /opt/sigphi/results/confirm --day-end $(date -u -d "2026-10-17 21:00" +%s) --captures; test -e /opt/sigphi/results/killtest && echo "KILL-TEST FOLDER EXISTS ON c0: STOP" || echo "kill-test folder absent on c0: OK"'
```

`--day-end` makes it exit 3 and copy nothing if any node's last hourly file of the day has not closed (A10 9.5); then
it is re-run later. **After every sync, two checks that nothing landed in the kill test's results:**

- on c0: `/opt/sigphi/results/killtest` must not exist (it did not at 14:30 UTC today; `/opt/sigphi/results/` holds
  only `confirm/`);
- on the laptop: `find results/killtest -newermt '2026-10-16 00:00' | wc -l` must stay 0. `git status` cannot show
  it, because `results/killtest/raw/` is git-ignored. It was 0 at 14:30 UTC.

Today's sync after the calibration (14:27) used `--dest /opt/sigphi/results/confirm`: 18 raw files, the capacity file;
no kill-test folder on c0.

## kt-probe faults, round 1 (c0, detached unit `kt-probe-faults`, 14:28:34–14:57 UTC; target d02, 20% hold from w1)

**6 PASS, 1 FAIL; unit exit 1.** `/opt/sigphi/results/confirm/probe-dedicated-faults.json`.

| Check | Result | Values |
| --- | --- | --- |
| CPU burn moves run-queue wait per request (field 3) | PASS | 230,131 → 642,185 ns/req |
| dm-delay 1 ms moves latency per I/O (field 7) | PASS | 0.275 → 1.025 ms/IO |
| netem 1 ms moves link RTT (monitor side) | PASS | 0.294 → 1.224 ms |
| Memory hog moves major faults per request (field 5) | PASS | 0.139 → 0.527 /req |
| Memory hog leaves run-queue wait unchanged (field 3, within 30%) | **FAIL** | 275,130 → 374,922 ns/req (+36%) |
| Page cache stays near 300 MB during the hog | PASS | Cached 530–568 MB |
| Disk reads per client read ≥ 0.2 | PASS | 1.585 |

Faults on d02 (its journal): cpu, ddelay 14:37:40–14:39:42, net 14:42:44–14:44:46, mem (stress-ng, 1,592 MB locked)
14:50:48–14:55:49. **Revert clean:** `kt-fault.sh status` on d02: cpu, mem and disk units inactive, qdisc fq_codel
(default), dm-delay 0 ms, no fio file.

**The FAIL, diagnosed** (day-1 collector records through kt-probe's own `window`/`per`/`thr_wait`/`work`/`majflt`;
baseline 14:45:48–14:50:48, hog 14:51:08–14:55:49, the probe's own windows):

| Node | Field 3 per request | Change | Steal | Major faults/s |
| --- | --- | --- | --- | --- |
| d01 | 322,289 → 333,372 | +3% | 0.03% → 0.03% | 200 → 184 |
| **d02** | **275,130 → 372,124** | **+35%** | 0.06% → 0.07% | **114 → 454** |
| d03 | 187,403 → 209,260 | +12% | 0.01% → 0.01% | 350 → 414 |
| d04 | 191,257 → 199,550 | +4% | 0.05% → 0.04% | 357 → 410 |
| d05 | 208,477 → 210,343 | +1% | 0.01% → 0.01% | 351 → 352 |
| d06 | 200,981 → 228,959 | +14% | 0.01% → 0.01% | 363 → 391 |

Unlike the kill test's shared-arm failure (CPU steal across the arm), steal is negligible everywhere and the peers
moved +1% to +14%: the rise is d02's own. On d02, CPU busy went 0.227 → 0.264 and iowait 1.2% → 5.3%, with major
faults ×4. The hog's reclaim and page-in I/O made Cassandra's threads wait for the 2 vCPUs. That looks like a real
side effect of the memory fault on this node, not noise. (The kill test's dedicated arm, all 8168, passed at +16%
after its compaction.) Raised with the author.

**Found while checking the cleanup:** the probe's `pkill -TERM -f 'kt-runner hold --arm dedicated'` did not stop
the hold. The confirm command line is `kt-runner --config /opt/sigphi/killtest/config/confirm.yaml hold --arm
dedicated …`, so the pattern does not match. The hold ran to its own end (1,740 s, about 14:57:34). The same pattern
is in `bin/kt-faults:178` (`stop_load`, after every fault-day episode) and `:295` (revert-all), and in
`bin/kt-probe:210, 311`. On day 11 each episode's hold lasts `stress_settle_s + gate_timeout_s + baseline_s +
fault_s + recovery + 120` (`bin/kt-faults`). When the gate passes early, the hold would outlive its episode by up to
about 17 minutes and overlap the next episode's load. In the kill test the pattern matched, because no `--config`
was passed. Raised with the author (frozen code: a fix is a deviation).

## Start moved to 2026-10-17 21:00 UTC (author, 20:41 UTC)

At 20:41 UTC the fault-probe FAIL and the hold-stop bug (both above) were still open, the contention probe (about
1 h) had not run, and the pattern fix could not be made and checked before 21:00. As agreed in the morning ("If trouble
means day 1 can't finish calmly by 21:00 UTC, we move the start to tomorrow's 21:00 UTC rather than rush"), the author
moved the **schedule start to 2026-10-17 21:00:00 UTC**. Nothing was started tonight. The droplets stay up (about
$0.51/h, so one more day costs about $12). Every later date moves by one day: day 2 runs 17→18 Oct and day 10 ends
2026-10-26 21:00; day 11 (faults) runs 26→27 Oct. That is still before the token expiry and the 2026-10-28 test end
checked in preflight.

**Nothing armed for tonight** (20:44 UTC, all eight droplets): no `kt-runner`, `kt-probe` or `kt-faults` process,
no `kt-*` unit except the round-1 `kt-probe-faults` (failed, kept for its record) on c0, no kt or transient timers,
no at or cron jobs. The six `kt-collector` units run, as intended.

**Author's decisions (20:41 UTC):**

1. Memory-hog FAIL: re-run the fault probes once, unchanged, on the morning of 17 Oct. If the FAIL repeats, it is
   recorded as a property of this hardware (the kill test's day 8 also saw the memory hog raise field 3 at high load)
   and noted in the attribution report. Round 1's result is kept (`probe-dedicated-faults.json`, renamed
   `.round1.json` before the re-run, as in the kill test).
2. Hold-stop bug: fixed on 17 Oct, before the start, so the fix predates all data: first a search of every
   process-matching pattern in `bin/`, `ktlib/` and `node/`, then a pattern fix, a test, a new manifest, the dry run
   and the R0–R5 harness, preflight, and a Deviations entry shown to the author before the commit. The author runs the
   Ansible update for c0 and any other host that runs the changed scripts.
3. The contention probe runs after the fault-probe re-run. Both probes run on the droplets with the code as deployed
   now, while the fix and its checks run on the laptop. The fixed code is deployed only after both probes have
   finished.

**Pattern search (20:47 UTC, read-only):** every `pkill`, `pgrep`, `kill`, signal, `ps`, `pidof` and cmdline use in
`bin/`, `ktlib/` and `node/`:

| Site | What it matches | Same assumption? |
| --- | --- | --- |
| `bin/kt-faults:178` (`stop_load`) | `pkill -TERM -f 'kt-runner hold --arm {arm}'` | **yes** (the hold is started with `kt-runner{cfg_arg} hold`, `:158`) |
| `bin/kt-faults:295` (revert-all) | the same pattern | **yes** |
| `bin/kt-probe:210` (faults probe cleanup) | the same pattern | **yes** (hold started `:201` with `runner_cfg_arg`) |
| `bin/kt-probe:311` (contention probe cleanup) | the same pattern | **yes** (hold started `:298`) |
| `bin/kt-runner:164` | `p.kill()` on its own cassandra-stress child (Popen handle) | no |
| `bin/kt-runner:187–188`, `kt-probe:212–213, 313–314`, `kt-faults:328–329`, `node/kt_collector.py:787–788` | signal handlers in the process itself | no |
| `node/kt-fault.sh:25, 44, 51` | systemd unit names (`kt-fault-<name>`, `kt-revert-<name>.timer`) | no |
| `bin/kt-health:65` | runs `{base}/bin/kt-runner status --arm {arm}` on the load generator without `--config` (not the wrapper), so kt-runner loads `config/killtest.yaml` | related, but harmless: both configs have `paths.data: /var/lib/sigphi-kt`, an arm named `dedicated` and `achieved_min_step: 0.98`, so it reads the confirm runner's folder and STOP file |

No other process matching. So four sites have the bug, and all are the same string.

## End of day 1 (20:45–21:00 UTC)

- **kt-sync** on c0 at 20:45:54 with `--config …/confirm.yaml --hosts … --dest /opt/sigphi/results/confirm
  --captures` (no `--day-end`: day 1 is not a schedule day): rc 0, 54 raw files, 1 step log, the six
  `compaction_history` captures and `df` captures. **Kill-test checks:** `/opt/sigphi/results/killtest` absent on
  c0; on the laptop `find results/killtest -newermt '2026-10-16 00:00' | wc -l` = 0.
- **rsync to the laptop:** `rsync -a -e "ssh -F infra/ssh_config_confirm" c0:/opt/sigphi/results/confirm/
  results/confirm/` (raw 41 MB; the capacity file, fio, the three probe results including round 1 of the faults
  probe, the captures, runner logs). `.gitignore` now ignores `results/confirm/raw/` and
  `results/confirm/work*/{intervals,links}/`, as it does for the kill test (raw data is archived, never committed).
- **Addresses:** `results/confirm/hosts.json`, a copy of `config/hosts-confirm.json` (git-ignored, written by
  Terraform, deleted at teardown). It has the same content as c0's `/opt/sigphi/killtest/hosts.json`.
- **CPU models at 20:47:** unchanged (d01 8168; d02, d05 8280; d03, d04, d06 8358).

## For 17 Oct (before 21:00 UTC)

1. Fault probes round 2 (c0; `systemctl reset-failed kt-probe-faults` and rename round 1 first); then the contention
   probe (about 1 h). In parallel on the laptop: the hold-stop fix and its checks, with no deploy until both probes
   are done.
2. Deviations entry shown to the author, commit, then the author's Ansible update (`--tags kt`) for c0 and any other
   host that runs the changed scripts. Preflight against the new manifest.
3. kt-sync with `--dest` and both kill-test checks; `tools/backup.sh`.
4. The runner unit's full command line shown to the author before it is armed for 2026-10-17 21:00:00 UTC.

# Day 1 continued — 2026-10-17 (start 21:00 UTC today)

Author's additions this morning: (1) `bin/kt-health:65` stays as it is, recorded as a known quirk; (2) the deploy is
`--tags kt` to both c0 and w1; (3) captured CSVs stored byte for byte; (4) three things shown before the runner is armed.

## Known quirk: `kt-health` calls `kt-runner status` without `--config`

`bin/kt-health:65` runs `{base}/bin/kt-runner status --arm {arm}` on the load generator directly (not the
`KT_CONFIG` wrapper), so that call loads `config/killtest.yaml`. Left unchanged (author). It is harmless here because
the values it uses are the same in both configs: `paths.data: /var/lib/sigphi-kt`, an arm named `dedicated`, and
`achieved_min_step: 0.98`; so it reads the confirm runner's folder and STOP file and applies the confirm guard.

## Line endings of captured CSVs

cqlsh's `COPY … TO STDOUT` writes CRLF. The repository's `* text=auto eol=lf` made git store the six
`compaction_history-d0x-20261016T204554.csv` of `9eeacf3` with the CRs stripped, so the committed blobs differed from
c0's files (the working copies were equal to c0's). `.gitattributes` now has `results/confirm/captures/** -text`
(stored as is, still diffable), and the six files are re-committed. SHA-256 of each committed blob equals the file on
c0 (`/opt/sigphi/results/confirm/captures/`), checked for all 12 capture files (6 CSV, 6 `df-*.jsonl`):

| File | SHA-256 (c0 = committed) |
| --- | --- |
| compaction_history-d01-20261016T204554.csv | `97545c6e863a5b7f469ebde459ca4f828fa3dc3267ea357a6749ad08de31cc00` |
| compaction_history-d02-20261016T204554.csv | `f7209edad1d6bd555b59860def213e8f493d462b33632a26fd3f16636b884f35` |
| compaction_history-d03-20261016T204554.csv | `1886a038fc482b42def19036895a129423964d73b6b54e9d986a056b82332732` |
| compaction_history-d04-20261016T204554.csv | `92754deb47faca1c2b2041aa437be8d8e7433aae635015f2694ffaeab09d823f` |
| compaction_history-d05-20261016T204554.csv | `ed83ef3a6888759af7ba2792396190d223de173bbfaf4391980790ad32cb3dc1` |
| compaction_history-d06-20261016T204554.csv | `6e131859b9a248b3da75dd5262d28673c6163a96b9e2fc32cbb57aa828c02dfa` |

The `df-d0x.jsonl` captures have no CR and were already equal.

## kt-probe faults, round 2 (c0, detached unit `kt-probe-faults`, started 09:39:36 UTC; unchanged)

Before: w1 idle (no kt-runner or cassandra-stress, load 0.00); d02 `kt-fault.sh status` clean (cpu, mem, disk
inactive; qdisc fq_codel; dm-delay 0 ms; no fio file). Round 1's result renamed on c0 to
`probe-dedicated-faults.round1.json`; `systemctl reset-failed kt-probe-faults`; then the same command as round 1:
`systemd-run --unit=kt-probe-faults /usr/local/bin/kt-probe faults --hosts /opt/sigphi/killtest/hosts.json --arm dedicated`.

**Round 2 result: 5 PASS, 2 FAIL; unit exit 1 at 10:08:01 UTC.** `/opt/sigphi/results/confirm/probe-dedicated-faults.json`.

| Check | Round 1 (16 Oct) | Round 2 (17 Oct) |
| --- | --- | --- |
| CPU burn moves run-queue wait per request (field 3) | PASS 230,131 → 642,185 ns/req | PASS 257,013 → 952,201 |
| dm-delay 1 ms moves latency per I/O (field 7) | PASS 0.275 → 1.025 ms/IO | PASS 0.312 → 1.282 |
| netem 1 ms moves link RTT (monitor side) | PASS 0.294 → 1.224 ms | PASS 0.231 → 1.222 |
| Memory hog moves major faults per request (field 5; rule > 2 × baseline) | PASS 0.139 → 0.527 /req | **FAIL 0.250 → 0.445 (× 1.78)** |
| Memory hog leaves run-queue wait unchanged (field 3, within 30%) | FAIL 275,130 → 374,922 (+36%) | **FAIL 300,599 → 403,034 (+34%)** |
| Page cache stays near 300 MB during the hog | PASS Cached 530–568 MB | PASS 540–578 MB |
| Disk reads per client read ≥ 0.2 | PASS 1.585 | PASS 1.889 |

Revert clean: `kt-fault.sh status` on d02 at 10:08: cpu, mem, disk inactive; qdisc fq_codel; dm-delay 0 ms; no fio
file. The field-3 FAIL repeated (+34%, against +36%), so by the author's rule of 16 October it is recorded as a
property of this hardware and noted in the attribution report. **New in round 2:** the field-5 check failed, because
the baseline's major faults per request were higher (0.250 against 0.139); the hog's level was lower (0.445 against
0.527).

**The injection took effect in both rounds** (d02's journal for `kt-fault-mem`; collector `mem` records, medians over
the 5 min before the hog and the 5 min of the hog; round 1 from `results/confirm/raw/d02`, round 2 from d02's
`d02-20261017T090000.jsonl.gz` and the open `…T100000.jsonl.gz.part`, copied to the laptop scratchpad):

| d02 | Round 1 | Round 2 |
| --- | --- | --- |
| stress-ng `--vm-locked` | 1,592 MB, 14:50:48–14:55:49, stopped by its unit | 1,573 MB, 10:01:56–10:06:57, stopped by its unit |
| Cached | 2,142 → 557 MB | 2,131 → 568 MB |
| MemAvailable | 1,904 → 308 MB | 1,893 → 315 MB |
| MemFree | 121 → 121 MB | 122 → 118 MB |

**Author's decision (about 10:40 UTC):** the field-5 FAIL is recorded like the field-3 result, as a property of this
hardware, with no third round, because the injection worked. Memory carries no claim in A10, and the kill test
already found F5's response to the memory hog weak and inconsistent, so a third round would change no decision.

(While locating d02's raw folder, a `find / -xdev` ran once on d02 at about 10:42, a filesystem scan heavier than a
`tail`. d02 is not a contention-probe target; the probe measures local read latency on d04 and d05 only.)

The round-2 hold (kt-runner 24674, java 24709 on w1) was not stopped by the cleanup (old pattern) and ran to its
planned end, 10:08:38 UTC; at 10:08:47 no kt-runner and no cassandra-stress Java remained on w1.

## kt-probe contention (c0, detached unit `kt-probe-contention`, started 10:09:07 UTC)

d04 and d05 `kt-fault.sh status` clean before. Command: `systemd-run --unit=kt-probe-contention
/usr/local/bin/kt-probe contention --hosts /opt/sigphi/killtest/hosts.json --arm dedicated`. Its hold on w1 is
4,680 s (120 + 2 targets × 3 fractions × (2 × 300 + 60) + 600).

**Result: exit 0 at 10:44:54 UTC, no target flagged** (`/opt/sigphi/results/confirm/probe-dedicated-contention.json`;
60% load, 5-min windows, the first 60 s skipped, rule: the lowest fraction with a rise ≥ 25% of local read latency):

| Target | 25% of IOPS | 50% of IOPS | Chosen |
| --- | --- | --- | --- |
| d04 | +61.3% (0.579 → 0.934 ms) | not tried | **25%** |
| d05 | +16.8% (1.195 → 1.396 ms) | +50.0% (0.965 → 1.447 ms) | **50%** |

Revert clean on d04 and d05 at 10:45 (fault units inactive, qdisc fq_codel, dm-delay 0 ms, no fio file). The
probe's hold on w1 (kt-runner 25946, java 25981, process group 25945; 4,680 s from 10:09:09) was not stopped by the
cleanup (old pattern) and runs to about 11:27:09 at 60% load; left to end on its own.

## Hold stop: two live tests on w1 (author's request, 10:48 UTC)

The new `stop_hold_cmd("dedicated")` string (generated on the laptop from the working tree) sent over ssh to w1; the
deployed code was unchanged.

| | Test 1: the contention probe's leftover hold | Test 2: a short hold started as `start_load` does |
| --- | --- | --- |
| Hold | 60%, 4,680 s, seq 8000, 41 min in | 20%, 300 s, tag `holdstop-test`, day 1, seq 8100, 20 s in |
| Tree | kt-runner 25946 → sh 25947 → java 25981, group 25945 | kt-runner 27781 → sh 27782 → java 27816, group 27780 |
| Stop | 10:50:20: matched [25946], SIGTERM to [25945], still running [ ] | 10:51:17: matched [27781], SIGTERM to [27780], still running [ ] |
| Step record | end 10:50:20, achieved/offered 1.000, "cassandra-stress exit code -15" | end 23 s after start, "cassandra-stress exit code -15" |
| After | group 25945 empty; 25946, 25947, 25981 gone | runner 0, wrapper 0, java 0 at 10:51:21 |

In both, SIGTERM to the group was enough (no SIGKILL). Two of my own "after" listings matched the checking shell
itself (its text held the patterns); the counts by process group and pid above do not. Test 2 left a step record for
day 1, seq 8100 in the runner's `steps.jsonl` (day 1 is not a schedule day).

## Hold-stop deviation: approved (author, about 10:55 UTC)

The entry "17 October 2026 … the hold stop of `kt-faults` and `kt-probe`" in `AMENDMENT_A10.md` was approved as
shown, with one sentence added by the author at the end of "Change" (the new manifest replaces confirm-prereg's as the
reference for A10 9 item 1 and pre-flight P2). The ingest ignores day-1 step records (the probes' seq 9000 and 8000,
Test 2's seq 8100): `kt ingest` requires `--days` (`bin/kt:326`), `attach_steps` labels intervals by the step whose
window holds them (`ktlib/analysis/ingest.py:264–282`), and `iv["day"].isin(days)` (`:409`) and `day_window`
(`:359`) keep only the requested days; the kill test's five day-1 steps re-ingest byte-identically (R5).

## Hold-stop fix: commit, checks, new manifest (10:55–11:20 UTC)

- **Commit `0052f65`** (code, `tests/test_stop_hold.py`, the Deviations entry, these notes, `repro/day1-holdstop.json`).
  `stages.code_hash()` of the commit: `0c426ce3214acb3a…`, 32 files, equal to the harness run's (it ran on the
  working tree before the commit).
- **Synthetic dry run on `0052f65`** (work folder in the laptop scratchpad; seed 11, scale 0.2, 200 reps, 600×):
  **ALL PASS, 15 checks (A1–A10, B0–B4), 1,132 s**, code hash `41f552f4…`. The driver writes its record to the fixed
  `repro/wp9-dryrun.json`, which pre-flight P11 reads; that file now holds this run, and the `cbf5b78` run it
  replaced is kept as `repro/wp9-dryrun-cbf5b78.json` (restored from git; `cbf5b78`, `1ebcb8d5…`, all pass), as
  `wp9-dryrun-fccca09.json` was kept on 13 October. A first launch at 09:50 had pointed `--out` into
  `results/confirm/repro/` before the commit; it was stopped after a minute and its synthetic folder moved out.
- **`results/confirm/CODE_MANIFEST.sha256`** regenerated at `0052f65` (`code_manifest.py --out`): 35 files; exactly
  three lines differ from confirm-prereg's: `bin/kt-faults` `34e1e345…`, `bin/kt-probe` `d3254625…`,
  `ktlib/remote.py` `b627aa96…`. SHA-256 of the manifest `41f552f4…` = the dry run's code hash. `--check`: matches.
  From this commit on it is the reference for A10 9 item 1 and P2 (Deviations, 17 October).
- **`kt preflight --token-expires 2026-12-15 --test-end 2026-10-28`** (`repro/day1-holdstop-preflight.json`): PASS
  P1–P7, P9–P11 (P2: 35 files, matches; P11: same code, 15 checks); P8 MANUAL (no public IP passed; it passed on 16
  October and no code is involved).

**Found while preparing the deploy (raised with the author):** `kt-faults run` refuses to start unless
`faults.code_manifest` (`results/confirm/CODE_MANIFEST.sha256`, relative to `/opt/sigphi/killtest` on c0) exists
and matches (`bin/kt-faults:72–90, 330–336`). The Ansible `kt` roles exclude `results/` from the package copy, and
c0 has no `/opt/sigphi/killtest/results/` at all (checked 11:10). So since the tag the fault day would have stopped
with "manifest … missing". The dry run could not show it (it points the setting into its own folder).

## Code manifest copied to c0 (author's go, about 11:55 UTC)

`scp results/confirm/CODE_MANIFEST.sha256` (`cbb78ca`) to `c0:/opt/sigphi/killtest/results/confirm/` (folder created;
it did not exist). On c0 at 11:55:56: SHA-256 `41f552f4…` (= committed). `kt-faults`' own `check_manifest`
(`bin/kt-faults:72`, loaded from c0's copy, run with c0's venv from `/opt/sigphi/killtest`) before the deploy: **3
mismatches**, `bin/kt-faults`, `bin/kt-probe`, `ktlib/remote.py` (c0 still had the old code: `a55c1564…`,
`517a2d60…`, `0a3043d8…`). After the `--tags kt` deploy it must report 0. Dated note under Deviations in
`AMENDMENT_A10.md`.

## After the deploy (author's `--tags kt --limit c0,w1`, ended about 11:58 UTC)

PLAY RECAP: c0 ok=16 changed=1, w1 ok=11 changed=1, failed=0, unreachable=0 (log `~/confirm-ansible-holdstop.log`);
the one change on each is the package copy. The closing "Checks passed: … 6 x UN … collectors answering" is a fixed
message: with `--limit c0,w1` the node checks were skipped (skipped=10 per host).

- **c0:** `kt-faults`' `check_manifest`: **0 mismatches** (11:58:55); `sha256sum -c` of the manifest: all 35 OK; the
  manifest copy (`41f552f4…`) survived the deploy. **w1:** `sha256sum -c` of the manifest: all 35 OK.
- **kt-sync** (11:59, `--config …/confirm.yaml --hosts … --dest /opt/sigphi/results/confirm --captures`, no
  `--day-end`): 144 raw files, 1 step log, six new `compaction_history-d0x-20261017T115911.csv` (SHA-256 equal to
  c0's). Kill-test checks: `/opt/sigphi/results/killtest` absent on c0; laptop `find results/killtest -newermt
  '2026-10-16 00:00' | wc -l` = 0. rsync to the laptop: every change only adds data (`df-*.jsonl` +1 line each,
  `steps.jsonl` +3 day-1 holds); `probe-dedicated-faults.round1.json` is byte-identical to the round-1 file committed
  as `probe-dedicated-faults.json`, which now holds round 2.

## Runner armed (author's go: arm now rather than at 20:00; 12:03:20 UTC)

Shown to the author before arming and approved: the command line with every difference from the kill test's unit,
`hosts.json` on w1 (d01–d06, c0, w1 at their lon1 VPC addresses; parsed equal to `results/confirm/hosts.json`; each
address matching its droplet in the Terraform state and on the host itself), and the capacity file read on w1
(`client_ops_100` 9144.59, `hotspot_pct` 20; byte-identical to c0's and the laptop's).

| Difference from the kill test's unit (`results/killtest/DAY1.md:306`) | Kill test | Confirm | Reason |
| --- | --- | --- | --- |
| `--config` | none (`config/killtest.yaml`) | `/opt/sigphi/killtest/config/confirm.yaml` | the confirm config, visible in `ps` |
| `--arm`, `--capacity` | shared / capacity-shared.json (w2: dedicated) | dedicated / capacity-dedicated.json | A10's one arm |
| `--start` | 2026-10-02T21:00:00Z | 2026-10-17T21:00:00Z | the author's start (moved 16 Oct) |
| `--days` | 2 3 4 5 | 2 3 4 5 6 7 8 9 10 | A10 `healthy_days`; the runner's default is 2–5 (`bin/kt-runner:298`) |

Unchanged: unit name `kt-runner`, `-p Restart=on-failure`, the executable, `--hosts`. `plan` on w1 with the deployed
code: 189 steps per day; days 2–10 are 1,701 steps, ending 2026-10-26 21:00 UTC.

**Before arming, kt-health on c0 (12:03:11):** all six collectors fresh (record age 1 s, about 85,738 records each),
Jolokia answering on all six; disk budget 45–59% (root); w1: 4 steps logged (day-1 holds), 0 under the achieved
guard; "all healthy". w1: no `kt-*` unit, no STOP file, load 0.00.

**Armed on w1 at 12:03:20 UTC:**

```
systemd-run --unit=kt-runner -p Restart=on-failure /opt/sigphi/killtest/bin/kt-runner --config /opt/sigphi/killtest/config/confirm.yaml run --arm dedicated --hosts /opt/sigphi/killtest/hosts.json --capacity /var/lib/sigphi-kt/capacity-dedicated.json --start 2026-10-17T21:00:00Z --days 2 3 4 5 6 7 8 9 10
```

`systemctl status kt-runner` (12:03:25): active (running) since 12:03:20, main PID 29653, transient unit; ExecStart
as above. At 12:03:33: process state S in `hrtimer_nanosleep` (waiting for the first step's planned start),
`Restart=on-failure`, `NRestarts=0`, no stress Java. The runner logs nothing before its first step; the journal has
only systemd's "Started" line.

## For 18 Oct (day 2)

1. First check: day 2's first steps ran: `kt-health` on c0 (steps logged, achieved/offered, loadgen CPU),
   `journalctl -u kt-runner` and the newest lines of `steps.jsonl` on w1 (the 50% buffer from 21:00:00, then the 20%
   hotspot), collectors fresh. Hands off (CLAUDE_CONFIRM.md 3); no nodetool on the nodes.
2. Daily kt-sync after 2026-10-18 21:00 with `--dest /opt/sigphi/results/confirm --day-end` and both kill-test checks.
