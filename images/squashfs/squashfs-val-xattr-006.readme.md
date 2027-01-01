# squashfs-val-xattr-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-VAL-XATTR-006: uncompressed xattr list over XATTR_TARGET_MAX forces more values OOL with halved thresholds (64, 32, 16 byte values out of line) (squashfs-tools).
A reader with the mistake takes the reference for the value: 8 bytes of it.
On this image `xattr-ool-ignored` (other data) of `wrongreaders.py` differs from Linux.
