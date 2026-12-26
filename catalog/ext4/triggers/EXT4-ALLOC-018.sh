#!/bin/bash
# Trigger of EXT4-ALLOC-018: files created and some deleted, then the build's clean unmount writes superblock free counts equal to
# the sums of the descriptor counts. The volume carries the case: no subject.
set -eu
ID=EXT4-ALLOC-018
D="$MNT/cases/$ID"
mkdir -p "$D/work"
for i in 1 2 3 4 5 6; do $CONTENT write "$D/work/f$i" --seed "$SEED" --identity "/cases/$ID/work/f$i" --size $((i * 9000)); done
sync -f "$MNT"
rm -f "$D/work/f2" "$D/work/f4" "$D/work/f6"
rmdir "$D/work" 2>/dev/null || true
sync -f "$MNT"
