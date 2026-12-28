# squashfs-comp-019

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-FILE-003: Basic regular file of exactly block_size bytes: one full block, fragment 0xFFFFFFFF, block list of one word.
A reader with the mistake takes 64 KiB for the block size: finds two blocks where there is one, and the read fails.
On this image `block-64k` (refuses what Linux reads) and `one-word-more` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
