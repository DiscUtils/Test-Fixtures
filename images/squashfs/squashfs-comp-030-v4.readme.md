# squashfs-comp-030-v4

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, zstd, 4096-byte blocks, 45 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-030: uncompressed-fallback bits under each compressor: incompressible data, fragment and metadata blocks stored raw (data bit 24, fragment size bit 24, metadata header bit 15) in one image per compressor, mixed with compressed blocks of the same compressor [zstd].
A reader with the mistake goes by the superblock's flags, which say compressed: the raw blocks fail.
On this image `data-raw-by-flag` (refuses what Linux reads) and `meta-raw-by-flag` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
