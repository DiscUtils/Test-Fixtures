# squashfs-val-compress-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-COMPRESS-006: COMP_OPT flag set, compression id 1 (gzip), options metadata block of 8 bytes: compression_level, window_size, strategy (mksquashfs -Xcompression-level/-Xwindow-size/-Xstrategy).
A reader with the mistake knows options for xz and lz4 only: refuses the volume.
On this image `options-unexpected` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
