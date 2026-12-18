#!/bin/bash
# Trigger of EXT4-JOURNAL-002: the volume carries the case (mke2fs -O has_journal,extent maps inode 8 by extents), so this only
# makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-JOURNAL-002"
sync -f "$MNT"
