#!/bin/bash
# Trigger of EXT4-VAL-HTREE-006: two-level htree: root with indirect_levels 1 and dx_node index blocks.
# subject: hard links with 255-byte names to one file (no new inodes) added until the directory has more leaf blocks than the
# dx_root holds (limit 507 at 4 KiB with metadata_csum), so ext4_dx_add_entry adds a level; control: a one-level htree of 18 names.
set -eu
ID=EXT4-VAL-HTREE-006
D="$MNT/cases/$ID"
mkdir -p "$D/subject" "$D/control"
$CONTENT write "$D/source" --seed "$SEED" --identity "/cases/$ID/source" --size 100
python3 - "$D" <<'PY'
import os, sys
d = sys.argv[1]
for i in range(18):
    os.link(d + "/source", "%s/control/%05d-%s" % (d, i, "n" * 249))
i = 0
bs = os.statvfs(d).f_bsize
while os.stat(d + "/subject").st_size < 530 * bs:
    os.link(d + "/source", "%s/subject/%05d-%s" % (d, i, "n" * 249))
    i += 1
print("subject: %d names, %d blocks" % (i, os.stat(d + "/subject").st_size // bs))
PY
sync -f "$MNT"
