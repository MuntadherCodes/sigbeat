#!/usr/bin/env bash
# A light steady load on the local cluster with Cassandra's own stress tool (keyspace1.standard1, RF 3).
#   stress.sh start [duration=60m] [rate=300/s] | stop | status
set -uo pipefail
source "$(dirname "$0")/local3.conf"
cmd=${1:-status}
case "$cmd" in
  start)
    DUR=${2:-60m}; RATE=${3:-300/s}
    pgrep -f "[c]assandra-stress" > /dev/null && { echo "stress already running"; exit 0; }
    ( export CASSANDRA_HOME="$DIST" JVM_OPTS="-Xmx512m"
      nohup setsid "$DIST/tools/bin/cassandra-stress" write duration="$DUR" cl=ONE -rate threads=4 throttle="$RATE" -node 127.0.0.1 \
        -schema "replication(factor=3)" -log file="$BASE/stress.log" interval=10s > "$BASE/stress.out" 2>&1 < /dev/null & echo $! > "$BASE/stress.pid" )
    echo "stress pid $(cat "$BASE/stress.pid") duration $DUR rate $RATE" ;;
  stop) pkill -TERM -f "[c]assandra-stress" && echo "stress stopped" || echo "no stress running"; rm -f "$BASE/stress.pid" ;;
  status) pgrep -af "[c]assandra-stress" | head -2 || echo "not running"; tail -n 3 "$BASE/stress.log" 2>/dev/null ;;
  *) echo "usage: stress.sh start|stop|status"; exit 2 ;;
esac
