#!/bin/bash
# Trigger of EXT4-VAL-XATTR-006: a zero-length user. attribute value.
# subject: user.empty = ""; control: user.empty = "x".
set -eu
ID=EXT4-VAL-XATTR-006
D="$MNT/cases/$ID"
mkdir -p "$D"
for o in subject control; do $CONTENT write "$D/$o" --seed "$SEED" --identity "/cases/$ID/$o" --size 100; done
python3 - "$D" <<'PY'
import os, sys
d = sys.argv[1]
os.setxattr(d + "/subject", "user.empty", b"")
os.setxattr(d + "/control", "user.empty", b"x")
PY
sync -f "$MNT"
