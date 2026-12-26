#!/bin/bash
# Trigger of EXT4-INODE-002: a 256-byte inode record with i_extra_isize 32 (fields through i_projid).
# subject: a regular file written by the driver on the 256-byte-inode volume. No control: every inode of this volume has the form.
set -eu
ID=EXT4-INODE-002
D="$MNT/cases/$ID"
mkdir -p "$D"
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --size 100
sync -f "$MNT"
