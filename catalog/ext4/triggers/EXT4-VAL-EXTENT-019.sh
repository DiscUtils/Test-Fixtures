#!/bin/bash
# Trigger of EXT4-VAL-EXTENT-019: one-block writes at blocks 0 and 10 of an empty file: a hole of blocks 1..9 between two extents.
# subject: blocks 0 and 10; control: blocks 0 and 1 (no hole).
set -eu
ID=EXT4-VAL-EXTENT-019
D="$MNT/cases/$ID"
mkdir -p "$D"
BS=$(stat -f -c %S "$MNT")
ranges() { local r=""; for b in "$@"; do r="$r${r:+,}$((b * BS)):$BS"; done; echo "$r"; }
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --ranges "$(ranges 0 10)"
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --ranges "$(ranges 0 1)"
sync -f "$MNT"
