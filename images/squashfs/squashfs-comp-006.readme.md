# squashfs-comp-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lzma, 131072-byte blocks, 43 inodes, 1 fragment block.

SQUASHFS-COMP-006: superblock compression_id=2 (LZMA): lzma-alone streams; squashfs-tools-ng writes it, mksquashfs writes it when built with LZMA_XZ_SUPPORT=1, and the kernel v7.3 has no lzma decoder and refuses the mount.
Linux has no decoder for this compressor and refuses the valid volume; the right answer is the true files.
