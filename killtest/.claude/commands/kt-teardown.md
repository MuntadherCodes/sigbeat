---
description: Tear down the kill-test droplets after the verdict (asks first; the user runs the apply)
---
Tear down the kill-test droplets, from `killtest/`.

1. Check that everything needed is off the cluster:
   - `results/killtest/raw` has all 6 nodes through day 6;
   - the runner logs from w1 and w2;
   - `faults.jsonl`;
   - the capacity files;
   - the fio baselines;
   - `KILLTEST_REPORT.md` is written and committed;
   - `results/killtest/hosts.json` is committed (copy it from `config/hosts.json` if not: Terraform deletes that
     file with the droplets, and `kt ingest` needs it).
   List anything missing and fetch it first. Then run `bash tools/backup.sh`.
2. ASK: "Destroy the 9 kill-test droplets now? They cost about $0.478 an hour, or $321 a month if left running."
3. After a yes, run `terraform -chdir=infra/terraform-killtest plan -destroy -var-file=killtest.tfvars -out=kt-destroy.plan`
   and show the summary (9 droplets, the VPC, the firewall, the project, the local files). Then ask the user to run
   `! terraform -chdir=infra/terraform-killtest apply kt-destroy.plan` (denied to Claude). If the VPC cannot be
   deleted yet because its droplets are still being removed, wait a minute and plan and apply again. Then delete
   the plan file (it holds the token): `rm infra/terraform-killtest/kt-destroy.plan`.
4. Check that nothing is left:
   - `terraform -chdir=infra/terraform-killtest state list` prints nothing;
   - `curl -s -H "Authorization: Bearer $TF_VAR_do_token" "https://api.digitalocean.com/v2/droplets?tag_name=sigphi-killtest" | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["droplets"]))'`
     prints 0.
   Report the final cost: hours from the apply time in `results/killtest/DAY1.md` to now × $0.478.
