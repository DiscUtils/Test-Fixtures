# squashfs-comp-017-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, zstd, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-017: zstd options block: 4-byte compression_level (default 15), written only when the level is not 15; mksquashfs also accepts negative levels, gensquashfs level range unobserved; kernel zstd parses no options [19].
A reader with the mistake knows options for xz and lz4 only: refuses the volume.
On this image `options-unexpected` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
