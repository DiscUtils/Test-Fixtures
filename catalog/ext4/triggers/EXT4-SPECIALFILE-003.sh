#!/bin/bash
# Trigger of EXT4-SPECIALFILE-003: FIFO inode (S_IFIFO, size 0, i_block all zero).
# subject: mkfifo; control: character device 5:1 (its i_block[0] is non-zero).
set -eu
ID=EXT4-SPECIALFILE-003
D="$MNT/cases/$ID"
mkdir -p "$D"
mkfifo "$D/subject"
mknod "$D/control" c 5 1
sync -f "$MNT"
