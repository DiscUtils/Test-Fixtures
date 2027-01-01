#!/bin/bash
# Trigger of EXT4-VAL-CRYPT-004: encrypted directory, one linear block, names stored as ciphertext.
# subject: a directory with a v2 encryption policy (key from $SEED added by FS_IOC_ADD_ENCRYPTION_KEY) holding five short-named
# empty files; control: a plain directory with the same files. The key is not on the image.
set -eu
ID=EXT4-VAL-CRYPT-004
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
for o in subject control; do for n in a bb ccc dddd eeeee; do : > "$D/$o/$n"; done; done
sync -f "$MNT"
