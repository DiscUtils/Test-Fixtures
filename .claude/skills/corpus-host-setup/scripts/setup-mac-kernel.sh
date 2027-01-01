#!/bin/sh
# The all-filesystem kernel with the Apple partition map beside its MBR and GPT readers (the Linux that the partition tables are read
# with), into /opt/corpus/kernels/linux-7.3-mac/ (bzImage, vmlinux, config, .built); vm-run.sh boots it with --kernel 7.3-mac. The
# config is setup-kernel.sh's linux-7.3-all with CONFIG_MAC_PARTITION. A fresh source tree from the checked tarball, built out of
# tree; no other kernel is touched. Rerunnable: a built kernel is kept (--rebuild to redo it). Run as root in WSL.
# Usage: setup-mac-kernel.sh [--rebuild]
set -eu
here=$(cd "$(dirname "$0")" && pwd); . "$here/lib.sh"
REBUILD=""; [ "${1:-}" = "--rebuild" ] && REBUILD=1
NAME=$KVER-mac
OUT=$ROOT/kernels/linux-$NAME
BASE=$KDIR/config
SRC=$SRCDIR/linux-$NAME-src; B=$SRCDIR/linux-$NAME
if [ -z "$REBUILD" ] && [ -f "$OUT/bzImage" ] && [ -f "$OUT/.built" ]; then step "$NAME: already built in $OUT"; exit 0; fi
[ -f "$BASE" ] || die "no $BASE (setup-kernel.sh)"
TAR=$DL/linux-$KVER/linux-$KVER.tar.xz
[ -f "$TAR" ] || TAR=$DL/host-linux-$KVER/linux-$KVER.tar.xz
[ "$(sha256sum "$TAR" | cut -d' ' -f1)" = "$KSHA" ] || die "sha256 mismatch: $TAR (setup-kernel.sh downloads it)"
export KBUILD_BUILD_TIMESTAMP="Thu Jan  1 00:00:00 UTC 2026" KBUILD_BUILD_USER=corpus KBUILD_BUILD_HOST=corpus KBUILD_BUILD_VERSION=1
if [ ! -f "$SRC/Makefile" ]; then
  step "unpack into $SRC"
  rm -rf "$SRC.tmp"; mkdir -p "$SRC.tmp"
  nice -n 19 tar -xJf "$TAR" -C "$SRC.tmp"
  mv "$SRC.tmp/linux-$KVER" "$SRC"; rmdir "$SRC.tmp"
fi
M="make -C $SRC O=$B"
L=$LOG/host-mac-kernel
rm -rf "$B"; mkdir -p "$B"; cp "$BASE" "$B/.config"
"$SRC/scripts/config" --file "$B/.config" -e PARTITION_ADVANCED -e MSDOS_PARTITION -e EFI_PARTITION -e MAC_PARTITION
$M olddefconfig >"$L-config.log" 2>&1
for o in MSDOS_PARTITION EFI_PARTITION MAC_PARTITION VIRTIO_BLK 9P_FS; do
  grep -q "^CONFIG_$o=y" "$B/.config" || die "CONFIG_$o did not stay set (see $L-config.log)"
done
! grep -q '=m$' "$B/.config" || die "an option is =m (see $B/.config)"
step "build bzImage"
nice -n 19 $M -j"${JOBS:-4}" bzImage >"$L-build.log" 2>&1 || die "build failed, see $L-build.log"
mkdir -p "$OUT"
cp "$B/arch/x86/boot/bzImage" "$OUT/bzImage"; cp "$B/.config" "$OUT/config"; cp "$B/vmlinux" "$OUT/vmlinux"
printf 'x86_64 linux-%s-all with CONFIG_MAC_PARTITION, config %s, %s\n' "$KVER" "$(sha256sum "$OUT/config" | cut -c1-16)" "$(gcc --version | head -1)" >"$OUT/.built"
rm -rf "$B"
step "done: $OUT/bzImage ($(stat -c %s "$OUT/bzImage") bytes)"
