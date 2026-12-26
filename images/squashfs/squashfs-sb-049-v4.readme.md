# squashfs-sb-049-v4

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, zstd, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-SB-049: Superblock compression field holds each compressor id the writers produce: 1 gzip, 3 lzo, 4 xz, 5 lz4, 6 zstd (and 2 lzma, SQUASHFS-COMP-006) [zstd].
A reader with the mistake knows some of the compressors by another number: the mount fails.
On this image `other-ids` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
