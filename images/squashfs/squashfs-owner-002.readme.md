# squashfs-owner-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-OWNER-002: uid index and gid index point to the same id table entry (owner 1000:1000, one entry).
A reader with the mistake takes the index for the id: owner 0 for 1000.
On this image `ids-direct` (other data) of `wrongreaders.py` differs from Linux.
