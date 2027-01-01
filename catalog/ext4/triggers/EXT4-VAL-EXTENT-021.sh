#!/bin/bash
# Trigger of EXT4-VAL-EXTENT-021: an empty file truncated up to 1 MiB: extent header with zero entries, i_size 1 MiB.
# subject: that file; control: a file of one written block.
set -eu
ID=EXT4-VAL-EXTENT-021
D="$MNT/cases/$ID"
mkdir -p "$D"
: > "$D/subject"
truncate -s 1048576 "$D/subject"
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --size 4096
sync -f "$MNT"
