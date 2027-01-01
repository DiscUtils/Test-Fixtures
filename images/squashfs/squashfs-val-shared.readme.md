# squashfs-val-shared

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-COMPRESS-002: superblock compression_id=4 (XZ), data and metadata blocks compressed with it (mksquashfs -comp xz).
A reader with the mistake numbers the compressors without a gap for lzma: 4 is lz4, and the mount fails.
On this image `other-ids` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
