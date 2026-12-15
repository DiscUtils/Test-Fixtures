#!/bin/sh
# Run a command inside a QEMU/KVM VM booted with a pinned kernel, with WSL's own userspace shared read-only.
# Usage: vm-run.sh [--kernel 7.3] [--disk IMAGE]... [--gdb] [--mem 2G] [--smp 1] [--keep-job DIR] [--crash] -- <command...>
#   --smp N gives the VM N CPUs (default 1). One CPU keeps block placement reproducible: ext4's mballoc puts a small file in the
#   preallocation of the CPU the writer runs on (per-CPU locality groups, fs/ext4/mballoc.c ext4_mb_group_or_file), so with
#   two CPUs the same triggers can place the same file in different blocks from one build to the next.
#   --keep-job DIR copies the whole /job (out.log, exit, console.log, and the files the command wrote there) to DIR, success or not;
#   without it /job is deleted when the command exits 0, so what the host needs must be on stdout.
#   --crash expects the command to end the VM itself, with its volume still mounted (a crash step: fsop.py crash writes /job/crash,
#   then the command powers the VM off without an unmount; the disk is left as a power cut leaves it). A boot that ends with no
#   `exit` file and a /job/crash file is then a success (exit 0, one line saying so); without /job/crash it is still exit 3.
#   Disks appear in the VM as /dev/vda, /dev/vdb, ... in the order given (raw, written through, no cache).
#   The command runs as root in the VM with /job as its working folder (a writable share of a temp folder);
#   its stdout and stderr go to this script's stdout, and its exit code is this script's exit code.
#   --gdb starts QEMU's gdb stub on tcp::1234 and waits for gdb before booting (vmlinux is beside bzImage).
#   The root share uses multidevs=remap: without it the host's /proc and /sys mount points can share a 9p qid, the guest (cache=loose)
#   takes them for one directory, and sysfs lands on /proc (seen 2026-12-12: no /proc/self in the VM).
# Prints only the command's output plus, on failure, one line naming the cause and the console log.
set -eu
K=7.3; MEM=2G; SMP=1; GDB=""; DISKS=""; KEEP=""; CRASH=""; NDISK=0
while [ $# -gt 0 ]; do
  case "$1" in
    --keep-job) KEEP="$(realpath -m "$2")"; shift 2 ;;
    --kernel) K="$2"; shift 2 ;;
    --disk) DISKS="$DISKS -drive file=$(realpath "$2"),format=raw,if=virtio,cache=none"; NDISK=$((NDISK + 1)); shift 2 ;;
    --gdb) GDB="-s -S"; shift ;;
    --mem) MEM="$2"; shift 2 ;;
    --smp) SMP="$2"; shift 2 ;;
    --crash) CRASH=1; shift ;;
    --) shift; break ;;
    *) echo "vm-run: unknown option $1"; exit 2 ;;
  esac
done
[ $# -gt 0 ] || { echo "vm-run: no command"; exit 2; }
KDIR=/opt/corpus/kernels/linux-$K
[ -f "$KDIR/bzImage" ] || { echo "vm-run: no kernel $KDIR/bzImage"; exit 2; }
# The root share's tag. v6 and later mount a 9p root by its tag (root=rootfs). An older kernel (an older-driver route,
# setup-older-kernel.sh) mounts it only through the block-root path, whose device name /dev/root is passed to 9p as the tag.
case "$K" in
  [6-9].*|[1-9][0-9].*) RT=rootfs ;;
  *) RT=/dev/root ;;
esac
# 9p2000.L exists from v2.6.36; a 2.6 kernel mounts the root share as 9p2000.u (init.sh falls back the same way for /job)
case "$K" in
  2.*) P9=9p2000.u; P9C="" ;;
  *) P9=9p2000.L; P9C=",cache=loose" ;;
esac
JOB=$(mktemp -d /tmp/vm-job.XXXXXX)
# The command, quoted as given.
{ printf '#!/bin/sh\ncd /job\n'; for a in "$@"; do printf "'%s' " "$(printf %s "$a" | sed "s/'/'\\\\''/g")"; done; printf '\n'; } >"$JOB/cmd.sh"
# The job share. A 2.6 kernel has one virtio-9p channel (net/9p/trans_virtio.c MAX_9P_CHAN) and no mount tags, so the root
# share is its only 9p device and /job is an ext2 image on the virtio disk after the --disk ones (init.sh: corpus_job=), made
# from $JOB with the pinned mke2fs and read back with its debugfs when the VM has ended.
E2=/opt/corpus/e2fsprogs-1.47.4/sbin
case "$K" in
  2.*) "$E2/mke2fs" -q -F -t ext2 -I 128 -O ^resize_inode,^dir_index -L corpusjob -d "$JOB" "$JOB.img" 64M
       JOB9P=""; JOBBLK="-drive file=$JOB.img,format=raw,if=virtio,cache=none"
       JOBARG=" corpus_job=/dev/vd$(printf "\\$(printf %o $((97 + NDISK)))")" ;;
  *) JOB9P="-fsdev local,id=job,path=$JOB,security_model=none -device virtio-9p-pci,fsdev=job,mount_tag=job"; JOBBLK=""; JOBARG="" ;;
esac
qemu-system-x86_64 -enable-kvm -cpu host -smp "$SMP" -m "$MEM" -nographic -no-reboot $GDB \
  -kernel "$KDIR/bzImage" \
  -append "console=ttyS0 quiet panic=-1 root=$RT rootfstype=9p rootflags=trans=virtio,version=$P9$P9C ro init=/opt/corpus/vm/init.sh$JOBARG" \
  -fsdev local,id=rootfs,path=/,security_model=none,readonly=on,multidevs=remap -device virtio-9p-pci,fsdev=rootfs,mount_tag=$RT \
  $JOB9P $DISKS $JOBBLK >"$JOB/console.log" 2>&1 || true
if [ -n "$JOBARG" ]; then   # the job image's files back into $JOB
  for f in out.log exit crash; do "$E2/debugfs" -R "dump /$f $JOB/$f" "$JOB.img" >/dev/null 2>&1; [ -s "$JOB/$f" ] || rm -f "$JOB/$f"; done
  [ -z "$KEEP" ] || { mkdir -p "$JOB/jobfs" && "$E2/debugfs" -R "rdump / $JOB/jobfs" "$JOB.img" >/dev/null 2>&1; }
  rm -f "$JOB.img"
fi
cat "$JOB/out.log" 2>/dev/null || true
[ -z "$KEEP" ] || { mkdir -p "$KEEP" && cp -a "$JOB/." "$KEEP/"; }
if [ -f "$JOB/exit" ]; then
  RC=$(cat "$JOB/exit"); [ "$RC" = 0 ] || echo "vm-run: command exited $RC (console: $JOB/console.log)"
  [ "$RC" = 0 ] && rm -rf "$JOB"
  exit "$RC"
fi
if [ -n "$CRASH" ] && [ -f "$JOB/crash" ]; then
  echo "vm-run: the VM ended by a crash step ($(cat "$JOB/crash")): no unmount, no exit file, as expected"
  rm -rf "$JOB"; exit 0
fi
echo "vm-run: the VM ended without running the command (console: $JOB/console.log)"; exit 3
