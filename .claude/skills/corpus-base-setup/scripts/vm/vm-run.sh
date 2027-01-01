#!/bin/sh
# Run a command inside a QEMU/KVM VM booted with a pinned kernel, with WSL's own userspace shared read-only.
# Usage: vm-run.sh [--kernel 7.3] [[--sector-size N] --disk IMAGE]... [--append WORDS]... [--gdb] [--mem 2G] [--smp 1] [--keep-job DIR] [--crash] [--quiet] [--slots N --qmp SOCKET --job-dir DIR] -- <command...>
#   --smp N gives the VM N CPUs (default 1). One CPU keeps block placement reproducible: ext4's mballoc puts a small file in the
#   preallocation of the CPU the writer runs on (per-CPU locality groups, fs/ext4/mballoc.c ext4_mb_group_or_file), so with
#   two CPUs the same triggers can place the same file in different blocks from one build to the next.
#   --keep-job DIR copies the whole /job (out.log, exit, console.log, and the files the command wrote there) to DIR, success or not;
#   without it /job is deleted when the command exits 0, so what the host needs must be on stdout.
#   --crash expects the command to end the VM itself, with its volume still mounted (a crash step: fsop.py crash writes /job/crash,
#   then the command powers the VM off without an unmount; the disk is left as a power cut leaves it). A boot that ends with no
#   `exit` file and a /job/crash file is then a success (exit 0, one line saying so); without /job/crash it is still exit 3.
#   Disks appear in the VM as /dev/vda, /dev/vdb, ... in the order given (raw, cache=none). QEMU opens a file whose size is no multiple
#   of 4096 only through the host's page cache: such a disk gets cache=writeback, which the VM sees no difference in, and is synced at the end.
#   --sector-size N (512, the default, or 4096) is the logical and physical sector size of the drives given by the --disk options after it.
#   --append WORDS puts more words at the end of the kernel command line (gpt); it may be given more than once.
#   The command runs as root in the VM with /job as its working folder (a writable share of a temp folder);
#   its stdout and stderr go to this script's stdout, and its exit code is this script's exit code.
#   --slots N --qmp SOCKET --job-dir DIR (tools/corpus/phase2/batch.py) boots with N disk slots instead of --disk files: virtio disks on
#   the block nodes slot0, slot1, ..., empty at first, whose file the host changes over QMP while the VM has no driver on them. DIR is
#   /job, and is kept.
#   --quiet sends the kernel's emergencies alone to the serial console (loglevel=1; an oops turns it on in full): a kernel that logs without
#   end is then not slowed by the console. dmesg in the VM has every line all the same.
#   The VM runs at nice 19, whoever starts it, so that the host stays usable.
#   --gdb starts QEMU's gdb stub on tcp::1234 and waits for gdb before booting (vmlinux is beside bzImage).
#   The root share uses multidevs=remap: without it the host's /proc and /sys mount points can share a 9p qid, the guest (cache=loose)
#   takes them for one directory, and sysfs lands on /proc (seen 2026-12-12: no /proc/self in the VM).
# Prints only the command's output plus, on failure, one line naming the cause and the console log.
set -eu
K=7.3; MEM=2G; SMP=1; GDB=""; DISKS=""; KEEP=""; CRASH=""; NDISK=0; SYNC=""; QMP=""; JOBDIR=""; LEVEL=""; SEC=512; SECS=""; BIG=""; APPEND=""
while [ $# -gt 0 ]; do
  case "$1" in
    --keep-job) KEEP="$(realpath -m "$2")"; shift 2 ;;
    --kernel) K="$2"; shift 2 ;;
    --disk) F=$(realpath "$2"); CACHE=none
      [ $(($(stat -c %s "$F") % 4096)) = 0 ] || { CACHE=writeback; SYNC="$SYNC $F"; }
      [ $(($(stat -c %s "$F") % SEC)) = 0 ] || { echo "vm-run: $F is no whole number of $SEC-byte sectors"; exit 2; }
      DISKS="$DISKS -drive file=$F,format=raw,if=virtio,cache=$CACHE"; NDISK=$((NDISK + 1))
      SECS="$SECS $SEC"; [ "$SEC" = 512 ] || BIG=1; shift 2 ;;
    --sector-size) case "$2" in 512|4096) SEC=$2 ;; *) echo "vm-run: --sector-size is 512 or 4096"; exit 2 ;; esac; shift 2 ;;
    --append) APPEND="$APPEND $2"; shift 2 ;;
    --slots) n=0
      while [ $n -lt "$2" ]; do   # what -drive if=virtio,cache=none makes, over a file of nothing
        DISKS="$DISKS -blockdev driver=null-co,node-name=none$n,size=1048576,read-zeroes=on"
        DISKS="$DISKS -blockdev driver=raw,node-name=slot$n,cache.direct=on,file=none$n -device virtio-blk-pci,drive=slot$n,write-cache=on"
        n=$((n + 1)); done
      NDISK=$2; shift 2 ;;
    --qmp) QMP="-qmp unix:$2,server=on,wait=off"; shift 2 ;;
    --job-dir) JOBDIR="$(realpath -m "$2")"; shift 2 ;;
    --gdb) GDB="-s -S"; shift ;;
    --mem) MEM="$2"; shift 2 ;;
    --smp) SMP="$2"; shift 2 ;;
    --crash) CRASH=1; shift ;;
    --quiet) LEVEL=" loglevel=1"; shift ;;
    --) shift; break ;;
    *) echo "vm-run: unknown option $1"; exit 2 ;;
  esac
