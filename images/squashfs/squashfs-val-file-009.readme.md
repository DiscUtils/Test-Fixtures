# squashfs-val-file-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 1048576-byte blocks, 2 inodes, an export table.

SQUASHFS-VAL-FILE-009: Uncompressed block at the stated maximum block_size 1 MiB: size word 0x01100000 (bit 24 set, size 2^20).
A reader with the mistake keeps 20 bits of the stored size: 0 for 1 MiB, and the read fails.
On this image `size-20-bits` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
