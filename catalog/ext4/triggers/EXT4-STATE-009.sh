#!/bin/bash
# EXT4-STATE-009: ERROR_FS set in s_state with no recorded error information (s_error_count 0).
# Default route (field edit, then the driver): the volume carries the case, so this part, in the build VM, only makes the case's
# folder (no subject: the object is the volume). The rest runs after the driver unmounted the image:
#   EXT4-STATE-009.post.sh   on the host: s_errno of the journal superblock set to -EIO (0xFFFFFFFB), its checksum recomputed;
#   then (# after: mount)     the driver mounts the image read-write and unmounts it: ext4_load_journal -> ext4_clear_journal_err
#                             moves the journal errno into ERROR_FS and clears it (linux fs/ext4/super.c:6444-6460), writing no
#                             error count or first/last error fields.
set -eu
mkdir -p "$MNT/cases/EXT4-STATE-009"
sync
