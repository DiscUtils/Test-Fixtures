#!/bin/bash
# EXT4-CSUM-023, host step after the driver: zero i_generation of the control inode (debugfs rewrites its checksum on close).
# Runs on the unmounted image $IMG with the pinned e2fsprogs on PATH; prints what it changed.
set -euo pipefail
debugfs -w -R "set_inode_field /cases/EXT4-CSUM-023/control generation 0" "$IMG"
debugfs -R "stat /cases/EXT4-CSUM-023/control" "$IMG" 2>/dev/null | grep -E 'Inode:|Generation:' || true
