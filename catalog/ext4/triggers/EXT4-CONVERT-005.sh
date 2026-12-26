#!/bin/bash
# Trigger of EXT4-CONVERT-005: volume case (journal removed). The trigger only makes the case folder and a file;
# EXT4-CONVERT-005.post.sh runs tune2fs -O ^has_journal on the unmounted image (clean, no needs_recovery after the unmount).
set -eu
ID=EXT4-CONVERT-005
D="$MNT/cases/$ID"
mkdir -p "$D"
BS=$(stat -f -c %S "$MNT")
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --size $((2 * BS))
sync -f "$MNT"
