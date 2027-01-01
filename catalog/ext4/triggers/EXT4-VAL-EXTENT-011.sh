#!/bin/bash
# Trigger of EXT4-VAL-EXTENT-011: fallocate --keep-size 1 MiB on an empty file: one unwritten extent entirely past i_size 0.
# subject: that file; control: a file of 64 KiB written normally (extent inside i_size).
set -eu
ID=EXT4-VAL-EXTENT-011
D="$MNT/cases/$ID"
mkdir -p "$D"
python3 - "$D/subject" <<'PY'
import os, sys, ctypes
libc = ctypes.CDLL(None, use_errno=True)
fd = os.open(sys.argv[1], os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o644)
# mode 1 = FALLOC_FL_KEEP_SIZE
if libc.fallocate(fd, 1, ctypes.c_long(0), ctypes.c_long(1 << 20)) != 0:
    raise OSError(ctypes.get_errno(), "fallocate")
os.fsync(fd)
os.close(fd)
PY
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --size 65536
sync -f "$MNT"
