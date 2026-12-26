# squashfs-inode-020

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 151 inodes, an export table.

SQUASHFS-INODE-020: inode table spanning more than one metadata block (inode record crosses an 8192-byte block boundary).
A reader with the mistake reads an inode from one metadata block only: the one over the end fails.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
