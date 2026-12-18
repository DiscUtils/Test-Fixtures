#!/bin/bash
# Trigger of EXT4-GEOM-010: the volume carries the case (mke2fs -I 256 -O ^extra_isize leaves both extra_isize
# fields at 32), so this only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-GEOM-010"
sync -f "$MNT"
