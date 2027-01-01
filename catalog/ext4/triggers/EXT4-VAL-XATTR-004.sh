#!/bin/bash
# Trigger of EXT4-VAL-XATTR-004: attributes split between the inode body and the external block.
# subject: user.a (68 bytes, fills the 88-byte ibody) then user.b (goes to the block); control: user.a only (ibody only).
set -eu
ID=EXT4-VAL-XATTR-004
D="$MNT/cases/$ID"
mkdir -p "$D"
for o in subject control; do $CONTENT write "$D/$o" --seed "$SEED" --identity "/cases/$ID/$o" --size 100; done
python3 - "$D/subject" "$D/control" <<'PY'
import os, sys
s, c = sys.argv[1:3]
os.setxattr(s, "user.a", b"A" * 68)
os.setxattr(s, "user.b", b"B" * 8)
os.setxattr(c, "user.a", b"A" * 68)
PY
sync -f "$MNT"
