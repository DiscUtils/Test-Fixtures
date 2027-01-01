# squashfs-val-compress-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lzma, 131072-byte blocks, 43 inodes, 1 fragment block.

SQUASHFS-VAL-COMPRESS-003: superblock compression_id=2 (LZMA): lzma-alone streams; squashfs-tools-ng writes it, mksquashfs writes it when built with LZMA_XZ_SUPPORT=1, and the kernel v7.3 has no lzma decoder and refuses the mount.
A compressor that Linux does not have: Linux refuses; no reader is named.
