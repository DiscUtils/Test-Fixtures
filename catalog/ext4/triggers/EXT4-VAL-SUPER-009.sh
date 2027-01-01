#!/bin/bash
# Trigger of EXT4-VAL-SUPER-009: the volume carries the case (mkfs.ext4 -L 0123456789abcdef fills the 16-byte s_volume_name with no NUL),
# so this only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-SB-011"
sync -f "$MNT"
