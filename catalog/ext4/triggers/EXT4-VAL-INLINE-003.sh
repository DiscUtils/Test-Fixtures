#!/bin/bash
# Trigger of EXT4-VAL-INLINE-003: a 61-byte file on an inline_data volume: 60 bytes in i_block, 1 byte in system.data.
# subject: 61 bytes; control: 20 bytes (i_block only).
set -eu
ID=EXT4-VAL-INLINE-003
D="$MNT/cases/$ID"
mkdir -p "$D"
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --size 61
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --size 20
sync -f "$MNT"
