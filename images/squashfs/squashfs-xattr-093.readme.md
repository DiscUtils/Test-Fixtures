# squashfs-xattr-093

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table, 2 attribute lists.

SQUASHFS-XATTR-093: 8-byte value shared by two inodes, the second use out of line: the smallest value squashfs-tools stores by reference.
A reader with the mistake takes the reference for the value: 8 other bytes.
On this image `xattr-ool-ignored` (other data) of `wrongreaders.py` differs from Linux.
