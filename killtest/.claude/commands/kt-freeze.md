---
description: End of day 3 - choose definitions, freeze the analysis, commit before day 4 is opened
---
Freeze the kill-test analysis. Run it after day 3 has ended and before anything from day 4 is read
(`killtest/CLAUDE_KILLTEST.md` rule 2).

1. Run `bin/kt status --work results/killtest/work`. Confirm that no day ≥ 4 is ingested; if one is, stop and tell
   the user.
2. Run `ssh -F infra/ssh_config c0 /opt/sigphi/killtest/bin/kt-sync`, then
   `rsync -a -e "ssh -F infra/ssh_config" c0:/opt/sigphi/results/killtest/ results/killtest/`. Copying day-4 files is
   fine; reading them is not.
3. Run `bin/kt ingest --days 2 3 …` (the README gives the arguments). Then run `bin/kt choose --work …`, which takes
   about 10–20 min. Report the definition chosen for each arm and field, any knee used, and every field where no
   definition passed.
4. Run `bin/kt freeze --work …`. Report:
   - the frozen k for each CUSUM (expect about 5–6.5);
   - the false-alarm ratio go lines;
   - any unit without a model.
5. From `killtest/`, run `git add results/killtest/work/frozen results/killtest/work/stages
   results/killtest/work/ingest.json results/killtest/work/ingest_log.jsonl`, then
   `git commit -m "kill test: analysis frozen (end of day 3)"`. Push only if the repository has a remote and the user
   agrees. Run `bash tools/backup.sh`. Report the commit hash (the report carries it) and where the backup went.
6. Tell the user the freeze is done. The day-4 verdict can run once day 4 has ended.
