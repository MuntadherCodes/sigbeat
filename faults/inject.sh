#!/usr/bin/env bash
# faults/inject.sh -- inject one fail-slow fault (or a crash) on this node.
#
#   inject.sh <cpu|mem|disk|net|crash> <low|med|high> [--mechanism primary|alt]
#
# Mechanisms and parameters are those of docs/PROTOCOL.md section 4. Every
# injection is verified by reading the state back; on success exactly one JSON
# line is printed on stdout:
#   {"ok":true,"fault":"cpu","severity":"med","mechanism":"cgroup-cpu.max",
#    "params":{...},"t":<epoch ms after apply+verify>,"node":"n07"}
# and on failure {"ok":false,"error":"..."} with a non-zero exit. Injections
# are idempotent: re-injecting re-applies the same state.
#
# Runs as root on a Cassandra node; sources /etc/sigphi/node.env.
# DRYRUN=1 echoes commands instead of executing them (see lib.sh).
set -euo pipefail

LOG_PREFIX=inject
# shellcheck source-path=SCRIPTDIR
# shellcheck source=lib.sh
. "$(dirname "$(readlink -f "$0")")/lib.sh"

usage() {
    fail "usage: inject.sh <cpu|mem|disk|net|crash> <low|med|high> [--mechanism primary|alt]"
}

FAULT=${1:-}
SEV=${2:-}
MECH=primary
shift $(( $# >= 2 ? 2 : $# ))
while [ $# -gt 0 ]; do
    case "$1" in
        --mechanism) MECH=${2:-}; shift 2 ;;
        --mechanism=*) MECH=${1#--mechanism=}; shift ;;
        *) usage ;;
    esac
done

case "$FAULT" in
    cpu | mem | disk | net) ;;
    crash) [ -n "$SEV" ] || SEV=null ;;
    *) usage ;;
esac
case "$SEV" in
    low | med | high) ;;
    null | -) [ "$FAULT" = crash ] || usage ;;
    *) usage ;;
esac
case "$MECH" in primary | alt) ;; *) usage ;; esac

load_env

emit_ok() { # emit_ok <mechanism> <params-json>
    local sev_json
    if [ "$SEV" = null ] || [ "$SEV" = - ]; then sev_json=null; else sev_json=$(json_str "$SEV"); fi
    mark_active "$FAULT" "$1" "$2"
    printf '{"ok":true,"fault":%s,"severity":%s,"mechanism":%s,"params":%s,"t":%s,"node":%s}\n' \
        "$(json_str "$FAULT")" "$sev_json" "$(json_str "$1")" "$2" "$(now_ms)" "$(json_str "$NODE")"
}

# --- cpu ---------------------------------------------------------------------

inject_cpu_primary() {
    local quota
    case "$SEV" in
        low) quota="100000 200000" ;;  # 50 % of a 2 vCPU host = one core
        med) quota="50000 200000" ;;   # 25 %
        high) quota="20000 200000" ;;  # 10 %
    esac
    local orig="$STATE_DIR/cpu.max.orig"
    # remember the pre-fault value once (not on re-injection)
    if [ ! -f "$orig" ]; then cg_read cpu.max > "$orig"; fi
    cg_write cpu.max "$quota"
    local back
    back=$(cg_read cpu.max | tr -s ' ')
    [ "$back" = "$quota" ] || fail "cpu.max readback '$back' != '$quota'"
    emit_ok "cgroup-cpu.max" "{\"quota\":$(json_str "$quota"),\"cgroup\":$(json_str "$CASS_CGROUP")}"
}

inject_cpu_alt() {
    local load workers cpus
    case "$SEV" in low) load=50 ;; med) load=75 ;; high) load=90 ;; esac
    workers=$(nproc)
    cpus=$(cg_read cpuset.cpus.effective 2>/dev/null || true)
    if [ -z "$cpus" ] && [ -r /sys/fs/cgroup/cpuset.cpus.effective ]; then
        cpus=$(cat /sys/fs/cgroup/cpuset.cpus.effective)
    fi
    [ -n "$cpus" ] || cpus="0-$((workers - 1))"
    proc_start stress-cpu stress-ng --cpu "$workers" --cpu-load "$load" --taskset "$cpus" \
        --timeout "${ALT_TIMEOUT:-1800}" --metrics-brief
    emit_ok "stress-ng-cpu" "{\"cpu_load\":$load,\"workers\":$workers,\"cpus\":$(json_str "$cpus"),\"pid\":$(proc_pid stress-cpu)}"
}

# --- mem ---------------------------------------------------------------------

