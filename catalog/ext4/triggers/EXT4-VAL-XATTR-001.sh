#!/bin/bash
# Trigger of EXT4-VAL-XATTR-001: one small user. attribute on a file of a 256-byte-inode volume, held in the inode body.
# subject: user.case = "corpus"; control: the same file without attributes.
set -eu
ID=EXT4-VAL-XATTR-001
D="$MNT/cases/$ID"
mkdir -p "$D"
for o in subject control; do $CONTENT write "$D/$o" --seed "$SEED" --identity "/cases/$ID/$o" --size 100; done
python3 -c 'import os, sys; os.setxattr(sys.argv[1], "user.case", b"corpus")' "$D/subject"
sync -f "$MNT"
