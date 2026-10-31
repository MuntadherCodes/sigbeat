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
      old=$(pgrep -f "java.*node$i/conf" | head -1)
      if [ -n "$old" ]; then
        # an earlier JVM of this node is still alive (draining after a stop): wait for it, never start a second one
        t0=$(date +%s)
        while kill -0 "$old" 2>/dev/null && [ $(( $(date +%s) - t0 )) -lt 90 ]; do sleep 1; done
        if kill -0 "$old" 2>/dev/null; then echo "$n: an old JVM (pid $old) is still running; stop it first"; exit 1; fi
      fi
      rm -f "$d/cassandra.pid"
      ( export CASSANDRA_CONF="$d/conf" CASSANDRA_LOG_DIR="$d/logs" MAX_HEAP_SIZE="$HEAP" HEAP_NEWSIZE="$NEWSIZE" CASSANDRA_HOME="$DIST"
        nohup setsid "$DIST/bin/cassandra" -f -p "$d/cassandra.pid" > "$d/logs/stdout.log" 2>&1 < /dev/null & )
      t0=$(date +%s); ok=0
      while [ $(( $(date +%s) - t0 )) -lt "$WAIT" ]; do
        if [ -n "$(pgrep -f "java.*node$i/conf" | head -1)" ] && "$DIST/bin/nodetool" -h 127.0.0.1 -p "$jmx" status 2>/dev/null | grep -q "^UN  $ip "; then ok=1; break; fi
        if [ -f "$d/logs/stdout.log" ] && grep -q "Exception encountered during startup\|Cannot start node" "$d/logs/stdout.log"; then echo "$n failed to start:"; grep -m3 "Exception\|Cannot" "$d/logs/stdout.log"; exit 1; fi
        sleep 2
      done
      pid=$(pgrep -f "java.*node$i/conf" | head -1); [ -n "$pid" ] && echo "$pid" > "$d/cassandra.pid"
      [ $ok = 1 ] && echo "$n up (pid ${pid:--}, $(( $(date +%s) - t0 )) s)" || { echo "$n not UN after $WAIT s"; exit 1; }
    done
    ;;
  stop)
    i=0
    for n in $NODES; do
      i=$((i + 1))
      pid=$(pgrep -f "java.*node$i/conf" | head -1)
      if [ -n "$pid" ]; then kill -TERM "$pid" 2>/dev/null && echo "$n: TERM $pid"; fi
    done
    i=0
    for n in $NODES; do
      i=$((i + 1)); d=$(dir_of $i); t0=$(date +%s)
      while [ -n "$(pgrep -f "java.*node$i/conf" | head -1)" ] && [ $(( $(date +%s) - t0 )) -lt 90 ]; do sleep 1; done
      pid=$(pgrep -f "java.*node$i/conf" | head -1)
      if [ -n "$pid" ]; then kill -KILL "$pid"; echo "$n: KILL $pid"; sleep 1; fi
      rm -f "$d/cassandra.pid"
      echo "$n: stopped ($(( $(date +%s) - t0 )) s)"
    done
    ;;
  status) "$DIST/bin/nodetool" -h 127.0.0.1 -p "$(jmx_of 1)" status ;;
  pids) i=0; for n in $NODES; do i=$((i + 1)); echo "$n $(pgrep -f "java.*node$i/conf" | head -1)"; done ;;
  wipe)
    i=0
    for n in $NODES; do i=$((i + 1)); d=$(dir_of $i); rm -rf "$d/data" "$d/commitlog" "$d/saved_caches" "$d/hints" "$d/logs" "$d/sigphi" "$d/agent-raw"; mkdir -p "$d/data" "$d/commitlog" "$d/saved_caches" "$d/hints" "$d/logs" "$d/sigphi" "$d/agent-raw"; done
    echo wiped ;;
  *) echo "usage: cluster.sh start|stop|status|pids|wipe"; exit 2 ;;
esac
