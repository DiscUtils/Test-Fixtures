#!/bin/bash
# Trigger of EXT4-VAL-ACL-002: a directory with a default ACL of the three base entries only (u::rwx,g::r-x,o::r-x).
# subject: such a directory; control: a directory without a default ACL.
set -eu
ID=EXT4-VAL-ACL-002
D="$MNT/cases/$ID"
mkdir -p "$D/subject" "$D/control"
python3 - "$D/subject" <<'PY'
import os, struct, sys
def ent(tag, perm, id=0xFFFFFFFF): return struct.pack("<HHI", tag, perm, id)
v = struct.pack("<I", 2) + ent(1, 7) + ent(4, 5) + ent(0x20, 5)
os.setxattr(sys.argv[1], "system.posix_acl_default", v)
PY
sync -f "$MNT"
