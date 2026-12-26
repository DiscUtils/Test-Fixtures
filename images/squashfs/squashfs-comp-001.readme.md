# squashfs-comp-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-001: superblock compression_id=1 (ZLIB), data and metadata blocks compressed with it (mksquashfs -comp gzip; gensquashfs -c gzip); SQUASHFS-COMP-007: SQUASHFS_COMP_OPT flag (bit 10) clear: no options block; data starts at byte 96; the kernel uses decompressor defaults (xz dict_size = max(block_size, 8192)). Reached by default options, or by passing the default values (gzip level 9 window 15).
A reader with the mistake of SQUASHFS-COMP-001 takes the streams for deflate without the zlib header: the mount fails.
On this image `raw-deflate` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-COMP-007 reads options at byte 96 all the same: takes the first data for them and refuses.
On this image `options-always` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
