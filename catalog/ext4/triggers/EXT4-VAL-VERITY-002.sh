#!/bin/bash
# Trigger of EXT4-VAL-VERITY-002: a 100-byte file with fs-verity enabled (SHA-256, 4096-byte tree blocks): zero-level tree, so the
# descriptor sits alone at the 64 KiB boundary.
# subject: verity file; control: ordinary file of the same size.
set -eu
ID=EXT4-VAL-VERITY-002
D="$MNT/cases/$ID"
mkdir -p "$D"
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --size 100
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --size 100
sync -f "$MNT"
python3 - "$D/subject" 1 0 <<'PY'
import fcntl, struct, sys, os, ctypes
path, alg, salt_size = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
salt = bytes((i * 7 + 3) & 0xff for i in range(salt_size))
sb = ctypes.create_string_buffer(salt, max(1, len(salt)))
arg = struct.pack("<IIIIQIIQ", 1, alg, 4096, salt_size, ctypes.addressof(sb) if salt_size else 0, 0, 0, 0) + bytes(11 * 8)
fd = os.open(path, os.O_RDONLY)
fcntl.ioctl(fd, 0x40806685, arg)
os.close(fd)
PY
sync -f "$MNT"
