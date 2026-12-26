#!/bin/bash
# Trigger of EXT4-QUOTA-004: the volume carries the case (mke2fs -O quota,project), so this only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-QUOTA-004"
sync -f "$MNT"
