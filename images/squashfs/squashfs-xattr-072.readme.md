# squashfs-xattr-072

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 2 inodes, 1 fragment block, 1 attribute list.

SQUASHFS-XATTR-072: Value of several KiB inline (larger than a metadata block: spans several blocks).
A reader with the mistake reads a value from one metadata block only: it fails.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
