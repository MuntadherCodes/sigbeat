#!/usr/bin/env bash
# Shared helpers for the kill-test node scripts (sourced, not run).
# Settings come from /etc/sigphi-kt/fault.env (written by the kt_node Ansible role); every value can be
# overridden from the environment. DRY_RUN=1 prints the commands instead of running them.

KT_ENV=${KT_ENV:-/etc/sigphi-kt/fault.env}
# shellcheck disable=SC1090
[[ -r "$KT_ENV" ]] && source "$KT_ENV"

KT_IFACE=${KT_IFACE:-eth1}
KT_DATA_DIR=${KT_DATA_DIR:-/var/lib/cassandra/data}
KT_DM_NAME=${KT_DM_NAME:-}               # device-mapper name of the dm-delay data device (dmsetup ls)
KT_STATE_DIR=${KT_STATE_DIR:-/var/lib/sigphi-kt}
# The disk co-tenant's file sits OUTSIDE the dm-delay data device (amendment A6), on the same physical disk, so its
# I/O contends with Cassandra's at the disk but is not counted in field 7 (which reads dm-0's counters).
KT_FIO_FILE=${KT_FIO_FILE:-$KT_STATE_DIR/kt-fio.dat}
KT_FIO_FILE_MB=${KT_FIO_FILE_MB:-1024}
KT_DM_TEST_FILE=${KT_DM_TEST_FILE:-$KT_DATA_DIR/kt-dmtest.dat}   # day-1 dm-delay latency check only, then deleted
KT_DISK_IOPS=${KT_DISK_IOPS:-}           # measured on day 1 by kt-fio-baseline.sh (on KT_FIO_FILE's device)
KT_FAULT_MAX_S=${KT_FAULT_MAX_S:-900}    # every fault ends by itself after this, even if nobody reverts it

kt_log() { echo "[$(date -u +%H:%M:%S)] $*" >&2; }

kt_run() {
  if [[ "${DRY_RUN:-0}" == "1" ]]; then
    echo "+ $*"
  else
    "$@"
  fi
}

kt_need() {
  local c
  for c in "$@"; do
    command -v "$c" >/dev/null 2>&1 || { kt_log "missing command: $c"; [[ "${DRY_RUN:-0}" == "1" ]] || exit 3; }
  done
}

kt_dm_name() {
  # The dm-delay device: KT_DM_NAME, else the only 'delay' target in dmsetup.
  if [[ -n "$KT_DM_NAME" ]]; then echo "$KT_DM_NAME"; return; fi
  dmsetup table 2>/dev/null | awk -F: '$2 ~ / delay / {print $1; exit}'
}

# dm_set_delay MS: set the read, write (and flush) delay of the dm-delay data device to MS milliseconds. As in the
# campaign's faults/lib.sh, the new table is loaded first, so a bad table fails before any I/O is suspended, then
# suspend and resume swap it in; the delay is read back.
dm_set_delay() {
  local ms=$1 dm table new back f
  dm=$(kt_dm_name)
  [[ -n "$dm" ]] || { kt_log "no dm-delay device found (set KT_DM_NAME)"; return 4; }
  table=$(dmsetup table "$dm")
  # <start> <len> delay <dev> <off> <delay> [<wdev> <woff> <wdelay> [<fdev> <foff> <fdelay>]]
  new=$(awk -v ms="$ms" '{ if ($3 != "delay") { print "BAD"; exit } $6 = ms; if (NF >= 9) $9 = ms; if (NF >= 12) $12 = ms; print }' <<<"$table")
  [[ "$new" != "BAD" && -n "$new" ]] || { kt_log "unexpected table for $dm: $table"; return 4; }
  kt_log "dm-delay $dm: '$table' -> '$new'"
  kt_run dmsetup reload "$dm" --table "$new" || return 5
  kt_run dmsetup suspend "$dm" || { kt_run dmsetup clear "$dm"; return 5; }
  kt_run dmsetup resume "$dm" || { kt_log "dmsetup resume $dm failed: the device may be suspended (dmsetup resume $dm)"; return 5; }
  [[ "${DRY_RUN:-0}" == "1" ]] && return 0
  back=$(dmsetup table "$dm" | awk '{ s = ""; for (i = 6; i <= NF; i += 3) s = s " " $i; print s }')
  [[ -n "${back// /}" ]] || { kt_log "dm-delay $dm: no table to read back"; return 5; }
  for f in $back; do
    [[ "$f" == "$ms" ]] || { kt_log "dm-delay $dm reads back '$(dmsetup table "$dm")', not ${ms} ms"; return 5; }
  done
}

dm_get_delay() {
  local dm
  dm=$(kt_dm_name)
  [[ -n "$dm" ]] && dmsetup table "$dm" | awk '{print $6}'
}
