#!/bin/bash
# Trigger of EXT4-FC-049: the volume carries the case (journal made without fast_commit), so this only makes the case's
# folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-FC-049"
sync -f "$MNT"
