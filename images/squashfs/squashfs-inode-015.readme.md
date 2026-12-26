# squashfs-inode-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-INODE-015: inode number in the directory entry differs from the number in the inode (kernel uses the inode's).
A reader with the mistake takes the inode's number from its entry.
On this image `number-from-entry` (other data) of `wrongreaders.py` differs from Linux.
