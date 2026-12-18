#!/bin/bash
# Trigger of EXT4-JOURNAL-003: the volume carries the case (mke2fs copies inode 8 into s_jnl_blocks), so this only makes the
# case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-JOURNAL-003"
sync -f "$MNT"
