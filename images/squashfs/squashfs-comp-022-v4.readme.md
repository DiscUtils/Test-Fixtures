# squashfs-comp-022-v4

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, zstd, 4096-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-022: block size 4096 (minimum) with each compressor; xz dict_size = max(block size, floor) [zstd].
A reader with the mistake takes 128 KiB for the block size: finds one word where the file has several, and the read fails.
On this image `block-128k` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
