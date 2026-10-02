---
description: Frozen verdict on the held-out day(s), then the confirmation of conditional fields
---
Run the frozen kill-test verdict. The argument is the test days, for example `4` or `4 5`; it defaults to what
`work/stages/power.json` recommended.

1. Check that `results/killtest/work/frozen/model.json` exists and is committed.
2. Sync and ingest the test days: `bin/kt ingest --days 2 3 <test days> …`.
3. Run `bin/kt verdict --work … --days <test days>`. It refuses if the code changed since the freeze. In that case,
   stop and explain; never pass `--deviation` without the user's text.
4. Present the decision table from `work/stages/verdict.json` per arm and field. For each field, give:
   - its verdict;
   - which check decided it (bias, counts, noise, false alarms, detection, coverage);
   - the key number against its line;
   - P(go | stable).
   Then give the resource roll-up and any CPU stop-rule trigger.
5. If any field is conditional and day 5 is complete, run `bin/kt confirm --work … --days 4 5`. Report each final
   verdict, and say whether the pooled test had power. An undecided field means healthy days could be added at
   about $11.50 each; ASK the user.
6. Commit `results/killtest/work/stages/*.json`.
