#!/bin/bash
# Trigger of EXT4-ALLOC-001: a file whose data blocks lie in an initialized group: each of its clusters has its bit set in the
# group's block bitmap.
# subject: a 5-block file; control: an empty file (no data block, nothing to mark).
set -eu
ID=EXT4-ALLOC-001
D="$MNT/cases/$ID"
mkdir -p "$D"
BS=$(stat -f -c %S "$MNT")
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --size $((5 * BS))
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --size 0
sync -f "$MNT"
