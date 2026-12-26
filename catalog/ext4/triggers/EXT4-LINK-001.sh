#!/bin/bash
# Trigger of EXT4-LINK-001: hard-linked file, three entries in two directories, i_links_count 3.
# subject: a file with two more names in a subdirectory; control: a file with a single name.
set -eu
ID=EXT4-LINK-001
D="$MNT/cases/$ID"
mkdir -p "$D/other"
$CONTENT write "$D/subject" --seed "$SEED" --identity "/cases/$ID/subject" --size 3000
ln "$D/subject" "$D/other/second"
ln "$D/subject" "$D/other/third"
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --size 3000
sync -f "$MNT"
