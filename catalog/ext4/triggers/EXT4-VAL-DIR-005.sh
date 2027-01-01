#!/bin/bash
# Trigger of EXT4-VAL-DIR-005: directory leaf block ending in the 12-byte checksum tail (metadata_csum volume).
# subject: a small directory with two files (one linear leaf block); control: a regular file (no directory block).
set -eu
ID=EXT4-VAL-DIR-005
D="$MNT/cases/$ID"
mkdir -p "$D/subject"
$CONTENT write "$D/subject/one" --seed "$SEED" --identity "/cases/$ID/subject/one" --size 100
$CONTENT write "$D/subject/two" --seed "$SEED" --identity "/cases/$ID/subject/two" --size 100
$CONTENT write "$D/control" --seed "$SEED" --identity "/cases/$ID/control" --size 100
sync -f "$MNT"
