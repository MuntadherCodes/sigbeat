---
description: Day 6 - fault episodes on both arms, real-fault checks, the report
---
Run day 6 of the kill test.

1. Check that the healthy run has ended on both load generators: `kt-runner status` shows the last day-5 step.
2. Copy the frozen model and ingest.json to c0 for the gate:
   `rsync -a -e "ssh -F infra/ssh_config" results/killtest/work/frozen results/killtest/work/ingest.json c0:/opt/sigphi/results/killtest/work/`.
3. ASK, then start on c0 (`ssh -F infra/ssh_config c0`):
   `nohup /opt/sigphi/killtest/venv/bin/python /opt/sigphi/killtest/bin/kt-faults run --hosts /opt/sigphi/killtest/hosts.json --work /opt/sigphi/results/killtest/work > kt-faults.out 2>&1 &`.
   It takes about 5 h.
4. Every 30–60 min, tail `kt-faults.out` and report the episodes done and any gate flagged after 15 min. If it
   stopped, run `kt-faults revert-all` and confirm `kt-fault.sh status` is clean on all 6 nodes before anything
   else.
5. When it is done:
   - run `kt-sync` on c0 and `rsync -a -e "ssh -F infra/ssh_config" c0:/opt/sigphi/results/killtest/ results/killtest/`;
   - run `bin/kt ingest --days 2 3 4 5 6 …`;
   - run `bin/kt faults --work … --faults-log results/killtest/faults/faults.jsonl`;
   - run `bin/kt report --work … --out results/killtest/KILLTEST_REPORT.md`;
   - commit `KILLTEST_REPORT.md`, `figs/` and `work/stages/*.json`, then run `bash tools/backup.sh`.
6. Present the real-fault table with lower bounds and T_D, the memory side check, and the overall verdict per arm.
   Then go to `/kt-teardown`.
