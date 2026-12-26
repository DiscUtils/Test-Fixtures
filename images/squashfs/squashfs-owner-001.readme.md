# squashfs-owner-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-OWNER-001: uid and gid index 0 with a one-entry id table (superblock no_ids = 1, entry 0 = 0).
Counts the ids from 1: the root fails, and the mount with it; no reader is named: every volume has it, so a reader that is wrong here reads none.
