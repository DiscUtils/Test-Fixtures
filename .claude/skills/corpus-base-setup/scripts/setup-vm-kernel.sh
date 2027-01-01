#!/bin/sh
# Build a pinned Linux kernel for the corpus build VM (QEMU/KVM in WSL). Run as root.
# Usage: setup-vm-kernel.sh [--rebuild] [--debug | --qfmt-v1 | --btrfs] <version, e.g. 7.3>
# Downloads the release tarball from kernel.org into its own folder, checks its SHA-256 against kernel.org's list,
# builds bzImage with ext4 and the features the corpus needs built in, and gdb-friendly debug info. One line per step.
# Rerunnable: the tarball is downloaded once, a kernel already built in /opt/corpus/kernels/linux-<version> is kept (--rebuild to
# redo it), and its row in /opt/corpus/env.tsv is replaced, not appended.
# --debug: the same kernel with CONFIG_EXT4_DEBUG (the fc_debug_force and fc_debug_max_replay mount options: EXT4-FC-008), built
# from its own copy of the source into /opt/corpus/kernels/linux-<version>-debug, with the env.tsv row `linux@<version>-debug`
# (an older-writer row: a design selects it with "writers": {"linux": "<version>-debug"}; vm-run.sh --kernel <version>-debug).
# --qfmt-v1: the same kernel with CONFIG_QFMT_V1 (the original vfsold quota format, quotaon -F vfsold), its own
# tree, /opt/corpus/kernels/linux-<version>-qfmtv1, env.tsv row `linux@<version>-qfmtv1` (a design's VM step selects it with
# the step key "kernel": "<version>-qfmtv1", or the whole design with "writers": {"linux": "<version>-qfmtv1"}).
# --btrfs: the kernel for the btrfs, exFAT and ISO 9660 work: the same kernel with btrfs (POSIX ACLs; its compression and
# checksum algorithms come with it; experimental features off), exFAT, and ISO 9660 with Joliet and zisofs, its own tree,
# /opt/corpus/kernels/linux-<version>-btrfs (vm-run.sh --kernel <version>-btrfs). Its row goes to /opt/corpus/env-btrfs.tsv;
# env.tsv is not touched. JOBS=N caps the compile jobs (every variant; default: all CPUs).
set -eu
REBUILD=""; DEBUG=""; QV1=""; BTRFS=""
while [ $# -gt 1 ]; do
  case "$1" in
    --rebuild) REBUILD=1; shift ;;
    --debug) DEBUG=1; shift ;;
    --qfmt-v1) QV1=1; shift ;;
    --btrfs) BTRFS=1; shift ;;
    *) break ;;
  esac
