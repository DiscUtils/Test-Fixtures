# squashfs-val-v3-2

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 4096-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-COMPRESS-002: superblock compression_id=4 (XZ), data and metadata blocks compressed with it (mksquashfs -comp xz); at the default block size and at 4096 bytes [block size 4096 with xz].
A reader with the mistake takes 128 KiB for the block size: finds one word where the file has several, and the read fails.
On this image `other-ids` (refuses what Linux reads) and `block-128k` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
