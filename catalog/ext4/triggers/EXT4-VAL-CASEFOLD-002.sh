#!/bin/bash
# Trigger of EXT4-VAL-CASEFOLD-002: an htree directory with the casefold flag (flagged while empty, then filled with 400 mixed-case
# 7-byte names, more than the 253 that fit one 4096-byte block with a checksum tail, so the driver builds the index).
# subject/: casefold flag + index; control/: the same 400 names without the flag (index, no casefold).
set -eu
ID=EXT4-VAL-CASEFOLD-002
D="$MNT/cases/$ID"
mkdir -p "$D/subject" "$D/control"
python3 - "$D" <<'EOF'
import fcntl, os, struct, sys
GETFLAGS, SETFLAGS, CASEFOLD = 0x80086601, 0x40086602, 0x40000000
base = sys.argv[1]
fd = os.open(base + "/subject", os.O_RDONLY | os.O_DIRECTORY)
cur = struct.unpack("I", fcntl.ioctl(fd, GETFLAGS, b"\0" * 4))[0]
fcntl.ioctl(fd, SETFLAGS, struct.pack("I", cur | CASEFOLD))
os.close(fd)
for d in ("subject", "control"):
    for i in range(400):
        name = ("Name%03d" if i % 2 == 0 else "nAme%03d") % i
        open("%s/%s/%s" % (base, d, name), "wb").close()
EOF
sync -f "$MNT"
