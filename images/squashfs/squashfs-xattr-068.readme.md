# squashfs-xattr-068

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-068: Entry with OOL flag seen by listxattr: skip uses vsize (8), the reference is skipped, not followed.
A reader with the mistake takes the reference for the value: 8 bytes of it.
On this image `xattr-ool-ignored` (other data) of `wrongreaders.py` differs from Linux.
