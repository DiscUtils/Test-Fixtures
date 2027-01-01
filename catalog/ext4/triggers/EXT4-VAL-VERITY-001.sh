#!/bin/bash
# Trigger of EXT4-VAL-VERITY-001: a 40960-byte file (10 blocks) with fs-verity enabled (SHA-256, 4096-byte tree blocks, no salt, no
# signature) through FS_IOC_ENABLE_VERITY: one tree block and the descriptor are appended at the 64 KiB boundary.
# subject: verity file; control: ordinary file of the same size.
set -eu
ID=EXT4-VAL-VERITY-001
D="$MNT/cases/$ID"
mkdir -p "$D"
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --size 40960
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --size 40960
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
