# squashfs-val-inode-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-INODE-006: inode number 0xFFFFFFFF (32-bit maximum).
A reader with the mistake holds the inode's number against the count: the object fails.
On this image `number-bound` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
