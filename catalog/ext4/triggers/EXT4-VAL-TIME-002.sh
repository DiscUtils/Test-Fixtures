#!/bin/bash
# Trigger of EXT4-VAL-TIME-002: a 256-byte inode whose atime and mtime are a 1901..1969 date (extended timestamp, epoch bits 0 0).
# subject: touched to 1950-06-15; control: touched to 2020-06-15 (epoch bits 0 0 too, base word sign bit clear).
set -eu
ID=EXT4-VAL-TIME-002
D="$MNT/cases/$ID"
mkdir -p "$D"
for o in subject control; do $CONTENT write "$D/$o" --seed "$SEED" --identity "/cases/$ID/$o" --size 100; done
touch -d '1950-06-15T00:00:00Z' "$D/subject"
touch -d '2020-06-15T00:00:00Z' "$D/control"
sync -f "$MNT"
