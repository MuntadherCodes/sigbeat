#!/usr/bin/env bash
# faults/lib.sh -- shared helpers for inject.sh, revert.sh, status.sh.
# Sourced, never executed. Every caller runs with `set -euo pipefail`.
#
# Environment:
#   NODE_ENV   path of the node environment file (default /etc/sigphi/node.env)
#   DRYRUN=1   echo every state-changing command to stderr instead of running
#              it, and read/write a simulated state store instead of the kernel
#   STATE_DIR  where pid files, saved originals and active-fault markers live
#              (default /run/sigphi-faults; a temp dir under DRYRUN)
# shellcheck shell=bash

: "${NODE_ENV:=/etc/sigphi/node.env}"
: "${DRYRUN:=0}"
if [ "$DRYRUN" = "1" ]; then
    : "${STATE_DIR:=${TMPDIR:-/tmp}/sigphi-faults-dry}"
else
    : "${STATE_DIR:=/run/sigphi-faults}"
fi
DRY="$STATE_DIR/dry" # simulated kernel state under DRYRUN

# --- output ------------------------------------------------------------------

json_escape() { # json_escape <string> -> escaped string (no quotes)
    local s=$1
    s=${s//\\/\\\\}
    s=${s//\"/\\\"}
    s=${s//$'\n'/\\n}
    s=${s//$'\r'/\\r}
    s=${s//$'\t'/\\t}
    printf '%s' "$s"
}

json_str() { # json_str <string> -> "quoted"
    printf '"%s"' "$(json_escape "$1")"
}

now_ms() { # epoch milliseconds on this node's clock
    date +%s%3N
}

fail() { # fail <message>: one failure JSON line on stdout, non-zero exit
    printf '{"ok":false,"error":%s,"node":%s,"t":%s}\n' \
        "$(json_str "$1")" "$(json_str "${NODE:-unknown}")" "$(now_ms)"
    exit 1
}

log() { # log <message>: diagnostics go to stderr, stdout is the JSON line
    printf '%s: %s\n' "${LOG_PREFIX:-faults}" "$*" >&2
}

is_dry() { [ "$DRYRUN" = "1" ]; }

run() { # run <cmd...>: execute, or echo under DRYRUN
    if is_dry; then
        log "[dryrun] $*"
        return 0
    fi
    "$@"
}

# --- environment -------------------------------------------------------------

load_env() {
    [ -r "$NODE_ENV" ] || fail "cannot read $NODE_ENV"
    # shellcheck disable=SC1090
    . "$NODE_ENV"
    local v
    for v in NODE IFACE CASS_CGROUP DM_DEV DATA_DIR; do
        [ -n "${!v:-}" ] || fail "$v is not set in $NODE_ENV"
    done
    : "${SWAPFILE:=/swapfile}"
    : "${CASSANDRA_HOME:=/opt/cassandra}"
    if ! is_dry && [ "$(id -u)" -ne 0 ]; then
        fail "must run as root (use sudo -n)"
    fi
    mkdir -p "$STATE_DIR"
    if is_dry; then mkdir -p "$DRY"; fi
}

# --- active-fault markers ----------------------------------------------------

mark_active() { # mark_active <fault> <mechanism> <params-json>
    printf '{"fault":"%s","mechanism":"%s","params":%s,"t":%s}\n' \
        "$1" "$2" "$3" "$(now_ms)" > "$STATE_DIR/active.$1"
}

unmark_active() { rm -f "$STATE_DIR/active.$1"; }

active_marker() { # active_marker <fault> -> JSON or empty
    [ -f "$STATE_DIR/active.$1" ] && cat "$STATE_DIR/active.$1" || true
}

# --- cgroup v2 ---------------------------------------------------------------

dry_cg_default() {
    case "$1" in
        cpu.max) echo "max 100000" ;;
        memory.high | memory.max | memory.swap.max) echo "max" ;;
        memory.current) echo 1207959552 ;;
        memory.swap.current) echo 0 ;;
        cpuset.cpus.effective) echo "0-1" ;;
        *) echo "" ;;
    esac
}

cg_read() { # cg_read <file>  (relative to CASS_CGROUP)
    if is_dry; then
        if [ -f "$DRY/cg.$1" ]; then cat "$DRY/cg.$1"; else dry_cg_default "$1"; fi
        return 0
    fi
    local f="$CASS_CGROUP/$1"
    [ -r "$f" ] || fail "$f not readable (is cassandra.service running with accounting on?)"
    cat "$f"
}

cg_write() { # cg_write <file> <value>
    local f="$CASS_CGROUP/$1"
    if is_dry; then
        log "[dryrun] echo '$2' > $f"
        printf '%s\n' "$2" > "$DRY/cg.$1"
        return 0
    fi
    [ -w "$f" ] || fail "$f not writable"
    printf '%s\n' "$2" > "$f" || fail "write '$2' to $f failed"
}

# --- device-mapper delay -----------------------------------------------------

