#!/bin/sh
# Run a job on an image under an older kernel (2.6.x) whose userspace is one static program: the initramfs route.
# WSL's userspace (glibc 2.39, built for Linux 3.2 and later) does not start on a 2.6 kernel, so vm-run.sh's 9p root gives no
# output there. Instead the VM boots an initramfs holding only oldinit (oldinit.c beside this script, static musl) as /init and
# the job file as /job.txt; oldinit runs the job's lines on the disks (/dev/vda, ...), prints each on the console and powers off.
# The same route boots the arm64 kernel with 64 KiB pages (setup-arm64-kernel.sh: linux-7.3-arm64-64k/Image, no bzImage) in
# qemu-system-aarch64 (virt machine, TCG) with oldinit-arm64: the one guest whose page size allows fs-verity tree blocks above 4 KiB.
# Usage: oldvm.sh --kernel 2.6.28|7.3-arm64-64k --job JOBFILE IMAGE...      (run as root: the initramfs holds a /dev/console node)
# A word @INO:/PATH in the job is replaced before the boot by the inode number of /PATH on the first image (the pinned debugfs):
# what a mount option such as journal=N names, which v2.6.28 must be given at the first mount of a volume without a journal.
# Prints the job's lines (oldinit: ...); the exit code is the job's (the number of the line that failed), 3 when the VM ended
# without the job's last line.
set -eu
K=""; JOBF=""
while [ $# -gt 0 ]; do
  case "$1" in
    --kernel) K="$2"; shift 2 ;;
    --job) JOBF="$2"; shift 2 ;;
    --) shift; break ;;
    -*) echo "oldvm: unknown option $1"; exit 2 ;;
    *) break ;;
  esac
done
[ -n "$K" ] && [ -f "$JOBF" ] && [ $# -gt 0 ] || { echo "usage: oldvm.sh --kernel VERSION --job JOBFILE IMAGE..."; exit 2; }
HERE=$(cd "$(dirname "$0")" && pwd)
KDIR=/opt/corpus/kernels/linux-$K
if [ -f "$KDIR/bzImage" ]; then ARCH=x86_64; INIT=$HERE/oldinit
elif [ -f "$KDIR/Image" ]; then ARCH=aarch64; INIT=$HERE/oldinit-arm64
else echo "oldvm: no kernel $KDIR/bzImage or $KDIR/Image"; exit 2; fi
[ -x "$INIT" ] || { echo "oldvm: no $INIT (musl-gcc or aarch64-linux-gnu-gcc -static -O2 -o ... oldinit.c)"; exit 2; }
T=$(mktemp -d /tmp/oldvm.XXXXXX)
mkdir -p "$T/root/dev" "$T/root/sys"
cp "$INIT" "$T/root/init"
cp "$JOBF" "$T/root/job.txt"
for p in $(grep -o '@INO:/[^ ,]*' "$JOBF" | sort -u); do
  ino=$(/opt/corpus/e2fsprogs-1.47.4/sbin/debugfs -R "stat ${p#@INO:}" "$1" 2>/dev/null | sed -n 's/^Inode: \([0-9]*\).*/\1/p')
  [ -n "$ino" ] || { echo "oldvm: no inode for ${p#@INO:} on $1"; rm -rf "$T"; exit 2; }
  sed -i "s|$p|$ino|g" "$T/root/job.txt"
done
mknod "$T/root/dev/console" c 5 1
(cd "$T/root" && find . | cpio -o -H newc --quiet | gzip -9) >"$T/initrd.gz"
DISKS=""; N=0
for d in "$@"; do
  if [ "$ARCH" = x86_64 ]; then DISKS="$DISKS -drive file=$(realpath "$d"),format=raw,if=virtio,cache=none"
  else DISKS="$DISKS -drive file=$(realpath "$d"),format=raw,if=none,cache=none,id=d$N -device virtio-blk-device,drive=d$N"; fi
  N=$((N + 1))
done
if [ "$ARCH" = x86_64 ]; then
  qemu-system-x86_64 -enable-kvm -cpu host -smp 1 -m 512M -nographic -no-reboot \
    -kernel "$KDIR/bzImage" -initrd "$T/initrd.gz" -append "console=ttyS0 quiet panic=-1 rdinit=/init" \
    $DISKS >"$T/console.log" 2>&1 || true
else   # TCG: no KVM for arm64 on an x86 host
  qemu-system-aarch64 -M virt -cpu max -smp 1 -m 1G -nographic -no-reboot \
    -kernel "$KDIR/Image" -initrd "$T/initrd.gz" -append "console=ttyAMA0 quiet panic=-1 rdinit=/init" \
    $DISKS >"$T/console.log" 2>&1 || true
fi
tr -d '\r' <"$T/console.log" | grep '^oldinit:' || true
RC=$(tr -d '\r' <"$T/console.log" | sed -n 's/^oldinit: exit \([0-9]*\)$/\1/p' | tail -1)
if [ -z "$RC" ]; then echo "oldvm: the VM ended without the job's last line (console: $T/console.log)"; exit 3; fi
[ "$RC" = 0 ] && rm -rf "$T" || echo "oldvm: job line $RC failed (console: $T/console.log)"
exit "$RC"
