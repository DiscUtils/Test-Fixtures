# squashfs-inode-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-INODE-013: two inodes sharing one inode number (not hard-linked).
A reader with the mistake keeps an inode by the number that it says itself: /b is a second name of /a and gives its data, where the driver goes by the number in the entry.
On this image `one-number-one-inode` (other data) of `wrongreaders.py` differs from Linux.
