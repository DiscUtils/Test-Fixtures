#!/bin/sh
# Smoke checks of the older writers that work on image files (dosfstools, squashfs-tools, udftools, xfsprogs, vdo): each
# reports its version, writes one small image, and the image shows the old form named in the line. Run on the WSL host.
# Usage: host-tools.sh <name>-<version>...     Prints one PASS or FAIL line per release.
set -u
here=$(cd "$(dirname "$0")" && pwd)
T=/opt/corpus/tools
X=$T/xfsprogs-3.2.4/sbin/xfs_db   # the pinned xfs_db refuses the version 1 inodes of 1.3.0
W=$(mktemp -d /tmp/older-smoke.XXXXXX)
RC=0

pass() { echo "PASS $ID ($REC): $*"; }
fail() { echo "FAIL $ID ($REC): $*"; RC=1; }
says() {   # says <pattern> <command...>: the command's output must match
  p=$1; shift; out=$("$@" 2>&1) || true
  echo "$out" | grep -q -- "$p" || { echo "  $1: no '$p' in: $(echo "$out" | head -3 | tr '\n' ' ')"; return 1; }
}
bytes() { od -v -An -tx1 -j "$2" -N "$3" "$1" | tr -d ' \n'; }
udf() { python3 -I "$here/udfdump.py" "$@"; }
img() { rm -f "$W/$1"; truncate -s "$2" "$W/$1"; echo "$W/$1"; }

