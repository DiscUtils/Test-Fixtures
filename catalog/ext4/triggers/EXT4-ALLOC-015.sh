#!/bin/bash
# Trigger of EXT4-ALLOC-015: directories counted in their group's bg_used_dirs_count.
# subject: a directory holding two subdirectories; control: a regular file (not a directory, not counted).
set -eu
ID=EXT4-ALLOC-015
D="$MNT/cases/$ID"
mkdir -p "$D/subject/a" "$D/subject/b"
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --size 100
sync -f "$MNT"
