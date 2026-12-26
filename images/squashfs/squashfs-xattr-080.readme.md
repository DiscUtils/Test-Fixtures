# squashfs-xattr-080

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-080: Set with 100 or more pairs on one inode, set larger than one metadata block.
A reader with the mistake reads an entry from one metadata block only: the list fails.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
