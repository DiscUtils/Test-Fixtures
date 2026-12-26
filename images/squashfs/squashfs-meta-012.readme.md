# squashfs-meta-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 1048576-byte blocks, 3 inodes, an export table.

SQUASHFS-META-012: block size word 0 hole vs full-size uncompressed block 1 MiB (bit 24 | 0x100000 is bit 20): the size-bits boundary.
A reader with the mistake keeps 20 bits of the stored size: 1 MiB is 0, a hole.
On this image `size-20-bits` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
