# SIG-φ kill test: day 8 (9 October 2026)

All times UTC. Day 8 runs 2026-10-08 21:00 to 2026-10-09 21:00 and is the fault day (k = 4, so the faults moved
from day 6 to day 8). The fault run went on until 21:49:52.

## Fault run (`kt-faults run --day 8`, c0, PID 32467)

- Started 11:40:58, ended about 21:49:52. All 18 episodes on each arm reported "done", there was no ERRORS line,
  and the final revert-all returned rc=0 on all six nodes (21:49:44–21:49:52).
- Gates: 35 of 36 timed out (`gate_flagged: true`); only dedicated episode 5 passed (474 s). For episodes 1–2 on
  both arms the gate crashed (deviation of 9 October in PREREG.md); for the other 31 the frozen gate never saw
  φ < 1 within 15 min.
- After the run: `kt-fault.sh status` was clean on all six nodes (cpu, mem and disk inactive, default fq_codel,
  dm-delay 0, no fio file). Nothing was left running on the nodes or the load generators. One cassandra-stress
  java process from shared episode 18 (w1, PID 733590, `duration=2336s`) ended by itself at about 21:51:09.

## Analysis

- `kt-sync` on c0 twice (21:52:31, and 22:02:18 once the 21:00 raw file was closed: 1074 raw files), then rsync to
  the laptop.
- `kt ingest --days 2 3 4 5 6 7 8` (22:03:24–22:13:34, exit 0). `t_max` was 21:51:13. Every episode was in the
  data, with 28–30 ten-second intervals per 300 s window and 58–59 per 600 s recovery on every node.
- `kt faults --day 8 --deviation <9 October entry>` (22:14, exit 0): 36 episodes, `issues` [].
- `kt report` (22:18, exit 0). The report has a hand-added note: day-8 T_D values are unreliable (gates), and no
  figures were drawn (`_fig_bias` stops on three pooled bias cells outside their interval; none decided a
  verdict). The figures will be drawn separately, outside the frozen code.
- The three divide-by-zero warnings of `kt faults` come from `fields.py:166` (F7 I/O-size covariate): 11
  intervals on days 2–3 with 1 I/O and 0 sectors. They are below `min_ios_per_interval` (10) and are not used.
- Committed in ba1ee9c: the report, `stages/faults.json`, `stages/final.json`, the ingest outputs.

## Archive and backups

- `nodetool compactionhistory` and `/opt/cassandra/logs` from all six nodes, `/var/lib/sigphi-kt` from w1 and w2,
  and `kt-faults.out` and the gate printouts from c0 were copied into `results/killtest/` (not committed).
- `/out/killtest-data-20261009T223458Z.tar` (3.91 GB, 5883 files plus `MANIFEST.sha256`; tar sha256
  `834fa207…f9936`). It was checked with `sha256sum -c` after extraction. Compared by hash with c0, the nodes,
  w1 and w2, nothing is missing except data written after 21:51: the open 22:00 `.part` raw files and the lines
  the live Cassandra logs gained after the copy. The tar holds the report from before the figure note; the git
  bundle holds the committed report.
- `tools/backup.sh`: 22:43:50, 22:48:01, and once more after this file.

## Teardown

- `terraform apply kt-destroy.plan` was run by the author. The Terraform state was written empty at
  **2026-10-09 22:55:42** (`terraform state list`: 0 entries). The author checked the DigitalOcean panel. The
  API check was not run here because the token is not in this shell.
- **Final cost:** 2026-10-02 12:25:01 to 2026-10-09 22:55:42 = 178.51 h × $0.478 ≈ **$85.33**.
