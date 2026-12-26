# squashfs-inv-inode-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-INODE-001 (Every inode's inode_number is non-zero): set inode:/f inode_number=0.
A reader with the mistake gives f the inode number 0, which stands for no file.
On this image `number-any` (other data) of `wrongreaders.py` differs from Linux.
