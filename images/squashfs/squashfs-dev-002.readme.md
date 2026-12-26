# squashfs-dev-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-DEV-002: basic char device inode (type 5), 1:3.
A reader with the mistake takes the word for major << 20 | minor: 0:259 for 1:3.
On this image `kernel-dev` (other data) of `wrongreaders.py` differs from Linux.
