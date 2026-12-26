# squashfs-id-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-ID-013: Ids in first-use order; a number used as uid of one inode and gid of another shares one entry.
A reader with the mistake takes the index for the id: small numbers for all owners.
On this image `ids-direct` (other data) of `wrongreaders.py` differs from Linux.
