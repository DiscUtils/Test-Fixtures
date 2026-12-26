#!/bin/bash
# Trigger of EXT4-ACL-004: a directory carrying both an access ACL (u:1000:r) and a default ACL (u:1000:rx).
# subject: both; control: access ACL only.
set -eu
ID=EXT4-ACL-004
D="$MNT/cases/$ID"
mkdir -p "$D/subject" "$D/control"
python3 - "$D/subject" "$D/control" <<'PY'
import os, struct, sys
def ent(tag, perm, id=0xFFFFFFFF): return struct.pack("<HHI", tag, perm, id)
def acl(uperm): return struct.pack("<I", 2) + ent(1, 7) + ent(2, uperm, 1000) + ent(4, 5) + ent(0x10, 5) + ent(0x20, 5)
s, c = sys.argv[1:3]
os.setxattr(s, "system.posix_acl_access", acl(4))
os.setxattr(s, "system.posix_acl_default", acl(5))
os.setxattr(c, "system.posix_acl_access", acl(4))
PY
sync -f "$MNT"
