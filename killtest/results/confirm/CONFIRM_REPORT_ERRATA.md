# CONFIRM_REPORT.md: errata (28 October 2026)

`CONFIRM_REPORT.md` is kept exactly as the frozen code wrote it (`kt report`, 28 Oct 10:09 UTC, `tools/faults.sh`).
Four labels in it are fixed text in the frozen `ktlib/analysis/report.py`, left over from the kill test. They are
corrected here; the code is not changed. Every number in the report comes from the stage files and stands.

| Where in the report | Printed | Correct for the confirmatory test |
| --- | --- | --- |
| Title (`report.py:50`) | "SIG-φ kill test: report" | SIG-φ confirmatory test (amendment A10): report |
| Heading (`report.py:151`) | "Real faults (day 6)" | Real faults (day 11, 27 October 2026) |
| Note under it (`report.py:153`) | "60% pools n02 and n03" | Each load (60% and 85%) pools the confirm test's two target nodes for that fault (DAY10.md's episode table: net d01, d02; ddelay d03, d04; cpu d01, d03; cpu_large d05, d06, 60% only; disk d04, d05; mem d02, d06) |
| Same note (`report.py:153`) | "censored at 300 s" | Censored at 900 s (`config/confirm.yaml` `analysis.real_faults.censor_s`, the fault length) |

## Each node's CPU model

Not printed by the report (`grep -m1 'model name' /proc/cpuinfo`, unchanged since boot on 16 Oct 11:43; DAY10.md):

| Node | CPU model |
| --- | --- |
| d01 | 8168 |
| d02 | 8280 |
| d03 | 8358 |
| d04 | 8358 |
| d05 | 8280 |
| d06 | 8358 |
