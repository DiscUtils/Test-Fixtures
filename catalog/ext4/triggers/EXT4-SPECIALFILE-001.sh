#!/bin/bash
# Trigger of EXT4-SPECIALFILE-001: character device with the old 16-bit device number (i_block[0] = major*256 + minor, i_block[1] = 0).
# subject: mknod c 5 1; control: mknod c 300 1 (major above 255: new encoding, i_block[0] = 0).
set -eu
ID=EXT4-SPECIALFILE-001
D="$MNT/cases/$ID"
mkdir -p "$D"
mknod "$D/subject" c 5 1
mknod "$D/control" c 300 1
sync -f "$MNT"
