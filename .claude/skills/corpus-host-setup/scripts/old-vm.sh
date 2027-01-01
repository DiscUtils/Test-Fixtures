#!/bin/sh
# Run a job on images under a 2.6 kernel (2.6.12, 2.6.20, 2.6.37 of older.tsv), which vm-run.sh cannot do: its userspace does
# not start there. The VM boots an initramfs holding oldjob.c (beside this script; its head lists the job's operations) as
# /init, with the disk bus the kernel has - IDE (hda, hdb, ...) before 2.6.25, virtio (vda, ...) from it - and a plain qemu64
# CPU. In the job, @D1, @D2, ... are the images' names in the order given. Run as root in WSL (needs musl-gcc).
#
# Usage: old-vm.sh --kernel 2.6.12-all --job JOBFILE [--out DIR] [--timeout SECONDS] IMAGE...
# Into DIR (a new temporary folder when not given; printed on the last line):
#   results.tsv  one line per operation run, in order, tab-separated: job line number, operation, arguments, errno (0: done;
#                '-': the VM ended during it), and the error text or the operation's output (stat)
#   kernel.log   the kernel's log at the end of the job; the whole console when the VM ended before the job did
#   console.log  the serial console
# Stdout: results.tsv, then "old-vm: ..." lines. Exit: 0 every operation done, 1 one failed (the job stopped there),
# 2 usage, 3 the VM ended (panic, hang until the timeout) before the job did.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
K=""; JOBF=""; OUT=""; LIMIT=120
while [ $# -gt 0 ]; do
  case "$1" in
    --kernel) K="$2"; shift 2 ;;
    --job) JOBF="$2"; shift 2 ;;
    --out) OUT="$2"; shift 2 ;;
    --timeout) LIMIT="$2"; shift 2 ;;
    --) shift; break ;;
    -*) echo "old-vm: unknown option $1"; exit 2 ;;
    *) break ;;
  esac
done
[ -n "$K" ] && [ -f "$JOBF" ] && [ $# -gt 0 ] ||
  { echo "usage: old-vm.sh --kernel VERSION --job JOBFILE [--out DIR] [--timeout SECONDS] IMAGE..."; exit 2; }
KDIR=/opt/corpus/kernels/linux-$K
[ -f "$KDIR/bzImage" ] || { echo "old-vm: no kernel $KDIR/bzImage"; exit 2; }
for f in "$@"; do [ -f "$f" ] || { echo "old-vm: no image $f"; exit 2; }; done
case "${K%-all}" in
  2.6.[0-9]|2.6.1[0-9]|2.6.2[0-4]) BUS=ide; D="hda hdb hdc hdd" ;;
  2.6.*) BUS=virtio; D="vda vdb vdc vdd" ;;
  *) echo "old-vm: $K is not a 2.6 kernel (vm-run.sh)"; exit 2 ;;
esac
# 2.6.12 panics on some boots ("IO-APIC + timer doesn't work"); 2.6.20 stops during its timer setup on QEMU's HPET.
APIC=""; case "${K%-all}" in 2.6.1[0-9]) APIC=noapic ;; esac
MACHINE=""; case "${K%-all}" in 2.6.2[0-4]) MACHINE="-machine pc,hpet=off" ;; esac
[ -n "$OUT" ] || OUT=$(mktemp -d /tmp/old-vm.XXXXXX)
mkdir -p "$OUT"
rm -f "$OUT/results.tsv" "$OUT/kernel.log" "$OUT/console.log"
T=$(mktemp -d /tmp/old-vm-root.XXXXXX)
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/root/dev"
tr -d '\r' <"$here/oldjob.c" >"$T/oldjob.c"
musl-gcc -static -O2 -Wall -o "$T/root/init" "$T/oldjob.c"
tr -d '\r' <"$JOBF" >"$T/root/job.txt"
i=0
for d in $D; do i=$((i + 1)); sed -i "s/@D$i\\b/$d/g" "$T/root/job.txt"; done
mknod "$T/root/dev/console" c 5 1
(cd "$T/root" && find . | cpio -o -H newc --quiet | gzip -9) >"$T/initrd.gz"
DISKS=""; i=0
for f in "$@"; do
  DISKS="$DISKS -drive file=$(realpath "$f"),format=raw,if=$BUS,index=$i"; i=$((i + 1))
done
# reboot=t (a triple fault) ends these VMs: with the default method 2.6.12 sometimes spins after "Restarting system." and the
# guest's reset never arrives. The net below ends such a QEMU. Not for a crash or power-off job (`shutdown`, `poweroff`), whose
# timing matters: those end by the guest's reset, or at --timeout with the job's result still taken.
# OLD_VM_APPEND: more kernel parameters, for tests (the last reboot= wins).
NET=1; ! grep -Eq '^[[:space:]]*(poweroff|shutdown)([[:space:]]|$)' "$T/root/job.txt" || NET=""
: >"$OUT/console.log"
timeout "$LIMIT" qemu-system-x86_64 -enable-kvm -cpu qemu64 -smp 1 -m 512M -nographic -no-reboot $MACHINE \
  -kernel "$KDIR/bzImage" -initrd "$T/initrd.gz" \
  -append "console=ttyS0 panic=-1 log_buf_len=1M reboot=t rdinit=/init $APIC ${OLD_VM_APPEND:-}" \
  $DISKS </dev/null >"$OUT/console.log" 2>&1 &
QEMU=$!   # timeout's pid: it passes SIGTERM on to QEMU, which then flushes the images and ends
trap 'kill "$QEMU" 2>/dev/null; exit 130' INT TERM HUP
waited=0
while [ -n "$NET" ] && kill -0 "$QEMU" 2>/dev/null; do
  sleep 1
  tr -d '\r' <"$OUT/console.log" | awk '/^oldjob-exit\t[01]$/ { x = 1 } x && /Restarting system\./ { f = 1 } END { exit !f }' || continue
  waited=$((waited + 1))
  [ "$waited" -le 5 ] || { kill -TERM "$QEMU" 2>/dev/null && echo "old-vm: the guest's reset did not arrive; ended QEMU"; break; }
done
wait "$QEMU" || true
trap - INT TERM HUP
tr -d '\r' <"$OUT/console.log" >"$T/console"
# results: each finished operation; one that started and never finished gets errno '-'
awk -F'\t' -v OFS='\t' '
  $1 == "oldjob-start" { open = $2 OFS $3 OFS $4 }
  $1 == "oldjob" { print $2, $3, $4, $5, $6; open = "" }
  END { if (open != "") print open, "-", "the VM ended during this operation" }' "$T/console" >"$OUT/results.tsv"
RC=$(sed -n 's/^oldjob-exit\t\([01]\)$/\1/p' "$T/console" | tail -1)
if grep -q '^oldjob-log-end$' "$T/console"; then
  sed -n '/^oldjob-log-begin$/,/^oldjob-log-end$/p' "$T/console" | sed '1d;$d' | sed '/^$/d' >"$OUT/kernel.log"
else cp "$T/console" "$OUT/kernel.log"; fi
cat "$OUT/results.tsv"
[ -n "$RC" ] || { echo "old-vm: the VM ended before the job did"; RC=3; }
[ "$RC" != 1 ] || echo "old-vm: an operation failed"
echo "old-vm: $OUT"
exit "$RC"
