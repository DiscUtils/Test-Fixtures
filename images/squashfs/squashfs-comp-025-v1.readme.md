# squashfs-comp-025-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lz4, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-025: lz4 options flags with bits other than LZ4_HC (bit 0) set (e.g. 2, 0xffffffff) [4294967295].
A reader with the mistake refuses an option flag it does not know, which the driver never reads.
On this image `option-flags-known` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
