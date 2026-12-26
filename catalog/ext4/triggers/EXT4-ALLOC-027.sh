#!/bin/bash
# Trigger of EXT4-ALLOC-027: the volume carries the case (mke2fs marks the reserved inodes 1 to s_first_ino - 1 in group 0's inode
# bitmap), so this only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-ALLOC-027"
sync -f "$MNT"
