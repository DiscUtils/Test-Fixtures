#!/bin/bash
# Trigger of EXT4-ORPHAN-023: the volume carries the case (mke2fs writes an empty orphan file), so this only makes the case's
# folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-ORPHAN-023"
sync -f "$MNT"
