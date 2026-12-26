# squashfs-xattr-046

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 3 inodes, 1 fragment block, 2 attribute lists.

SQUASHFS-XATTR-046: extended regular file (LREG) with xattr index: valid index at the last id (xattr_ids-1).
A reader with the mistake takes the last index for one too many: the file fails.
On this image `xattr-last-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
