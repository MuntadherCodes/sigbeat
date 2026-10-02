#!/usr/bin/env bash
# faults/status.sh -- print the current fault state of this node as one JSON line.
#
#   status.sh
#
# Reads only; never changes state. Fields: the live cgroup/dm/tc/systemd state,
# the alt-mechanism pid files, the active-fault markers written by inject.sh,
# and counts of stray stress-ng/fio processes. Exit 0 always (unless node.env
# is unreadable). DRYRUN=1 reads the simulated store (see lib.sh).
set -euo pipefail

LOG_PREFIX=status
# shellcheck source-path=SCRIPTDIR
# shellcheck source=lib.sh
. "$(dirname "$(readlink -f "$0")")/lib.sh"

load_env

# soft readers: never fail (status must always print), "?" when unavailable
soft_cg() { # soft_cg <file>
    if is_dry; then cg_read "$1"; return; fi
    local f="$CASS_CGROUP/$1"
    if [ -r "$f" ]; then cat "$f"; else echo "?"; fi
}
soft_dm() {
    if is_dry; then dm_table; return; fi
    dmsetup table "$DM_DEV" 2>/dev/null || echo ""
}
soft_tc() {
    if is_dry; then tc_show; return; fi
    tc qdisc show dev "$IFACE" 2>/dev/null || echo ""
}

cpu_max=$(soft_cg cpu.max | tr -s ' ')
mem_high=$(soft_cg memory.high)
mem_cur=$(soft_cg memory.current)
[[ "$mem_cur" =~ ^[0-9]+$ ]] || mem_cur=0
dm=$(soft_dm)
dm_delays=$(dm_delay_fields "$dm")
dm_ms=0
for f in $dm_delays; do
    if [[ "$f" =~ ^[0-9]+$ ]] && [ "$f" -gt "$dm_ms" ]; then dm_ms=$f; fi
done
tc=$(soft_tc | head -n1)
netem=false
printf '%s' "$tc" | grep -q netem && netem=true
cpu_quota=false
case "$cpu_max" in max*) ;; *) cpu_quota=true ;; esac
mem_limited=false
[ "$mem_high" != "max" ] && mem_limited=true
cass=false
cass_active && cass=true
listening=false
port7000_listening && listening=true

count_procs() { # count_procs <name>
    if is_dry; then echo 0; return; fi
    local n
    n=$(pgrep -c -x "$1" 2>/dev/null || true)
    echo "${n:-0}"
}

pid_or_null() { # pid_or_null <procname>
    if proc_alive "$1"; then proc_pid "$1"; else echo null; fi
}

markers="{"
first=1
for f in cpu mem disk net crash; do
    m=$(active_marker "$f")
    [ -n "$m" ] || continue
    [ $first -eq 1 ] || markers+=","
    first=0
    markers+="\"$f\":$m"
done
markers+="}"

any=false
if $cpu_quota || $mem_limited || [ "$dm_ms" -gt 0 ] || $netem || ! $cass || \
    proc_alive stress-cpu || proc_alive stress-vm || proc_alive fio; then
    any=true
fi

printf '{"node":%s,"t":%s,"any_fault":%s,' "$(json_str "$NODE")" "$(now_ms)" "$any"
printf '"cpu":{"cpu_max":%s,"quota_active":%s,"stress_pid":%s},' "$(json_str "$cpu_max")" "$cpu_quota" "$(pid_or_null stress-cpu)"
printf '"mem":{"memory_high":%s,"memory_current":%s,"limited":%s,"stress_pid":%s,"swap":%s},' \
    "$(json_str "$mem_high")" "${mem_cur:-0}" "$mem_limited" "$(pid_or_null stress-vm)" "$(swap_state_json)"
printf '"disk":{"dm_table":%s,"delay_ms":%s,"fio_pid":%s},' "$(json_str "$dm")" "$dm_ms" "$(pid_or_null fio)"
printf '"net":{"iface":%s,"qdisc":%s,"netem":%s},' "$(json_str "$IFACE")" "$(json_str "$tc")" "$netem"
printf '"cassandra":{"active":%s,"listening_7000":%s},' "$cass" "$listening"
printf '"stray":{"stress-ng":%s,"fio":%s},' "$(count_procs stress-ng)" "$(count_procs fio)"
printf '"markers":%s}\n' "$markers"
