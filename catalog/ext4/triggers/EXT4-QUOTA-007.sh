#!/bin/bash
# Trigger of EXT4-QUOTA-007: the volume carries the case (mke2fs -O quota,extent), so this only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-QUOTA-007"
sync -f "$MNT"
