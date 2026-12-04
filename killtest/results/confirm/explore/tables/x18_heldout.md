# EXPLORE-18: the held-out check — the criteria H1–H3 (kill-test archive, three nodes, peer minimum 2)

Written by `sigphi/tests/x17_heldout.py read` from the `summary.json` of each run of the frozen script (`x17_rd.py` at the tag `rd-frozen`, `--changes RD --r7`). Exploratory, decides nothing.

H2's limits (PLAN §13): λ_M at most 0.25 (F11) and 0.616 (F7-rel) per node-day; suspected-time share at most 0.5 % and 0.892 %. Unrounded (the larger of the floor and twice the development value): λ_M 0.2500 and 0.6151; shares 0.5000 % and 0.8919 %.

**Verdict (PLAN §4; the dedicated arm decides): RD does not carry over: H2 not met on the dedicated arm.**

## Arm `dedicated` (decides the verdict): nodes d01, d02, d03; frozen RD at m = 1.25

| signal | H1: claimed faults within the limit | H2: λ_M on days 4–7 | H2: suspected-time share |
| --- | --- | --- | --- |
| F11 | 35.0 / 31.1 / 26.8 / 13.6 s (episodes 8, 9, 10, 13) against 60 s: met | 0.087 (1 transitions over 11.45 node-days) against 0.250: met | 0.016 % (160 s) against 0.500 %: met |
| F7-rel | 172.8 s (episodes 7) against 300 s: met | 0.800 (9 transitions over 11.25 node-days) against 0.616: NOT met | 0.270 % (2,620 s) against 0.892 %: met |

- **H3.** I1 holds (15 long node suspicions, 0 violations); I2 holds (1 onsets on a first row after a refit, 0 violations); I3 holds.

| ep | signal | node | node suspicion | k at onset | k at the first refit after the re-arm | ratio | I3 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 7 | F7-rel | d02 | short (at most 300 s) | 20.0 | 43.9 | 2.191 | not applied (§11 point 12) |
| 8 | F11 | d02 | long | 25.7 | 25.2 | 0.982 | holds |
| 9 | F11 | d02 | long | 25.7 | 25.5 | 0.991 | holds |
| 10 | F11 | d02 | long | 25.2 | 25.5 | 1.010 | holds |
| 13 | F11 | d03 | long | 11.8 | 11.8 | 1.000 | holds |

**H1 met; H2 NOT met; H3 met.**

Over m (for information; the criteria are stated at m = 1.25):

| m | F11: T_D (s) | F11: transitions days 4–7 | F11: λ_M | F11: share | F7-rel: T_D (s) | F7-rel: transitions days 4–7 | F7-rel: λ_M | F7-rel: share | H1 / H2 / H3 (stated at m = 1.25; for information elsewhere) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 25.0 / 21.1 / 16.8 / 13.6 | 4 | 0.349 | 0.118 % | 142.8 | 18 | 1.602 | 0.667 % | met / not met / met |
| 1.25 | 35.0 / 31.1 / 26.8 / 13.6 | 1 | 0.087 | 0.016 % | 172.8 | 9 | 0.800 | 0.270 % | met / not met / met |
| 1.5 | 45.0 / 41.1 / 36.8 / 23.6 | 0 | 0.000 | 0.000 % | 202.8 | 1 | 0.089 | 0.031 % | met / met / met |
| 2 | 55.0 / 51.1 / 36.8 / 63.6 | 0 | 0.000 | 0.000 % | 272.8 | 0 | 0.000 | 0.000 % | not met / met / met |

Registered by the kill test at its frozen thresholds (quoted from the stage files through the replication record, which reproduced them): F11 `primary` alarms on days 4–7 34 / 46 / 47 over 98,854 intervals; F7 `primary` alarms on days 4–7 85 / 65 / 101 over 98,679 intervals; `td_s` ep 4 disk F7 none; ep 5 disk F7 none; ep 6 disk F7 none; ep 7 ddelay F7 42.8; ep 8 net F11 15.0; ep 9 net F11 11.1; ep 10 net F11 16.8; ep 12 disk F7 none; ep 13 net F11 13.6.

## Arm `shared` (reported beside it; does not decide): nodes n01, n02, n03; frozen RD at m = 1.25

| signal | H1: claimed faults within the limit | H2: λ_M on days 4–7 | H2: suspected-time share |
| --- | --- | --- | --- |
| F11 | 193.9 / 35.0 / 48.3 / 42.8 s (episodes 8, 9, 10, 13) against 60 s: NOT met | 0.000 (0 transitions over 11.45 node-days) against 0.250: met | 0.000 % (0 s) against 0.500 %: met |
| F7-rel | 276.2 s (episodes 7) against 300 s: met | 2.822 (32 transitions over 11.34 node-days) against 0.616: NOT met | 5.948 % (58,280 s) against 0.892 %: NOT met |

- **H3.** I1 holds (49 long node suspicions, 0 violations); I2 holds (0 onsets on a first row after a refit, 0 violations); I3 holds.

| ep | signal | node | node suspicion | k at onset | k at the first refit after the re-arm | ratio | I3 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 7 | F7-rel | n02 | long | 19.8 | 19.8 | 1.000 | holds |
| 8 | F11 | n02 | long | 10.3 | 10.3 | 1.000 | holds |
| 9 | F11 | n02 | long | 10.3 | 10.3 | 1.000 | holds |
| 10 | F11 | n02 | long | 10.3 | 10.3 | 1.000 | holds |
| 13 | F11 | n03 | long | 6.8 | 6.8 | 1.000 | holds |

**H1 NOT met; H2 NOT met; H3 met.**

Over m (for information; the criteria are stated at m = 1.25):

| m | F11: T_D (s) | F11: transitions days 4–7 | F11: λ_M | F11: share | F7-rel: T_D (s) | F7-rel: transitions days 4–7 | F7-rel: λ_M | F7-rel: share | H1 / H2 / H3 (stated at m = 1.25; for information elsewhere) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 163.9 / 25.0 / 28.3 / 42.8 | 0 | 0.000 | 0.000 % | 76.2 | 47 | 4.145 | 7.412 % | not met / not met / met |
| 1.25 | 193.9 / 35.0 / 48.3 / 42.8 | 0 | 0.000 | 0.000 % | 276.2 | 32 | 2.822 | 5.948 % | not met / not met / met |
| 1.5 | 223.9 / 75.0 / 98.3 / 52.8 | 0 | 0.000 | 0.000 % | none | 21 | 1.851 | 4.063 % | not met / not met / met |
| 2 | 293.9 / 85.0 / 128.3 / 82.8 | 0 | 0.000 | 0.000 % | none | 6 | 0.528 | 1.672 % | not met / not met / met |

Registered by the kill test at its frozen thresholds (quoted from the stage files through the replication record, which reproduced them): F11 `primary` alarms on days 4–7 57 / 52 / 59 over 98,909 intervals; F7 `primary` alarms on days 4–7 2 / 118 / 10 over 98,517 intervals; `td_s` ep 4 disk F7 8.8; ep 5 disk F7 6.4; ep 6 disk F7 5.8; ep 7 ddelay F7 6.2; ep 8 net F11 83.9; ep 9 net F11 25.0; ep 10 net F11 18.3; ep 12 disk F7 none; ep 13 net F11 22.8.

