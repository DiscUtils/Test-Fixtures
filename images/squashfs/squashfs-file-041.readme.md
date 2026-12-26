# squashfs-file-041

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 2 inodes, an export table.

SQUASHFS-FILE-041: Regular file whose block list is exactly 2048 words (SQUASHFS_META_INDEXES), the last length before the reader builds a metadata index.
A reader with the mistake reads a structure from one metadata block only: the block list breaks off.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
