# squashfs-inode-019

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-INODE-019: basic and extended inodes of the same kind mixed in one image.
A reader with the mistake knows the basic types only: one node of each kind fails.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
