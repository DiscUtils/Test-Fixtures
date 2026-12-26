#!/bin/bash
# Trigger of EXT4-QUOTA-016: the volume carries the case (mke2fs -O quota,project scans usage before the project inode exists), so this only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-QUOTA-016"
sync -f "$MNT"
