# squashfs-sb-047-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table.

SQUASHFS-SB-047: Superblock no_ids 1, and a few ids, with the id table of that many entries.
Counts the ids from 1: wrong owners, or the mount fails; no reader is named: every volume has it, so a reader that is wrong here reads none.
