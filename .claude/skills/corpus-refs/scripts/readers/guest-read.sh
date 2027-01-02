#!/bin/sh
# PID 1 of a read guest (read.sh): root is the reader disk, read-only; /dev/vdb is the image, read-only; /job is the only
# writable share. Runs dump.py for one reader under its time limit, then powers off.
export PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/tmp
mount -t proc p /proc
mount -t sysfs s /sys
mount -t devtmpfs d /dev 2>/dev/null
mount -t tmpfs -o size=3g t /tmp
mount -t tmpfs r /run
mount -t 9p -o trans=virtio,version=9p2000.L job /job
. /job/args
timeout -s KILL "$LIMIT" python3 -I -u /job/dump.py "$READER" >>/job/run.log 2>&1
echo $? >/job/rc
dmesg >/job/dmesg.log 2>/dev/null
sync
# The power-off takes the disks away while this shell still runs: wait with builtins only, so that nothing is loaded.
echo o >/proc/sysrq-trigger
while :; do :; done
