#!/bin/bash
# Trigger of EXT4-BG-001: the volume carries the case (mke2fs places the backups by sparse_super), so this only makes the
# case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-BG-001"
sync -f "$MNT"
