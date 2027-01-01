#!/bin/bash
# Trigger of EXT4-VAL-EXTENT-001: a volume with the extent feature set whose files are still block-mapped (first variant: no inode
# extent-mapped). Volume case; the extent bit is set afterwards by EXT4-VAL-EXTENT-001.post.sh (host, tune2fs -O extent on the unmounted
# image), so the files written here (before it) stay block-mapped.
# subject: a 20-block file (block map with an indirect block); no control (the volume carries the case; the observer's volume
# control lacks the feature).
set -eu
ID=EXT4-VAL-EXTENT-001
D="$MNT/cases/$ID"
mkdir -p "$D"
BS=$(stat -f -c %S "$MNT")
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --size $((20 * BS))
sync -f "$MNT"
