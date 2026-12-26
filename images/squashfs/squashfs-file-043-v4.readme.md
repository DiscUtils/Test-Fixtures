# squashfs-file-043-v4

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, zstd, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-FILE-043: Multi-block file whose data blocks are compressed by each compressor in turn (gzip, lzo, xz, lz4, zstd), one image per compressor [zstd].
A reader with the mistake takes no block for compressed: gives the stored bytes, or fails.
On this image `data-always-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
