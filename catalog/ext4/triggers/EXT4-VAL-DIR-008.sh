#!/bin/bash
# Trigger of EXT4-VAL-DIR-008: deleted first entry of a directory block: inode 0, everything after rec_len zeroed (kernel v5.13+).
# Both directories are htree directories (dir_index volume) of 18 hard links with 255-byte names to one file, so each has leaf
# blocks. subject: the name at offset 0 of leaf block 1 is unlinked (found with the filesystem frozen, so the journal is
# checkpointed and the device shows the directory block); control: the same directory, nothing unlinked.
set -eu
ID=EXT4-VAL-DIR-008
D="$MNT/cases/$ID"
mkdir -p "$D/subject" "$D/control"
$CONTENT write "$D/source" --seed "$SEED" --identity "/cases/$ID/source" --size 100
python3 - "$D" <<'PY'
import os, sys
d = sys.argv[1]
for sub in ("subject", "control"):
    for i in range(18):
        os.link(d + "/source", "%s/%s/%04d-%s" % (d, sub, i, "n" * 250))
PY
sync -f "$MNT"
DEV=$(findmnt -no SOURCE "$MNT")
BS=$(stat -f -c %S "$MNT")
fsfreeze -f "$MNT"
NAME=$(python3 - "$DEV" "$BS" "/cases/$ID/subject" <<'PY'
import struct, subprocess, sys
dev, bs, path = sys.argv[1], int(sys.argv[2]), sys.argv[3]
phys = int(subprocess.run(["debugfs", "-R", "bmap %s 1" % path, dev], capture_output=True, text=True).stdout.strip())
with open(dev, "rb") as f:
    f.seek(phys * bs)
    blk = f.read(bs)
ino, rec, nl, ft = struct.unpack_from("<IHBB", blk, 0)
assert ino != 0 and nl > 0, (ino, rec, nl)
print(blk[8:8 + nl].decode("latin1"))
PY
) || { fsfreeze -u "$MNT"; exit 1; }
fsfreeze -u "$MNT"
echo "unlinking the first entry of leaf block 1: $NAME"
rm "$D/subject/$NAME"
sync -f "$MNT"
