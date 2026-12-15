#!/bin/bash
# Trigger of EXT4-CSUM-023: two files with identical content (the driver gives each its own i_generation). The host step
# EXT4-CSUM-023.post.sh sets the control's i_generation to 0 and lets debugfs re-checksum it.
# subject: a file with a non-zero i_generation; control: the same content, i_generation 0.
set -eu
ID=EXT4-CSUM-023
D="$MNT/cases/$ID"
mkdir -p "$D"
for o in subject control; do $CONTENT write "$D/$o" --seed "$SEED" --identity "/cases/$ID/same" --size 100; done
sync -f "$MNT"
