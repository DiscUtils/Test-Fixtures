#!/bin/sh
# Read a btrfs volume on the arm64 kernel with 64 KiB pages (setup-arm64-btrfs-kernel.sh), in qemu-system-aarch64 (TCG). The
# image is mounted read-only from a throwaway overlay, so it is not written; every regular file is copied out into DIR under
# its path. Compiles arm64-read.c, the guest's only program, on each run. Run as root in WSL.
# Usage: arm64-read.sh IMAGE DIR          (DIR: new or empty)
# Prints the guest's lines and the kernel's btrfs lines. Exit 0: everything read; 1: the mount or a read failed; 3: no result.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
[ $# = 2 ] || { echo "usage: arm64-read.sh IMAGE DIR"; exit 2; }
IMG=$(realpath "$1"); DIR=$2
KDIR=/opt/corpus/kernels/linux-7.3-arm64-64k-btrfs
[ -f "$KDIR/Image" ] || { echo "arm64-read: no $KDIR/Image (setup-arm64-btrfs-kernel.sh)"; exit 2; }
T=$(mktemp -d /tmp/arm64-read.XXXXXX)
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/root/dev" "$T/root/mnt" "$DIR"
aarch64-linux-gnu-gcc -static -O2 -Wall -o "$T/root/init" "$here/arm64-read.c"
mknod "$T/root/dev/console" c 5 1
(cd "$T/root" && find . | cpio -o -H newc --quiet | gzip) >"$T/initrd.gz"
# The files fit in a sparse disk larger than the volume may hold, compressed data included.
truncate -s 2G "$T/out.raw"
qemu-img create -q -f qcow2 -F raw -b "$IMG" "$T/overlay.qcow2"
timeout 600 qemu-system-aarch64 -M virt -cpu max -smp 1 -m 1G -nographic -no-reboot \
  -kernel "$KDIR/Image" -initrd "$T/initrd.gz" -append "console=ttyAMA0 loglevel=7 panic=-1 rdinit=/init" \
  -drive file="$T/overlay.qcow2",format=qcow2,if=none,id=d0 -device virtio-blk-device,drive=d0 \
  -drive file="$T/out.raw",format=raw,if=none,id=d1 -device virtio-blk-device,drive=d1 >"$T/console.log" 2>&1 || true
tr -d '\r' <"$T/console.log" | grep -E '^arm64-read:|BTRFS' | sed 's/^\[[ 0-9.]*\] //' || true
RC=$(tr -d '\r' <"$T/console.log" | sed -n 's/^arm64-read: exit \([0-9]*\)$/\1/p' | tail -1)
[ -n "$RC" ] || { tail -20 "$T/console.log"; echo "arm64-read: no result"; exit 3; }
python3 -I - "$T/out.raw" "$DIR" <<'PY'
import os, sys
with open(sys.argv[1], "rb") as f:
    while True:
        line = f.readline(8192)
        if not line.startswith(b"F "):
            break
        _, size, path = line.rstrip(b"\n").split(b" ", 2)
        dest = os.path.join(os.fsencode(sys.argv[2]), path.lstrip(b"/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as g:
            g.write(f.read(int(size)))
PY
exit "$RC"
