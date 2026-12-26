# squashfs-xattr-043

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table, 2 attribute lists.

SQUASHFS-XATTR-043: extended directory (LDIR) with xattr index: valid index at the last id (xattr_ids-1).
A reader with the mistake takes the last index for one too many: the folder fails.
On this image `xattr-last-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
