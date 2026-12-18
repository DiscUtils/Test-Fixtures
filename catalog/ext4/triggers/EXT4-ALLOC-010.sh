#!/bin/bash
# Trigger of EXT4-ALLOC-010: the volume carries the case (mke2fs sets the inode bitmap bits from s_inodes_per_group to the end of
# the bitmap block), so this only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-ALLOC-010"
sync -f "$MNT"
