#!/usr/bin/env bash
# Start or stop the three node agents (one per loopback node; hook ports 9116-9118 on 127.0.0.1, HTTP on 127.0.0.i:9114).
#   agents.sh start [c1 c2 c3] | stop [c1 ...] | status
set -uo pipefail
source "$(dirname "$0")/local3.conf"
cmd=${1:-status}; shift || true
sel=${*:-$NODES}
idx() { case "$1" in c1) echo 1;; c2) echo 2;; c3) echo 3;; esac; }
case "$cmd" in
  start)
    for n in $sel; do
      i=$(idx $n); d=$(dir_of $i)
      if [ -f "$d/agent.pid" ] && kill -0 "$(cat "$d/agent.pid")" 2>/dev/null; then echo "$n agent already running"; continue; fi
      ( nohup setsid python3 "$AGENT" --config "$d/agent.json" >> "$d/agent.log" 2>&1 < /dev/null & echo $! > "$d/agent.pid" )
      sleep 0.5
      echo "$n agent pid $(cat "$d/agent.pid")"
    done ;;
  stop)
    for n in $sel; do
      i=$(idx $n); d=$(dir_of $i)
      [ -f "$d/agent.pid" ] && { kill -TERM "$(cat "$d/agent.pid")" 2>/dev/null; echo "$n agent stopped"; rm -f "$d/agent.pid"; }
    done ;;
  status)
    for n in $NODES; do i=$(idx $n); echo "== $n"; curl -s -m 2 "http://$(ip_of $i):9114/health" || echo "no answer"; echo; done ;;
  *) echo "usage: agents.sh start|stop|status [nodes]"; exit 2 ;;
esac
