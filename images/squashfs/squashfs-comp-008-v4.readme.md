# squashfs-comp-008-v4

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, zstd, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-008: SQUASHFS_COMP_OPT flag set and options stored as one metadata block directly after the superblock (2-byte header, bit 15 set = uncompressed, length = struct size); SQUASHFS-COMP-009: COMP_OPT set with compression gzip, lzo or zstd: kernel has no comp_opts hook for them and ignores the block (reader-only) [zstd].
A reader with the mistake of SQUASHFS-COMP-008 expects data or a table right behind the superblock: refuses the options block.
On this image `options-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-COMP-009 knows options for xz and lz4 only: refuses the volume.
On this image `options-unexpected` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
