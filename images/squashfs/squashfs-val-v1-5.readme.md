# squashfs-val-v1-5

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-VAL-SPECIAL-006: Basic ipc inode with nlink 1 or nlink > 1 (a hard-linked fifo shares one inode; nlink counts the names) [2].
A reader with the mistake gives a fifo one link, whatever is stored.
On this image `nlink-fixed` (other data) and `special-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
