# squashfs-val-inode-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 2 fragment blocks, an export table.

SQUASHFS-VAL-INODE-010: root inode number is not the highest number (image appended to by mksquashfs).
A reader with the mistake takes the inode of the highest number for the root: another folder.
On this image `root-is-last` (other data) of `wrongreaders.py` differs from Linux.
