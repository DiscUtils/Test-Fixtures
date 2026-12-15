#!/bin/bash
# Trigger of EXT4-XATTR-019: a 5000-byte user. value on an ea_inode volume goes to an EA inode.
# subject: user.big = 5000 bytes; control: user.big = 100 bytes (block or inode body).
set -eu
ID=EXT4-XATTR-019
D="$MNT/cases/$ID"
mkdir -p "$D"
for o in subject control; do $CONTENT write "$D/$o" --seed "$SEED" --identity "/cases/$ID/$o" --size 100; done
python3 - "$D" <<'PY'
import os, sys
d = sys.argv[1]
os.setxattr(d + "/subject", "user.big", b"E" * 5000)
os.setxattr(d + "/control", "user.big", b"e" * 100)
PY
sync -f "$MNT"
