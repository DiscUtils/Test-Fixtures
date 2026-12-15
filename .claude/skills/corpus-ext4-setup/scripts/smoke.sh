#!/bin/sh
# Smoke test, the done check of corpus-ext4-setup: format a scratch image on the host with the pinned e2fsprogs, write to it inside
# the v7.3 VM (and check /proc/fs/ext4/vda/ while mounted), check it on the host. Run as root in WSL. Exit 0 when all pass.
set -eu
E=/opt/corpus/e2fsprogs-1.47.4
I=/tmp/smoke.img
rm -f $I; truncate -s 64M $I
$E/sbin/mke2fs -q -t ext4 -b 4096 -I 256 -F $I
/opt/corpus/vm/vm-run.sh --disk $I -- sh -c 'uname -r; mount -t ext4 /dev/vda /run/m && echo hello >/run/m/hello && setfattr -n user.case -v corpus /run/m/hello && touch -d 1950-01-01 /run/m/hello && stat -c "%n %s %y" /run/m/hello && getfattr -d /run/m/hello | grep user.case && grep -q . /proc/fs/ext4/vda/options && grep -q . /proc/fs/ext4/vda/mb_groups && echo proc-ext4-ok && umount /run/m && dmesg | grep -i ext4 | tail -2'
echo "--- host check"
$E/sbin/e2fsck -fn $I >/dev/null && echo "e2fsck: clean"
$E/sbin/debugfs -R "cat /hello" $I 2>/dev/null
