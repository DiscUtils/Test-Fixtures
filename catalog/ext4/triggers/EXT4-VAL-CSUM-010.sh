#!/bin/bash
# Trigger of EXT4-VAL-CSUM-010: a directory with enough 4-character names that the driver converts it to an htree (dx_root with a tail).
# subject: 150 empty files (names n000..n149); control: a directory with 10 names, one linear block.
set -eu
ID=EXT4-VAL-CSUM-010
D="$MNT/cases/$ID"
mkdir -p "$D/subject" "$D/control"
python3 - "$D" <<'EOF'
import os, sys
d = sys.argv[1]
for sub, n in (("subject", 150), ("control", 10)):
    for i in range(n):
        os.close(os.open(f"{d}/{sub}/n{i:03d}", os.O_CREAT | os.O_WRONLY, 0o644))
EOF
sync -f "$MNT"
