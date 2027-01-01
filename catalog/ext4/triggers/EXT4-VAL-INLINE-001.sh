#!/bin/bash
# Trigger of EXT4-VAL-INLINE-001: a 20-byte file on an inline_data volume: data only in i_block.
# subject: 20 bytes; control: 8000 bytes (does not fit inline, extent-mapped).
set -eu
ID=EXT4-VAL-INLINE-001
D="$MNT/cases/$ID"
mkdir -p "$D"
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --size 20
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --size 8000
sync -f "$MNT"