for ID in "$@"; do
  P=$T/$ID; i=$W/$ID.img; rm -f "$i"
  case "$ID" in
    dosfstools-3.0.17)
      REC="old OEM name and boot sectors, FAT-CHAIN-003"
      "$P/sbin/mkdosfs" -F 32 -C "$i" 65536 >"$W/out" 2>&1; a=$(bytes "$i" 3 8); s7=$(bytes "$i" 3584 512 | tr -d 0)
      rm -f "$i"; "$P/sbin/mkdosfs" -F 16 -s 1 -f 2 -r 512 -C "$i" 2075 >"$W/out2" 2>&1; rc=$?
      cl=$(python3 -I -c 'import struct,sys
b=open(sys.argv[1],"rb").read(64)
bps,spc,rsv,nf,root,tot,_,fsz=struct.unpack_from("<HBHBHHBH",b,11)
print((tot-rsv-nf*fsz-(root*32+bps-1)//bps)//spc)' "$i" 2>/dev/null)
      if says 'mkdosfs 3.0.17' "$P/sbin/mkdosfs" -h && [ "$a" = 6d6b646f73667300 ] && [ -z "$s7" ] && [ "$rc" = 0 ] && [ "$cl" = 4085 ]; then
        pass "system_id 'mkdosfs\\0', sector 7 zero on FAT32, FAT16 with 4085 clusters accepted"
      else fail "system_id $a, sector 7 '${s7:-zero}', FAT16 rc $rc clusters ${cl:-none}: $(tail -2 "$W/out2")"; fi ;;
    squashfs-tools-4.0 | squashfs-tools-4.1)
      mkdir -p "$W/src"; seq 1 2000 >"$W/src/f"
      v=${ID##*-}
      if [ "$v" = 4.0 ]; then
        REC="xattr table start of all ones"
        "$P/bin/mksquashfs" "$W/src" "$i" -noappend -no-exports >"$W/out" 2>&1
        x=$(bytes "$i" 56 8); l=$(bytes "$i" 88 8); f=$(bytes "$i" 24 2)
        if says 'version 4.0' "$P/bin/mksquashfs" -version && [ "$x" = ffffffffffffffff ]; then
          pass "a source without xattrs: xattr table start $x, lookup table start $l, flags $f"
        else fail "xattr start $x, lookup start $l"; fi
      else
        REC="SQUASHFS-COMP-006"
        "$P/bin/mksquashfs" "$W/src" "$i" -noappend -comp lzma >"$W/out" 2>&1
        c=$(bytes "$i" 20 2)
        if says 'version 4.1' "$P/bin/mksquashfs" -version && [ "$c" = 0200 ]; then pass "compression id 2 (lzma)"
        else fail "compression $c: $(tail -2 "$W/out")"; fi
      fi ;;
    udftools-1.0.0b1)
      REC="UDF-FSD-195"
      truncate -s 8M "$i"; "$P/bin/mkudffs" --blocksize=2048 --fsid=abc "$i" >"$W/out" 2>&1 || "$P/sbin/mkudffs" --blocksize=2048 --fsid=abc "$i" >"$W/out" 2>&1
      m=$(ls "$P"/*bin/mkudffs); says '1.0.0b1' "$m" --help; v=$?
      l=$(udf "$i" 2048 | grep -m1 ' tag 256 ')
      if [ $v = 0 ] && echo "$l" | grep -q 'fsd_byte431 [1-9][0-9]* fileset_ident31 0'; then pass "$l"; else fail "version $v; '$l'; $(tail -2 "$W/out")"; fi ;;
    udftools-1.0.0b3)
      REC="UDF-VDS-220"
      truncate -s 8M "$i"; m=$(ls "$P"/*bin/mkudffs)
      "$m" --blocksize=2048 "$i" >"$W/out" 2>&1
      says '1.0.0b2' "$m" --help; v=$?   # the string the 1.0.0b3 tag carries
      l=$(udf "$i" 2048 | grep -m1 ' tag 1 ')
      if [ $v = 0 ] && echo "$l" | grep -q 'LinuxUDF.*len 17'; then pass "volSetIdent of 16 characters ending LinuxUDF"; else fail "version $v; '$l'"; fi ;;
    udftools-1.3)
      REC="UDF-TAG-001"
      truncate -s 8M "$i"; m=$(ls "$P"/*bin/mkudffs)
      "$m" --blocksize=2048 --space=unallocbitmap "$i" >"$W/out" 2>&1
      says '1\.3' "$m" --help; v=$?
      l=$(udf "$i" 2048 | grep -m1 ' tag 264 ')
      if [ $v = 0 ] && echo "$l" | grep -q 'crclen 0$'; then pass "space bitmap descriptor tag: $l"; else fail "version $v; '$l'; $(tail -2 "$W/out")"; fi ;;
    udftools-2.0)
      REC="two descriptor sequences on a small volume"
      m=$(ls "$P"/*bin/mkudffs); truncate -s 102400 "$i"
      "$m" --blocksize=512 "$i" >"$W/out" 2>&1
      says '2\.0' "$m" --help; v=$?
      n=$(udf "$i" 512 | grep -c ' tag 1 ')
      if [ $v = 0 ] && [ "$n" = 2 ]; then pass "200 blocks: main and reserve volume descriptor sequence"; else fail "version $v, $n PVDs; $(tail -2 "$W/out")"; fi ;;
    udftools-2.2)
      REC="UDF-ANCHOR-320"
      m=$(ls "$P"/*bin/mkudffs)
      "$m" --new-file --media-type=cdr --blocksize=2048 "$i" 4096 >"$W/out" 2>&1
      says '2\.2' "$m" --help; v=$?
      a=$(udf "$i" 2048 | awk '$4==2 {printf "%s ", $2}')
      if [ $v = 0 ] && [ "$a" = "256 3839 " ]; then pass "open CD-R: anchors at 256 and 3839 only"; else fail "version $v, anchors $a; $(tail -2 "$W/out")"; fi ;;
    xfsprogs-1.3.0)
      REC="XFS-BMAP-080"
      truncate -s 64M "$i"
      "$P/sbin/mkfs.xfs" "$i" >"$W/out" 2>&1
      says '1\.3\.0' "$P/sbin/mkfs.xfs" -V; v=$?
      s=$("$X" -r -c 'sb 0' -c 'p versionnum' "$i" 2>&1 | head -5 | tr '\n' ' ')
      n=$("$X" -r -c 'sb 0' -c version "$i" 2>&1 | head -5 | tr '\n' ' ')
      if [ $v = 0 ] && echo "$s" | grep -q 'versionnum = ' && ! echo "$n" | grep -q EXTFLG; then pass "$s; $n"; else fail "version $v; $s; $n; $(tail -3 "$W/out")"; fi ;;
    xfsprogs-3.1.11-g906b762f | xfsprogs-3.2.4)
      truncate -s 300M "$i"
      "$P/sbin/mkfs.xfs" -m crc=1 "$i" >"$W/out" 2>&1
      s=$("$X" -r -c 'sb 0' -c 'p versionnum features_incompat' "$i" 2>&1 | head -5 | tr '\n' ' ')
      if [ "$ID" = xfsprogs-3.2.4 ]; then
        REC="writer of a v5 volume"
        if says '3\.2\.4' "$P/sbin/mkfs.xfs" -V && echo "$s" | grep -qE 'features_incompat = 0x1( |$)'; then pass "v5 volume: $s"; else fail "$s $(tail -3 "$W/out")"; fi
      else
        REC="XFS-SB-101 (writer of its volume)"
        if says '3\.1\.11' "$P/sbin/mkfs.xfs" -V && echo "$s" | grep -qE 'features_incompat = (0x)?0( |$)'; then pass "v5 volume without incompat features: $s"; else fail "$s $(tail -3 "$W/out")"; fi
      fi ;;
    vdo-6.1.0.61 | vdo-6.2.0.35 | vdo-8.1.0.264)
      truncate -s 6G "$i"
      d=$(losetup -f --show "$i")   # vdoformat takes a block device alone
      "$P/bin/vdoformat" --logical-size=64M --slab-bits=15 "$d" >"$W/out" 2>&1; rc=$?
      losetup -d "$d"
      geo=$(python3 -I -c 'import struct,sys
b=open(sys.argv[1],"rb").read(64)
at=8 if b[:8]==b"dmvdo001" else 0   # 6.1 writes no magic
i,maj,mi,size=struct.unpack_from("<IIIQ",b,at)
print(f"geometry magic {b[:at]!r} version {maj}.{mi} size {size} release {struct.unpack_from(chr(60)+chr(73),b,at+20)[0]}")' "$i")
      case "$ID" in
        vdo-6.1.0.61) REC=LVM-VDO-315; want="magic b'' version 2\.0 size 69" ;;
        vdo-6.2.0.35) REC=LVM-VDO-323; want='version 4\.0 .*release 133524' ;;
        *) REC=LVM-VDO-032; want='version 4\.0' ;;
      esac
      v=${ID#vdo-}
      if [ $rc = 0 ] && says "$v" "$P/bin/vdoformat" --version && echo "$geo" | grep -q "$want"; then pass "$geo"
      else fail "rc $rc $geo; $(tail -3 "$W/out")"; fi ;;
    *) REC=-; fail "no host check" ;;
  esac
  rm -f "$i"
done
rm -rf "$W"
exit $RC
