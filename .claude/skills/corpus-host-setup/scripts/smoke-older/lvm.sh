#!/bin/sh
# Smoke checks of the older lvm2 releases: each reports its version, writes one small (sparse) volume group in a VM under the
# pinned kernel, and the first PV's metadata shows the old form named in the line. One VM per release. Run as root in WSL.
# Usage: lvm.sh <version>...     Prints one PASS or FAIL line per release.
set -u
here=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d /tmp/older-lvm.XXXXXX)
RC=0

pass() { echo "PASS lvm2-$V ($REC): $*"; }
fail() { echo "FAIL lvm2-$V ($REC): $*"; RC=1; }
why() { grep -v '^vm-run:' "$W/out" | tail -5 | tr '\n' ' ' | cut -c1-600; }
disks() { rm -f "$W"/d*.img; n=0; D=""; for s in "$@"; do n=$((n + 1)); truncate -s "$s" "$W/d$n.img"; D="$D --disk $W/d$n.img"; done; }

# job <commands>: run them in the guest with $L the release's lvm command and a configuration of their own
job() {
  timeout 170 /opt/corpus/vm/vm-run.sh --kernel 7.3-all $D -- sh -c "set -e
    mount -t devtmpfs dev /dev
    export LVM_SYSTEM_DIR=/run/lvmetc; mkdir -p \$LVM_SYSTEM_DIR /run/lock/lvm
    printf '%s\n' 'devices { use_devicesfile=0 obtain_device_list_from_udev=0 filter=[\"a|^/dev/vd|\",\"r|.*|\"] types=[\"virtblk\",16] sysfs_scan=0 }' \\
      'global { locking_dir=\"/run/lock/lvm\" thin_check_executable=\"\" cache_check_executable=\"\" }' \\
      'activation { udev_sync=0 udev_rules=0 monitoring=0 }' 'backup { backup=0 archive=0 }' >\$LVM_SYSTEM_DIR/lvm.conf
    L='/opt/corpus/tools/lvm2-$V/sbin/lvm'
    \$L version
    $1" >"$W/out" 2>&1
}
dump() { python3 -I "$here/lvmdump.py" "$W/d1.img" >"$W/dump" 2>&1; }
has() { grep -qE -- "$1" "$W/dump"; }
# block <regex>: the lines of the metadata text from the first line that matches to its closing brace at the same depth
block() { awk -v re="$1" '!on && $0 ~ re { on = 1 } on { print; n += gsub(/[{]/, "{"); n -= gsub(/[}]/, "}"); if (n <= 0 && /[}]/) exit }' "$W/dump"; }
reports() { grep -q "LVM version: *$(echo "$V" | sed 's/\./\\./g')" "$W/out"; }

