# squashfs-val-dir-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-DIR-013: Empty directory whose inode file_size is 0, below the 3 that stands for an empty listing (reader-only) [0].
A reader with the mistake takes a file_size below 3 for damage: the folder fails.
On this image `small-folder-size` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