dm_table() { # current table of $DM_DEV, e.g. "0 41943040 delay 7:0 0 0"
    if is_dry; then
        if [ -f "$DRY/dm.table" ]; then cat "$DRY/dm.table"; else echo "0 41943040 delay 7:0 0 0"; fi
        return 0
    fi
    dmsetup table "$DM_DEV" 2>/dev/null || fail "dmsetup table $DM_DEV failed (device absent?)"
}

dm_load() { # dm_load <table>: reload -> suspend -> resume (device is never left suspended)
    local table=$1
    if is_dry; then
        log "[dryrun] dmsetup reload $DM_DEV --table '$table' && dmsetup suspend $DM_DEV && dmsetup resume $DM_DEV"
        printf '%s\n' "$table" > "$DRY/dm.table"
        return 0
    fi
    # The inactive table is loaded first so that a bad table fails before the
    # device is suspended; suspend/resume then swaps it in (brief I/O stall).
    dmsetup reload "$DM_DEV" --table "$table" || fail "dmsetup reload failed for table '$table'"
    if ! dmsetup suspend "$DM_DEV"; then
        dmsetup clear "$DM_DEV" || true
        fail "dmsetup suspend $DM_DEV failed"
    fi
    dmsetup resume "$DM_DEV" || fail "dmsetup resume $DM_DEV failed -- DEVICE MAY BE SUSPENDED, run: dmsetup resume $DM_DEV"
    local st
    st=$(dmsetup info -c --noheadings -o suspended "$DM_DEV" 2>/dev/null || echo "?")
    [ "$st" = "Active" ] || fail "$DM_DEV is not Active after resume (state: $st)"
}

dm_with_delay() { # dm_with_delay <table> <ms> -> same table with every delay field = ms
    # dm-delay table: <start> <len> delay <dev> <off> <ms> [<wdev> <woff> <wms> [<fdev> <foff> <fms>]]
    printf '%s\n' "$1" | awk -v ms="$2" '{ for (i = 4; i + 2 <= NF; i += 3) $(i + 2) = ms; print }'
}

dm_delay_fields() { # dm_delay_fields <table> -> the delay values, space separated
    printf '%s\n' "$1" | awk '{ s = ""; for (i = 4; i + 2 <= NF; i += 3) s = s (s == "" ? "" : " ") $(i + 2); print s }'
}

# --- tc / netem --------------------------------------------------------------

tc_show() {
    if is_dry; then
        if [ -f "$DRY/tc" ]; then cat "$DRY/tc"; else echo "qdisc fq_codel 0: root refcnt 2 limit 10240p flows 1024 quantum 1514"; fi
        return 0
    fi
    tc qdisc show dev "$IFACE" || fail "tc qdisc show dev $IFACE failed"
}

tc_netem_replace() { # tc_netem_replace <delay_ms> <jitter_ms> <loss_pct>
    local d=$1 j=$2 l=$3
    local -a args=(qdisc replace dev "$IFACE" root netem delay "${d}ms" "${j}ms")
    if [ "$l" != "0" ]; then args+=(loss "${l}%"); fi
    if is_dry; then
        log "[dryrun] tc ${args[*]}"
        # mimic real tc output so the verifier is exercised
        local line="qdisc netem 8001: root refcnt 2 limit 1000 delay ${d}ms  ${j}ms"
        if [ "$l" != "0" ]; then line="$line loss ${l}%"; fi
        printf '%s\n' "$line" > "$DRY/tc"
        return 0
    fi
    tc "${args[@]}" || fail "tc ${args[*]} failed"
}

tc_root_del() {
    if is_dry; then
        log "[dryrun] tc qdisc del dev $IFACE root"
        rm -f "$DRY/tc"
        return 0
    fi
    # "No such file" / "handle of zero" mean there is no explicit root qdisc.
    tc qdisc del dev "$IFACE" root 2>/dev/null || true
}

tc_time_pat() { # tc_time_pat <ms> -> regex matching how tc prints that time
    local ms=$1
    if [ $((ms % 1000)) -eq 0 ] && [ "$ms" -ge 1000 ]; then
        printf '(%s(\\.0)?ms|%s(\\.0)?s)' "$ms" "$((ms / 1000))"
    else
        printf '%s(\\.0)?ms' "$ms"
    fi
}

tc_netem_matches() { # tc_netem_matches <delay_ms> <jitter_ms> <loss_pct> <tc-output>
    local d=$1 j=$2 l=$3 out=$4
    local pat
    pat="netem .*delay $(tc_time_pat "$d")[[:space:]]+$(tc_time_pat "$j")"
    printf '%s' "$out" | grep -Eq "$pat" || return 1
    if [ "$l" != "0" ]; then
        printf '%s' "$out" | grep -Eq "loss ${l}(\\.0)?%" || return 1
    else
        ! printf '%s' "$out" | grep -Eq "loss "
    fi
}

# --- systemd / cassandra -----------------------------------------------------

cass_active() {
    if is_dry; then [ ! -f "$DRY/cass.down" ]; return; fi
    systemctl is-active --quiet cassandra.service
}

