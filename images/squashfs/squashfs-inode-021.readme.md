# squashfs-inode-021

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 131 inodes, an export table.

SQUASHFS-INODE-021: inode whose header begins in the last bytes of a metadata block (header split across blocks).
A reader with the mistake reads an inode from one metadata block only: the one over the end fails.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
