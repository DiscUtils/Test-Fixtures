# squashfs-file-028

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 524288-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-FILE-028: Image with a middle block_size (8192 or 524288) and a file crossing several blocks [524288].
A reader with the mistake takes 128 KiB for the block size: the file fails.
On this image `block-128k` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
