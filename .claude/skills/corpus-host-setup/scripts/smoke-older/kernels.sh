#!/bin/sh
# Smoke checks of the older kernels: each boots, reports its version, mounts and writes one small volume, and the volume shows
# the old form named in the line. Images are made on the WSL host by the writers of older.tsv (and the pinned ones), written
# in one VM at a time (2.6: old-vm.sh; later: /opt/corpus/vm/vm-run.sh) and read back on the host. Run as root in WSL.
# Usage: kernels.sh <version>...     Prints one PASS or FAIL line per kernel.
set -u
here=$(cd "$(dirname "$0")" && pwd)
T=/opt/corpus/tools
MKUDF=$T/udftools-2.3/sbin/mkudffs
X=$T/xfsprogs-3.2.4/sbin/xfs_db
LVM=$T/lvm2-2.03.44/sbin
W=$(mktemp -d /tmp/older-kernel.XXXXXX)
RC=0

pass() { echo "PASS linux-$V ($REC): $*"; }
fail() { echo "FAIL linux-$V ($REC): $*"; RC=1; }
udf() { python3 -I "$here/udfdump.py" "$@"; }
img() { rm -f "$W/$1"; truncate -s "$2" "$W/$1"; }
le32() { od -An -tu4 -j "$2" -N 4 "$1" | tr -d ' '; }

# old <job lines>: run them under a 2.6 kernel on $W/a.img
old() {
  printf '%s\n' "$@" >"$W/job"
  sh "$here/../old-vm.sh" --kernel "$V-all" --job "$W/job" "$W/a.img" >"$W/out" 2>&1; r=$?
  d=$(sed -n 's/^old-vm: \(\/tmp\/.*\)/\1/p' "$W/out"); [ -z "$d" ] || cat "$d/kernel.log" >>"$W/out"
  return $r
}
# new <script> <image>...: run it as a guest job; the guest has no corpus tool on its PATH
new() {
  s=$1; shift; disks=""
  for d in "$@"; do disks="$disks --disk $W/$d"; done
  timeout 150 /opt/corpus/vm/vm-run.sh --kernel "$V-all" $disks -- sh -c "set -e; echo \"kernel \$(uname -r)\"; mkdir -p /tmp/m; $s" >"$W/out" 2>&1
}
why() { grep -v '^vm-run:' "$W/out" | tail -4 | tr '\n' ' '; }
booted() {   # the job ran under this version
  grep -qE "(Linux version|^kernel) $(echo "$V" | sed 's/\./\\./g')([ .-]|\$)" "$W/out"
}

LVMCONF='mount -t devtmpfs dev /dev; export LVM_SYSTEM_DIR=/run/lvmetc; mkdir -p $LVM_SYSTEM_DIR /run/lock/lvm
printf "%s\n" "devices { use_devicesfile=0 obtain_device_list_from_udev=0 filter=[\"a|^/dev/vd|\",\"r|.*|\"] }" "activation { udev_sync=0 udev_rules=0 monitoring=0 }" "backup { backup=0 archive=0 }" >$LVM_SYSTEM_DIR/lvm.conf'

