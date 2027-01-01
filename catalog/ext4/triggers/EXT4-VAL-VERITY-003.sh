#!/bin/bash
# Trigger of EXT4-VAL-VERITY-003: an empty file with fs-verity enabled (SHA-256, 4096-byte tree blocks): the descriptor goes to block 0.
# subject: empty verity file; control: empty ordinary file.
set -eu
ID=EXT4-VAL-VERITY-003
D="$MNT/cases/$ID"
mkdir -p "$D"
: > "$D/subject"
: > "$D/control"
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
