#!/bin/bash
# EXT4-SB-028, host step after the driver: write s_mount_opts on the unmounted image $IMG with the pinned tune2fs.
set -euo pipefail
tune2fs -f -E mount_opts=data=writeback "$IMG"
dumpe2fs -h "$IMG" 2>/dev/null | grep -i '^Mount options:' || { echo "s_mount_opts not set"; exit 2; }
