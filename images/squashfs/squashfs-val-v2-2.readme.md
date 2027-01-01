# squashfs-val-v2-2

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lzo, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-COMPRESS-008: lzo options block: 8 bytes {u32 algorithm = 4 (lzo1x_999), u32 level}, written when the level is not the default 8 (levels 1..9) [9].
A reader with the mistake has no lzo decompressor: refuses the volume.
On this image `no-lzo-decoder` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
