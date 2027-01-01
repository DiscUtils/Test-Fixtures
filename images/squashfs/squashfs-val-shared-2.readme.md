# squashfs-val-shared-2

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, zstd, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-COMPRESS-007: zstd options block: a 4-byte compression_level, written only when the level is not the default 15; mksquashfs also accepts negative levels; the kernel's zstd reads no options [-1].
A reader with the mistake has no zstd decompressor: refuses the volume.
On this image `no-zstd-decoder` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
