# squashfs-inode-007-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-INODE-007: Basic directory inode (type 1) with nlink 1, and with nlink 0 [1].
A reader with the mistake gives every folder two links, whatever is stored.
On this image `nlink-fixed` (other data) of `wrongreaders.py` differs from Linux.
