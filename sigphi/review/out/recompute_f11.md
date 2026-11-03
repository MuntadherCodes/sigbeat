# Independent recomputation (no ktlib): F11 and LINKR

F11: alarms 518, exposure 197,815, k=2 1717, k=3 1190; verdict.json sums 518 / 197,815 / 1717 / 1190; per pair-week 158.37 = 1,425x the budget; per-unit mismatches: none
LINKR: alarms 579, exposure 989,029, k=2 2944, k=3 1614; verdict.json sums 579 / 989,029 / 2944 / 1614; per pair-week 35.41 = 319x the budget; per-unit mismatches: none

F11 days 4-6: exposure 148,369, allowed 0, largest training phi 166.29, k* = 166.3 (one allowed: 156.8); excursions at k = 2/3/10/50/100/150/157/167: 1263/908/170/17/11/3/1/0; alarms at the frozen k on days 4-6: 413
F11 days 7-10 at k* = 166.3: 0 alarms (budget allows 0.36)

Fault day at the frozen thresholds (F11: 22 units; LINKR: 110 links): mismatches against faults.json: none
The four network faults (F11 T_D, s): ep 1 d01 60%: frozen 8.157487630844116, k* 98.15748763084412 (excess 1609.8 -> 1449.6); ep 5 d02 60%: frozen 5.967291355133057, k* 115.96729135513306 (excess 1392.5 -> 1232.4); ep 11 d01 85%: frozen 12.716580152511597, k* 92.7165801525116 (excess 1611.6 -> 1451.4); ep 14 d02 85%: frozen 6.925296068191528, k* 116.92529606819153 (excess 1337.9 -> 1177.8)

Repair runs: 54 start-end pairs; load changes per node: d01 5,900, d02 4,695, d03 3,891, d04 3,669, d05 3,924, d06 3,788
F11 V1: k 166.3 (train exposure 148,369, allowed 0, masked 4-6 0, 7-10 0); days 7-10 alarms 0 over 197,815 (0.000 per pair-week, 0.0x budget); net faults F11 T_D [98.15748763084412, 115.96729135513306, 92.7165801525116, 116.92529606819153]
F11 V2: k 166.3 (train exposure 148,369, allowed 0, masked 4-6 0, 7-10 0); days 7-10 alarms 0 over 197,815 (0.000 per pair-week, 0.0x budget); net faults F11 T_D [98.15748763084412, 115.96729135513306, 92.7165801525116, 116.92529606819153]
F11 V3: k 41.2 (train exposure 148,027, allowed 0, masked 4-6 342, 7-10 485); days 7-10 alarms 2 over 197,330 (0.613 per pair-week, 5.5x budget); net faults F11 T_D [28.157487630844116, 35.96729135513306, 22.716580152511597, 36.92529606819153]
F11 V4: k 119.6 (train exposure 116,016, allowed 0, masked 4-6 32,353, 7-10 42,957); days 7-10 alarms 0 over 154,858 (0.000 per pair-week, 0.0x budget); net faults F11 T_D [78.15748763084412, 85.96729135513306, 72.7165801525116, 86.92529606819153]
F11 V5: k 20.3 (train exposure 115,879, allowed 0, masked 4-6 32,490, 7-10 43,165); days 7-10 alarms 3 over 154,650 (1.173 per pair-week, 10.6x budget); net faults F11 T_D [28.157487630844116, 25.967291355133057, 32.7165801525116, 26.92529606819153]
F11 V2f: k 41.2 (train exposure 148,369, allowed 0, masked 4-6 0, 7-10 0); days 7-10 alarms 1 over 197,815 (0.306 per pair-week, 2.8x budget); net faults F11 T_D [208.15748763084412, 205.96729135513306, 202.7165801525116, 206.92529606819153]
LINKR V1: k 41.4 (train exposure 741,813, allowed 1, masked 4-6 0, 7-10 0); days 7-10 alarms 0 over 989,029 (0.000 per pair-week, 0.0x budget)
LINKR V2: k 41.4 (train exposure 741,813, allowed 1, masked 4-6 0, 7-10 0); days 7-10 alarms 0 over 989,029 (0.000 per pair-week, 0.0x budget)
LINKR V3: k 34.5 (train exposure 740,103, allowed 1, masked 4-6 1,710, 7-10 2,425); days 7-10 alarms 0 over 986,604 (0.000 per pair-week, 0.0x budget)
LINKR V4: k 30.4 (train exposure 554,850, allowed 1, masked 4-6 186,963, 7-10 246,591); days 7-10 alarms 1 over 742,438 (0.081 per pair-week, 0.7x budget)
LINKR V5: k 30.4 (train exposure 554,396, allowed 1, masked 4-6 187,417, 7-10 247,327); days 7-10 alarms 0 over 741,702 (0.000 per pair-week, 0.0x budget)
LINKR V2f: k 34.5 (train exposure 741,813, allowed 1, masked 4-6 0, 7-10 0); days 7-10 alarms 0 over 989,029 (0.000 per pair-week, 0.0x budget)

done in 524 s
