#!/bin/bash
# Trigger of EXT4-CASEFOLD-004: a directory given the casefold flag (chattr +F) while empty, then filled.
# subject/: flagged while empty, holds Alpha and beta; control/: the same entries, no flag.
set -eu
ID=EXT4-CASEFOLD-004
D="$MNT/cases/$ID"
mkdir -p "$D/subject" "$D/control"
python3 - "$D/subject" <<'EOF'
import fcntl, os, struct, sys
GETFLAGS, SETFLAGS, CASEFOLD = 0x80086601, 0x40086602, 0x40000000
fd = os.open(sys.argv[1], os.O_RDONLY | os.O_DIRECTORY)
cur = struct.unpack("I", fcntl.ioctl(fd, GETFLAGS, b"\0" * 4))[0]
fcntl.ioctl(fd, SETFLAGS, struct.pack("I", cur | CASEFOLD))
EOF
for d in subject control; do
  for n in Alpha beta; do
    $CONTENT write "$D/$d/$n" --seed "$SEED" --identity "/cases/$ID/$d/$n" --size 100
  done
done
sync -f "$MNT"
