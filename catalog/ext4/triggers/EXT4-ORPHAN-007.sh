#!/bin/bash
# Trigger of EXT4-ORPHAN-007: the volume carries the case (mke2fs makes the orphan file inode), so this only makes the case's
# folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-ORPHAN-007"
sync -f "$MNT"
