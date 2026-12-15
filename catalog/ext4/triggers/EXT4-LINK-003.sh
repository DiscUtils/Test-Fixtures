#!/bin/bash
# Trigger of EXT4-LINK-003: directory link count 2 plus the number of subdirectories.
# subject: a directory with 5 subdirectories (links 7); control: a directory with two files and no subdirectory (links 2).
set -eu
ID=EXT4-LINK-003
D="$MNT/cases/$ID"
mkdir -p "$D/subject" "$D/control"
for i in 1 2 3 4 5; do mkdir "$D/subject/sub$i"; done
for i in 1 2; do
  $CONTENT write "$D/control/file$i" --seed "$SEED" --identity "/cases/$ID/control/file$i" --size 100
done
sync -f "$MNT"
