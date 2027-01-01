#!/bin/bash
# Trigger of EXT4-VAL-INODE-020: i_mode with the setuid, setgid and sticky bits.
# subject: file with mode 7755; control: file with mode 0644.
set -eu
ID=EXT4-VAL-INODE-020
D="$MNT/cases/$ID"
mkdir -p "$D"
for o in subject control; do $CONTENT write "$D/$o" --seed "$SEED" --identity "/cases/$ID/$o" --size 100; done
chmod 7755 "$D/subject"
chmod 0644 "$D/control"
sync -f "$MNT"
