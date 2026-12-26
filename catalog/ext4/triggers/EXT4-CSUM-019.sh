#!/bin/bash
# Trigger of EXT4-CSUM-019: the volume carries the case (mke2fs -O metadata_csum,mmp writes the MMP block with its checksum, and
# the driver rewrites it with a checksum at each mount), so this only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-CSUM-019"
sync -f "$MNT"
