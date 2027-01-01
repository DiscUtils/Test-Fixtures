# squashfs-val-super-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 70001 inodes, 11 fragment blocks, an export table.

SQUASHFS-VAL-SUPER-007: inodes count large (above 65536) up to 0xFFFFFFFF, the 32-bit field maximum.
A reader with the mistake takes the count for 16 bits, or the root's block for 0: refuses the volume.
On this image `inode-block-ignored` (refuses what Linux reads) and `inodes-16` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
