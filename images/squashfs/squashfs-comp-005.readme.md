# squashfs-comp-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, zstd, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-005: superblock compression_id=6 (ZSTD), data and metadata blocks compressed with it (mksquashfs -comp zstd); SQUASHFS-COMP-007: SQUASHFS_COMP_OPT flag (bit 10) clear: no options block; data starts at byte 96; the kernel uses decompressor defaults (xz dict_size = max(block_size, 8192)). Reached by default options, or by passing the default values (gzip level 9 window 15).
A reader with the mistake of SQUASHFS-COMP-005 numbers the compressors without a gap for lzma: 6 is unknown, and the mount fails.
On this image `other-ids` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-COMP-007 reads options at byte 96 all the same: takes the first data for them and refuses.
On this image `options-always` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
