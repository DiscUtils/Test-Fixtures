# squashfs-val-xattr-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table, 2 attribute lists.

SQUASHFS-VAL-XATTR-012: xattr table stored compressed (superblock flag UNCOMPRESSED_XATTRS clear, metadata blocks compressed).
A reader with the mistake takes every block of the attributes for stored: other bytes, or an error.
On this image `xattr-always-raw` (other data) of `wrongreaders.py` differs from Linux.
