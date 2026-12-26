# squashfs-dev-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-DEV-001: basic block device inode (type 4), small major/minor (8:0).
A reader with the mistake takes the word for major << 20 | minor: 0:2048 for 8:0.
On this image `kernel-dev` (other data) of `wrongreaders.py` differs from Linux.
