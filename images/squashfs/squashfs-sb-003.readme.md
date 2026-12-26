# squashfs-sb-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 6 inodes, 1 fragment block, an export table.

SQUASHFS-SB-003: block size 131072 (default, block_log 17): the typical form every writer produces.
A reader with the mistake takes 64 KiB for the block size: the files fail.
On this image `block-64k` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
