# squashfs-inode-022

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 129 inodes, an export table.

SQUASHFS-INODE-022: inode reference with offset 0 (block start) vs non-zero offset inside the block.
A reader with the mistake looks for every inode in the table's first metadata block: other objects.
On this image `inode-block-ignored` (refuses what Linux reads) and `inode-offset-12` (other data) of `wrongreaders.py` differs from Linux.
