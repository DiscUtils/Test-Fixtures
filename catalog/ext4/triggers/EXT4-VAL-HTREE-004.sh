#!/bin/bash
# Trigger of EXT4-VAL-HTREE-004: fresh htree directory, dx_root plus leaf blocks, indirect_levels 0.
# subject: 18 hard links with 255-byte names to one file (4 KiB blocks hold 15 such names: the 16th makes make_indexed_dir
# run and the block is split); control: a directory of two names (one linear block, not indexed).
set -eu
ID=EXT4-VAL-HTREE-004
D="$MNT/cases/$ID"
mkdir -p "$D/subject" "$D/control"
$CONTENT write "$D/source" --seed "$SEED" --identity "/cases/$ID/source" --size 100
python3 - "$D" <<'PY'
import os, sys
d = sys.argv[1]
for i in range(18):
    os.link(d + "/source", "%s/subject/%04d-%s" % (d, i, "n" * 250))
for i in range(2):
    os.link(d + "/source", "%s/control/%04d-%s" % (d, i, "n" * 250))
PY
sync -f "$MNT"
