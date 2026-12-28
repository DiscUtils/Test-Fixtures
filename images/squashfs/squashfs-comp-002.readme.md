# squashfs-comp-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lzo, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-002: superblock compression_id=3 (LZO), data and metadata blocks compressed with it (mksquashfs -comp lzo).
A reader with the mistake numbers the compressors without a gap for lzma: 3 is xz, and the mount fails.
On this image `other-ids` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
