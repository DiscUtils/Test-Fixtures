# squashfs-inode-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-INODE-008: directory inode nlink at 32-bit maximum 0xFFFFFFFF.
A reader with the mistake takes the link count for a signed number: the folder fails.
On this image `nlink-signed` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
