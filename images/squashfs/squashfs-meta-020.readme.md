# squashfs-meta-020

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2501 inodes, 1 fragment block, an export table.

SQUASHFS-META-020: inode table with more distinct metadata blocks than the metadata cache holds (SQUASHFS_CACHED_BLKS 8): eviction path.
A reader with the mistake looks for every inode in the table's first metadata block: other objects.
On this image `inode-block-ignored` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
