#!/bin/bash
# Trigger of EXT4-VAL-JOURNAL-006: the volume carries the case (mke2fs writes a version 2 journal superblock), so this only makes
# the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-JOURNAL-010"
sync -f "$MNT"
