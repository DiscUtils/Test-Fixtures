# squashfs-sb-022

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 601 inodes, 1 fragment block, an export table.

SQUASHFS-SB-022: inode count typical (hundreds of inodes): the inode table spans several metadata blocks.
A reader with the mistake looks for every inode in the table's first metadata block: other objects.
On this image `inode-block-ignored` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
