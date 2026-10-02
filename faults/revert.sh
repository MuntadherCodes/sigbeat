#!/usr/bin/env bash
# faults/revert.sh -- undo faults injected by inject.sh on this node.
#
#   revert.sh <cpu|mem|disk|net|crash|all>
#
# Reverts both the primary and the alt mechanism of the named fault (the
# caller need not know which one was used); `all` reverts everything and
# kills stray stress-ng / fio processes. Idempotent: reverting nothing is a
# success. Every revert is verified by reading the state back. Prints exactly
# one JSON line on stdout:
#   {"ok":true,"fault":"cpu","severity":null,"mechanism":"cgroup-cpu.max",
#    "params":{"reverted":[...],...},"t":<epoch ms after revert+verify>,"node":"n07"}
# or {"ok":false,"error":"..."} with a non-zero exit.
#
# Runs as root on a Cassandra node; sources /etc/sigphi/node.env. DRYRUN=1
# echoes commands instead of executing them (see lib.sh).
set -euo pipefail

LOG_PREFIX=revert
# shellcheck source-path=SCRIPTDIR
# shellcheck source=lib.sh
. "$(dirname "$(readlink -f "$0")")/lib.sh"

FAULT=${1:-}
case "$FAULT" in
    cpu | mem | disk | net | crash | all) ;;
    *) fail "usage: revert.sh <cpu|mem|disk|net|crash|all>" ;;
esac

load_env

REVERTED=() # mechanisms actually undone (state changed)
DETAILS=()  # extra "key":value pairs for params

reverted() { REVERTED+=("$1"); }
detail() { DETAILS+=("$1"); }

# --- cpu ---------------------------------------------------------------------

revert_cpu() {
    local orig="$STATE_DIR/cpu.max.orig" want cur back
    cur=$(cg_read cpu.max | tr -s ' ')
    want="max 100000"
    if [ -f "$orig" ]; then want=$(tr -s ' ' < "$orig"); fi
    case "$want" in max*) ;; *) want="max 100000" ;; esac # never "restore" a leftover quota
    if [ "$cur" != "$want" ]; then
        cg_write cpu.max "$want"
        reverted "cgroup-cpu.max"
    fi
    back=$(cg_read cpu.max | tr -s ' ')
    case "$back" in
        max*) ;;
        *) fail "cpu.max readback '$back' still carries a quota" ;;
    esac
    rm -f "$orig"
    detail "\"cpu_max\":$(json_str "$back")"
    if proc_alive stress-cpu; then proc_stop stress-cpu; reverted "stress-ng-cpu"; fi
    rm -f "$(proc_pidfile stress-cpu)"
    unmark_active cpu
}

# --- mem ---------------------------------------------------------------------

revert_mem() {
    local cur back
    cur=$(cg_read memory.high)
    if [ "$cur" != "max" ]; then
        cg_write memory.high max
        reverted "cgroup-memory.high"
    fi
    back=$(cg_read memory.high)
    [ "$back" = "max" ] || fail "memory.high readback '$back' != 'max'"
    detail "\"memory_high\":$(json_str "$back")"
    if proc_alive stress-vm; then proc_stop stress-vm; reverted "stress-ng-vm"; fi
    rm -f "$(proc_pidfile stress-vm)"
    unmark_active mem
}

# --- disk --------------------------------------------------------------------

revert_disk() {
    local table target fields f back new
    table=$(dm_table)
    target=$(printf '%s\n' "$table" | awk '{ print $3 }')
    [ "$target" = "delay" ] || fail "$DM_DEV table is not a dm-delay target: '$table'"
    fields=$(dm_delay_fields "$table")
    for f in $fields; do
        if [ "$f" != "0" ]; then
            new=$(dm_with_delay "$table" 0)
            dm_load "$new"
            reverted "dm-delay"
            break
        fi
    done
    back=$(dm_table)
    for f in $(dm_delay_fields "$back"); do
        [ "$f" = "0" ] || fail "dmsetup table readback still delayed: '$back'"
    done
    detail "\"dm_table\":$(json_str "$back")"
    if proc_alive fio; then proc_stop fio; reverted "fio-randwrite"; fi
    rm -f "$(proc_pidfile fio)"
    if is_dry; then
        log "[dryrun] rm -rf $DATA_DIR/fio-contention"
    elif [ -d "$DATA_DIR/fio-contention" ]; then
        rm -rf "$DATA_DIR/fio-contention"
    fi
    unmark_active disk
}

# --- net ---------------------------------------------------------------------

revert_net() {
    local out
    out=$(tc_show)
    if printf '%s' "$out" | grep -q netem; then
        tc_root_del
        reverted "tc-netem"
    fi
    out=$(tc_show)
    if printf '%s' "$out" | grep -q netem; then
        fail "netem still present on $IFACE after delete: '$out'"
    fi
    detail "\"qdisc\":$(json_str "$(printf '%s' "$out" | head -n1)")"
    unmark_active net
}

# --- crash -------------------------------------------------------------------

revert_crash() {
    if ! cass_active; then
        cass_start
        reverted "systemctl-kill"
    fi
    wait_for "${CRASH_START_TIMEOUT:-300}" "cassandra to listen on port 7000" port7000_listening
    cass_active || fail "cassandra.service is not active after start"
    detail "\"cassandra_active\":true,\"listening_7000\":true"
    unmark_active crash
}

# --- dispatch ----------------------------------------------------------------

mechanism_of() { # mechanism_of <fault> -> primary mechanism name
    case "$1" in
        cpu) echo "cgroup-cpu.max" ;;
        mem) echo "cgroup-memory.high" ;;
        disk) echo "dm-delay" ;;
        net) echo "tc-netem" ;;
        crash) echo "systemctl-kill" ;;
        all) echo "all" ;;
    esac
}

if [ "$FAULT" = all ]; then
    revert_cpu
    revert_mem
    revert_disk
    revert_net
    revert_crash
    n_stress=$(kill_stray stress-ng)
    n_fio=$(kill_stray fio)
    detail "\"stray_killed\":{\"stress-ng\":$n_stress,\"fio\":$n_fio}"
    rm -f "$STATE_DIR"/*.pid "$STATE_DIR"/active.*
else
    "revert_$FAULT"
fi

rev_json="["
for i in "${!REVERTED[@]}"; do
    [ "$i" -gt 0 ] && rev_json+=","
    rev_json+=$(json_str "${REVERTED[$i]}")
done
rev_json+="]"
params="{\"reverted\":$rev_json"
for d in "${DETAILS[@]}"; do params+=",$d"; done
params+="}"

printf '{"ok":true,"fault":%s,"severity":null,"mechanism":%s,"params":%s,"t":%s,"node":%s}\n' \
    "$(json_str "$FAULT")" "$(json_str "$(mechanism_of "$FAULT")")" "$params" "$(now_ms)" "$(json_str "$NODE")"
