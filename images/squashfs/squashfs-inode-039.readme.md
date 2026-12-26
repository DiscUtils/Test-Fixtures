# squashfs-inode-039

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table, 3 attribute lists.

SQUASHFS-INODE-039: Extended inodes carrying xattr index 0 and the last valid index (xattr_ids - 1).
A reader with the mistake takes the last attribute index for one too many: the node fails.
On this image `xattr-last-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
