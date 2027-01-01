#!/bin/bash
# Trigger of EXT4-VAL-INODE-024: owner uid 65536 and gid 65536, the smallest ids that need the high 16 bits.
# subject: file chowned to 65536:65536; control: file chowned to 1000:1000.
set -eu
ID=EXT4-VAL-INODE-024
D="$MNT/cases/$ID"
mkdir -p "$D"
for o in subject control; do $CONTENT write "$D/$o" --seed "$SEED" --identity "/cases/$ID/$o" --size 100; done
chown 65536:65536 "$D/subject"
chown 1000:1000 "$D/control"
sync -f "$MNT"
