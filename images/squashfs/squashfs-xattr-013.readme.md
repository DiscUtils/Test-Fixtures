# squashfs-xattr-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-013: xattr value of exactly 128 bytes: inline, the largest the squashfs-tools writer keeps inline (XATTR_INLINE_MAX).
A reader with the mistake takes the name to be stored whole: loses the prefix.
On this image `xattr-no-prefix` (other data) of `wrongreaders.py` differs from Linux.
