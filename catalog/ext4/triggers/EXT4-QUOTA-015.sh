#!/bin/bash
# Trigger of EXT4-QUOTA-015: the volume carries the case (mke2fs -O quota writes the usage records), so this only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-QUOTA-015"
sync -f "$MNT"
