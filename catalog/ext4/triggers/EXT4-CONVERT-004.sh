#!/bin/bash
# Trigger of EXT4-CONVERT-004: volume case (flex_bg set with s_log_groups_per_flex 0). The trigger only makes the case folder and
# a few block-mapped files; EXT4-CONVERT-004.post.sh runs tune2fs -O flex_bg on the unmounted image (sets the bit only).
set -eu
ID=EXT4-CONVERT-004
D="$MNT/cases/$ID"
mkdir -p "$D"
BS=$(stat -f -c %S "$MNT")
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --size $((3 * BS))
sync -f "$MNT"
