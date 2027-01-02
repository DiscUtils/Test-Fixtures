#!/bin/bash
# Run a job of file operations on disk images in a throwaway QEMU machine (WSL, root). machine.c beside this script is the
# machine's whole userspace; its head lists the operations.
#
# Usage: run-machine.sh KERNEL JOB DISK...     KERNEL: 2.2, 2.4, 2.6.20, arm64
#   The disks are written in place. In the job, @D1, @D2, ... are the disks in the order given (hda.. or vda..).
#   TIMEOUT      seconds for the whole machine (300)
#   MACHINE_OUT  a folder that keeps results.txt, console.log and status (else a temporary one, removed)
# Stdout: each operation's output and its line "<job line> <op> <args> <errno>", then the kernel's log (the whole console).
# Exit: 0 every operation that may not fail succeeded, 1 one failed, 2 usage, 3 the machine ended early (or hung).
set -eu
export LC_ALL=C
here=$(cd "$(dirname "$0")" && pwd)
W=/opt/corpus/work-reiser3/machines
[ $# -ge 3 ] || { echo "usage: run-machine.sh 2.2|2.4|2.6.20|arm64 JOB DISK..." >&2; exit 2; }
KV=$1; JOBF=$2; shift 2
case $KV in
  2.2) KERNEL=/opt/corpus/linux-2.2.19-reiserfs/bzImage ;;
  2.4) KERNEL=/opt/corpus/linux-2.4.37.11-reiserfs/bzImage ;;
  2.6.20) KERNEL=/opt/corpus/kernels/linux-2.6.20-all/bzImage ;;
  arm64) KERNEL=/opt/corpus/kernels/linux-6.12-arm64-64k-reiserfs/Image ;;
  *) echo "run-machine: KERNEL is 2.2, 2.4, 2.6.20 or arm64" >&2; exit 2 ;;
esac
[ -f "$KERNEL" ] || { echo "run-machine: no kernel $KERNEL" >&2; exit 2; }
[ -f "$JOBF" ] || { echo "run-machine: no job $JOBF" >&2; exit 2; }
[ $# -le 4 ] || { echo "run-machine: at most 4 disks" >&2; exit 2; }
for d in "$@"; do [ -f "$d" ] || { echo "run-machine: no disk $d" >&2; exit 2; }; done
mkdir -p $W
T=$(mktemp -d $W/run.XXXXXX)
trap 'rm -rf "$T"' EXIT
OUT=${MACHINE_OUT:-$T/out}
mkdir -p "$OUT" "$T/root/dev" "$T/root/proc"

# the init program and the job
tr -d '\r' <"$here/machine.c" >"$T/machine.c"
CFLAGS="-O2 -Wall -ffreestanding -fno-builtin -fno-stack-protector -fno-pie -no-pie -nostdlib -static -fno-tree-loop-distribute-patterns -fno-strict-aliasing -fno-asynchronous-unwind-tables"
if [ $KV = arm64 ]; then aarch64-linux-gnu-gcc $CFLAGS -o "$T/init" "$T/machine.c"
else gcc -m32 -march=i586 -mpreferred-stack-boundary=2 $CFLAGS -o "$T/init" "$T/machine.c"; fi
tr -d '\r' <"$JOBF" >"$T/root/job.txt"
NAMES="hda hdb hdc hdd"; [ $KV != arm64 ] || NAMES="vda vdb vdc vdd"
[ $KV != arm64 ] || date +%s >"$T/root/time"
i=0; for n in $NAMES; do i=$((i + 1)); sed -i "s/@D$i\\b/$n/g" "$T/root/job.txt"; done
mknod "$T/root/dev/console" c 5 1
mknod "$T/root/dev/null" c 1 3
if [ $KV != arm64 ]; then
  mknod "$T/root/dev/ttyS1" c 4 65
  mknod "$T/root/dev/hda" b 3 0; mknod "$T/root/dev/hdb" b 3 64; mknod "$T/root/dev/hdc" b 22 0; mknod "$T/root/dev/hdd" b 22 64
fi
case $KV in
  2.2|2.4)   # no initramfs: an ext2 initrd
    mknod "$T/root/dev/ram0" b 1 0; mkdir "$T/root/sbin"; cp "$T/init" "$T/root/sbin/init"
    mke2fs -q -F -t ext2 -O none -I 128 -b 1024 -m 0 -d "$T/root" "$T/initrd" 4096 >"$T/mke2fs.log" 2>&1 || { cat "$T/mke2fs.log" >&2; exit 2; } ;;
  *) cp "$T/init" "$T/root/init"; (cd "$T/root" && find . | cpio -o -H newc --quiet | gzip -1) >"$T/initrd" ;;
