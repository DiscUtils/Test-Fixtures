#!/bin/sh
# Build the pinned kernel for arm64 with 64 KiB pages and btrfs built in, into /opt/corpus/kernels/linux-7.3-arm64-64k-btrfs/
# (Image, config, .built): the reader of btrfs volumes whose sector size the x86 build host refuses. The config is that of
# corpus-base-setup's linux-7.3-arm64-64k (ext4, which stays as it is) plus btrfs. A fresh source tree from the checked
# tarball, built out of tree. arm64-read.sh boots it. Needs qemu-system-aarch64 and gcc-aarch64-linux-gnu (corpus-base-setup
# step 8). Rerunnable: a built kernel is kept (--rebuild to redo it). Run as root in WSL.
# Usage: setup-arm64-btrfs-kernel.sh [--rebuild]
set -eu
here=$(cd "$(dirname "$0")" && pwd); . "$here/lib.sh"
REBUILD=""; [ "${1:-}" = "--rebuild" ] && REBUILD=1
OUT=$ROOT/kernels/linux-$ARM64_BTRFS
BASE=$ROOT/kernels/linux-$KVER-arm64-64k/config
SRC=$SRCDIR/linux-$ARM64_BTRFS-src; B=$SRCDIR/linux-$ARM64_BTRFS
if [ -z "$REBUILD" ] && [ -f "$OUT/Image" ] && [ -f "$OUT/.built" ]; then step "$ARM64_BTRFS: already built in $OUT"; exit 0; fi
command -v aarch64-linux-gnu-gcc >/dev/null && [ -f "$BASE" ] || die "no aarch64-linux-gnu-gcc or $BASE (corpus-base-setup step 8)"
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
M="make -C $SRC O=$B ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-"
L=$LOG/host-arm64-btrfs
rm -rf "$B"; mkdir -p "$B"; cp "$BASE" "$B/.config"
"$SRC/scripts/config" --file "$B/.config" -e BTRFS_FS -e BTRFS_FS_POSIX_ACL -d BTRFS_EXPERIMENTAL
$M olddefconfig >"$L-config.log" 2>&1
for o in ARM64_64K_PAGES BTRFS_FS BTRFS_FS_POSIX_ACL VIRTIO_BLK VIRTIO_MMIO DEVTMPFS SERIAL_AMBA_PL011_CONSOLE BLK_DEV_INITRD; do
  grep -q "^CONFIG_$o=y" "$B/.config" || die "CONFIG_$o did not stay set (see $L-config.log)"
done
step "build Image"
nice -n 19 $M -j"${JOBS:-8}" Image >"$L-build.log" 2>&1 || die "build failed, see $L-build.log"
mkdir -p "$OUT"
cp "$B/arch/arm64/boot/Image" "$OUT/Image"; cp "$B/.config" "$OUT/config"
printf 'arm64 CONFIG_ARM64_64K_PAGES btrfs, config %s, %s\n' "$(sha256sum "$OUT/config" | cut -c1-16)" "$(aarch64-linux-gnu-gcc --version | head -1)" >"$OUT/.built"
rm -rf "$B"
step "done: $OUT/Image ($(stat -c %s "$OUT/Image") bytes)"
