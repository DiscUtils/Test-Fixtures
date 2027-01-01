#!/bin/bash
# Trigger of EXT4-VAL-XATTR-003: one file whose 100-byte user. value overflows the 88-byte inode body into an external xattr block.
# subject: user.case = 100 bytes; control: the same file with a small attribute (stays in the inode body).
set -eu
ID=EXT4-VAL-XATTR-003
D="$MNT/cases/$ID"
mkdir -p "$D"
for o in subject control; do $CONTENT write "$D/$o" --seed "$SEED" --identity "/cases/$ID/$o" --size 100; done
python3 -c 'import os, sys; os.setxattr(sys.argv[1], "user.case", b"C" * 100)' "$D/subject"
python3 -c 'import os, sys; os.setxattr(sys.argv[1], "user.case", b"corpus")' "$D/control"
sync -f "$MNT"
