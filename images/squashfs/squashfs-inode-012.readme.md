# squashfs-inode-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 5 inodes, 2 fragment blocks.

SQUASHFS-INODE-012: inode number larger than superblock inode count (reader ignores the bound).
A reader with the mistake holds the inode's number against the count: the object fails.
On this image `number-bound` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
