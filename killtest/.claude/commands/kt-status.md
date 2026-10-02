---
description: Status of the running kill test (collectors, disk stop rule, runners, what is next)
---
Report the kill test's status without changing anything, from `killtest/`. This is read-only
(`killtest/CLAUDE_KILLTEST.md` rules 2 and 4).

1. `ssh -F infra/ssh_config c0 /opt/sigphi/killtest/bin/kt-health --hosts /opt/sigphi/killtest/hosts.json`. Show the
   table, and every ATTENTION line with what the plan's Risks table says to do.
2. From the runner start time in `results/killtest/DAY1.md`, give:
   - the current day and hour of the schedule;
   - the time to the next analysis step (end of day 2: `kt power`; end of day 3: `kt choose` and `kt freeze`; end of
     day 4: `kt verdict`; end of day 5: `kt confirm`; day 6: faults).
3. `bin/kt status --work results/killtest/work`. Say which stages are done and which days are ingested.
   - Flag any ingested day of 4 or later without a frozen model as a rule-2 breach.
4. Cost so far: hours since the apply time in `results/killtest/DAY1.md` × $0.478.