for V in "$@"; do
  [ -f "/opt/corpus/kernels/linux-$V-all/bzImage" ] || { REC=-; fail "not built"; continue; }
  case "$V" in
    2.6.12)
      REC="UDF file entry checkpoint 0"
      img a.img 8M; "$MKUDF" --blocksize=2048 --udfrev=0x0150 "$W/a.img" >/dev/null
      old 'mount @D1 /m udf -' 'create /m/f1' 'umount /m'; rc=$?
      l=$(udf "$W/a.img" 2048 | grep ' filetype 5 ' | head -1)
      if [ $rc = 0 ] && booted && echo "$l" | grep -q ' checkpoint 0 '; then pass "file entry written with checkpoint 0"; else fail "rc $rc '$l' $(why)"; fi ;;
    2.6.20)
      REC="UDF link count of an emptied directory"
      img a.img 8M; "$MKUDF" --blocksize=2048 --media-type=hd --udfrev=0x0150 "$W/a.img" >/dev/null
      old 'mount @D1 /m udf -' 'mkdir /m/d' 'mkdir /m/d/s1' 'mkdir /m/d/s2' 'rmdir /m/d/s1' 'rmdir /m/d/s2' 'umount /m'; rc=$?
      if [ $rc = 0 ] && booted && udf "$W/a.img" 2048 | grep ' filetype 4 ' | grep -q ' links 3 '; then
        pass "an emptied directory keeps link count 3"
      else fail "rc $rc $(why)"; fi ;;
    2.6.37)
      REC=UDF-SPACE-071
      img a.img 8M; "$MKUDF" --blocksize=2048 --space=unalloctable "$W/a.img" >/dev/null
      old 'mount @D1 /m udf -' 'mkdir /m/d' 'fill /m/d/f 20000 x' 'umount /m'; rc=$?
      l=$(udf "$W/a.img" 2048 | grep -m1 ' tag 263 ')
      if [ $rc = 0 ] && booted && echo "$l" | grep -q ' version 0 '; then pass "unallocated space entry with tag version 0"; else fail "rc $rc '$l' $(why)"; fi ;;
    3.10)
      REC="XFS project quota in sb_gquotino, LVM-THIN-152"
      img a.img 300M; "$T/xfsprogs-3.1.11-g906b762f/sbin/mkfs.xfs" -q -m crc=1 "$W/a.img"
      img meta.img 8M; img data.img 32M
      new "mount -t xfs -o pquota /dev/vda /tmp/m; echo x >/tmp/m/f; umount /tmp/m; mount -t devtmpfs dev /dev
        $LVM/dmsetup create p --noudevrules --noudevsync --table '0 65536 thin-pool /dev/vdb /dev/vdc 128 0'; $LVM/dmsetup remove --noudevrules --noudevsync p" a.img meta.img data.img
      rc=$?
      s=$("$X" -r -c 'sb 0' -c 'p qflags gquotino pquotino' "$W/a.img" 2>&1 | tr '\n' ' ')
      tv=$(le32 "$W/meta.img" 40)
      if [ $rc = 0 ] && booted && echo "$s" | grep -qE 'gquotino = [1-9][0-9]* .*pquotino = (0|null)' && [ "$tv" = 1 ]; then
        pass "project quota inode in sb_gquotino ($s); thin superblock version 1"
      else fail "rc $rc $s thin version ${tv:-none} $(why)"; fi ;;
    4.1)
      REC=XFS-ATTR-036
      img a.img 300M; "$T/xfsprogs-3.2.4/sbin/mkfs.xfs" -q -m crc=1 "$W/a.img"
      new 'mount -t xfs /dev/vda /tmp/m; echo x >/tmp/m/f; setfattr -n user.big -v "$(head -c 6000 /dev/zero | tr "\0" a)" /tmp/m/f; umount /tmp/m' a.img
      rc=$?
      lsn=$(python3 -I -c 'import sys
d=open(sys.argv[1],"rb").read()
o=d.find(b"XARM")
while o>=0 and o%512: o=d.find(b"XARM",o+1)
print(d[o+48:o+56].hex() if o>=0 else "no remote block")' "$W/a.img")
      if [ $rc = 0 ] && booted && [ "${#lsn}" = 16 ] && [ "$lsn" != ffffffffffffffff ]; then pass "remote attribute block with rm_lsn $lsn"
      else fail "rc $rc rm_lsn $lsn $(why)"; fi ;;
    4.4)
      REC=UDF-NAME-095
      img a.img 8M; "$MKUDF" --blocksize=2048 --media-type=hd --udfrev=0x0201 "$W/a.img" >/dev/null
      new 'mount -t udf -o utf8 /dev/vda /tmp/m; touch "/tmp/m/$(printf "a\360\237\230\200")"; umount /tmp/m' a.img
      rc=$?
      if [ $rc = 0 ] && booted && udf "$W/a.img" 2048 | grep -q ' fid 1000613f'; then pass "identifier 10 00 61 3f: a lone '?' byte"
      else fail "rc $rc $(udf "$W/a.img" 2048 | grep -o 'fid .*' | tail -1) $(why)"; fi ;;
    4.8)
      REC="dm-cache superblock version 1"
      img a.img 200M
      new "$LVMCONF
        L=$LVM; \$L/pvcreate -qq /dev/vda; \$L/vgcreate -qq vg /dev/vda
        \$L/lvcreate -qq -L 16M -n origin vg; \$L/lvcreate -qq -y --type cache-pool -L 16M --cachepolicy smq -n cp vg
        \$L/lvconvert -qq -y --type cache --cachepool vg/cp vg/origin; \$L/lvchange -qq -an vg/origin
        \$L/lvchange -qq -ay vg/origin; \$L/dmsetup table; \$L/lvchange -qq -an vg/origin" a.img
      rc=$?
      sb=$(python3 -I -c 'import struct,sys
d=open(sys.argv[1],"rb").read()
o=d.find(struct.pack("<Q",0o6142003))
while o>=0 and (o-32)%4096: o=d.find(struct.pack("<Q",0o6142003),o+1)
s=o-32
name=d[s+44:s+60].split(b"\0")[0].decode()
print("version %d policy %s %d.%d.%d" % ((struct.unpack_from("<I",d,s+40)[0],name)+struct.unpack_from("<III",d,s+272)) if o>=0 else "no superblock")' "$W/a.img")
      if [ $rc = 0 ] && booted && [ "$sb" = "version 1 policy smq 1.5.0" ]; then pass "cache superblock: $sb"; else fail "rc $rc $sb $(why)"; fi ;;
    5.0)
      REC=UDF-PERM-001
      img a.img 8M; "$MKUDF" --blocksize=2048 --media-type=hd --udfrev=0x0201 "$W/a.img" >/dev/null
      new 'mount -t udf /dev/vda /tmp/m; umask 022; touch /tmp/m/f; umount /tmp/m' a.img
      rc=$?
      l=$(udf "$W/a.img" 2048 | grep ' filetype 5 ' | head -1)
      if [ $rc = 0 ] && booted && echo "$l" | grep -q 'perms 0x00001884 '; then pass "file permissions 0x00001884 (no DELETE or CHATTR)"; else fail "rc $rc '$l' $(why)"; fi ;;
    5.17)
      REC="UDF LVID numFiles with a hard link"
      img a.img 8M; "$MKUDF" --blocksize=2048 "$W/a.img" >/dev/null
      new 'mount -t udf /dev/vda /tmp/m; echo x >/tmp/m/a; ln /tmp/m/a /tmp/m/b; umount /tmp/m' a.img
      rc=$?
      l=$(udf "$W/a.img" 2048 | grep -m1 ' tag 9 ')
      if [ $rc = 0 ] && booted && echo "$l" | grep -q 'numfiles 1 '; then pass "LVID numFiles 1 for a file with two names"; else fail "rc $rc '$l' $(why)"; fi ;;
    *) REC=-; fail "no check for this kernel" ;;
  esac
done
[ $RC = 0 ] && rm -rf "$W" || echo "work folder kept: $W"
exit $RC
