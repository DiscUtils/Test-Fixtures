#!/bin/bash
# Trigger of EXT4-VAL-SYMLINK-001: a fast symlink (10-byte target, held in i_block).
# subject: symlink with a 10-byte target; control: symlink with a 60-byte target (slow, one data block).
set -eu
ID=EXT4-VAL-SYMLINK-001
D="$MNT/cases/$ID"
mkdir -p "$D"
ln -s 0123456789 "$D/subject"
ln -s "$(python3 -c 'print("t"*60)')" "$D/control"
sync -f "$MNT"
