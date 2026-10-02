#!/usr/bin/env bash
# faults/measure_port7000.sh -- internode (gossip + messaging) bytes on port 7000
# over a window, from per-socket TCP counters (docs/PROTOCOL.md section 6,
# overhead (a); output line format of docs/DATA_FORMATS.md overhead.jsonl).
#
#   measure_port7000.sh <window_s> [signature_enabled true|false]
#
# Snapshots `ss -tin` for every TCP socket whose local or remote port is 7000
# at the start and at the end of the window and sums the per-socket deltas of
# bytes_received (-> bytes_in) and bytes_acked (-> bytes_out). Sockets that
# appear during the window count from zero; a socket whose counter went
# backwards (closed and re-opened with the same 4-tuple) counts its end value.
# Prints exactly one line:
#   {"kind":"port7000","t":<epoch ms at window end>,"node":"n07","window_s":60,
#    "signature_enabled":true,"bytes_in":812345,"bytes_out":799001,"sockets":22}
# DRYRUN=1 fabricates the snapshots and sleeps 0.01 s.
set -euo pipefail

LOG_PREFIX=measure
# shellcheck source-path=SCRIPTDIR
# shellcheck source=lib.sh
. "$(dirname "$(readlink -f "$0")")/lib.sh"

WINDOW=${1:-}
SIG=${2:-true}
[[ "$WINDOW" =~ ^[0-9]+$ ]] && [ "$WINDOW" -gt 0 ] || fail "usage: measure_port7000.sh <window_s> [signature_enabled true|false]"
case "$SIG" in true | false) ;; *) fail "signature_enabled must be true or false" ;; esac

# only NODE is needed; do not insist on root (ss -i works unprivileged)
[ -r "$NODE_ENV" ] || fail "cannot read $NODE_ENV"
# shellcheck disable=SC1090
. "$NODE_ENV"
[ -n "${NODE:-}" ] || fail "NODE is not set in $NODE_ENV"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

snapshot() { # snapshot <outfile>: lines "<local> <peer> <bytes_received> <bytes_acked>"
    local raw="$tmp/raw"
    if is_dry; then
        local base=$((RANDOM * 37 + 100000))
        {
            printf 'ESTAB 0 0 10.0.1.11:7000 10.0.1.12:40001 cubic bytes_acked:%s bytes_received:%s\n' "$base" "$((base - 1234))"
            printf 'ESTAB 0 0 10.0.1.11:40002 10.0.1.13:7000 cubic bytes_acked:%s bytes_received:%s\n' "$((base / 2))" "$((base / 3))"
        } > "$raw"
    else
        # -O puts each socket on one line (iproute2 >= 5.x); fall back to the
        # two-line layout, which the awk below also understands.
        if ! ss -tinHO '( sport = :7000 or dport = :7000 )' > "$raw" 2>/dev/null; then
            ss -tinH '( sport = :7000 or dport = :7000 )' > "$raw" || fail "ss -tin failed"
        fi
    fi
    awk '
        $1 ~ /^(ESTAB|SYN-SENT|SYN-RECV|FIN-WAIT-1|FIN-WAIT-2|TIME-WAIT|CLOSE-WAIT|LAST-ACK|CLOSING)$/ { key = $4 " " $5 }
        {
            for (i = 1; i <= NF; i++) {
                if ($i ~ /^bytes_received:/) { split($i, a, ":"); recv[key] = a[2] }
                else if ($i ~ /^bytes_acked:/) { split($i, a, ":"); ack[key] = a[2] }
            }
        }
        END { for (k in recv) if (k != "") print k, recv[k] + 0, ack[k] + 0 }
    ' "$raw" > "$1"
}

snapshot "$tmp/start"
if is_dry; then sleep 0.01; else sleep "$WINDOW"; fi
snapshot "$tmp/end"
t_end=$(now_ms)

read -r bytes_in bytes_out sockets < <(awk '
    NR == FNR { k = $1 " " $2; r0[k] = $3; a0[k] = $4; next }
    {
        k = $1 " " $2
        dr = $3 - (k in r0 ? r0[k] : 0); if (dr < 0) dr = $3
        da = $4 - (k in a0 ? a0[k] : 0); if (da < 0) da = $4
        bi += dr; bo += da; n++
    }
    END { print bi + 0, bo + 0, n + 0 }
' "$tmp/start" "$tmp/end")

printf '{"kind":"port7000","t":%s,"node":%s,"window_s":%s,"signature_enabled":%s,"bytes_in":%s,"bytes_out":%s,"sockets":%s}\n' \
    "$t_end" "$(json_str "$NODE")" "$WINDOW" "$SIG" "$bytes_in" "$bytes_out" "$sockets"
