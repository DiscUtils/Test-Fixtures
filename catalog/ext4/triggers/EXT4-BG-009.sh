#!/bin/bash
# Trigger of EXT4-BG-009: the volume carries the case (mke2fs -O ^flex_bg), so this only makes the
# case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-BG-009"
sync -f "$MNT"