for V in "$@"; do
  [ -x "/opt/corpus/tools/lvm2-$V/sbin/lvm" ] || { REC=-; fail "not built"; continue; }
  case "$V" in
    2.00.15)
      REC="LVM-MDA-130, LVM-TEXT-079"
      disks 100M
      job '$L pvcreate /dev/vda; $L vgcreate vg /dev/vda; $L lvcreate -L 8M -n lv vg'; rc=$?; dump
      if reports && has 'mda_start 2048 mda_size 194560' && has '^vg \{' && ! has '^[[:space:]]*(format|metadata_copies|flags) *='; then
        pass "mda_header at 2048 of 194560 bytes; no format, metadata_copies or flags keys"
      else fail "rc $rc $(head -3 "$W/dump" | tr '\n' ' ') $(why)"; fi ;;
    2.02.05)
      REC="8 KiB mirror log"
      disks 34G 34G 100M
      job '$L pvcreate /dev/vda /dev/vdb /dev/vdc; $L vgcreate -s 8k vg /dev/vda /dev/vdb /dev/vdc; $L lvcreate -m 1 -L 32G -Z n -n m vg || true; $L lvs -a vg'
      rc=$?; dump
      n=$(block 'm_mlog [{]' | sed -n 's/^[[:space:]]*extent_count = \([0-9]*\).*/\1/p' | head -1)
      if reports && [ "$n" = 1 ]; then pass "mirror log LV of one 8 KiB extent for 65536 regions"; else fail "rc $rc log extents ${n:-none} $(why)"; fi ;;
    2.02.93)
      REC=LVM-THIN-131
      disks 100M
      job '$L pvcreate /dev/vda; $L vgcreate vg /dev/vda; $L lvcreate -L 32M -T vg/pool'; rc=$?; dump
      if reports && has 'type = "thin-pool"' && ! has 'discards'; then pass "thin-pool segment without a discards key"
      else fail "rc $rc $(why)"; fi ;;
    2.02.111)
      REC=LVM-CACHE-171
      disks 500M
      job '$L pvcreate /dev/vda; $L vgcreate vg /dev/vda; $L lvcreate --type cache-pool -L 16M -n cp vg
        $L lvcreate -L 32M -n origin vg; $L lvconvert --yes --type cache --cachepool vg/cp vg/origin; $L lvchange -an vg/origin'
      rc=$?; dump
      if reports && has 'type = "cache-pool"' && ! has '^[[:space:]]*(policy|cache_mode) *='; then
        pass "cache-pool segment with neither policy nor cache_mode"
      else fail "rc $rc $(why)"; fi ;;
    2.02.117)
      REC=LVM-RAID-157
      disks 40M 40M 40M 40M
      job '$L pvcreate /dev/vd[abcd]; $L vgcreate vg /dev/vd[abcd]; $L lvcreate --type raid10 -i 2 -m 1 -L 16M -n r vg'; rc=$?; dump
      if reports && has 'type = "raid10"' && ! has '^[[:space:]]*data_copies *='; then pass "raid10 segment without data_copies"; else fail "rc $rc $(why)"; fi ;;
    2.02.171)
      REC="METADATA_FORMAT status word"
      disks 700M
      job '$L pvcreate /dev/vda; $L vgcreate vg /dev/vda; $L lvcreate -n fast -L 64M vg
        $L lvconvert --yes --type cache-pool --cachemetadataformat 2 vg/fast'; rc=$?; dump
      if reports && has 'status = \[.*"METADATA_FORMAT"' && has 'metadata_format = 2'; then pass "METADATA_FORMAT in the LV status list"
      else fail "rc $rc $(why)"; fi ;;
    2.02.177)
      REC="first VG text at offset 4096"
      disks 100M
      job '$L pvcreate /dev/vda; $L vgcreate P /dev/vda'; rc=$?; dump
      if reports && has 'mda_start 4096 .* text_offset 4096$'; then pass "first VG text at offset 4096 of the metadata area"
      else fail "rc $rc $(grep mda_start "$W/dump") $(why)"; fi ;;
    2.03.02)
      REC=LVM-VDO-275
      disks 8G
      job '$L pvcreate /dev/vda; $L vgcreate vg /dev/vda
        $L lvcreate --yes --type vdo -n vdo0 -L 5G -V 10G vg || $L lvcreate --yes --type vdo -an -Zn -n vdo0 -L 5G -V 10G vg'
      rc=$?; dump
      s=$(block 'segment1 [{]' | tr '\n' ' ')
      if reports && has 'type = "vdo-pool"' && has 'block_map_period' && ! has 'minimum_io_size'; then
        pass "vdo-pool segment with block_map_period and no minimum_io_size"
      else fail "rc $rc $(why)"; fi ;;
    2.03.05)
      REC=LVM-CACHE-219
      disks 100M 60M
      job '$L pvcreate /dev/vda /dev/vdb; $L vgcreate vg /dev/vda /dev/vdb; $L lvcreate -n main -L 32M vg /dev/vda
        $L lvcreate -n fast -L 16M vg /dev/vdb; $L lvconvert --yes --type cache --cachevol fast vg/main'; rc=$?; dump
      if reports && has 'status = \[.*"CACHE_VOL"' && has 'type = "cache' && ! has 'CACHE_USES_CACHEVOL'; then
        pass "CACHE_VOL status word, segment type without +CACHE_USES_CACHEVOL"
      else fail "rc $rc $(why)"; fi ;;
    2.03.39)
      REC=LVM-VDO-291
      disks 10G
      job '$L pvcreate /dev/vda; $L vgcreate vg /dev/vda
        $L lvcreate --yes --type vdo -n vdo0 -L 5G -V 10G --vdosettings write_policy=async vg'; rc=$?; dump
      if reports && has 'write_policy = async'; then pass "write_policy = async without quotes"; else fail "rc $rc $(why)"; fi ;;
    *) REC=-; fail "no check for this release" ;;
  esac
  [ -s "$W/out" ] && cp "$W/out" "/tmp/older-lvm-$V.out"
done
rm -rf "$W"
exit $RC
