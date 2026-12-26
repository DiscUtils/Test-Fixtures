# squashfs-xattr-048

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 3 inodes, 1 fragment block, 2 attribute lists.

SQUASHFS-XATTR-048: extended symlink (LSYMLINK) with xattr index, 4 bytes after target path: valid index at the last id (xattr_ids-1).
A reader with the mistake takes the last index for one too many: the link fails.
On this image `xattr-last-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
