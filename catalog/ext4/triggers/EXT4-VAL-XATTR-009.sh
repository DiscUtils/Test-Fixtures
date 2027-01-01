#!/bin/bash
# Trigger of EXT4-VAL-XATTR-009: two files with identical 100-byte user. attributes share one xattr block (h_refcount 2).
# subject and peer: same attributes in the same order; control: different values (own block, refcount 1).
set -eu
ID=EXT4-VAL-XATTR-009
D="$MNT/cases/$ID"
mkdir -p "$D"
for o in subject peer control; do $CONTENT write "$D/$o" --seed "$SEED" --identity "/cases/$ID/$o" --size 100; done
python3 - "$D" <<'PY'
import os, sys
d = sys.argv[1]
for o in ("subject", "peer"):
    os.setxattr(d + "/" + o, "user.one", b"S" * 100)
    os.setxattr(d + "/" + o, "user.two", b"T" * 100)
os.setxattr(d + "/control", "user.one", b"U" * 100)
os.setxattr(d + "/control", "user.two", b"V" * 100)
PY
sync -f "$MNT"
