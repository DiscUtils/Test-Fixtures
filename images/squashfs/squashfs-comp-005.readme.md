# squashfs-comp-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, zstd, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-005: superblock compression_id=6 (ZSTD), data and metadata blocks compressed with it (mksquashfs -comp zstd).
A reader with the mistake numbers the compressors without a gap for lzma: 6 is unknown, and the mount fails.
On this image `other-ids` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
