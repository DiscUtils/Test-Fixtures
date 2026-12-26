# squashfs-dir-046

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-046: Root directory holding 1024 entries: four runs of 256 (count field 255) in the listing, extended directory inode with index, spanning several directory metadata blocks.
A reader with the mistake reads the first header's entries only: 256 names of 1024.
On this image `one-header` (other data) of `wrongreaders.py` differs from Linux.