inject_mem_primary() {
    local pct cur high back swap
    case "$SEV" in low) pct=90 ;; med) pct=70 ;; high) pct=50 ;; esac
    swap=$(swap_state_json)
    if ! swap_active && [ "${ALLOW_NO_SWAP:-0}" != "1" ]; then
        fail "swapfile $SWAPFILE is not active; the mem fault needs the 2 GB swapfile (ALLOW_NO_SWAP=1 to override)"
    fi
    cur=$(cg_read memory.current)
    [[ "$cur" =~ ^[0-9]+$ ]] || fail "memory.current is not a number: '$cur'"
    [ "$cur" -gt 0 ] || fail "memory.current is 0 (cassandra.service not running?)"
    # the kernel rounds memory.high down to a page; do the same so readback is exact
    high=$(( cur * pct / 100 / 4096 * 4096 ))
    cg_write memory.high "$high"
    back=$(cg_read memory.high)
    [ "$back" = "$high" ] || fail "memory.high readback '$back' != '$high'"
    local swapcur
    swapcur=$(cg_read memory.swap.current 2>/dev/null || echo 0)
    emit_ok "cgroup-memory.high" \
        "{\"memory_high_bytes\":$high,\"pct\":$pct,\"memory_current_bytes\":$cur,\"memory_swap_current_bytes\":${swapcur:-0},${swap#\{}"
}

inject_mem_alt() {
    local pct
    case "$SEV" in low) pct=60 ;; med) pct=80 ;; high) pct=95 ;; esac
    proc_start stress-vm stress-ng --vm 1 --vm-bytes "${pct}%" --vm-keep \
        --timeout "${ALT_TIMEOUT:-1800}" --metrics-brief
    emit_ok "stress-ng-vm" "{\"vm_bytes_pct\":$pct,\"vm_workers\":1,\"pid\":$(proc_pid stress-vm)}"
}

# --- disk --------------------------------------------------------------------

inject_disk_primary() {
    local ms table target new back fields f
    case "$SEV" in low) ms=20 ;; med) ms=100 ;; high) ms=500 ;; esac
    table=$(dm_table)
    target=$(printf '%s\n' "$table" | awk '{ print $3 }')
    [ "$target" = "delay" ] || fail "$DM_DEV table is not a dm-delay target: '$table'"
    new=$(dm_with_delay "$table" "$ms")
    dm_load "$new"
    back=$(dm_table)
    fields=$(dm_delay_fields "$back")
    [ -n "$fields" ] || fail "cannot parse delay fields from '$back'"
    for f in $fields; do
        [ "$f" = "$ms" ] || fail "dmsetup table readback '$back' does not carry ${ms}ms"
    done
    local dev sectors
    dev=$(printf '%s\n' "$back" | awk '{ print $4 }')
    sectors=$(printf '%s\n' "$back" | awk '{ print $2 }')
    emit_ok "dm-delay" "{\"delay_ms\":$ms,\"device\":$(json_str "$DM_DEV"),\"backing\":$(json_str "$dev"),\"sectors\":$sectors,\"table\":$(json_str "$back")}"
}

inject_disk_alt() {
    local qd dir
    case "$SEV" in low) qd=4 ;; med) qd=16 ;; high) qd=64 ;; esac
    dir="$DATA_DIR/fio-contention"
    run mkdir -p "$dir"
    proc_start fio fio --name=sigphi-contention --directory="$dir" --rw=randwrite --bs=4k \
        --iodepth="$qd" --ioengine=libaio --direct=1 --size="${FIO_SIZE:-1G}" --numjobs=1 \
        --time_based --runtime="${ALT_TIMEOUT:-1800}" --group_reporting --output="$STATE_DIR/fio.out"
    emit_ok "fio-randwrite" "{\"iodepth\":$qd,\"dir\":$(json_str "$dir"),\"bs\":\"4k\",\"pid\":$(proc_pid fio)}"
}

# --- net ---------------------------------------------------------------------

inject_net_primary() {
    local d j l out
    case "$SEV" in
        low) d=100; j=20; l=0 ;;
        med) d=500; j=100; l=1 ;;
        high) d=2000; j=500; l=5 ;;
    esac
    tc_netem_replace "$d" "$j" "$l"
    out=$(tc_show)
    tc_netem_matches "$d" "$j" "$l" "$out" || fail "tc qdisc show readback does not match delay ${d}ms ${j}ms loss ${l}%: '$out'"
    emit_ok "tc-netem" "{\"delay_ms\":$d,\"jitter_ms\":$j,\"loss_pct\":$l,\"iface\":$(json_str "$IFACE")}"
}

inject_net_alt() {
    fail "net has no alt mechanism (PROTOCOL.md section 4)"
}

# --- crash -------------------------------------------------------------------

inject_crash() {
    local pid
    pid=$(cass_pid)
    if ! cass_active; then
        log "cassandra.service already inactive; nothing to kill"
    else
        cass_kill
    fi
    wait_for 30 "cassandra.service to leave the active state" not_active
    emit_ok "systemctl-kill" "{\"signal\":\"KILL\",\"pid_before\":${pid:-0},\"unit\":\"cassandra.service\"}"
}

not_active() { ! cass_active; }

# --- dispatch ----------------------------------------------------------------

case "$FAULT" in
    crash) inject_crash ;;
    *) "inject_${FAULT}_${MECH}" ;;
esac
