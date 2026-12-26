# squashfs-xattr-023

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 4 inodes, 1 fragment block, 3 attribute lists.

SQUASHFS-XATTR-023: squashfs-tools-ng writer: all values inline (no duplicated values, no OOL).
A reader with the mistake takes the name to be stored whole: loses the prefix.
On this image `xattr-no-prefix` (other data) of `wrongreaders.py` differs from Linux.
