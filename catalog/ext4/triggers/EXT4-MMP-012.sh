#!/bin/bash
# Trigger of EXT4-MMP-012: the volume carries the case (mkfs.ext4 -O mmp -b 2048: the MMP block is larger than the 1024-byte
# structure), so this only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-MMP-012"
sync -f "$MNT"
