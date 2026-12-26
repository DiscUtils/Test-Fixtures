# squashfs-meta-021-v3

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, zstd, 4096-byte blocks, 201 inodes, 200 fragment blocks, an export table.

SQUASHFS-META-021: Metadata tables (inode, directory, id, fragment) stored compressed with a non-default compressor: xz, lzo, lz4 or zstd, one image per compressor [zstd].
A reader with the mistake numbers the compressors without a gap for lzma: the mount fails.
On this image `other-ids` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
