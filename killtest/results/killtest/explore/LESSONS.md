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

2. **Analysis scripts run outside `bin/kt` did not get its single-thread settings (found 2026-10-10, EXPLORE-05
   run 20).**
   - `bin/kt` sets `OPENBLAS_NUM_THREADS=1` and `OMP_NUM_THREADS=1` before numpy is imported (`bin/kt:27–30`).
     The explore scripts import numpy directly, so run 20 started with neither set. It ran 23 threads per process at
     ~480% CPU, which is the spinning that setting exists to prevent. It was stopped after 1 h 48 min with nothing
     written.
   - Next time:
     - run every script outside `bin/kt` with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`, or set them at the top
       of the script before numpy is imported, as `bin/kt` does;
     - start long jobs detached (`nohup setsid`, log file) and have them write each unit of work as soon as it is
       done, so a stop loses at most one unit;
     - after starting, check `/proc/<pid>/environ` and the thread count once.

3. **A process-wide memo cache took all the memory, and two arms were run side by side (found 2026-10-10,
   EXPLORE-05 run 24).**
   - The count chains memoise their distribution tables in `@lru_cache(maxsize=4096)` (`ktlib/analysis/cusum.py:84`).
     For a count of pages (M5, healthy counts up to 1.1e6 per interval), each table is up to 49 MB, and one candidate
     left 649 of them (10.4 GB) alive into the next candidate.
   - Two arms in parallel exhausted the container's 15.5 GB twice (13:47, ~14:10). Both stops looked like "no
     traceback", and the 13:47 one was first logged as "not an OOM kill" because the kernel counter was 0.
   - Bounding the cache (64) and clearing it after each candidate gave byte-identical results at 2.3 GB peak
     instead of 10.8 GB, for about 25% more time.
   - Next time:
     - before running arms in parallel, measure one unit's peak memory (`VmHWM`) on one arm first;
     - run long jobs under a per-process cap (`ulimit -v`) so running out of memory is a Python `MemoryError` in the
       log, not a silent kill;
     - log each unit's peak memory beside its time;
     - treat "no traceback" as a possible kill from outside the process, and check memory before ruling it out;
     - when a cache's entry size grows with the data, bound it by bytes or clear it between units of work.

4. **A round-trip check passed on the rows it was run on, not on all kinds of row (found 2026-10-10, EXPLORE-05
   run 24).**
   - The resume code's read-and-rewrite was checked byte-identical on M1–M4 (`cont` rows). The first `count` row
     (M5) holds the text `n/a`, which pandas reads as missing by default, and it was written back blank.
   - Next time:
     - read CSVs that will be written back with `keep_default_na=False, na_values=[""]`;
     - run the identity check on a file that holds every kind of row it will meet.
