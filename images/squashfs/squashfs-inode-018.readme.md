# squashfs-inode-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 8 inodes, 1 fragment block, an export table, 2 attribute lists.

SQUASHFS-INODE-018: every extended type used in one image (types 8 to 14, via xattrs or hard links).
A reader with the mistake knows the basic types only: every node fails.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
