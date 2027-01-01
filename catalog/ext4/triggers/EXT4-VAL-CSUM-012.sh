#!/bin/bash
# Trigger of EXT4-VAL-CSUM-012: a 200-byte user. attribute that does not fit the inode body, so the driver allocates an xattr block.
# subject: user.big = 200 bytes; control: the same file with no attribute.
set -eu
ID=EXT4-VAL-CSUM-012
D="$MNT/cases/$ID"
mkdir -p "$D"
for o in subject control; do $CONTENT write "$D/$o" --seed "$SEED" --identity "/cases/$ID/$o" --size 100; done
python3 -c 'import os, sys; os.setxattr(sys.argv[1], "user.big", b"x" * 200)' "$D/subject"
sync -f "$MNT"
