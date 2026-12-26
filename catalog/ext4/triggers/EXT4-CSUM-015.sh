#!/bin/bash
# Trigger of EXT4-CSUM-015: one-block writes at blocks 0, 2, 4, 6 and 8: five extents, the tree moves to one external extent block
# (with metadata_csum it carries a tail). subject: five extents; control: four extents, all in the inode (no extent block).
set -eu
ID=EXT4-CSUM-015
D="$MNT/cases/$ID"
mkdir -p "$D"
BS=$(stat -f -c %S "$MNT")
ranges() { local r=""; for b in "$@"; do r="$r${r:+,}$((b * BS)):$BS"; done; echo "$r"; }
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --ranges "$(ranges 0 2 4 6 8)"
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --ranges "$(ranges 0 2 4 6)"
sync -f "$MNT"
