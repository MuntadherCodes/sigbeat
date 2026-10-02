#!/usr/bin/env bash
# shellcheck disable=SC2046  # javac needs the file list word-split; paths contain no spaces
# Build both detector modules.
#   ./build.sh core        -> detector/sigphi-core/target/sigphi-core-1.0.0.jar (plain javac, no network needed)
#   ./build.sh cassandra   -> detector/sigphi-cassandra/target/sigphi-cassandra-1.0.0-all.jar (needs Maven + Central)
#   ./build.sh check-cassandra -> compile sigphi-cassandra against api-stubs/ (offline sanity check)
#   ./build.sh all
# Maven is the supported path (`mvn -q package` in each module); the javac path exists so the core can be
# built and self-tested on a machine without Maven or network access.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
what="${1:-all}"

build_core() {
  local m="$HERE/sigphi-core"
  if command -v mvn >/dev/null 2>&1 && [ "${SIGPHI_NO_MAVEN:-0}" != 1 ]; then
    (cd "$m" && mvn -q -B package) && echo "built $m/target/sigphi-core-1.0.0.jar (maven)" && return
    echo "maven build failed, falling back to javac" >&2
  fi
  rm -rf "$m/target/classes" && mkdir -p "$m/target/classes"
  javac --release 11 -Xlint:all -d "$m/target/classes" $(find "$m/src/main/java" -name '*.java')
  printf 'Main-Class: io.sigphi.core.Main\nImplementation-Version: 1.0.0\n' > "$m/target/MANIFEST.MF"
  jar cfm "$m/target/sigphi-core-1.0.0.jar" "$m/target/MANIFEST.MF" -C "$m/target/classes" .
  java -jar "$m/target/sigphi-core-1.0.0.jar" selftest | tail -1
  echo "built $m/target/sigphi-core-1.0.0.jar (javac)"
}

build_cassandra() {
  local m="$HERE/sigphi-cassandra"
  command -v mvn >/dev/null 2>&1 || { echo "Maven is required to build sigphi-cassandra (needs cassandra-all from Maven Central)" >&2; exit 1; }
  (cd "$HERE/sigphi-core" && mvn -q -B install -DskipTests)
  (cd "$m" && mvn -q -B package)
  echo "built $m/target/sigphi-cassandra-1.0.0-all.jar"
}

check_cassandra() {
  # Offline compile check against the API stubs (no Maven Central needed). Not a substitute for `mvn package`.
  local m="$HERE/sigphi-cassandra" out
  out="$(mktemp -d)"
  # shellcheck disable=SC2046
  javac --release 11 -Xlint:all -cp "$HERE/sigphi-core/target/classes" -d "$out" \
    $(find "$m/api-stubs" "$m/src/main/java" -name '*.java')
  echo "sigphi-cassandra compiles against the 4.1 API stubs ($out)"
}

case "$what" in
  check-cassandra) build_core; check_cassandra ;;
  core) build_core ;;
  cassandra) build_cassandra ;;
  all) build_core; build_cassandra ;;
  *) echo "usage: $0 core|cassandra|all" >&2; exit 2 ;;
esac
