#!/usr/bin/env bash
# SPEC.md 7.4: write the three nodes' configuration (conf/, data dirs, the adapter's -Dsigphi.* lines) and the agents' configs.
#   setup.sh <shadow|convict|stock> [extra -Dsigphi.key=value ...]
# stock = the unmodified failure detector (no failure_detector line, no -Dsigphi options); the jar still sits in lib/.
set -euo pipefail
source "$(dirname "$0")/local3.conf"
MODE=${1:-shadow}; shift || true
EXTRA="$*"
RUN=${RUN:-run}        # the adapter's output directory of this run: node<i>/sigphi/$RUN (a new one per restart)
[ -f "$JAR" ] || { echo "adapter jar missing: $JAR (mvn -q -DskipTests package in sigphi/cassandra)"; exit 1; }
cp "$JAR" "$DIST/lib/"
i=0
for n in $NODES; do
  i=$((i + 1)); ip=$(ip_of $i); d=$(dir_of $i); jmx=$(jmx_of $i); hook=$(hook_of $i)
  mkdir -p "$d/conf" "$d/data" "$d/commitlog" "$d/saved_caches" "$d/hints" "$d/logs" "$d/sigphi/$RUN" "$d/agent-raw"
  cp "$DIST"/conf/*.options "$DIST"/conf/*.xml "$DIST"/conf/*.properties "$DIST"/conf/cassandra-env.sh "$DIST"/conf/cassandra-jaas.config "$DIST"/conf/hotspot_compiler "$d/conf/" 2>/dev/null || true
  python3 - "$DIST/conf/cassandra.yaml" "$d/conf/cassandra.yaml" "$ip" "$d" "$MODE" <<'EOF'
import re, sys
src, dst, ip, d, mode = sys.argv[1:]
y = open(src).read()
def set_key(text, key, value):
    pat = re.compile(r"^(#\s*)?" + re.escape(key) + r":.*$", re.M)
    if pat.search(text):
        return pat.sub(f"{key}: {value}", text, count=1)
    return text + f"\n{key}: {value}\n"
y = set_key(y, "cluster_name", "'sigphi-local'")
y = set_key(y, "listen_address", ip)
y = set_key(y, "rpc_address", ip)
y = set_key(y, "auto_snapshot", "false")
y = set_key(y, "num_tokens", "16")
y = re.sub(r'- seeds: ".*?"', '- seeds: "127.0.0.1:7000"', y)
# the directories: the defaults are commented lists; append explicit values
y = re.sub(r"^#?\s*data_file_directories:.*\n(#\s*- .*\n)*", "", y, flags=re.M)
for k in ("commitlog_directory", "saved_caches_directory", "hints_directory"):
    y = re.sub(r"^#?\s*" + k + r":.*\n", "", y, flags=re.M)
y += f"\ndata_file_directories:\n    - {d}/data\ncommitlog_directory: {d}/commitlog\nsaved_caches_directory: {d}/saved_caches\nhints_directory: {d}/hints\n"
if mode != "stock":
    y = set_key(y, "failure_detector", "io.sigphi.cassandra.SigPhiFailureDetector")
open(dst, "w").write(y)
EOF
  sed -i "s/^JMX_PORT=\"7199\"/JMX_PORT=\"$jmx\"/" "$d/conf/cassandra-env.sh"
  # the adapter's properties (jvm-server.options is read by every Java version)
  sed -i '/-Dsigphi\./d' "$d/conf/jvm-server.options"
  if [ "$MODE" != "stock" ]; then
    {
      echo "-Dsigphi.mode=$MODE"
      echo "-Dsigphi.node=$n"
      echo "-Dsigphi.nodemap=$NODEMAP"
      echo "-Dsigphi.agent=127.0.0.1:$hook"
      echo "-Dsigphi.agent_port=9114"
      echo "-Dsigphi.port=9115"
      echo "-Dsigphi.model=$BASE/model.json"
      echo "-Dsigphi.config=$BASE/config.json"
      echo "-Dsigphi.out=$d/sigphi/$RUN"
      echo "-Dsigphi.record_intervals=true"
      echo "-Dsigphi.keyspace=keyspace1"
      echo "-Dsigphi.table=standard1"
      for x in $EXTRA; do echo "$x"; done
    } >> "$d/conf/jvm-server.options"
  fi
  cat > "$d/agent.json" <<EOF
{
  "host": "$n",
  "arm": "local",
  "iface": "lo",
  "data_dir": "$d/data",
  "cassandra_unit": "",
  "keyspace": "keyspace1",
  "table": "standard1",
  "out_dir": "$d/agent-raw",
  "raw": true,
  "bind": "$ip",
  "port": 9114,
  "hook_bind": "127.0.0.1",
  "hook_port": $hook,
  "hook_deadline_ms": 3000,
  "jolokia_url": "",
  "interval_s": 10,
  "internode_port": 7000,
  "http": true
}
EOF
  echo "node $n: ip $ip jmx $jmx hook $hook dir $d mode $MODE"
done
