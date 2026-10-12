# EXPLORE-06: fio's own I/O in the day-8 contention episodes (EXPLORATORY)

**Exploratory. Not a pre-registered result and not a change to any verdict.** Plan and the author's expectation:
`LOG.md` (07:54), committed as `639ac12` before the run. Run 28, `q6_contention.py`, `tables/q6_contention.csv`.

## Answer

**The expectation held in 8 of 8 episodes.** In every day-8 contention episode on both arms, the rise in vda's
completed I/Os per second minus the rise in loop0's was 0.989–1.001 × fio's configured rate. Raw D7's response is
fio's own I/O, which vda carries and loop0 does not.

- **The expectation was written after D5 (loop0's ms per I/O) was seen to grade kill in every contention episode.**
- **vda's raw ms per I/O fell in every episode,** for example from 0.79 to 0.29 on d02 at 30%. D7's positive shift is
  therefore a load-axis effect: fio's I/O moved x (vda I/O/s) to where the curve predicts lower latency. It was not
  slower I/O.
- **loop0's ms per I/O moved by −0.31 to +0.04 ms.** Its I/O rate fell in 7 of 8 episodes (by 3–41%, and rose 6% in the eighth; corrected 2026-10-12 from 3–43%, LOG.md); this was not
  examined.

## Limits

- `KT_DISK_IOPS` is taken from DAY1.md:326, not read back from the nodes' `fault.env`. The ratios near 1.000 suggest
  the values match.
- Eight episodes, one fio level (0.25 × IOPS), from one day.
- Other I/O on the root disk (logs, collector) is assumed flat between baseline and fault.

Full table: `LOG.md`, run 28.
