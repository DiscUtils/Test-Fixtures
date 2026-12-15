#!/bin/bash
# Trigger of EXT4-ORPHAN-021: the volume carries the case (a fresh volume has no orphans), so this only makes the case's
# folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-ORPHAN-021"
sync -f "$MNT"
