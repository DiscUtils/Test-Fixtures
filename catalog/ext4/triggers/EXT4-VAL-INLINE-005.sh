#!/bin/bash
# Trigger of EXT4-VAL-INLINE-005: an inline directory holding three empty files (entries in the 56-byte region of i_block).
# subject: directory with a, b, c; control: directory with 60 long-named files (outgrows the inline area, becomes a block directory).
set -eu
ID=EXT4-VAL-INLINE-005
D="$MNT/cases/$ID"
mkdir -p "$D"
mkdir "$D/subject"
touch "$D/subject/a" "$D/subject/b" "$D/subject/c"
mkdir "$D/control"
i=0
while [ $i -lt 60 ]; do touch "$D/control/control-entry-with-a-long-name-$i"; i=$((i + 1)); done
sync -f "$MNT"