done
[ $# -gt 0 ] || { echo "vm-run: no command"; exit 2; }
# The machine's own PCI slots take 26 disks as -drive if=virtio makes them. More go eight to a slot, as functions, from slot 0x10 up: in the
# order given, so the guest names them vda, ..., vdz, vdaa, ... A drive with another sector size needs a -device of its own, and then every
# disk gets one: QEMU makes the if=virtio drives after all -device ones, which would change the order.
[ -z "$BIG" ] || [ -z "$QMP" ] || { echo "vm-run: --sector-size does not go with --slots"; exit 2; }
if [ -z "$QMP" ] && { [ "$NDISK" -gt 26 ] || [ -n "$BIG" ]; }; then
  [ "$NDISK" -le 128 ] || { echo "vm-run: 128 disks at most"; exit 2; }
  n=0; ALL=""
  for w in $DISKS; do
    [ "$w" != -drive ] || continue
    FN=$((n % 8)); MF=""; [ $FN != 0 ] || MF=",multifunction=on"
    AT=""; [ "$NDISK" -le 26 ] || AT=",addr=$(printf %x.%d $((16 + n / 8)) $FN)$MF"
    S=$(echo $SECS | cut -d" " -f$((n + 1)))
    BS=""; [ "$S" = 512 ] || BS=",logical_block_size=$S,physical_block_size=$S"
    ALL="$ALL -drive ${w%,if=virtio,cache=*},if=none,id=d$n,cache=${w##*,cache=}"
    ALL="$ALL -device virtio-blk-pci,drive=d$n$AT$BS"
    n=$((n + 1))
  done
  DISKS=$ALL
fi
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
if [ -n "$JOBDIR" ]; then JOB=$JOBDIR; mkdir -p "$JOB"; else JOB=$(mktemp -d /tmp/vm-job.XXXXXX); fi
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
renice -n 19 -p $$ >/dev/null 2>&1 || true
qemu-system-x86_64 -enable-kvm -cpu host -smp "$SMP" -m "$MEM" -nographic -no-reboot $GDB $QMP \
  -kernel "$KDIR/bzImage" \
  -append "console=ttyS0 quiet$LEVEL panic=-1 root=$RT rootfstype=9p rootflags=trans=virtio,version=$P9$P9C ro init=/opt/corpus/vm/init.sh$JOBARG$APPEND" \
  -fsdev local,id=rootfs,path=/,security_model=none,readonly=on,multidevs=remap -device virtio-9p-pci,fsdev=rootfs,mount_tag=$RT \
  $JOB9P $DISKS $JOBBLK >"$JOB/console.log" 2>&1 || true
[ -z "$SYNC" ] || sync $SYNC
if [ -n "$JOBARG" ]; then   # the job image's files back into $JOB
  for f in out.log exit crash; do "$E2/debugfs" -R "dump /$f $JOB/$f" "$JOB.img" >/dev/null 2>&1; [ -s "$JOB/$f" ] || rm -f "$JOB/$f"; done
  [ -z "$KEEP" ] || { mkdir -p "$JOB/jobfs" && "$E2/debugfs" -R "rdump / $JOB/jobfs" "$JOB.img" >/dev/null 2>&1; }
  rm -f "$JOB.img"
fi
cat "$JOB/out.log" 2>/dev/null || true
[ -z "$KEEP" ] || { mkdir -p "$KEEP" && cp -a "$JOB/." "$KEEP/"; }
if [ -f "$JOB/exit" ]; then
  RC=$(cat "$JOB/exit"); [ "$RC" = 0 ] || echo "vm-run: command exited $RC (console: $JOB/console.log)"
  if [ "$RC" = 0 ] && [ -z "$JOBDIR" ]; then rm -rf "$JOB"; fi
  exit "$RC"
fi
if [ -n "$CRASH" ] && [ -f "$JOB/crash" ]; then
  echo "vm-run: the VM ended by a crash step ($(cat "$JOB/crash")): no unmount, no exit file, as expected"
  rm -rf "$JOB"; exit 0
fi
echo "vm-run: the VM ended without running the command (console: $JOB/console.log)"; exit 3
