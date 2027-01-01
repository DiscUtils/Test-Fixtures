# squashfs-val-inode-011

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 401 inodes, an export table.

SQUASHFS-VAL-INODE-011: an inode starting near the end of one metadata block with its body continuing into the next.
A reader with the mistake reads an inode from one metadata block only: the one over the end fails.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
