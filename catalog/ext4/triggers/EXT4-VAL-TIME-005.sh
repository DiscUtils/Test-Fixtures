#!/bin/bash
# Trigger of EXT4-VAL-TIME-005: creation time (i_crtime, i_crtime_extra) present, written by the driver at inode allocation.
# subject: a regular file created on the 256-byte-inode volume. No control: every inode of this volume has the fields.
set -eu
ID=EXT4-VAL-TIME-005
D="$MNT/cases/$ID"
mkdir -p "$D"
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --size 100
sync -f "$MNT"
