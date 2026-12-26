# squashfs-sb-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 1048576-byte blocks, 6 inodes, 1 fragment block, an export table.

SQUASHFS-SB-005: block size 1048576 (block_log 20): the stated maximum SQUASHFS_FILE_MAX_SIZE, accepted.
A reader with the mistake takes 128 KiB for the block size: the files fail.
On this image `block-128k` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
