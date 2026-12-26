# squashfs-xattr-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 6 inodes, 1 fragment block, 5 attribute lists.

SQUASHFS-XATTR-016: out-of-line reference whose block part is nonzero (the shared value sits in the second xattr metadata block; reference = block_offset<<16 | offset).
A reader with the mistake looks for every value out of line in the first metadata block: other bytes.
On this image `xattr-value-block-ignored` (other data) of `wrongreaders.py` differs from Linux.
