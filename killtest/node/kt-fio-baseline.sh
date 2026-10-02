#!/usr/bin/env bash
# kt-fio-baseline.sh - day-1 disk measurements on one Cassandra node (run as root, Cassandra idle or lightly loaded).
#
#  1. random-read IOPS of the data device (4 KB, direct, QD 4, 60 s): the disk fault is capped at 25% of it;
#  2. queue-depth-1 read latency with dm-delay at 0 and at 1 ms: the real added delay depends on the kernel;
#  3. kernel version, whether the data device sits on a loop file and whether that loop uses direct I/O.
# Writes $KT_STATE_DIR/fio-baseline.json, records KT_DISK_IOPS in /etc/sigphi-kt/fault.env, deletes the fio file.
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=kt-lib.sh
source "$HERE/kt-lib.sh"
kt_need fio python3
mkdir -p "$KT_STATE_DIR"
out="$KT_STATE_DIR/fio-baseline.json"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"; rm -f "$KT_FIO_FILE" "$KT_DM_TEST_FILE"; [[ -n "$(kt_dm_name)" ]] && dm_set_delay 0 >/dev/null 2>&1 || true' EXIT
kt_log "preparing the co-tenant file $KT_FIO_FILE (${KT_FIO_FILE_MB} MB, outside dm-0) and a dm-delay test file"
mkdir -p "$(dirname "$KT_FIO_FILE")"
fio --name=prep --filename="$KT_FIO_FILE" --rw=write --bs=1m --size="${KT_FIO_FILE_MB}m" --direct=1 \
  --ioengine=libaio --iodepth=8 --output=/dev/null
fio --name=prep2 --filename="$KT_DM_TEST_FILE" --rw=write --bs=1m --size=256m --direct=1 \
  --ioengine=libaio --iodepth=8 --output=/dev/null

run_fio() {  # run_fio NAME FILE SIZE_MB DEPTH SECONDS -> json file
  fio --name="$1" --filename="$2" --rw=randread --bs=4k --direct=1 --ioengine=libaio --iodepth="$4" \
    --time_based --runtime="$5" --size="${3}m" --output-format=json --output="$tmp/$1.json"
}
kt_log "IOPS of the co-tenant's device: 4k randread QD4, 60 s"; run_fio iops "$KT_FIO_FILE" "$KT_FIO_FILE_MB" 4 60
dm=$(kt_dm_name || true)
if [[ -n "$dm" ]]; then
  dm_set_delay 0; kt_log "QD1 latency through dm-0, delay 0"; run_fio qd1_0ms "$KT_DM_TEST_FILE" 256 1 30
  dm_set_delay 1; kt_log "QD1 latency through dm-0, delay 1 ms"; run_fio qd1_1ms "$KT_DM_TEST_FILE" 256 1 30
  dm_set_delay 0
else
  kt_log "no dm-delay device: QD1 latency without delay only"; run_fio qd1_0ms "$KT_DM_TEST_FILE" 256 1 30
fi
# the co-tenant must share the physical disk with dm-0's backing store, or the disk fault cannot contend
fio_dev=$(df --output=source "$(dirname "$KT_FIO_FILE")" | tail -1)
fio_disk=$(lsblk -nso NAME "$fio_dev" 2>/dev/null | tail -1 | sed 's/[^a-z0-9]//g')
src=$(findmnt -n -o SOURCE --target "$KT_DATA_DIR" || true)
# A6 reverted (PREREG.md §11): the co-tenant file is on the data file system itself, i.e. on dm-0
on_dm=0
[[ -n "$src" && "$(readlink -f "$fio_dev")" == "$(readlink -f "$src")" ]] && on_dm=1
loop=""; dio=""
for d in $(lsblk -nso NAME "$src" 2>/dev/null | sed 's/[^a-z0-9]//g'); do
  if [[ "$d" == loop* ]]; then loop=$d; dio=$(cat "/sys/block/$d/loop/dio" 2>/dev/null || echo "?"); fi
done

dm_disk=""
[[ -n "$dm" ]] && dm_disk=$(lsblk -nso NAME "/dev/mapper/$dm" 2>/dev/null | tail -1 | sed 's/[^a-z0-9]//g')
if [[ -n "$loop" ]]; then
  bf=$(cat "/sys/block/$loop/loop/backing_file" 2>/dev/null || true)
  [[ -n "$bf" ]] && dm_disk=$(lsblk -nso NAME "$(df --output=source "$bf" | tail -1)" 2>/dev/null | tail -1 | sed 's/[^a-z0-9]//g')
fi
python3 - "$tmp" "$out" "$dm" "$src" "$loop" "$dio" "$fio_disk" "$dm_disk" "$on_dm" <<'EOF'
import json, os, sys, platform
tmp, out, dm, src, loop, dio, fio_disk, dm_disk, on_dm = sys.argv[1:10]
def load(name):
    p = os.path.join(tmp, name + ".json")
    if not os.path.exists(p):
        return None
    j = json.load(open(p))["jobs"][0]["read"]
    return {"iops": j["iops"], "clat_mean_us": j["clat_ns"]["mean"] / 1000.0, "clat_p99_us": j["clat_ns"]["percentile"].get("99.000000", 0) / 1000.0}
res = {"kernel": platform.release(), "data_source": src, "dm_delay_device": dm or None, "loop_device": loop or None,
       "loop_direct_io": dio or None, "cotenant_disk": fio_disk or None, "dm_backing_disk": dm_disk or None,
       "cotenant_on_dm": on_dm == "1",
       "same_physical_disk": True if on_dm == "1" else ((fio_disk == dm_disk) if (fio_disk and dm_disk) else None),
       "iops_qd4": load("iops"), "qd1_0ms": load("qd1_0ms"), "qd1_1ms": load("qd1_1ms")}
if res["qd1_0ms"] and res["qd1_1ms"]:
    res["added_delay_ms"] = (res["qd1_1ms"]["clat_mean_us"] - res["qd1_0ms"]["clat_mean_us"]) / 1000.0
json.dump(res, open(out, "w"), indent=1)
print(json.dumps(res, indent=1))
EOF

iops=$(python3 -c "import json;print(int(json.load(open('$out'))['iops_qd4']['iops']))")
envf=/etc/sigphi-kt/fault.env
if [[ -w "$envf" || ! -e "$envf" ]]; then
  mkdir -p "$(dirname "$envf")"; touch "$envf"
  grep -v '^KT_DISK_IOPS=' "$envf" > "$envf.tmp" || true
  echo "KT_DISK_IOPS=$iops" >> "$envf.tmp"; mv "$envf.tmp" "$envf"
fi
kt_log "measured $iops IOPS; written to $envf and $out"
[[ -z "$loop" || "$dio" == "1" ]] || kt_log "WARNING: data device on $loop without direct I/O (losetup --direct-io=on)"
same=$(python3 -c "import json;print(json.load(open('$out')).get('same_physical_disk'))")
echo "same_physical_disk=$same"
if [[ "$same" != "True" ]]; then
  kt_log "FAIL: the disk co-tenant file ($KT_FIO_FILE) is not shown to share dm-0's physical disk ($same);"
  kt_log "      put it on dm-0's backing disk outside the dm mapping (KT_FIO_FILE in /etc/sigphi-kt/fault.env)"
  exit 2
fi