cass_pid() {
    if is_dry; then echo 4242; return 0; fi
    systemctl show -p MainPID --value cassandra.service 2>/dev/null || echo 0
}

cass_kill() {
    if is_dry; then
        log "[dryrun] systemctl kill -s KILL cassandra.service"
        touch "$DRY/cass.down"
        return 0
    fi
    systemctl kill -s KILL cassandra.service || fail "systemctl kill -s KILL cassandra.service failed"
}

cass_start() {
    if is_dry; then
        log "[dryrun] systemctl reset-failed cassandra.service; systemctl start cassandra.service"
        rm -f "$DRY/cass.down"
        return 0
    fi
    systemctl reset-failed cassandra.service 2>/dev/null || true
    systemctl start cassandra.service || fail "systemctl start cassandra.service failed"
}

port7000_listening() {
    if is_dry; then [ ! -f "$DRY/cass.down" ]; return; fi
    [ -n "$(ss -ltnH 'sport = :7000' 2>/dev/null)" ]
}

wait_for() { # wait_for <seconds> <description> <cmd...>: poll every second
    local secs=$1 what=$2; shift 2
    local i
    for ((i = 0; i < secs; i++)); do
        if "$@"; then return 0; fi
        is_dry && return 0
        sleep 1
    done
    "$@" || fail "timeout after ${secs}s waiting for $what"
}

# --- background contention processes (alt mechanisms) ----------------------

proc_pidfile() { printf '%s/%s.pid' "$STATE_DIR" "$1"; }

proc_alive() { # proc_alive <name>
    local pf
    pf=$(proc_pidfile "$1")
    [ -f "$pf" ] || return 1
    if is_dry; then return 0; fi
    kill -0 "$(cat "$pf")" 2>/dev/null
}

proc_pid() { # proc_pid <name> -> pid or 0
    local pf
    pf=$(proc_pidfile "$1")
    if [ -f "$pf" ]; then cat "$pf"; else echo 0; fi
}

proc_start() { # proc_start <name> <cmd...>: setsid+nohup, pid file, must survive 1 s
    local name=$1; shift
    local pf
    pf=$(proc_pidfile "$name")
    if proc_alive "$name"; then proc_stop "$name"; fi
    if is_dry; then
        log "[dryrun] setsid nohup $* >$STATE_DIR/$name.log 2>&1 &"
        echo 99999 > "$pf"
        return 0
    fi
    command -v "$1" >/dev/null 2>&1 || fail "$1 not installed"
    setsid nohup "$@" > "$STATE_DIR/$name.log" 2>&1 < /dev/null &
    echo $! > "$pf"
    sleep 1
    if ! kill -0 "$(cat "$pf")" 2>/dev/null; then
        rm -f "$pf"
        fail "$name exited immediately: $(tail -n 3 "$STATE_DIR/$name.log" 2>/dev/null | tr '\n' ' ')"
    fi
}

proc_stop() { # proc_stop <name>: TERM the process group, then KILL; idempotent
    local name=$1 pf pid i
    pf=$(proc_pidfile "$name")
    [ -f "$pf" ] || return 0
    pid=$(cat "$pf")
    if is_dry; then
        log "[dryrun] kill -TERM -- -$pid; kill -KILL -- -$pid"
        rm -f "$pf"
        return 0
    fi
    kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
    for ((i = 0; i < 20; i++)); do
        kill -0 "$pid" 2>/dev/null || break
        sleep 0.5
    done
    kill -KILL -- "-$pid" 2>/dev/null || kill -KILL "$pid" 2>/dev/null || true
    rm -f "$pf"
}

kill_stray() { # kill_stray <process-name>: kill every process of that name; prints count
    local n=0
    if is_dry; then
        log "[dryrun] pkill -KILL -x $1"
        echo 0
        return 0
    fi
    n=$(pgrep -c -x "$1" 2>/dev/null || true)
    [ -n "$n" ] || n=0
    if [ "$n" -gt 0 ]; then pkill -KILL -x "$1" 2>/dev/null || true; fi
    echo "$n"
}

# --- swap --------------------------------------------------------------------

swap_state_json() { # -> {"swap_active":bool,"swap_total_bytes":N,"swap_used_bytes":N,"swapfile":"..."}
    local total=0 used=0 active=false
    if is_dry; then
        total=2147483648; active=true
    elif [ -r /proc/swaps ]; then
        # /proc/swaps sizes are in KiB
        local line
        line=$(awk -v f="$SWAPFILE" 'NR > 1 && $1 == f { print $3, $4 }' /proc/swaps)
        if [ -n "$line" ]; then
            active=true
            total=$(( ${line%% *} * 1024 ))
            used=$(( ${line##* } * 1024 ))
        fi
    fi
    printf '{"swap_active":%s,"swap_total_bytes":%s,"swap_used_bytes":%s,"swapfile":%s}' \
        "$active" "$total" "$used" "$(json_str "$SWAPFILE")"
}

swap_active() { [ "$(swap_state_json | grep -o '"swap_active":true' || true)" != "" ]; }
