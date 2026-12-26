#!/bin/bash
# Trigger of EXT4-SPECIAL-001: the volume carries the case (mke2fs create_bad_block_inode, no -l, no -c), so this only
# makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-SPECIAL-001"
sync -f "$MNT"
