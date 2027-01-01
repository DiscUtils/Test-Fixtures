#!/bin/bash
# Trigger of EXT4-VAL-GROUP-005: the volume carries the case (mke2fs -O meta_bg,^resize_inode), so this only makes the
# case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-BG-005"
sync -f "$MNT"