esac

# one machine at a time
exec 9>$W/lock
flock 9
: >"$OUT/console.log"; : >"$T/serial1"
LIMIT=${TIMEOUT:-300}
Q=(-display none -monitor none -no-reboot -net none -kernel "$KERNEL" -initrd "$T/initrd" -serial "file:$OUT/console.log")
i=0
for d in "$@"; do
  d=$(realpath "$d")
  if [ $KV = arm64 ]; then Q+=(-drive "file=$d,format=raw,if=none,id=d$i" -device "virtio-blk-device,drive=d$i,bus=virtio-mmio-bus.$i")
  else Q+=(-drive "file=$d,format=raw,if=ide,index=$i"); fi
  i=$((i + 1))
done
case $KV in
  2.2|2.4) E=(qemu-system-i386 -enable-kvm -M pc -cpu pentium -m 256 -append "root=/dev/ram0 rw init=/sbin/init console=ttyS0 panic=1") ;;
  2.6.20) E=(qemu-system-x86_64 -enable-kvm -machine pc,hpet=off -cpu qemu64 -smp 1 -m 512 -append "console=ttyS0 panic=1 reboot=t log_buf_len=1M rdinit=/init") ;;
  arm64) E=(qemu-system-aarch64 -M virt -cpu max -smp 1 -m 1024 -append "console=ttyAMA0 panic=-1 rdinit=/init") ;;
esac
SECOND=(); [ $KV = arm64 ] || SECOND=(-serial "file:$T/serial1")
START=$(date +%s)
rc=0
timeout -k 10 "$LIMIT" "${E[@]}" "${Q[@]}" "${SECOND[@]}" </dev/null >"$T/qemu.log" 2>&1 || rc=$?
SECS=$(($(date +%s) - START))
tr -d '\r' <"$OUT/console.log" >"$T/console"
# result lines start with byte 2: on the second serial port, or (arm64) in the console, where kernel lines are everything else
if [ $KV = arm64 ]; then
  sed -n 's/^.*\x02//p' "$T/console" >"$OUT/results.txt"
  grep -av $'\x02' "$T/console" >"$OUT/console.log" || true
else
  tr -d '\r' <"$T/serial1" | sed -n 's/^\x02//p' >"$OUT/results.txt"
  cp "$T/console" "$OUT/console.log"
fi
END=$(sed -n 's/^@exit\t\([01]\)$/\1/p' "$OUT/results.txt" | tail -1)
if [ -n "$END" ]; then STATE=done; RC=$END
elif [ $rc = 124 ] || [ $rc = 137 ]; then STATE=hang; RC=3
else STATE=ended; RC=3; fi
printf '%s %s %s\n' "$STATE" "$SECS" "$rc" >"$OUT/status"
awk -F'\t' '
  $1 == "@version" { print "kernel " $2; next }
  $1 == "@start" { open = $2 "\t" $3 "\t" $4; next }
  $1 == "@result" { print $2 "\t" $3 "\t" $4 "\t" $5; open = ""; next }
  $1 == "@exit" || $1 == "@walked" { next }
  { print }
  END { if (open != "") print open "\t-\tthe machine ended during this operation" }' "$OUT/results.txt"
echo "--- kernel log"
cat "$OUT/console.log"
[ -s "$T/qemu.log" ] && { echo "--- qemu"; cat "$T/qemu.log"; }
case $STATE in
  hang) echo "run-machine: the machine did not end within $LIMIT s" ;;
  ended) echo "run-machine: the machine ended before the job did (qemu exit $rc)" ;;
esac
[ "$RC" != 1 ] || echo "run-machine: an operation failed"
exit "$RC"
