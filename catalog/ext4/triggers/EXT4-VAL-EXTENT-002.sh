#!/bin/bash
# Trigger of EXT4-VAL-EXTENT-002: one-block writes at blocks 0, 2, 4, 6 and 8 of an empty file: the fifth extent finds the in-inode
# root full and the driver grows the tree to depth 1, one index entry over one leaf of five extents.
# subject: blocks 0, 2, 4, 6, 8; control: blocks 0, 2, 4, 6 (four extents, depth 0).
set -eu
ID=EXT4-VAL-EXTENT-002
D="$MNT/cases/$ID"
mkdir -p "$D"
BS=$(stat -f -c %S "$MNT")
ranges() { local r=""; for b in "$@"; do r="$r${r:+,}$((b * BS)):$BS"; done; echo "$r"; }
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --ranges "$(ranges 0 2 4 6 8)"
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --ranges "$(ranges 0 2 4 6)"
sync -f "$MNT"