done
[ $# -eq 1 ] || { echo "usage: setup-vm-kernel.sh [--rebuild] [--debug | --qfmt-v1 | --btrfs] <version>"; exit 2; }
V="$1"; MAJ="${V%%.*}"
ROOT=/opt/corpus; DL=$ROOT/downloads/linux-$V; LOG=$ROOT/logs
SUF=""; [ -n "$DEBUG" ] && SUF="-debug"; [ -n "$QV1" ] && SUF="-qfmtv1"; [ -n "$BTRFS" ] && SUF="-btrfs"
SRC=$ROOT/src/linux-$V$SUF; OUT=$ROOT/kernels/linux-$V$SUF
mkdir -p "$DL" "$OUT" "$LOG" "$ROOT/src"
step() { echo "$(date +%H:%M:%S) $*"; }

step "apt: qemu-system-x86, xz-utils, cpio"
DEBIAN_FRONTEND=noninteractive apt-get install -y -q qemu-system-x86 xz-utils cpio >"$LOG/apt-vm$SUF.log" 2>&1

if [ ! -f "$DL/linux-$V.tar.xz" ]; then
  step "download linux-$V.tar.xz"
  curl -fsSL -o "$DL/sha256sums.asc" "https://cdn.kernel.org/pub/linux/kernel/v$MAJ.x/sha256sums.asc"
  curl -fsSL -o "$DL/linux-$V.tar.xz.part" "https://cdn.kernel.org/pub/linux/kernel/v$MAJ.x/linux-$V.tar.xz"
  mv "$DL/linux-$V.tar.xz.part" "$DL/linux-$V.tar.xz"
fi
WANT=$(grep " linux-$V.tar.xz\$" "$DL/sha256sums.asc" | cut -d' ' -f1)
GOT=$(sha256sum "$DL/linux-$V.tar.xz" | cut -d' ' -f1)
[ -n "$WANT" ] && [ "$WANT" = "$GOT" ] || { echo "sha256 mismatch: want '$WANT' got '$GOT'"; exit 1; }
step "sha256 ok $GOT"

if [ -z "$REBUILD" ] && [ -f "$OUT/bzImage" ] && [ -f "$OUT/vmlinux" ]; then
  step "kernel $V$SUF already built in $OUT"
else
if [ ! -f "$SRC/Makefile" ]; then
  step "unpack"
  if [ -n "$SUF" ]; then   # its own tree, so the pinned kernel's build stays as it is
    rm -rf "$SRC.tmp"; mkdir -p "$SRC.tmp"
    tar -xJf "$DL/linux-$V.tar.xz" -C "$SRC.tmp"
    mv "$SRC.tmp/linux-$V" "$SRC"; rmdir "$SRC.tmp"
  else
    tar -xJf "$DL/linux-$V.tar.xz" -C "$ROOT/src"
  fi
fi
cd "$SRC"
step "configure"
make -s x86_64_defconfig >"$LOG/k-$V$SUF-config.log" 2>&1
make -s kvm_guest.config >>"$LOG/k-$V$SUF-config.log" 2>&1
C=scripts/config
# TRANSPARENT_HUGEPAGE: without it the block layer caps the block size at PAGE_SIZE (include/linux/blkdev.h BLK_MAX_BLOCK_SIZE),
# so ext4 block sizes 8K..64K fail to mount with "bad block size" even though ext4 supports bs > ps (fs/ext4/super.c).
$C -e TRANSPARENT_HUGEPAGE -e EXT4_FS -e EXT4_FS_POSIX_ACL -e EXT4_FS_SECURITY -e JBD2 -e FS_ENCRYPTION -e FS_VERITY \
   -e QUOTA -e QFMT_V2 -e QUOTACTL -e UNICODE \
   -e NET_9P -e NET_9P_VIRTIO -e 9P_FS -e 9P_FS_POSIX_ACL -e 9P_FS_SECURITY \
   -e VIRTIO -e VIRTIO_PCI -e VIRTIO_BLK -e BLK_DEV_LOOP \
   -e MD -e BLK_DEV_DM -e DM_LOG_WRITES -e DM_FLAKEY -e DM_SNAPSHOT \
   -e TMPFS -e TMPFS_POSIX_ACL -e TMPFS_XATTR -e OVERLAY_FS -e DEVTMPFS -e DEVTMPFS_MOUNT \
   -e DEBUG_INFO_DWARF5 -e GDB_SCRIPTS -d DEBUG_INFO_BTF -d RANDOMIZE_BASE \
   -e EXT2_FS -e EXT3_FS
[ -n "$DEBUG" ] && $C -e EXT4_DEBUG
[ -n "$QV1" ] && $C -e QFMT_V1
[ -n "$BTRFS" ] && $C -e BTRFS_FS -e BTRFS_FS_POSIX_ACL -d BTRFS_EXPERIMENTAL -e EXFAT_FS -e ISO9660_FS -e JOLIET -e ZISOFS \
   -e NLS_UTF8 -e BLK_DEV_LOOP
make -s olddefconfig >>"$LOG/k-$V$SUF-config.log" 2>&1
[ -z "$DEBUG" ] || grep -q '^CONFIG_EXT4_DEBUG=y' .config || { echo "CONFIG_EXT4_DEBUG did not stay set"; exit 1; }
[ -z "$QV1" ] || grep -q '^CONFIG_QFMT_V1=y' .config || { echo "CONFIG_QFMT_V1 did not stay set"; exit 1; }
if [ -n "$BTRFS" ]; then
  for o in BTRFS_FS BTRFS_FS_POSIX_ACL EXFAT_FS ISO9660_FS JOLIET ZISOFS NLS_UTF8 BLK_DEV_LOOP FS_VERITY; do
    grep -q "^CONFIG_$o=y" .config || { echo "CONFIG_$o did not stay set"; exit 1; }
  done
  ! grep -q '^CONFIG_BTRFS_EXPERIMENTAL=y' .config || { echo "CONFIG_BTRFS_EXPERIMENTAL is on"; exit 1; }
fi
step "build bzImage"
make -j"${JOBS:-$(nproc)}" bzImage >"$LOG/k-$V$SUF-build.log" 2>&1
cp arch/x86/boot/bzImage "$OUT/bzImage"; cp .config "$OUT/config"; cp vmlinux "$OUT/vmlinux"
fi
# One row per kernel in env.tsv: replace this kernel's row (the pinned `linux` row, or the debug kernel's `linux@<v>-debug`).
if [ -n "$BTRFS" ]; then
  printf 'linux\t%s%s\t%s\t%s\tconfig:%s\n' "$V" "$SUF" "$GOT" "$OUT" "$(sha256sum "$OUT/config" | cut -d' ' -f1)" >"$ROOT/env-btrfs.tsv.new"
  [ ! -f "$ROOT/env-btrfs.tsv" ] || awk -F'\t' '$1 != "linux"' "$ROOT/env-btrfs.tsv" >>"$ROOT/env-btrfs.tsv.new"
  mv "$ROOT/env-btrfs.tsv.new" "$ROOT/env-btrfs.tsv"
  step "done: $OUT/bzImage ($(stat -c %s "$OUT/bzImage") bytes)"
  exit 0
fi
touch "$ROOT/env.tsv"
if [ -n "$SUF" ]; then
  awk -F'\t' -v n="linux@$V$SUF" '$1 != n' "$ROOT/env.tsv" >"$ROOT/env.tsv.new"
  NOTE=CONFIG_EXT4_DEBUG; [ -n "$QV1" ] && NOTE=CONFIG_QFMT_V1
  printf 'linux@%s%s\t%s%s\t%s\t%s\t%s\n' "$V" "$SUF" "$V" "$SUF" "$GOT" "$OUT" "$NOTE" >>"$ROOT/env.tsv.new"
else
  awk -F'\t' -v v="$V" '!($1 == "linux" && $2 == v)' "$ROOT/env.tsv" >"$ROOT/env.tsv.new"
  printf 'linux\t%s\t%s\t%s\n' "$V" "$GOT" "$OUT" >>"$ROOT/env.tsv.new"
fi
mv "$ROOT/env.tsv.new" "$ROOT/env.tsv"
step "done: $OUT/bzImage ($(stat -c %s "$OUT/bzImage") bytes)"
