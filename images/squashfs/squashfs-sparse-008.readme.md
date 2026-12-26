# squashfs-sparse-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-SPARSE-008: Hole as the last full block before a fragment tail.
A reader with the mistake takes a block of no bytes for an error: the file fails.
On this image `hole-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
