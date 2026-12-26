#!/bin/bash
# Trigger of EXT4-ORPHAN-033: the volume carries the case (mke2fs writes every block of the orphan file), so this only makes
# the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-ORPHAN-033"
sync -f "$MNT"
