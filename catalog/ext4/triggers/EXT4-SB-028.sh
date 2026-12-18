#!/bin/bash
# Trigger of EXT4-SB-028: the volume carries the case; the host step catalog/ext4/triggers/EXT4-SB-028.post.sh runs
# tune2fs -E mount_opts=data=writeback on the unmounted image. This only makes the case's folder; no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-SB-028"
sync -f "$MNT"
