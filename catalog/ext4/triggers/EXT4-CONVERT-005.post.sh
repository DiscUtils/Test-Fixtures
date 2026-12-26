#!/bin/bash
# EXT4-CONVERT-005, host step after the driver: tune2fs -O ^has_journal on the unmounted image $IMG. Runs last of the convert
# post scripts (case order), after the extent and flex_bg steps.
set -euo pipefail
tune2fs -O ^has_journal "$IMG"
dumpe2fs -h "$IMG" 2>/dev/null | grep -E '^(Filesystem features|Journal inode):' || true
