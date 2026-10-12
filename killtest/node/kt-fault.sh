#!/usr/bin/env bash
# kt-fault.sh - inject and revert the day-6 fail-slow faults on one Cassandra node (run as root).
#
#   kt-fault.sh cpu    start QUOTA_PCT PERIOD_MS WORKERS   stress-ng in its own cgroup (cpu.max = QUOTA*PERIOD PERIOD)
#   kt-fault.sh mem    start LEAVE_MB SLACK_MB             memory hog leaving LEAVE_MB of page cache
#   kt-fault.sh disk   start IOPS_FRAC BS IODEPTH          fio random reads capped at IOPS_FRAC x measured IOPS
#   kt-fault.sh ddelay start MS                            dm-delay on reads and writes
#   kt-fault.sh net    start DELAY_MS LOSS_PCT             netem on the VPC interface
#   kt-fault.sh <fault> stop
#   kt-fault.sh prepare-disk | cleanup-disk                create / delete the fio file
#   kt-fault.sh status | revert-all
#
# Every fault runs as a transient systemd unit (kt-fault-<name>), so `stop` and `revert-all` always find it and the
# cgroup limits come from systemd: CPUQuota/CPUQuotaPeriodSec, MemoryMax/MemorySwapMax, LimitMEMLOCK.
# Dead-man switch: units stop by themselves after KT_FAULT_MAX_S (RuntimeMaxSec); netem and dm-delay arm a transient
# timer that reverts them after the same time. A crash of the fault runner can never leave a fault on.
# Exit codes: 0 ok, 2 usage, 3 missing tool, 4 no dm-delay device, 5 dmsetup failure, 6 already running.
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=kt-lib.sh
source "$HERE/kt-lib.sh"

usage() { sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }

unit_active() { systemctl is-active --quiet "kt-fault-$1"; }

