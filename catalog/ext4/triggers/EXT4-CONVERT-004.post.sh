#!/bin/bash
# EXT4-CONVERT-004, host step after the driver: tune2fs -O flex_bg on the unmounted image $IMG (sets the bit; s_log_groups_per_flex
# stays 0, nothing is relocated).
set -euo pipefail
tune2fs -O flex_bg "$IMG"
dumpe2fs -h "$IMG" 2>/dev/null | grep -E '^(Filesystem features|Flex block group size):' || true
