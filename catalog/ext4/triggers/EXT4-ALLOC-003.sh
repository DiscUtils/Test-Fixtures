#!/bin/bash
# Trigger of EXT4-ALLOC-003: the volume carries the case (mke2fs sets the padding bits of the last, short group's block bitmap),
# so this only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-ALLOC-003"
sync -f "$MNT"
