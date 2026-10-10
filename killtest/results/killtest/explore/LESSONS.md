# Lessons for the next test (EXPLORATORY notes, kept beside the explore log)

Gathered while exploring the kill-test data after the verdict. They do not change any verdict.

1. **Fault-day load-generator output was overwritten (found 2026-10-10, EXPLORE-05 run 21).**
   - Every day-8 episode started `kt-runner hold` with the same step id (`--seq 9000`), so each cassandra-stress
     run wrote `runner/<arm>/stress/d8-s9000.out` and `.log` afresh (`bin/kt-runner:145` names the file by tag).
   - Only the last episode's run survived on each arm, so client latency is missing for 17 of 18 episodes per arm.
   - Next time:
     - give each episode its own output file (for example the episode number in the step id or tag), opened for
       append;
     - write the wall-clock start of each stress run into the steps log;
     - check after the first episode that its file is still there after the second starts.
