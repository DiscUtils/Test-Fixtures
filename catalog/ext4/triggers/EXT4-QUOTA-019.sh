#!/bin/bash
# Trigger of EXT4-QUOTA-019: the volume carries the case (mke2fs writes the quota file headers), so this only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-QUOTA-019"
sync -f "$MNT"
