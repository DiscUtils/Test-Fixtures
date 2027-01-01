#!/bin/bash
# EXT4-VAL-EXTENT-001, host step after the driver: tune2fs -O extent on the unmounted image $IMG. It only sets the feature bit; no inode
# is touched, so the block-mapped files written by the trigger stay block-mapped (first variant value).
set -euo pipefail
tune2fs -O extent "$IMG"
dumpe2fs -h "$IMG" 2>/dev/null | grep '^Filesystem features:'
