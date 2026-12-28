# squashfs-comp-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lz4, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-004: superblock compression_id=5 (LZ4), data and metadata blocks compressed with it (mksquashfs -comp lz4).
A reader with the mistake numbers the compressors without a gap for lzma: 5 is zstd, and the mount fails.
On this image `other-ids` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
