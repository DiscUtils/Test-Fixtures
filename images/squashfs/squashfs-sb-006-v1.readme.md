# squashfs-sb-006-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 524288-byte blocks, 6 inodes, 1 fragment block, an export table.

SQUASHFS-SB-006: block size 8192, 65536, 262144 or 524288 (intermediate powers of two, block_log 13/16/18/19) [524288].
A reader with the mistake takes 128 KiB for the block size: the files fail.
On this image `block-128k` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
