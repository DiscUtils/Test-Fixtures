# squashfs-inode-035

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-INODE-035: nlink 0xffffffff (the 32-bit maximum) on a non-regular inode (reader-only).
A reader with the mistake takes the link count for a signed number: the node fails.
On this image `nlink-signed` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
