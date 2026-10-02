Deep read-only health check of one Cassandra node: $ARGUMENTS (a short name such as n07).
Run and interpret, in this order:

1. `ssh $ARGUMENTS 'systemctl is-active cassandra; uptime; free -m | head -2; df -h /var/lib/cassandra | tail -1'`
2. `ssh $ARGUMENTS 'grep sigphi /opt/cassandra/logs/system.log | tail -n 5'` — the `[sigphi] started` line shows iface and datadev; both must be non-null.
3. `ssh $ARGUMENTS 'curl -s -m 3 localhost:9114/health; echo; curl -s -m 3 localhost:9114/metrics'`
4. `ssh $ARGUMENTS 'tail -n 2 /var/log/sigphi/trace.jsonl; tail -n 2 /var/log/sigphi/events.jsonl; tail -n 1 /var/log/sigphi/echo.jsonl; tail -n 1 /var/log/sigphi/oob.jsonl; tail -n 3 /var/log/sigphi/overhead.jsonl'` — decode what each line says using docs/DATA_FORMATS.md; check that `t` values are within a few seconds of now (`date +%s%3N` on the node).
5. `ssh $ARGUMENTS 'sudo /opt/sigphi/faults/status.sh'` — must show no active fault unless an episode targeting this node is in progress.
6. `ssh $ARGUMENTS 'cat /proc/pressure/cpu /proc/pressure/memory /proc/pressure/io | grep some'` — the raw PSI the collector reads.
7. `ssh $ARGUMENTS 'grep -E "ERROR|WARN.*(Gossip|FailureDetector|OutOfMemory)" /opt/cassandra/logs/system.log | tail -n 10'`

Report findings as short prose; call out anything that would invalidate an episode targeting this node (missing fields in /metrics, dropped writer lines, a leftover fault, clock offset).
