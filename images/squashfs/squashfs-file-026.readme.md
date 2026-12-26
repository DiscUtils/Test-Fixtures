# squashfs-file-026

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-FILE-026: Image with block_size 131072 (block_log 17): a file of two blocks plus tail, data blocks and fragment at that size.
A reader with the mistake takes 64 KiB for the block size: the file fails.
On this image `block-64k` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