start_unit() {  # start_unit NAME [systemd properties...] -- command...
  local name=$1; shift
  if [[ "${DRY_RUN:-0}" != "1" ]] && unit_active "$name"; then kt_log "kt-fault-$name already running"; exit 6; fi
  local props=()
  while [[ $# -gt 0 && "$1" != "--" ]]; do props+=(-p "$1"); shift; done
  shift
  kt_run systemd-run --unit="kt-fault-$name" --collect --quiet -p "RuntimeMaxSec=${KT_FAULT_MAX_S}" "${props[@]}" "$@"
}

arm_revert() {   # arm_revert NAME COMMAND...: run COMMAND after KT_FAULT_MAX_S unless disarmed
  local name=$1; shift
  disarm "$name"
  kt_run systemd-run --unit="kt-revert-$name" --collect --quiet --on-active="${KT_FAULT_MAX_S}" "$@"
}

disarm() {
  if [[ "${DRY_RUN:-0}" == "1" ]]; then echo "+ systemctl stop kt-revert-$1.timer"; return 0; fi
  systemctl stop "kt-revert-$1.timer" 2>/dev/null || true
  systemctl reset-failed "kt-revert-$1.timer" "kt-revert-$1.service" 2>/dev/null || true
}

stop_unit() {
  local name=$1
  if [[ "${DRY_RUN:-0}" == "1" ]]; then echo "+ systemctl stop kt-fault-$name"; return 0; fi
  systemctl stop "kt-fault-$name" 2>/dev/null || true
  systemctl reset-failed "kt-fault-$name" 2>/dev/null || true
}

fault=${1:-}; action=${2:-}
[[ -n "$fault" ]] || usage

case "$fault" in
  cpu|cpu_large)
    case "$action" in
      start)
        kt_need stress-ng systemd-run
        quota=${3:?QUOTA_PCT}; period=${4:?PERIOD_MS}; workers=${5:-2}
        start_unit cpu "CPUQuota=${quota}%" "CPUQuotaPeriodSec=${period}ms" -- \
          stress-ng --cpu "$workers" --cpu-method matrixprod --timeout 0 --quiet
        kt_log "cpu: stress-ng --cpu $workers, CPUQuota=${quota}% per ${period} ms" ;;
      stop) stop_unit cpu ;;
      *) usage ;;
    esac ;;
  mem)
    case "$action" in
      start)
        kt_need stress-ng systemd-run
        leave=${3:-300}; slack=${4:-64}
        avail_kb=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
        mb=$(( avail_kb / 1024 - leave ))
        (( mb > 64 )) || { kt_log "MemAvailable too small for a hog: $((avail_kb / 1024)) MB"; exit 2; }
        start_unit mem "MemoryMax=$((mb + slack))M" "MemorySwapMax=0" "LimitMEMLOCK=infinity" -- \
          stress-ng --vm 1 --vm-bytes "${mb}m" --vm-keep --vm-populate --vm-locked --vm-hang 0 --oomable --timeout 0 --quiet
        [[ "${DRY_RUN:-0}" == "1" ]] || { echo "$mb" > "$KT_STATE_DIR/mem_hog_mb"; } 2>/dev/null || true
        kt_log "mem: hog of ${mb} MB (MemAvailable $((avail_kb / 1024)) MB, leaving ${leave} MB)" ;;
      stop) stop_unit mem ;;
      *) usage ;;
    esac ;;
  disk)
    case "$action" in
      start)
        kt_need fio systemd-run
        frac=${3:-0.25}; bs=${4:-4k}; depth=${5:-4}
        [[ -n "$KT_DISK_IOPS" ]] || { kt_log "KT_DISK_IOPS unset: run kt-fio-baseline.sh on day 1"; exit 2; }
        [[ -f "$KT_FIO_FILE" || "${DRY_RUN:-0}" == "1" ]] || { kt_log "no fio file: run prepare-disk"; exit 2; }
        rate=$(awk -v i="$KT_DISK_IOPS" -v f="$frac" 'BEGIN { r = int(i * f); if (r < 1) r = 1; print r }')
        # A10 section 3: with KT_FIO_LOG_DIR set, fio also logs its own I/O count and mean completion latency every 10 s
        logs=()
        if [[ -n "${KT_FIO_LOG_DIR:-}" ]]; then
          kt_run mkdir -p "$KT_FIO_LOG_DIR"
          stem="$KT_FIO_LOG_DIR/kt-disk-$(date -u +%Y%m%dT%H%M%S)"
          logs=(--write_iops_log="$stem" --write_lat_log="$stem" --log_avg_msec=10000)
        fi
        start_unit disk -- fio --name=kt-disk --filename="$KT_FIO_FILE" --rw=randread --bs="$bs" --direct=1 \
          --ioengine=libaio --iodepth="$depth" --rate_iops="$rate" --time_based --runtime=86400 \
          --size="${KT_FIO_FILE_MB}m" --output=/dev/null "${logs[@]}"
        kt_log "disk: fio randread $bs QD$depth at $rate IOPS (${frac} x $KT_DISK_IOPS)" ;;
      stop) stop_unit disk ;;
      *) usage ;;
    esac ;;
  ddelay)
    case "$action" in
      start) kt_need dmsetup; dm_set_delay "${3:-1}"; arm_revert ddelay "$HERE/kt-fault.sh" ddelay stop ;;
      stop) kt_need dmsetup; dm_set_delay 0; [[ -n "${INVOCATION_ID:-}" ]] || disarm ddelay ;;
      *) usage ;;
    esac ;;
  net)
    case "$action" in
      start)
        kt_need tc
        d=${3:-1}; l=${4:-0.5}
        kt_run tc qdisc replace dev "$KT_IFACE" root netem delay "${d}ms" loss "${l}%"
        arm_revert net "$(command -v tc || echo /usr/sbin/tc)" qdisc del dev "$KT_IFACE" root
        kt_log "net: netem on $KT_IFACE, delay ${d} ms, loss ${l}%" ;;
      stop) kt_run tc qdisc del dev "$KT_IFACE" root 2>/dev/null || true; disarm net ;;
      *) usage ;;
    esac ;;
  prepare-disk)
    kt_need fio
    kt_run fio --name=kt-prep --filename="$KT_FIO_FILE" --rw=write --bs=1m --size="${KT_FIO_FILE_MB}m" --direct=1 \
      --ioengine=libaio --iodepth=8 --output=/dev/null
    kt_log "fio file ready: $KT_FIO_FILE (${KT_FIO_FILE_MB} MB)" ;;
  cleanup-disk)
    stop_unit disk
    kt_run rm -f "$KT_FIO_FILE"
    kt_log "fio file removed" ;;
  status)
    for u in cpu mem disk; do
      if unit_active "$u"; then echo "kt-fault-$u: active"; else echo "kt-fault-$u: inactive"; fi
    done
    systemctl list-timers --all --no-legend 'kt-revert-*' 2>/dev/null | sed 's/^/timer: /' || true
    echo "qdisc: $(tc qdisc show dev "$KT_IFACE" root 2>/dev/null | head -1)"
    echo "dm-delay ms: $(dm_get_delay 2>/dev/null || echo '?')"
    [[ -f "$KT_FIO_FILE" ]] && echo "fio file present: $KT_FIO_FILE" || echo "fio file absent" ;;
  revert-all)
    for u in cpu mem disk; do stop_unit "$u"; done
    disarm net; disarm ddelay
    kt_run tc qdisc del dev "$KT_IFACE" root 2>/dev/null || true
    if command -v dmsetup >/dev/null 2>&1 && [[ -n "$(kt_dm_name)" ]]; then
      [[ "$(dm_get_delay)" == "0" ]] || dm_set_delay 0
    fi
    kt_log "all faults reverted" ;;
  *) usage ;;
esac
