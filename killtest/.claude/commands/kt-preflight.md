---
description: Day-0 pre-flight for the SIG-φ kill test (tests, plan check, dry runs, ADAPT spots, Terraform plan, §11 choices)
---
Run the day-0 pre-flight of the kill test, from `killtest/`, and report a checklist. Follow `killtest/CLAUDE_KILLTEST.md`.

Use the venv's Python explicitly (`.venv/bin/python …`): an activated venv does not carry over between commands.

1. `.venv/bin/python -m pytest tests -q`. All 47 tests must pass (about 7 min). If one fails, show the failure and stop.
2. `.venv/bin/python bin/kt plancheck`. Every day must be 24 h with the planned minutes per segment.
3. Dry runs at half-length days, as in `examples/` (each about 10–20 min; run them in the background):
   `.venv/bin/python bin/kt dryrun --out ~/kt-dry --scale 0.5 --reps 200` and
   `.venv/bin/python bin/kt dryrun --out ~/kt-dry-kill --scale 0.5 --reps 200 --bias F3:n02:4:0.4 --bias F3:n02:5:0.4`.
   From each `KILLTEST_REPORT.md` report:
   - the verdict per arm and field;
   - for the planted run, that F3 on the shared arm is killed and nothing else is;
   - that the real-fault table has cpu:F3, cpu_large:F3, mem:F5, disk:F7, ddelay:F7, net:F11 and net:LINK at go on
     both arms;
   - the runtime of each stage.
   These are synthetic and never results.
4. `grep -rn ADAPT .` (all of `killtest/`, not only `infra/`). For each spot, read the campaign file it refers to
   (`../infra/ansible/…`), say what the campaign uses, and propose the edit. Do not edit campaign files without the
   user's yes.
5. Terraform: `terraform -chdir=infra/terraform-killtest init`, `validate`, then
   `plan -var-file=killtest.tfvars` (needs `killtest.tfvars` and `TF_VAR_do_token` in the environment). Report the
   9 droplets, their sizes, the image (`ubuntu-24-04-x64`) and the VPC range. Never apply.
6. Ask the user to run, with `!` (`ansible-playbook` is denied to Claude):
   `! cd infra/ansible && ansible-playbook killtest.yml --syntax-check && ansible-playbook -i inventory.sample.ini check-vars.yml`.
   Both must pass; the second proves that `vars/killtest.yml` beats the campaign's `group_vars/all.yml`.
7. `PREREG.md` §11: present the table (A2–A7, C1, C2: setting, default, revert value) and ask the user to accept or
   change each.
8. `git status` and `git tag -l killtest-prereg`. If the user has accepted §11 and everything above passed, propose
   the commit and the tag `killtest-prereg`. Do not tag without the user's yes.
9. `bash tools/do-check.sh` (read-only API calls with the token): account active, room for 9 droplets, no droplets
   running, and the VPC range overlapping no existing VPC (a `terraform plan` cannot show that). Report each line.
10. Remind the user:
    - no campaign droplets running, and the account droplet limit at least 10;
    - a billing alert at $80;
    - day 1 starts with a Terraform plan that the user applies after an explicit go-ahead.
