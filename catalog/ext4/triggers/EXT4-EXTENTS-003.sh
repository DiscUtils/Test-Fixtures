#!/bin/bash
# Trigger of EXT4-EXTENTS-003: one-block writes at blocks 0, 2, 4 and 6 of an empty file: four extents, the in-inode root full (4 of 4).
# subject: blocks 0, 2, 4, 6; control: blocks 0, 2 (two extents, root not full).
set -eu
ID=EXT4-EXTENTS-003
D="$MNT/cases/$ID"
mkdir -p "$D"
BS=$(stat -f -c %S "$MNT")
ranges() { local r=""; for b in "$@"; do r="$r${r:+,}$((b * BS)):$BS"; done; echo "$r"; }
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --ranges "$(ranges 0 2 4 6)"
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --ranges "$(ranges 0 2)"
sync -f "$MNT"
