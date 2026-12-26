# squashfs-sb-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 6 inodes, 1 fragment block, an export table.

SQUASHFS-SB-004: block size 4096 (block_log 12): the writer minimum (mksquashfs -b 4096, SQFS_MIN_BLOCK_SIZE); equals PAGE_SIZE so accepted on 4K-page hosts.
A reader with the mistake takes 128 KiB for the block size: the files fail.
On this image `block-128k` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
