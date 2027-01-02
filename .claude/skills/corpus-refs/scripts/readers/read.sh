#!/bin/sh
# Read a bare ReFS volume image with the open-source readers, each in its own throwaway guest without a network (setup.sh
# made the kernel and the disk). Run as root in WSL:
#   wsl -d Ubuntu -u root -- sh read.sh IMAGE OUTDIR [linux-refs] [openrefs] [forefst]
# Writes OUTDIR/<reader>.jsonl and <reader>.log. IMAGE is a raw volume without a partition table; the guests get a
# read-only disk of a copy. A guest is killed 120 s after its start.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
B=/opt/corpus/refs-readers
[ $# -ge 2 ] || { echo "usage: read.sh IMAGE OUTDIR [reader...]"; exit 2; }
IMAGE=$1; OUT=$2; shift 2
[ $# -gt 0 ] || set -- linux-refs openrefs forefst
for r; do case $r in linux-refs|openrefs|forefst) ;; *) echo "unknown reader $r"; exit 2 ;; esac; done
[ -f "$IMAGE" ] || { echo "no image $IMAGE"; exit 2; }
[ -f $B/disk/root.img ] && [ -f $B/kernel/bzImage ] || { echo "run setup.sh first"; exit 2; }
mkdir -p "$OUT" $B/tmp
T=$(mktemp -d $B/tmp/read.XXXXXX)
trap 'rm -rf "$T"' EXIT
trap 'exit 130' INT TERM HUP
cp --sparse=always "$IMAGE" "$T/volume.img"
chmod 444 "$T/volume.img"

one() {
  r=$1; J=$T/$r
  mkdir "$J"
  cp "$here/guest-read.sh" "$here/dump.py" "$J/"
  printf 'READER=%s\nLIMIT=108\n' "$r" >"$J/args"
  # forefst gets the most CPUs (one process on each); refs-fuse under our walk is slowest when its wakeups cross CPUs
  case $r in forefst) cpus=6 mem=5G ;; openrefs) cpus=1 mem=2G ;; *) cpus=4 mem=2G ;; esac
  start=$(date +%s.%N)
  rc=0
  timeout -s KILL 120 qemu-system-x86_64 -enable-kvm -cpu host -smp $cpus -m $mem -nodefaults -display none -serial stdio \
    -nic none -no-reboot -sandbox on,obsolete=deny,elevateprivileges=deny,spawn=deny,resourcecontrol=deny \
    -kernel $B/kernel/bzImage -append "console=ttyS0 quiet panic=-1 root=/dev/vda ro init=/bin/sh -- -c \"mount -t 9p -o trans=virtio,version=9p2000.L job /job; exec sh /job/guest-read.sh\"" \
    -drive file=$B/disk/root.img,format=raw,if=virtio,readonly=on \
    -drive file="$T/volume.img",format=raw,if=virtio,readonly=on \
    -fsdev local,id=job,path="$J",security_model=mapped-xattr -device virtio-9p-pci,fsdev=job,mount_tag=job \
    </dev/null >"$T/$r.console" 2>&1 || rc=$?
  end=$(date +%s.%N)
  rm -f "$J/console.log"
  cp "$T/$r.console" "$J/console.log"
  python3 -I "$here/compose.py" "$r" "$J" "$OUT" $rc "$(echo "$end $start" | awk '{print $1 - $2}')" >"$T/$r.line"
}

for r; do one $r & done
wait
for r; do cat "$T/$r.line" 2>/dev/null || echo "$r: no result"; done
