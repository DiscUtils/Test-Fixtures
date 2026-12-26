#!/bin/bash
# Trigger of EXT4-MMP-001: the volume carries the case (mkfs.ext4 -O mmp writes a clean MMP block), so this only makes the case's
# folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-MMP-001"
sync -f "$MNT"
