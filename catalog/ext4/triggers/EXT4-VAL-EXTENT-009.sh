#!/bin/bash
# Trigger of EXT4-VAL-EXTENT-009: truncate an empty file to 1 MiB, then fallocate (mode 0) 64 KiB at offset 0: one unwritten extent
# inside i_size (ee_len above 0x8000).
# subject: that file; control: a file of 64 KiB written normally (written extent).
set -eu
ID=EXT4-VAL-EXTENT-009
D="$MNT/cases/$ID"
mkdir -p "$D"
python3 - "$D/subject" <<'PY'
import os, sys, ctypes
libc = ctypes.CDLL(None, use_errno=True)
fd = os.open(sys.argv[1], os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o644)
os.ftruncate(fd, 1 << 20)
if libc.fallocate(fd, 0, ctypes.c_long(0), ctypes.c_long(65536)) != 0:
    raise OSError(ctypes.get_errno(), "fallocate")
os.fsync(fd)
os.close(fd)
PY
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --size 65536
sync -f "$MNT"
