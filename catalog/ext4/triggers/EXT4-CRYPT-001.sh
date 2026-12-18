#!/bin/bash
# Trigger of EXT4-CRYPT-001: the volume carries the case (mke2fs -O encrypt sets the feature and s_encrypt_algos 1, 4),
# so this only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-CRYPT-001"
sync -f "$MNT"
