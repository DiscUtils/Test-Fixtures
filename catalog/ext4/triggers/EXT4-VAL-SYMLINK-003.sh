#!/bin/bash
# Trigger of EXT4-VAL-SYMLINK-003: the smallest slow symlink (60-byte target, one data block).
# subject: symlink with a 60-byte target; control: symlink with a 59-byte target (fast).
set -eu
ID=EXT4-VAL-SYMLINK-003
D="$MNT/cases/$ID"
mkdir -p "$D"
ln -s "$(python3 -c 'print("s"*60)')" "$D/subject"
ln -s "$(python3 -c 'print("s"*59)')" "$D/control"
sync -f "$MNT"
