#!/bin/bash
# Trigger of EXT4-ALLOC-028: the volume carries the case (mkfs.ext4 -E lazy_itable_init=0 zeroes every inode table and sets
# INODE_ZEROED in every group), so this only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-ALLOC-028"
sync -f "$MNT"
