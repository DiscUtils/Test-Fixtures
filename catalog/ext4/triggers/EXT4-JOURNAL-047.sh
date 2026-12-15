#!/bin/bash
# Trigger of EXT4-JOURNAL-047: the volume carries the case (mke2fs -b 4096 -J size=4 gives a 1024-block journal), so this only
# makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-JOURNAL-047"
sync -f "$MNT"
