#!/usr/bin/env bash
# Start, stop or show the three local Cassandra nodes (SPEC.md 7.4). Nodes start one after another, each waited for.
#   cluster.sh start [wait_s] | stop | status | pids | wipe
set -uo pipefail
source "$(dirname "$0")/local3.conf"
cmd=${1:-status}
case "$cmd" in
  start)
    WAIT=${2:-240}
    i=0
    for n in $NODES; do
      i=$((i + 1)); d=$(dir_of $i); jmx=$(jmx_of $i); ip=$(ip_of $i)
      if [ -f "$d/cassandra.pid" ] && kill -0 "$(cat "$d/cassandra.pid")" 2>/dev/null; then echo "$n already running (pid $(cat "$d/cassandra.pid"))"; continue; fi
      rm -f "$d/cassandra.pid"
      ( export CASSANDRA_CONF="$d/conf" CASSANDRA_LOG_DIR="$d/logs" MAX_HEAP_SIZE="$HEAP" HEAP_NEWSIZE="$NEWSIZE" CASSANDRA_HOME="$DIST"
        nohup setsid "$DIST/bin/cassandra" -f -p "$d/cassandra.pid" > "$d/logs/stdout.log" 2>&1 < /dev/null & )
      t0=$(date +%s); ok=0
      while [ $(( $(date +%s) - t0 )) -lt "$WAIT" ]; do
        if "$DIST/bin/nodetool" -h 127.0.0.1 -p "$jmx" status 2>/dev/null | grep -q "^UN  $ip "; then ok=1; break; fi
        if [ -f "$d/logs/stdout.log" ] && grep -q "Exception encountered during startup\|Cannot start node" "$d/logs/stdout.log"; then echo "$n failed to start:"; grep -m3 "Exception\|Cannot" "$d/logs/stdout.log"; exit 1; fi
        sleep 2
      done
      [ $ok = 1 ] && echo "$n up (pid $(cat "$d/cassandra.pid" 2>/dev/null), $(( $(date +%s) - t0 )) s)" || { echo "$n not UN after $WAIT s"; exit 1; }
    done
    ;;
  stop)
    i=0
    for n in $NODES; do
      i=$((i + 1)); d=$(dir_of $i)
      if [ -f "$d/cassandra.pid" ]; then pid=$(cat "$d/cassandra.pid"); kill -TERM "$pid" 2>/dev/null && echo "$n: TERM $pid"; fi
    done
    i=0
    for n in $NODES; do
      i=$((i + 1)); d=$(dir_of $i)
      [ -f "$d/cassandra.pid" ] || continue
      pid=$(cat "$d/cassandra.pid"); t0=$(date +%s)
      while kill -0 "$pid" 2>/dev/null && [ $(( $(date +%s) - t0 )) -lt 60 ]; do sleep 1; done
      kill -0 "$pid" 2>/dev/null && { kill -KILL "$pid"; echo "$n: KILL $pid"; }
      rm -f "$d/cassandra.pid"
    done
    ;;
  status) "$DIST/bin/nodetool" -h 127.0.0.1 -p "$(jmx_of 1)" status ;;
  pids) i=0; for n in $NODES; do i=$((i + 1)); d=$(dir_of $i); echo "$n $(cat "$d/cassandra.pid" 2>/dev/null || echo -)"; done ;;
  wipe)
    i=0
    for n in $NODES; do i=$((i + 1)); d=$(dir_of $i); rm -rf "$d/data" "$d/commitlog" "$d/saved_caches" "$d/hints" "$d/logs" "$d/sigphi" "$d/agent-raw"; mkdir -p "$d/data" "$d/commitlog" "$d/saved_caches" "$d/hints" "$d/logs" "$d/sigphi" "$d/agent-raw"; done
    echo wiped ;;
  *) echo "usage: cluster.sh start|stop|status|pids|wipe"; exit 2 ;;
esac
