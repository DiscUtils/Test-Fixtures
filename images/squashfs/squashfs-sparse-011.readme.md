# squashfs-sparse-011

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 2 inodes, an export table.

SQUASHFS-SPARSE-011: File of more than 2048 blocks, mostly holes, so the block list spans several metadata blocks.
A reader with the mistake reads a structure from one metadata block only: the block list breaks off.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
