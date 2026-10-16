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

## Still to do on day 1

The commit of the deviation, the manifest check, pre-flight and backup; a new plan in lon1 (expected: 14 to add, 3 to
destroy); the apply (author's go); then provisioning and the day-1 probes.
