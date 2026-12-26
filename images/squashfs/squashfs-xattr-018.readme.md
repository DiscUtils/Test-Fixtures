# squashfs-xattr-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-018: large xattr value: tens of KiB, value spans several metadata blocks (8192 bytes each).
A reader with the mistake reads a value from one metadata block only: it fails.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
