# squashfs-file-027

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 1048576-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-FILE-027: Image with block_size 1048576 (block_log 20): a file of two blocks plus tail, data blocks and fragment at that size.
A reader with the mistake takes 128 KiB for the block size: the file fails.
On this image `block-128k` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
