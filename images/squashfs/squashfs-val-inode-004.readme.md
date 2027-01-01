# squashfs-val-inode-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-INODE-004: extended file inode with nlink 0.
A reader with the mistake gives a file one link where 0 is stored.
On this image `nlink-at-least-one` (other data) of `wrongreaders.py` differs from Linux.
