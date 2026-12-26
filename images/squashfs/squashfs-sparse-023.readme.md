# squashfs-sparse-023

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-SPARSE-023: Extended file inode with zero block-list words and sparse field 0.
A reader with the mistake takes sparse 0 for no holes: the file fails.
On this image `sparse-wanted` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
