#!/bin/bash
# Trigger of EXT4-ORPHAN-010: the volume carries the case (mke2fs writes the orphan block tails), so this only makes the case's
# folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-ORPHAN-010"
sync -f "$MNT"
