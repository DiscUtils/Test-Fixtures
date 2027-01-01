#!/bin/sh
# PID 1 of the corpus build VM (see vm-run.sh). The root is WSL's own filesystem, read-only over 9p.
export PATH=/opt/corpus/e2fsprogs-1.47.4/sbin:/opt/corpus/e2fsprogs-1.47.4/bin:/usr/sbin:/usr/bin:/sbin:/bin
mount -t proc proc /proc
mount -t sysfs sys /sys
if ! mount -t devtmpfs dev /dev 2>/dev/null; then
  # A kernel before v2.6.32 (an older-driver route) has no devtmpfs: a tmpfs /dev with the nodes the build needs.
  mount -t tmpfs dev /dev
  mknod -m 666 /dev/null c 1 3; mknod -m 666 /dev/zero c 1 5; mknod -m 444 /dev/random c 1 8; mknod -m 444 /dev/urandom c 1 9
  mknod -m 600 /dev/console c 5 1; mknod -m 666 /dev/tty c 5 0
  maj=$(awk '$2 == "virtblk" {print $1}' /proc/devices)
  n=0; for d in a b c d; do [ -z "$maj" ] || mknod /dev/vd$d b "$maj" $((n * 16)); n=$((n + 1)); done
fi
mount -t tmpfs tmp /tmp
mount -t tmpfs run /run
mkdir -p /run/m
# The job share: 9p2000.L from v2.6.36; a 2.6 kernel gets an ext2 image on a virtio disk instead (vm-run.sh corpus_job=)
JOBDEV=$(sed -n 's/.*corpus_job=\([^ ]*\).*/\1/p' /proc/cmdline)
if [ -n "$JOBDEV" ]; then
  mount -t ext2 "$JOBDEV" /job
else
  mount -t 9p -o trans=virtio,version=9p2000.L job /job
fi
sh /job/cmd.sh >/job/out.log 2>&1
echo $? >/job/exit
sync
echo o >/proc/sysrq-trigger
