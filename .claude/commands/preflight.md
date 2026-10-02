Run the pre-flight checks of a freshly provisioned SIG-φ cluster and report a pass/fail table.
Read-only. Run each of these (use `ssh -o ConnectTimeout=10`), quote the raw output on failure,
and consult docs/RUNBOOK.md "When something goes wrong" for any failing row:

1. `ssh n01 /opt/cassandra/bin/nodetool status` — expect exactly 12 lines beginning with `UN`.
2. For every node n01..n12 and w0: `ssh <node> 'chronyc tracking | grep -E "System time|Last offset"'` — expect |offset| < 0.005 s; run these in parallel with `&` and `wait`.
3. For every Cassandra node: `ssh <node> 'curl -s -m 3 localhost:9114/health'` — expect `"ok": true` and all writers `"dropped": 0`.
4. `ssh n01 '/opt/cassandra/bin/nodetool gossipinfo | grep -c X1'` — expect 12.
5. `ssh n07 'curl -s -m 3 localhost:9114/metrics'` — expect nine numeric fields; flag any `null`.
6. `ssh n03 'curl -s -m 3 localhost:9114/status'` — expect 11 targets, every sigphi and phi-cassandra level < 1.0.
7. `ssh n07 'sudo /opt/sigphi/faults/status.sh'` — expect `"any_fault": false`; if the script is missing, say the author must run `run_campaign.py deploy` on c0.
8. `ssh n07 'findmnt -no SOURCE /var/lib/cassandra; sudo dmsetup table cass-delay; swapon --show; cat /sys/fs/cgroup/system.slice/cassandra.service/cpu.max'` — expect a /dev/mapper/cass-delay mount, a `delay` table with 0 ms, an active /swapfile, and `max 100000`.
9. `ssh w0 '/opt/sigphi/workload.sh status'` — report whether the background load is running.
10. `ssh c0 'ls /opt/sigphi/orchestration /opt/sigphi/faults; /opt/sigphi/venv/bin/python -c "import yaml; print(\"venv ok\")"'`.

Finish with a table (check, result, pass/fail) and a one-paragraph verdict: ready for the smoke test or not, and what to fix first.
