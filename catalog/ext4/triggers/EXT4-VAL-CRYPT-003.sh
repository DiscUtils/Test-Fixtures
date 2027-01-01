#!/bin/bash
# Trigger of EXT4-VAL-CRYPT-003: encrypted regular file of 5000 bytes (two 4096-byte blocks, both ciphertext).
# subject: a directory with a v2 encryption policy (key added by FS_IOC_ADD_ENCRYPTION_KEY, 64 raw bytes derived from $SEED),
# holding one 5000-byte file f; control: a plain directory holding the same file. The key is not on the image.
set -eu
ID=EXT4-VAL-CRYPT-003
D="$MNT/cases/$ID"
mkdir -p "$D/subject" "$D/control"
python3 - "$D/subject" "$SEED" <<'PY'
import fcntl, hashlib, os, struct, sys
d, seed = sys.argv[1], sys.argv[2]
fd = os.open(d, os.O_RDONLY)
raw = hashlib.sha512(("crypt-key:" + seed).encode()).digest()
arg = bytearray(struct.pack("<II32sII8I", 2, 0, b"", 64, 0, *([0] * 8)) + raw)
fcntl.ioctl(fd, 0xC0506617, arg, True)
pol = struct.pack("<BBBBB3s16s", 2, 1, 4, 0, 0, b"\0\0\0", bytes(arg[8:24]))
fcntl.ioctl(fd, 0x800C6613, pol)
os.close(fd)
PY
for o in subject control; do $CONTENT write "$D/$o/f" --seed "$SEED" --identity "/cases/$ID/$o/f" --size 5000; done
sync -f "$MNT"
