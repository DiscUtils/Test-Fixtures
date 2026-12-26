# squashfs-comp-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lz4, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-004: superblock compression_id=5 (LZ4), data and metadata blocks compressed with it (mksquashfs -comp lz4); SQUASHFS-COMP-008: SQUASHFS_COMP_OPT flag set and options stored as one metadata block directly after the superblock (2-byte header, bit 15 set = uncompressed, length = struct size); SQUASHFS-COMP-013: lz4 options block version=1 (LZ4_LEGACY) flags=0; lz4 always has an options block; SQUASHFS-COMP-023: lz4 data block in raw LZ4 block format (not frame), size up to block size.
A reader with the mistake of SQUASHFS-COMP-004 numbers the compressors without a gap for lzma: 5 is zstd, and the mount fails.
On this image `other-ids` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-COMP-008 expects data or a table right behind the superblock: refuses the options block.
On this image `options-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
SQUASHFS-COMP-013: Takes no notice of the options; no reader is named: they say what every lz4 volume is, so nothing differs.
A reader with the mistake of SQUASHFS-COMP-023 looks for an lz4 frame in a block that is a bare one: every read fails.
On this image `data-always-raw` (other data) of `wrongreaders.py` differs from Linux.
