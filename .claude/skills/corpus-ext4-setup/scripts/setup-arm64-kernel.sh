#!/bin/sh
# Build the pinned v7.3 kernel for arm64 with 64 KiB pages (CONFIG_ARM64_64K_PAGES), for the one form that needs a page size above
# 4 KiB: fs-verity Merkle tree blocks above 4096 bytes (EXT4-VERITY-010; the tree block size is limited to the page size,
# fs/verity/open.c). The guest is qemu-system-aarch64 (Ubuntu's qemu-system-arm, TCG) booted by vm/oldvm.sh with the
# initramfs route: its only userspace is oldinit, cross-built static for arm64 (aarch64-linux-gnu-gcc). The source is the
# tarball setup-vm-kernel.sh downloaded and checked for v7.3 (/opt/corpus/downloads/linux-7.3), extracted afresh into its own
# folder, so the x86 tree's build is not touched. The config is tinyconfig plus what the guest needs (below), so a build takes
# minutes. Rerunnable: a kernel already built is kept (--rebuild to redo it). Run as root.
# Usage: setup-arm64-kernel.sh [--rebuild]
# Installs /opt/corpus/kernels/linux-7.3-arm64-64k/{Image,config} and /opt/corpus/vm/oldinit-arm64; env.tsv row linux@7.3-arm64-64k.
set -eu
REBUILD=""; [ "${1:-}" = "--rebuild" ] && REBUILD=1
V=7.3; ROOT=/opt/corpus; LOG=$ROOT/logs; DL=$ROOT/downloads/linux-$V
SRC=$ROOT/src/linux-$V-arm64-64k; OUT=$ROOT/kernels/linux-$V-arm64-64k
step() { echo "$(date +%H:%M:%S) $*"; }
command -v qemu-system-aarch64 >/dev/null && command -v aarch64-linux-gnu-gcc >/dev/null || {
  step "apt: qemu-system-arm, gcc-aarch64-linux-gnu"
  DEBIAN_FRONTEND=noninteractive apt-get install -y -q qemu-system-arm gcc-aarch64-linux-gnu libc6-dev-arm64-cross >"$LOG/apt-arm64.log" 2>&1; }
WANT=$(grep " linux-$V.tar.xz\$" "$DL/sha256sums.asc" | cut -d' ' -f1)
[ -n "$WANT" ] && [ "$(sha256sum "$DL/linux-$V.tar.xz" | cut -d' ' -f1)" = "$WANT" ] || {
  echo "no checked linux-$V.tar.xz in $DL (setup-vm-kernel.sh $V downloads it)"; exit 1; }
if [ -z "$REBUILD" ] && [ -f "$OUT/Image" ]; then
  step "linux $V arm64 64k: already built in $OUT"
else
  step "linux $V arm64 64k: extracting"
  rm -rf "$SRC" "$SRC.tmp"; mkdir -p "$SRC.tmp"
  tar -xJf "$DL/linux-$V.tar.xz" -C "$SRC.tmp" && mv "$SRC.tmp/linux-$V" "$SRC" && rmdir "$SRC.tmp"
  M="make -C $SRC ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-"
  $M tinyconfig >"$LOG/arm64-config.log" 2>&1
  # 64 KiB pages; the qemu virt machine (PL011 console, virtio-mmio disks, PSCI power-off); an initramfs; ext4 with fs-verity
  "$SRC/scripts/config" --file "$SRC/.config" -d ARM64_4K_PAGES -e ARM64_64K_PAGES \
    -e PRINTK -e TTY -e SERIAL_AMBA_PL011 -e SERIAL_AMBA_PL011_CONSOLE -e BINFMT_ELF -e PROC_FS -e SYSFS -e DEVTMPFS \
    -e BLK_DEV_INITRD -e RD_GZIP -e BLOCK -e BLK_DEV -e VIRTIO_MENU -e VIRTIO -e VIRTIO_MMIO -e VIRTIO_BLK \
    -e ARM_PSCI_FW -e POWER_RESET -e MULTIUSER -e FILE_LOCKING -e EXT4_FS -e FS_VERITY -e CRYPTO -e CRYPTO_SHA256
  $M olddefconfig >>"$LOG/arm64-config.log" 2>&1
  for o in ARM64_64K_PAGES VIRTIO_BLK VIRTIO_MMIO EXT4_FS FS_VERITY SERIAL_AMBA_PL011_CONSOLE BLK_DEV_INITRD; do
    grep -q "^CONFIG_$o=y" "$SRC/.config" || { echo "CONFIG_$o did not stay set (see $LOG/arm64-config.log)"; exit 1; }
  done
  step "linux $V arm64 64k: building"
  $M -j"$(nproc)" Image >"$LOG/arm64-make.log" 2>&1 || { echo "kernel build failed (see $LOG/arm64-make.log)"; exit 1; }
  mkdir -p "$OUT"
  cp "$SRC/arch/arm64/boot/Image" "$OUT/Image"; cp "$SRC/.config" "$OUT/config"
fi
step "oldinit for arm64"
aarch64-linux-gnu-gcc -static -O2 -Wall -o "$ROOT/vm/oldinit-arm64" "$ROOT/vm/oldinit.c"
touch "$ROOT/env.tsv"
grep -v "^linux@$V-arm64-64k	" "$ROOT/env.tsv" >"$ROOT/env.tsv.new" || true
printf 'linux@%s-arm64-64k\t%s-arm64-64k\t%s\t%s\tarm64 CONFIG_ARM64_64K_PAGES tinyconfig, %s\n' "$V" "$V" "$WANT" "$OUT" \
  "$(aarch64-linux-gnu-gcc --version | head -1)" >>"$ROOT/env.tsv.new"
mv "$ROOT/env.tsv.new" "$ROOT/env.tsv"
step "done: $OUT/Image"
