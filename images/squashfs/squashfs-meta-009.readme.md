# squashfs-meta-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 262 inodes, 1 fragment block, an export table.

SQUASHFS-META-009: a structure crossing the 8192-byte boundary so its bytes straddle two metadata blocks (offset within block, SQUASHFS_BLOCK_OFFSET).
A reader with the mistake reads a structure from one metadata block only: the one over the end fails.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
